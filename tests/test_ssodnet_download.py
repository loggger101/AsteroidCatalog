# -*- coding: utf-8 -*-
"""The ~850 MB ssoBFT download survives a bad minute on its host.

The first data-2026-09-25 publish run lost SsODNet to one timeout, 135 s in,
and the release gate refused the build.  No network here: `requests.get` is
replaced with a fake that fails as the host did.
"""

import os
import time

import pandas as pd
import pytest
import requests

from asteroid_catalog import CONFIG, CatalogConfig
from asteroid_catalog import ssodnet


class _Resp:
    headers = {"content-length": "6"}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield b"PAR1ok"


def _fake_get(failures):
    calls = {"n": 0}

    def get(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] <= len(failures):
            raise failures[calls["n"] - 1]
        return _Resp()
    return get, calls


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch):
    monkeypatch.setattr(ssodnet._time, "sleep", lambda s: None)


def test_a_timeout_is_retried(tmp_path, monkeypatch):
    get, calls = _fake_get([requests.exceptions.Timeout(),
                            requests.exceptions.ConnectionError("reset")])
    monkeypatch.setattr(ssodnet.requests, "get", get)
    dest = str(tmp_path / "ssoBFT.parquet")
    assert ssodnet._download_ssodnet_parquet(dest, CONFIG)
    assert calls["n"] == 3
    assert open(dest, "rb").read() == b"PAR1ok"


def test_it_gives_up_after_the_last_attempt(tmp_path, monkeypatch):
    get, calls = _fake_get([requests.exceptions.Timeout()] * 5)
    monkeypatch.setattr(ssodnet.requests, "get", get)
    dest = str(tmp_path / "ssoBFT.parquet")
    assert not ssodnet._download_ssodnet_parquet(dest, CONFIG)
    assert calls["n"] == ssodnet._SSODNET_DOWNLOAD_ATTEMPTS
    assert not (tmp_path / "ssoBFT.parquet.part").exists()


def test_a_404_is_not_retried(tmp_path, monkeypatch):
    resp = requests.Response()
    resp.status_code = 404
    get, calls = _fake_get([requests.exceptions.HTTPError(response=resp)] * 5)
    monkeypatch.setattr(ssodnet.requests, "get", get)
    assert not ssodnet._download_ssodnet_parquet(str(tmp_path / "x.parquet"), CONFIG)
    assert calls["n"] == 1, "a missing file will be missing on the next try too"


def _stale_parquet(cache_dir):
    """A cached ssoBFT two weeks old: two bodies, the merge keys and one value."""
    path = cache_dir / ssodnet._SSODNET_CACHE_FILE
    pd.DataFrame({"number": pd.array([1, None], dtype="Int64"),
                  "name": ["Ceres", "2001 AB1"],
                  "diameter.value": [939.4, 1.2]}).to_parquet(path)
    old = time.time() - 14 * 86400
    os.utime(path, (old, old))
    return path


def test_a_failed_refresh_falls_back_to_the_stale_cache(tmp_path, monkeypatch):
    """The MPC links already did this; SsODNet threw the file away instead,
    and the whole source with it, though a failed download never touches it."""
    path = _stale_parquet(tmp_path)
    get, calls = _fake_get([requests.exceptions.ConnectionError("down")] * 5)
    monkeypatch.setattr(ssodnet.requests, "get", get)
    df = ssodnet.fetch_ssodnet(CatalogConfig(cache_dir=str(tmp_path),
                                             cache_max_age_days=7))
    assert calls["n"] == ssodnet._SSODNET_DOWNLOAD_ATTEMPTS
    assert sorted(df["designation"]) == ["1", "2001 AB1"]
    assert path.exists()


def test_no_cache_and_no_download_is_no_source(tmp_path, monkeypatch):
    get, _ = _fake_get([requests.exceptions.ConnectionError("down")] * 5)
    monkeypatch.setattr(ssodnet.requests, "get", get)
    assert ssodnet.fetch_ssodnet(CatalogConfig(cache_dir=str(tmp_path))).empty


def _full_parquet(cache_dir, drop=()):
    """A fresh ssoBFT with every wanted column but `drop`, one body."""
    cols = {}
    for c in ssodnet._SSODNET_WANTED:
        if c in drop:
            continue
        if c == "number":
            cols[c] = pd.array([1], dtype="Int64")
        elif c in ("name", "id") or c.startswith("taxonomy.") or c.endswith("timescale"):
            cols[c] = ["Ceres"] if c in ("name", "id") else ["TDB" if "timescale" in c else "C"]
        elif c == "spins.period.value":
            cols[c] = [[9.074]]
        else:
            cols[c] = [1.0]
    pd.DataFrame(cols).to_parquet(cache_dir / ssodnet._SSODNET_CACHE_FILE)


def _drift_lines(tmp_path, capsys):
    from asteroid_catalog import _log
    before = _log.is_verbose()
    _log.set_verbose(True)
    try:
        df = ssodnet.fetch_ssodnet(CatalogConfig(cache_dir=str(tmp_path),
                                                 cache_max_age_days=7))
    finally:
        _log.set_verbose(before)
    return df, [ln for ln in capsys.readouterr().out.splitlines() if "Schema drift" in ln]


def test_an_optional_column_absent_is_not_drift(tmp_path, capsys):
    """ssoBFT has never had the epoch's time scale; every release build since
    0.13.0 logged it as drift, so the note said nothing about real renames."""
    _full_parquet(tmp_path, drop=ssodnet._SSODNET_OPTIONAL)
    df, lines = _drift_lines(tmp_path, capsys)
    assert lines == []
    assert df["designation"].tolist() == ["1"]


def test_a_wanted_column_absent_is_still_drift(tmp_path, capsys):
    gone = "diameter.value"
    _full_parquet(tmp_path, drop=ssodnet._SSODNET_OPTIONAL | {gone})
    expected = len(ssodnet._SSODNET_WANTED) - len(ssodnet._SSODNET_OPTIONAL)
    _, lines = _drift_lines(tmp_path, capsys)
    assert len(lines) == 1
    assert f"{expected - 1}/{expected} columns matched" in lines[0]
    assert gone in lines[0] and "timescale" not in lines[0]


def test_an_optional_column_present_is_read(tmp_path, capsys):
    _full_parquet(tmp_path)
    df, lines = _drift_lines(tmp_path, capsys)
    assert lines == []
    assert df["element_epoch_timescale"].tolist() == ["TDB"]
