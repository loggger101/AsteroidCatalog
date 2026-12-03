# -*- coding: utf-8 -*-
"""Derived composition columns, from taxonomy alone.

EVERYTHING HERE IS A LOOKUP KEYED ON A TAXONOMY CLASS, and there are ~76 of
them across ~1.55 M rows, so every pass goes through `_by_distinct`.  Written
per row it was ~19 million calls to produce ~800 answers.
"""

import numpy as np
import pandas as pd

from ._frame import flag, numeric
from ._log import say

from .derive import _albedo_for_derivation
from .physics import (
    ALBEDO_CEILING, ALBEDO_FLOOR, ICY_COMPOSITION_AU, OUTER_SOLAR_SYSTEM_AU,
    OUTER_SOLAR_SYSTEM_CLASS,
    albedo_from_h_and_diameter, bulk_density_gcm3, density_limits,
    diameter_from_mass_km, sphere_volume_m3,
)
from .gaia_taxonomy import agreement as gaia_agreement
from .gaia_taxonomy import in_domain as gaia_in_domain
from .gaia_taxonomy import source_label as gaia_source_label
from .mineralogy import phases_detailed_json, phases_json
from .taxonomy import (
    TAXONOMY_COMPOSITION, _BLANK_CLASSES, _bus_demeo_case, _by_distinct,
    composition_key, pgm_enrichment_for_type, split_x_by_albedo,
    x_split_albedo_range,
)

# The TAXONOMY_COMPOSITION fields copied into every row as `comp_<field>`.
# `minerals` and `notes` are included because for a mining-profitability
# pipeline the dominant minerals + the literature note are first-class
# outputs; a user looking at one row wants to know what's actually there.
# `comp_class` (1.6.0) names the row they were read from, which is not always
# the label: D past Jupiter, and P, M or E for an X or Xc with an albedo.
_COMP_FIELDS = [
    "group", "composition", "minerals", "notes",
    "density_est_gcm3",
    "metal_fraction", "silicate_fraction", "carbon_fraction", "ice_fraction",
]


# ─────────────────────────────────────────────────────────────────────────────
# COMPOSITION ENRICHMENT
# ─────────────────────────────────────────────────────────────────────────────
def enrich_composition(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add composition columns derived from the spectral taxonomy lookup table.

    Steps:
      1. Normalise spectral_type strings  (Title-case, strip blank-ish values).
      2a. Where spectral_type is absent, fall back to spectral_type_tholen.
      2a'. From 4.6 AU out, an untyped body is D, from its orbit (1.4.0).
      2b. Where it's STILL absent, infer a coarse type from geometric albedo.
      2c. Where there is no measured albedo either, fall back to the albedo
          ASSUMED when the diameter was derived from H (v1.1.0).
          A `spectral_type_source` column records provenance:
            • "source"         → arrived from a fetcher (JPL spec_B, SsODNet
                                 taxonomy.class, MP3C taxonomy, …)
            • "tholen"         → filled from spectral_type_tholen (step 2a)
            • "gaia_placeholder" → read from the body's Gaia DR4 spectrum by
                                 this package's placeholder classifier
                                 (step 2a'', gaia_taxonomy.py); "gaia_dr4"
                                 once the DR4 taxonomy paper's map is in
            • "orbit"          → D, for an untyped Trojan or beyond (2a')
            • "albedo"         → inferred from measured albedo (step 2b)
            • "albedo_assumed" → inferred from the assumed albedo behind an
                                 H-derived diameter (step 2c), the weakest
                                 class, and the bulk of a default v1.1.0 run
            • "unknown"        → still missing after every fallback
      3. Look up TAXONOMY_COMPOSITION fields for each type → `comp_*` cols,
         D past 5.5 AU, and P, M or E for an X or Xc with an albedo (1.6.0);
         `comp_class` records the row.
      4/5. Density and mass, so that mass = density × volume in every row:
         a measured mass sets the density; failing that a source density
         within its class's possible range; failing that the class estimate.
         An H-derived diameter a measured mass refutes is re-derived from the
         mass.  `density_measured` and `mass_measured` track provenance.
    """
    say("\n  Enriching composition data ...")
    df = df.copy()
    _classify(df)
    _check_against_gaia(df)
    limits_group = _add_composition(df)
    _reconcile_density_and_mass(df, limits_group)
    return df


def _normalise_type(t):
    """One spectral type in Bus-DeMeo capitalisation, or NA.

    First letter upper, rest lower, so "sq" and "SQ" both become "Sq" and
    meet the taxonomy tables' keys. Run through `_by_distinct`, so it is
    called once per class rather than once per row.
    """
    if pd.isna(t) or not isinstance(t, str):
        return pd.NA
    t = t.strip()
    return _bus_demeo_case(t) if t not in _BLANK_CLASSES else pd.NA


def _class_from_albedo(p: pd.Series) -> np.ndarray:
    """Coarse spectral-type inference from geometric albedo.

    Checked 1.4.0 against the 65,159 bodies of the 2026-09-23 release that
    carry both a source class and a measured albedo.  Split at 0.10, C versus
    stony is right for 84.0% (the best split, 0.13, reaches 85.2%; both are
    this catalog's own check over those bodies, not a published accuracy).
    0.10 is a coarse fallback convention, not a taxonomy boundary: Trilling et
    al. (2010, AJ 140, 770; arXiv:1007.1009 printed p. 7) describe C asteroids
    as generally below 0.10 and S above 0.15, which leaves 0.10-0.15 unassigned
    and does not make every brighter body S.  The third bucket, p >= 0.35 ->
    V, was right for 22%: 916 of 4,191 such bodies are V and 2,473 are
    S-complex, and V carries basaltic crust's metal fraction and a 0.2x
    PGM factor.  Bright bodies are S now.
    """
    return np.where(p < 0.10, "C", "S")     # dark → carbonaceous, else stony


def _classify(df: pd.DataFrame) -> None:
    """Steps 1-2c: fill `spectral_type` and `spectral_type_source`, in place."""
    # ── 1. Normalise spectral_type ────────────────────────────────────────────
    if "spectral_type" not in df.columns:
        df["spectral_type"] = pd.NA

    df["spectral_type"] = (df["spectral_type"].astype(str).str.strip()
                           .replace(dict.fromkeys(_BLANK_CLASSES, pd.NA)))
    df["spectral_type"] = _by_distinct(df["spectral_type"], _normalise_type)
    df["spectral_type_source"] = np.where(df["spectral_type"].notna(), "source", "unknown")

    # ── 2a. Fall back to Tholen classification where Bus-DeMeo is missing ────
    # JPL (`spec_T`) supplies Tholen; we hold it in
    # `spectral_type_tholen`.  Most Tholen letters (S, C, X, V, …) overlap with
    # Bus-DeMeo directly; the Tholen-only ones (M, E, P, F, G) are now in
    # TAXONOMY_COMPOSITION too, so the lookup at step 3 handles them uniformly.
    if "spectral_type_tholen" in df.columns:
        tholen = _by_distinct(df["spectral_type_tholen"], _normalise_type)
        fill_mask = df["spectral_type"].isna() & tholen.notna()
        df.loc[fill_mask, "spectral_type"]        = tholen[fill_mask]
        df.loc[fill_mask, "spectral_type_source"] = "tholen"
        n_thol = int(fill_mask.sum())
        if n_thol:
            say(f"       Spectral type filled from Tholen for {n_thol:,} entries")

    # ── 2a''. A class read from the body's own Gaia DR4 spectrum (1.13.0) ──
    # After every class a source gave, before every inference from an orbit
    # or an albedo: it reads this body's spectrum, and cross-validated it
    # beats the albedo rule on the bodies that have both (gaia_taxonomy.py,
    # gaia_class_model.MODEL["metrics"]).  Labelled by its classifier,
    # "gaia_placeholder" until the DR4 taxonomy paper's map replaces it.
    # Only inside 4.6 AU (gaia_taxonomy.in_domain): beyond, the orbit rule
    # below types the body, as before.
    if "gaia_spectral_class" in df.columns:
        g = df["gaia_spectral_class"].astype("string").str.strip()
        g = g.where(~g.isin(_BLANK_CLASSES))
        a_au = df.get("semi_major_axis_au", pd.Series(np.nan, index=df.index))
        gaia_mask = df["spectral_type"].isna() & g.notna() & gaia_in_domain(a_au)
        df.loc[gaia_mask, "spectral_type"] = g[gaia_mask]
        clf = (df["gaia_spectral_classifier"] if "gaia_spectral_classifier" in df.columns
               else pd.Series(pd.NA, index=df.index))
        df.loc[gaia_mask, "spectral_type_source"] = clf[gaia_mask].map(gaia_source_label)
        n_gaia = int(gaia_mask.sum())
        if n_gaia:
            say(f"       Spectral type from the Gaia DR4 spectrum for {n_gaia:,} entries")

    # ── 2a'. From the Trojans out, the orbit says more than the albedo ─────
    # The albedo inference below reads a bright surface as basalt (V) or stone
    # (S), which is right in the main belt and wrong past Jupiter, where a
    # bright surface is fresh ICE.  In the 2026-09-23 release it typed Pluto,
    # Haumea, Makemake and Sedna as V (2.9 g/cm3, 90% silicate, PGM-depleted
    # basaltic crust) and Quaoar and Gonggong as S, and gave all 8,127 H-sized
    # TNOs and Centaurs a main-belt C.  Every body from the Trojans out
    # (physics.OUTER_SOLAR_SYSTEM_AU) with no classification from a source now
    # takes D, the table's ice- and organic-rich outer-Solar-System class and
    # the Trojans' commonest, labelled "orbit".  A class a source measured is
    # never overridden.
    if "semi_major_axis_au" in df.columns:
        a_au = pd.to_numeric(df["semi_major_axis_au"], errors="coerce")
        outer = df["spectral_type"].isna() & (a_au > OUTER_SOLAR_SYSTEM_AU)
        df.loc[outer, "spectral_type"] = OUTER_SOLAR_SYSTEM_CLASS
        df.loc[outer, "spectral_type_source"] = "orbit"
        if int(outer.sum()):
            say(f"       Spectral type {OUTER_SOLAR_SYSTEM_CLASS} from the orbit "
                f"(a > {OUTER_SOLAR_SYSTEM_AU} AU) for {int(outer.sum()):,} entries")

    # ── 2b. Infer from albedo where type is still missing ────────────────────
    if "albedo" in df.columns:
        alb = pd.to_numeric(df["albedo"], errors="coerce")
        infer_mask = df["spectral_type"].isna() & alb.notna()
        df.loc[infer_mask, "spectral_type"]        = _class_from_albedo(alb[infer_mask])
        df.loc[infer_mask, "spectral_type_source"] = "albedo"
        n_inf = int(infer_mask.sum())
        if n_inf:
            say(f"       Spectral type inferred from albedo for {n_inf:,} entries")

    # ── 2c. Infer from the albedo ASSUMED when the diameter was derived ──────
    # Separate from 2b and separately labelled, because the input is an
    # assumption rather than a measurement.  It exists so a derived body's size
    # and its composition rest on the SAME assumption instead of contradicting
    # each other; see the note in derive_missing_diameters().  Without this the
    # 1.4 M H-derived bodies would all land on TAXONOMY_COMPOSITION["Unknown"],
    # whose fractions are None, so they would carry no density, no mass, and be
    # skipped by Stage 4 for having no mass at all.
    assumed = numeric(df, "albedo_assumed_for_diameter")

    # A MEASURED diameter with no albedo and no class had nothing to infer
    # from, landed on Unknown, and carried no mass (27 bodies in 2026-09-23).
    # The albedo its orbit bin assumes for everyone else stands in, under the
    # same weakest label.
    measured_alb = numeric(df, "albedo") > 0
    gap = df["spectral_type"].isna() & assumed.isna() & ~measured_alb
    if gap.any() and "semi_major_axis_au" in df.columns:
        cols = ["semi_major_axis_au"] + [c for c in ("is_neo",) if c in df.columns]
        orbit_p, _ = _albedo_for_derivation(df.loc[gap, cols])
        assumed = assumed.where(~gap, orbit_p)

    assume_mask = df["spectral_type"].isna() & assumed.notna()
    df.loc[assume_mask, "spectral_type"]        = _class_from_albedo(assumed[assume_mask])
    df.loc[assume_mask, "spectral_type_source"] = "albedo_assumed"
    n_ass = int(assume_mask.sum())
    if n_ass:
        say(f"       Spectral type inferred from the ASSUMED albedo for "
            f"{n_ass:,} entries (H-derived diameters, and measured ones "
            f"with no albedo)")


def _check_against_gaia(df: pd.DataFrame) -> None:
    """`spectral_type_gaia_agrees`: a measured class against its Gaia spectrum.

    The catalog's `<stem>_sources_agree` columns compare numbers; this is the
    one for a class.  NA unless a source measured the class and Gaia committed
    one too (gaia_taxonomy.agreement).  Nothing is overridden: a disagreement
    is said, not settled.
    """
    if "gaia_spectral_class" not in df.columns:
        return
    agree = gaia_agreement(df["spectral_type"], df["spectral_type_source"],
                           df["gaia_spectral_class"])
    df["spectral_type_gaia_agrees"] = agree
    n = int(agree.notna().sum())
    if n:
        say(f"       Measured class against its Gaia spectrum: {int(agree.sum()):,} of "
            f"{n:,} agree; {n - int(agree.sum()):,} disagree "
            f"(`spectral_type_gaia_agrees`)")


def composition_classes(df: pd.DataFrame):
    """(comp_class, limits_group): the TAXONOMY_COMPOSITION row each body's
    composition is read from, and the group its MEASUREMENTS are judged by.

    The row is the class's, except past Jupiter, where it is D whatever the
    label (physics.ICY_COMPOSITION_AU), and for an X or Xc with a measured
    albedo, which takes P, M or E (taxonomy.X_SPLIT_BOUNDS).  The group is the
    row's BEFORE the albedo split: which of P, M or E an X-type is, is this
    function's inference, and an inference is not grounds to refuse a
    measured mass or density (see `_reconcile_density_and_mass`).  Reads
    `spectral_type` as `_classify` leaves it, so a built catalog works too.
    """
    key = _row_keys(df)
    limits_group = key.map({k: v["group"] for k, v in TAXONOMY_COMPOSITION.items()})
    return split_x_by_albedo(key, numeric(df, "albedo")), limits_group


def _row_keys(df: pd.DataFrame) -> pd.Series:
    """Each row's TAXONOMY_COMPOSITION key before the albedo split."""
    label = df["spectral_type"]
    if "semi_major_axis_au" in df.columns:
        icy = pd.to_numeric(df["semi_major_axis_au"], errors="coerce") > ICY_COMPOSITION_AU
        label = label.where(~icy, OUTER_SOLAR_SYSTEM_CLASS)
    return _by_distinct(label, composition_key).astype(object)


def _add_composition(df: pd.DataFrame) -> pd.Series:
    """Steps 3-3b: the `comp_*` columns, looked up on each row's class.

    Returns the group each row's measurements are judged by
    (`composition_classes`).
    """
    # ── 3. Look up composition fields ────────────────────────────────────────
    # One factorisation of the row key, nine columns read off it.  The
    # codes are identical for every field, so factorising once and indexing
    # nine times is nine passes of C-level take instead of nine of `.apply`.
    comp_key, limits_group = composition_classes(df)
    df["comp_class"] = comp_key
    n_split = int(comp_key.ne(_row_keys(df)).sum())
    if n_split:
        say(f"       X-complex by albedo: {n_split:,} X/Xc bodies take P, M or E")
    # 1.15.0: how firmly.  The class at albedo -/+ 1 sigma, "P-M" where the
    # interval crosses a cut (General_Research rc-995); the class read is
    # unchanged.  Empty for every row the split does not touch.
    sigma = df["albedo_sigma"] if "albedo_sigma" in df.columns else pd.Series(
        np.nan, index=df.index)
    df["comp_class_albedo_range"] = x_split_albedo_range(
        _row_keys(df), numeric(df, "albedo"), sigma)
    n_cross = int(df["comp_class_albedo_range"].str.contains("-", na=False).sum())
    if n_split:
        say(f"       ... of which {n_cross:,} have an albedo interval that crosses "
            f"a P/M/E cut (`comp_class_albedo_range`)")
    codes, uniques = pd.factorize(comp_key, use_na_sentinel=False)
    entries = [TAXONOMY_COMPOSITION[u] for u in uniques]
    for field in _COMP_FIELDS:
        vals = np.empty(len(entries), dtype=object)
        for i, entry in enumerate(entries):
            vals[i] = entry[field]
        # `.infer_objects()` for the reason `_by_distinct` documents at length:
        # several of these fields are floats-with-`None`, and `.apply()` would
        # have handed back float64/NaN rather than object/None.
        df[f"comp_{field}"] = pd.Series(vals[codes], index=df.index).infer_objects()

    # ── 3a. Mineral phases (data contract 1.7.0) ─────────────────────────────
    # How much of each mineral the class holds, as compact JSON, read off the
    # same row as every other `comp_*` column.  mineralogy.py is the table;
    # the four coarse fractions above are unchanged and the phases of each
    # group add back to them.  Missing (None) for Unknown.
    df["comp_phases"] = _by_distinct(comp_key, phases_json)
    # 1.8.0: the same, with the alloy and the sulfides resolved into the
    # minerals they are, and the phosphates and CAI oxides named.  A new
    # column rather than a new `comp_phases`, so nothing a 1.7.0 reader
    # reads moves.
    df["comp_phases_detailed"] = _by_distinct(comp_key, phases_detailed_json)

    # ── 3b. PGM enrichment factor (v1.0.4) ────────────────────────────────────
    # Per-spectral-type multiplier applied to platinum-group-metal yields
    # in Module 2's "nickel-iron" mineral.  Differentiated bodies (M-type
    # cores) ~2× the iron-meteorite baseline; basaltic-crust fragments
    # (V-type) ~0.2×; chondritic metal 1.2-1.9× (1.9.0).  See
    # PGM_ENRICHMENT_BY_TYPE for the table.
    df["comp_pgm_enrichment"] = _by_distinct(comp_key, pgm_enrichment_for_type)
    n_enriched  = int((df["comp_pgm_enrichment"] > 1.0).sum())
    n_depleted  = int((df["comp_pgm_enrichment"] < 1.0).sum())
    if n_enriched or n_depleted:
        say(f"       PGM enrichment: {n_enriched:,} enriched (>1x)  |  "
            f"{n_depleted:,} depleted (<1x)  |  rest baseline (1x)")
    return limits_group


def _reconcile_density_and_mass(df: pd.DataFrame, limits_group=None) -> None:
    """Steps 4/5: density, mass and diameter made to agree, in place.

    Until 1.3.0 these were three independent columns: a measured mass from
    one catalog, a diameter from another and a density from a third (or from
    the class table), so `estimated_mass_kg` was not `density_gcm3` times the
    volume in 464 rows of the 2026-09-23 release.  Now, in every row,

        estimated_mass_kg == density_gcm3 * pi/6 * diameter_km**3 * 1e12

    and whichever of the three was measured determines the others:

        measured mass             density = mass / volume
        measured density, no mass mass = density * volume
        neither                   density = the class estimate, mass follows

    `density_measured` is True only when the density rests on measurements
    alone: a measured mass over a measured diameter, or a source's density.

    `limits_group` is the group each row's measurements are judged by
    (`composition_classes`); `comp_group` when not given.
    """
    if limits_group is None:
        limits_group = df["comp_group"]
    mass_src = numeric(df, "estimated_mass_kg")
    rho_src = numeric(df, "density_gcm3")
    rho_est = numeric(df, "comp_density_est_gcm3")
    diam = numeric(df, "diameter_km")
    estimate = flag(df, "derived_diameter_is_estimate")

    # A MEASUREMENT is judged against the class a SOURCE gave, never against
    # one this function inferred from an albedo: an inference is not grounds
    # to overrule a measurement.  A source density outside its group's
    # possible range (physics.py) is dropped; SsODNet carries Ch-types at
    # 4.8-5.2 g/cm3, P-types at 5.3 and a D-type at 6.3.
    sourced = df["spectral_type_source"].isin(["source", "tholen"])
    lo_m, hi_m = density_limits(limits_group.where(sourced, "Unknown"))
    bad_rho = rho_src.notna() & ~((rho_src >= lo_m) & (rho_src <= hi_m))
    rho_src = rho_src.mask(bad_rho)

    # AN ESTIMATE A MEASUREMENT REFUTES IS REPLACED.  A measured mass beside
    # a diameter DERIVED from H and an assumed albedo puts the body outside
    # the density its class allows: 2003 QY90 was a 257 km body of 5.2e17 kg,
    # 0.06 g/cm3, because a binary's H is two bodies' light and the Centaur/
    # TNO albedo bin is too dark for it.  The mass is the measurement, so the
    # diameter is re-derived from it at the class's density, labelled
    # "derived_mass".  If even that needs an albedo no surface has, the mass
    # cannot belong to this body and is dropped instead.
    lo_c, hi_c = density_limits(limits_group)
    rho_md = pd.Series(bulk_density_gcm3(mass_src, diam), index=df.index)
    refuted = mass_src.notna() & estimate & ~((rho_md >= lo_c) & (rho_md <= hi_c))
    d_from_m = pd.Series(diameter_from_mass_km(mass_src, rho_est), index=df.index)
    h = numeric(df, "absolute_magnitude_h")
    p_implied = pd.Series(albedo_from_h_and_diameter(h, d_from_m), index=df.index)
    possible = (p_implied >= ALBEDO_FLOOR) & (p_implied < ALBEDO_CEILING)
    fits = refuted & (d_from_m > 0) & (p_implied.isna() | possible)
    if fits.any():
        diam = diam.where(~fits, d_from_m)
        df["diameter_km"] = diam
        df.loc[fits, "diameter_source"] = "derived_mass"
        if "albedo_assumed_for_diameter" in df.columns:
            df.loc[fits, "albedo_assumed_for_diameter"] = np.nan
    unfit = refuted & ~fits
    if unfit.any():
        mass_src = mass_src.mask(unfit)
        # The sigma was the dropped measurement's, not the derived mass's.
        if "estimated_mass_sigma_kg" in df.columns:
            df.loc[unfit, "estimated_mass_sigma_kg"] = np.nan
        if "mass_screened_out" in df.columns and "mass_provider" in df.columns:
            prov = df["mass_provider"].astype("string")
            old = df["mass_screened_out"].astype("string")
            df["mass_screened_out"] = old.where(
                ~unfit, (old.fillna("") + ";" + prov).str.strip(";"))
            df.loc[unfit, "mass_provider"] = pd.NA

    mass_measured = mass_src.notna()
    vol_m3 = pd.Series(sphere_volume_m3(diam), index=df.index)
    density = pd.Series(np.where(mass_measured, bulk_density_gcm3(mass_src, diam),
                                 rho_src.fillna(rho_est)), index=df.index)
    df["density_gcm3"] = density
    df["density_measured"] = ((mass_measured & ~estimate)
                              | (~mass_measured & rho_src.notna()))
    df["mass_measured"] = mass_measured
    df["estimated_mass_kg"] = mass_src.where(mass_measured, density * 1_000.0 * vol_m3)

    n_meas = int(df["density_measured"].sum())
    say(f"       Density: {n_meas:,} measured  |  {len(df) - n_meas:,} estimated"
        + (f"  ({int(bad_rho.sum()):,} source densities outside their class's "
           f"possible range dropped)" if int(bad_rho.sum()) else ""))
    if int(refuted.sum()):
        say(f"       {int(refuted.sum()):,} H-derived diameters contradicted a measured "
            f"mass: {int(fits.sum()):,} re-derived from the mass, "
            f"{int(unfit.sum()):,} masses dropped")

    n_mass_meas = int(df["mass_measured"].sum())
    n_mass_der  = int(df["estimated_mass_kg"].notna().sum()) - n_mass_meas
    say(f"        Mass:    {n_mass_meas:,} measured  |  {n_mass_der:,} "
        f"derived (diameter x density)")
