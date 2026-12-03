# -*- coding: utf-8 -*-
"""Nothing physically impossible reaches the catalog, however well sourced.

Every case here is a real row of the 2026-09-23 release (data contract 1.3.0),
reduced to the columns that made it wrong:

  * 1686 De Sitter, 6.76e18 kg on 29.7 km: 495 g/cm3, from MP3C alone.
  * 704 Interamnia, JPL GM 5.0 km^3/s^2 (one significant figure): a B-type at
    5.0 g/cm3.  10 Hygiea, GM 7.0: 1.05e20 kg where the literature has 8.7e19.
  * 15 Eunomia, SsODNet's mass beside JPL's radiometric diameter: 4.9 g/cm3;
    SsODNet's own diameter (271 km, adaptive optics) gives 3.1.
  * TNO binaries: SsODNet and MP3C give the SYSTEM mass, MP3C alone the
    primary's diameter, at an implied albedo up to 1.8.
  * 2003 QY90: a measured mass beside an H-derived diameter, 0.06 g/cm3.
  * 153 Hilda: a mass whose sigma is 23x the value.
  * 24 JPL albedos of exactly 1.000; 10-18 km bodies spinning in under an hour.
  * Pluto, Makemake, Haumea and Sedna typed as basalt from their albedo.
"""

import numpy as np
import pandas as pd
import pytest

import asteroid_catalog as ac
from asteroid_catalog.physics import (
    DENSITY_LIMITS_GCM3, bulk_density_gcm3, min_rotation_period_h,
    taxonomy_group,
)
from asteroid_catalog.release import check_release, physical_problems


def _merge(jpl, *supps):
    names = ["SsODNet", "NEOWISE", "MP3C"]
    sources = {"JPL SBDB": pd.DataFrame(jpl)}
    for name, s in zip(names, supps):
        if s is not None:
            sources[name] = pd.DataFrame(s)
    return ac.merge_sources(sources).set_index("designation")


def _build(jpl, *supps):
    """merge -> derive -> validate -> enrich, as build_catalog runs them."""
    names = ["SsODNet", "NEOWISE", "MP3C"]
    sources = {"JPL SBDB": pd.DataFrame(jpl)}
    for name, s in zip(names, supps):
        if s is not None:
            sources[name] = pd.DataFrame(s)
    m = ac.merge_sources(sources)
    d = ac.derive_missing_diameters(m, ac.CONFIG)
    v, _ = ac.validate_and_filter(d, ac.CONFIG)
    return ac.enrich_composition(v).set_index("designation")


# ---------------------------------------------------------------------------
# the limits themselves
# ---------------------------------------------------------------------------
def test_every_taxonomy_group_has_density_limits():
    """A class added to TAXONOMY_COMPOSITION under a new group would fall to
    the any-class limits silently; make it a decision instead."""
    groups = {v["group"] for v in ac.TAXONOMY_COMPOSITION.values()}
    assert groups <= set(DENSITY_LIMITS_GCM3), groups - set(DENSITY_LIMITS_GCM3)


def test_no_class_estimate_is_itself_impossible():
    for cls, row in ac.TAXONOMY_COMPOSITION.items():
        if row["density_est_gcm3"] is None:
            continue
        lo, hi = DENSITY_LIMITS_GCM3[row["group"]]
        assert lo <= row["density_est_gcm3"] <= hi, cls


@pytest.mark.parametrize("raw,group", [
    ("S(iv)", "S-complex"), ("Bk", "C-complex"), ("X:", "X-complex"),
    ("sq", "S-complex"), ("Z", "D-type"), ("U", "Unknown"), (None, "Unknown"), ("", "Unknown"),
])
def test_taxonomy_group_reads_classes_as_sources_spell_them(raw, group):
    assert taxonomy_group(raw) == group


def test_breakup_period():
    """3.3 h / sqrt(rho): the textbook form of sqrt(3 pi / G rho)."""
    assert min_rotation_period_h(1.0) == pytest.approx(3.30, abs=0.01)
    assert min_rotation_period_h(8.0) == pytest.approx(1.17, abs=0.01)


def test_breakup_at_every_ceiling_is_faster_than_the_observed_spin_barrier():
    """The screen refuses only what theory AND the observed population rule
    out: at every class ceiling the breakup period is under the ~2.2 h spin
    barrier seen among asteroids larger than a few hundred metres (Pravec &
    Harris 2000).  A ceiling low enough to break that is a ceiling to check."""
    for lo, hi in DENSITY_LIMITS_GCM3.values():
        assert min_rotation_period_h(hi) < 2.2


def test_the_h_diameter_constant_is_the_sun_at_two_au():
    """1329 km is 2 AU * 10**(V_sun/5) with V_sun = -26.762 (Campins et al.
    1985; derived in Pravec & Harris 2007, Appendix A).  Re-derived here so
    that the constant and the reason for it cannot drift apart, and one copy
    serves both the derivation and the screens that invert it."""
    from asteroid_catalog import derive, physics
    k = 2.0 * physics.AU_KM * 10 ** (physics.V_SUN / 5.0)
    assert k == pytest.approx(physics.H_DIAMETER_CONSTANT, abs=0.5)
    # The IRAS survey's Eq. (31) writes it as 10**3.1236 (Fowler & Chillemi
    # 1992, ch. 4 p. 43): a second route, printed four decimals deep.
    assert 10 ** 3.1236 == pytest.approx(physics.H_DIAMETER_CONSTANT, abs=0.5)
    assert derive._H_DIAMETER_CONSTANT is physics.H_DIAMETER_CONSTANT
    # H = 15 at p_V = 0.25 is the textbook 2.66 km.
    d = physics.H_DIAMETER_CONSTANT / np.sqrt(0.25) * 10 ** (-15 / 5)
    assert physics.albedo_from_h_and_diameter(15.0, d) == pytest.approx(0.25)


# ---------------------------------------------------------------------------
# masses
# ---------------------------------------------------------------------------
def test_an_impossible_mass_is_refused_and_derived_instead():
    """De Sitter: 6.76e18 kg on 29.7 km is 495 g/cm3."""
    jpl = {"designation": ["1686"], "semi_major_axis_au": [2.7],
           "absolute_magnitude_h": [11.16], "diameter_km": [29.661],
           "albedo": [0.088], "spectral_type": ["Cb"]}
    mp3c = {"designation": ["1686"], "diameter_km": [29.0],
            "estimated_mass_kg": [6.76e18], "estimated_mass_sigma_kg": [3.18e18]}
    row = _build(jpl, None, None, mp3c).loc["1686"]
    assert row["mass_screened_out"] == "MP3C"
    assert not row["mass_measured"] and pd.isna(row["mass_provider"])
    assert row["diameter_km"] == 29.661, "the well-supported diameter stays"
    assert row["density_gcm3"] == ac.TAXONOMY_COMPOSITION["Cb"]["density_est_gcm3"]


def test_mass_prefers_ssodnet_over_a_one_figure_jpl_gm():
    """Hygiea: JPL GM 7.0 -> 1.05e20 kg; SsODNet 8.74e19."""
    jpl = {"designation": ["10"], "semi_major_axis_au": [3.14],
           "diameter_km": [407.12], "estimated_mass_kg": [1.048799e20],
           "spectral_type": ["C"]}
    ssod = {"designation": ["10"], "diameter_km": [434.0],
            "estimated_mass_kg": [8.74e19], "estimated_mass_sigma_kg": [6.9e18]}
    row = _merge(jpl, ssod).loc["10"]
    assert row["estimated_mass_kg"] == 8.74e19
    assert row["mass_provider"] == "SsODNet"
    assert row["mass_n_sources"] == 2


def test_a_mass_impossible_for_its_class_is_refused():
    """Interamnia: JPL's 7.49e19 kg makes a B-type 5.0 g/cm3 (or 3.9 on
    SsODNet's diameter); carbonaceous rock tops out at 3.6."""
    jpl = {"designation": ["704"], "semi_major_axis_au": [3.06],
           "diameter_km": [306.313], "estimated_mass_kg": [7.491422e19],
           "spectral_type": ["B"]}
    ssod = {"designation": ["704"], "diameter_km": [332.0],
            "estimated_mass_kg": [3.5e19], "estimated_mass_sigma_kg": [5e18]}
    row = _merge(jpl, ssod).loc["704"]
    assert row["estimated_mass_kg"] == 3.5e19
    assert row["mass_screened_out"] == "JPL SBDB"


def test_a_mass_is_published_beside_its_own_diameter():
    """Eunomia: SsODNet's mass over JPL's 231.7 km is 4.9 g/cm3; over
    SsODNet's own 271.3 km, 3.06."""
    jpl = {"designation": ["15"], "semi_major_axis_au": [2.64],
           "diameter_km": [231.689], "spectral_type": ["S"]}
    ssod = {"designation": ["15"], "diameter_km": [271.3],
            "diameter_sigma_km": [5.0],
            "estimated_mass_kg": [3.197e19], "estimated_mass_sigma_kg": [4.5e17]}
    row = _merge(jpl, ssod).loc["15"]
    assert row["diameter_km"] == 271.3 and row["diameter_provider"] == "SsODNet"
    assert row["diameter_sigma_km"] == 5.0, "the sigma travels with its value"
    assert bulk_density_gcm3(row["estimated_mass_kg"], row["diameter_km"]) \
        == pytest.approx(3.06, abs=0.01)


_EROS_JPL = {"designation": ["433"], "semi_major_axis_au": [1.458],
             "absolute_magnitude_h": [10.38], "diameter_km": [16.84],
             "albedo": [0.25], "spectral_type": ["S"]}
_EROS_SSOD = {"designation": ["433"], "diameter_km": [17.6], "diameter_sigma_km": [1.2],
              "estimated_mass_kg": [6.687e15], "estimated_mass_sigma_kg": [3e12]}


def test_a_shape_model_volume_outranks_the_paired_diameter():
    """Eros (rc-174): NEAR's mass over SsODNet's 17.6 km is 2.34 g/cm3; over
    the sphere of NEAR's 2503 km3, 2.67, which JPL SBDB quotes too."""
    row = _build(_EROS_JPL, _EROS_SSOD).loc["433"]
    assert row["diameter_km"] == pytest.approx(16.846, abs=0.001)
    assert row["diameter_provider"] == "shape model"
    assert row["diameter_sigma_km"] == pytest.approx(0.056, abs=0.001)
    assert row["diameter_source"] == "measured"
    assert row["density_gcm3"] == pytest.approx(2.67, abs=0.01)
    assert row["estimated_mass_kg"] == 6.687e15, "the mass is untouched"
    # what the catalogs say is still reported as they say it
    assert row["diameter_spread"] == pytest.approx(17.6 / 16.84 - 1)


def test_without_the_shape_model_eros_is_the_convention_artifact(monkeypatch):
    """The planted defect: drop the entry and 2.34 comes back."""
    from asteroid_catalog import merge
    monkeypatch.delitem(merge.SHAPE_MODEL_VOLUMES, "433")
    row = _build(_EROS_JPL, _EROS_SSOD).loc["433"]
    assert row["diameter_km"] == 17.6
    assert row["density_gcm3"] == pytest.approx(2.34, abs=0.01)


def test_shape_model_diameters_are_volume_equivalent():
    """Second route for each entry: the mission's mass over the sphere must
    give the density JPL SBDB quotes, within JPL's sigma.  (Not JPL's
    diameter: Bennu's 0.48444 km is twice an average radius.)"""
    from asteroid_catalog import merge
    # 185851 has no JPL density: its second route is Naidu et al. 2015's own
    # primary mass and density (1.381 +/- 0.244).
    # The binaries (1.18.0): Patroclus's route is Grundy et al. 2018's system
    # mass against Mueller et al. 2010's 1.08 +/- 0.33; Antiope's, Bartczak et
    # al. 2014's own mass against their 1.67 +/- 0.23.  Hermes's route is its
    # size, not a density: test_hermes_components_make_its_system_size.
    mass_kg = {"433": 6.687e15, "4": 2.59028e20, "101955": 7.3304e10,
               "185851": 4.656e11, "617": 1.410e18, "90": 9.14e17}
    jpl_rho = {"433": (2.67, 0.03), "4": (3.460, 0.005), "101955": (1.194, 0.003),
               "185851": (1.381, 0.244), "617": (1.08, 0.33), "90": (1.67, 0.23)}
    assert set(merge.SHAPE_MODEL_VOLUMES) == set(jpl_rho) | {"69230"}
    for des, entry in merge.SHAPE_MODEL_VOLUMES.items():
        if des == "69230":
            continue
        d = merge._volume_equivalent_km(entry["volume_km3"])
        rho = bulk_density_gcm3(mass_kg[des], d)
        want, sigma = jpl_rho[des]
        assert rho == pytest.approx(want, abs=sigma), des


def test_vesta_and_bennu_take_their_mission_volumes():
    """Vesta: SsODNet's 525.4 km mean diameter gave 3.41; Dawn's volume gives
    3.458.  Bennu: SsODNet's 0.488 km gave 1.205; OLA's volume gives 1.195."""
    jpl = {"designation": ["4", "101955"], "semi_major_axis_au": [2.36, 1.13],
           "absolute_magnitude_h": [3.25, 20.21], "diameter_km": [522.77, 0.48444],
           "albedo": [0.42, 0.044], "spectral_type": ["V", "B"]}
    ssod = {"designation": ["4", "101955"], "diameter_km": [525.4, 0.488],
            "diameter_sigma_km": [0.2, 0.019],
            "estimated_mass_kg": [2.59e20, 7.3304e10],
            "estimated_mass_sigma_kg": [1e15, 5.3e6]}
    out = _build(jpl, ssod)
    assert out.loc["4", "diameter_km"] == pytest.approx(522.99, abs=0.01)
    assert out.loc["4", "density_gcm3"] == pytest.approx(3.458, abs=0.002)
    assert out.loc["101955", "diameter_km"] == pytest.approx(0.48934, abs=1e-5)
    assert out.loc["101955", "density_gcm3"] == pytest.approx(1.195, abs=0.002)
    assert (out["diameter_provider"] == "shape model").all()


def test_2000_dp107_takes_its_primarys_radar_volume():
    """General_Research rc-894: SsODNet's 0.960 km beside the primary's mass
    gave 1.00 g/cm3; Naidu et al. 2015's radar volume, 0.337 km3, gives
    0.863 km and 1.37, against their own 1.381 +/- 0.244.  Without the entry
    the 1.00 comes back."""
    from asteroid_catalog import merge
    jpl = {"designation": ["185851"], "semi_major_axis_au": [1.37],
           "absolute_magnitude_h": [18.03], "spectral_type": ["C"]}
    ssod = {"designation": ["185851"], "diameter_km": [0.960],
            "diameter_sigma_km": [0.043],
            "estimated_mass_kg": [4.62258793159e11],
            "estimated_mass_sigma_kg": [4.7176508551e10]}
    row = _build(jpl, ssod).loc["185851"]
    assert row["diameter_km"] == pytest.approx(0.863, abs=0.001)
    assert row["diameter_sigma_km"] == pytest.approx(0.863 * 0.05, abs=0.001)
    assert row["diameter_provider"] == "shape model"
    assert row["density_gcm3"] == pytest.approx(4.62258793159e11 / 0.337e12, abs=1e-6)
    assert row["estimated_mass_kg"] == 4.62258793159e11, "the mass is untouched"
    del merge.SHAPE_MODEL_VOLUMES["185851"]
    try:
        old = _build(jpl, ssod).loc["185851"]
    finally:
        merge.SHAPE_MODEL_VOLUMES["185851"] = {
            "volume_km3": 0.337, "volume_sigma_km3": 0.337 * 0.15,
            "source": "Naidu et al. 2015, AJ 150, 54 (radar; the primary)"}
    assert old["diameter_km"] == 0.960
    assert old["density_gcm3"] == pytest.approx(0.998, abs=0.001)


def test_hermes_components_make_its_system_size():
    """Hermes's second route is a size: two 566 m spheres have Marchis et al.
    2012's 0.8 km system AREA-equivalent diameter, and the table's volume is
    those two spheres."""
    from asteroid_catalog import merge
    assert (2 * 0.566 ** 2) ** 0.5 == pytest.approx(0.8, abs=0.001)
    v = merge.SHAPE_MODEL_VOLUMES["69230"]["volume_km3"]
    assert v == pytest.approx(2 * np.pi / 6 * 0.566 ** 3, rel=1e-4)


_PATROCLUS_JPL = {"designation": ["617"], "semi_major_axis_au": [5.21],
                  "absolute_magnitude_h": [8.19], "spectral_type": ["P"]}
_PATROCLUS_SSOD = {"designation": ["617"], "diameter_km": [106.0],
                   "diameter_sigma_km": [11.0],
                   "estimated_mass_kg": [1.4184072101597706e18],
                   "estimated_mass_sigma_kg": [2.04e16]}


def test_a_binary_row_is_the_system():
    """General_Research rc-895 (owner's decision): Patroclus's system mass
    over Patroclus alone gave 2.27 g/cm3; over both components, 1.27."""
    row = _build(_PATROCLUS_JPL, _PATROCLUS_SSOD).loc["617"]
    assert row["diameter_km"] == pytest.approx(128.709, abs=0.001)
    assert row["diameter_provider"] == "shape model"
    assert row["density_gcm3"] == pytest.approx(1.2705, abs=0.0005)
    assert row["estimated_mass_kg"] == 1.4184072101597706e18
    assert row["mass_measured"]


_HERMES_JPL = {"designation": ["69230"], "semi_major_axis_au": [1.65],
               "absolute_magnitude_h": [17.68], "spectral_type": ["S"]}
_HERMES_SSOD = {"designation": ["69230"], "diameter_km": [0.8],
                "diameter_sigma_km": [0.037], "estimated_mass_kg": [4.852294573224555e11],
                "density_gcm3": [1.81]}


def test_hermes_mass_follows_its_measured_density():
    """rc-904: SsODNet's Hermes mass is its density times the 0.80 km sphere,
    a product, not a measurement.  It is set aside, and the measured density
    sets the mass on the two components' volume."""
    row = _build(_HERMES_JPL, _HERMES_SSOD).loc["69230"]
    assert row["diameter_km"] == pytest.approx(0.7131, abs=0.0001)
    assert row["density_gcm3"] == pytest.approx(1.81)
    assert row["density_measured"] and not row["mass_measured"]
    assert row["estimated_mass_kg"] == pytest.approx(3.437e11, rel=1e-3)


def test_without_set_aside_hermes_computed_mass_breaks_its_density(monkeypatch):
    """The planted defect: keep the computed mass on the new volume and the
    density jumps to ~2.56, the 0.80 km sphere's mass in a smaller body."""
    from asteroid_catalog import merge
    entry = dict(merge.SHAPE_MODEL_VOLUMES["69230"])
    entry.pop("derived_mass_from")
    monkeypatch.setitem(merge.SHAPE_MODEL_VOLUMES, "69230", entry)
    row = _build(_HERMES_JPL, _HERMES_SSOD).loc["69230"]
    assert row["density_gcm3"] == pytest.approx(2.556, abs=0.005)


def test_a_mass_without_a_determination_is_refused():
    """153 Hilda: 3.04e18 +/- 7.04e19 kg."""
    jpl = {"designation": ["153"], "semi_major_axis_au": [3.97],
           "diameter_km": [170.63], "spectral_type": ["P"]}
    ssod = {"designation": ["153"], "estimated_mass_kg": [3.04e18],
            "estimated_mass_sigma_kg": [7.04e19]}
    row = _merge(jpl, ssod).loc["153"]
    assert pd.isna(row["estimated_mass_kg"])
    assert row["mass_screened_out"] == "SsODNet"


def test_a_system_mass_beside_a_primary_diameter_drops_the_diameter():
    """2006 CH69: two sources give the binary's mass, one the primary's size
    (implied albedo 1.65).  The diameter goes, and is re-derived from the
    mass downstream."""
    jpl = {"designation": ["2006 CH69"], "semi_major_axis_au": [44.0],
           "absolute_magnitude_h": [6.58]}
    ssod = {"designation": ["2006 CH69"], "estimated_mass_kg": [8.3e17],
            "estimated_mass_sigma_kg": [2.75e17]}
    mp3c = {"designation": ["2006 CH69"], "diameter_km": [50.0],
            "estimated_mass_kg": [8.3e17], "estimated_mass_sigma_kg": [2e17]}
    merged = _merge(jpl, ssod, None, mp3c).loc["2006 CH69"]
    assert pd.isna(merged["diameter_km"])
    assert merged["diameter_screened_out"] == "MP3C"
    assert merged["estimated_mass_kg"] == 8.3e17

    row = _build(jpl, ssod, None, mp3c).loc["2006 CH69"]
    assert row["diameter_source"] == "derived_mass"
    assert row["mass_measured"]
    rho = bulk_density_gcm3(row["estimated_mass_kg"], row["diameter_km"])
    assert rho == pytest.approx(row["density_gcm3"])
    lo, hi = DENSITY_LIMITS_GCM3[ac.TAXONOMY_COMPOSITION[row["spectral_type"]]["group"]]
    assert lo <= rho <= hi


def test_a_measured_mass_refutes_an_h_derived_diameter():
    """2003 QY90: 5.2e17 kg on an H-derived 257 km is 0.06 g/cm3."""
    jpl = {"designation": ["2003 QY90"], "semi_major_axis_au": [43.7],
           "absolute_magnitude_h": [6.47]}
    ssod = {"designation": ["2003 QY90"], "estimated_mass_kg": [5.17e17],
            "estimated_mass_sigma_kg": [1.8e16]}
    row = _build(jpl, ssod).loc["2003 QY90"]
    assert row["diameter_source"] == "derived_mass"
    assert row["derived_diameter_is_estimate"]
    assert row["estimated_mass_kg"] == 5.17e17 and row["mass_measured"]
    assert row["density_gcm3"] == pytest.approx(
        ac.TAXONOMY_COMPOSITION["D"]["density_est_gcm3"])
    assert not row["density_measured"], "a density from an assumed one is not measured"


# ---------------------------------------------------------------------------
# the row agrees with itself
# ---------------------------------------------------------------------------
def test_mass_is_density_times_volume_in_every_row():
    jpl = {"designation": ["1", "2", "3"], "semi_major_axis_au": [2.77, 2.77, 2.5],
           "absolute_magnitude_h": [3.34, 4.12, 15.0],
           "diameter_km": [939.4, 513.0, np.nan],
           "estimated_mass_kg": [9.3835e20, np.nan, np.nan],
           "spectral_type": ["C", "B", np.nan]}
    ssod = {"designation": ["2"], "diameter_km": [513.0],
            "estimated_mass_kg": [2.04e20], "estimated_mass_sigma_kg": [3e18],
            "density_gcm3": [2.90]}
    out = _build(jpl, ssod)
    implied = bulk_density_gcm3(out["estimated_mass_kg"], out["diameter_km"])
    assert np.allclose(implied, out["density_gcm3"], rtol=1e-12)
    assert out.loc["1", "density_measured"] and out.loc["1", "mass_measured"]
    assert not out.loc["3", "density_measured"]


def test_a_source_density_impossible_for_its_class_is_dropped():
    """A C-type at 6.25 g/cm3 is denser than any carbonaceous rock."""
    jpl = {"designation": ["799"], "semi_major_axis_au": [2.54],
           "diameter_km": [47.185], "spectral_type": ["C"]}
    ssod = {"designation": ["799"], "density_gcm3": [6.25]}
    row = _build(jpl, ssod).loc["799"]
    assert row["density_gcm3"] == ac.TAXONOMY_COMPOSITION["C"]["density_est_gcm3"]
    assert not row["density_measured"]


def test_an_x_type_takes_its_composition_from_its_albedo():
    """Tholen's E, M and P share one spectrum and differ in albedo.  An X or
    Xc with a measured albedo takes the row its albedo names; one without
    keeps its row, their mixture.  Xk keeps its own: its band says M-like.
    The source's label is kept, and `comp_class` names the row used."""
    labels = ["X", "X", "X", "X", "Xc", "Xk"]
    jpl = {"designation": ["87", "16", "44", "100", "46", "21"],
           "semi_major_axis_au": [3.49, 2.92, 2.42, 2.6, 2.53, 2.43],
           "diameter_km": [270.0, 220.0, 70.0, 20.0, 125.0, 98.0],
           "albedo": [0.046, 0.12, 0.48, np.nan, 0.046, 0.05],
           "spectral_type": labels}
    out = _build(jpl)
    want = {"87": "P", "16": "M", "44": "E", "100": "X", "46": "P", "21": "Xk"}
    assert out["comp_class"].to_dict() == want
    assert out.loc[list(want), "spectral_type"].tolist() == labels
    for d, cls in want.items():
        assert out.loc[d, "density_gcm3"] == ac.TAXONOMY_COMPOSITION[cls]["density_est_gcm3"]


def test_an_x_types_albedo_interval_says_when_it_crosses_a_cut():
    """1.15.0 (General_Research rc-995): the class is read off the point
    albedo; `comp_class_albedo_range` says what one sigma either way would
    read.  Mainzer et al. 2011's 11785 (Xc, 0.101 +/- 0.021) and 3367 (X,
    0.303 +/- 0.059) cross upward and downward; 87 and 44 stay put; no sigma,
    no albedo, or a class the split does not touch leaves it empty."""
    jpl = {"designation": ["11785", "3367", "87", "44", "16", "100", "21"],
           "semi_major_axis_au": [2.6, 2.6, 3.49, 2.42, 2.92, 2.6, 2.43],
           "diameter_km": [10.0, 10.0, 270.0, 70.0, 220.0, 20.0, 98.0],
           "albedo": [0.101, 0.303, 0.046, 0.48, 0.12, np.nan, 0.05],
           "albedo_sigma": [0.021, 0.059, 0.004, 0.05, np.nan, np.nan, 0.01],
           "spectral_type": ["Xc", "X", "X", "X", "X", "X", "Xk"]}
    out = _build(jpl)
    assert out.loc["11785", "comp_class"] == "M"
    assert out.loc["11785", "comp_class_albedo_range"] == "P-M"
    assert out.loc["3367", "comp_class"] == "E"
    assert out.loc["3367", "comp_class_albedo_range"] == "M-E"
    assert out.loc["87", "comp_class_albedo_range"] == "P"
    assert out.loc["44", "comp_class_albedo_range"] == "E"
    for d in ("16", "100", "21"):
        assert pd.isna(out.loc[d, "comp_class_albedo_range"]), d


def test_an_x_types_measurement_is_judged_by_its_label_not_its_albedo():
    """A dark X-type takes P's composition, and P's group is carbonaceous
    (3.6), but which of P, M or E it is is this package's inference.  A
    source's 4.2 is inside the X-complex's 5.0, so it stands."""
    jpl = {"designation": ["5000"], "semi_major_axis_au": [2.7],
           "diameter_km": [100.0], "albedo": [0.05], "spectral_type": ["X"]}
    ssod = {"designation": ["5000"], "density_gcm3": [4.2]}
    row = _build(jpl, ssod).loc["5000"]
    assert row["comp_class"] == "P"
    assert row["density_gcm3"] == pytest.approx(4.2) and row["density_measured"]


# ---------------------------------------------------------------------------
# albedo, spin, and the outer Solar System
# ---------------------------------------------------------------------------
def test_an_albedo_at_its_fit_ceiling_is_refused():
    jpl = {"designation": ["4440"], "semi_major_axis_au": [1.9],
           "diameter_km": [2.093], "albedo": [1.0]}
    ssod = {"designation": ["4440"], "albedo": [0.61]}
    row = _merge(jpl, ssod).loc["4440"]
    assert row["albedo"] == 0.61 and row["albedo_provider"] == "SsODNet"
    assert row["albedo_screened_out"] == "JPL SBDB"


def test_a_large_body_cannot_spin_faster_than_breakup():
    """2530 Shipka: JPL 1.02 h on a 12.4 km C-type; SsODNet 180.2 h."""
    jpl = {"designation": ["2530", "small"], "semi_major_axis_au": [2.5, 2.2],
           "diameter_km": [12.403, 0.3], "rotation_period_h": [1.02, 0.1],
           "spectral_type": ["C", "S"]}
    ssod = {"designation": ["2530"], "rotation_period_h": [180.2]}
    out = _merge(jpl, ssod)
    assert out.loc["2530", "rotation_period_h"] == 180.2
    assert out.loc["2530", "rotation_period_screened_out"] == "JPL SBDB"
    assert out.loc["small", "rotation_period_h"] == 0.1, \
        "a 300 m body can be held by cohesion; it is not judged"


def test_h_alone_bounds_the_size_for_the_spin_limit():
    """578993: no diameter, H 3.5, 0.5 h.  At albedo 1 it is still 265 km."""
    jpl = {"designation": ["578993"], "semi_major_axis_au": [44.0],
           "absolute_magnitude_h": [3.5], "rotation_period_h": [0.5]}
    out = _merge(jpl)
    assert pd.isna(out.loc["578993", "rotation_period_h"])


def test_icy_bodies_are_not_typed_as_basalt():
    """Makemake (p_V 0.81) was V: 2.9 g/cm3 of basaltic crust."""
    jpl = {"designation": ["136472", "4"], "semi_major_axis_au": [45.4, 2.36],
           "absolute_magnitude_h": [-0.25, 3.25], "diameter_km": [1430.0, 522.8],
           "albedo": [0.81, 0.42]}
    out = _build(jpl)
    assert out.loc["136472", "spectral_type"] == "D"
    assert out.loc["136472", "spectral_type_source"] == "orbit"
    assert out.loc["4", "spectral_type"] == "S", \
        "a bright main-belt body is stony by inference: V was right 22% of the time"


def test_a_source_class_beyond_jupiter_is_kept():
    jpl = {"designation": ["136199"], "semi_major_axis_au": [67.9],
           "diameter_km": [2400.0], "spectral_type": ["Bk"]}
    out = _build(jpl)
    assert out.loc["136199", "spectral_type"] == "Bk"
    assert out.loc["136199", "spectral_type_source"] == "source"


# ---------------------------------------------------------------------------
# the release gate
# ---------------------------------------------------------------------------
def test_the_gate_refuses_every_kind_of_impossible_row():
    df = pd.DataFrame({
        "designation": ["1686", "1", "4440", "2530", "ok"],
        "diameter_km": [29.661, 939.4, 2.0, 12.4, 10.0],
        "estimated_mass_kg": [6.76e18, 9.38e20, 1e13, 1.5e15, 1e15],
        "density_gcm3": [1.4, 1.0, 2.4, 1.5,
                         float(bulk_density_gcm3(1e15, 10.0))],
        "albedo": [0.09, 0.09, 1.0, 0.05, 0.1],
        "absolute_magnitude_h": [11.2, 3.3, 13.9, 11.0, 12.0],
        "rotation_period_h": [5.0, 9.1, 3.0, 1.02, 5.0],
    })
    got = " | ".join(physical_problems(df))
    assert "outside 0.25-8" in got and "1686" in got
    assert "not density_gcm3 x volume" in got
    assert "albedo of 1" in got and "4440" in got
    assert "breakup" in got and "2530" in got
    assert "'ok'" not in got


def test_the_gate_is_part_of_check_release():
    df = pd.DataFrame({"designation": ["1686"], "diameter_km": [29.661],
                       "estimated_mass_kg": [6.76e18]})
    assert any("bulk density" in p for p in check_release(df, floors={
        "rows": 0, "measured_diameters": 0, "JPL SBDB": 0, "SsODNet": 0,
        "NEOWISE": 0, "AKARI": 0, "MP3C": 0, "Gaia DR4": 0}))


def test_pairing_and_dropping_need_no_diameter_sigma():
    """No source here carries a diameter sigma; the column never exists."""
    jpl = {"designation": ["15", "2006 CH69"], "semi_major_axis_au": [2.64, 44.0],
           "absolute_magnitude_h": [5.43, 6.58], "diameter_km": [231.689, np.nan],
           "spectral_type": ["S", np.nan]}
    ssod = {"designation": ["15", "2006 CH69"], "diameter_km": [271.3, np.nan],
            "estimated_mass_kg": [3.197e19, 8.3e17]}
    mp3c = {"designation": ["2006 CH69"], "diameter_km": [50.0],
            "estimated_mass_kg": [8.3e17]}
    out = _merge(jpl, ssod, None, mp3c)
    assert out.loc["15", "diameter_km"] == 271.3
    assert pd.isna(out.loc["2006 CH69", "diameter_km"])


def test_a_subclass_in_capitals_sizes_off_its_own_median():
    """"SQ" is Sq (p_V 0.276), not S (0.2439): 663 bodies in 2026-09-23."""
    from asteroid_catalog.derive import ALBEDO_BY_SPECTRAL_TYPE
    df = pd.DataFrame({"designation": ["a", "b"], "absolute_magnitude_h": [15.0, 15.0],
                       "semi_major_axis_au": [2.3, 2.3], "spectral_type": ["SQ", "Sq"]})
    out = ac.derive_missing_diameters(df, ac.CONFIG)
    assert (out["albedo_assumed_for_diameter"] == ALBEDO_BY_SPECTRAL_TYPE["Sq"]).all()


def test_class_albedo_table_covers_the_subclasses_sources_use():
    """Ds sized as D (0.051) was 58% too large; its own median is 0.1265."""
    from asteroid_catalog.derive import ALBEDO_BY_SPECTRAL_TYPE
    for cls in ("Ds", "Dl", "Ls", "Kl", "E", "Z"):
        assert cls in ALBEDO_BY_SPECTRAL_TYPE
    assert all(0 < v < 1 for v in ALBEDO_BY_SPECTRAL_TYPE.values())


def test_a_diameter_must_fit_the_bodys_h():
    """2010 BK37: 1.95 km beside H 23.97 is p_V 0.0001; 2015 JF11: 0.17 km
    beside H 17.6 is p_V 5.6.  The other source's diameter fits."""
    jpl = {"designation": ["2010 BK37", "2015 JF11"], "semi_major_axis_au": [2.6, 2.5],
           "absolute_magnitude_h": [23.97, 17.6], "diameter_km": [1.947, 0.17]}
    ssod = {"designation": ["2015 JF11"], "diameter_km": [2.86]}
    out = _merge(jpl, ssod)
    assert pd.isna(out.loc["2010 BK37", "diameter_km"])
    assert out.loc["2010 BK37", "diameter_screened_out"] == "JPL SBDB"
    assert out.loc["2015 JF11", "diameter_km"] == 2.86
    assert out.loc["2015 JF11", "diameter_provider"] == "SsODNet"


def test_an_albedo_darker_than_any_surface_is_refused():
    jpl = {"designation": ["2010 HK22"], "semi_major_axis_au": [1.5],
           "absolute_magnitude_h": [23.76], "albedo": [0.0007]}
    out = _merge(jpl)
    assert pd.isna(out.loc["2010 HK22", "albedo"])
    assert out.loc["2010 HK22", "albedo_screened_out"] == "JPL SBDB"


def test_neos_and_the_outer_system_size_off_their_own_albedo():
    from asteroid_catalog.derive import (ALBEDO_BY_SEMI_MAJOR_AXIS_AU as BELT,
                                         ALBEDO_BY_SEMI_MAJOR_AXIS_AU_NEO as NEO)
    df = pd.DataFrame({"designation": ["neo", "hungaria", "trojan", "tno"],
                       "absolute_magnitude_h": [18.0, 15.0, 12.0, 7.0],
                       "semi_major_axis_au": [1.8, 1.9, 5.25, 44.0],
                       "is_neo": [True, False, False, False]})
    out = ac.derive_missing_diameters(df, ac.CONFIG).set_index("designation")
    p = out["albedo_assumed_for_diameter"]
    assert p["neo"] == NEO[1][2] and p["hungaria"] == BELT[1][2]
    assert p["neo"] < p["hungaria"], "NEOs are darker than the belt at the same a"
    assert p["trojan"] == 0.07 and p["tno"] == 0.0871, "H 7.0 is in the 6-7 bin"


def test_big_tnos_are_sized_off_big_tnos():
    """532037 Chiminigagua, H 3.09: 1,219 km at one TNO albedo, ~740 measured."""
    df = pd.DataFrame({"designation": ["532037", "small"], "semi_major_axis_au": [49.0, 40.0],
                       "absolute_magnitude_h": [3.09, 9.5]})
    out = ac.derive_missing_diameters(df, ac.CONFIG).set_index("designation")
    assert 650 < out.loc["532037", "diameter_km"] < 900
    assert out.loc["small", "albedo_assumed_for_diameter"] < out.loc["532037", "albedo_assumed_for_diameter"]


def test_the_diameter_drop_keeps_the_h_screens_record():
    jpl = {"designation": ["x"], "semi_major_axis_au": [44.0],
           "absolute_magnitude_h": [6.58], "diameter_km": [0.01]}
    ssod = {"designation": ["x"], "estimated_mass_kg": [8.3e17]}
    mp3c = {"designation": ["x"], "diameter_km": [50.0], "estimated_mass_kg": [8.3e17]}
    out = _merge(jpl, ssod, None, mp3c).loc["x"]
    assert set(out["diameter_screened_out"].split(";")) == {"JPL SBDB", "MP3C"}


def test_every_body_with_a_diameter_gets_a_class_and_a_mass():
    """A measured diameter with no albedo and no class was Unknown, massless."""
    jpl = {"designation": ["2012 XB112", "1172"], "semi_major_axis_au": [1.1, 5.17],
           "absolute_magnitude_h": [32.5, 8.3], "diameter_km": [0.0025, 118.0],
           "spectral_type": [np.nan, "Z"]}
    out = _build(jpl)
    assert out["estimated_mass_kg"].notna().all()
    assert out.loc["1172", "comp_group"] == "D-type"
    assert out.loc["2012 XB112", "spectral_type_source"] == "albedo_assumed"


def test_a_zero_sigma_is_no_sigma():
    jpl = {"designation": ["1"], "semi_major_axis_au": [2.5],
           "absolute_magnitude_h": [15.0], "absolute_magnitude_h_sigma": [0.0]}
    assert pd.isna(_merge(jpl).loc["1", "absolute_magnitude_h_sigma"])


def test_a_density_above_the_measured_record_is_not_believed():
    """Kallisto, S: 3.27e17 kg (+/-45%) on 48.6 km is 5.4 g/cm3.  No asteroid
    has been measured above ~4.2; the class estimate stands in."""
    jpl = {"designation": ["204"], "semi_major_axis_au": [2.67],
           "diameter_km": [48.566], "spectral_type": ["S"]}
    ssod = {"designation": ["204"], "estimated_mass_kg": [3.266e17],
            "estimated_mass_sigma_kg": [1.46e17]}
    row = _merge(jpl, ssod).loc["204"]
    assert pd.isna(row["estimated_mass_kg"]) and row["mass_screened_out"] == "SsODNet"


def test_a_tnos_asteroid_colour_class_is_not_its_composition():
    """Ixion carries a source "S"; an icy TNO is not 2.7 g/cm3 of stone."""
    jpl = {"designation": ["28978"], "semi_major_axis_au": [39.4],
           "diameter_km": [709.6], "spectral_type": ["S"]}
    row = _build(jpl).loc["28978"]
    assert row["spectral_type"] == "S", "the source's label is kept"
    assert row["comp_group"] == "D-type"
    assert row["density_gcm3"] == ac.TAXONOMY_COMPOSITION["D"]["density_est_gcm3"]


@pytest.mark.parametrize("blank", ["-", "<NA>", "NaN", "none", "NA", ""])
def test_size_and_class_read_no_classification_the_same_way(blank):
    """A Bus column that says "no class" must not block the Tholen class.

    Before 1.4.1 derive_missing_diameters knew three spellings of "no class"
    and enrich_composition eight, so "-" in `spectral_type` sized a body off
    its orbit bin (p_V 0.066) while typing it S by Tholen (p_V 0.234): a
    diameter 1.9x and a mass 6.6x what its own class implies.
    """
    df = pd.DataFrame({"designation": ["x"], "spectral_type": [blank],
                       "spectral_type_tholen": ["S"], "semi_major_axis_au": [3.0],
                       "absolute_magnitude_h": [15.0]})
    out = ac.enrich_composition(ac.derive_missing_diameters(df, ac.CONFIG))
    row = out.iloc[0]
    assert row["spectral_type"] == "S" and row["spectral_type_source"] == "tholen"
    assert row["diameter_source"] == "derived_h_taxonomy_albedo"
    assert row["albedo_assumed_for_diameter"] == ac.ALBEDO_BY_SPECTRAL_TYPE["S"]


# ---------------------------------------------------------------------------
# body records (1.17.0): a paper's word on one body, applied only while the
# source still supplies the value it was written against
# ---------------------------------------------------------------------------
_DT = {"designation": ["2018 DT"], "semi_major_axis_au": [1.3],
       "absolute_magnitude_h": [27.1]}


def test_2018_dt_takes_the_class_of_its_own_spectrum():
    """General_Research rc-878: SsODNet's M (Mahlke et al. 2022), with no
    albedo behind it, against MANOS's Q.  The Q row is read, and the
    reference names both."""
    row = _build(_DT, {"designation": ["2018 DT"], "spectral_type": ["M"]}).loc["2018 DT"]
    assert row["spectral_type"] == "Q"
    assert row["comp_class"] == "Q"
    assert row["density_gcm3"] == ac.TAXONOMY_COMPOSITION["Q"]["density_est_gcm3"]
    assert "Devogele" in row["spectral_type_reference"]
    assert "Mahlke" in row["spectral_type_reference"]


def test_a_body_record_whose_input_moved_is_not_applied(monkeypatch, capsys):
    from asteroid_catalog import merge
    row = _merge(_DT, {"designation": ["2018 DT"], "spectral_type": ["C"]}).loc["2018 DT"]
    assert row["spectral_type"] == "C"
    assert pd.isna(row["spectral_type_reference"])
    assert "2018 DT spectral_type 'C'" in capsys.readouterr().out, "warned, quiet or not"
    monkeypatch.delitem(merge.SPECTRAL_TYPE_OBSERVATIONS, "2018 DT")
    row = _build(_DT, {"designation": ["2018 DT"], "spectral_type": ["M"]}).loc["2018 DT"]
    assert row["comp_class"] == "M", "the planted defect: no record, M comes back"


def test_daphnes_mass_sigma_is_marked_three_sigma():
    """rc-1023: Carry et al. 2019 Table 3 states 3 sigma; the bar is kept as
    the source gave it and its level is published beside it."""
    jpl = {"designation": ["41"], "semi_major_axis_au": [2.76], "diameter_km": [187.6],
           "spectral_type": ["Ch"]}
    ssod = {"designation": ["41"], "estimated_mass_kg": [6.10e18],
            "estimated_mass_sigma_kg": [8.9e17]}
    row = _merge(jpl, ssod).loc["41"]
    assert row["estimated_mass_sigma_level"] == 3
    assert row["estimated_mass_sigma_kg"] == 8.9e17, "the bar itself is not rescaled"
    moved = dict(ssod, estimated_mass_kg=[6.5e18])
    assert pd.isna(_merge(jpl, moved).loc["41", "estimated_mass_sigma_level"])


def test_a_lower_limit_period_says_so():
    """rc-1014: 8812 Kravtsov's 1.9 h is LCDB's lower limit, '>1.90'."""
    jpl = {"designation": ["8812", "8813"], "semi_major_axis_au": [2.6, 2.6],
           "diameter_km": [10.7, 10.0], "rotation_period_h": [1.9, 1.9]}
    out = _merge(jpl)
    assert out.loc["8812", "rotation_period_relation"] == ">"
    assert "lower-limit" in out.loc["8812", "rotation_period_reference"]
    assert out.loc["8812", "rotation_period_h"] == 1.9, "the value stays"
    assert pd.isna(out.loc["8813", "rotation_period_relation"]), "not audited"
    jpl["rotation_period_h"] = [2.4, 1.9]
    assert pd.isna(_merge(jpl).loc["8812", "rotation_period_relation"]), "input moved"


def test_a_measured_period_outranks_a_known_lower_limit():
    """rc-1014 (owner's decision): 8812's JPL 1.9 h is a lower limit, and
    SsODNet's 8.046 h is a point consistent with it, so the point is
    published, marked "=", with the bound in the reference.  A point that
    contradicts the bound is not taken, and the bound stays, marked ">"."""
    jpl = {"designation": ["8812"], "semi_major_axis_au": [2.6],
           "diameter_km": [10.7], "rotation_period_h": [1.9]}
    row = _merge(jpl, {"designation": ["8812"], "rotation_period_h": [8.046]}).loc["8812"]
    assert row["rotation_period_h"] == 8.046
    assert row["rotation_period_provider"] == "SsODNet"
    assert row["rotation_period_relation"] == "="
    assert ">1.9 h" in row["rotation_period_reference"]
    row = _merge(jpl, {"designation": ["8812"], "rotation_period_h": [1.5]}).loc["8812"]
    assert row["rotation_period_h"] == 1.9
    assert row["rotation_period_relation"] == ">"
    assert "_rotation_bound_set_aside" not in _merge(jpl).columns
