# -*- coding: utf-8 -*-
"""The documented traps, executed.

Every test here is a rule that was written in prose first and cost somebody a
release before anything ran it.  A prose invariant is a comment nobody applied.

These were `verify_stage1.py` checks 1 to 5 in economicspace, ported when the
builder moved.  They need no catalog and no network, which is what keeps them
running: a check that needs 862 MB of input is a check CI skips.
"""

import contextlib
import io

import numpy as np
import pandas as pd
import pytest

import asteroid_catalog as ac
from asteroid_catalog.taxonomy import _by_distinct

FRACTIONS = ("metal_fraction", "silicate_fraction", "carbon_fraction",
             "ice_fraction")


# ---------------------------------------------------------------------------
# 1. designations
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("raw,want", [
    ("1", "1"), ("00001", "1"), ("1 Ceres", "1"), ("433 Eros", "433"),
    ("(1) Ceres", "1"), ("2024 BX1", "2024 BX1"), ("1999 KW4", "1999 KW4"),
    ("Ceres", "Ceres"), ("", None), ("None", None),
])
def test_canonical_designation(raw, want):
    """A naive `^\\d+` yields "2024" for "2024 BX1".

    That is not null, not obviously wrong, and cross-matches an unrelated
    numbered body.  The empty and "None" cases matter as much as the
    interesting ones: they must land on a MISSING value rather than on the
    string "None", which joins to nothing and looks like a source that
    returned no rows.
    """
    got = ac._extract_canonical_designation(pd.Series([raw]))
    got = None if pd.isna(got.iloc[0]) else got.iloc[0]
    assert got == want


def test_float_typed_identifier_does_not_render_as_3_point_0():
    """The same trap one column along, and it cost NEOWISE four releases.

    A numeric identifier pandas has typed float64 renders as "3.0", which is
    not null, not obviously wrong, and joins nothing.  The source reported
    183,408 rows fetched and contributed exactly zero.
    """
    got = ac._extract_canonical_designation(
        pd.Series([1.0, 433.0, 69260.0], dtype="float64"))
    for g in got:
        assert not (isinstance(g, str) and g.endswith(".0")), \
            "float64 id rendered as %r (the NEOWISE merge-key trap)" % g


# ---------------------------------------------------------------------------
# 2. taxonomy
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", sorted(ac.TAXONOMY_COMPOSITION))
def test_composition_leaves_a_residual(name):
    """Every real class sums to strictly less than 1, so there IS a residual.

    THE PROPERTY IS ASSERTED, NOT THE INTERVAL, and the difference is the
    whole point.  Three documents quoted "0.76-0.96" forward for releases; the
    table has always said 0.73, because `Cgh` sums to 0.73 while `C` itself is
    exactly 0.76 and somebody generalised the C row to the complex.  The
    interval was wrong at birth and nothing executed it.

    Asserting the property is also what stops this going red the day somebody
    re-measures a taxonomy row, which is a legitimate act.
    """
    entry = ac.TAXONOMY_COMPOSITION[name]
    if name == "Unknown":
        pytest.skip("Unknown is the sentinel; see its own test")
    s = sum(float(entry.get(f) or 0.0) for f in FRACTIONS)
    assert 0.0 < s < 1.0, (
        "%s sums to %.4f, outside (0, 1): the residual is what a consumer "
        "floors at a bulk-silicate value" % (name, s))
    for f in FRACTIONS:
        v = entry.get(f)
        assert v is None or 0.0 <= float(v) <= 1.0


def test_unknown_is_the_all_none_sentinel():
    """`Unknown` leaves every fraction None, so the residual is the whole body.

    That is the honest answer for a body whose taxonomy nothing knows, and it
    is a deliberate exception rather than missing data.
    """
    entry = ac.TAXONOMY_COMPOSITION["Unknown"]
    assert all(entry.get(f) is None for f in FRACTIONS)


def test_m_type_is_not_a_bare_metal_core():
    """No M-type has ever been measured near iron-meteorite density.

    Psyche is 3.8-4.2 g/cm3 by three routes (Siltala & Granvik 2021;
    Farnocchia et al. 2024; SsODNet).  The 0.80 / 5.30 pair is what this table
    must never be "restored" to.
    """
    m = ac.TAXONOMY_COMPOSITION["M"]
    assert float(m["metal_fraction"]) < 0.80
    assert float(m["density_est_gcm3"]) < 5.0


def test_density_estimates_answer_to_measured_bodies():
    """Each class estimate against the average of the bodies measured to 20%
    (Carry 2012's, or for P the published P-types'): never above it by more
    than 2 sigma, and below it by more than 2 sigma only with a stated reason.
    A reason that is no longer needed must go too, so the table and its
    excuses cannot drift apart.  The P row read 1.80 until 1.6.0, above the
    P-types' 1.16 + 2 x 0.26, as the Xe row did until 1.5.0."""
    from asteroid_catalog.taxonomy import DENSITY_EVIDENCE
    for cls, ev in DENSITY_EVIDENCE.items():
        assert cls in ac.TAXONOMY_COMPOSITION, cls
        est = float(ac.TAXONOMY_COMPOSITION[cls]["density_est_gcm3"])
        average = ev.get("carry2012") or ev.get("measured")
        if average is None:
            # No class average anywhere (Q): the entry is the small bodies.
            assert "small" in ev and "below_because" not in ev, cls
            continue
        mean, sigma, n = average
        assert n >= 1
        assert est <= mean + 2 * sigma, "%s: %.2f above %.2f + 2x%.2f" % (cls, est, mean, sigma)
        below = est < mean - 2 * sigma
        assert below == ("below_because" in ev), \
            "%s: %.2f vs %.2f +/- %.2f, below_because %s" % (
                cls, est, mean, sigma, "missing" if below else "stale")


def test_a_measured_average_is_its_bodies_average():
    """Where the table computes a class average itself (P), it is the mean and
    sample standard deviation of the bodies it lists, so the number and its
    evidence cannot drift apart."""
    from asteroid_catalog.taxonomy import DENSITY_EVIDENCE
    for cls, ev in DENSITY_EVIDENCE.items():
        if "measured" not in ev:
            continue
        assert "carry2012" not in ev, "%s: one class average, not two" % cls
        rho = np.array([b[1] for b in ev["bodies"]])
        mean, sigma, n = ev["measured"]
        assert n == len(rho)
        assert mean == pytest.approx(rho.mean(), abs=0.005)
        assert sigma == pytest.approx(rho.std(ddof=1), abs=0.005)


def test_every_density_body_names_its_reference():
    """Since 1.14.0 a body is (name, density, sigma, reference), because a bare
    tuple shipped in taxonomy.json read as a current measurement.  Carry
    (2012) Table 1's values say they are historical, and the five bodies with
    a later shape-and-orbit solution carry both (General_Research rc-911,
    rc-912, rc-918, rc-919, rc-927)."""
    from asteroid_catalog.taxonomy import DENSITY_EVIDENCE
    refs = {}
    for cls, ev in DENSITY_EVIDENCE.items():
        for body in ev.get("bodies", []):
            assert len(body) == 4, (cls, body)
            name, rho, sigma, ref = body
            assert isinstance(ref, str) and ref.strip(), (cls, name)
            assert rho > 0 and sigma > 0, (cls, name)
            if ref.startswith("Carry 2012"):
                assert "(historical)" in ref, (cls, name, ref)
            refs.setdefault(name, []).append(ref)
    for name in ("107 Camilla", "216 Kleopatra", "45 Eugenia", "130 Elektra",
                 "87 Sylvia"):
        kinds = ["(historical)" in r for r in refs[name]]
        assert any(kinds) and not all(kinds), (name, refs[name])


def test_no_class_is_denser_than_its_meteorite():
    """A meteorite's bulk density counts its microporosity; an asteroid made
    of it can only add macroporosity, so it can only be lighter (Carry 2012
    Table 2).  A bound from laboratory samples, independent of every asteroid
    mass.  Every class has an analogue except the two the table names.  X,
    at 3.30 until 1.6.0, was denser than the CV Carry pairs it with."""
    from asteroid_catalog.taxonomy import METEORITE_ANALOGUE_GCM3
    t = ac.TAXONOMY_COMPOSITION
    assert set(t) - set(METEORITE_ANALOGUE_GCM3) == {"T", "Unknown"}
    for cls, (analogue, rho, sigma) in METEORITE_ANALOGUE_GCM3.items():
        est = float(t[cls]["density_est_gcm3"])
        assert est <= rho, "%s: %.2f denser than %s at %.2f" % (cls, est, analogue, rho)


@pytest.mark.parametrize("row", ["X", "Xc"])
def test_x_and_xc_are_the_mixture_of_p_m_and_e(row):
    """An X or Xc with an albedo takes P, M or E (1.6.0), so the row is only
    ever applied to one without, and is what such a body is on average: the
    three rows weighted as the bodies with that label and an albedo divide,
    density by count, fractions and the PGM factor by mass.  Recomputed here
    so a row edited without its mixture, or the reverse, goes red."""
    from asteroid_catalog.taxonomy import X_SPLIT_CLASSES, X_SPLIT_COUNTS
    t = ac.TAXONOMY_COMPOSITION
    n = dict(zip(X_SPLIT_CLASSES, X_SPLIT_COUNTS[row]))
    mass = {c: n[c] * t[c]["density_est_gcm3"] for c in n}
    assert t[row]["density_est_gcm3"] == pytest.approx(
        sum(mass.values()) / sum(n.values()), abs=0.005)
    for f in FRACTIONS:
        want = sum(mass[c] * t[c][f] for c in n) / sum(mass.values())
        assert t[row][f] == pytest.approx(want, abs=0.005), f
    metal = {c: mass[c] * t[c]["metal_fraction"] for c in n}
    pgm = sum(metal[c] * ac.pgm_enrichment_for_type(c) for c in n) / sum(metal.values())
    assert ac.pgm_enrichment_for_type(row) == pytest.approx(pgm, abs=0.05)


def test_the_x_split_reads_tholens_cuts():
    """P below 0.10, M to 0.30, E above (Fornasier et al. 2011, p. 5); only a
    measured albedo splits, and only X and Xc."""
    from asteroid_catalog.taxonomy import split_x_by_albedo
    keys = pd.Series(["X", "X", "X", "X", "Xc", "Xk", "C", "X", "X"])
    alb = pd.Series([0.05, 0.10, 0.29, 0.30, 0.05, 0.05, 0.05, np.nan, 1.0])
    got = split_x_by_albedo(keys, alb).tolist()
    assert got == ["P", "M", "M", "E", "P", "Xk", "C", "X", "X"]


def test_q_is_not_denser_than_s():
    """Q is an S-type surface the solar wind has not yet weathered: the same
    ordinary-chondrite body.  Until 1.6.0 it read 3.00 against S's 2.70, less
    macroporous than S although Q-types are the smaller bodies, and denser
    than every Q-type density published (at most 2.79; Dziadura et al. 2023)."""
    q, s = (ac.TAXONOMY_COMPOSITION[c]["density_est_gcm3"] for c in ("Q", "S"))
    assert q <= s, "Q %.2f denser than S %.2f" % (q, s)


def test_xk_is_the_metal_class_and_xe_the_enstatite_one():
    """Most Tholen M-types are Bus-DeMeo Xk (13 of 24, Fornasier et al. 2010),
    and Xe's 0.49-um band is the E-types'.  Until 1.5.0 the two rows were
    swapped, so an Xk was valued as enstatite and an Xe as a core fragment."""
    t = ac.TAXONOMY_COMPOSITION
    assert t["Xk"]["metal_fraction"] > t["Xe"]["metal_fraction"]
    assert t["Xk"]["density_est_gcm3"] > t["Xe"]["density_est_gcm3"]
    assert ac.pgm_enrichment_for_type("Xk") == ac.pgm_enrichment_for_type("M")
    assert "enstatite" in t["Xe"]["composition"].lower()


@pytest.mark.parametrize("cls", ["B", "C", "Cb", "Cg", "Cgh", "Ch", "F", "G"])
def test_hydrated_c_types_carry_the_carbon_their_meteorites_do(cls):
    """CI chondrites 3.5-3.9 wt% C, Bennu 4.5-4.7, Ryugu ~4.0.  The 0.20-0.30
    these rows carried until 1.5.0 was five to seven times any measurement."""
    assert 0.02 <= ac.TAXONOMY_COMPOSITION[cls]["carbon_fraction"] <= 0.06


@pytest.mark.parametrize("cls", ["D", "Z", "T", "P"])
def test_primitive_types_carry_tagish_lakes_carbon(cls):
    """1.10.0 (rc-075): Tagish Lake 4.11 and 4.13 wt% C, Tarda 3.65-3.78
    (Glavin et al. 2025, ED Table 1).  The 0.25-0.30 these rows carried was
    a comet's, six to seven times the meteorite their accessories follow."""
    assert 0.03 <= ac.TAXONOMY_COMPOSITION[cls]["carbon_fraction"] <= 0.05


@pytest.mark.parametrize("cls", ["S", "Sa", "Sk", "Sl", "Sq", "Sr", "Sv", "Q"])
def test_ordinary_chondrite_classes_carry_ll_to_l_metal(cls):
    """LL 3.56 and L 8.33 wt% Fe-Ni-Co (Jarosewich 1990).  0.15 was H-chondrite
    metal, and 0.20 more than any ordinary chondrite."""
    assert 0.0356 <= ac.TAXONOMY_COMPOSITION[cls]["metal_fraction"] <= 0.0833


def test_every_class_carries_the_schema():
    keys = {"group", "composition", "minerals", "density_est_gcm3"}
    for name, entry in ac.TAXONOMY_COMPOSITION.items():
        assert keys <= set(entry), "%s is missing %s" % (name, keys - set(entry))


# ---------------------------------------------------------------------------
# 3. PGM enrichment
# ---------------------------------------------------------------------------
def test_pgm_falls_back_by_first_character_then_to_one():
    """An unlisted sub-type inherits its parent class, not chondritic.

    And the default is 1.0 rather than 0.0, so an unknown body is valued as
    ordinary rather than as worthless.
    """
    parent = ac.PGM_ENRICHMENT_BY_TYPE["M"]
    assert ac.pgm_enrichment_for_type("M") == parent
    assert ac.pgm_enrichment_for_type("Mq") == parent
    assert ac.pgm_enrichment_for_type("Zz") == 1.0
    assert ac.pgm_enrichment_for_type(None) == 1.0
    assert ac.pgm_enrichment_for_type("") == 1.0


def test_pgm_table_holds_positive_multipliers():
    """Every row is a factor on chondritic PGM content, so it is above zero.

    A zero or negative row would price that class's metal as worthless or
    worse, and the fallback test above cannot see it: it reads one row.
    """
    bad = {k: v for k, v in ac.PGM_ENRICHMENT_BY_TYPE.items()
           if not (isinstance(v, (int, float)) and v > 0)}
    assert not bad


def test_pgm_direction_matches_differentiation_history():
    """Core fragments are enriched, basaltic crust is depleted."""
    assert ac.pgm_enrichment_for_type("M") > 1.0     # core fragment
    assert ac.pgm_enrichment_for_type("V") < 1.0     # Vesta / HED crust
    assert ac.pgm_enrichment_for_type("C") == 1.0    # never differentiated


@pytest.mark.parametrize("cls,want", [("S", 1.55), ("Sq", 1.55), ("Q", 1.55),
                                      ("K", 1.16), ("L", 1.86)])
def test_chondritic_metal_pgm_is_bulk_over_metal(cls, want):
    """1.9.0 (rc-140): CI bulk PGM+Au 3.438 ppm (Lodders 2010) held in the
    class's metal, against the 37 ppm baseline.  Pinned by value, so a metal
    fraction revised later shows up here as a moved factor."""
    assert ac.pgm_enrichment_for_type(cls) == want


def test_s_complex_metal_pgm_sits_in_kargels_ll_range():
    """The second route: LL-chondrite metal carries 50-220 ppm (Kargel 1994)."""
    assert 50 <= 37.0 * ac.pgm_enrichment_for_type("S") <= 220


# ---------------------------------------------------------------------------
# 4. _by_distinct
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("data", [
    ["C", "M", None, "V", "Cgh", float("nan"), "M"],
    [None, None],
    ["Zz", "Zz", "C"],
    [],
])
def test_by_distinct_equals_a_per_row_apply(data):
    """The distinct-value optimisation still equals the `.apply` it replaced.

    It was argued from "all 12 derived columns identical" on one catalog,
    which is a measurement of one run rather than a property.

    THE NaN CASES ARE THE POINT.  Two NaNs are not equal, so this is exactly
    where a missing value falls through a lookup that `nan != nan` breaks.

    AND THE FIXTURE'S LOOKUP MUST BE TOTAL, OR THIS TEST CANNOT FAIL.  Written
    as `TAXONOMY_COMPOSITION.get(t, {}).get("group")` it returns None for an
    unknown key, so an implementation that DROPS NaN keys and one that handles
    them agree on NaN -- both give a missing value -- and the path this test
    exists for goes invisible.  The real chain falls back to `Unknown`, so the
    fixture does too, and a dropped key then shows as a missing value where a
    real one is owed.
    """
    def fn(t):
        return (ac.TAXONOMY_COMPOSITION.get(t)
                or ac.TAXONOMY_COMPOSITION["Unknown"]).get("group")

    s = pd.Series(data, dtype="object")
    fast = list(_by_distinct(s, fn).fillna("<NA>"))
    slow = list(s.apply(fn).fillna("<NA>")) if len(s) else []
    assert fast == slow


# ---------------------------------------------------------------------------
# 5. lookup
# ---------------------------------------------------------------------------
def _quiet(frame, query):
    """`lookup_asteroid` with its report suppressed.

    It prints on a miss, which is right for somebody at a prompt and is noise
    in a test whose expected result on one probe IS a miss.
    """
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        return ac.lookup_asteroid(frame, query)


def test_lookup_survives_regex_metacharacters():
    """`str.contains` without `regex=False` is the trap.

    "(1) Ceres" made an unbalanced bracket raise `re.PatternError`, and made
    the bracketed form match the unbracketed one.
    """
    meta = pd.DataFrame({"designation": ["1", "2024 BX1"],
                         "name": ["(1) Ceres", "z"]})
    assert len(_quiet(meta, "(1) Ceres")) == 1
    assert len(_quiet(meta, "1 Ceres")) == 0, \
        "'1 Ceres' cross-matched: the bracketed form is not a regex"


def test_lookup_handles_an_int64_designation_column():
    """A numbered asteroid's designation looks like an integer.

    A frame built from a slice where every row happens to be numbered comes
    back int64, and a string comparison then matches nothing: "expected one
    row, found 0" about a body that is right there in the file.
    """
    ints = pd.DataFrame({"designation": pd.Series([1, 433, 69260], dtype="int64"),
                         "name": ["Ceres", "Eros", "x"]})
    assert len(_quiet(ints, "433")) == 1


def test_lookup_never_matches_a_missing_value():
    """A missing name is not the string "nan", "<NA>" or "None".

    Under pandas 2, `astype(str)` spells a missing name "nan", and "NA" or
    "nan" matched every unnamed body in the catalog -- ~1.54 M rows of the
    `data-2026-09-25` release read back from its CSV.
    """
    frame = pd.DataFrame({
        "designation": ["1", "2", "3"],
        "name": pd.Series(["Ceres", np.nan, None], dtype=object),
        "provisional_designation": pd.Series(["A801 AA", np.nan, pd.NA], dtype=object),
    })
    for probe in ("nan", "NA", "None", "<NA>"):
        assert len(_quiet(frame, probe)) == 0, "%r matched a missing value" % probe


def test_a_blank_lookup_matches_nothing():
    """Not everything: the CLI prints what this returns."""
    frame = pd.DataFrame({"designation": ["1", "2"], "name": ["Ceres", "Pallas"]})
    assert len(_quiet(frame, "   ")) == 0
