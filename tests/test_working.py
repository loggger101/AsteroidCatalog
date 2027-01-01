# -*- coding: utf-8 -*-
"""The working catalog: fewer columns and a composition table, and the same answers.

Made-up rows, as everywhere in this suite; `tools/recut_release.py` is held here
too, because it cuts a published release with the same code.
"""

import csv
import gzip
import hashlib
import io
import json

import pandas as pd
import pytest

from _support import load_tool
from asteroid_catalog import working
from asteroid_catalog.makeup import mineral_makeup
from asteroid_catalog.mineralogy import phases_detailed_json
from asteroid_catalog.release import CATALOG_CSV, CATALOG_GZ, MANIFEST, NOTES, gzip_deterministic
from asteroid_catalog.working import (COMPOSITION_COLUMNS, COMPOSITION_CSV, WORKING_COLUMNS,
                                      WORKING_CSV, WORKING_GZ, cut)

recut = load_tool("recut_release")
OTHER = ["spk_id", "gaia_dr4_class", "comp_class_albedo_range"]


def rows(n=5):
    """A catalog's rows as text: every column, one of two compositions each."""
    out = []
    for i in range(n):
        kind = "S" if i % 2 else "C"
        row = {c: "%s-%d" % (c, i) for c in [*WORKING_COLUMNS, *OTHER]}
        row.update({c: "%s of %s" % (c, kind) for c in COMPOSITION_COLUMNS})
        row.update(comp_class=kind, comp_phases_detailed=phases_detailed_json(kind), comp_minerals="['a, \"b\"', '%s']" % kind,
                   name="" if i else 'Quoted, "one"', diameter_source="measured" if i else "none",
                   spectral_type_source="source", catalog_date="2026-12-03",
                   pipeline_version="1.13.0", density_gcm3="0.10")
        out.append(row)
    return out


def write(path, body, columns=None):
    """Those rows as a catalog's CSV, in an order of columns that is its own."""
    columns = columns or ["spk_id", *reversed(WORKING_COLUMNS), *COMPOSITION_COLUMNS, *OTHER[1:]]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, columns, extrasaction="ignore", lineterminator="\r\n")
        out.writeheader()
        out.writerows(body)
    return str(path)


def read(path):
    """A CSV as text, a dict a row."""
    raw = path.read_bytes()
    text = (gzip.decompress(raw) if path.name.endswith(".gz") else raw).decode("utf-8")
    assert text.count("\r\n") == text.count("\n"), "CRLF, like the catalog"
    return list(csv.DictReader(io.StringIO(text, newline="")))


def test_the_two_files_are_the_catalog(tmp_path):
    """Joined on the class they give back every column they have, as text."""
    body = rows()
    cut(write(tmp_path / "c.csv", body), str(tmp_path))
    small = read(tmp_path / WORKING_GZ)
    table = {r["comp_class"]: r for r in read(tmp_path / COMPOSITION_CSV)}
    assert list(small[0]) == list(reversed(WORKING_COLUMNS)), "the catalog's own order"
    assert list(table) == ["C", "S"]
    assert len(small) == len(body)
    for whole, row in zip(body, small):
        joined = {**table[row["comp_class"]], **row}
        assert json.loads(joined.pop(working.MAKEUP_COLUMN)) == mineral_makeup(row["comp_class"])
        assert joined == {c: whole[c] for c in [*WORKING_COLUMNS, *COMPOSITION_COLUMNS]}


def test_a_catalog_built_from_other_tables_is_refused(tmp_path):
    """Its makeup would be another composition's."""
    body = rows()
    for row in body:
        if row["comp_class"] == "S":
            row["comp_phases_detailed"] = '{"olivine":1.0}'
    with pytest.raises(ValueError, match="comp_class S was built from other composition tables"):
        cut(write(tmp_path / "c.csv", body), str(tmp_path))


def test_the_table_says_which_catalog_it_is_of(tmp_path):
    """So a reader can refuse one beside another build's catalog."""
    cut(write(tmp_path / "c.csv", rows()), str(tmp_path))
    assert {(r["catalog_date"], r["pipeline_version"])
            for r in read(tmp_path / COMPOSITION_CSV)} == {("2026-12-03", "1.13.0")}


def test_what_the_manifest_says_of_them(tmp_path):
    """Sizes, checksums, columns, and how many rows carry each label."""
    said = cut(write(tmp_path / "c.csv", rows()), str(tmp_path))
    raw = gzip.decompress((tmp_path / WORKING_GZ).read_bytes())
    assert said["working_csv"] == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    assert said["working_columns"] == list(reversed(WORKING_COLUMNS))
    assert said["labels"] == {"diameter_source": {"measured": 4, "none": 1},
                              "spectral_type_source": {"source": 5}}
    assert set(said["files"]) == {WORKING_GZ, COMPOSITION_CSV}
    for name, entry in said["files"].items():
        assert entry["sha256"] == hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    assert not (tmp_path / WORKING_CSV).exists(), "only the compressed one is published"


@pytest.mark.parametrize("change, says", [
    ({"comp_ice_fraction": "0.2"}, "C has 2 compositions"),
    ({"comp_class": ""}, "blank"),
    ({"comp_class": "NA"}, "blank"),
])
def test_a_composition_that_is_not_its_classs_is_refused(tmp_path, change, says):
    """One body with a composition of its own would be given its class's."""
    body = rows()
    body[2].update(change)
    out = tmp_path / "dist"
    out.mkdir()
    with pytest.raises(ValueError, match=says):
        cut(write(tmp_path / "c.csv", body), str(out))
    assert list(out.iterdir()) == []


@pytest.mark.parametrize("gone", ["density_gcm3", "comp_phases_detailed", "comp_class"])
def test_a_column_that_is_not_there_is_refused(tmp_path, gone):
    """The programs that read it would find out one at a time."""
    columns = [c for c in [*WORKING_COLUMNS, *COMPOSITION_COLUMNS] if c != gone]
    out = tmp_path / "dist"
    out.mkdir()
    with pytest.raises(ValueError, match=gone):
        cut(write(tmp_path / "c.csv", rows(), columns), str(out))
    assert list(out.iterdir()) == []


def test_two_stamps_in_one_catalog_are_refused(tmp_path):
    """The table could name only one of them."""
    body = rows()
    body[1]["pipeline_version"] = "1.14.0"
    with pytest.raises(ValueError, match="pipeline_version"):
        cut(write(tmp_path / "c.csv", body), str(tmp_path))


def test_no_column_is_in_both(tmp_path):
    """And a column a body has for itself is never read off its class."""
    assert not set(WORKING_COLUMNS) & set(COMPOSITION_COLUMNS)
    assert "comp_class_albedo_range" not in COMPOSITION_COLUMNS
    assert len(set(working.WORKING_COLUMNS)) == len(WORKING_COLUMNS)


# A published release, cut again.

@pytest.fixture
def published(tmp_path):
    """A release's assets on this disk, from before there was a working catalog."""
    there = tmp_path / "data-old"
    there.mkdir()
    path = write(tmp_path / CATALOG_CSV, rows())
    raw = (tmp_path / CATALOG_CSV).read_bytes()
    gzip_deterministic(path, str(there / CATALOG_GZ))
    (there / "taxonomy.json").write_text('{"as": "it was"}', encoding="utf-8")
    entry = lambda b: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}  # noqa: E731
    (there / MANIFEST).write_text(json.dumps({
        "manifest_version": 1, "release_tag": "data-old", "catalog_date": "2026-12-03",
        "pipeline_version": "1.13.0", "package_version": "0.15.0", "source_commit": "a" * 40,
        "rows": 5, "columns": list(rows()[0]), "measured_diameters": 4, "rejected_rows": 0,
        "sources": {"JPL SBDB": 5}, "build_info": {"not_recorded": True},
        "catalog_csv": entry(raw),
        "files": {n: entry((there / n).read_bytes()) for n in (CATALOG_GZ, "taxonomy.json")},
    }), encoding="utf-8")
    return there


def test_a_release_cut_again(published, tmp_path):
    """The old files byte for byte, the new ones, and a manifest that says both."""
    out = tmp_path / "dist"
    assert recut.main([str(published), "--tag", "data-oldb", "--out", str(out)]) == 0
    before = json.loads((published / MANIFEST).read_text(encoding="utf-8"))
    said = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
    for name in before["files"]:
        assert (out / name).read_bytes() == (published / name).read_bytes()
        assert said["files"][name] == before["files"][name]
    assert said["release_tag"] == "data-oldb" and said["cut_from"] == "data-old"
    changed = {k for k in said if said[k] != before.get(k)}
    assert changed == {"release_tag", "cut_from", "cut_again", "files", "working_csv",
                       "working_columns", "labels"}
    assert said["cut_again"] == []
    assert sorted(p.name for p in out.iterdir()) == sorted([*said["files"], MANIFEST, NOTES])
    notes = (out / NOTES).read_text(encoding="utf-8")
    assert "`data-old`" in notes and WORKING_GZ in notes


def test_a_release_with_an_older_table_gets_this_packages(published, tmp_path):
    """`data-2026-12-03b` had a composition.csv with no makeup, which used to be put
    back over the one just made."""
    first, out = tmp_path / "b", tmp_path / "c"
    assert recut.main([str(published), "--tag", "data-oldb", "--out", str(first)]) == 0
    said = json.loads((first / MANIFEST).read_text(encoding="utf-8"))
    (first / COMPOSITION_CSV).write_bytes(b"comp_class\r\nS\r\n")
    said["files"][COMPOSITION_CSV] = working.file_entry(str(first / COMPOSITION_CSV))
    (first / MANIFEST).write_text(json.dumps(said), encoding="utf-8")
    assert recut.main([str(first), "--tag", "data-oldc", "--out", str(out)]) == 0
    again = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
    for name, entry in again["files"].items():
        assert working.file_entry(str(out / name)) == entry
        assert (entry == said["files"][name]) is (name != COMPOSITION_CSV)
    assert working.MAKEUP_COLUMN in (out / COMPOSITION_CSV).read_text(encoding="utf-8")
    assert again["cut_again"] == [COMPOSITION_CSV] and again["cut_from"] == "data-oldb"
    notes = (out / NOTES).read_text(encoding="utf-8")
    assert "`data-oldb`, with `%s` made again: every other file" % COMPOSITION_CSV in notes


@pytest.mark.parametrize("name", [CATALOG_GZ, "taxonomy.json"])
def test_a_release_that_is_not_what_it_says_is_not_cut(published, tmp_path, name, capsys):
    """One changed byte in any file, and nothing is written."""
    raw = bytearray((published / name).read_bytes())
    raw[-1] ^= 1
    (published / name).write_bytes(raw)
    out = tmp_path / "dist"
    assert recut.main([str(published), "--tag", "data-oldb", "--out", str(out)]) == 1
    assert name in capsys.readouterr().out and not out.exists()


def test_a_catalog_that_is_not_the_one_named_is_not_cut(published, tmp_path, capsys):
    """The compressed file can be the release's and hold another catalog."""
    said = json.loads((published / MANIFEST).read_text(encoding="utf-8"))
    said["catalog_csv"]["sha256"] = "0" * 64
    (published / MANIFEST).write_text(json.dumps(said), encoding="utf-8")
    out = tmp_path / "dist"
    assert recut.main([str(published), "--tag", "data-oldb", "--out", str(out)]) == 1
    assert "does not hold" in capsys.readouterr().out and not out.exists()


def test_a_tag_is_not_cut_onto_itself(published, tmp_path):
    """A published release is never replaced."""
    assert recut.main([str(published), "--tag", "data-old", "--out", str(tmp_path / "d")]) == 1


def test_pandas_reads_the_two_as_it_reads_the_one(tmp_path):
    """The same types and values, which is what a reader that joins them needs."""
    body = rows()
    for i, row in enumerate(body):
        row.update(diameter_km="%r" % (0.1 * i), is_neo="" if i == 1 else "True",
                   comp_ice_fraction="0.1" if row["comp_class"] == "C" else "")
    whole = pd.read_csv(write(tmp_path / "c.csv", body), low_memory=False)
    cut(str(tmp_path / "c.csv"), str(tmp_path))
    small = pd.read_csv(tmp_path / WORKING_GZ, low_memory=False)
    table = pd.read_csv(tmp_path / COMPOSITION_CSV).set_index("comp_class")
    for column in COMPOSITION_COLUMNS:
        small[column] = small["comp_class"].map(table[column])
    wanted = [*WORKING_COLUMNS, *COMPOSITION_COLUMNS]
    pd.testing.assert_frame_equal(small[wanted], whole[wanted])
