# -*- coding: utf-8 -*-
"""AKARI AcuA: mid-infrared diameters and albedos from a second spacecraft.

The Asteroid catalog using AKARI (AcuA) V1.0, 5,120 asteroids sized from the
AKARI/IRC all-sky survey at 9 and 18 um (May 2006 - August 2007):

    Usui, F., Kuroda, D., Mueller, T. G., et al. (2011), PASJ 63, 1117-1138,
    2011PASJ...63.1117U

WHY A SOURCE OF 5,120 BODIES IS WORTH A FETCHER.  Every other diameter in the
merge leans on NEOWISE: most JPL diameters are NEOWISE fits, and ssoBFT and
MP3C both compile NEOWISE among others (merge.py, "AGREEMENT IS NOT
INDEPENDENT CONFIRMATION").  AKARI is a different spacecraft, detector,
epoch and thermal model, so where it agrees with the others the agreement is
not one measurement quoted twice.  ssoBFT compiles AcuA too, so an AKARI /
SsODNet agreement can still be AKARI quoted twice; AKARI / NEOWISE cannot.
Measured 2026-11-30, it barely happens: one body of 5,086 (3476) has
SsODNet's diameter and albedo both equal to AKARI's to 0.05%.  AKARI's
diameters run 7% above NEOWISE's (median ratio 1.068), and 49% of the pairs
agree within 10% (CHANGELOG 0.14.0).

WHAT IS TAKEN, AND WHAT IS NOT.
  * diameter and geometric albedo, with their sigmas: AKARI's measurement.
  * NID, the number of 9 + 18 um detections, as `akari_n_detections`.
  * NOT HMAG or GPAR.  The ReadMe says both were "taken from the Asteroid
    Orbital Elements Database of the Lowell observatory" as of 2011: Lowell's
    H, not an AKARI measurement.  Imported, it would count as a source of H
    and vote in `h_sources_agree` with a decade-old copy of another catalog.

THE THERMAL MODEL IS THE STM, NOT NEATM.  The ReadMe names the Standard
Thermal Model (Lebofsky et al. 1986, Icarus 68, 239) for the uncertainties;
NEOWISE fits NEATM.  The two agree for main-belt asteroids seen near
opposition, which is nearly all of AcuA, and diverge for near-Earth objects
seen at high phase angle (Harris 1998, Icarus 131, 291).

The file is fixed-width, 77 bytes a record, laid out in ReadMe.AcuA.txt beside
it on JAXA's DARTS archive; the column specs below are copied from that
byte-by-byte description.  Terms: the ISAS Data Policy (2018-03-14), section
6: free for commercial and non-commercial use, compatible with CC BY 4.0;
credit "ISAS/JAXA" and say how the data were modified (CITATIONS.md).
"""

import gzip
import io

import numpy as np
import pandas as pd
import requests

from ._frame import coerce_numeric
from ._log import say, say_http_failure, warn

from .config import CatalogConfig
from .designations import _extract_canonical_designation

_ACUA_BASE = ("https://data.darts.isas.jaxa.jp/pub/akari/"
              "AKARI-IRC_Catalogue_AllSky_AcuA_1.0/")
_ACUA_URL = _ACUA_BASE + "AcuA_V1.txt.gz"
_ACUA_README_URL = _ACUA_BASE + "ReadMe.AcuA.txt"

# ReadMe.AcuA.txt, "Byte-by-byte Description of file: AcuA_V1.txt".  Bytes are
# 1-based and inclusive there; these are 0-based, end-exclusive.
_ACUA_COLSPECS = [
    (0, 6),     # NUMBER    A6
    (7, 25),    # NAME      A18
    (26, 36),   # PROV_DES  A10
    (37, 42),   # HMAG      F5.2   Lowell's H, not imported
    (43, 48),   # GPAR      F5.2   Lowell's G, not imported
    (49, 51),   # NID       I2
    (52, 59),   # DIAMETER  F7.2   km
    (60, 65),   # D_ERR     F5.2   km
    (66, 71),   # ALBEDO    F5.3
    (72, 77),   # A_ERR     F5.3
]
_ACUA_NAMES = ["number", "name", "prov_des", "hmag", "gpar", "nid",
               "diameter", "d_err", "albedo", "a_err"]
ACUA_RECORD_BYTES = 77
ACUA_RECORDS = 5120          # "Records" in the ReadMe's file summary

_ACUA_RENAME = {
    "diameter": "diameter_km",
    "d_err":    "diameter_sigma_km",
    "albedo":   "albedo",
    "a_err":    "albedo_sigma",
    "nid":      "akari_n_detections",
}
_ACUA_NUMERIC = ["diameter_km", "diameter_sigma_km", "albedo", "albedo_sigma",
                 "akari_n_detections"]


def parse_acua(text: str) -> pd.DataFrame:
    """AcuA_V1.txt as a frame keyed on `designation`, AKARI's values only.

    `designation` is the body's number where it has one, else its provisional
    designation (41 rows in V1.0, provisional as of 2011; identity.py re-keys
    the ones numbered since).
    """
    lines = [ln.rstrip("\r") for ln in text.split("\n") if ln.strip()]
    wide = [i for i, ln in enumerate(lines) if len(ln) > ACUA_RECORD_BYTES]
    if wide:
        # Wider than the ReadMe says means the layout moved; reading on would
        # slice every column out of the wrong bytes.
        raise ValueError(f"AcuA: {len(wide)} record(s) longer than "
                         f"{ACUA_RECORD_BYTES} bytes, e.g. line {wide[0] + 1}; "
                         f"the layout no longer matches ReadMe.AcuA.txt")
    raw = pd.read_fwf(io.StringIO("\n".join(lines)), colspecs=_ACUA_COLSPECS,
                      names=_ACUA_NAMES, dtype=str, header=None)
    number = raw["number"].str.strip().replace({"": pd.NA})
    prov = raw["prov_des"].str.strip().replace({"": pd.NA})
    df = raw[["nid", "diameter", "d_err", "albedo", "a_err"]].rename(columns=_ACUA_RENAME)
    coerce_numeric(df, _ACUA_NUMERIC)
    df.insert(0, "designation",
              _extract_canonical_designation(number.fillna(prov).astype("string")))
    # No sentinel is in V1.0 (checked 2026-11-30: every diameter and albedo is
    # positive, every albedo under 1), but a non-positive value or sigma would
    # be no measurement; blank it with its partner rather than trust it.
    for val, sig in (("diameter_km", "diameter_sigma_km"), ("albedo", "albedo_sigma")):
        bad = ~(df[val] > 0) | (df[sig] < 0)
        df.loc[bad, [val, sig]] = np.nan
        df.loc[df[sig] == 0, sig] = np.nan
    df["akari_n_detections"] = df["akari_n_detections"].astype("Int64")
    return df


def fetch_akari(config: CatalogConfig) -> pd.DataFrame:
    """
    Fetch AKARI AcuA V1.0 from JAXA's DARTS archive (~120 kB gzipped).

    Returns an EMPTY DataFrame if the archive cannot be read, like every other
    supplement.  `akari_limit` keeps the first N records (ordered by number).
    """
    say("\n  AKARI - Asteroid catalog using AKARI (AcuA V1.0, ISAS/JAXA DARTS) ...")
    try:
        r = requests.get(_ACUA_URL, timeout=config.request_timeout)
    except requests.exceptions.RequestException as exc:
        say(f"     WARN  DARTS unreachable ({type(exc).__name__})")
        say("     NOTE  AKARI not reachable - continuing without it")
        return pd.DataFrame()
    if r.status_code != 200:
        say_http_failure(r.status_code,
                         f"     WARN  DARTS answered HTTP {r.status_code} for {_ACUA_URL}")
        say("     NOTE  AKARI not reachable - continuing without it")
        return pd.DataFrame()
    try:
        text = gzip.decompress(r.content).decode("ascii")
    except (OSError, EOFError, UnicodeDecodeError) as exc:
        # An HTML error page served as 200, or a truncated gzip: an outage
        # the design tolerates, said only to a verbose run.
        say(f"     WARN  AcuA file unreadable ({type(exc).__name__}: {str(exc)[:160]})")
        say("     NOTE  AKARI not usable - continuing without it")
        return pd.DataFrame()
    try:
        df = parse_acua(text)
    except ValueError as exc:
        # The file arrived and its layout is not the ReadMe's: this parser no
        # longer matches the catalog, so it is said in a quiet run too
        # (_log.warn's rule).
        warn(f"     FAIL  AKARI AcuA layout moved - {str(exc)[:200]}; "
             f"continuing without AKARI ({_ACUA_README_URL})")
        return pd.DataFrame()

    if len(df) != ACUA_RECORDS:
        # V1.0 is a closed release; a different count means a different file.
        say(f"     WARN  AcuA has {len(df):,} records; ReadMe.AcuA.txt says "
            f"{ACUA_RECORDS:,} ({_ACUA_README_URL})")
    if config.akari_limit:
        df = df.head(int(config.akari_limit)).copy()

    df["source_akari"] = True
    say(f"     OK  {len(df):,} records fetched from AKARI AcuA "
        f"({int(df['diameter_km'].notna().sum()):,} with a diameter)")
    return df
