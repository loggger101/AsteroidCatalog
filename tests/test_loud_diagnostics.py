# -*- coding: utf-8 -*-
"""A defect must be audible in a silent run.

WHY THIS FILE EXISTS.  The package was extracted by a mechanical pass that
turned all 114 `print` calls into `say`, which is silent unless the caller asks
for progress output.  That was right for 104 of them and WRONG for the ten
here, and the worst of the ten is the zero-match alert: the one diagnostic that
would have caught a fetcher contributing nothing for four releases while its
own fetch summary reported 183,408 rows.

A diagnostic that has gone quiet reads exactly like a clean result, so nothing
about the silenced version looked wrong.  These tests are what makes the split
between `say` and `warn` a decision rather than an accident.
"""

import contextlib
import io

import pandas as pd
import pytest

import asteroid_catalog as ac
from asteroid_catalog import _log


@pytest.fixture(autouse=True)
def quiet():
    """Every test here runs with progress output OFF -- the default."""
    before = _log.is_verbose()
    _log.set_verbose(False)
    yield
    _log.set_verbose(before)


def _capture(fn, *a, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        out = fn(*a, **kw)
    return out, buf.getvalue()


def test_zero_match_alert_is_audible_when_quiet():
    """A supplement that matches NOTHING is a bug in that fetcher.

    Never an empty upstream table: the rows are there, the key is wrong.  The
    float-typed identifier that stringifies to "3.0" is the classic cause.
    """
    backbone = pd.DataFrame({"designation": ["1", "2", "3"],
                             "semi_major_axis_au": [2.7, 2.8, 2.9]})
    # designations that exist nowhere in the backbone: every row enters as a
    # new body with no orbital elements, and validation will drop them all.
    supplement = pd.DataFrame({"designation": ["9001", "9002"],
                               "albedo": [0.1, 0.2]})
    _, out = _capture(ac.merge_sources,
                      {"Backbone": backbone, "Broken": supplement})
    assert "ZERO" in out.upper(), (
        "the zero-match alert did not print in a quiet run; it is the one "
        "diagnostic that catches a silently-broken merge key\n%s" % out)
    assert "Broken" in out, "the alert must name the source"


def test_routine_progress_stays_quiet():
    """The other side of the same decision.

    If everything were loud, the common case would be noisy enough that nobody
    reads either, which is the same failure by a different route.
    """
    backbone = pd.DataFrame({"designation": ["1", "2", "3"],
                             "semi_major_axis_au": [2.7, 2.8, 2.9]})
    good = pd.DataFrame({"designation": ["1", "2"], "albedo": [0.1, 0.2]})
    _, out = _capture(ac.merge_sources, {"Backbone": backbone, "Good": good})
    assert out.strip() == "", "a clean merge should say nothing when quiet:\n%s" % out


def test_missing_designation_column_is_audible():
    """A source with no merge key at all is a fetcher defect, not an outage."""
    backbone = pd.DataFrame({"designation": ["1"], "semi_major_axis_au": [2.7]})
    keyless = pd.DataFrame({"albedo": [0.1]})
    _, out = _capture(ac.merge_sources,
                      {"Backbone": backbone, "Keyless": keyless})
    assert "Keyless" in out and "designation" in out


def test_validate_without_a_key_is_audible():
    _, out = _capture(ac.validate_and_filter,
                      pd.DataFrame({"albedo": [0.1]}), ac.CONFIG)
    assert "designation" in out


def test_warn_goes_to_stdout_not_stderr(capsys):
    """The stream is the original's, deliberately.

    Moving these to stderr would change which stream a consumer's log
    captures, and a message that vanishes from a log is the failure `warn`
    exists to prevent.
    """
    _log.warn("audible")
    cap = capsys.readouterr()
    assert cap.out.strip() == "audible"
    assert cap.err == ""


# ── An upstream format the fetcher no longer understands ────────────────────
# The `warn` rule's "schema whose merge key has been renamed upstream":
# SsODNet's missing merge keys already warn.  NEOWISE's CSV header and
# AKARI's fixed-width layout are the same class, and both said so only to a
# verbose run, so a quiet build lost the source with no word at all.  An
# outage stays quiet (the next test), because the design tolerates one.

def test_neowise_csv_without_its_merge_key_is_audible(monkeypatch):
    from asteroid_catalog import CatalogConfig, neowise
    monkeypatch.setattr(neowise, "_neowise_fetch_async",
                        lambda params, config: b"number,prov,d\n1,,939.4\n")
    df, out = _capture(neowise.fetch_neowise, CatalogConfig(neowise_use_async=True))
    assert df.empty
    assert "expected CSV" in out and "NEOWISE" in out, out


def test_akari_layout_that_moved_is_audible(monkeypatch):
    import gzip
    from asteroid_catalog import CatalogConfig, akari

    class Reply:
        status_code = 200
        content = gzip.compress(("1      Ceres" + " " * 80 + "wider").encode("ascii"))
    monkeypatch.setattr(akari.requests, "get", lambda url, timeout: Reply())
    df, out = _capture(akari.fetch_akari, CatalogConfig())
    assert df.empty
    assert "layout" in out and "AKARI" in out, out


def test_akari_outage_stays_quiet(monkeypatch):
    from asteroid_catalog import CatalogConfig, akari

    class Reply:
        status_code = 503
        content = b""
    monkeypatch.setattr(akari.requests, "get", lambda url, timeout: Reply())
    df, out = _capture(akari.fetch_akari, CatalogConfig())
    assert df.empty and out.strip() == "", out


# ── An address that no longer exists ───────────────────────────────────────
# MP3C's fetcher asked addresses that answered 404 for several releases, and
# it looked like an outage because an outage is documented as normal (mp3c.py).
# A 404 or 410 is the fetcher's URL, not the host's bad hour: it is said in a
# quiet run.  A 503 is the host's bad hour, and stays quiet.

def _http_reply(status):
    import requests
    r = requests.Response()
    r.status_code, r._content, r.url = status, b"", "https://example.invalid/x"
    r.raw = io.BytesIO(b"")   # closed on leaving `with`, as a real one is
    return r


def _fetch_with_status(source, status, monkeypatch, tmp_path):
    import requests
    from asteroid_catalog import CatalogConfig, akari, mp3c, neowise, ssodnet
    reply = lambda *a, **k: _http_reply(status)  # noqa: E731
    monkeypatch.setattr(requests, "get", reply)
    monkeypatch.setattr(requests, "post", reply)
    run = {
        "AKARI":   lambda: akari.fetch_akari(CatalogConfig()),
        "MP3C":    lambda: mp3c.fetch_mp3c(CatalogConfig()),
        "NEOWISE": lambda: neowise.fetch_neowise(CatalogConfig(neowise_use_async=False)),
        "SsODNet": lambda: ssodnet._download_ssodnet_once(
            str(tmp_path / "ssoBFT.parquet"), CatalogConfig()),
    }[source]
    return _capture(run)[1]


@pytest.mark.parametrize("source", ["AKARI", "MP3C", "NEOWISE", "SsODNet"])
def test_a_404_is_audible_when_quiet(source, monkeypatch, tmp_path):
    out = _fetch_with_status(source, 404, monkeypatch, tmp_path)
    assert "no longer exists" in out and "404" in out, out


@pytest.mark.parametrize("source", ["AKARI", "MP3C", "NEOWISE", "SsODNet"])
def test_a_503_stays_quiet(source, monkeypatch, tmp_path):
    assert _fetch_with_status(source, 503, monkeypatch, tmp_path).strip() == ""
