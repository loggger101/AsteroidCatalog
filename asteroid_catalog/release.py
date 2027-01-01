# -*- coding: utf-8 -*-
"""Package a built catalog as a published data release.

    asteroid-catalog package ./data --out ./dist --tag data-2026-09-23

A build is not reproducible (JPL adds bodies daily), so the catalog is
published as a GitHub Release, one immutable snapshot per tag, and consumers
pin a tag instead of re-running the build.  This module turns a build directory
into the assets for one release:

    asteroid_catalog.csv.gz     the catalog, byte-for-byte the CSV the build
                                wrote, gzipped
    asteroid_catalog.parquet    the same rows, typed, for readers who want them
    working_catalog.csv.gz      the columns economicspace and its siblings read,
    composition.csv             and the composition of each `comp_class`, once
                                (0.21.0; working.py), with every mineral in it
                                (0.22.0; makeup.py)
    rejected_entries.csv        the rejection log, as written
    taxonomy.json               TAXONOMY_COMPOSITION and PGM_ENRICHMENT_BY_TYPE
                                as this build used them, and (1.7.0) the
                                mineral-phase tables behind `comp_phases`
                                and (1.8.0) `comp_phases_detailed`, so a
                                consumer can re-derive the comp_* columns
                                without installing the package
    manifest.json               what the release is: tag, build date, data
                                contract, row counts per source, how many rows
                                carry each provenance label, and a sha256 for
                                every file, including the CSVs inside the gz
    RELEASE_NOTES.md            the release page body, generated from the
                                manifest

THE GATES ARE THE POINT OF THIS MODULE.  A build tolerates a failed source and
still succeeds, and that is how MP3C contributed zero rows for several releases
while every run looked fine.  A local build that loses a source is somebody's
bad afternoon; a PUBLISHED one is the input every consumer pins.  So nothing is
written until every gate below passes, and every failed gate is reported, not
just the first.

THE GZIP IS DETERMINISTIC.  The header's mtime and filename are zeroed, so the
same CSV always compresses to the same bytes and the same sha256.
"""

import gzip
import json
import os
import shutil
import tempfile
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import __version__
from ._frame import flag, numeric
from .config import CONFIG
from .physics import (
    ALBEDO_CEILING, ALBEDO_FLOOR, DENSITY_LIMITS_ANY_GCM3, DENSITY_LIMITS_GCM3,
    IMPLIED_ALBEDO_RANGE, albedo_from_h_and_diameter, bulk_density_gcm3,
    rotation_is_impossible, smallest_diameter_km,
)
from .query import read_catalog  # noqa: F401  (re-exported: tools and tests read it here)
from .mineralogy import (ACCESSORY_PHASES, DETAIL_ACCESSORIES, PHASE_DETAIL,
                         PHASE_GROUP, PHASE_SHARES)
from .taxonomy import (DENSITY_EVIDENCE, METEORITE_ANALOGUE_GCM3, PGM_ENRICHMENT_BY_TYPE,
                       TAXONOMY_COMPOSITION)
from .working import cut, file_entry as _file_entry

MANIFEST_VERSION = 1

CATALOG_CSV = "asteroid_catalog.csv"
CATALOG_GZ = "asteroid_catalog.csv.gz"
CATALOG_PARQUET = "asteroid_catalog.parquet"
REJECTED_CSV = "rejected_entries.csv"
SSODNET_REFS_CSV = "ssodnet_property_refs.csv"   # = ssodnet_refs.REFS_FILENAME
TAXONOMY_JSON = "taxonomy.json"
MANIFEST = "manifest.json"
NOTES = "RELEASE_NOTES.md"
# Written by build.py beside the catalog: the MP3C database version and the
# MPC identity-link use, which the rows cannot carry (General_Research
# rc-772, rc-778).  Copied into the manifest as `build_info`.
BUILD_INFO = "build_info.json"
MPC_ACKNOWLEDGEMENT = ("This research has made use of data and/or services provided by the "
                       "International Astronomical Union's Minor Planet Center.")
MP3C_ACKNOWLEDGEMENT = ("MP3C, the Minor Planet Physical Properties Catalogue of the "
                        "Observatoire de la Côte d'Azur, supplied bodies to this "
                        "release and asks to be acknowledged by name: see CITATIONS.md "
                        "and https://mp3c.oca.eu/citations/.")
AKARI_ACKNOWLEDGEMENT = ("Diameters and albedos from the Asteroid catalog using AKARI "
                         "(AcuA V1.0; Usui et al. 2011, PASJ 63, 1117), ISAS/JAXA, "
                         "via DARTS. Modified: Lowell's H and G in the file are not "
                         "imported, and each value is merged with the other sources' "
                         "under the screens and precedence README.md describes.")
# ESA's DR4 acknowledgement, verbatim from the DR4 documentation's "Credit and
# citation instructions" (read 2026-12-02), and the licence it is under.
GAIA_ACKNOWLEDGEMENT = ("This work has made use of data from the European Space Agency (ESA) "
                        "mission Gaia (https://www.cosmos.esa.int/gaia), processed by the Gaia "
                        "Data Processing and Analysis Consortium (DPAC, "
                        "https://www.cosmos.esa.int/web/gaia/dpac/consortium). Funding for the "
                        "DPAC has been provided by national institutions, in particular the "
                        "institutions participating in the Gaia Multilateral Agreement.")
GAIA_LICENCE_NOTE = ("**Gaia DR4 values in this release are CC BY-NC 3.0 IGO** "
                     "(https://www.cosmos.esa.int/web/gaia-users/license): the `gaia_*` "
                     "columns, `spectral_type_gaia_agrees`, the rotation periods whose "
                     "`rotation_period_provider` is "
                     "Gaia DR4, and the classes whose `spectral_type_source` is "
                     "`gaia_placeholder`, with what derives from them. Their use is "
                     "non-commercial unless ESA's terms for commercial use are met. The "
                     "placeholder classes are this package's classification of Gaia's "
                     "spectra, not ESA's.")

# The names the merge writes into each row's `sources` column.
SOURCE_NAMES = ["JPL SBDB", "SsODNet", "NEOWISE", "AKARI", "MP3C", "Gaia DR4"]

# Absolute floors, at roughly 90-95% of the full 2026-09-22 build (1,566,616
# bodies; SsODNet ~1.56 M, NEOWISE 143,015, MP3C 1,335,502; 149,740 measured
# diameters).  They are loose on purpose: they exist to catch a source that
# contributed nothing or a fraction of itself, not to police normal growth.
FLOORS: Dict[str, int] = {
    "rows": 1_500_000,
    "measured_diameters": 135_000,
    "JPL SBDB": 1_500_000,
    "SsODNet": 1_400_000,
    "NEOWISE": 130_000,
    # AKARI AcuA is a closed 5,120-body release; nearly all are numbered and
    # join JPL, so a count far under that is a fetch that failed.
    "AKARI": 4_800,
    "MP3C": 1_200_000,
    # Gaia DR4 is frozen: 180,513 asteroids with a value (gaia.py), all
    # placed on JPL's bodies on 2026-12-02.  104,081 of them come from the
    # two main tables, so a build without either performance-verification
    # table (whose columns are then empty) falls below this and is refused.
    "Gaia DR4": 165_000,
}

# Relative to the previous release.  The catalog only grows between builds, so
# a real shrink is a defect somewhere, not a new normal.  `allow_shrink`
# overrides these (and only these) for the day a shrink is expected.
MAX_ROW_DROP = 0.005        # total rows
MAX_SOURCE_DROP = 0.02      # rows each source knows


def gzip_deterministic(src: str, dst: str) -> None:
    """Gzip `src` to `dst` so that the same input always gives the same bytes."""
    with open(src, "rb") as fin, open(dst, "wb") as raw:
        # filename="" and mtime=0 keep the path and the clock out of the header.
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                           compresslevel=9, mtime=0) as fout:
            shutil.copyfileobj(fin, fout, 1 << 20)


def _typed_for_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """Give every object column one Arrow type.

    read_csv leaves a column of True/False/blank as object holding bools and
    NaN, and a text column as object holding str and NaN.  Arrow wants one type
    per column, so each becomes nullable boolean or nullable string.
    """
    out = df.copy()
    for col in out.columns:
        if out[col].dtype != object:
            continue
        vals = out[col].dropna()
        if len(vals) and vals.map(lambda v: isinstance(v, bool)).all():
            out[col] = out[col].astype("boolean")
        else:
            out[col] = out[col].astype("string")
    return out


def measured_diameters(df: pd.DataFrame) -> int:
    """How many rows carry a measured, not derived, diameter."""
    if "diameter_source" not in df.columns:
        return 0
    return int((df["diameter_source"] == "measured").sum())


def source_counts(df: pd.DataFrame) -> Dict[str, int]:
    """How many bodies each source knows, from the per-row `sources` column."""
    if "sources" not in df.columns:
        return {name: 0 for name in SOURCE_NAMES}
    exploded = df["sources"].dropna().astype(str).str.split(";").explode()
    vc = exploded.value_counts()
    return {name: int(vc.get(name, 0)) for name in SOURCE_NAMES}


def physical_problems(df: pd.DataFrame) -> List[str]:
    """Every value the screens should have refused, counted, with examples.

    The pipeline screens these out (physics.py); this is the gate that proves
    it did, on the rows about to be published.  The limits are the loosest
    ones, any class's, so a failure here is an impossible value, or for the
    albedo ceiling a suspect fit (physics.py), and never a judgement call on
    one row.  A catalog without the columns is not judged on them.
    """
    def num(col):
        return numeric(df, col)

    def report(mask, what):
        mask = pd.Series(mask, index=df.index).fillna(False).astype(bool)
        if mask.any():
            ex = (df.loc[mask, "designation"].astype(str).head(5).tolist()
                  if "designation" in df.columns else [])
            problems.append("%s: %d rows, e.g. %s" % (what, int(mask.sum()), ex))

    problems: List[str] = []
    mass, diam, rho = num("estimated_mass_kg"), num("diameter_km"), num("density_gcm3")
    for col in ("diameter_km", "estimated_mass_kg", "density_gcm3", "semi_major_axis_au"):
        report(np.isinf(num(col)), "%s is not finite" % col)
    # Missing is an estimate nobody could make; NaN beside the mass and the
    # diameter that make it up is a failed computation.
    if "density_gcm3" in df.columns:
        report(mass.notna() & diam.notna() & rho.isna(),
               "a mass and a diameter with no density")
    if "estimated_mass_sigma_kg" in df.columns and "mass_measured" in df.columns:
        report(num("estimated_mass_sigma_kg").notna() & ~flag(df, "mass_measured"),
               "a mass sigma beside a mass that was not measured")
    lo, hi = DENSITY_LIMITS_ANY_GCM3
    implied = pd.Series(bulk_density_gcm3(mass, diam), index=df.index)
    if "estimated_mass_kg" in df.columns and "diameter_km" in df.columns:
        report((implied < lo) | (implied > hi),
               "mass and diameter imply a bulk density outside %g-%g g/cm3" % (lo, hi))
    if "density_gcm3" in df.columns:
        report((rho < lo) | (rho > hi), "density_gcm3 outside %g-%g g/cm3" % (lo, hi))
        if "estimated_mass_kg" in df.columns:
            report((implied / rho - 1).abs() > 1e-6,
                   "estimated_mass_kg is not density_gcm3 x volume")
    if "albedo" in df.columns:
        report(num("albedo") >= ALBEDO_CEILING,
               "albedo of %g or more (a suspect fit, physics.py)" % ALBEDO_CEILING)
        report(num("albedo") < ALBEDO_FLOOR, "albedo below %g" % ALBEDO_FLOOR)
    if "absolute_magnitude_h" in df.columns and "diameter_km" in df.columns:
        measured = (df["diameter_source"].eq("measured") if "diameter_source" in df.columns
                    else pd.Series(True, index=df.index))
        p = pd.Series(albedo_from_h_and_diameter(num("absolute_magnitude_h"), diam),
                      index=df.index)
        lo_p, hi_p = IMPLIED_ALBEDO_RANGE
        report(measured & ((p < lo_p) | (p > hi_p)),
               "a measured diameter that H puts at an albedo outside %g-%g"
               % (round(lo_p, 4), round(hi_p, 2)))
    if "rotation_period_h" in df.columns:
        # Judged on what is KNOWN of the size, as the merge judges it: a
        # measured diameter, else the size at albedo 1.  A derived diameter
        # is an assumption and cannot make a measured period impossible.
        known = (df["diameter_source"].eq("measured").to_numpy()
                 if "diameter_source" in df.columns else np.ones(len(df), bool))
        smallest = smallest_diameter_km(diam.where(known), num("absolute_magnitude_h"))
        report(rotation_is_impossible(num("rotation_period_h"), smallest, hi),
               "a body 10 km or more across spinning faster than its breakup "
               "period at %g g/cm3" % hi)
    return problems


def check_release(df: pd.DataFrame, previous: Optional[dict] = None,
                  floors: Optional[Dict[str, int]] = None,
                  allow_shrink: bool = False) -> List[str]:
    """Every reason `df` must not be published.  Empty means it may be."""
    floors = FLOORS if floors is None else floors
    problems: List[str] = []

    n = len(df)
    if n < floors["rows"]:
        problems.append("rows: %d, below the floor of %d" % (n, floors["rows"]))

    if "designation" not in df.columns:
        problems.append("no `designation` column")
    else:
        des = df["designation"]
        if des.isna().any():
            problems.append("designation: %d null" % int(des.isna().sum()))
        if des.duplicated().any():
            problems.append("designation: %d duplicated"
                            % int(des.duplicated().sum()))

    for col in ("catalog_date", "pipeline_version"):
        if col not in df.columns:
            problems.append("no `%s` column" % col)
            continue
        vals = sorted(df[col].dropna().astype(str).unique())
        if len(vals) != 1:
            problems.append("%s: expected one value, found %s" % (col, vals[:5]))
    if "pipeline_version" in df.columns:
        vals = set(df["pipeline_version"].dropna().astype(str))
        if vals and vals != {CONFIG.pipeline_version}:
            problems.append("pipeline_version: catalog says %s, this package "
                            "writes %s" % (sorted(vals), CONFIG.pipeline_version))

    measured = measured_diameters(df)
    if measured < floors["measured_diameters"]:
        problems.append("measured diameters: %d, below the floor of %d"
                        % (measured, floors["measured_diameters"]))

    # Nothing physically impossible is published, however well sourced.
    problems.extend(physical_problems(df))

    counts = source_counts(df)
    for name in SOURCE_NAMES:
        if counts[name] < floors[name]:
            problems.append("%s: %d bodies, below the floor of %d -- did its "
                            "fetch fail?" % (name, counts[name], floors[name]))

    if previous and not allow_shrink:
        tag = previous.get("release_tag", "the previous release")
        prev_rows = int(previous.get("rows", 0))
        if prev_rows and n < prev_rows * (1 - MAX_ROW_DROP):
            problems.append("rows: %d, down from %d in %s (more than %.1f%%)"
                            % (n, prev_rows, tag, MAX_ROW_DROP * 100))
        for name, prev in (previous.get("sources") or {}).items():
            now = counts.get(name, 0)
            if prev and now < prev * (1 - MAX_SOURCE_DROP):
                problems.append("%s: %d bodies, down from %d in %s (more than "
                                "%.0f%%)" % (name, now, prev, tag,
                                             MAX_SOURCE_DROP * 100))
    return problems


def write_taxonomy(path: str) -> None:
    """The composition tables, exactly: JSON floats round-trip through repr."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        # DENSITY_LIMITS_GCM3 decides which measured masses and densities a
        # build accepted, so it ships with the tables it is keyed on; and
        # DENSITY_EVIDENCE (1.5.0) and METEORITE_ANALOGUE_GCM3 (1.6.0) with
        # the estimates they back, so a reader of the asset can see what
        # each class density answers to.
        json.dump({"TAXONOMY_COMPOSITION": TAXONOMY_COMPOSITION,
                   "PGM_ENRICHMENT_BY_TYPE": PGM_ENRICHMENT_BY_TYPE,
                   # 1.7.0: what `comp_phases` was derived from
                   "PHASE_GROUP": PHASE_GROUP,
                   "PHASE_SHARES": PHASE_SHARES,
                   "ACCESSORY_PHASES": ACCESSORY_PHASES,
                   # 1.8.0: what `comp_phases_detailed` refines it by
                   "PHASE_DETAIL": PHASE_DETAIL,
                   "DETAIL_ACCESSORIES": DETAIL_ACCESSORIES,
                   "DENSITY_LIMITS_GCM3": {k: list(v) for k, v in
                                           DENSITY_LIMITS_GCM3.items()},
                   "DENSITY_EVIDENCE": DENSITY_EVIDENCE,
                   "METEORITE_ANALOGUE_GCM3": {k: list(v) for k, v in
                                               METEORITE_ANALOGUE_GCM3.items()}},
                  fh, indent=1, ensure_ascii=False)
        fh.write("\n")


def _notes(m: dict) -> str:
    lines = [
        "Asteroid catalog built %s, data contract **%s**, asteroid_catalog %s "
        "(commit `%s`)." % (m["catalog_date"], m["pipeline_version"],
                            m["package_version"], m["source_commit"][:12]),
        "",
        "| | |", "|---|---|",
        "| bodies | {:,} |".format(m["rows"]),
        "| columns | {:,} |".format(len(m["columns"])),
        "| measured diameters | {:,} |".format(m["measured_diameters"]),
        "| rejected at validation | {:,} |".format(m["rejected_rows"]),
    ]
    for name, count in m["sources"].items():
        lines.append("| known to {} | {:,} |".format(name, count))
    lines += ["", "| file | bytes | sha256 |", "|---|---|---|"]
    for name, entry in m["files"].items():
        lines.append("| `{}` | {:,} | `{}` |".format(name, entry["bytes"],
                                                    entry["sha256"]))
    lines += [
        "",
        "Decompressed, `asteroid_catalog.csv` is {:,} bytes with sha256 `{}`."
        .format(m["catalog_csv"]["bytes"], m["catalog_csv"]["sha256"]),
        "",
    ]
    if m.get("cut_from"):
        again = " and ".join("`%s`" % name for name in m.get("cut_again", ()))
        lines += ["The same build as `{}`{}: every {}file it had is here byte for byte.".format(
            m["cut_from"], ", with %s made again" % again if again else "",
            "other " if again else ""), ""]
    if m.get("working_csv"):
        lines += ["`working_catalog.csv` ({:,} bytes decompressed, sha256 `{}`) has {} of the "
                  "catalog's columns. `composition.csv`, joined to it on `comp_class`, gives "
                  "the composition columns back as the catalog has them, and adds `comp_makeup`, "
                  "every mineral of the class.".format(
                      m["working_csv"]["bytes"], m["working_csv"]["sha256"],
                      len(m["working_columns"])), ""]
    lines += [
        "SsODNet and NEOWISE ask to be cited as a condition of use: see "
        "CITATIONS.md.",
        "",
    ]
    # MP3C asks to be acknowledged by name rather than through one paper
    # (CITATIONS.md section 1; General_Research rc-866).  Only when it
    # contributed a body, so a build without it does not credit it.
    if int((m.get("sources") or {}).get("MP3C", 0) or 0) > 0:
        lines += [MP3C_ACKNOWLEDGEMENT, ""]
    # The ISAS Data Policy (section 6) asks that the origin be given as
    # "ISAS/JAXA" and that a modification be described; likewise only when
    # AKARI contributed a body.
    if int((m.get("sources") or {}).get("AKARI", 0) or 0) > 0:
        lines += [AKARI_ACKNOWLEDGEMENT, ""]
    # ESA's acknowledgement and the CC BY-NC terms, when Gaia contributed.
    if int((m.get("sources") or {}).get("Gaia DR4", 0) or 0) > 0:
        lines += [GAIA_LICENCE_NOTE, "", GAIA_ACKNOWLEDGEMENT, ""]
    lines += _build_info_lines(m.get("build_info"))
    return "\n".join(lines)


def _build_info_lines(info: Optional[dict]) -> List[str]:
    """Release-note lines for what `BUILD_INFO` recorded.

    The MPC supplied designation links, not measurements, so it is named
    here and never among the `known to` source counts.
    """
    if not info or info.get("not_recorded"):
        return ["MP3C database version and MPC identity-link use: not recorded "
                "for this build.", ""]
    out = []
    db = info.get("mp3c_database") or {}
    if db.get("version"):
        out.append("MP3C database version `%s` (created %s, revision `%s`), "
                   "as `SELECT * FROM mp3c_main.version` returned it."
                   % (db["version"], db.get("date_created") or "not given",
                      db.get("mp3c_gen_db_revision") or "not given"))
    else:
        out.append("MP3C database version: %s." % (db.get("note") or "not recorded"))
    links = info.get("mpc_identity_links") or {}
    if links.get("used"):
        out += ["", "Designation links from the Minor Planet Center placed "
                "supplement rows ({:,} links read). Acknowledge it:".format(
                    int(links.get("links") or 0)),
                "", "> " + MPC_ACKNOWLEDGEMENT]
    elif links.get("enabled"):
        out.append("MPC designation links were enabled but not read; none were used.")
    else:
        out.append("MPC designation links were not used.")
    refs = info.get("ssodnet_property_refs") or {}
    if refs.get("rows"):
        resolved = int((refs.get("status") or {}).get("resolved", 0))
        out += ["", "`{}` names the paper behind each SsODNet value for the {:,} "
                "bodies with an SsODNet mass or density ({:,} of {:,} property rows "
                "resolved from their ssoCards). Every other SsODNet value's "
                "reference is in the ssoCard of its `ssodnet_id`.".format(
                    SSODNET_REFS_CSV, int(refs.get("bodies") or 0), resolved,
                    int(refs["rows"]))]
    clf = (info.get("gaia") or {}).get("spectral_classifier") or {}
    if clf.get("kind") == "placeholder":
        met = clf.get("metrics") or {}
        out += ["", "Gaia spectral classes (`gaia_spectral_class`) are this package's "
                "PLACEHOLDER classifier `{}` (S, C, V or D), pending the DR4 taxonomy "
                "paper: cross-validated, {:.0%} of the classes it commits to agree with "
                "a measured class (threshold {}).".format(
                    clf.get("name"), float(met.get("accuracy_committed") or 0),
                    clf.get("threshold"))]
    elif clf.get("kind") == "dr4-paper":
        out += ["", "Gaia spectral classes are DR4's own, named through {}.".format(
            clf.get("source") or "the DR4 taxonomy paper")]
    return out + [""]


def read_build_info(build_dir: str) -> dict:
    """`BUILD_INFO` from a build directory, or a record that it is absent."""
    path = os.path.join(build_dir, BUILD_INFO)
    if not os.path.exists(path):
        return {"not_recorded": True,
                "note": "no %s in the build directory" % BUILD_INFO}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def package_release(build_dir: str, out_dir: str, tag: str,
                    previous: Optional[dict] = None,
                    source_commit: str = "",
                    floors: Optional[Dict[str, int]] = None,
                    allow_shrink: bool = False) -> dict:
    """Gate a build and write its release assets to `out_dir`.

    Raises ValueError, listing every failed gate, before writing anything if
    the build must not be published.  Returns the manifest.
    """
    catalog_path = os.path.join(build_dir, CATALOG_CSV)
    rejected_path = os.path.join(build_dir, REJECTED_CSV)
    if not os.path.exists(catalog_path):
        raise FileNotFoundError("no catalog at %s" % catalog_path)

    df = read_catalog(catalog_path)
    problems = check_release(df, previous=previous, floors=floors,
                             allow_shrink=allow_shrink)
    # Cut first, in the build's folder: a catalog that cannot be cut must not be
    # published, and nothing is written to `out_dir` until that is known.
    with tempfile.TemporaryDirectory(dir=build_dir) as stage:
        try:
            working = cut(catalog_path, stage)
        except ValueError as exc:
            problems.append(str(exc))
        if problems:
            raise ValueError("this build must not be published:\n  - "
                             + "\n  - ".join(problems))
        os.makedirs(out_dir, exist_ok=True)
        for name in working["files"]:
            shutil.copyfile(os.path.join(stage, name), os.path.join(out_dir, name))

    gzip_deterministic(catalog_path, os.path.join(out_dir, CATALOG_GZ))
    _typed_for_parquet(df).to_parquet(os.path.join(out_dir, CATALOG_PARQUET),
                                      index=False, compression="zstd")
    write_taxonomy(os.path.join(out_dir, TAXONOMY_JSON))
    n_rejected = 0
    if os.path.exists(rejected_path):
        shutil.copyfile(rejected_path, os.path.join(out_dir, REJECTED_CSV))
        # The log has one row per REASON; the bodies dropped are its counts.
        n_rejected = int(pd.read_csv(rejected_path, low_memory=False)["rejected_count"].sum())

    # `files` is exactly the downloadable assets.  The CSV inside the gzip is
    # not one, so its checksum is kept apart, for checking after decompressing.
    files = {CATALOG_GZ: _file_entry(os.path.join(out_dir, CATALOG_GZ)),
             CATALOG_PARQUET: _file_entry(os.path.join(out_dir, CATALOG_PARQUET)),
             TAXONOMY_JSON: _file_entry(os.path.join(out_dir, TAXONOMY_JSON))}
    if os.path.exists(rejected_path):
        files[REJECTED_CSV] = _file_entry(os.path.join(out_dir, REJECTED_CSV))
    # The SsODNet property-reference map (General_Research rc-768), when the
    # build wrote one: an asset of its own, never folded into the catalog.
    refs_path = os.path.join(build_dir, SSODNET_REFS_CSV)
    if os.path.exists(refs_path):
        shutil.copyfile(refs_path, os.path.join(out_dir, SSODNET_REFS_CSV))
        files[SSODNET_REFS_CSV] = _file_entry(os.path.join(out_dir, SSODNET_REFS_CSV))
    files.update(working.pop("files"))

    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "release_tag": tag,
        "catalog_date": str(df["catalog_date"].iloc[0]),
        "pipeline_version": str(df["pipeline_version"].iloc[0]),
        "package_version": __version__,
        "source_commit": source_commit,
        "rows": int(len(df)),
        "columns": list(df.columns),
        "measured_diameters": measured_diameters(df),
        "rejected_rows": int(n_rejected),
        "sources": source_counts(df),
        "build_info": read_build_info(build_dir),
        "catalog_csv": _file_entry(catalog_path),
        **working,
        "files": files,
    }
    write_manifest(manifest, out_dir)
    return manifest


def write_manifest(manifest: dict, out_dir: str) -> None:
    """The manifest and the release page made from it."""
    with open(os.path.join(out_dir, MANIFEST), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    with open(os.path.join(out_dir, NOTES), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write(_notes(manifest))
