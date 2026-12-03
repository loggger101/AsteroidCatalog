# -*- coding: utf-8 -*-
"""The SsODNet property-reference map (General_Research rc-768), offline."""

import pandas as pd

from asteroid_catalog import CatalogConfig
from asteroid_catalog import ssodnet_refs as R
from asteroid_catalog.release import SSODNET_REFS_CSV

_BIB = [{"shortbib": "Russell+2016", "bibcode": "2016Sci...353.1008R",
         "doi": "10.1126/science.aaf4219"}]


def _card(cid, number, mass=9.38e20, diameter=939.4):
    return {"id": cid, "number": number,
            "ssocard": {"version": "1.2.4", "datetime": "2026-09-14T23:00:01+00:00"},
            "parameters": {"physical": {
                "diameter": {"value": diameter, "bibref": _BIB},
                "mass": {"value": mass, "bibref": _BIB},
                "density": {"value": 2160.0, "bibref": []},
                "absolute_magnitude": {"H": {"value": 3.3}, "bibref": _BIB},
                "taxonomy": {"class": "C", "bibref": _BIB}}}}


def _frame():
    return pd.DataFrame({
        "designation": ["1", "469705", "2"],
        "ssodnet_id": ["Ceres", "��Kagara", "Pallas"],
        "estimated_mass_kg": [9.38e20, 1.0e18, None],
        "density_gcm3": [2.16, None, None],
        "diameter_km": [939.4, 170.0, 513.0],
        "spectral_type": ["C", None, "B"],
        "absolute_magnitude_h": [3.3, None, 4.1],
    })


class _Resp:
    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self._body


def test_only_bodies_with_a_mass_or_density_are_mapped():
    assert list(R.bodies_to_map(_frame())["ssodnet_id"]) == ["Ceres", "��Kagara"]


def test_the_map_names_each_values_reference(monkeypatch):
    asked = []

    def fake_get(url, timeout):
        asked.append(url)
        if "Ceres" in url:          # the garbled id finds nothing
            return _Resp([_card("Ceres", 1)])
        return _Resp([_card("Kagara", 469705, mass=1.0e18, diameter=170.0)])

    monkeypatch.setattr(R.requests, "get", fake_get)
    monkeypatch.setattr(R, "PAUSE_S", 0)
    df = R.property_refs(_frame(), CatalogConfig())
    assert len(asked) == 2, "one batch, then the number retry"
    assert "469705" in asked[1]
    ceres = df[df["ssodnet_id"] == "Ceres"].set_index("property")
    assert ceres.loc["estimated_mass_kg", "bibcode"] == "2016Sci...353.1008R"
    assert ceres.loc["estimated_mass_kg", "status"] == "resolved"
    assert ceres.loc["density_gcm3", "status"] == "no bibref in card"
    assert abs(ceres.loc["density_gcm3", "card_value"] - 2.16) < 1e-12, "kg/m^3 to g/cm^3"
    assert ceres.loc["spectral_type", "values_agree"]
    kag = df[df["designation"] == "469705"]
    assert set(kag["status"]) == {"resolved"}, "found again by number"
    assert "Pallas" not in set(df["ssodnet_id"])


def test_a_card_whose_value_differs_is_flagged():
    row = pd.Series({"designation": "1", "ssodnet_id": "Ceres",
                     "estimated_mass_kg": 9.0e20})
    out = R.property_rows(row, _card("Ceres", 1))
    assert out[0]["status"].startswith("card value differs")


def test_a_failed_request_marks_its_bodies_unavailable(monkeypatch):
    def boom(url, timeout):
        raise R.requests.exceptions.ConnectionError("down")

    monkeypatch.setattr(R.requests, "get", boom)
    df = R.property_refs(_frame(), CatalogConfig())
    assert set(df["status"]) == {"card unavailable"}
    assert R.refs_summary(df)["bodies"] == 2


def test_the_two_filenames_agree():
    assert R.REFS_FILENAME == SSODNET_REFS_CSV


# ── 0.17.0: spins, the card's method, and what the catalog published ──────────
_RUSSELL = [{"shortbib": "Russell+2016", "bibcode": "2016Sci...353.1008R", "doi": ""}]
_OTHER = [{"shortbib": "Other+2001", "bibcode": "2001X......1O", "doi": ""}]


def _spin_card(*periods_and_refs):
    card = _card("Ceres", 1)
    card["parameters"]["physical"]["spins"] = [
        {"period": {"value": p}, "technique": "LC", "bibref": refs,
         "links": {"selection": "https://example.invalid/spins:id=%d" % i}}
        for i, (p, refs) in enumerate(periods_and_refs)]
    return card


def test_a_spin_maps_to_the_solution_whose_period_it_imported():
    """General_Research rc-871: Ceres's mass and spin, and only the mass was
    cited.  The imported period finds its own solution, not the first."""
    row = pd.Series({"designation": "1", "ssodnet_id": "Ceres",
                     "rotation_period_h": 9.07417})
    card = _spin_card((9.1, _OTHER), (9.07417, _RUSSELL))
    spin = [e for e in R.property_rows(row, card)
            if e["property"] == "rotation_period_h"]
    assert len(spin) == 1
    assert spin[0]["status"] == "resolved"
    assert spin[0]["shortbib"] == "Russell+2016"
    assert spin[0]["method"] == "LC"
    assert spin[0]["selection"].endswith("id=1")


def test_a_spin_no_solution_matches_reports_the_cards_first_as_differing():
    row = pd.Series({"designation": "1", "ssodnet_id": "Ceres",
                     "rotation_period_h": 7.0})
    card = _spin_card((9.1, _OTHER), (9.07417, _RUSSELL))
    spin = [e for e in R.property_rows(row, card)
            if e["property"] == "rotation_period_h"][0]
    assert spin["card_value"] == 9.1
    assert spin["status"].startswith("card value differs")
    assert spin["shortbib"] == "Other+2001"


def test_a_computed_value_names_what_it_was_computed_from():
    """rc-1002: Pallas's card albedo is Computed from the same card's diameter
    and H; the map used to keep only Berthier+2023 and drop both."""
    card = _card("Ceres", 1)
    phys = card["parameters"]["physical"]
    phys["albedo"] = {"value": 0.09, "bibref": [{"shortbib": "Berthier+2023"}],
                      "method": [{"label": "Computed"}],
                      "links": {"selection": "https://example.invalid/diamalbedo:id=7"}}
    phys["diameter"]["method"] = [{"label": "ADAM"}, {"label": "KOALA"}]
    row = pd.Series({"designation": "1", "ssodnet_id": "Ceres", "albedo": 0.09,
                     "diameter_km": 939.4})
    got = {e["property"]: e for e in R.property_rows(row, card)}
    assert got["albedo"]["method"] == "Computed"
    assert got["albedo"]["selection"].endswith("id=7")
    assert got["albedo"]["computed_from"] == (
        "diameter: Russell+2016 | absolute_magnitude: Russell+2016")
    assert got["diameter_km"]["method"] == "ADAM;KOALA"
    assert got["diameter_km"]["computed_from"] == "", "not Computed"


def test_catalog_selected_says_whether_the_published_value_is_ssodnets(monkeypatch):
    """rc-1002: 'resolved' is agreement with what SsODNet supplied, not proof
    the catalog published it.  Pallas's albedo was JPL's."""
    monkeypatch.setattr(R.requests, "get",
                        lambda url, timeout: _Resp([_card("Ceres", 1),
                                                    _card("Kagara", 469705, mass=1.0e18,
                                                          diameter=170.0)]))
    monkeypatch.setattr(R, "PAUSE_S", 0)
    catalog = pd.DataFrame({"designation": ["1"],
                            "diameter_provider": ["JPL SBDB"],
                            "mass_provider": ["SsODNet"],
                            "h_provider": [pd.NA]})
    df = R.property_refs(_frame(), CatalogConfig(), catalog)
    ceres = df[df["designation"] == "1"].set_index("property")["catalog_selected"]
    assert not bool(ceres["diameter_km"]), "JPL won the merge"
    assert bool(ceres["estimated_mass_kg"])
    assert not bool(ceres["absolute_magnitude_h"]), "no provider: not SsODNet's"
    assert pd.isna(ceres["density_gcm3"]), "no provider column for density"
    kag = df[df["designation"] == "469705"]["catalog_selected"]
    assert kag.isna().all(), "a body the catalog does not hold"
    # Without the catalog the column is empty, never a guess.
    assert R.property_refs(_frame(), CatalogConfig())["catalog_selected"].isna().all()


def test_mass_method_reports_how_the_published_mass_was_reached(monkeypatch):
    """1.18.0 (owner's decision on General_Research rc-904): the card's mass
    method beside the mass, only where the published mass is SsODNet's and
    the card agrees; a Computed mass is visible as such, mass_measured is not
    touched here."""
    ceres = _card("Ceres", 1)
    ceres["parameters"]["physical"]["mass"]["method"] = [{"label": "Computed"}]
    kag = _card("Kagara", 469705, mass=1.0e18, diameter=170.0)
    kag["parameters"]["physical"]["mass"]["method"] = [{"label": "Bin-Genoid"}]
    monkeypatch.setattr(R.requests, "get", lambda url, timeout: _Resp([ceres, kag]))
    monkeypatch.setattr(R, "PAUSE_S", 0)
    catalog = pd.DataFrame({"designation": ["1", "469705", "2"],
                            "mass_provider": ["SsODNet", "MP3C", pd.NA]})
    refs = R.property_refs(_frame(), CatalogConfig(), catalog)
    got = R.mass_method(catalog, refs)
    assert got.iloc[0] == "Computed"
    assert pd.isna(got.iloc[1]), "another source's mass was published"
    assert pd.isna(got.iloc[2]), "not mapped"
    assert R.mass_method(catalog, None).isna().all()
