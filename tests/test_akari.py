# -*- coding: utf-8 -*-
"""AKARI AcuA: the fixed-width parse, the failures it tolerates, and the merge.

The records below are copied byte for byte from AcuA_V1.txt (DARTS, read
2026-11-30), so the column specs are tested against the real layout, not
against a description of it.  No test touches the network.
"""

import gzip

import numpy as np
import pandas as pd
import pytest
import requests

import asteroid_catalog.akari as akari
from asteroid_catalog import CatalogConfig
from asteroid_catalog.merge import merge_sources

CERES = "1      Ceres                          3.34  0.12  7  973.89 13.31 0.087 0.003"
FLORA = "8      Flora                          6.49  0.28 10  138.31  1.37 0.235 0.006"
PROV = "                          2007 HE15  19.60  0.15  1    0.37  0.02 0.182 0.021"
RECORDS = [CERES, FLORA, PROV]


def test_the_records_are_the_width_the_readme_gives():
    assert all(len(r) == akari.ACUA_RECORD_BYTES for r in RECORDS)


def test_the_parse_reads_akaris_values_and_keys_like_jpl():
    df = akari.parse_acua("\n".join(RECORDS) + "\n")
    assert df["designation"].tolist() == ["1", "8", "2007 HE15"]
    ceres = df.iloc[0]
    assert ceres["diameter_km"] == 973.89 and ceres["diameter_sigma_km"] == 13.31
    assert ceres["albedo"] == 0.087 and ceres["albedo_sigma"] == 0.003
    assert ceres["akari_n_detections"] == 7
    assert df.iloc[2]["diameter_km"] == 0.37


def test_lowells_h_and_g_are_not_imported():
    # HMAG and GPAR are Lowell's, copied into the file in 2011: imported, they
    # would vote as a source of H.
    df = akari.parse_acua("\n".join(RECORDS))
    assert "absolute_magnitude_h" not in df.columns
    assert not any(c in df.columns for c in ("hmag", "gpar", "slope_param"))


def test_crlf_and_blank_lines_are_tolerated():
    df = akari.parse_acua("\r\n".join(RECORDS) + "\r\n\r\n")
    assert len(df) == 3 and df["albedo_sigma"].iloc[-1] == 0.021


def test_a_zero_sigma_means_not_given():
    zero = CERES[:72] + "0.000"
    df = akari.parse_acua(zero)
    assert df["albedo"].iloc[0] == 0.087 and np.isnan(df["albedo_sigma"].iloc[0])


def test_a_non_positive_value_is_blanked_with_its_sigma():
    bad = CERES[:52] + "   0.00" + CERES[59:]
    df = akari.parse_acua(bad)
    assert np.isnan(df["diameter_km"].iloc[0]) and np.isnan(df["diameter_sigma_km"].iloc[0])
    assert df["albedo"].iloc[0] == 0.087


def test_a_wider_record_means_the_layout_moved():
    with pytest.raises(ValueError, match="no longer matches"):
        akari.parse_acua(CERES + " 9.99")


class _Reply:
    def __init__(self, status, content):
        self.status_code, self.content = status, content


@pytest.fixture
def served(monkeypatch):
    """Make `requests.get` in akari.py answer with whatever the test sets."""
    box = {}

    def get(url, timeout):
        box["url"] = url
        if isinstance(box["reply"], Exception):
            raise box["reply"]
        return box["reply"]
    monkeypatch.setattr(akari.requests, "get", get)
    return box


def test_the_fetch_reads_the_gzipped_file(served):
    served["reply"] = _Reply(200, gzip.compress("\n".join(RECORDS).encode("ascii")))
    df = akari.fetch_akari(CatalogConfig())
    assert served["url"].endswith("AKARI-IRC_Catalogue_AllSky_AcuA_1.0/AcuA_V1.txt.gz")
    assert len(df) == 3 and df["source_akari"].all()


def test_the_row_cap_keeps_the_first_records(served):
    served["reply"] = _Reply(200, gzip.compress("\n".join(RECORDS).encode("ascii")))
    df = akari.fetch_akari(CatalogConfig(akari_limit=2))
    assert df["designation"].tolist() == ["1", "8"]


@pytest.mark.parametrize("reply", [
    requests.exceptions.ConnectionError("down"),
    _Reply(503, b""),
    _Reply(200, b"<html>maintenance</html>"),          # a page, not a gzip
    _Reply(200, gzip.compress(b"\xff\xfe not ascii")),
    _Reply(200, gzip.compress((CERES + " extra").encode("ascii"))),
])
def test_every_failure_is_an_empty_source_not_a_crash(served, reply):
    served["reply"] = reply
    assert akari.fetch_akari(CatalogConfig()).empty


def test_akari_joins_jpl_and_is_counted_but_ranks_after_neowise():
    jpl = pd.DataFrame({"designation": ["1", "8"], "absolute_magnitude_h": [3.3, 6.5],
                        "diameter_km": [939.4, np.nan], "semi_major_axis_au": [2.77, 2.20],
                        "source_jpl": True})
    neowise = pd.DataFrame({"designation": ["1"], "diameter_km": [940.0],
                            "neowise_n_fits": 1, "source_neowise": True})
    ak = akari.parse_acua("\n".join(RECORDS[:2]))
    ak["source_akari"] = True
    m = merge_sources({"JPL SBDB": jpl, "NEOWISE": neowise, "AKARI": ak}).set_index("designation")
    assert m.loc["1", "diameter_provider"] == "JPL SBDB"
    assert m.loc["1", "diameter_n_sources"] == 3
    assert m.loc["1", "sources"] == "JPL SBDB;NEOWISE;AKARI"
    # Flora has no JPL or NEOWISE diameter here, so AKARI's is the one used.
    assert m.loc["8", "diameter_provider"] == "AKARI"
    assert m.loc["8", "diameter_km"] == 138.31 and m.loc["8", "diameter_sigma_km"] == 1.37
    assert m.loc["8", "akari_n_detections"] == 10
