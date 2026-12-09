# -*- coding: utf-8 -*-
"""Spectral classes from Gaia DR4 reflectance spectra: a placeholder, and the
frame the published classification will replace it through.

WHY A PLACEHOLDER.  DR4 classifies 100,608 asteroids' spectra into 33 numbered
classes found without supervision (`gaia_dr4_class`), and the paper saying
which number is which named class (Galluccio & Delbo, "Gaia Data Release 4:
Reflectance spectra and taxonomy of Solar System small bodies") is listed as
"Expected 2027".  Read by majority vote against the catalog's measured
classes, the numbers are right for 57% of bodies.  Until the paper's mapping
exists, this module classifies the spectra itself and says so in every row it
touches.

THE FRAME.  A classifier is anything with `name`, `source_label`, `classify`
and `describe` (`SpectralClassifier`).  Two exist:

  * `GaussianPlaceholder`: a linear discriminant trained on the Gaia spectra
    of bodies whose class a source MEASURED, its parameters pinned in
    `gaia_class_model.py` by `tools/train_gaia_classifier.py`.  Pinned, not
    refitted per build, so a release's placeholder classes do not move when
    SsODNet's labels do, and a new model is a reviewed diff and a data-
    contract bump.
  * `DR4PaperMap`: DR4's own class numbers read through `DR4_CLASS_MAP`,
    which is EMPTY until the paper is out.  Filling it (with the paper's
    citation in `DR4_CLASS_MAP_SOURCE`) makes `active_classifier` switch to it
    with no other change; the placeholder stays importable for comparison.

FOUR LABELS, BECAUSE FOUR IS WHAT THE SPECTRA SEPARATE.  Trained on ten
complexes, the cross-validated classifier was right for 57% of 58,529
labelled bodies, no better than DR4's numbers by majority vote: at Gaia's
noise and 480-930 nm, A, K, L and Q look like S, and B and X look like C.  On
the same bodies, grouped as

    S  S-complex with A, K, L, Q   (silicate)
    C  C-complex with B and X      (dark and spectrally flat)
    V  V                           (basaltic)
    D  D with T and Z              (very red)

it is right for 77%, and for 87% of the 64% it commits to (probability 0.8 or
more); the albedo rule it stands in for (C under 0.10, else S; enrich.py) is
right for 74.5% of the bodies that have an albedo.  The metrics of the pinned
model are in `gaia_class_model.MODEL["metrics"]`.

WARNING:  THE PLACEHOLDER CANNOT FIND AN M-TYPE.  X is folded into C because visible
spectra do not separate them; Tholen separated E, M and P by albedo.  Cross-
validated on data-2026-09-29c, the bodies the placeholder calls C with a
measured albedo of 0.15-0.25 are 40% X, 28% S and 23% C (0.25 and over: 36% S,
33% X, 23% C).  Its C group is still right far more often than the albedo
rule's S on them (74% against 23% for albedo 0.10 or more), so the class
stands; but they are not relabelled X, because the albedo split would then
make most of them metal-rich M-types on less-than-even evidence.  A metal-rich
body classed here is classed C.

NOISE IS PART OF THE MODEL.  Each spectrum carries DR4's per-band errors, and
the classifier adds them to the class spread (the class shapes are learned on
spectra with median noise under CLEAN_NOISE).  A noisy spectrum therefore
gets flat probabilities and no class, instead of a confident wrong one; that
is what finds the D-types (353 of the 1,211 measured, against 3 without it).

WHAT A CLASS IS USED FOR.  `gaia_spectral_class` fills `spectral_type` only
where no source gave one (enrich.py, labelled `gaia_placeholder`), and stands
in for a class when an H-derived diameter picks its albedo (derive.py,
`derived_h_gaia_class_albedo`).  A measured class is never overridden, and a
measured density is judged only against a source's class (enrich.py,
`_reconcile_density_and_mass`).
"""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .gaia import spectra_matrix

# ─────────────────────────────────────────────────────────────────────────────
# FEATURES
# ─────────────────────────────────────────────────────────────────────────────
# DR4's 16 wavelengths are 360-1010 nm.  On the 100,648 DR4 spectra, the share
# DR4 flags 0 ("good quality") per band is 3%, 16% and 24% at 360/400/440 nm,
# 99.5-100% from 480 to 930 nm, 96.7% at 970 and 67% at 1010.  So the
# classifier reads 480-930 and needs every one of them good (99.4% of
# spectra).  DR4 normalises each spectrum to 1 at 550 nm (median 0.997 when
# interpolated between 520 and 560 here), which makes 560 nearly a linear
# function of 520; it is dropped rather than fed in as a degenerate dimension.
FEATURE_BANDS_NM: Tuple[int, ...] = (480, 520, 600, 690, 730, 770, 810, 850, 890, 930)
_NORMALISE_BANDS_NM = (520, 560)    # R(550) interpolated between these
_LN10 = np.log(10.0)

# Spectra whose median feature noise (log10 units) is under this teach the
# class shapes.  0.013 is ~3% in reflectance; at 0.02 and 0.05 relative error
# the cross-validated result moved by under a point.
CLEAN_NOISE = 0.013


def features(spectra: Optional[pd.DataFrame]) -> Tuple[pd.Index, np.ndarray, np.ndarray]:
    """(source_id, X, sigma) for every spectrum with all feature bands usable.

    X is log10 of reflectance relative to R(550) at FEATURE_BANDS_NM: a ratio,
    so a log makes blue and red slopes symmetric.  sigma is each feature's
    one-sigma error, propagated from DR4's errors on the band and on R(550).
    """
    n = len(FEATURE_BANDS_NM)
    empty = (pd.Index([], name="source_id"), np.empty((0, n)), np.empty((0, n)))
    if spectra is None or spectra.empty:
        return empty
    bands = tuple(sorted(set(FEATURE_BANDS_NM) | set(_NORMALISE_BANDS_NM)))
    sid, refl, usable, err = spectra_matrix(spectra, bands, errors=True)
    if not len(sid):
        return empty
    col = {b: i for i, b in enumerate(bands)}
    lo, hi = _NORMALISE_BANDS_NM
    w = (550 - lo) / (hi - lo)
    r550 = refl[:, col[lo]] * (1 - w) + refl[:, col[hi]] * w
    e550 = np.hypot(err[:, col[lo]] * (1 - w), err[:, col[hi]] * w)
    fc = [col[b] for b in FEATURE_BANDS_NM]
    with np.errstate(divide="ignore", invalid="ignore"):
        X = np.log10(refl[:, fc] / r550[:, None])
        sig = np.sqrt((err[:, fc] / refl[:, fc]) ** 2 + (e550 / r550)[:, None] ** 2) / _LN10
    ok = (usable.all(axis=1) & (r550 > 0) & np.isfinite(X).all(axis=1)
          & np.isfinite(sig).all(axis=1) & (sig > 0).all(axis=1))
    return sid[ok], X[ok], sig[ok]


def noise(sigma: np.ndarray) -> np.ndarray:
    """One number per spectrum: its median feature error (log10 units)."""
    return np.median(sigma, axis=1)


# ─────────────────────────────────────────────────────────────────────────────
# LABELS
# ─────────────────────────────────────────────────────────────────────────────
# Training label for each measured class the catalog carries.  Classes with
# under ten Gaia-spectrum bodies in data-2026-09-29c and no clear group (R 9,
# O 5, U 2) are left out rather than forced into a neighbour.
_GROUPS = {
    "S": ["S", "Sa", "Sk", "Sl", "Sq", "Sr", "Sv", "S:", "So",
          "A", "Ad", "Aq", "K", "Kl", "L", "Ls", "Ld", "Lq", "Q", "Qv", "Qo"],
    "C": ["C", "Cb", "Cg", "Cgh", "Ch", "Cgx", "Cx", "Cl", "Co", "Cd", "Cq", "F", "G",
          "B", "Bk", "Bu",
          "X", "Xc", "Xe", "Xk", "Xd", "Xt", "Xl", "Xs", "Xn", "Xfc", "Xdc",
          "M", "E", "P", "Pd"],
    "V": ["V", "Vw"],
    "D": ["D", "Ds", "Dl", "Dsu", "T", "Z"],
}
LABEL_OF: Dict[str, str] = {m: g for g, members in _GROUPS.items() for m in members}
LABELS: Tuple[str, ...] = ("S", "C", "V", "D")


def label_for(spectral_type) -> Optional[str]:
    """The training label for a measured class, or None if it has none."""
    if not isinstance(spectral_type, str):
        return None
    return LABEL_OF.get(spectral_type.strip())


# ─────────────────────────────────────────────────────────────────────────────
# THE MODEL: linear discriminant analysis with per-spectrum noise, in numpy
# ─────────────────────────────────────────────────────────────────────────────
def fit_lda(X: np.ndarray, y: np.ndarray, labels=LABELS, shrinkage: float = 1e-3) -> dict:
    """Class means, pooled covariance and priors from labelled features.

    `shrinkage` adds that fraction of the mean feature variance to the
    diagonal, so a near-degenerate direction cannot dominate the inverse.
    """
    labels = [l for l in labels if (y == l).any()]
    means = np.stack([X[y == l].mean(axis=0) for l in labels])
    row_of = {l: i for i, l in enumerate(labels)}
    resid = X - means[[row_of[v] for v in y]]
    cov = resid.T @ resid / max(len(X) - len(labels), 1)
    cov += shrinkage * np.trace(cov) / cov.shape[0] * np.eye(cov.shape[0])
    priors = np.array([(y == l).mean() for l in labels])
    return {"labels": list(labels), "means": means, "covariance": cov, "priors": priors}


def lda_proba(model: dict, X: np.ndarray, sigma: Optional[np.ndarray] = None,
              chunk: int = 20_000) -> np.ndarray:
    """Posterior probability of each label per row of X.

    With `sigma`, each row's own measurement variance is added to the class
    covariance before the distance is taken: the classes share that total
    covariance, so its log-determinant cancels and only the distances differ.
    """
    means = np.asarray(model["means"], dtype="float64")
    cov = np.asarray(model["covariance"], dtype="float64")
    logp = np.log(np.asarray(model["priors"], dtype="float64"))
    out = np.empty((len(X), len(means)))
    for s in range(0, len(X), chunk):
        x = X[s:s + chunk]
        d = x[:, None, :] - means[None, :, :]
        if sigma is None:
            prec = np.linalg.inv(cov)
            maha = np.einsum("nkp,pq,nkq->nk", d, prec, d)
        else:
            tot = cov[None, :, :] + sigma[s:s + chunk, :, None] ** 2 * np.eye(cov.shape[0])
            prec = np.linalg.inv(tot)
            maha = np.einsum("nkp,npq,nkq->nk", d, prec, d)
        logit = -0.5 * maha + logp
        logit -= logit.max(axis=1, keepdims=True)
        p = np.exp(logit)
        out[s:s + chunk] = p / p.sum(axis=1, keepdims=True)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# CLASSIFIERS
# ─────────────────────────────────────────────────────────────────────────────
_OUT_COLUMNS = ["gaia_spectral_class", "gaia_spectral_class_prob", "gaia_spectral_classifier"]


def _empty(index) -> pd.DataFrame:
    out = pd.DataFrame(index=index, columns=_OUT_COLUMNS, dtype=object)
    out["gaia_spectral_class_prob"] = np.nan
    return out


class SpectralClassifier:
    """What every classifier provides.

    `name`          written into each classified row and into build_info.json
    `source_label`  the `spectral_type_source` a class it supplies gets
    `classify(bodies, spectra)` -> frame indexed like `bodies` (source_id),
                    with `gaia_spectral_class` (NA where it will not commit),
                    `gaia_spectral_class_prob` and `gaia_spectral_classifier`
    """
    name = "none"
    source_label = "gaia_placeholder"

    def classify(self, bodies: pd.DataFrame, spectra: Optional[pd.DataFrame]) -> pd.DataFrame:
        return _empty(bodies.index)

    def describe(self) -> dict:
        return {"name": self.name}


class GaussianPlaceholder(SpectralClassifier):
    """The pinned linear discriminant in `gaia_class_model.MODEL`."""
    source_label = "gaia_placeholder"

    def __init__(self, model: dict):
        if tuple(model["feature_bands_nm"]) != FEATURE_BANDS_NM:
            raise ValueError("gaia_class_model was trained on other bands; retrain it")
        self.model = model
        self.name = model["name"]
        self.threshold = float(model["threshold"])

    def classify(self, bodies, spectra):
        out = _empty(bodies.index)
        sid, X, sig = features(spectra)
        keep = sid.isin(bodies.index)
        sid, X, sig = sid[keep], X[keep], sig[keep]
        if not len(sid):
            return out
        p = lda_proba(self.model, X, sig)
        best = p.argmax(axis=1)
        prob = p[np.arange(len(p)), best]
        cls = np.array(self.model["labels"], dtype=object)[best]
        out.loc[sid, "gaia_spectral_class_prob"] = prob
        out.loc[sid, "gaia_spectral_class"] = np.where(prob >= self.threshold, cls, None)
        out.loc[sid, "gaia_spectral_classifier"] = self.name
        return out

    def describe(self):
        m = self.model
        return {"name": self.name, "kind": "placeholder", "threshold": self.threshold,
                "trained_on": m.get("trained_on"), "metrics": m.get("metrics")}


# DR4's class number -> named class, from the DR4 taxonomy paper.  EMPTY until
# that paper is published; fill it from the paper's own table, with the
# citation below, and `active_classifier` uses it in place of the placeholder.
DR4_CLASS_MAP: Dict[int, str] = {}
DR4_CLASS_MAP_SOURCE: str = ""
# The DR4 probability under which a mapped class is not committed to; set from
# the paper's own guidance when the map is filled.
DR4_CLASS_MIN_PROB: float = 0.5


class DR4PaperMap(SpectralClassifier):
    """DR4's own classes, named through DR4_CLASS_MAP."""
    source_label = "gaia_dr4"

    def __init__(self, mapping: Dict[int, str], source: str, min_prob: float):
        self.mapping = dict(mapping)
        self.source = source
        self.min_prob = float(min_prob)
        self.name = _PAPER_MAP_NAME

    def classify(self, bodies, spectra):
        out = _empty(bodies.index)
        num = bodies["gaia_dr4_class"]
        named = num.map(lambda k: self.mapping.get(int(k)) if pd.notna(k) else None)
        prob = pd.to_numeric(bodies["gaia_dr4_class_prob"], errors="coerce")
        has = named.notna()
        out.loc[has, "gaia_spectral_class_prob"] = prob[has]
        out.loc[has, "gaia_spectral_class"] = named[has].where(prob[has] >= self.min_prob)
        out.loc[has, "gaia_spectral_classifier"] = self.name
        return out

    def describe(self):
        return {"name": self.name, "kind": "dr4-paper", "source": self.source,
                "classes_mapped": len(self.mapping), "min_prob": self.min_prob}


def placeholder() -> Optional[GaussianPlaceholder]:
    """The pinned placeholder, or None when no model has been trained."""
    from .gaia_class_model import MODEL
    return GaussianPlaceholder(MODEL) if MODEL else None


def active_classifier() -> SpectralClassifier:
    """The paper's mapping once it is filled in, else the placeholder."""
    if DR4_CLASS_MAP:
        return DR4PaperMap(DR4_CLASS_MAP, DR4_CLASS_MAP_SOURCE, DR4_CLASS_MIN_PROB)
    return placeholder() or SpectralClassifier()


def classify_spectra(bodies: pd.DataFrame, spectra: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Classify with the active classifier; indexed like `bodies`."""
    return active_classifier().classify(bodies, spectra)


def in_domain(semi_major_axis_au) -> np.ndarray:
    """Where a Gaia class may stand in for a type: inside the Trojans.

    The placeholder learned asteroid classes, almost all of the main belt.
    Beyond physics.OUTER_SOLAR_SYSTEM_AU (4.6 AU) it typed Haumea and Bienor
    C on the first full run (30 C, 8 D, 2 S of 40), where the catalog's own
    rule, D from the orbit, and its beyond-Jupiter albedos, apply; an asteroid
    class fitted to a TNO's colours says nothing about ice (README section 5).
    A body with no semi-major axis is out of the domain too.
    """
    from .physics import OUTER_SOLAR_SYSTEM_AU
    a = pd.to_numeric(pd.Series(semi_major_axis_au), errors="coerce").to_numpy("float64")
    return (a > 0) & (a <= OUTER_SOLAR_SYSTEM_AU)


def group_of(cls) -> Optional[str]:
    """The four-group label of any class: a group itself, or a member's."""
    if not isinstance(cls, str) or not cls.strip():
        return None
    cls = cls.strip()
    return cls if cls in LABELS else LABEL_OF.get(cls)


def agreement(spectral_type: pd.Series, type_source: pd.Series,
              gaia_class: pd.Series) -> pd.Series:
    """Does a MEASURED class fall in the group the body's Gaia spectrum gives?

    True or False where a source measured the class (`spectral_type_source`
    "source" or "tholen"), Gaia committed a class, and both have a group; NA
    everywhere else.  Cross-validated, the placeholder agrees with measured
    classes for 86% of the bodies it commits to, so a False is a row to read:
    the spectrum, or the class it contradicts, is wrong.  Compared by group,
    so it keeps its meaning when DR4's own named classes replace the
    placeholder.
    """
    measured = type_source.isin(["source", "tholen"]).to_numpy()
    mine = spectral_type.astype("string").map(group_of, na_action="ignore")
    theirs = gaia_class.astype("string").map(group_of, na_action="ignore")
    has = measured & mine.notna().to_numpy() & theirs.notna().to_numpy()
    same = (mine.astype("string") == theirs.astype("string")).fillna(False).to_numpy()
    out = pd.array(np.where(has, same, False), dtype="boolean")
    out[~has] = pd.NA
    return pd.Series(out, index=spectral_type.index)


# The `spectral_type_source` values a Gaia class can carry.
GAIA_SOURCE_LABELS: List[str] = [GaussianPlaceholder.source_label, DR4PaperMap.source_label]
_PAPER_MAP_NAME = "gaia-dr4-paper-map"


def source_label(classifier_name) -> str:
    """The `spectral_type_source` for a class named by `classifier_name`.

    Read off the row's own `gaia_spectral_classifier`, so a built catalog
    enriched again labels each class by what made it, not by what is active.
    """
    if isinstance(classifier_name, str) and classifier_name == _PAPER_MAP_NAME:
        return DR4PaperMap.source_label
    return GaussianPlaceholder.source_label
