# -*- coding: utf-8 -*-
"""Gaia DR4: spin periods, poles and shapes, and spectra to classify by.

ESA's Gaia Data Release 4 (2 December 2026) publishes, for 436,551 Solar
System objects, a table of per-body results (`sso_source`) and their mean
BP/RP reflectance spectra (`sso_reflectance_spectrum`).  Both come as 20
Parquet files each from ESA's CDN with an MD5 list beside them; no key, no
query service.  The DR4 papers that describe them are listed as "Expected
2027" (https://www.cosmos.esa.int/web/gaia/dr4-papers): Cellino et al. for the
photometric inversion, Galluccio & Delbo for the spectra and taxonomy.

WHAT IS TAKEN.
  * The photometric-inversion solution (spin period, pole, triaxial shape)
    where `phot_inversion_flags` is 0, ESA's own test for a reliable solution.
    The period enters `rotation_period_h` as the LAST source in precedence: it
    fills bodies no other catalog has a period for, and is compared with the
    others everywhere.  Measured on bin 00 of 20 (21,852 bodies) against
    data-2026-09-29c: where both exist a clean Gaia period agrees with the
    catalog's within 2% for 78% of 721 bodies (flag 8, residuals outside the
    optimal range, 58% of 420), and half/double aliases are about 1%.  The
    disagreements are mostly Gaia much slower (132 at 3x or more, of 1,243 of
    any flag).  So one Gaia-only period in five may be wrong, and nothing in
    the row can say so; `rotation_period_provider` says whose it is.
  * The spin sense.  DR4 gives every pole at ecliptic latitude 0-90 deg and
    marks a retrograde rotation by a negative period (data model, sso_source
    `spin_period`): `gaia_spin_retrograde`.  The pole is published as Gaia
    gives it, not converted to the angular-momentum convention.
  * DR4's own taxonomic class, a number 1-33 from an unsupervised
    classification, with its probability.  Nothing published yet says which
    number is which named class, so it is carried as `gaia_dr4_class` and
    never read as a type.
  * The spectra, classified here by `gaia_taxonomy` into the catalog's own
    vocabulary as a PLACEHOLDER until the DR4 taxonomy paper's mapping exists
    (`gaia_spectral_class`, `gaia_spectral_class_prob`).
  * From two "performance verification" tables ESA publishes beside the
    catalogue: DPAC's proper elements and four families' membership
    (`gaia_proper_*`, `gaia_family_id`; `parse_family`), kept apart from
    MP3C's so the two computations can be compared; and the bodies whose
    astrometric wobble makes them binary CANDIDATES (`gaia_binary_candidate`;
    `parse_binaries`).  A binary's H is two bodies' light and its mass often
    the system's, so the flag is a reason to read a row twice.

WHAT IS NOT.
  * Gaia's orbits: JPL is the authority on orbits and already fits Gaia's
    astrometry.
  * `extrapolated_mag`: a linear extrapolation to zero phase in Gaia's G band,
    with no opposition surge (the data model says so).  It is not an H, and
    voting it into `h_sources_agree` would bias every H-derived diameter.
  * Solutions with any `phot_inversion_flags` bit set, and comets, planetary
    satellites and objects DR4 calls new or unknown (`type` other than 3).
  * A spin obliquity.  It would need DR4's sign convention read right, and
    the data could not confirm it: only 16 NEOs have a clean solution, too
    few to show their known 2:1 retrograde excess (La Spina et al. 2004),
    and DR4 calls Vesta, a prograde rotator, retrograde.

ONLY BODIES GAIA CONTRIBUTES SOMETHING TO ARE RETURNED: a clean spin solution,
a spectrum, proper elements or a binary flag.  So `source_gaia` means Gaia
supplied a value, not merely that Gaia observed the body.

TERMS.  Gaia data are distributed under CC BY-NC 3.0 IGO
(https://www.cosmos.esa.int/web/gaia-users/license).  A release with Gaia
values in it carries that condition; CITATIONS.md section 1 and the release
notes say so, with the acknowledgement ESA asks for.
"""

import hashlib
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from ._http import write_body
from ._log import say, say_http_failure, warn

from .config import CatalogConfig, _resolve_cache_dir
from .designations import _extract_canonical_designation

CDN_BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr4/"
SOURCE_TABLE = "Solar_system/SsoSource"
SPECTRUM_TABLE = "Solar_system/SsoReflectanceSpectrum"
# Two of DR4's "performance verification" tables, which ESA publishes beside
# the main catalogue (data model 25.11): one file each.
FAMILY_TABLE = "Performance_verification/AsteroidFamilyProperElements"
BINARY_TABLE = "Performance_verification/AstrometricSatellitePhysModel"
_MD5_LIST = "_MD5SUM.txt"
# Files per table on 2026-12-02 (bin=00..19 for the two large ones).
FILES_PER_TABLE = {SOURCE_TABLE: 20, SPECTRUM_TABLE: 20, FAMILY_TABLE: 1, BINARY_TABLE: 1}
ROWS = 436_551                  # both main tables, per the DR4 content page

# DR4 `type`: 3 = asteroid (data model, sso_source).
ASTEROID = 3

_SOURCE_COLUMNS = [
    "source_id", "number_mp", "denomination", "type",
    "spin_period", "spin_period_error",
    "pole_long", "pole_long_error", "pole_lat", "pole_lat_error",
    "pole_long2", "pole_lat2",
    "ba_ratio", "ba_ratio_error", "ca_ratio", "ca_ratio_error",
    "ba_ratio2", "ca_ratio2",
    "n_photometry_transits", "phot_inversion_flags",
    "n_spectra", "taxonomic_class", "taxonomic_class_probabilities",
]
_SPECTRUM_COLUMNS = [
    "source_id", "wavelength", "reflectance_spectrum",
    "reflectance_spectrum_error", "reflectance_spectrum_flag",
]
_FAMILY_COLUMNS = ["number_mp", "ap", "ep", "sin_ip", "family_membership"]
_BINARY_COLUMNS = ["number_mp"]

# DR4 name -> catalog column, for the solution's own columns.
_SOLUTION_RENAME = {
    "spin_period_error": "gaia_spin_period_sigma_h",
    "pole_long":         "gaia_pole_lon_deg",
    "pole_long_error":   "gaia_pole_lon_sigma_deg",
    "pole_lat":          "gaia_pole_lat_deg",
    "pole_lat_error":    "gaia_pole_lat_sigma_deg",
    "pole_long2":        "gaia_pole2_lon_deg",
    "pole_lat2":         "gaia_pole2_lat_deg",
    "ba_ratio":          "gaia_axis_ratio_ba",
    "ba_ratio_error":    "gaia_axis_ratio_ba_sigma",
    "ca_ratio":          "gaia_axis_ratio_ca",
    "ca_ratio_error":    "gaia_axis_ratio_ca_sigma",
    "ba_ratio2":         "gaia_axis_ratio_ba2",
    "ca_ratio2":         "gaia_axis_ratio_ca2",
    "n_photometry_transits": "gaia_n_photometry_transits",
}

# Every column the fetcher returns, in order; the tests hold it to this list.
GAIA_COLUMNS = (["designation", "rotation_period_h", "gaia_spin_period_h",
                 "gaia_spin_retrograde"]
                + list(_SOLUTION_RENAME.values())
                + ["gaia_n_spectra", "gaia_dr4_class", "gaia_dr4_class_prob",
                   "gaia_spectral_class", "gaia_spectral_class_prob",
                   "gaia_spectral_classifier",
                   "gaia_proper_semi_major_axis_au", "gaia_proper_eccentricity",
                   "gaia_proper_inclination_deg", "gaia_family_id",
                   "gaia_binary_candidate", "source_gaia"])


# ─────────────────────────────────────────────────────────────────────────────
# PARSING (no network)
# ─────────────────────────────────────────────────────────────────────────────
def designations(source: pd.DataFrame) -> pd.Series:
    """JPL-style designation per row: the number, else the provisional one.

    DR4 writes `denomination` in lower case ("1993 me1"); the canonical
    extractor restores provisional grammar in any case.  Measured on bin 00:
    every numbered asteroid joins JPL by number and all 667 unnumbered ones by
    the upper-cased denomination.
    """
    number = pd.to_numeric(source["number_mp"], errors="coerce")
    raw = np.where(number > 0, number.fillna(0).astype("int64").astype(str),
                   source["denomination"].astype("string").str.strip())
    return _extract_canonical_designation(pd.Series(raw, index=source.index,
                                                    dtype="string"))


def one_row_per_source(df: pd.DataFrame) -> pd.DataFrame:
    """The most complete row of each `source_id`.

    DR4 lists 433 Eros twice under one source_id in both tables (2026-12-02),
    and only one of its spectrum rows holds a spectrum; first-come would keep
    the empty one.
    """
    if not df["source_id"].duplicated().any():
        return df
    filled = df.notna().sum(axis=1)
    order = filled.sort_values(ascending=False, kind="stable").index
    return df.loc[order].drop_duplicates("source_id").sort_index()


def parse_sso_source(source: pd.DataFrame) -> pd.DataFrame:
    """Asteroid rows of `sso_source` with the values this catalog takes.

    Keeps every asteroid row (callers drop the ones that contribute nothing),
    keyed by `source_id` in the index so spectra can join.
    """
    source = one_row_per_source(source)
    s = source[pd.to_numeric(source["type"], errors="coerce") == ASTEROID].copy()
    out = pd.DataFrame(index=pd.Index(s["source_id"].to_numpy(), name="source_id"))
    out["designation"] = designations(s).to_numpy()

    period = pd.to_numeric(s["spin_period"], errors="coerce").to_numpy("float64")
    flags = pd.to_numeric(s["phot_inversion_flags"], errors="coerce").to_numpy("float64")
    # Bits 0-2 null the solution in DR4 itself; bits 3-6 mark a doubtful one.
    # ESA: "Reliable solutions will have all bits set to 0."  A flag of 0 with
    # no period also occurs (7,472 rows of bin 00 have flags 0, 2,800 have a
    # period), so the period's presence is tested too.
    clean = (flags == 0) & np.isfinite(period) & (period != 0)
    out["rotation_period_h"] = np.where(clean, np.abs(period), np.nan)
    out["gaia_spin_period_h"] = out["rotation_period_h"]
    retro = pd.array(np.where(clean, period < 0, False), dtype="boolean")
    retro[~clean] = pd.NA
    out["gaia_spin_retrograde"] = retro
    for src, dst in _SOLUTION_RENAME.items():
        v = pd.to_numeric(s[src], errors="coerce").to_numpy("float64")
        out[dst] = np.where(clean, v, np.nan)
    out["gaia_n_photometry_transits"] = pd.array(
        np.where(clean, out["gaia_n_photometry_transits"], np.nan)).astype("Int64")

    n_spec = pd.to_numeric(s["n_spectra"], errors="coerce").to_numpy("float64")
    out["gaia_n_spectra"] = pd.array(np.where(n_spec > 0, n_spec, np.nan)).astype("Int64")
    cls = pd.to_numeric(s["taxonomic_class"], errors="coerce").to_numpy("float64")
    out["gaia_dr4_class"] = pd.array(cls).astype("Int64")
    probs = s["taxonomic_class_probabilities"].to_numpy()
    out["gaia_dr4_class_prob"] = [float(np.max(p)) if p is not None and len(p) else np.nan
                                  for p in probs]
    return out


def spectra_matrix(spectra: pd.DataFrame, bands_nm, errors: bool = False):
    """(source_id, reflectance, usable[, error]) at `bands_nm`, one row per
    body with a spectrum.

    `usable` is True per band where DR4's flag is 0 ("good quality") and the
    reflectance is positive.  Every DR4 spectrum seen carries the same 16
    wavelengths; one that does not is a format change, and raises.
    """
    spectra = one_row_per_source(spectra)
    have = spectra["reflectance_spectrum"].notna()
    sp = spectra[have]
    if sp.empty:
        n = len(bands_nm)
        none = (pd.Index([], name="source_id"), np.empty((0, n)), np.empty((0, n), bool))
        return none + (np.empty((0, n)),) if errors else none
    wl = np.stack(sp["wavelength"].to_numpy()).astype("float64")
    if not np.allclose(wl, wl[0]):
        raise ValueError("Gaia DR4 spectra do not share one wavelength grid")
    cols = []
    for b in bands_nm:
        hit = np.flatnonzero(np.isclose(wl[0], b))
        if not len(hit):
            raise ValueError(f"Gaia DR4 spectra have no {b} nm band "
                             f"(grid: {wl[0].tolist()})")
        cols.append(int(hit[0]))
    refl = np.stack(sp["reflectance_spectrum"].to_numpy()).astype("float64")[:, cols]
    flag = np.stack(sp["reflectance_spectrum_flag"].to_numpy())[:, cols]
    usable = (flag == 0) & np.isfinite(refl) & (refl > 0)
    sid = pd.Index(sp["source_id"].to_numpy(), name="source_id")
    if not errors:
        return sid, refl, usable
    err = np.stack(sp["reflectance_spectrum_error"].to_numpy()).astype("float64")[:, cols]
    return sid, refl, usable, err


def _numbered(df: pd.DataFrame) -> pd.Series:
    """Designation of a performance-verification row: its number, as JPL keys it.

    Both PV tables carry only `number_mp`, and every row of them is numbered
    (99,111 and 719 rows, none 0, on 2026-12-02); a 0 would be no body.
    """
    n = pd.to_numeric(df["number_mp"], errors="coerce")
    return n.where(n > 0).astype("Int64").astype("string")


def parse_family(family: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Gaia's proper elements and family numbers, keyed on `designation`.

    The elements are DPAC's (Knezevic & Milani 2003 method, Gaia plus MPC
    astrometry), a second computation beside MP3C's: on 96,552 bodies both
    have, e_p agrees to a median 0.0003 and a_p to 3e-5 AU.  1,808 rows carry
    e_p >= 1.03-1.06 beside an osculating e near 0.1, a failed computation;
    the whole record is blanked, so 751 bodies MP3C lacks gain elements.
    `family_membership` is filled for four families only (20, 158, 221, 460:
    Massalia, Koronis, Eos and Henan by MP3C's names for most of their
    members); blank is not "background", whatever the data model's 0 says.
    """
    cols = ["designation", "gaia_proper_semi_major_axis_au", "gaia_proper_eccentricity",
            "gaia_proper_inclination_deg", "gaia_family_id"]
    if family is None or family.empty:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame({"designation": _numbered(family)})
    a = pd.to_numeric(family["ap"], errors="coerce").to_numpy("float64")
    e = pd.to_numeric(family["ep"], errors="coerce").to_numpy("float64")
    s = pd.to_numeric(family["sin_ip"], errors="coerce").to_numpy("float64")
    ok = (a > 0) & (e >= 0) & (e < 1) & (s >= 0) & (s <= 1)
    out["gaia_proper_semi_major_axis_au"] = np.where(ok, a, np.nan)
    out["gaia_proper_eccentricity"] = np.where(ok, e, np.nan)
    with np.errstate(invalid="ignore"):
        out["gaia_proper_inclination_deg"] = np.where(ok, np.degrees(np.arcsin(s)), np.nan)
    fam = pd.to_numeric(family["family_membership"], errors="coerce")
    out["gaia_family_id"] = fam.where(fam > 0).astype("Int64").to_numpy()
    return out.dropna(subset=["designation"]).drop_duplicates("designation")


def parse_binaries(binary: Optional[pd.DataFrame]) -> pd.DataFrame:
    """`gaia_binary_candidate` = True for each body in the satellite table.

    A CANDIDATE: DPAC found a periodic wobble in the astrometric residuals
    that a satellite could cause (data model 25.11.3).  718 bodies on
    2026-12-02, 10 Hygiea among them, which no other survey has found to be
    binary.  A row not flagged is not known single; it is NA, not False.
    """
    if binary is None or binary.empty:
        return pd.DataFrame(columns=["designation", "gaia_binary_candidate"])
    out = pd.DataFrame({"designation": _numbered(binary)})
    out = out.dropna(subset=["designation"]).drop_duplicates("designation")
    out["gaia_binary_candidate"] = pd.array([True] * len(out), dtype="boolean")
    return out


def combine(source: pd.DataFrame, spectra: Optional[pd.DataFrame],
            family: Optional[pd.DataFrame] = None,
            binary: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """The frame `fetch_gaia` returns, from the raw tables.

    Classification (gaia_taxonomy) runs here, so a build reads one Gaia frame.
    A body is returned when Gaia supplies any value for it.
    """
    from .gaia_taxonomy import classify_spectra    # local: it imports this module

    out = parse_sso_source(source)
    cls = classify_spectra(out, spectra)
    for c in ("gaia_spectral_class", "gaia_spectral_class_prob", "gaia_spectral_classifier"):
        out[c] = cls[c].reindex(out.index)
    out["gaia_spectral_class"] = out["gaia_spectral_class"].astype("string")
    out["gaia_spectral_classifier"] = out["gaia_spectral_classifier"].astype("string")
    keep = out["rotation_period_h"].notna() | out["gaia_n_spectra"].notna()
    out = out[keep].reset_index(drop=True)

    extra = parse_family(family).merge(parse_binaries(binary), on="designation", how="outer")
    has = extra.drop(columns="designation").notna().any(axis=1)
    extra = extra[has]
    out = out.merge(extra, on="designation", how="outer")
    for c in GAIA_COLUMNS:
        if c not in out.columns:
            out[c] = np.nan
    out["gaia_binary_candidate"] = out["gaia_binary_candidate"].astype("boolean")
    out["gaia_family_id"] = out["gaia_family_id"].astype("Int64")
    out["source_gaia"] = True
    return out.reset_index(drop=True)[GAIA_COLUMNS]


# ─────────────────────────────────────────────────────────────────────────────
# DOWNLOAD
# ─────────────────────────────────────────────────────────────────────────────
def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_md5_list(text: str) -> List[Tuple[str, str]]:
    """(md5, path relative to the table) per line of ESA's `_MD5SUM.txt`."""
    out = []
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and len(parts[0]) == 32:
            out.append((parts[0].lower(), parts[1].lstrip("./")))
    return out


def _get(url: str, config: CatalogConfig, stream: bool = False):
    return requests.get(url, timeout=config.request_timeout, stream=stream)


def _table_files(table: str, config: CatalogConfig, cache: str) -> List[Tuple[str, str]]:
    """The table's file list, from ESA, else from the copy cached last time.

    DR4 is a frozen release, so a cached list is as good as a fresh one.
    """
    local = os.path.join(cache, table, _MD5_LIST)
    url = CDN_BASE + table + "/" + _MD5_LIST
    try:
        r = _get(url, config)
        if r.status_code == 200:
            files = parse_md5_list(r.text)
            if files:
                os.makedirs(os.path.dirname(local), exist_ok=True)
                with open(local, "w", encoding="ascii", newline="\n") as fh:
                    fh.write(r.text)
                return files
            # 200 and no MD5 lines: an HTML page, or the format moved.
            warn(f"     FAIL  Gaia DR4 {table}: {url} lists no files in the "
                 f"`md5  ./path` format this fetcher reads")
        else:
            say_http_failure(r.status_code, f"     WARN  Gaia CDN answered HTTP "
                             f"{r.status_code} for {url}")
    except requests.exceptions.RequestException as exc:
        say(f"     WARN  Gaia CDN unreachable ({type(exc).__name__})")
    if os.path.exists(local):
        with open(local, encoding="ascii") as fh:
            files = parse_md5_list(fh.read())
        if files:
            say(f"     NOTE  using the cached {table} file list")
            return files
    return []


def _fetch_file(table: str, md5: str, rel: str, config: CatalogConfig,
                cache: str) -> Optional[str]:
    """One Parquet file, from the cache when its MD5 matches, else downloaded."""
    dest = os.path.join(cache, table, *rel.split("/"))
    if os.path.exists(dest) and _md5(dest) == md5:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = CDN_BASE + table + "/" + rel
    for attempt in (1, 2):
        try:
            with _get(url, config, stream=True) as resp:
                if resp.status_code != 200:
                    say_http_failure(resp.status_code, f"     WARN  Gaia CDN answered "
                                     f"HTTP {resp.status_code} for {url}")
                    return None
                write_body(resp, dest, f"     Gaia {table} {rel.rsplit('/', 1)[-1]}")
        except requests.exceptions.RequestException as exc:
            say(f"     WARN  Gaia download of {rel} failed ({type(exc).__name__})")
            continue
        if _md5(dest) == md5:
            return dest
        say(f"     WARN  {rel}: MD5 does not match ESA's list (attempt {attempt})")
        os.remove(dest)
    return None


def _read_table(table: str, columns: List[str], config: CatalogConfig,
                cache: str) -> Optional[pd.DataFrame]:
    files = _table_files(table, config, cache)
    if not files:
        return None
    expected = FILES_PER_TABLE.get(table)
    if expected and len(files) != expected:
        say(f"     WARN  Gaia DR4 {table} lists {len(files)} files; "
            f"{expected} were published on 2026-12-02")
    parts = []
    for md5, rel in files:
        path = _fetch_file(table, md5, rel, config, cache)
        if path is None:
            say(f"     NOTE  Gaia DR4 {table} incomplete ({rel} unavailable)")
            return None
        try:
            parts.append(pq.read_table(path, columns=columns))
        except (pa.ArrowInvalid, KeyError) as exc:
            # The file arrived intact (its MD5 matched) and lacks a column
            # this fetcher reads: the schema moved, which is this code's
            # defect to fix, so a quiet run hears it (_log.warn's rule).
            warn(f"     FAIL  Gaia DR4 {table} schema moved - {str(exc)[:200]}")
            return None
    return pa.concat_tables(parts).to_pandas()


def fetch_gaia(config: CatalogConfig) -> pd.DataFrame:
    """
    Gaia DR4 spin solutions, spin sense, poles, shapes, spectral classes,
    proper elements and binary candidates.

    About 159 MB of Parquet (sso_source 144 MB, spectra 13 MB, the two
    performance-verification tables 1.8 MB), cached under `cache_dir/gaia_dr4`
    and re-used for as long as each file's MD5 matches ESA's list: DR4 is a
    frozen release, so `cache_max_age_days` does not apply.  Returns an EMPTY
    DataFrame if either main table cannot be read, like every other
    supplement; without a PV table, only its columns are empty, and
    `gaia_tables_missing` in `df.attrs` names it.  `gaia_limit` keeps the
    first N bodies by number.
    """
    say("\n  Gaia DR4 - Solar System objects (ESA CDN, sso_source + reflectance spectra) ...")
    cache = os.path.join(_resolve_cache_dir(config), "gaia_dr4")
    source = _read_table(SOURCE_TABLE, _SOURCE_COLUMNS, config, cache)
    if source is None:
        say("     NOTE  Gaia DR4 not available - continuing without it")
        return pd.DataFrame()
    spectra = _read_table(SPECTRUM_TABLE, _SPECTRUM_COLUMNS, config, cache)
    if spectra is None:
        say("     NOTE  Gaia DR4 spectra not available - continuing without them")
        return pd.DataFrame()
    if len(source) != ROWS:
        say(f"     WARN  Gaia DR4 sso_source has {len(source):,} rows; the "
            f"release lists {ROWS:,}")
    family = _read_table(FAMILY_TABLE, _FAMILY_COLUMNS, config, cache)
    binary = _read_table(BINARY_TABLE, _BINARY_COLUMNS, config, cache)
    missing = [t.rsplit("/", 1)[-1] for t, v in ((FAMILY_TABLE, family), (BINARY_TABLE, binary))
               if v is None]
    if missing:
        say(f"     NOTE  Gaia DR4 {', '.join(missing)} not available - "
            f"those columns are empty this build")
    try:
        df = combine(source, spectra, family, binary)
    except ValueError as exc:
        warn(f"     FAIL  Gaia DR4 spectra format moved - {str(exc)[:200]}; "
             f"continuing without Gaia")
        return pd.DataFrame()
    if config.gaia_limit:
        num = pd.to_numeric(df["designation"], errors="coerce")
        df = df.loc[num.sort_values(na_position="last").index[: int(config.gaia_limit)]]
        df = df.reset_index(drop=True)
    df.attrs["gaia_tables_missing"] = missing
    say(f"     OK  {len(df):,} Gaia DR4 asteroids with a value: "
        f"{int(df['rotation_period_h'].notna().sum()):,} clean spin solutions, "
        f"{int(df['gaia_n_spectra'].notna().sum()):,} spectra, "
        f"{int(df['gaia_spectral_class'].notna().sum()):,} placeholder classes, "
        f"{int(df['gaia_proper_semi_major_axis_au'].notna().sum()):,} proper elements, "
        f"{int(df['gaia_binary_candidate'].eq(True).sum()):,} binary candidates")
    return df


def build_info_entry(df: Optional[pd.DataFrame]) -> Dict[str, object]:
    """What `build_info.json` records about Gaia for one build."""
    from .gaia_taxonomy import active_classifier
    clf = active_classifier()
    return {
        "release": "Gaia DR4 (2026-12-02)",
        "licence": "CC BY-NC 3.0 IGO",
        "bodies": 0 if df is None else int(len(df)),
        "tables_missing": ([] if df is None or df.empty
                           else list(df.attrs.get("gaia_tables_missing", []))),
        "spectral_classifier": clf.describe(),
    }
