# -*- coding: utf-8 -*-
"""The whole of what each class is made of (makeup.py) adds up, and to the right chemistry.

The elements are not typed anywhere: they come out of the minerals' formulas.
So a laboratory's analysis of the analogue is a check the table can fail, and
the tests at the foot make it fail.
"""

import pytest

from asteroid_catalog import makeup as mk
from asteroid_catalog import mineralogy as mi
from asteroid_catalog.taxonomy import TAXONOMY_COMPOSITION as T
from asteroid_catalog.taxonomy import X_SPLIT_ROWS

CLASSES = [c for c in T if c != "Unknown"]
TYPED = [c for c in CLASSES if c not in X_SPLIT_ROWS]


@pytest.mark.parametrize("cls", CLASSES)
def test_every_class_adds_up_to_the_whole_body(cls):
    """Nothing is left over: that is the point of it."""
    found = mk.mineral_makeup(cls)
    assert sum(found.values()) == pytest.approx(1.0, abs=1e-12)
    assert all(f > 0.0 for f in found.values())
    assert sum(mk.element_fractions(cls).values()) == pytest.approx(1.0, abs=1e-12)


def test_unknown_has_none():
    """As it has no coarse fractions."""
    assert mk.mineral_makeup("Unknown") is None
    assert mk.makeup_json("Unknown") is None
    assert mk.element_fractions("Unknown") is None


@pytest.mark.parametrize("cls", TYPED)
def test_the_owners_figures_are_kept(cls):
    """Metal and ice are the coarse row's, and carbon is, or is a measured one."""
    found = mk.mineral_makeup(cls)

    def total(*kinds):
        """The mass in these kinds of mineral."""
        return sum(f for m, f in found.items() if mk.MINERALS[m][0] in kinds)

    assert total("metal") == pytest.approx(T[cls]["metal_fraction"], abs=1e-12)
    assert total("ice") == pytest.approx(T[cls]["ice_fraction"], abs=1e-12)
    assert total("carbon") == pytest.approx(mk.CARBON.get(cls, T[cls]["carbon_fraction"]),
                                            abs=1e-12)


@pytest.mark.parametrize("cls", TYPED)
def test_the_metal_divides_as_the_detailed_phases_do(cls):
    """One alloy, told once: the two columns may not disagree about it."""
    detailed, found = mi.detailed_fractions(cls), mk.mineral_makeup(cls)
    for name, (kind, _, _) in mk.MINERALS.items():
        if kind == "metal":
            assert found.get(name, 0.0) == pytest.approx(detailed.get(name, 0.0), abs=1e-12)


def test_every_class_has_an_analogue_and_every_share_a_mineral():
    """No row can be left out, or name something with no formula."""
    assert set(mk.ANALOGUE) | set(X_SPLIT_ROWS) == set(CLASSES)
    assert set(mk.IRON_SHARE) == set(mk.ANALOGUE)
    families = {"sulfide", "carbonate", "clay", "plagioclase", *mk._ENDS}
    for cls, shares in mk.ANALOGUE.items():
        assert not set(shares) - set(mk.MINERALS) - families, cls
        assert min(shares.values()) > 0.0, cls
    for cls, families in mk.SPLIT.items():
        for name, parts in families.items():
            assert sum(parts.values()) == pytest.approx(1.0, abs=1e-12), (cls, name)
    for ends in [mk._FELDSPAR_OC, *mk.FELDSPAR.values()]:
        assert sum(ends) == pytest.approx(1.0, abs=1e-12)


def test_formulas_are_the_minerals_they_say():
    """Against handbook figures: a typed formula is where a slip would hide."""
    for mineral, element, percent in [
            ("troilite", "S", 36.5), ("olivine (Mg)", "Mg", 34.6), ("olivine (Fe)", "Fe", 54.8),
            ("enstatite", "Si", 28.0), ("plagioclase (Ca)", "Al", 19.4), ("magnetite", "Fe", 72.4),
            ("calcite", "Ca", 40.0), ("chromite", "Cr", 46.5), ("ilmenite", "Ti", 31.6),
            ("water", "H", 11.2), ("silica", "O", 53.3), ("chlorapatite", "P", 17.8),
            ("spinel", "Al", 37.9), ("schreibersite", "P", 15.4), ("kamacite", "Ni", 6.5)]:
        assert 100 * mk.mineral_elements(mineral)[element] == pytest.approx(percent, abs=0.15)


# How far each element may sit from the laboratory's, as a share of its figure.
# The wide ones are what the table is known to miss: CI's sulfate and organic
# sulfur, nickel in the CM clay, and a clay a little drier and purer than CI's.
MISSES = {("C", "S"): 0.40, ("C", "Mg"): 0.30, ("C", "Si"): 0.25, ("C", "Al"): 0.26,
          ("C", "Ca"): 0.21, ("C", "Cr"): 0.18, ("Cg", "Ni"): 0.60, ("K", "Ca"): 0.40,
          ("K", "Mg"): 0.25, ("S", "Co"): 0.65, ("Cg", "Al"): 0.21}


@pytest.mark.parametrize("cls, element", [(c, e) for c, row in mk.MEASURED.items() for e in row])
def test_the_chemistry_is_the_analogues(cls, element):
    """What the minerals come to is what the meteorite holds, within 15% or the miss named."""
    found = 100 * mk.element_fractions(cls)[element]
    assert found == pytest.approx(mk.MEASURED[cls][element], rel=MISSES.get((cls, element), 0.15))


def test_no_allowance_is_wider_than_it_need_be():
    """An allowance nothing uses is a permission still being granted."""
    for (cls, element), allowed in MISSES.items():
        want = mk.MEASURED[cls][element]
        off = abs(100 * mk.element_fractions(cls)[element] - want) / want
        assert 0.15 < off, (cls, element, off)
        assert allowed - off < 0.06, (cls, element, off)


def test_the_check_can_fail(monkeypatch):
    """An S-type with the old carbon's worth of iron moved into its olivine is caught."""
    monkeypatch.setitem(mk.IRON_SHARE, "S", dict(mk.IRON_SHARE["S"], olivine=0.9))
    with pytest.raises(AssertionError):
        test_the_chemistry_is_the_analogues("S", "Fe")


def test_more_water_than_clay_is_refused(monkeypatch):
    """A clay cannot hold more than itself."""
    monkeypatch.setitem(mk.ANALOGUE, "C", dict(mk.ANALOGUE["C"], clay=0.02, magnetite=0.9))
    with pytest.raises(ValueError, match="more water than its clay"):
        mk.mineral_makeup("C")
