# -*- coding: utf-8 -*-
"""Train, cross-check and pin the placeholder Gaia DR4 spectral classifier.

    py tools/train_gaia_classifier.py --catalog asteroid_catalog.parquet \
        [--cache-dir DIR] [--write]

Labels are the MEASURED classes of a built catalog (`spectral_type_source`
"source" or "tholen"), grouped by `gaia_taxonomy.LABEL_OF`; features are the
same Gaia DR4 spectra a build classifies (`gaia_taxonomy.features`), read
through the fetcher, so they are the MD5-checked files.  Class shapes are
learned from training spectra with median noise under
`gaia_taxonomy.CLEAN_NOISE`; every held-out spectrum is then classified with
its own noise, as a build classifies it.

WHAT IT CHECKS, beyond its own score, so the placeholder is not trusted on one
number (k-fold cross-validation, folds fixed by `--seed`):

  1. DR4's own 33 classes read by majority vote, learned on the same training
     folds and scored on the same held-out bodies: the obvious alternative.
  2. The catalog's albedo rule (C under 0.10, else S; enrich.py), on the
     labelled bodies with a measured albedo: what those bodies get today.
  3. On bodies with a spectrum and NO measured class, how often the
     placeholder's committed class and the DR4 majority reading agree: two
     readings of the same spectra, so agreement shows consistency, not truth.

With `--write`, the model is fitted on every clean labelled spectrum and
written to `asteroid_catalog/gaia_class_model.py` with these metrics inside
it.  The threshold is the lowest probability, in steps of 0.05, at which the
cross-validated accuracy of the committed classes reaches `--target`.
"""

import argparse
import datetime
import json
import os
import pprint
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np          # noqa: E402
import pandas as pd         # noqa: E402

from asteroid_catalog import gaia                       # noqa: E402
from asteroid_catalog.config import CatalogConfig, _resolve_cache_dir   # noqa: E402
from asteroid_catalog.gaia_taxonomy import (            # noqa: E402
    CLEAN_NOISE, FEATURE_BANDS_NM, LABELS, features, fit_lda, label_for, lda_proba, noise,
)

MODEL_NAME = "gaia-dr4-lda-placeholder-v1"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "asteroid_catalog", "gaia_class_model.py")


def load(catalog_path: str, cache_dir: str):
    """(frame, X, sigma, catalog): one row per Gaia spectrum, labels joined."""
    cfg = CatalogConfig(cache_dir=cache_dir) if cache_dir else CatalogConfig()
    cache = os.path.join(_resolve_cache_dir(cfg), "gaia_dr4")
    src = gaia._read_table(gaia.SOURCE_TABLE, gaia._SOURCE_COLUMNS, cfg, cache)
    spec = gaia._read_table(gaia.SPECTRUM_TABLE, gaia._SPECTRUM_COLUMNS, cfg, cache)
    if src is None or spec is None:
        sys.exit("Gaia DR4 tables unavailable")
    bodies = gaia.parse_sso_source(src)
    sid, X, sig = features(spec)
    keep = sid.isin(bodies.index)
    sid, X, sig = sid[keep], X[keep], sig[keep]
    frame = bodies.loc[sid, ["designation", "gaia_dr4_class"]].copy()
    cols = ["designation", "spectral_type", "spectral_type_source", "albedo",
            "catalog_date", "pipeline_version"]
    if catalog_path.endswith(".parquet"):
        cat = pd.read_parquet(catalog_path, columns=cols)
    else:
        cat = pd.read_csv(catalog_path, usecols=cols, dtype={"designation": str},
                          low_memory=False)
    cat = cat.drop_duplicates("designation").set_index("designation")
    frame = frame.join(cat, on="designation")
    measured = frame["spectral_type_source"].isin(["source", "tholen"])
    frame["label"] = np.where(measured, frame["spectral_type"].map(label_for), None)
    return frame, X, sig, cat


def folds_of(n: int, k: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).permutation(n) % k


def fit_clean(X, sig, y):
    clean = noise(sig) < CLEAN_NOISE
    return fit_lda(X[clean], y[clean], LABELS)


def majority_map(dr4, y) -> dict:
    t = pd.crosstab(pd.Series(dr4).astype(int), pd.Series(y))
    return {int(k): t.columns[t.loc[k].to_numpy().argmax()] for k in t.index}


def evaluate(frame, X, sig, k, seed, grid):
    lab = frame["label"].notna().to_numpy()
    XL, SL = X[lab], sig[lab]
    yL = frame["label"].to_numpy()[lab].astype(str)
    dr4L = frame["gaia_dr4_class"].to_numpy(dtype="float64", na_value=np.nan)[lab]
    fold = folds_of(len(yL), k, seed)
    pred = np.empty(len(yL), dtype=object)
    prob = np.empty(len(yL))
    base = np.empty(len(yL), dtype=object)
    for f in range(k):
        tr, te = fold != f, fold == f
        m = fit_clean(XL[tr], SL[tr], yL[tr])
        p = lda_proba(m, XL[te], SL[te])
        pred[te] = np.array(m["labels"], dtype=object)[p.argmax(1)]
        prob[te] = p.max(1)
        has = np.isfinite(dr4L)
        mm = majority_map(dr4L[tr & has], yL[tr & has])
        base[te] = [mm.get(int(c)) if np.isfinite(c) else None for c in dr4L[te]]
    right = pred == yL
    curve = []
    for t in grid:
        c = prob >= t
        curve.append({"threshold": round(float(t), 2), "coverage": round(float(c.mean()), 4),
                      "accuracy": round(float(right[c].mean()), 4) if c.any() else None})
    has_b = np.array([b is not None for b in base])
    alb = pd.to_numeric(frame["albedo"], errors="coerce").to_numpy()[lab]
    ha = np.isfinite(alb) & (alb > 0)
    alb_rule = np.where(alb < 0.10, "C", "S")
    return {
        "folds": k, "seed": seed, "labelled": int(len(yL)),
        "clean_labelled": int((noise(SL) < CLEAN_NOISE).sum()),
        "accuracy_all": round(float(right.mean()), 4),
        "curve": curve,
        "dr4_majority_accuracy": round(float((base[has_b] == yL[has_b]).mean()), 4),
        "placeholder_accuracy_same_bodies": round(float(right[has_b].mean()), 4),
        "albedo_rule_accuracy": round(float((alb_rule[ha] == yL[ha]).mean()), 4),
        "placeholder_accuracy_where_albedo": round(float(right[ha].mean()), 4),
        "albedo_n": int(ha.sum()),
    }, (yL, pred, prob, right)


def committed_report(yL, pred, prob, right, threshold):
    c = prob >= threshold
    per = {}
    for l in LABELS:
        tp = int((c & (pred == l) & (yL == l)).sum())
        per[l] = {"measured": int((yL == l).sum()),
                  "committed": int((c & (pred == l)).sum()),
                  "precision": round(tp / max(int((c & (pred == l)).sum()), 1), 4),
                  "recall": round(tp / max(int((yL == l).sum()), 1), 4)}
    conf = pd.crosstab(pd.Series(yL[c], name="measured"),
                       pd.Series(pred[c], name="placeholder"))
    return per, conf


def unlabelled_agreement(frame, X, sig, model):
    lab = frame["label"].notna().to_numpy()
    dr4 = frame["gaia_dr4_class"].to_numpy(dtype="float64", na_value=np.nan)
    has = np.isfinite(dr4)
    mm = majority_map(dr4[lab & has], frame["label"].to_numpy()[lab & has])
    un = ~lab
    p = lda_proba(model, X[un], sig[un])
    best = np.array(model["labels"], dtype=object)[p.argmax(1)]
    committed = p.max(1) >= model["threshold"]
    maj = np.array([mm.get(int(c)) if np.isfinite(c) else None for c in dr4[un]], dtype=object)
    both = committed & np.array([m is not None for m in maj])
    return {"unlabelled": int(un.sum()), "committed": int(committed.sum()),
            "agree_with_dr4_majority": round(float((best[both] == maj[both]).mean()), 4),
            "committed_by_label": {l: int(((best == l) & committed).sum())
                                   for l in model["labels"]}}


def _plain(v):
    if isinstance(v, np.ndarray):
        return [_plain(x) for x in v.tolist()]
    if isinstance(v, list):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (np.floating, float)):
        return float(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


def write_module(model: dict, path: str) -> None:
    text = ("# -*- coding: utf-8 -*-\n"
            "# GENERATED by tools/train_gaia_classifier.py; do not edit by hand.\n"
            "# The placeholder Gaia DR4 spectral classifier (gaia_taxonomy.py): a\n"
            "# linear discriminant, its training provenance and its cross-validated\n"
            "# metrics.  Retraining moves classes in a build, so it is a data-\n"
            "# contract bump (CHANGELOG.md).\n"
            "MODEL = " + pprint.pformat(_plain(model), width=100, sort_dicts=False) + "\n")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--catalog", required=True, help="a built catalog (.parquet or .csv)")
    ap.add_argument("--cache-dir", default="", help="CatalogConfig.cache_dir for the Gaia files")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--target", type=float, default=0.85,
                    help="cross-validated accuracy the committed classes must reach")
    ap.add_argument("--write", action="store_true", help=f"write {OUT}")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    frame, X, sig, cat = load(a.catalog, a.cache_dir)
    grid = np.round(np.arange(0.30, 0.96, 0.05), 2)
    metrics, (yL, pred, prob, right) = evaluate(frame, X, sig, a.folds, a.seed, grid)
    print(json.dumps({k: v for k, v in metrics.items() if k != "curve"}, indent=1))
    print("threshold curve:")
    for row in metrics["curve"]:
        print("  ", row)

    ok = [r for r in metrics["curve"] if r["accuracy"] is not None and r["accuracy"] >= a.target]
    if not ok:
        print(f"no threshold reaches {a.target}; nothing written")
        return 1
    chosen = ok[0]
    per, conf = committed_report(yL, pred, prob, right, chosen["threshold"])
    print("threshold", chosen)
    print("per label at the threshold:", json.dumps(per))
    print("committed confusion (rows measured, columns placeholder):")
    print(conf.to_string())

    lab = frame["label"].notna().to_numpy()
    model = fit_clean(X[lab], sig[lab], frame["label"].to_numpy()[lab].astype(str))
    model["threshold"] = chosen["threshold"]
    agreement = unlabelled_agreement(frame, X, sig, model)
    print("unlabelled:", json.dumps(agreement))

    if not a.write:
        return 0
    dates = cat["catalog_date"].dropna().unique().tolist()
    versions = cat["pipeline_version"].dropna().unique().tolist()
    out = {
        "name": MODEL_NAME,
        "kind": "linear discriminant, pooled covariance, training priors, per-spectrum noise",
        "feature_bands_nm": list(FEATURE_BANDS_NM),
        "clean_noise": CLEAN_NOISE,
        "labels": model["labels"],
        "threshold": chosen["threshold"],
        "means": model["means"],
        "covariance": model["covariance"],
        "priors": model["priors"],
        "trained_on": {
            "gaia": "Gaia DR4 sso_reflectance_spectrum (2026-12-02), MD5-checked",
            "labels_from": os.path.basename(a.catalog),
            "catalog_date": dates[0] if len(dates) == 1 else dates,
            "pipeline_version": versions[0] if len(versions) == 1 else versions,
            "labelled_bodies": metrics["labelled"],
            "clean_labelled_bodies": metrics["clean_labelled"],
            "trained": datetime.date.today().isoformat(),
        },
        "metrics": {
            "cv": f"{a.folds}-fold, seed {a.seed}",
            "accuracy_all": metrics["accuracy_all"],
            "accuracy_committed": chosen["accuracy"],
            "coverage_committed": chosen["coverage"],
            "per_label_committed": per,
            "dr4_majority_accuracy": metrics["dr4_majority_accuracy"],
            "placeholder_accuracy_same_bodies": metrics["placeholder_accuracy_same_bodies"],
            "albedo_rule_accuracy": metrics["albedo_rule_accuracy"],
            "placeholder_accuracy_where_albedo": metrics["placeholder_accuracy_where_albedo"],
            "albedo_bodies": metrics["albedo_n"],
            "unlabelled": agreement,
        },
    }
    write_module(out, OUT)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
