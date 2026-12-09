# -*- coding: utf-8 -*-
"""IMCCE SsODNet ssoBFT: best-of-literature physical properties.

Bulk-downloaded once as a ~850 MB parquet and cached, read with column
projection so the 266-column table is never materialised.

TEST COLUMN MEMBERSHIP AGAINST `schema_arrow`, NEVER `schema`.  The latter is
the PHYSICAL parquet schema, which names a nested list column by its inner
path, so `spins.period.value` reads as absent and the projection silently
drops it.
"""

import os
import time as _time
from typing import Tuple

import numpy as np
import pandas as pd
import requests

from ._frame import coerce_numeric
from ._http import write_body
from ._log import say, say_http_failure, warn

from .config import (CatalogConfig, _PY, _cache_age_days, _cache_is_fresh,
                     _resolve_cache_dir)
from .designations import _extract_canonical_designation, _looks_like_designation
from .jpl import DAYS_PER_YEAR

# ─────────────────────────────────────────────────────────────────────────────
# SsODNet ssoBFT FETCHER  (IMCCE, Solar-system Best-estimate Table)
# ─────────────────────────────────────────────────────────────────────────────
# SsODNet aggregates ~3,000 published catalogs into a single best-estimate
# table for ~1.56 M asteroids (1,563,656 bodies of data-2026-09-26 carry its
# data).  We pull the bulk Apache-Parquet file (~850 MB) ONCE per
# `cache_max_age_days` and read only the columns we need
# via pyarrow column projection so the in-memory footprint is small.
#
# Schema notes (parquet column names use dotted paths; verify against the
# cached file, not this comment).  The file of 2026-09-22 has 1,563,708 rows
# and 266 columns in 7 row groups, read from its footer on 2026-09-27, and
# carries every column in _SSODNET_WANTED; General_Research R41 counted the
# same 1,563,708 x 266.  Berthier et al. (2023) describe 591 fields for
# 1,223,984 bodies at publication; this bulk file is a subset of them.
#   Identity:  id, number, name
#   Physical:  diameter.value, diameter.error.{min,max}        (km)
#              albedo.value                                    (geometric)
#              mass.value                                      (kg)
#              density.value                                   (kg/m³ → we convert to g/cm³)
#              absolute_magnitude.H.value                      (mag)
#   Taxonomy:  taxonomy.class, taxonomy.complex
#   Orbital:   orbital_elements.{semi_major_axis,eccentricity,
#                inclination,periapsis_distance,apoapsis_distance,
#                node_longitude,periapsis_argument,mean_anomaly,
#                orbital_period}.value
#   Rotation:  spins.period.value: a LIST column (one row holds every ranked
#              solution); we take the first non-null element.
#
# WARNING:  THE IDENTITY COLUMNS WERE RENAMED (v1.0.9).  ssoBFT used to ship
# `sso_id` / `sso_number` / `sso_name`; it now ships `id` / `number` / `name`.
# Because the projection silently drops columns it cannot find, the fetcher
# went on returning 50,000 rows with NO merge key, and `merge_sources` then
# discarded the entire source with a one-line warning, for a ~500 MB download
# and every literature diameter, density and taxonomy in the catalog.  Six
# other columns drifted at the same time (perihelion → periapsis_distance,
# aphelion → apoapsis_distance, perihelion_argument → periapsis_argument,
# absolute_magnitude.value → absolute_magnitude.H.value, and the three ranked
# spin columns → one list column).
#
# The lesson: a projection that tolerates missing columns MUST still assert
# the ones it cannot work without.  `_SSODNET_REQUIRED` below does that, and
# the fetcher now fails loudly rather than returning an unmergeable frame.
#
# Documentation: https://ssp.imcce.fr/webservices/ssodnet/api/ssobft/
# Bulk file:     https://ssp.imcce.fr/data/ssoBFT-latest_Asteroid.parquet

_SSODNET_PARQUET_URL = "https://ssp.imcce.fr/data/ssoBFT-latest_Asteroid.parquet"
_SSODNET_CACHE_FILE  = "ssoBFT-latest_Asteroid.parquet"

# Columns we WANT.  Asked of pyarrow as a projection; any not present in the
# file's actual schema are silently dropped (handled below).
_SSODNET_WANTED = [
    "id", "number", "name",
    "diameter.value", "diameter.error.min", "diameter.error.max",
    "albedo.value", "albedo.error.min", "albedo.error.max",
    "mass.value", "mass.error.min", "mass.error.max",
    # NOT absolute_magnitude.H.error: 1.41 M of its 1.56 M values are exactly
    # 0.001, 0.01, 0.1, 1 or 10 (measured 2026-09-22), i.e. the precision H
    # was quoted to, not an uncertainty.  JPL's H_sigma is a fit uncertainty.
    "density.value",
    "taxonomy.class", "taxonomy.complex",
    "orbital_elements.semi_major_axis.value",
    "orbital_elements.eccentricity.value",
    "orbital_elements.inclination.value",
    "orbital_elements.periapsis_distance.value",
    "orbital_elements.apoapsis_distance.value",
    "orbital_elements.node_longitude.value",
    "orbital_elements.periapsis_argument.value",
    "orbital_elements.mean_anomaly.value",
    "orbital_elements.orbital_period.value",
    # The epoch those elements are at, and its time scale where the file says.
    # Kept as read: the ssoCard for Ceres gives TT, JPL's epochs are TDB, and
    # neither is converted to the other (merge.ORBIT_FIELDS).
    "orbital_elements.ref_epoch",
    "orbital_elements.ref_epoch_timescale",
    "absolute_magnitude.H.value",
    # Spin / rotation: ssoBFT now stores every ranked solution for a body in
    # ONE list column rather than `spins.<1..5>.period.value` scalars.  The
    # fetcher takes the first non-null element (rank order is preserved).
    "spins.period.value",
]

# Without these two the frame cannot be merged; `merge_sources` keys on
# `designation`, which is built from `number` falling back to `name`.  Losing
# them silently is the failure documented above, so the fetcher treats their
# absence as fatal for this source rather than returning a useless frame.
_SSODNET_REQUIRED = ["number", "name"]

# Read when the file has them, and not drift when it does not.  ssoBFT has
# never carried the epoch's time scale (absent from the 266-column file of
# 2026-11-30, and named missing by every release build's drift note since
# 0.13.0 asked for it), so `element_epoch_timescale` is blank for SsODNet's
# orbits, as CHANGELOG 0.13.0 says.  Counted as drift, it put a missing column
# in every build's log, and a real rename read as one more name on a line
# nobody reads any more.
_SSODNET_OPTIONAL = frozenset({"orbital_elements.ref_epoch_timescale"})


def _ssodnet_schema_match(schema_names):
    """(columns to read, wanted columns that are missing and not optional)."""
    cols = [c for c in _SSODNET_WANTED if c in schema_names]
    missing = [c for c in _SSODNET_WANTED
               if c not in schema_names and c not in _SSODNET_OPTIONAL]
    return cols, missing

_SSODNET_RENAME = {
    # Identity:
    #   number  → numeric IAU number (e.g. 1 for Ceres).  Used as our merge
    #             key (designation).  Nullable, unnumbered bodies fall back
    #             to `name`.
    #   name    → human-readable name ("Ceres").
    #   id      → IMCCE's quaero-resolved canonical identifier; for numbered
    #             asteroids this is the name string, for unnumbered it's the
    #             provisional designation.  Kept as `ssodnet_id` so a user can
    #             round-trip back to the SsODNet REST API
    #             (ssp.imcce.fr/.../ssocard/<ssodnet_id>).
    # These were sso_number / sso_name / sso_id before the 2026-08 schema
    # change; see the WARNING note above before "fixing" them back.
    "number":                                          "designation",
    "name":                                            "name",
    "id":                                              "ssodnet_id",
    "diameter.value":                                  "diameter_km",
    "albedo.value":                                    "albedo",
    "mass.value":                                      "estimated_mass_kg",
    # density: SsODNet stores SI (kg/m³).  Convert to g/cm³ in the body of the
    # fetcher (rename here just standardises the column name).
    "density.value":                                   "density_gcm3",
    "taxonomy.class":                                  "spectral_type",
    "taxonomy.complex":                                "spectral_complex",
    "orbital_elements.semi_major_axis.value":          "semi_major_axis_au",
    "orbital_elements.eccentricity.value":             "eccentricity",
    "orbital_elements.inclination.value":              "inclination_deg",
    "orbital_elements.periapsis_distance.value":       "perihelion_au",
    "orbital_elements.apoapsis_distance.value":        "aphelion_au",
    "orbital_elements.node_longitude.value":           "longitude_asc_node_deg",
    "orbital_elements.periapsis_argument.value":       "arg_perihelion_deg",
    "orbital_elements.mean_anomaly.value":             "mean_anomaly_deg",
    # IN DAYS, like JPL's `per`, and labelled years until 1.3.0.  Converted in
    # the body of the fetcher.
    "orbital_elements.orbital_period.value":           "orbital_period_yr",
    "orbital_elements.ref_epoch":                      "element_epoch_jd",
    "orbital_elements.ref_epoch_timescale":            "element_epoch_timescale",
    "absolute_magnitude.H.value":                      "absolute_magnitude_h",
    # spins.period.value handled separately below; the list is reduced to a
    # single `rotation_period_h` column.
}

_SSODNET_NUMERIC = [
    "diameter_km", "diameter_sigma_km", "albedo", "albedo_sigma",
    "estimated_mass_kg", "estimated_mass_sigma_kg", "density_gcm3",
    "semi_major_axis_au", "eccentricity", "inclination_deg",
    "perihelion_au", "aphelion_au", "longitude_asc_node_deg",
    "arg_perihelion_deg", "mean_anomaly_deg", "orbital_period_yr",
    "element_epoch_jd", "absolute_magnitude_h", "rotation_period_h",
]


def _ssodnet_cache_path(config: CatalogConfig) -> str:
    """Where the ~850 MB ssoBFT parquet is cached.

    Through `_resolve_cache_dir`, which defaults to the system temp directory
    rather than beside the CSVs, so a working copy on Google Drive does not
    round-trip half a gigabyte through Drive sync on every run.
    """
    return os.path.join(_resolve_cache_dir(config), _SSODNET_CACHE_FILE)


# The bulk download is ~850 MB from one host, and the host has bad minutes:
# the first `data-2026-09-25` publish run lost SsODNet to a single timeout
# 135 s in, with JPL, NEOWISE and MP3C all fine, and the release gate refused
# the build.  A transient failure is retried; a 4xx or a local error is not.
_SSODNET_DOWNLOAD_ATTEMPTS = 3
_SSODNET_RETRY_WAIT_S = 30.0


def _download_ssodnet_parquet(dest: str, config: CatalogConfig) -> bool:
    """Download the ssoBFT parquet to `dest`, retrying transient failures.

    Up to `_SSODNET_DOWNLOAD_ATTEMPTS` tries, waiting 30 s then 60 s between
    them.  Timeouts, dropped connections and HTTP 5xx/429 are retried; a
    4xx or anything local (a full disk, a locked file) is not, because it
    will fail the same way again.
    """
    for attempt in range(1, _SSODNET_DOWNLOAD_ATTEMPTS + 1):
        ok, retryable = _download_ssodnet_once(dest, config)
        if ok:
            return True
        if not retryable or attempt == _SSODNET_DOWNLOAD_ATTEMPTS:
            return False
        wait = _SSODNET_RETRY_WAIT_S * attempt
        say(f"     RETRY SsODNet download in {wait:.0f} s "
            f"(attempt {attempt + 1} of {_SSODNET_DOWNLOAD_ATTEMPTS})")
        _time.sleep(wait)
    return False


def _download_ssodnet_once(dest: str, config: CatalogConfig) -> Tuple[bool, bool]:
    """One streamed download attempt: (succeeded, worth retrying)."""
    retryable = False
    try:
        with requests.get(
            _SSODNET_PARQUET_URL,
            timeout=config.request_timeout,
            stream=True,
        ) as resp:
            resp.raise_for_status()
            # Leaves no `.part` behind on failure, so a retry never trips the
            # freshness check on a half-written file.
            write_body(resp, dest, "     SsODNet ssoBFT")
        return True, False
    except requests.exceptions.Timeout:
        say("     FAIL  SsODNet download timed out")
        retryable = True
    except requests.exceptions.ConnectionError as exc:
        say(f"     FAIL  SsODNet unreachable ({str(exc)[:80]})")
        retryable = True
    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else 0
        say_http_failure(code, f"     FAIL  SsODNet HTTP {code} for {_SSODNET_PARQUET_URL}")
        retryable = code >= 500 or code == 429
    except requests.exceptions.RequestException as exc:
        # A transfer cut off mid-stream (ChunkedEncodingError and kin).
        say(f"     FAIL  SsODNet download interrupted: {type(exc).__name__}")
        retryable = True
    except Exception as exc:
        say(f"     FAIL  SsODNet download error: {type(exc).__name__}: {exc}")
    return False, retryable


def _first_period(v) -> float:
    """Best-ranked rotation period from one body's spin-solution list.

    ssoBFT ships the solutions best-rank-first, so the first non-null
    positive element is the answer, which reproduces the old
    "best rank wins, lower ranks fill the gap" behaviour over a list.
    The `TypeError` arm catches a scalar arriving through a future
    schema change rather than assuming the column stays a list.
    """
    # pyarrow hands back None for absent lists and np.ndarray otherwise.
    if v is None:
        return np.nan
    try:
        for x in v:
            if x is not None and not pd.isna(x) and float(x) > 0:
                return float(x)
    except TypeError:          # scalar sneaking through a schema change
        return float(v) if pd.notna(v) else np.nan
    return np.nan


def fetch_ssodnet(config: CatalogConfig) -> pd.DataFrame:
    """
    Fetch the SsODNet ssoBFT best-estimate table.

    The bulk parquet (~850 MB) is cached at
        {cache_dir}/ssoBFT-latest_Asteroid.parquet
    (system tmp by default; see _resolve_cache_dir) and refreshed only when
    older than config.cache_max_age_days.

    Returns EMPTY DataFrame on any unrecoverable error so the rest of the
    pipeline survives unaffected.
    """
    say("\n   SsODNet ssoBFT  (ssp.imcce.fr) ...")

    # pyarrow is a declared dependency, not an optional one: the column
    # projection below is what keeps the 266-column table out of memory, and a
    # fallback that reads all of it is worse than no SsODNet (pyproject.toml).
    # Checked before the download, so a broken install does not fetch 850 MB.
    try:
        import pyarrow.parquet as pq
    except ImportError:
        warn("     FAIL  pyarrow is not installed - skipping SsODNet.  It is a "
             "dependency of asteroid-catalog; reinstall the package.")
        return pd.DataFrame()

    cache_path = _ssodnet_cache_path(config)
    if _cache_is_fresh(cache_path, config.cache_max_age_days):
        age_h = _cache_age_days(cache_path) * 24
        say(f"       Using cached parquet ({age_h:.1f} h old): {cache_path}")
    else:
        say(f"     v   Downloading bulk parquet from {_SSODNET_PARQUET_URL}")
        if not _download_ssodnet_parquet(cache_path, config):
            # A failed refresh leaves the previous file untouched (the
            # download writes to `.part` and replaces only on success), and
            # stale best-of-literature values beat losing the source, as the
            # MPC links already decide for their own cache.
            age = _cache_age_days(cache_path)
            if age is None:
                return pd.DataFrame()
            say(f"     NOTE  refresh failed - using the stale cached parquet "
                f"({age:.1f} days old)")

    # Read only the columns that actually exist in the schema (the schema does
    # drift between SsODNet releases).
    try:
        pf = pq.ParquetFile(cache_path)
        # schema_arrow, NOT schema.  The parquet PHYSICAL schema flattens a
        # list column into its inner path, so `spins.period.value` is absent
        # from pf.schema.names while present in pf.schema_arrow.names, and
        # read(columns=…) expects the arrow-level name.  Testing membership
        # against the physical schema silently drops every nested column.
        schema_names = set(pf.schema_arrow.names)
        cols, missing = _ssodnet_schema_match(schema_names)
        if missing:
            # SsODNet renames flattened columns between releases, so a few
            # misses are normal and tolerable.  Say which, at every scale:
            # the old code only spoke up when fewer than 5 columns matched,
            # which is exactly why a release that renamed the IDENTITY
            # columns (and 6 others) passed for healthy: 14 still matched.
            expected = len(_SSODNET_WANTED) - len(_SSODNET_OPTIONAL)
            say(f"     NOTE   Schema drift: {expected - len(missing)}/{expected} "
                f"columns matched, missing {missing}")
        absent_required = [c for c in _SSODNET_REQUIRED if c not in schema_names]
        if absent_required:
            warn(f"     FAIL  ssoBFT schema is missing the merge key(s) "
                 f"{absent_required} - cannot build `designation`, so every "
                 f"row would be dropped at merge time.  Skipping SsODNet.")
            say("         Inspect the real schema and update "
                "_SSODNET_WANTED / _SSODNET_RENAME:")
            say(f"         {_PY} -c \"import pyarrow.parquet as pq; "
                f"print(pq.ParquetFile(r'{cache_path}').schema_arrow.names)\"")
            return pd.DataFrame()
        df = pf.read(columns=cols).to_pandas()
    except Exception as exc:
        say(f"     FAIL  Parquet read failed: {type(exc).__name__}: {exc}")
        return pd.DataFrame()

    if df.empty:
        say("     WARN  Parquet returned 0 rows")
        return pd.DataFrame()

    # Cap to config.ssodnet_limit so SsODNet doesn't dominate small runs.
    # NB: full table is ~1.56 M rows; trimming here keeps merge / dedup fast.
    # IMPORTANT: sort by `number` ASC first so a small-N run gets the LOWEST
    # IAU numbers (Ceres=1, Pallas=2, Juno=3, Vesta=4, …), the most famous
    # bodies, rather than whatever arbitrary order the parquet stores rows in.
    # Unnumbered bodies (number = NaN) are sorted to the end via na_position.
    #
    # This silently stopped working when the column was renamed from
    # `sso_number`: the guard skipped the sort, and the run took an arbitrary
    # 50,000 rows starting around asteroid 367488 instead of Ceres.  The sort
    # key is required now, so the guard cannot silently no-op again.
    if config.ssodnet_limit and len(df) > config.ssodnet_limit:
        df = df.sort_values("number", ascending=True, na_position="last")
        df = df.head(config.ssodnet_limit).copy()
        say(f"        Truncated to first {config.ssodnet_limit:,} rows by number ASC")

    # Reduce the ranked spin solutions to a single rotation_period_h column.
    # ssoBFT used to expose them as `spins.<1..3>.period.value` scalars and now
    # ships ONE list column holding every solution for the body, best rank
    # first.  Take the first non-null element; same "best rank wins, lower
    # ranks fill the gap" behaviour as before, expressed over a list.
    if "spins.period.value" in df.columns:
        df["rotation_period_h"] = df["spins.period.value"].apply(_first_period)
        df = df.drop(columns=["spins.period.value"])

    # Derive a scalar sigma from each asymmetric (min, max) error pair before
    # we drop the dotted columns.  Average is a reasonable scalar uncertainty.
    # Every value that has a sigma carries it, because the merge keeps a value
    # and its sigma together: a diameter from one catalog must not end up
    # beside another catalog's error bar.
    for stem, sigma_col in (("diameter", "diameter_sigma_km"),
                            ("albedo", "albedo_sigma"),
                            ("mass", "estimated_mass_sigma_kg")):
        lo, hi = f"{stem}.error.min", f"{stem}.error.max"
        if {lo, hi}.issubset(df.columns):
            df[sigma_col] = (df[lo].astype("float64").abs()
                             + df[hi].astype("float64").abs()) / 2.0
            df = df.drop(columns=[lo, hi])

    df = df.rename(columns=_SSODNET_RENAME)

    # Designation: prefer `number` (numbered → "1"), fall back to `name`
    # (provisional designations / unnumbered).
    # IMPORTANT: `number` is int64 in the parquet but pandas casts to float64
    # whenever NaN is present (unnumbered bodies), which would stringify "1" as
    # "1.0".  Cast to the nullable Int64 dtype first so the str() round-trip
    # gives us the bare integer form JPL uses.
    if "designation" in df.columns:
        try:
            df["designation"] = df["designation"].astype("Int64").astype("string")
        except (TypeError, ValueError):
            df["designation"] = df["designation"].astype("string")
        # Fill unnumbered rows from sso_name
        if "name" in df.columns:
            df["designation"] = df["designation"].where(
                df["designation"].notna() & (df["designation"].astype("string") != "<NA>"),
                df["name"].astype("string"),
            )
    elif "name" in df.columns:
        df["designation"] = df["name"]

    if "designation" in df.columns:
        df["designation"] = _extract_canonical_designation(df["designation"])

    # SsODNet density is in kg/m³, convert to g/cm³ to match the pipeline schema.
    if "density_gcm3" in df.columns:
        df["density_gcm3"] = pd.to_numeric(df["density_gcm3"], errors="coerce") / 1000.0

    coerce_numeric(df, _SSODNET_NUMERIC)

    # ssoBFT's orbital period is in days, the same as JPL's.
    if "orbital_period_yr" in df.columns:
        df["orbital_period_yr"] = df["orbital_period_yr"] / DAYS_PER_YEAR

    # `name` must stay an IAU NAME.  ssoBFT fills it with the provisional
    # designation for every unnamed body, and because the merge fills gaps,
    # that went straight into JPL's empty `name` cells: 1,537,189 unnamed
    # bodies read as named in the 2026-08-11 build, against 26,520 real names.
    # The designation is not lost; it is the row's key, and `ssodnet_id`.
    if "name" in df.columns:
        df["name"] = df["name"].astype("string").mask(_looks_like_designation(df["name"]))

    # If aphelion / perihelion are missing but a & e are present, derive them, 
    # cheap and helps with validator coverage.
    if {"semi_major_axis_au", "eccentricity"}.issubset(df.columns):
        if "perihelion_au" not in df.columns or df["perihelion_au"].isna().all():
            df["perihelion_au"] = df["semi_major_axis_au"] * (1 - df["eccentricity"])
        if "aphelion_au" not in df.columns or df["aphelion_au"].isna().all():
            df["aphelion_au"] = df["semi_major_axis_au"] * (1 + df["eccentricity"])

    df["source_ssodnet"] = True
    say(f"     OK  {len(df):,} records ingested from SsODNet ssoBFT "
        f"({len(df.columns)} columns)")
    return df
