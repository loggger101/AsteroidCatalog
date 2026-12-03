# -*- coding: utf-8 -*-
"""Gaia DR4: the parse, the download's checks, the merge, and the classifier.

`gaia_dr4_sample.json` holds real DR4 rows of both tables, copied
programmatically from the MD5-checked CDN files (2026-12-02): Vesta, Hygiea,
Thetis, Hektor and Eros (listed twice by DR4), a clean retrograde spin, a
flagged one, a flag of 0 with no period, a comet, a planetary satellite and an
unnumbered asteroid.  So the parse is tested against DR4's own layout and the
classifier against real spectra of bodies whose class is known.  No test
touches the network.
"""

import io
import json
import os

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import requests

import asteroid_catalog.gaia as gaia
import asteroid_catalog.gaia_taxonomy as gt
from asteroid_catalog import CatalogConfig, set_verbose
from asteroid_catalog.derive import _albedo_for_derivation
from asteroid_catalog.enrich import enrich_composition
from asteroid_catalog.gaia_class_model import MODEL
from asteroid_catalog.merge import merge_sources
from asteroid_catalog.release import (
    GAIA_ACKNOWLEDGEMENT, GAIA_LICENCE_NOTE, SOURCE_NAMES, _notes as release_notes,
)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ARRAYS = ("wavelength", "reflectance_spectrum", "reflectance_spectrum_error",
           "reflectance_spectrum_flag", "taxonomic_class_probabilities")


def _sample():
    with open(os.path.join(_HERE, "gaia_dr4_sample.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    src = pd.DataFrame(doc["sso_source"])
    spec = pd.DataFrame(doc["sso_reflectance_spectrum"])
    for df in (src, spec):
        for c in _ARRAYS:
            if c in df.columns:
                df[c] = df[c].map(lambda v: np.asarray(v) if v is not None else None)
    return src, spec, doc["picked"]


def _pv():
    with open(os.path.join(_HERE, "gaia_dr4_sample.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    return (pd.DataFrame(doc["asteroid_family_proper_elements"]),
            pd.DataFrame(doc["astrometric_satellite_phys_model"]))


@pytest.fixture(scope="module")
def sample():
    return _sample()


@pytest.fixture(scope="module")
def pv():
    return _pv()


@pytest.fixture(scope="module")
def combined(sample, pv):
    src, spec, _ = sample
    family, binary = pv
    return gaia.combine(src, spec, family, binary).set_index("designation")


# ─── the parse ──────────────────────────────────────────────────────────────
def test_numbers_and_lower_case_provisional_designations_key_like_jpl(sample):
    src, _, _ = sample
    keys = set(gaia.designations(src))
    assert {"4", "10", "17", "624", "433"} <= keys
    assert {"2009 VY103", "2010 TU36", "2014 QW168"} <= keys   # DR4 writes "2009 vy103"


def test_only_asteroids_with_a_value_are_returned(combined):
    assert list(combined.reset_index().columns) == gaia.GAIA_COLUMNS
    assert combined["source_gaia"].all()
    assert "C/2016 A8" not in combined.index                    # a comet (type 4)
    assert not combined.index.str.contains("pulcova", case=False).any()  # a satellite
    assert "2017 UG83" not in combined.index      # flags 0, no period, no spectrum


def test_a_clean_solution_is_taken_and_the_sign_is_the_spin_sense(combined):
    thetis, vy103 = combined.loc["17"], combined.loc["2009 VY103"]
    assert thetis["rotation_period_h"] == pytest.approx(12.26601565506332)
    assert thetis["gaia_spin_retrograde"] is False or thetis["gaia_spin_retrograde"] == False  # noqa: E712
    assert vy103["rotation_period_h"] == pytest.approx(65.33866446322969)   # DR4: -65.34
    assert bool(vy103["gaia_spin_retrograde"]) is True
    assert thetis["gaia_spin_period_h"] == thetis["rotation_period_h"]
    for c in ("gaia_pole_lon_deg", "gaia_pole_lat_deg", "gaia_pole2_lat_deg",
              "gaia_axis_ratio_ba", "gaia_axis_ratio_ca"):
        assert np.isfinite(thetis[c]), c


def test_a_flagged_solution_is_refused_whole(combined):
    # Eros: flags 72 (bits 3 and 6); 2014 QW168: flag 8.  Both keep their
    # spectrum, neither keeps any part of the solution.
    for key in ("433", "2014 QW168"):
        row = combined.loc[key]
        assert np.isnan(row["rotation_period_h"]) and pd.isna(row["gaia_spin_retrograde"])
        assert np.isnan(row["gaia_pole_lat_deg"]) and np.isnan(row["gaia_axis_ratio_ba"])
        assert pd.isna(row["gaia_n_photometry_transits"])
        assert row["gaia_n_spectra"] > 0


def test_eros_listed_twice_keeps_the_row_with_the_spectrum(sample, combined):
    src, spec, picked = sample
    assert (src["source_id"] == picked["eros"]).sum() == 2
    assert (spec["source_id"] == picked["eros"]).sum() == 2
    assert combined.index.tolist().count("433") == 1
    assert combined.loc["433", "gaia_spectral_class"] == "S"


def test_a_body_listed_twice_with_two_spectra_is_one_spectrum(sample):
    _, spec, picked = sample
    vesta = spec[spec["source_id"] == picked["vesta"]]
    doubled = pd.concat([spec, vesta], ignore_index=True)
    sid, X, sig = gt.features(doubled)
    assert sid.is_unique and len(sid) == len(gt.features(spec)[0])


def test_proper_elements_are_carried_beside_mp3cs_and_a_failed_record_is_blanked(combined):
    eos = combined.loc["221"]          # in DR4's family table, and Eos's own family
    assert eos["gaia_proper_semi_major_axis_au"] == pytest.approx(3.012625, abs=1e-6)
    assert eos["gaia_proper_eccentricity"] == pytest.approx(0.072545, abs=1e-6)
    assert eos["gaia_proper_inclination_deg"] == pytest.approx(np.degrees(np.arcsin(0.17131)),
                                                               abs=1e-3)
    assert eos["gaia_family_id"] == 221
    # 91 Aegina: e_p 1.058 beside an osculating e near 0.1, a failed
    # computation.  Blanked whole, and with nothing else from Gaia, not returned.
    assert "91" not in combined.index
    assert "proper_semi_major_axis_au" not in combined.columns    # MP3C's stays MP3C's


def test_a_binary_candidate_is_flagged_and_no_one_else_is_called_single(combined):
    assert combined.loc["10", "gaia_binary_candidate"] == True     # noqa: E712  Hygiea
    assert combined.loc["30", "gaia_binary_candidate"] == True     # noqa: E712  Urania
    assert pd.isna(combined.loc["17", "gaia_binary_candidate"])    # not False
    assert str(combined["gaia_binary_candidate"].dtype) == "boolean"


def test_dr4s_own_class_is_carried_and_never_read_as_a_type(combined):
    assert combined.loc["4", "gaia_dr4_class"] == 33
    assert 0 < combined.loc["4", "gaia_dr4_class_prob"] <= 1


def test_a_spectrum_off_the_dr4_grid_is_a_format_change(sample):
    _, spec, _ = sample
    moved = spec.copy()
    moved["wavelength"] = moved["wavelength"].map(lambda w: None if w is None else w + 5.0)
    with pytest.raises(ValueError, match="no 480 nm band|wavelength grid"):
        gaia.spectra_matrix(moved, (480, 520))


def test_the_md5_list_is_read_as_esa_writes_it():
    text = ("eb63fc4ec321877474fce830455c9729  ./data/bin=00/SsoSource_00_001.parquet\n"
            "95a026d931718ffd023d6f348c0f9c8e  ./data/bin=01/SsoSource_01_001.parquet\n"
            "<html>\n")
    assert gaia.parse_md5_list(text) == [
        ("eb63fc4ec321877474fce830455c9729", "data/bin=00/SsoSource_00_001.parquet"),
        ("95a026d931718ffd023d6f348c0f9c8e", "data/bin=01/SsoSource_01_001.parquet")]


# ─── the classifier ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("key,cls", [("4", "V"), ("10", "C"), ("17", "S"), ("624", "D"),
                                     ("433", "S")])
def test_known_bodies_get_their_known_class(combined, key, cls):
    # Vesta V, Hygiea C, Thetis S, Hektor D (a Jupiter Trojan), Eros S.
    assert combined.loc[key, "gaia_spectral_class"] == cls
    assert combined.loc[key, "gaia_spectral_class_prob"] >= MODEL["threshold"]
    assert combined.loc[key, "gaia_spectral_classifier"] == MODEL["name"]


def test_below_the_threshold_nothing_is_committed(combined):
    row = combined.loc["2014 QW168"]
    assert row["gaia_spectral_class_prob"] < MODEL["threshold"]
    assert pd.isna(row["gaia_spectral_class"])


def test_noise_flattens_the_probabilities(sample):
    _, spec, picked = sample
    sid, X, sig = gt.features(spec)
    i = list(sid).index(picked["vesta"])
    clean = gt.lda_proba(MODEL, X[i:i + 1], sig[i:i + 1])[0]
    noisy = gt.lda_proba(MODEL, X[i:i + 1], sig[i:i + 1] * 50)[0]
    assert clean.max() > 0.99 and noisy.max() < clean.max()
    assert np.isclose(clean.sum(), 1) and np.isclose(noisy.sum(), 1)


def test_the_pinned_model_is_what_the_code_reads():
    assert tuple(MODEL["feature_bands_nm"]) == gt.FEATURE_BANDS_NM
    assert MODEL["labels"] == list(gt.LABELS)
    assert len(MODEL["means"]) == len(MODEL["labels"]) == len(MODEL["priors"])
    cov = np.asarray(MODEL["covariance"])
    assert cov.shape == (len(gt.FEATURE_BANDS_NM),) * 2 and np.allclose(cov, cov.T)
    assert np.all(np.linalg.eigvalsh(cov) > 0)
    # It was pinned because it met the bar it was trained to, and it beat the
    # albedo rule it stands in for on the same bodies.
    m = MODEL["metrics"]
    assert m["accuracy_committed"] >= 0.85
    assert m["placeholder_accuracy_where_albedo"] > m["albedo_rule_accuracy"]


def test_every_training_label_has_a_composition_and_an_albedo():
    from asteroid_catalog.derive import ALBEDO_BY_SPECTRAL_TYPE
    from asteroid_catalog.taxonomy import TAXONOMY_COMPOSITION
    for label in gt.LABELS:
        assert label in TAXONOMY_COMPOSITION and label in ALBEDO_BY_SPECTRAL_TYPE


def test_the_paper_map_replaces_the_placeholder_once_filled(monkeypatch, sample):
    src, spec, _ = sample
    assert isinstance(gt.active_classifier(), gt.GaussianPlaceholder)
    monkeypatch.setattr(gt, "DR4_CLASS_MAP", {33: "V", 29: "C"})
    monkeypatch.setattr(gt, "DR4_CLASS_MAP_SOURCE", "a test")
    clf = gt.active_classifier()
    assert isinstance(clf, gt.DR4PaperMap)
    out = gaia.combine(src, spec).set_index("designation")
    assert out.loc["4", "gaia_spectral_classifier"] == "gaia-dr4-paper-map"
    assert out.loc["4", "gaia_spectral_class"] == "V"
    assert pd.isna(out.loc["17", "gaia_spectral_class"])      # class 3: not mapped
    assert gt.source_label("gaia-dr4-paper-map") == "gaia_dr4"
    assert gt.source_label(MODEL["name"]) == "gaia_placeholder"


# ─── the download ───────────────────────────────────────────────────────────
def _parquet_bytes(df):
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df, preserve_index=False), buf)
    return buf.getvalue()


class _Reply:
    def __init__(self, status, content=b""):
        self.status_code, self.content = status, content
        self.text = content.decode("ascii", "replace")
        self.headers = {"content-length": str(len(content))}

    def iter_content(self, chunk_size):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def cdn(monkeypatch, sample, pv):
    """A fake ESA CDN: one Parquet file per table, its MD5 list beside it,
    laid out as ESA lays out each kind of table."""
    import hashlib
    src, spec, _ = sample
    family, binary = pv
    files = {gaia.SOURCE_TABLE: _parquet_bytes(src), gaia.SPECTRUM_TABLE: _parquet_bytes(spec),
             gaia.FAMILY_TABLE: _parquet_bytes(family), gaia.BINARY_TABLE: _parquet_bytes(binary)}
    box = {"files": files, "calls": [], "override": {}}

    def get(url, config, stream=False):
        box["calls"].append(url)
        for table, body in box["files"].items():
            name = table.rsplit("/", 1)[-1]
            rel = ("data/%s.parquet" % name if table.startswith("Performance_verification")
                   else "data/bin=00/%s_00_001.parquet" % name)
            if url == gaia.CDN_BASE + table + "/_MD5SUM.txt":
                if table in box["override"]:
                    return box["override"][table]
                md5 = box.get("md5", {}).get(table) or hashlib.md5(body).hexdigest()
                return _Reply(200, ("%s  ./%s\n" % (md5, rel)).encode("ascii"))
            if url == gaia.CDN_BASE + table + "/" + rel:
                return _Reply(200, body)
        return _Reply(404)
    monkeypatch.setattr(gaia, "_get", get)
    return box


def test_the_fetch_reads_every_table_and_caches_them(cdn, tmp_path):
    cfg = CatalogConfig(cache_dir=str(tmp_path))
    df = gaia.fetch_gaia(cfg)
    assert set(["4", "10", "17", "624", "433", "221"]) <= set(df["designation"])
    assert df.attrs["gaia_tables_missing"] == []
    n_first = len(cdn["calls"])
    gaia.fetch_gaia(cfg)
    # The second build asks only for the four MD5 lists; every file matched.
    assert len(cdn["calls"]) - n_first == 4


def test_a_missing_pv_table_costs_only_its_columns(cdn, tmp_path):
    from asteroid_catalog.gaia import build_info_entry
    cdn["override"][gaia.BINARY_TABLE] = _Reply(503)
    df = gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path)))
    assert df["rotation_period_h"].notna().any() and df["gaia_proper_eccentricity"].notna().any()
    assert df["gaia_binary_candidate"].isna().all()
    assert df.attrs["gaia_tables_missing"] == ["AstrometricSatellitePhysModel"]
    assert build_info_entry(df)["tables_missing"] == ["AstrometricSatellitePhysModel"]


def test_a_file_whose_md5_does_not_match_is_not_used(cdn, tmp_path):
    cdn["md5"] = {gaia.SOURCE_TABLE: "0" * 32}
    assert gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path))).empty
    assert not any(p.endswith(".parquet") for _, _, fs in os.walk(tmp_path) for p in fs
                   if "SsoSource" in p)


def test_a_cached_file_that_no_longer_matches_is_fetched_again(cdn, tmp_path):
    cfg = CatalogConfig(cache_dir=str(tmp_path))
    gaia.fetch_gaia(cfg)
    cached = [os.path.join(d, f) for d, _, fs in os.walk(tmp_path) for f in fs
              if f.startswith("SsoSource_00")]
    assert len(cached) == 1
    with open(cached[0], "r+b") as fh:       # one flipped byte: OneDrive, a bad disk
        fh.seek(100)
        b = fh.read(1)
        fh.seek(100)
        fh.write(bytes([b[0] ^ 0xFF]))
    n = len(cdn["calls"])
    assert not gaia.fetch_gaia(cfg).empty
    assert any(u.endswith("SsoSource_00_001.parquet") for u in cdn["calls"][n:])


@pytest.mark.parametrize("reply", [_Reply(503), _Reply(200, b"<html>maintenance</html>")])
def test_an_unreadable_list_is_an_empty_source_not_a_crash(cdn, tmp_path, reply):
    cdn["override"][gaia.SOURCE_TABLE] = reply
    assert gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path))).empty


def test_an_unreachable_cdn_falls_back_to_the_cached_list(cdn, tmp_path, monkeypatch):
    cfg = CatalogConfig(cache_dir=str(tmp_path))
    assert not gaia.fetch_gaia(cfg).empty

    def down(url, config, stream=False):
        raise requests.exceptions.ConnectionError("down")
    monkeypatch.setattr(gaia, "_get", down)
    assert not gaia.fetch_gaia(cfg).empty      # DR4 is frozen: the cache is as good


def test_a_moved_schema_is_said_in_a_quiet_run(cdn, tmp_path, sample, capsys):
    src, _, _ = sample
    cdn["files"][gaia.SOURCE_TABLE] = _parquet_bytes(src.drop(columns=["spin_period"]))
    set_verbose(False)
    assert gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path))).empty
    assert "schema moved" in capsys.readouterr().out


def test_a_gone_address_is_said_in_a_quiet_run(cdn, tmp_path, capsys):
    cdn["override"][gaia.SOURCE_TABLE] = _Reply(404)
    set_verbose(False)
    assert gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path))).empty
    assert "no longer exists" in capsys.readouterr().out


def test_the_limit_keeps_the_lowest_numbers(cdn, tmp_path):
    df = gaia.fetch_gaia(CatalogConfig(cache_dir=str(tmp_path), gaia_limit=2))
    assert df["designation"].tolist() == ["4", "10"]


# ─── the merge, the class and the albedo ────────────────────────────────────
def _jpl():
    return pd.DataFrame({
        "designation": ["4", "17", "2009 VY103"],
        "absolute_magnitude_h": [3.25, 7.9, 15.0],
        "diameter_km": [525.4, 90.0, np.nan],
        "rotation_period_h": [5.342, np.nan, np.nan],
        "semi_major_axis_au": [2.36, 2.47, 2.8],
        "source_jpl": True})


def test_gaia_periods_rank_last_and_fill_only_gaps(combined):
    g = combined.reset_index()
    m = merge_sources({"JPL SBDB": _jpl(), "Gaia DR4": g}).set_index("designation")
    # Vesta: JPL's 5.342 h stands; Gaia's doubled 10.97 h only makes the
    # sources disagree (DR4 has Vesta, a prograde rotator, retrograde too).
    assert m.loc["4", "rotation_period_h"] == 5.342
    assert m.loc["4", "rotation_period_provider"] == "JPL SBDB"
    assert m.loc["4", "rotation_period_n_sources"] == 2
    assert not bool(m.loc["4", "rotation_period_sources_agree"])
    assert m.loc["4", "gaia_spin_period_h"] == pytest.approx(10.973126632791349)
    # Thetis: no other period, so Gaia's is the one used, and said to be.
    assert m.loc["17", "rotation_period_h"] == pytest.approx(12.26601565506332)
    assert m.loc["17", "rotation_period_provider"] == "Gaia DR4"
    assert m.loc["17", "sources"] == "JPL SBDB;Gaia DR4"
    assert "Gaia DR4" in SOURCE_NAMES


def _typed(**cols):
    base = {"designation": ["a"], "semi_major_axis_au": [2.5], "diameter_km": [5.0],
            "absolute_magnitude_h": [14.0]}
    base.update(cols)
    return pd.DataFrame(base)


def test_a_gaia_class_fills_only_a_missing_type():
    df = pd.concat([
        _typed(designation=["measured"], spectral_type=["Ch"], gaia_spectral_class=["S"],
               gaia_spectral_classifier=[MODEL["name"]]),
        _typed(designation=["gaia"], spectral_type=[None], albedo=[0.05],
               gaia_spectral_class=["S"], gaia_spectral_classifier=[MODEL["name"]]),
        _typed(designation=["uncommitted"], spectral_type=[None], albedo=[0.05],
               gaia_spectral_class=[None], gaia_spectral_classifier=[MODEL["name"]]),
    ], ignore_index=True).set_index("designation", drop=False)
    out = enrich_composition(df).set_index("designation")
    assert (out.loc["measured", "spectral_type"], out.loc["measured", "spectral_type_source"]) \
        == ("Ch", "source")
    # Its albedo says C (0.05 < 0.10), but the spectrum is read first.
    assert (out.loc["gaia", "spectral_type"], out.loc["gaia", "spectral_type_source"]) \
        == ("S", "gaia_placeholder")
    assert (out.loc["uncommitted", "spectral_type"], out.loc["uncommitted", "spectral_type_source"]) \
        == ("C", "albedo")


def test_a_measured_class_is_checked_against_its_gaia_spectrum_and_never_changed():
    rows = [("sq", "Sq", "S"), ("ch", "Ch", "S"), ("r", "R", "S"),
            ("inferred", None, "C"), ("uncommitted", "S", None)]
    df = pd.concat([_typed(designation=[d], spectral_type=[t], albedo=[0.05],
                           gaia_spectral_class=[g], gaia_spectral_classifier=[MODEL["name"]])
                    for d, t, g in rows], ignore_index=True)
    out = enrich_composition(df).set_index("designation")
    agrees = out["spectral_type_gaia_agrees"]
    assert agrees["sq"] == True and agrees["ch"] == False        # noqa: E712
    assert out.loc["ch", "spectral_type"] == "Ch"                 # said, not settled
    assert pd.isna(agrees["r"])               # R is in none of the four groups
    assert pd.isna(agrees["inferred"])        # the class came from Gaia itself
    assert pd.isna(agrees["uncommitted"])     # Gaia did not commit


def test_beyond_the_trojans_the_orbit_types_the_body_not_the_placeholder():
    # Haumea (a = 43 AU): the first full run typed it C from its Gaia
    # spectrum.  An asteroid class says nothing about a TNO's ice.
    haumea = _typed(designation=["136108"], semi_major_axis_au=[43.06], spectral_type=[None],
                    absolute_magnitude_h=[0.2], diameter_km=[1455.7],
                    gaia_spectral_class=["C"], gaia_spectral_classifier=[MODEL["name"]])
    out = enrich_composition(haumea).iloc[0]
    assert (out["spectral_type"], out["spectral_type_source"]) == ("D", "orbit")
    albedo, label = _albedo_for_derivation(pd.DataFrame({
        "spectral_type": [None, None], "albedo": [np.nan, np.nan],
        "gaia_spectral_class": ["C", "C"], "semi_major_axis_au": [43.06, 2.7],
        "absolute_magnitude_h": [0.2, 12.0]}))
    assert label.tolist() == ["orbit_albedo", "gaia_class_albedo"]


def test_the_check_still_runs_beyond_the_trojans():
    # A check changes no value, so a Trojan's measured D is compared too.
    s = gt.agreement(pd.Series(["D"]), pd.Series(["source"]), pd.Series(["D"]))
    assert s.tolist() == [True]


def test_the_check_reads_dr4_named_classes_by_their_group():
    s = gt.agreement(pd.Series(["Sq", "B"]), pd.Series(["source", "tholen"]),
                     pd.Series(["Sr", "Xc"]))
    assert s.tolist() == [True, True]        # Sr is S-group; B and Xc are C-group


def test_the_audit_lists_contradicted_classes_and_binary_masses():
    from _support import load_tool
    audit = load_tool("audit_catalog")
    df = pd.DataFrame({
        "designation": ["a", "b", "c"], "diameter_km": [10.0, 10.0, 10.0],
        "estimated_mass_kg": [1e18, 1e18, 1e18], "mass_measured": [True, False, True],
        "spectral_type_gaia_agrees": pd.array([False, True, pd.NA], dtype="boolean"),
        "gaia_binary_candidate": pd.array([pd.NA, True, True], dtype="boolean")})
    found = {label: list(df.loc[mask.to_numpy(), "designation"])
             for label, mask in audit.suspects(df)}
    assert found["measured class contradicted by its Gaia DR4 spectrum"] == ["a"]
    assert found["measured mass on a Gaia DR4 binary candidate (may be the system's)"] == ["c"]


def test_a_gaia_class_picks_the_albedo_only_where_no_class_or_albedo_does():
    df = pd.DataFrame({
        "spectral_type":       [None, "C", None],
        "albedo":              [np.nan, np.nan, 0.30],
        "gaia_spectral_class": ["V", "S", "D"],
        "semi_major_axis_au":  [2.4, 2.4, 2.4],
    })
    albedo, label = _albedo_for_derivation(df)
    assert label.tolist() == ["gaia_class_albedo", "taxonomy_albedo", "measured_albedo"]
    from asteroid_catalog.derive import ALBEDO_BY_SPECTRAL_TYPE
    assert albedo.iloc[0] == ALBEDO_BY_SPECTRAL_TYPE["V"]


# ─── the release ────────────────────────────────────────────────────────────
def _manifest(gaia_bodies):
    return {"tag": "t", "catalog_date": "2026-12-02", "pipeline_version": "x",
            "package_version": "x", "source_commit": "abc", "rows": 1, "columns": ["a"],
            "measured_diameters": 1, "rejected_rows": 0,
            "sources": {"JPL SBDB": 1, "Gaia DR4": gaia_bodies},
            "files": {}, "catalog_csv": {"bytes": 1, "sha256": "x"}, "build_info": {}}


def test_the_notes_carry_gaias_licence_and_acknowledgement_only_when_it_contributed():
    with_gaia = release_notes(_manifest(5))
    assert GAIA_LICENCE_NOTE in with_gaia and GAIA_ACKNOWLEDGEMENT in with_gaia
    assert "CC BY-NC 3.0 IGO" in with_gaia
    without = release_notes(_manifest(0))
    assert GAIA_LICENCE_NOTE not in without and GAIA_ACKNOWLEDGEMENT not in without
