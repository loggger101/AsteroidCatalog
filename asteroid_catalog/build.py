# -*- coding: utf-8 -*-
"""Fetch -> merge -> derive -> validate -> enrich -> export.

`build_catalog` is the whole pipeline.

ADDING A SOURCE.  Everything downstream of the fetch picks a new source up by
itself; these are the places that name one:

  1. a `fetch_<name>(config)` returning a DataFrame keyed on `designation`
     and flagged `source_<name> = True`;
  2. `use_<name>` (and a `<name>_limit`, if it can be capped) in CatalogConfig;
  3. one line in the `sources` dict below, whose order is the precedence;
  4. its display name in `release.SOURCE_NAMES` and a floor in
     `release.FLOORS`, or the release gate will not count it;
  5. its short name in `cli._SOURCES`, for the --no-<name> / --<name>-limit
     flags.
"""

import json
import os
from datetime import datetime
from typing import Dict, Optional

import pandas as pd

from ._log import say, warn

from .config import CONFIG, CatalogConfig
from .derive import derive_missing_diameters
from .enrich import enrich_composition
from .akari import fetch_akari
from .gaia import build_info_entry as gaia_build_info
from .gaia import fetch_gaia
from .identity import fetch_mpc_identifications
from .jpl import fetch_jpl_sbdb
from .merge import deduplicate_catalog, merge_sources
from .mp3c import fetch_mp3c
from .neowise import fetch_neowise
from .release import BUILD_INFO
from .ssodnet import fetch_ssodnet
from .ssodnet_refs import REFS_FILENAME, mass_method, property_refs, refs_summary
from .validate import apply_final_gates, validate_and_filter

# `to_csv` defaults its line terminator to os.linesep, which would make a
# catalog written on Linux differ from the same catalog written on Windows in
# every line, for no data reason.  CRLF is what the Windows builds always
# wrote, so pinning it changed nothing there (see .gitattributes).
_CSV_LINE_END = "\r\n"

# WHAT A BUILD READ THAT ITS ROWS CANNOT SAY (General_Research rc-772, rc-778).
# Written beside the catalog and carried into the release manifest by
# `release.package_release`: the MP3C database version, which MP3C asks users
# to record (CITATIONS.md section 1), and whether the MPC's designation links
# were used, which CITATIONS.md asks users to acknowledge.  Identity links are
# kept apart from the measurement-source counts on purpose: the MPC supplies
# no measured value.
BUILD_INFO_FILENAME = BUILD_INFO


def build_info(sources: Dict[str, pd.DataFrame], links, config: CatalogConfig,
               refs: Optional[pd.DataFrame] = None) -> dict:
    """What `BUILD_INFO_FILENAME` records for one build."""
    mp3c = sources.get("MP3C")
    if not config.use_mp3c or mp3c is None or mp3c.empty:
        mp3c_db = {"version": None, "note": "MP3C not used in this build"}
    else:
        mp3c_db = mp3c.attrs.get("mp3c_database") or {
            "version": None, "note": "unavailable: the version was not read"}
    return {
        "mp3c_database": mp3c_db,
        "mpc_identity_links": {
            "enabled": bool(config.use_mpc_identifications),
            "used": bool(links),
            "links": len(links) if links else 0,
        },
        # General_Research rc-768: which SsODNet values have a mapped reference.
        "ssodnet_property_refs": (
            dict(refs_summary(refs), file=REFS_FILENAME) if refs is not None
            else {"bodies": 0, "rows": 0, "note": "not mapped in this build"}),
        # Which classifier named the Gaia spectral classes, with its metrics:
        # the placeholder until the DR4 taxonomy paper's map replaces it.
        "gaia": (gaia_build_info(sources.get("Gaia DR4"))
                 if config.use_gaia else {"note": "Gaia DR4 not used in this build"}),
    }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────────────────────────────────────
def build_catalog(config: CatalogConfig = CONFIG) -> pd.DataFrame:
    """
    Master entry-point.  Runs the full catalog pipeline:
      1. Fetch from each source
      2. Merge sources, re-keyed onto the backbone's designations
      3. Derive a diameter from H where none was measured
      4. Validate & filter (failsafes)
      5. Enrich with composition data, then apply the rules that read its
         final diameter, mass and density
      6. Stamp, sort, and export

    Returns the validated, enriched catalog as a DataFrame, and writes the CSV
    and the rejection log to config.output_dir, creating it if need be.
    """
    t0 = datetime.now()

    say("=" * 65)
    say("    ASTEROID CATALOG PIPELINE  -  MODULE 1: CATALOGING")
    say(f"      {t0.strftime('%Y-%m-%d %H:%M:%S')}  |  v{config.pipeline_version}")
    say("=" * 65)

    # ── Step 1: Fetch ────────────────────────────────────────────────────────
    # Each entry: "Display name" -> DataFrame (empty if toggled off / failed).
    # To add a source, see ADDING A SOURCE at the top of this module.
    sources: Dict[str, pd.DataFrame] = {
        # JPL is the backbone (first entry → wins on conflicts).  Order of the
        # remaining sources determines which one fills NaN gaps first; SsODNet
        # is placed early because its values are already best-of-literature
        # cross-matches and tend to be more reliable than any single survey.
        "JPL SBDB": fetch_jpl_sbdb(config) if config.use_jpl      else pd.DataFrame(),
        "SsODNet":  fetch_ssodnet(config)  if config.use_ssodnet  else pd.DataFrame(),
        "NEOWISE":  fetch_neowise(config)  if config.use_neowise  else pd.DataFrame(),
        # AKARI after NEOWISE: a single survey's fit, like NEOWISE, and the
        # smaller and older of the two; before MP3C, a second compilation.
        # Its worth is chiefly the comparison, a spacecraft that is not
        # NEOWISE (akari.py); it supplies few values no one else has.
        "AKARI":    fetch_akari(config)    if config.use_akari    else pd.DataFrame(),
        "MP3C":     fetch_mp3c(config)     if config.use_mp3c     else pd.DataFrame(),
        # Gaia DR4 last: its spin periods fill bodies no one else has a period
        # for and are compared with the others everywhere, but one Gaia-only
        # period in five may be wrong (gaia.py), so it never outranks a
        # catalog's.  Its other values (pole, shape, classes) are its alone.
        "Gaia DR4": fetch_gaia(config)     if config.use_gaia     else pd.DataFrame(),
    }

    source_counts = {name: len(df) for name, df in sources.items()}
    say(f"\n     Source summary: {source_counts}")

    # ── Step 2: Merge ────────────────────────────────────────────────────────
    # The MPC's designation links, for supplement rows keyed on a designation
    # JPL's own columns do not carry; see `use_mpc_identifications`.
    n_nonempty = sum(1 for df in sources.values() if not df.empty)
    links = (fetch_mpc_identifications(config)
             if config.use_mpc_identifications and n_nonempty > 1 else None)
    merged = merge_sources(sources, links=links)
    if merged.empty:
        warn("\nFAIL  Pipeline aborted - merge produced no data")
        return pd.DataFrame()

    # ── Step 2b: Derive diameters from H ────────────────────────────────────
    # Must run BEFORE validation: validation is what drops rows with no
    # diameter, and this is what gives them one.
    merged = derive_missing_diameters(merged, config)

    # ── Step 3: Validate & filter ────────────────────────────────────────────
    catalog, rejections = validate_and_filter(merged, config)
    if catalog.empty:
        warn("\nFAIL  Pipeline aborted - no entries passed validation")
        return pd.DataFrame()

    # ── Step 4: Composition enrichment ──────────────────────────────────────
    catalog = enrich_composition(catalog)

    # ── Step 4a: The rules that read the final diameter ─────────────────────
    # After enrichment, which can still move a diameter; see apply_final_gates.
    catalog, late_rejections = apply_final_gates(catalog, config)
    rejections = pd.concat([rejections, late_rejections], ignore_index=True)
    if catalog.empty:
        warn("\nFAIL  Pipeline aborted - no entries passed the final gates")
        return pd.DataFrame()

    # ── Step 4b: Final dedup safety net ─────────────────────────────────────
    # Belt-and-braces: enrichment shouldn't introduce duplicates, but checking
    # here means a CSV written to disk is guaranteed to have unique designations.
    say("\n  Final duplicate sweep ...")
    catalog = deduplicate_catalog(catalog, key="designation", label="final")

    # ── Step 4c: SsODNet's references, and the mass method they give ────────
    # Before the save since 1.18.0: `mass_method` is read off the map and is
    # a catalog column.  A build that maps nothing writes it empty.
    refs = None
    ssodnet = sources.get("SsODNet")
    if config.use_ssodnet_property_refs and ssodnet is not None and not ssodnet.empty:
        refs = property_refs(ssodnet, config, catalog)
    catalog["mass_method"] = mass_method(catalog, refs)

    # ── Step 5: Metadata + sort ──────────────────────────────────────────────
    catalog["catalog_date"]      = t0.strftime("%Y-%m-%d")
    catalog["pipeline_version"]  = config.pipeline_version

    if "semi_major_axis_au" in catalog.columns:
        catalog = catalog.sort_values("semi_major_axis_au").reset_index(drop=True)

    # ── Step 6: Save ─────────────────────────────────────────────────────────
    catalog_path  = os.path.join(config.output_dir, config.catalog_filename)
    rejected_path = os.path.join(config.output_dir, config.rejected_filename)

    # `to_csv` will not create the directory.  Here rather than at the start,
    # so a build that fails creates nothing.
    os.makedirs(config.output_dir, exist_ok=True)
    catalog.to_csv(catalog_path, index=False, lineterminator=_CSV_LINE_END)
    say(f"\n       Catalog saved  -> {catalog_path}")
    if refs is not None:
        refs.to_csv(os.path.join(config.output_dir, REFS_FILENAME), index=False,
                    lineterminator=_CSV_LINE_END)
    info_path = os.path.join(config.output_dir, BUILD_INFO_FILENAME)
    with open(info_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(build_info(sources, links, config, refs), fh, indent=2)
        fh.write("\n")

    if not rejections.empty:
        rejections.to_csv(rejected_path, index=False, lineterminator=_CSV_LINE_END)
        say(f"       Rejections log -> {rejected_path}")

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = (datetime.now() - t0).total_seconds()
    say("\n" + "=" * 65)
    say("  OK  CATALOGING COMPLETE")
    say(f"      Entries    : {len(catalog):,}")
    say(f"      Columns    : {len(catalog.columns)}")
    say(f"      Elapsed    : {elapsed:.1f}s")

    # Diameter provenance, alongside the taxonomy provenance the run already
    # prints.  This is the number to read before comparing against a committed
    # result: two runs with the same row count but a different measured /
    # derived split are not the same population.
    if "diameter_source" in catalog.columns:
        vc = catalog["diameter_source"].value_counts()
        n_meas = int(vc.get("measured", 0))
        n_der  = int(len(catalog) - n_meas)
        say(f"      Diameter   : {n_meas:,} measured  |  {n_der:,} derived from H")
        for src, n in vc.items():
            if src == "measured":
                continue
            say(f"                   * {str(src):30s} {int(n):,}")
        if n_der:
            say("      WARN   Derived rows carry an ASSUMED albedo; mass scales as "
                "p_V**-1.5.\n"
                "          Filter on `derived_diameter_is_estimate` to get the "
                "measured-only\n"
                "          population back out of this catalog.")
    say("=" * 65)

    return catalog
