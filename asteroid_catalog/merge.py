# -*- coding: utf-8 -*-
"""Combining the sources, and saying honestly what each contributed.

A SOURCE THAT FETCHED ROWS AND MATCHED NONE IS ALWAYS A BUG IN THAT FETCHER,
never an empty upstream table, and `merge_sources` shouts when it happens.
That is not decoration: a float-typed merge key cost NEOWISE four releases of
contributing exactly zero rows while the fetch summary reported 183,408.

ONE BODY, ONE ROW, EVERY SOURCE'S KNOWLEDGE IN IT.  Since 1.3.0:

  * every supplement row is re-keyed onto the backbone's designation before
    the join (identity.py), so a body two sources spell differently is joined,
    not duplicated or dropped;
  * duplicates are COMBINED, not culled: each column takes the first non-null
    value in completeness order, so the less complete row's data fills the
    gaps of the more complete one instead of being thrown away;
  * each measured quantity records who supplied it, how many sources report it
    and whether they agree (`MEASURED_FIELDS`).
"""

import warnings
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from ._frame import numeric
from ._log import say, warn

from .designations import _designation_key, _extract_canonical_designation
from .identity import build_alias_map, resolve_designations
from .neowise import combine_neowise_fits
from .physics import (
    ALBEDO_CEILING, ALBEDO_FLOOR, IMPLIED_ALBEDO_RANGE, albedo_from_h_and_diameter,
    bulk_density_gcm3, density_limits, groups_of, rotation_is_impossible,
    smallest_diameter_km,
)

# ─────────────────────────────────────────────────────────────────────────────
# DEDUPLICATION
# ─────────────────────────────────────────────────────────────────────────────
def deduplicate_catalog(
    df: pd.DataFrame,
    key: str = "designation",
    label: str = "catalog",
) -> pd.DataFrame:
    """
    Collapse rows that share a normalised `key` into ONE row per body,
    COMBINING them: each column takes the first non-null value, with rows
    ranked most-complete first.  The most complete row's values win wherever
    it has one, and the other rows fill its gaps rather than being discarded.
    Reports counts so the caller can see what was combined.  Idempotent, safe
    to call multiple times in the pipeline.

    Before 1.3.0 this KEPT the most complete row and dropped the rest, so a
    body listed twice lost whatever only the second listing knew.

    A measured value's sigma and provenance, and an orbit's elements and
    epoch, are one record, not gaps to fill: they all come from the row that
    supplied the value (`_keep_records_together`).

    Used in three places:
      1. inside merge_sources, per source, BEFORE the join, defends against
         source-internal duplicates (e.g. two designations of one body that
         identity.py re-keyed onto the same backbone designation)
      2. inside merge_sources, AFTER the join, catches duplicates introduced
         by designation variants between sources
      3. inside build_catalog, AFTER enrichment, final safety net before save
    """
    if df.empty or key not in df.columns:
        return df

    n_before = len(df)

    work = df.copy()
    work["_dedup_key"] = _designation_key(work[key])

    # Drop rows whose normalised key is null; they can't be safely grouped.
    null_key = work["_dedup_key"].isna()
    n_null   = int(null_key.sum())
    work     = work[~null_key]

    dup = work["_dedup_key"].duplicated(keep=False)
    n_groups = 0
    if dup.any():
        d = work[dup]
        # Most complete first, so `first()` prefers its values; `first()`
        # skips nulls, which is what makes this a combine rather than a cull.
        d = d.assign(_completeness=d.notna().sum(axis=1)).sort_values(
            "_completeness", ascending=False, kind="stable")
        combined = (d.drop(columns="_completeness")
                     .groupby("_dedup_key", sort=False, dropna=True).first()
                     .reset_index())
        _keep_records_together(d, combined)
        n_groups = len(combined)
        work = pd.concat([work[~dup], combined[work.columns]], ignore_index=True)

    work = work.drop(columns=["_dedup_key"]).reset_index(drop=True)

    n_removed = n_before - len(work) - n_null

    if n_removed > 0 or n_null > 0:
        msg = []
        if n_removed > 0:
            msg.append(f"{n_removed + n_groups:,} rows for {n_groups:,} bodies "
                       f"combined into one row each")
        if n_null > 0:
            msg.append(f"{n_null:,} row(s) dropped for null designation")
        say(f"        {label}: " + "; ".join(msg))
    else:
        say(f"     OK   {label}: no duplicates detected")

    return work


# ─────────────────────────────────────────────────────────────────────────────
# MEASURED QUANTITIES: provider, source count, agreement
# ─────────────────────────────────────────────────────────────────────────────
# Quantities more than one source measures.  For each, the merge keeps the
# value from the highest-precedence source that has one (JPL, then the
# supplements in `sources` order, as before 1.3.0), keeps THAT source's sigma
# beside it, and writes four provenance columns under the stem:
#
#   <stem>_provider      which source the value came from
#   <stem>_n_sources     how many sources report a value
#   <stem>_spread        disagreement between them: max/min - 1 for a ratio
#                        quantity, max - min (mag) for H.  0 when one source.
#   <stem>_sources_agree True when 2+ sources report it and the spread is
#                        within the tolerance below; NA with fewer than 2.
#
# WARNING:  AGREEMENT IS NOT INDEPENDENT CONFIRMATION.  The catalogs share upstream
# surveys: most JPL diameters are NEOWISE fits, and ssoBFT and MP3C both
# compile NEOWISE among others.  Two sources agreeing often means one
# measurement quoted twice.  What agreement does establish is that the
# catalogs did not garble it, and a DISagreement is always informative.
#
# The tolerances are a reading of typical catalogue precision, not fitted:
#
#   diameter 10%, albedo 25%   the accuracy of a WISE/NEOWISE thermal fit
#                              against radar and spacecraft sizes, +/-10% in
#                              diameter and +/-25% in albedo (Mainzer et al.
#                              2011, ApJ 736, 100): albedo carries roughly
#                              twice diameter's relative error, as p_V ~ 1/D^2
#   H 0.30 mag                 catalog H is systematically too bright for small
#                              bodies, by -0.4 to -0.5 mag on average at
#                              H ~ 14 and under 0.1 mag for large ones (Pravec
#                              et al. 2012, Icarus 221, 365); 0.3 separates a
#                              catalog quoting an older H from one garbling it
#   mass 25%                   published masses scatter by tens of percent
#                              (Carry 2012, Planet. Space Sci. 73, 98, where
#                              only a third of 287 densities reach 20%)
#   rotation 2%                a period is precise enough that 2% catches the
#                              half/double-period ambiguity
#
# THESE ARE POLICY THRESHOLDS, not calibrated on paired residuals (General_
# Research rc-814, rc-817, rc-818, rc-819).  Mainzer et al. report per-fit
# minima of about 10% in diameter and 20% in albedo, so albedo's 25% is a
# margin over that, and the shared NEOWISE inputs make agreement weaker
# evidence still.  What each flags as disagreeing, on the published
# data-2026-11-13 catalog's spreads (General_Research R993, domain 01
# extracted_data/r993_asteroidcatalog_screen_agreement_sensitivity.csv):
#   H 0.30 mag      6.7% of 1,563,550 pairs (0.20: 13.9%, 0.50: 1.5%); 44% at
#                   H 10-14, 24% at 14-16, 3-4% fainter than 16
#   diameter 10%    3.3% of 148,026 pairs (5%: 6.7%, 20%: 1.2%); 25% under
#                   1 km and 45% over 100 km
#   albedo 25%      61% of 146,389 pairs, median spread 31% (40%: 33%, 50%:
#                   20%): it flags most pairs, so a flag is weak signal
#   mass 25%        42% of 431 pairs, median spread 18% (50%: 26%, 100%: 11%)
#   rotation 2%     15.0% of 31,096 pairs (0.5%: 18.1%, 10%: 12.6%); 7.2%
#                   differ by a factor of 2 or more, the half/double-period
#                   ambiguity it is there to catch, and 44% over 100 h
#
# `<stem>_spread` is published so a caller can apply their own.
#
# WARNING:  PRECEDENCE PICKS AMONG POSSIBLE VALUES ONLY  (data contract 1.4.0).  Until
# 1.3.0 the first source with a value won, whatever the value was, and the
# 2026-09-23 release published a 29.7 km body at 495 g/cm3 because MP3C was
# the only source with a mass for it.  Four fields are now screened, source
# by source, BEFORE precedence applies (limits and their reasons in physics.py):
#
#   diameter_km         with the catalog's H it must imply an albedo some
#                       surface could have (IMPLIED_ALBEDO_RANGE)
#   albedo              1 or more is a fit at its ceiling (a quality policy,
#                       see physics.py), under 0.01 darker than any whole body
#                       measured
#   estimated_mass_kg   a sigma as large as the value is refused, a POLICY:
#                       it requires a strictly positive one-sigma lower
#                       bound, and says only that the interval reaches zero,
#                       not that the estimate carries no information
#                       (General_Research rc-820; at sigma >= 0.5 / 0.75 /
#                       1.0 / 1.5 / 2.0 x value the mass screen refuses 165 /
#                       55 / 49 / 46 / 46 masses, R993); a
#                       mass that puts the body outside its group's possible
#                       bulk density, with the source's own diameter and with
#                       the catalog's, is not this body's mass
#   rotation_period_h   a body 10 km or more across cannot spin faster than
#                       its equator can hold on
#
# A screened value still counts in `<stem>_n_sources` and `<stem>_spread`,
# which describe what the sources SAY; `<stem>_screened_out` names the sources
# whose value was refused.
#
# MASS PRECEDENCE IS SsODNet FIRST.  JPL is the authority on orbits and
# identity, not on masses: its SBDB `GM` covers 17 bodies, carries no
# uncertainty, and gives Hygiea and Interamnia to one significant figure (7.0
# and 5.0 km^3/s^2, i.e. 1.05e20 and 7.49e19 kg, against 8.7e19 and ~3.5e19 in
# the literature: Carry 2012's weighted averages are 8.63 +/- 0.52e19 and
# 3.28 +/- 0.45e19).  ssoBFT's mass is a weighted, outlier-rejected combination
# of every published estimate, the spacecraft masses JPL quotes included (the
# two agree to 0.2% on Ceres, Vesta, Eros and Bennu).
MEASURED_FIELDS: Dict[str, dict] = {
    "absolute_magnitude_h": {"stem": "h",               "sigma": "absolute_magnitude_h_sigma",
                             "kind": "diff",  "tolerance": 0.30},
    "diameter_km":          {"stem": "diameter",        "sigma": "diameter_sigma_km",
                             "kind": "ratio", "tolerance": 0.10,
                             "screen": "h_diameter"},
    "albedo":               {"stem": "albedo",          "sigma": "albedo_sigma",
                             "kind": "ratio", "tolerance": 0.25,
                             "screen": "albedo"},
    "estimated_mass_kg":    {"stem": "mass",            "sigma": "estimated_mass_sigma_kg",
                             "kind": "ratio", "tolerance": 0.25,
                             "screen": "density", "prefer": ["SsODNet"]},
    "rotation_period_h":    {"stem": "rotation_period", "sigma": None,
                             "kind": "ratio", "tolerance": 0.02,
                             "screen": "spin"},
}
_HELD_BACK = set(MEASURED_FIELDS) | {m["sigma"] for m in MEASURED_FIELDS.values() if m["sigma"]}

# AN ORBIT IS ONE RECORD, NOT A ROW OF GAPS.  Elements mean nothing apart from
# their epoch: a mean anomaly filled from SsODNet beside JPL's epoch 100 days
# away puts a 1-AU body 98.6 degrees from where the orbit says it is.  So a
# supplement never fills one element.  A row takes a source's whole orbit when
# it has none, or when its own lacks part of `_ORBIT_COMPLETE` and the source's
# has all of it; otherwise what the row's own orbit lacks stays missing.
# `orbit_provider` says whose orbit a row carries.  `element_epoch_timescale`
# is the source's own label, never a conversion: JPL's is TDB, and SsODNet's
# is TT on the one ssoCard read (Ceres) and blank unless ssoBFT carries it.
ORBIT_FIELDS = (
    "semi_major_axis_au", "eccentricity", "perihelion_au", "aphelion_au",
    "inclination_deg", "longitude_asc_node_deg", "arg_perihelion_deg",
    "mean_anomaly_deg", "orbital_period_yr", "mean_motion_deg_day",
    "element_epoch_jd", "element_epoch_timescale",
)
_ORBIT_COMPLETE = (
    "semi_major_axis_au", "eccentricity", "inclination_deg",
    "longitude_asc_node_deg", "arg_perihelion_deg", "mean_anomaly_deg",
    "element_epoch_jd",
)


def _keep_records_together(d: pd.DataFrame, combined: pd.DataFrame) -> None:
    """Rewrite `combined`'s dependent cells from the row their value came from.

    `d` is the duplicate rows, best first, and `combined` their `first()`,
    both keyed on `_dedup_key`; `first()` fills each column on its own, which
    is right for complementary fields and wrong for these.  Written in place.

    A sigma has no meaning without its value, so a group with no value has no
    sigma.  With no semi-major axis to anchor on, an orbit is left as `first()`
    made it; validation drops such a row.
    """
    bundles = []
    for field, spec in MEASURED_FIELDS.items():
        stem = spec["stem"]
        bundles.append((field, [spec["sigma"]] if spec["sigma"] else [],
                        [f"{stem}_{tail}" for tail in
                         ("provider", "n_sources", "spread", "sources_agree",
                          "screened_out")]))
    bundles.append((ORBIT_FIELDS[0], [], list(ORBIT_FIELDS[1:]) + ["orbit_provider"]))

    for lead, must_pair, may_pair in bundles:
        if lead not in d.columns:
            continue
        chosen = (d[d[lead].notna()].drop_duplicates("_dedup_key")
                  .set_index("_dedup_key"))
        keyed = combined["_dedup_key"].isin(chosen.index)
        for col in must_pair + may_pair:
            if col not in d.columns:
                continue
            paired = chosen[col].reindex(combined["_dedup_key"]).set_axis(combined.index)
            combined[col] = paired if col in must_pair else paired.where(keyed, combined[col])


def _adopt_whole_orbits(merged: pd.DataFrame, src_name: str) -> None:
    """Fill the row's orbit from `src_name`'s columns as one record, in place."""
    theirs = {c: f"_{c}__{src_name}" for c in ORBIT_FIELDS if f"_{c}__{src_name}" in merged.columns}
    if not theirs:
        return
    for c, src in theirs.items():
        if c not in merged.columns:
            merged[c] = pd.Series(np.nan, index=merged.index, dtype=merged[src].dtype)
    ours = [c for c in ORBIT_FIELDS if c in merged.columns]

    def complete(cols) -> pd.Series:
        """True where every `_ORBIT_COMPLETE` element has a value in `cols`."""
        if any(c not in cols for c in _ORBIT_COMPLETE):
            return pd.Series(False, index=merged.index)
        return merged[[cols[c] for c in _ORBIT_COMPLETE]].notna().all(axis=1)

    has_theirs = merged[list(theirs.values())].notna().any(axis=1)
    has_ours = merged[ours].notna().any(axis=1)
    mine_complete = complete({c: c for c in ours})
    take = has_theirs & (~has_ours | (~mine_complete & complete(theirs)))
    for c in ours:
        if c in theirs:
            merged[c] = merged[c].where(~take, merged[theirs[c]])
        else:
            merged[c] = merged[c].mask(take)     # the old orbit's cell, not theirs
    merged.loc[take, "orbit_provider"] = src_name
    merged.drop(columns=list(theirs.values()), inplace=True)

# A SPACECRAFT SHAPE MODEL'S VOLUME OUTRANKS EVERY CATALOG'S DIAMETER  (1.9.0).
# Pairing a mass with its own source's diameter (above) assumes that diameter
# is the one the mass was divided by.  For 433 Eros it is not: ssoBFT carries
# NEAR's mass (Yeomans et al. 2000) beside a 17.6 km diameter it attributes to
# Thomas et al. 2000 (Icarus 145, 348; CITATIONS.md section 3,
# General_Research rc-841), which is no volume-equivalent sphere, so the catalog
# published 2.34 g/cm3 where NEAR's own volume gives 2.67 (General_Research
# rc-174).  A body listed here takes the diameter of the sphere with its
# shape model's measured volume, D = (6 V / pi)^(1/3); its density then
# follows from mass / volume as every row's does (enrich.py).  The
# `diameter_n_sources`, `_spread` and `_sources_agree` columns still describe
# what the catalogs say.
#
# Each entry carries its volume and source, and a second route that agrees:
#   433 Eros   2503 +/- 25 km3 (Yeomans et al. 2000, Science 289, 2085), so
#              16.846 +/- 0.056 km; JPL SBDB gives 16.84 +/- 0.06 as "sphere
#              having the measured volume", and 2.67 +/- 0.03 g/cm3.
#   4 Vesta    (7.49 +/- 0.01) x 10^7 km3 from Dawn's SPC shape (Park et al.
#              2025, Nat. Astron. 9, 824, p. 830, CC BY, read), so 522.99 +/-
#              0.23 km; with its mass, 3.458 +/- 0.005 g/cm3.  JPL SBDB gives
#              522.77 +/- 0.1 km and 3.460 +/- 0.005 from the same paper.
#              SsODNet's 525.4 km is Russell et al. 2012's mean diameter.
#   101955     0.061354 +/- 0.00006 km3 from OSIRIS-REx's OLA shape (Daly et
#   Bennu      al. 2020, Sci. Adv. 6, eabd3649, Table 1, CC BY, read), so
#              0.48934 km; Daly's bulk density 1194 +/- 3 kg/m3, and the
#              catalog's mass over this volume gives 1195.  JPL SBDB's
#              0.48444 km is twice Daly's AVERAGE radius (242.22 m), not the
#              equal-volume sphere; the earlier SPC model, 0.0615 +/- 0.0001
#              km3, agrees with the volume.
#   185851     the PRIMARY of the binary, 0.337 km3 +/- 15% from Arecibo and
#   2000 DP107 Goldstone radar (Naidu et al. 2015, AJ 150, 54, Table 3, as
#              General_Research read it), so 0.863 +/- 5% km; the principal
#              extents are 0.992, 0.938 and 0.964 km, and SsODNet's 0.960 km
#              is no volume-equivalent sphere.  Second route: Naidu's primary
#              mass, 4.656e11 kg, over this volume is their 1.381 +/- 0.244
#              g/cm3; the catalog's mass, 4.62e11 kg, a primary's, gives 1.37
#              where the 0.960 km sphere gave 1.00 (General_Research rc-894).
#              JPL SBDB has no density for it.
#
# BINARIES ARE THE SYSTEM (1.18.0, the owner's decision on General_Research
# rc-895, rc-903, rc-904).  A binary's published mass is the system's, from
# the mutual orbit, so the row describes the system: its diameter is the
# sphere holding BOTH components' volumes, and its density is the system
# mass over that.  A consumer sizing the primary alone must look elsewhere.
#   617        components 106 +/- 11 and 98 +/- 10 km (Mueller et al. 2010,
#   Patroclus  Icarus 205, 505; SsODNet's 106 km is the first), 1.116e6
#              km3 +/- 22%, a 128.71 km sphere.  Second route: Grundy et al.
#              2018's system mass (Icarus 305, 198, Table 2), 1.410e18 kg,
#              gives 1.26 g/cm3, inside Mueller's 1.08 +/- 0.33; the row's
#              2.27 was the system mass over Patroclus alone.
#   90 Antiope components of equivalent radius 40.4 and 40.2 +/- 0.9 km
#              (Bartczak et al. 2014, MNRAS 443, 1802, Table 2, the SAGE
#              model SsODNet cites), 5.483e5 km3 +/- 4.7%, 101.55 km.  Second
#              route: Bartczak's own mass, 9.14e17 kg, over it is their 1.67
#              +/- 0.23; the catalog's 8.31e17 gives 1.52.
#   69230      two components of 566 +/- 71 m (Marchis et al. 2012, Icarus
#   Hermes     221, 1130, sec. 6.4.10), 0.1899 km3 +/- 27%, 0.7131 km.
#              Second route: the two spheres' AREA-equivalent diameter is
#              0.8004 km, Marchis's 0.8 km system size, which SsODNet took
#              as a volume.  Hermes's SsODNet mass is that site's PRODUCT of
#              Descamps (2008)'s mutual-event density and the 0.80 km sphere
#              (card method "Computed"), not a measurement, so it is set
#              aside (`derived_mass_from`): the measured density, 1.81 g/cm3,
#              gives the mass on the true volume, 3.44e11 kg, and the row says
#              the mass is not measured and the density is.
# Against JPL SBDB's densities, data-2026-09-29c had Eros at -12.3% (JPL
# +/- 1%), Vesta -1.4% and Bennu +0.9% (both outside JPL's sigma), and
# Ceres, Ryugu, Ida, Itokawa, Lutetia, Mathilde and Didymos within it.  Add a
# body only with its volume's citation and a second route.
SHAPE_MODEL_VOLUMES: Dict[str, dict] = {
    "433": {"volume_km3": 2503.0, "volume_sigma_km3": 25.0,
            "source": "Yeomans et al. 2000, Science 289, 2085 (NEAR)"},
    "4": {"volume_km3": 7.49e7, "volume_sigma_km3": 0.01e7,
          "source": "Park et al. 2025, Nat. Astron. 9, 824 (Dawn)"},
    "101955": {"volume_km3": 0.061354, "volume_sigma_km3": 0.00006,
               "source": "Daly et al. 2020, Sci. Adv. 6, eabd3649 (OSIRIS-REx)"},
    "185851": {"volume_km3": 0.337, "volume_sigma_km3": 0.337 * 0.15,
               "source": "Naidu et al. 2015, AJ 150, 54 (radar; the primary)"},
    # Binaries: the system, both components summed (see above).
    "617": {"volume_km3": 1116421.5, "volume_sigma_km3": 245866.8,
            "source": "Mueller et al. 2010, Icarus 205, 505 (Patroclus + Menoetius)"},
    "90": {"volume_km3": 548329.7, "volume_sigma_km3": 25976.8,
           "source": "Bartczak et al. 2014, MNRAS 443, 1802 (both SAGE components)"},
    "69230": {"volume_km3": 0.18988, "volume_sigma_km3": 0.05053,
              "source": "Marchis et al. 2012, Icarus 221, 1130 (two 566 m components)",
              "derived_mass_from": "SsODNet"},
}
SHAPE_MODEL_PROVIDER = "shape model"


def _volume_equivalent_km(volume_km3: float) -> float:
    """Diameter of the sphere holding `volume_km3`."""
    return (6.0 * volume_km3 / np.pi) ** (1.0 / 3.0)


def _apply_shape_models(merged: pd.DataFrame) -> pd.DataFrame:
    """Give each body in SHAPE_MODEL_VOLUMES its volume-equivalent diameter."""
    hit = merged["designation"].isin(list(SHAPE_MODEL_VOLUMES))
    for i in merged.index[hit]:
        entry = SHAPE_MODEL_VOLUMES[merged.at[i, "designation"]]
        d = _volume_equivalent_km(entry["volume_km3"])
        merged.at[i, "diameter_km"] = d
        if "diameter_sigma_km" in merged.columns:
            # dD/D = dV/(3V)
            merged.at[i, "diameter_sigma_km"] = d * entry["volume_sigma_km3"] / (3.0 * entry["volume_km3"])
        merged.at[i, "diameter_provider"] = SHAPE_MODEL_PROVIDER
        # A mass the source computed from a density and the OLD diameter is
        # not a measurement; with it gone the measured density sets the mass
        # on this volume (enrich._reconcile_density_and_mass).
        src = entry.get("derived_mass_from")
        if src and _provider_is(merged, "mass_provider", i, src):
            merged.at[i, "estimated_mass_kg"] = np.nan
            if "estimated_mass_sigma_kg" in merged.columns:
                merged.at[i, "estimated_mass_sigma_kg"] = np.nan
            merged.at[i, "mass_provider"] = pd.NA
            say(f"        mass: {merged.at[i, 'designation']}'s {src} mass was computed "
                f"from a density and another diameter; set aside")
    if hit.any():
        say(f"        diameter: {int(hit.sum()):,} taken from a published shape "
            f"model's volume ({merged.loc[hit, 'designation'].tolist()})")
    return merged


# ─────────────────────────────────────────────────────────────────────────────
# BODY RECORDS  (data contract 1.17.0)
# ─────────────────────────────────────────────────────────────────────────────
# What a published paper says about ONE body that the bulk sources lose.  Each
# record names the value it was written against, and is applied only while
# the source still supplies that value: a source that has since moved is a
# different input, so the record is skipped and the build warns rather than
# carrying a qualifier onto a number it was never about.  Add a body only
# with its citation.
#
# SPECTRAL_TYPE_OBSERVATIONS: the class a cited single-object spectrum gives,
# where the bulk class has no observation of its own behind it.  The rule:
# a classification published for that body from its own spectrum outranks a
# bulk-table class; `spectral_type_reference` names both, so the conflict
# stays visible.
#   2018 DT   SsODNet's M is Mahlke et al. (2022)'s scheme, and an M needs an
#             albedo this 14 m body has never had measured; its MANOS visible
#             spectrum is Q (Devogele et al. 2019, AJ 158, 196, Table 6, DCT
#             2018-02-25), which Virkki et al. (2022, PSJ 3, 222, Table 1)
#             repeat.  As M it carried p_V 0.133, 13.9 m, 3.90 g/cm3 and 0.50
#             metal; as Q it takes Q's row (General_Research rc-878).
SPECTRAL_TYPE_OBSERVATIONS: Dict[str, dict] = {
    "2018 DT": {"class": "Q", "replaces": "M",
                "reference": "Q: Devogele et al. 2019, AJ 158, 196, Table 6 (MANOS "
                             "spectrum, 2018-02-25), as Virkki et al. 2022 Table 1; "
                             "replaces M from SsODNet (Mahlke et al. 2022)"},
}

# MASS_SIGMA_LEVELS: an input mass whose stated error bar is NOT one sigma.
# Every other `estimated_mass_sigma_kg` is read as one sigma, and the mass
# screen (sigma >= value refuses it) takes it so; for a 3-sigma bar that is
# stricter than the source meant, so it can only refuse more, never admit a
# mass it should not.  Audit, 2026-12-03: the one input known to be 3 sigma.
#   41 Daphne  6.10e18 +/- 8.9e17 kg, carried by SsODNet without a confidence
#              field; Carry et al. 2019 (A&A 623, A132), Table 3: "Uncertainties
#              are given at 3 sigma" (General_Research rc-1023).
MASS_SIGMA_LEVELS: Dict[str, dict] = {
    "41": {"mass_kg": 6.10e18, "provider": "SsODNet", "level": 3,
           "reference": "Carry et al. 2019, A&A 623, A132, Table 3"},
}

# ROTATION_PERIOD_BOUNDS: a selected period that is a LIMIT, not a value.
# JPL SBDB's bulk query returns `rot_per` with no qualifier; its per-object
# record (sbdb.api, phys-par) carries the Lightcurve Database's note, and
# these three read "[lower-limit; Incomplete or inconclusive result.]" (read
# 2026-12-03), as Warner, Harris & Pravec's EMP 2021 table prints them with
# ">" (General_Research rc-1014).  Since 1.18.0 a measured point from
# another source, consistent with the bound, is published instead
# (`_set_aside_bounds`), with `rotation_period_relation` "=": SsODNet gives
# 8812 8.046 h (Sergeyev et al. 2025) and 38535 55.11 h (Durech & Hanus
# 2023).  With no such point the bound is published, marked ">", so a
# consumer can treat it as one; 66167 has none.  Other rows are not
# audited, and an empty relation there means "not known", not "=".
ROTATION_PERIOD_BOUNDS: Dict[str, dict] = {
    "8812":  {"period_h": 1.90, "provider": "JPL SBDB", "relation": ">"},
    "38535": {"period_h": 1.02, "provider": "JPL SBDB", "relation": ">"},
    "66167": {"period_h": 1.73, "provider": "JPL SBDB", "relation": ">"},
}
_BOUNDS_REFERENCE = ("Warner, Harris & Pravec, EMP 2021; JPL SBDB phys-par note "
                     "'lower-limit' (LCDB)")


def _is(value, want) -> bool:
    try:
        return bool(np.isclose(float(value), float(want), rtol=1e-6, atol=0.0))
    except (TypeError, ValueError):
        return False


def _consistent_with_bound(values: np.ndarray, rec: dict) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        if rec["relation"] == ">":
            return values >= rec["period_h"]
        return values <= rec["period_h"]


def _set_aside_bounds(merged: pd.DataFrame, V: np.ndarray, usable: np.ndarray,
                      order: List[str]) -> np.ndarray:
    """A MEASURED PERIOD OUTRANKS A KNOWN BOUND (1.18.0; the owner's decision
    on General_Research rc-1014).

    Where ROTATION_PERIOD_BOUNDS says a source's period is a limit, and
    another source gives a point consistent with it (at or above a lower
    limit), the bound is set aside for that row and the point competes by
    the usual precedence; a point that contradicts the bound is not taken.
    Without a consistent point the bound stays, and the body record marks it.
    The column `_rotation_bound_set_aside` tells the record which happened.
    """
    usable = usable.copy()
    aside = np.zeros(len(merged), dtype=bool)
    des = merged["designation"].astype(str).to_numpy()
    for d, rec in ROTATION_PERIOD_BOUNDS.items():
        if rec["provider"] not in order:
            continue
        j = order.index(rec["provider"])
        for i in np.flatnonzero(des == d):
            if not (usable[i, j] and _is(V[i, j], rec["period_h"])):
                continue
            others = usable[i].copy()
            others[j] = False
            points = others & _consistent_with_bound(V[i], rec)
            if points.any():
                usable[i] = points
                aside[i] = True
    merged["_rotation_bound_set_aside"] = aside
    return usable


def _provider_is(merged: pd.DataFrame, col: str, i, want: str) -> bool:
    if col not in merged.columns:
        return False
    v = merged.at[i, col]
    return bool(pd.notna(v)) and str(v) == want


def _apply_body_records(merged: pd.DataFrame) -> pd.DataFrame:
    """Apply SPECTRAL_TYPE_OBSERVATIONS, MASS_SIGMA_LEVELS, ROTATION_PERIOD_BOUNDS."""
    ref = pd.Series(pd.NA, index=merged.index, dtype="string")
    level = pd.Series(pd.NA, index=merged.index, dtype="Int64")
    relation = pd.Series(pd.NA, index=merged.index, dtype="string")
    bound_ref = pd.Series(pd.NA, index=merged.index, dtype="string")
    des = merged["designation"].astype(str)
    stale = []

    for d, rec in SPECTRAL_TYPE_OBSERVATIONS.items():
        for i in merged.index[des == d]:
            label = merged.at[i, "spectral_type"] if "spectral_type" in merged.columns else None
            if isinstance(label, str) and label.strip() == rec["replaces"]:
                merged.at[i, "spectral_type"] = rec["class"]
                ref.at[i] = rec["reference"]
            elif not (isinstance(label, str) and label.strip() == rec["class"]):
                stale.append(f"{d} spectral_type {label!r}")

    for d, rec in MASS_SIGMA_LEVELS.items():
        for i in merged.index[des == d]:
            ok = (_is(merged.at[i, "estimated_mass_kg"], rec["mass_kg"])
                  if "estimated_mass_kg" in merged.columns else False)
            ok = ok and _provider_is(merged, "mass_provider", i, rec["provider"])
            if ok:
                level.at[i] = rec["level"]
            else:
                stale.append(f"{d} mass")

    aside = merged.pop("_rotation_bound_set_aside") if (
        "_rotation_bound_set_aside" in merged.columns) else pd.Series(False, index=merged.index)
    for d, rec in ROTATION_PERIOD_BOUNDS.items():
        for i in merged.index[des == d]:
            if bool(aside.at[i]):
                # A measured point won over the bound: "=" says the period
                # was audited and is a value, and the reference keeps the bound.
                relation.at[i] = "="
                bound_ref.at[i] = (f"point from {merged.at[i, 'rotation_period_provider']}, "
                                   f"over {rec['provider']}'s {rec['relation']}"
                                   f"{rec['period_h']} h ({_BOUNDS_REFERENCE})")
                continue
            ok = (_is(merged.at[i, "rotation_period_h"], rec["period_h"])
                  if "rotation_period_h" in merged.columns else False)
            ok = ok and _provider_is(merged, "rotation_period_provider", i, rec["provider"])
            if ok:
                relation.at[i] = rec["relation"]
                bound_ref.at[i] = _BOUNDS_REFERENCE
            else:
                stale.append(f"{d} rotation period")

    merged["spectral_type_reference"] = ref
    merged["estimated_mass_sigma_level"] = level
    merged["rotation_period_relation"] = relation
    merged["rotation_period_reference"] = bound_ref
    if stale:
        warn(f"     ALERT  body records not applied, their input has moved: {stale}. "
             f"Re-read the source and update merge.py's tables.")
    n = int(ref.notna().sum() + level.notna().sum() + relation.notna().sum())
    if n:
        say(f"        body records: {n} applied (spectral type, mass sigma level, "
            f"rotation bound)")
    return merged


def _matrix(merged: pd.DataFrame, cols: List[str]) -> np.ndarray:
    """The named columns as one float matrix, NaN where a column is absent."""
    n = len(merged)
    return np.column_stack([
        pd.to_numeric(merged[c], errors="coerce").to_numpy(dtype="float64")
        if c in merged.columns else np.full(n, np.nan) for c in cols])


def _first(usable: np.ndarray, rank: List[int]) -> np.ndarray:
    """Per row, the column index of the first usable value in `rank` order."""
    u = usable[:, rank]
    first = u.argmax(axis=1)
    return np.where(u.any(axis=1), np.asarray(rank)[first], -1)


def _names(mask: np.ndarray, order: List[str], index=None) -> pd.Series:
    """';'-joined source names per row where `mask` is set, NA where none."""
    out = np.full(len(mask), "", dtype=object)
    for j, s in enumerate(order):
        out = np.where(mask[:, j], np.where(out == "", s, out + ";" + s), out)
    return pd.Series(out, index=index, dtype="string").replace("", pd.NA)


def _say_screened(merged: pd.DataFrame, stem: str, V: np.ndarray,
                  refused: np.ndarray, order: List[str]) -> None:
    """One progress line per screened field: what was refused, from whom."""
    if not refused.any():
        say(f"     OK   {stem}: no source value refused")
        return
    per = ", ".join(f"{s} {int(refused[:, j].sum()):,}" for j, s in enumerate(order)
                    if refused[:, j].any())
    ex = []
    for i in np.flatnonzero(refused.any(axis=1))[:5]:
        j = int(refused[i].argmax())
        ex.append(f"{merged['designation'].iat[i]} ({order[j]} {V[i, j]:.4g})")
    say(f"        {stem}: {int(refused.any(axis=1).sum()):,} bodies had a value refused "
        f"by the screens ({per}); e.g. {', '.join(ex)}")


def _resolve_measured(merged: pd.DataFrame, order: List[str]) -> pd.DataFrame:
    """Pick each measured value by precedence, and say how the sources compare.

    `merged` holds, per source S in `order`, the columns `_<field>__<S>` (and
    `_<sigma>__<S>`) left unfilled by the join.  They are consumed here.

    Fields are resolved in MEASURED_FIELDS order, and that order is load-
    bearing: the mass screen needs the resolved diameter (and each source's
    own), and the spin screen needs the diameter the mass step settled on.
    """
    n = len(merged)
    rows = np.arange(n)
    names = np.array(order + [None], dtype=object)
    groups = None                       # taxonomy group per row, when needed
    diam = None                         # per-source diameters, for mass pairing

    for field, spec in MEASURED_FIELDS.items():
        vcols = [f"_{field}__{s}" for s in order]
        scols = [f"_{spec['sigma']}__{s}" for s in order] if spec["sigma"] else []
        if not any(c in merged.columns for c in vcols):
            # A sigma with no value to belong to says nothing; do not let the
            # temporary column leak into the catalog.
            merged.drop(columns=[c for c in scols if c in merged.columns], inplace=True)
            continue
        V = _matrix(merged, vcols)
        S = _matrix(merged, scols) if scols else None
        # An infinite reading is no measurement of anything; refused here, it
        # cannot pick a provider, reach a screen or fill a derived column.
        # Screened fields name the source in `<stem>_screened_out`.
        nonfinite = np.isinf(V)
        V[nonfinite] = np.nan
        if nonfinite.any():
            say(f"        {spec['stem']}: {int(nonfinite.sum()):,} non-finite source "
                f"value(s) refused")
        if spec["kind"] == "ratio":
            V[~(V > 0)] = np.nan           # a non-positive size is no measurement
        if S is not None:
            # A sigma of 0 claims infinite precision; it means "not given"
            # (559 JPL H sigmas and 2 diameter sigmas in 2026-09-23).
            S[~(S > 0)] = np.nan
        has = ~np.isnan(V)
        count = has.sum(axis=1)
        stem = spec["stem"]
        prefer = [order.index(s) for s in spec.get("prefer", []) if s in order]
        rank = prefer + [j for j in range(len(order)) if j not in prefer]

        # ── Physical screens (physics.py) ────────────────────────────────────
        refused = np.zeros_like(has)
        own_ok = None
        screen = spec.get("screen")
        if screen and groups is None:
            groups = groups_of(merged)
        if screen == "albedo":
            refused = has & ((V >= ALBEDO_CEILING) | (V < ALBEDO_FLOOR))
        elif screen == "h_diameter":
            h_cat = numeric(merged, "absolute_magnitude_h").to_numpy("float64")
            p = albedo_from_h_and_diameter(h_cat[:, None], V)
            lo_p, hi_p = IMPLIED_ALBEDO_RANGE
            refused = has & ~np.isnan(p) & ((p < lo_p) | (p > hi_p))
        elif screen == "spin":
            _, ceiling = density_limits(groups)
            smallest = smallest_diameter_km(numeric(merged, "diameter_km"),
                                            numeric(merged, "absolute_magnitude_h"))
            refused = has & rotation_is_impossible(V, smallest[:, None], ceiling[:, None])
        elif screen == "density":
            floor, ceiling = density_limits(groups)
            no_sigma = has & (S >= V) if S is not None else np.zeros_like(has)
            d_cat = numeric(merged, "diameter_km").to_numpy("float64")
            d_own = diam[0] if diam is not None else np.full_like(V, np.nan)
            rho_own = bulk_density_gcm3(V, d_own)
            rho_cat = bulk_density_gcm3(V, d_cat[:, None])
            lo, hi = floor[:, None], ceiling[:, None]
            own_ok = (rho_own >= lo) & (rho_own <= hi)
            cat_ok = (rho_cat >= lo) & (rho_cat <= hi)
            testable = ~np.isnan(rho_own) | ~np.isnan(rho_cat)
            impossible = has & ~no_sigma & testable & ~(own_ok | cat_ok)
            refused = no_sigma | impossible

            # EVERY mass refused on density alone: the mass and the diameter
            # cannot both be right, and the one fewer sources report goes.  A
            # tie drops the mass, the less certain measurement for all but the
            # largest bodies (Carry 2012).  What this separates, measured on the
            # 2026-09-23 release: De Sitter and Atala, one MP3C mass against a
            # diameter four sources agree on (the mass goes); and six TNO
            # binaries where SsODNet and MP3C give the SYSTEM mass and MP3C
            # alone gives the PRIMARY's diameter, at implied albedos up to 1.8
            # (the diameter goes, and is derived again downstream).
            stuck = impossible.any(axis=1) & ~(has & ~refused).any(axis=1)
            # Support is the diameters still standing: one the H screen
            # refused does not vote.
            d_support = diam[1].sum(axis=1) if diam is not None else np.zeros(n)
            m_support = (has & ~no_sigma).sum(axis=1)
            drop_d = stuck & (m_support > d_support) & (diam is not None)
            if diam is not None and drop_d.any():
                # Added to what the H screen already refused, not over it.
                prev = merged["diameter_screened_out"].astype("string").fillna("")
                new = _names(diam[1] & drop_d[:, None], diam[2]).fillna("").to_numpy()
                both = (prev + ";" + new).str.strip(";")
                merged["diameter_screened_out"] = both.replace("", pd.NA).to_numpy()
            if drop_d.any():
                merged.loc[drop_d, [c for c in ("diameter_km", "diameter_sigma_km")
                                    if c in merged.columns]] = np.nan
                merged.loc[drop_d, "diameter_provider"] = pd.NA
                refused[drop_d] = no_sigma[drop_d]
                own_ok[drop_d] = False     # nothing left to pair with
                # Counted here, not off `diameter_screened_out`, which also
                # holds what the H screen refused.
                say(f"        diameter: {int(drop_d.sum()):,} dropped beside a "
                    f"better-supported mass (a binary's system mass beside its "
                    f"primary's size); e.g. "
                    f"{merged.loc[drop_d, 'designation'].head(5).tolist()}")
        usable = has & ~refused
        if field == "rotation_period_h":
            usable = _set_aside_bounds(merged, V, usable, order)
        pick = _first(usable, rank)
        at = np.maximum(pick, 0)

        merged[field] = np.where(pick >= 0, V[rows, at], np.nan)
        if S is not None:
            merged[spec["sigma"]] = np.where(pick >= 0, S[rows, at], np.nan)
        merged[f"{stem}_provider"] = pd.Series(names[pick], index=merged.index,
                                               dtype="string")
        merged[f"{stem}_n_sources"] = count.astype("int64")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)   # all-NaN rows
            hi_v, lo_v = np.nanmax(V, axis=1), np.nanmin(V, axis=1)
        spread = (hi_v / lo_v - 1.0) if spec["kind"] == "ratio" else (hi_v - lo_v)
        spread = np.where(count > 0, spread, np.nan)
        merged[f"{stem}_spread"] = spread
        agree = pd.array(np.where(count >= 2, spread <= spec["tolerance"], False),
                         dtype="boolean")
        agree[count < 2] = pd.NA
        merged[f"{stem}_sources_agree"] = agree
        if screen:
            merged[f"{stem}_screened_out"] = _names(refused | nonfinite, order).to_numpy()
            _say_screened(merged, stem, V, refused, order)

        if field == "diameter_km":
            dS = S if S is not None else np.full_like(V, np.nan)
            kept = np.where(refused, np.nan, V)     # never pair a refused diameter
            diam = (kept, has & ~refused, order, dS)
        if screen == "density" and diam is not None:
            # PUBLISH A MASS BESIDE THE DIAMETER IT WAS MEASURED WITH.  A
            # source's density is its mass over ITS diameter, and ssoBFT's
            # diameters for massive bodies are the occultation and adaptive-
            # optics ones (Eunomia 271 km, Davida 303, Europa 317), where the
            # backbone's are older radiometric fits 5-15% smaller.  Pairing
            # one catalog's mass with another's diameter is what put Eunomia
            # at 4.9 g/cm3; its own pair says 3.1.
            d_new = diam[0][rows, at]
            swap = ((pick >= 0) & own_ok[rows, at]
                    & (d_new != merged["diameter_km"].to_numpy("float64")))
            if swap.any():
                merged.loc[swap, "diameter_km"] = d_new[swap]
                if "diameter_sigma_km" in merged.columns:
                    merged.loc[swap, "diameter_sigma_km"] = diam[3][rows, at][swap]
                merged.loc[swap, "diameter_provider"] = names[pick][swap]
            say(f"        mass: {int(swap.sum()):,} published beside their own "
                f"source's diameter instead of the backbone's")

        merged.drop(columns=[c for c in vcols + scols if c in merged.columns],
                    inplace=True)
    return merged


# ─────────────────────────────────────────────────────────────────────────────
# DATA MERGER
# ─────────────────────────────────────────────────────────────────────────────
#
# Designed to scale to N sources; merge_sources, dedup and validation pick a
# new one up automatically.  What adding one takes: build.py, ADDING A SOURCE.
#
# The first non-empty source in the dict becomes the BACKBONE; remaining sources
# are merged in with an OUTER join so designations unique to any source are
# retained.  Where a designation appears in multiple sources the backbone's
# value wins and the others fill gaps (never overwrite); for MEASURED_FIELDS the
# same precedence applies and every source's value is compared as well.
def merge_sources(
    sources: Dict[str, pd.DataFrame],
    links: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    """
    Merge an arbitrary set of source DataFrames into a single catalog.

    Args:
        sources:  ordered mapping of `source_name -> DataFrame`.  The first
                  non-empty entry is treated as the backbone; the rest are
                  outer-joined supplements that fill gaps.  Each DataFrame is
                  expected to have a 'designation' column.
        links:    optional extra alias -> designation table for supplement
                  designations the backbone's own columns cannot place, from
                  `fetch_mpc_identifications`; see identity.py.

    Returns:
        Merged + deduplicated DataFrame, one row per body, with `n_sources`,
        `sources` and the MEASURED_FIELDS provenance columns; or an empty
        DataFrame if every source was empty.
    """
    say("\n  Merging sources ...")

    available = {k: v for k, v in sources.items() if v is not None and not v.empty}

    if not available:
        warn("     FAIL  No data from any source - aborting merge")
        return pd.DataFrame()

    # Normalise designation for joining.  Use the shared canonical extractor,
    # it's idempotent so re-running on an already-canonical fetcher output is a
    # no-op, and crucially it returns proper pd.NA for missing values (a naïve
    # .astype(str).str.upper() would turn pd.NA into the literal string "<NA>"
    # and create a ghost dedup key).
    for name, df in available.items():
        df = df.copy()
        if "designation" in df.columns:
            df["designation"] = _extract_canonical_designation(df["designation"])
        available[name] = df

    # First non-empty source becomes the backbone, caller controls precedence
    # via the dict insertion order.
    backbone_name = next(iter(available))
    order = list(available)
    merged = _dedup_source(available.pop(backbone_name), backbone_name)
    if "designation" not in merged.columns:
        warn(f"     FAIL  backbone {backbone_name} has no 'designation' column")
        return pd.DataFrame()
    orbit_cols = [c for c in ORBIT_FIELDS if c in merged.columns]
    merged["orbit_provider"] = pd.Series(
        np.where(merged[orbit_cols].notna().any(axis=1), backbone_name, None)
        if orbit_cols else None, index=merged.index, dtype="string")
    backbone_cols = list(merged.columns)
    merged[f"_present__{backbone_name}"] = True
    say(f"       Backbone: {backbone_name}  ({len(merged):,} rows)")

    alias_map = build_alias_map(merged)

    # Outer-join each remaining source so designations unique to that source
    # are retained.  Backbone values win; supplement values fill NaN gaps.
    for src_name, supp in available.items():
        if "designation" not in supp.columns:
            warn(f"     WARN  {src_name} has no 'designation' column - skipped in merge")
            order.remove(src_name)
            continue

        # Re-key onto the backbone BEFORE deduplicating, so two designations of
        # one body in this source collapse into one row here.
        raw_keys = supp["designation"]
        supp = supp.copy()
        supp["designation"] = resolve_designations(raw_keys, alias_map, links)
        changed = supp["designation"].fillna("") != raw_keys.fillna("")
        rekeyed = pd.Series(supp.loc[changed, "designation"].unique())
        supp = _dedup_source(supp, src_name)
        supp[f"_present__{src_name}"] = True

        # Pass every column through, INCLUDING `source_*` flags.  Every
        # fetcher tags itself with a uniquely-named flag (source_jpl,
        # source_ssodnet, source_neowise, source_akari, source_mp3c,
        # source_gaia)
        # so there's no collision risk; preserving them gives each row a
        # full provenance footprint after the merge.
        fill_cols = [c for c in supp.columns if c != "designation"]

        # Rename supp columns to avoid clobbering backbone
        supp_renamed = supp[["designation"] + fill_cols].copy()
        supp_renamed.columns = (
            ["designation"] + [f"_{c}__{src_name}" for c in fill_cols]
        )

        before_merge = len(merged)
        # How many of this source's keys the backbone already knows.  Reported
        # because it is the one number that separates "the source is fine and
        # simply overlaps" from "the source's keys join nothing"; a supplement
        # whose overlap is 0 has almost certainly built its designation wrongly,
        # and an outer join hides that by quietly adding every row as new.
        overlap = int(supp["designation"].isin(merged["designation"]).sum())
        n_rekeyed = int(rekeyed.isin(merged["designation"]).sum())
        merged = merged.merge(supp_renamed, on="designation", how="outer")
        new_rows = len(merged) - before_merge
        _adopt_whole_orbits(merged, src_name)

        for col in fill_cols:
            src_col = f"_{col}__{src_name}"
            if src_col not in merged.columns or col in _HELD_BACK:
                continue            # measured fields are resolved after the loop
            if col in merged.columns:
                merged[col] = merged[col].fillna(merged[src_col])
            else:
                merged.rename(columns={src_col: col}, inplace=True)
                continue
            merged.drop(columns=[src_col], inplace=True)

        say(f"     OK   Merged {src_name}: {len(supp):,} supplement records "
            f"({overlap:,} matched the backbone, {n_rekeyed:,} of them re-keyed "
            f"from another designation; +{new_rows:,} new entries)")
        if len(supp) and not overlap:
            warn(f"     ALERT  {src_name} matched ZERO backbone designations. "
                 f"Every one of its {len(supp):,} rows entered as a new body "
                 f"with no orbital elements, and validation will drop them "
                 f"all.  Check how fetch_* builds `designation` - a float-typed "
                 f"identifier stringifies to \"3.0\" and joins nothing.")

    # The backbone's own measured columns join the per-source set under the
    # same naming, so one routine resolves them all.
    for col in list(merged.columns):
        if col in _HELD_BACK:
            merged.rename(columns={col: f"_{col}__{backbone_name}"}, inplace=True)
    merged = _resolve_measured(merged, order)
    merged = _apply_shape_models(merged)
    merged = _apply_body_records(merged)

    present =[f"_present__{s}" for s in order]
    flags = merged[present].eq(True)
    merged["n_sources"] = flags.sum(axis=1).astype("int64")
    merged["sources"] = _names(flags.to_numpy(), order, index=merged.index)
    merged.drop(columns=present, inplace=True)

    merged = merged[_column_order(backbone_cols, list(merged.columns))]

    # Final post-merge dedup, combines any rows that still share a body.
    merged = deduplicate_catalog(merged, key="designation", label="post-merge")

    vc = merged["n_sources"].value_counts().sort_index()
    say("       Bodies by number of sources: " +
        ", ".join(f"{int(k)}: {int(v):,}" for k, v in vc.items()))
    say(f"     OK  Combined catalog: {len(merged):,} rows x {len(merged.columns)} columns")
    return merged


def _column_order(backbone_cols: List[str], cols: List[str]) -> List[str]:
    """Backbone columns where the backbone had them, each measured value
    followed by its sigma and provenance columns, then everything else in
    arrival order.  Keeps `diameter_km` beside `designation` in the CSV rather
    than pushed behind fifty supplement columns."""
    group = {}
    for field, spec in MEASURED_FIELDS.items():
        stem = spec["stem"]
        group[field] = [c for c in
                        [field, spec["sigma"], f"{stem}_provider", f"{stem}_n_sources",
                         f"{stem}_spread", f"{stem}_sources_agree",
                         f"{stem}_screened_out"]
                        if c and c in cols]
    order: List[str] = []
    for c in backbone_cols + cols:
        if c in order or c not in cols:
            continue
        owner = next((f for f, g in group.items() if c in g), None)
        order.extend(x for x in (group[owner] if owner else [c]) if x not in order)
    return order


def _dedup_source(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Per-source dedup, with the loud check for a key that killed every row."""
    n_raw = len(df)
    # NEOWISE rows are FITS, and two designations re-keyed onto one body are
    # two sets of fits of it: average them like repeat fits (214 bodies on
    # 2026-09-22, median diameter spread 14.7%) rather than letting the more
    # complete row win.  Keyed on the column, not the source's display name.
    if "neowise_n_fits" in df.columns and "designation" in df.columns:
        df = combine_neowise_fits(df)
    out = deduplicate_catalog(df, key="designation", label=name)
    # A source that arrives with rows and leaves with none has a broken
    # merge key, not an empty table, and that distinction is invisible in
    # the output: the columns still appear, filled entirely with NaN, and
    # the fetcher has already printed its success line.  NEOWISE did this
    # on every large run up to v1.1.0.  Fail loud.
    if n_raw and out.empty:
        warn(f"     ALERT  {name} fetched {n_raw:,} rows and NONE survived "
             f"keying - its `designation` column is unusable, so the whole "
             f"source is about to contribute nothing.  This is a BUG in the "
             f"{name} fetcher, not an empty upstream table.")
    return out