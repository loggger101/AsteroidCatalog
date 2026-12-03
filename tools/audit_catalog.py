# -*- coding: utf-8 -*-
"""Audit a built or published catalog for values that cannot be right.

    python tools/audit_catalog.py asteroid_catalog.parquet
    python tools/audit_catalog.py ./data/asteroid_catalog.csv

Two sections.  IMPOSSIBLE is `release.physical_problems`, the gate a release
must pass: any line there is a value no body can have.  SUSPECT is what the
limits cannot decide: disagreements between sources, a diameter and an H that
imply an albedo no surface has, mass sigmas as large as the mass.  Nothing in
SUSPECT is wrong for certain, and every line names rows to read.

Then two listings to eyeball: the heaviest bodies, which dominate any mass
total, and the REFERENCE BODIES, five whose sizes spacecraft or radar have
measured.  The reference list was economicspace's `verify_stage1.py` check 6
until that pipeline stopped building its own catalog; it moved here because
it is a question about the build.  It pinned literature values to three
decimals and went red on the first contract that re-chose a source, so what
it asserts now is the half that never goes stale: all five are `measured`,
i.e. H-derivation is not overwriting a measurement.

This is the audit that found the defects data contract 1.4.0 fixes, run
against the 2026-09-23 release; see CHANGELOG.md.  Read-only; no network.
"""

import argparse
import sys

import pandas as pd

from asteroid_catalog._frame import numeric as _col
from asteroid_catalog.physics import (
    _MEASURED_RECORD_CEILING,
    albedo_from_h_and_diameter, bulk_density_gcm3, density_limits, groups_of,
)
from asteroid_catalog.query import read_catalog
from asteroid_catalog.release import physical_problems


def _read(path: str) -> pd.DataFrame:
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    return read_catalog(path)


def suspects(df: pd.DataFrame):
    """(label, mask) for every check that flags a row without proving it wrong."""
    out = []
    mass = _col(df, "estimated_mass_kg")
    diam = _col(df, "diameter_km")
    h = _col(df, "absolute_magnitude_h")
    measured_d = df.get("diameter_source", pd.Series("", index=df.index)).eq("measured")
    mass_meas = df.get("mass_measured", pd.Series(False, index=df.index)).fillna(False).astype(bool)

    # A measured mass outside what its SOURCE-GIVEN class allows.  The gate
    # uses the any-class limits; this uses the class.
    src = df.get("spectral_type_source", pd.Series("", index=df.index)).isin(["source", "tholen"])
    lo, hi = density_limits(groups_of(df).where(src, "Unknown"))
    rho = pd.Series(bulk_density_gcm3(mass, diam), index=df.index)
    out.append(("measured mass outside its class's possible density",
                mass_meas & ((rho < lo) | (rho > hi))))

    # Possible, but denser than any asteroid measured: the densest is 22
    # Kalliope, 4.40 +/- 0.46 (Ferrais et al. 2022), and Kleopatra and Psyche
    # run 3.4-4.2.  A stony-iron at best, more often a mass or a diameter
    # that is off.  The same 5.0 as physics._MEASURED_RECORD_CEILING.
    out.append(("measured mass implies more than 5 g/cm3 (possible, implausible)",
                mass_meas & (rho > _MEASURED_RECORD_CEILING)))

    p = pd.Series(albedo_from_h_and_diameter(h, diam), index=df.index)
    # Inside the gate's 0.005-2.0 but beyond any surface without an H error.
    out.append(("measured diameter and H imply an albedo above 1", measured_d & (p > 1.0)))
    out.append(("measured diameter and H imply an albedo below 0.01", measured_d & (p < 0.01)))

    for stem, factor in (("diameter", 1.0), ("albedo", 2.0), ("mass", 1.0),
                         ("rotation_period", 1.0)):
        out.append((f"{stem}: sources disagree by more than {1 + factor:g}x",
                    _col(df, f"{stem}_spread") > factor))
    out.append(("diameter: sources differ by ~1000x (a unit error in one)",
                (_col(df, "diameter_spread") - 999).abs() < 5))
    out.append(("H: sources disagree by more than 1 mag", _col(df, "h_spread") > 1.0))
    out.append(("rotation period: sources differ by exactly 2x (half/double period)",
                ((_col(df, "rotation_period_spread") - 1.0).abs() < 0.02)))
    out.append(("measured mass whose sigma is half the value or more",
                mass_meas & (_col(df, "estimated_mass_sigma_kg") >= 0.5 * mass)))
    out.append(("albedo whose sigma is the value or more",
                _col(df, "albedo_sigma") >= _col(df, "albedo")))
    out.append(("no mass at all (class unknown)", mass.isna()))
    # Gaia DR4 (data contract 1.13.0): a measured class its own spectrum
    # contradicts, and a measured mass on a body Gaia's astrometry suggests
    # is binary, where the mass, and the H, may be the system's.
    if "spectral_type_gaia_agrees" in df.columns:
        out.append(("measured class contradicted by its Gaia DR4 spectrum",
                    df["spectral_type_gaia_agrees"].eq(False).fillna(False).astype(bool)))
    if "gaia_binary_candidate" in df.columns:
        out.append(("measured mass on a Gaia DR4 binary candidate (may be the system's)",
                    mass_meas & df["gaia_binary_candidate"].eq(True).fillna(False).astype(bool)))
    for stem in ("diameter", "albedo", "mass", "rotation_period"):
        col = f"{stem}_screened_out"
        if col in df.columns:
            out.append((f"{stem}: a source's value was refused (`{col}`)", df[col].notna()))
    return out


# Designation -> name.  Five bodies with a spacecraft or radar size: if any of
# them reads anything but `diameter_source == "measured"`, the derivation is
# overwriting measurements.
REFERENCE_BODIES = {"1": "Ceres", "2": "Pallas", "4": "Vesta",
                    "16": "Psyche", "433": "Eros"}


def reference_bodies(df: pd.DataFrame):
    """The reference rows, and a label per body that is missing or unmeasured."""
    if "designation" not in df.columns:
        return df.iloc[0:0], ["no designation column"]
    des = df["designation"].astype(str)
    rows = df[des.isin(REFERENCE_BODIES)]
    bad = []
    for d, name in REFERENCE_BODIES.items():
        hit = rows[rows["designation"].astype(str) == d]
        if hit.empty:
            bad.append("%s (%s) is not in the catalog" % (name, d))
        elif str(hit["diameter_source"].iloc[0]) != "measured":
            bad.append("%s diameter_source is %r, not 'measured'"
                       % (name, hit["diameter_source"].iloc[0]))
    return rows, bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("catalog", help="asteroid_catalog.csv[.gz] or .parquet")
    ap.add_argument("--examples", type=int, default=5)
    ap.add_argument("--top", type=int, default=25, help="heaviest bodies to list")
    args = ap.parse_args(argv)

    df = _read(args.catalog)
    stamp = ""
    if "pipeline_version" in df.columns and len(df):
        stamp = " (data contract %s, built %s)" % (df["pipeline_version"].iloc[0],
                                                  df.get("catalog_date", pd.Series([""])).iloc[0])
    print("%s: %s rows%s" % (args.catalog, format(len(df), ","), stamp))

    impossible = physical_problems(df)
    print("\nIMPOSSIBLE  (the release gate)")
    for line in impossible or ["none"]:
        print("  - " + line)

    print("\nSUSPECT  (read these rows)")
    des = df["designation"].astype(str) if "designation" in df.columns else df.index.astype(str)
    for label, mask in suspects(df):
        mask = mask.fillna(False).astype(bool)
        if mask.any():
            print("  - %-66s %8s   e.g. %s" % (label, format(int(mask.sum()), ","),
                                             des[mask].head(args.examples).tolist()))
    # The heaviest bodies dominate any mass total, so each release shows who
    # they are and where every number came from: the rows to eyeball first.
    if {"estimated_mass_kg", "diameter_km", "density_gcm3"} <= set(df.columns):
        top = df.assign(_m=_col(df, "estimated_mass_kg")).nlargest(args.top, "_m")
        total = _col(df, "estimated_mass_kg").sum()
        print("\nHEAVIEST %d  (share of the catalog's total mass, %.4g kg)" % (args.top, total))
        for _, r in top.iterrows():
            print("  %-10s %-14s %9.3e kg %-9s %6.3f  D %8.1f km %-9s  rho %5.2f  %-4s %s" % (
                r.get("designation", ""), str(r.get("name", ""))[:14],
                r["_m"], str(r.get("mass_provider", "") or "derived")[:9],
                r["_m"] / total, r["diameter_km"],
                str(r.get("diameter_provider", "") or r.get("diameter_source", ""))[:9],
                r["density_gcm3"], str(r.get("spectral_type", ""))[:4],
                r.get("spectral_type_source", "")))
    rows, ref_bad = reference_bodies(df)
    print("\nREFERENCE BODIES  (each must be `measured`)")
    for _, r in rows.iterrows():
        print("  %-4s %-8s D %8.3f km %-9s rho %6.3f  P %7.3f h  %-3s %s" % (
            r["designation"], str(r.get("name", ""))[:8], _num(r, "diameter_km"),
            str(r.get("diameter_provider", "") or "")[:9], _num(r, "density_gcm3"),
            _num(r, "rotation_period_h"), str(r.get("spectral_type", ""))[:3],
            r.get("diameter_source", "")))
    for line in ref_bad:
        print("  ! " + line)
    return 1 if impossible or ref_bad else 0


def _num(row, name) -> float:
    """A row's value as a float, NaN when missing, for the listing."""
    v = pd.to_numeric(pd.Series([row.get(name)]), errors="coerce").iloc[0]
    return float(v)


if __name__ == "__main__":
    sys.exit(main())
