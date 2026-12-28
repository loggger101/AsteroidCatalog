# -*- coding: utf-8 -*-
"""The release packager: its gates refuse, and its assets are what they claim.

Synthetic builds only, like the rest of the suite.  The real floors are sized
for a 1.5 M-row catalog, so these tests pass their own.
"""

import gzip
import hashlib
import json
import os

import pandas as pd
import pytest

from asteroid_catalog import CONFIG
from asteroid_catalog.cli import main
from asteroid_catalog.release import (
    AKARI_ACKNOWLEDGEMENT, BUILD_INFO, CATALOG_GZ, CATALOG_PARQUET, MANIFEST, MP3C_ACKNOWLEDGEMENT, MPC_ACKNOWLEDGEMENT, NOTES,
    SSODNET_REFS_CSV,
    REJECTED_CSV, SOURCE_NAMES, TAXONOMY_JSON,
    FLOORS as RELEASE_FLOORS,
    check_release, gzip_deterministic, package_release, source_counts,
)
from asteroid_catalog.mineralogy import phases_detailed_json
from asteroid_catalog.working import (
    COMPOSITION_COLUMNS, COMPOSITION_CSV, WORKING_COLUMNS, WORKING_GZ,
)

ALL6 = "JPL SBDB;SsODNet;NEOWISE;AKARI;MP3C;Gaia DR4"
FLOORS = {"rows": 4, "measured_diameters": 1, "JPL SBDB": 4, "SsODNet": 2,
          "NEOWISE": 1, "AKARI": 1, "MP3C": 2, "Gaia DR4": 1}


def _catalog(n=6, sources=None):
    df = pd.DataFrame({
        # "1" .. "5" look like integers; the reader must keep them strings.
        "designation": [str(i + 1) for i in range(n - 1)] + ["2026 AB1"],
        "diameter_km": [10.0 + i for i in range(n)],
        "diameter_source": ["measured"] * 2 + ["derived: H + class albedo"] * (n - 2),
        "derived_diameter_is_estimate": [False] * 2 + [True] * (n - 2),
        "diameter_sources_agree": [True, False] + [None] * (n - 2),
        "sources": sources or [ALL6] * 2 + ["JPL SBDB;SsODNet;MP3C"] * (n - 2),
        "catalog_date": ["2026-09-23"] * n,
        "pipeline_version": [CONFIG.pipeline_version] * n,
        "comp_class": ["S"] * n,
        "comp_phases_detailed": [phases_detailed_json("S")] * n,
    })
    # The rest of what a release's working catalog needs, blank.
    return df.reindex(columns=[*df, *(c for c in (*WORKING_COLUMNS, *COMPOSITION_COLUMNS)
                                      if c not in df)])


def _write_build(tmp_path, df):
    build = tmp_path / "build"
    build.mkdir()
    df.to_csv(build / "asteroid_catalog.csv", index=False, lineterminator="\r\n")
    # The format validate.py writes: one row per reason, not per body.
    pd.DataFrame({"reason": ["no orbit", "no diameter"], "rejected_count": [270, 3],
                  "examples": ["['x']", "['y']"]}).to_csv(
        build / REJECTED_CSV, index=False, lineterminator="\r\n")
    return build


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_good_build_passes():
    assert check_release(_catalog(), floors=FLOORS) == []


def test_source_counts_read_the_sources_column():
    assert source_counts(_catalog()) == {
        "JPL SBDB": 6, "SsODNet": 6, "NEOWISE": 2, "AKARI": 2, "MP3C": 6,
        "Gaia DR4": 2}


@pytest.mark.parametrize("gone", SOURCE_NAMES)
def test_a_source_that_contributed_nothing_is_refused(gone):
    """Every source has a floor, AKARI's 5,120-body release included."""
    left = ";".join(s for s in SOURCE_NAMES if s != gone)
    df = _catalog(sources=[left] * 6)
    problems = check_release(df, floors=FLOORS)
    assert len(problems) == 1 and problems[0].startswith(f"{gone}: 0 bodies")


def test_every_source_has_a_floor():
    assert set(SOURCE_NAMES) <= set(FLOORS) and set(SOURCE_NAMES) <= set(RELEASE_FLOORS)


def test_every_failed_gate_is_reported():
    df = _catalog()
    df.loc[1, "designation"] = "1"
    df.loc[2, "pipeline_version"] = "0.0.1"
    problems = check_release(df, floors=FLOORS)
    assert any("duplicated" in p for p in problems)
    assert any(p.startswith("pipeline_version: expected one value") for p in problems)
    assert any("this package writes" in p for p in problems)


def test_a_catalog_that_shrank_is_refused_unless_allowed():
    previous = {"release_tag": "data-2026-09-01", "rows": 7,
                "sources": {"JPL SBDB": 7, "NEOWISE": 2}}
    problems = check_release(_catalog(), previous=previous, floors=FLOORS)
    assert problems == ["rows: 6, down from 7 in data-2026-09-01 (more than 0.5%)",
                        "JPL SBDB: 6 bodies, down from 7 in data-2026-09-01 "
                        "(more than 2%)"]
    assert check_release(_catalog(), previous=previous, floors=FLOORS,
                         allow_shrink=True) == []


def test_the_gzip_is_deterministic(tmp_path):
    src = tmp_path / "a.csv"
    src.write_bytes(b"designation\r\n1\r\n")
    gzip_deterministic(str(src), str(tmp_path / "1.gz"))
    os.utime(src, (0, 12345))
    gzip_deterministic(str(src), str(tmp_path / "2.gz"))
    assert (tmp_path / "1.gz").read_bytes() == (tmp_path / "2.gz").read_bytes()


def test_package_writes_what_the_manifest_says(tmp_path):
    build = _write_build(tmp_path, _catalog())
    out = tmp_path / "dist"
    m = package_release(str(build), str(out), "data-2026-09-23",
                        source_commit="abc123", floors=FLOORS)

    assert json.loads((out / MANIFEST).read_text(encoding="utf-8")) == m
    assert (out / NOTES).exists()
    assert set(m["files"]) == {CATALOG_GZ, CATALOG_PARQUET, REJECTED_CSV,
                               TAXONOMY_JSON, WORKING_GZ, COMPOSITION_CSV}
    assert sorted(p.name for p in out.iterdir()) == sorted([*m["files"], MANIFEST, NOTES])
    assert sorted(p.name for p in build.iterdir()) == ["asteroid_catalog.csv", REJECTED_CSV]
    for name, entry in m["files"].items():
        assert entry["sha256"] == _sha(out / name)
        assert entry["bytes"] == os.path.getsize(out / name)

    # The CSV inside the gzip is the build's file, byte for byte, CRLF and all.
    raw = gzip.decompress((out / CATALOG_GZ).read_bytes())
    assert raw == (build / "asteroid_catalog.csv").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == m["catalog_csv"]["sha256"]

    assert m["release_tag"] == "data-2026-09-23"
    assert m["rows"] == 6 and m["rejected_rows"] == 273, "bodies, not reasons"
    assert m["measured_diameters"] == 2
    working = gzip.decompress((out / WORKING_GZ).read_bytes())
    assert hashlib.sha256(working).hexdigest() == m["working_csv"]["sha256"]
    assert m["labels"]["diameter_source"] == {"derived: H + class albedo": 4, "measured": 2}
    assert "`working_catalog.csv`" in (out / NOTES).read_text(encoding="utf-8")
    assert m["pipeline_version"] == CONFIG.pipeline_version
    assert m["catalog_date"] == "2026-09-23"


def test_the_taxonomy_ships_exactly(tmp_path):
    import asteroid_catalog as ac
    build = _write_build(tmp_path, _catalog())
    package_release(str(build), str(tmp_path / "dist"), "t", floors=FLOORS)
    shipped = json.loads((tmp_path / "dist" / TAXONOMY_JSON).read_text(encoding="utf-8"))
    assert shipped["TAXONOMY_COMPOSITION"] == ac.TAXONOMY_COMPOSITION
    assert shipped["PGM_ENRICHMENT_BY_TYPE"] == ac.PGM_ENRICHMENT_BY_TYPE
    from asteroid_catalog import mineralogy as mi
    assert shipped["PHASE_GROUP"] == mi.PHASE_GROUP
    from asteroid_catalog.physics import DENSITY_LIMITS_GCM3
    assert {k: tuple(v) for k, v in shipped["DENSITY_LIMITS_GCM3"].items()} \
        == DENSITY_LIMITS_GCM3
    from asteroid_catalog.taxonomy import DENSITY_EVIDENCE
    assert shipped["DENSITY_EVIDENCE"] == json.loads(json.dumps(DENSITY_EVIDENCE))
    from asteroid_catalog.taxonomy import METEORITE_ANALOGUE_GCM3
    assert {k: tuple(v) for k, v in shipped["METEORITE_ANALOGUE_GCM3"].items()} \
        == METEORITE_ANALOGUE_GCM3


def test_the_parquet_keeps_designations_as_strings(tmp_path):
    build = _write_build(tmp_path, _catalog())
    package_release(str(build), str(tmp_path / "dist"), "t", floors=FLOORS)
    pq = pd.read_parquet(tmp_path / "dist" / CATALOG_PARQUET)
    assert pq["designation"].tolist() == ["1", "2", "3", "4", "5", "2026 AB1"]
    assert pd.api.types.is_bool_dtype(pq["derived_diameter_is_estimate"])
    # True/False/blank reads as object; it must come back boolean, blanks as NA.
    agree = pq["diameter_sources_agree"]
    assert pd.api.types.is_bool_dtype(agree)
    assert agree.tolist()[:2] == [True, False] and agree.isna().sum() == 4
    assert len(pq.columns) == len(_catalog().columns)


def test_a_refused_build_writes_nothing(tmp_path):
    build = _write_build(tmp_path, _catalog(sources=["JPL SBDB"] * 6))
    with pytest.raises(ValueError, match="must not be published"):
        package_release(str(build), str(tmp_path / "dist"), "t", floors=FLOORS)
    assert not (tmp_path / "dist").exists()


def test_a_build_that_cannot_be_cut_is_refused(tmp_path):
    """Beside every other reason, and before anything is written."""
    df = _catalog(sources=["JPL SBDB"] * 6).drop(columns=["comp_minerals"])
    with pytest.raises(ValueError, match="(?s)SsODNet: 0 bodies.*comp_minerals"):
        package_release(str(_write_build(tmp_path, df)), str(tmp_path / "dist"), "t",
                        floors=FLOORS)
    assert not (tmp_path / "dist").exists()


def test_the_cli_refuses_with_a_nonzero_exit(tmp_path, capsys):
    # The real floors: a six-row catalog is far below every one of them.
    build = _write_build(tmp_path, _catalog())
    rc = main(["package", str(build), "--out", str(tmp_path / "dist"),
               "--tag", "t"])
    assert rc == 1
    assert "below the floor" in capsys.readouterr().err


def test_data_version_matches_the_config():
    """The stamp a manifest carries is the one stamped into the rows.

    Moved here from the retired consumer-contract suite: it is a property of
    what a release PUBLISHES, which is the only surface a consumer reads now.
    """
    import asteroid_catalog as ac
    assert ac.DATA_VERSION == ac.CONFIG.pipeline_version


def test_the_manifest_carries_what_the_build_read(tmp_path):
    """The MP3C database version and the MPC's designation links travel with
    the release (General_Research rc-772, rc-778), apart from the
    measurement-source counts."""
    build = _write_build(tmp_path, _catalog())
    info = {"mp3c_database": {"version": "3.2.0-beta.1",
                              "date_created": "2024-02-13T09:44:37",
                              "mp3c_gen_db_revision": "2acaa66e"},
            "mpc_identity_links": {"enabled": True, "used": True, "links": 1234}}
    (build / BUILD_INFO).write_text(json.dumps(info), encoding="utf-8")
    out = tmp_path / "dist"
    m = package_release(str(build), str(out), "t", floors=FLOORS)
    assert m["build_info"] == info
    assert "MPC" not in m["sources"]
    notes = (out / NOTES).read_text(encoding="utf-8")
    assert "MP3C database version `3.2.0-beta.1`" in notes
    assert "1,234 links" in notes and MPC_ACKNOWLEDGEMENT in notes
    assert MP3C_ACKNOWLEDGEMENT in notes, "MP3C contributed, so it is named"
    assert AKARI_ACKNOWLEDGEMENT in notes, "AKARI contributed, so ISAS/JAXA is credited"


def test_a_build_without_build_info_says_so(tmp_path):
    build = _write_build(tmp_path, _catalog())
    out = tmp_path / "dist"
    m = package_release(str(build), str(out), "t", floors=FLOORS)
    assert m["build_info"]["not_recorded"] is True
    notes = (out / NOTES).read_text(encoding="utf-8")
    assert "not recorded for this build" in notes
    assert MPC_ACKNOWLEDGEMENT not in notes


def test_mp3c_and_akari_are_not_credited_when_they_contributed_nothing(tmp_path):
    df = _catalog(sources=["JPL SBDB;SsODNet;NEOWISE"] * 6)
    build = _write_build(tmp_path, df)
    out = tmp_path / "dist"
    floors = dict(FLOORS, MP3C=0, AKARI=0, **{"Gaia DR4": 0})
    package_release(str(build), str(out), "t", floors=floors)
    notes = (out / NOTES).read_text(encoding="utf-8")
    assert MP3C_ACKNOWLEDGEMENT not in notes
    assert AKARI_ACKNOWLEDGEMENT not in notes


def test_the_release_ships_the_map(tmp_path):
    build = _write_build(tmp_path, _catalog())
    pd.DataFrame([{"ssodnet_id": "Ceres", "status": "resolved"}]).to_csv(
        build / SSODNET_REFS_CSV, index=False)
    (build / "build_info.json").write_text(json.dumps({
        "mp3c_database": {"version": None, "note": "MP3C not used in this build"},
        "mpc_identity_links": {"enabled": False, "used": False, "links": 0},
        "ssodnet_property_refs": {"bodies": 1, "rows": 1, "status": {"resolved": 1}}}),
        encoding="utf-8")
    out = tmp_path / "dist"
    m = package_release(str(build), str(out), "t", floors=FLOORS)
    assert SSODNET_REFS_CSV in m["files"]
    assert (out / SSODNET_REFS_CSV).exists()
    assert "names the paper behind each SsODNet value for the 1 bodies" in \
        (out / NOTES).read_text(encoding="utf-8")
