# -*- coding: utf-8 -*-
"""Which paper each SsODNet value came from, for the bodies it weighs.

IMCCE asks users of ssoBFT to publish, where possible, the reference behind
each property they use (CITATIONS.md section 1; General_Research rc-768).  The
bulk table has no reference columns: each value's `bibref` lives only in that
body's ssoCard, about 23 kB of JSON per body.  For all 1.56 M bodies that is
some 36 GB and over a million requests, so the map is scoped on purpose:

  MAPPED      every body for which SsODNet supplies a MASS or a DENSITY (about
              540 in the 2026-11 table).  Those set a body's tonnage, which is
              what this catalog's consumers price, and a mass measurement is
              rare enough that its paper matters.  For each such body every
              imported property is mapped: diameter, albedo, mass, density,
              taxonomy, H and, since 0.17.0, the rotation period
              (General_Research rc-871).
  NOT MAPPED  every other SsODNet value (~150,000 diameters and albedos,
              ~170,000 taxonomies, ~1.56 M H).  Their reference is one request
              away: the ssoCard of the row's `ssodnet_id`.

The map is a companion file, `ssodnet_property_refs.csv`, one row per body and
property, and a release ships it beside the catalog.  It changes no value.
Each row says what the card says the value is beside what the build imported,
because the card is served live and the bulk table is a snapshot: a row whose
values disagree names a reference for the CARD's value, which is flagged.

WHAT `status` = "resolved" MEANS, AND WHAT IT DOES NOT (General_Research
rc-1002): the card's value equals the value the build imported FROM SsODNet,
and the card names a reference for it.  It says nothing about whether the
catalog published that value; another source may have won the merge.
`catalog_selected` says that: True where the row's `<stem>_provider` is
SsODNet, False where another source's value was published, and empty where
the catalog has no provider column for the property (density, taxonomy) or
was not given to the map.

Since 0.17.0 each row also carries the card's own account of how the value
was reached (rc-1002):
  `method`         the card's method labels for the property ("Computed",
                   "ADAM", ...); for a spin, its technique ("LC", "KOALA").
  `selection`      the card's link to the DataCloud entries it selected, so a
                   value SsODNet combined from several estimates can be traced
                   to each one.
  `computed_from`  for a value the card labels Computed, the same card's
                   references for the properties it is computed from: an
                   albedo from the diameter and H (Berthier et al. 2023,
                   section 4.2.6), a density from the mass and diameter, a
                   mass from the density and diameter.

A SPIN is matched, not assumed (rc-871).  The bulk table's spins are a ranked
list and the import keeps the first period it holds (ssodnet._first_period);
the card's `spins` list is matched to the imported period, and only when no
solution matches does the row fall back to the card's first, flagged as a
differing value, as any other property's would be.
"""

import math
import time
from typing import Dict, List, Optional
from urllib.parse import quote

import pandas as pd
import requests

from ._log import say
from .config import CatalogConfig

# Many bodies per request (`q=A,B,...` returns a JSON list of cards).
SSOCARD_URL = "https://ssp.imcce.fr/webservices/ssodnet/api/ssocard.php?q="
REFS_FILENAME = "ssodnet_property_refs.csv"
BATCH = 40            # ~1 MB of cards per request
PAUSE_S = 1.0         # between requests: a courtesy to a public service

# The four columns after `status` are new in 0.17.0; appended, so a reader
# that indexed the earlier twelve by position still finds them.
REFS_COLUMNS = ["designation", "ssodnet_id", "property", "imported_value",
                "card_value", "values_agree", "shortbib", "bibcode", "doi",
                "ssocard_version", "ssocard_datetime", "status",
                "method", "selection", "computed_from", "catalog_selected"]

# catalog column -> (path into card["parameters"]["physical"], value key, scale)
# The bibref sits on the property; for H it sits on `absolute_magnitude`.
# `spins` is a list of solutions, each with its own bibref: see _spin_node.
_PROPERTIES = {
    "diameter_km":          ("diameter", "value", 1.0),
    "albedo":               ("albedo", "value", 1.0),
    "estimated_mass_kg":    ("mass", "value", 1.0),
    "density_gcm3":         ("density", "value", 1e-3),    # card: kg/m^3
    "spectral_type":        ("taxonomy", "class", None),
    "absolute_magnitude_h": ("absolute_magnitude", "H", 1.0),
    "rotation_period_h":    ("spins", "period", 1.0),      # hours on both sides
}

# What a Computed card value is computed from, as card properties.
_COMPUTED_FROM = {
    "albedo":   ("diameter", "absolute_magnitude"),
    "density":  ("mass", "diameter"),
    "mass":     ("density", "diameter"),
    "diameter": ("albedo", "absolute_magnitude"),
}

# The catalog column naming who supplied each property's published value.
# Density and taxonomy have none, so their `catalog_selected` stays empty.
_PROVIDER_COLUMN = {
    "diameter_km":          "diameter_provider",
    "albedo":               "albedo_provider",
    "estimated_mass_kg":    "mass_provider",
    "absolute_magnitude_h": "h_provider",
    "rotation_period_h":    "rotation_period_provider",
}
SSODNET_PROVIDER = "SsODNet"       # the merge's name for this source


def bodies_to_map(ssodnet: pd.DataFrame) -> pd.DataFrame:
    """The SsODNet rows the map covers: those with a mass or a density."""
    if ssodnet is None or ssodnet.empty or "ssodnet_id" not in ssodnet.columns:
        return pd.DataFrame()
    has = pd.Series(False, index=ssodnet.index)
    for col in ("estimated_mass_kg", "density_gcm3"):
        if col in ssodnet.columns:
            has |= ssodnet[col].notna()
    return ssodnet[has & ssodnet["ssodnet_id"].notna()]


def _fetch_cards(ids: List[str], config: CatalogConfig) -> Dict[str, dict]:
    """ssoCards by id; a failed batch leaves its ids out."""
    cards: Dict[str, dict] = {}
    for i in range(0, len(ids), BATCH):
        batch = ids[i:i + BATCH]
        url = SSOCARD_URL + ",".join(quote(str(x), safe="") for x in batch)
        try:
            r = requests.get(url, timeout=config.request_timeout)
            r.raise_for_status()
            got = r.json()
        except (requests.exceptions.RequestException, ValueError) as exc:
            say(f"     WARN  ssoCard batch {i // BATCH + 1} failed "
                f"({type(exc).__name__}); its bodies are marked unavailable")
            continue
        for card in got if isinstance(got, list) else [got]:
            if isinstance(card, dict) and card.get("id") is not None:
                cards[str(card["id"])] = card
        if i + BATCH < len(ids):
            time.sleep(PAUSE_S)
    return cards


def _bib(refs, key: str) -> str:
    return ";".join(str(b.get(key) or "") for b in refs if isinstance(b, dict))


def _agree(imported, card) -> Optional[bool]:
    if imported is None or card is None:
        return None
    if isinstance(imported, str) or isinstance(card, str):
        return str(imported).strip() == str(card).strip()
    a, b = float(imported), float(card)
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=0.0)


def _period(solution) -> Optional[float]:
    period = (solution or {}).get("period")
    value = period.get("value") if isinstance(period, dict) else period
    return None if value is None else float(value)


def _spin_node(spins, imported) -> dict:
    """The card's spin solution behind the imported period.

    The one whose period agrees with the imported value; failing that the
    card's first, so the row reports the card's leading value as differing
    rather than inventing a match.  An empty dict when the card has none.
    """
    solutions = [s for s in (spins or []) if isinstance(s, dict)]
    for s in solutions:
        if _agree(imported, _period(s)):
            return s
    return solutions[0] if solutions else {}


def _methods(node: dict, prop: str) -> str:
    if prop == "spins":
        return str(node.get("technique") or "")
    labels = []
    for m in node.get("method") or []:
        if isinstance(m, dict) and m.get("label"):
            labels.append(str(m["label"]))
    return ";".join(labels)


def _computed_from(phys: dict, prop: str, method: str) -> str:
    """'diameter: A;B | absolute_magnitude: C' for a Computed value, else ''."""
    if "Computed" not in method.split(";") or prop not in _COMPUTED_FROM:
        return ""
    parts = []
    for dep in _COMPUTED_FROM[prop]:
        refs = (phys.get(dep) or {}).get("bibref") or []
        parts.append(f"{dep}: {_bib(refs, 'shortbib') or 'no bibref in card'}")
    return " | ".join(parts)


def property_rows(row: pd.Series, card: Optional[dict]) -> List[dict]:
    """The map's rows for one body: one per property it imported."""
    out = []
    meta = (card or {}).get("ssocard") or {}
    phys = (((card or {}).get("parameters") or {}).get("physical")) or {}
    for col, (prop, key, scale) in _PROPERTIES.items():
        imported = row.get(col)
        if imported is None or (not isinstance(imported, str) and pd.isna(imported)):
            continue
        entry = {"designation": row.get("designation"),
                 "ssodnet_id": row.get("ssodnet_id"), "property": col,
                 "imported_value": imported, "card_value": None,
                 "values_agree": None, "shortbib": "", "bibcode": "", "doi": "",
                 "ssocard_version": meta.get("version"),
                 "ssocard_datetime": meta.get("datetime"),
                 "method": "", "selection": "", "computed_from": "",
                 "catalog_selected": None}
        if card is None:
            entry["status"] = "card unavailable"
            out.append(entry)
            continue
        if prop == "spins":
            node = _spin_node(phys.get(prop), imported)
            value = _period(node)
        else:
            node = phys.get(prop) or {}
            value = node.get(key)
        if isinstance(value, dict):          # H: {"value": ..., "error": ...}
            value = value.get("value")
        if value is not None and scale is not None:
            value = float(value) * scale
        refs = node.get("bibref") or []
        method = _methods(node, prop)
        entry.update(card_value=value, values_agree=_agree(imported, value),
                     shortbib=_bib(refs, "shortbib"), bibcode=_bib(refs, "bibcode"),
                     doi=_bib(refs, "doi"), method=method,
                     selection=str((node.get("links") or {}).get("selection") or ""),
                     computed_from=_computed_from(phys, prop, method))
        if not refs:
            entry["status"] = "no bibref in card"
        elif value is None:
            entry["status"] = "no value in card"
        elif entry["values_agree"] is False:
            entry["status"] = "card value differs: reference is for the card's value"
        else:
            entry["status"] = "resolved"
        out.append(entry)
    return out


def mark_selected(df: pd.DataFrame, catalog: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Fill `catalog_selected`: did the published row take SsODNet's value?

    Read from the catalog's `<stem>_provider` columns by designation.  Empty
    for a property with no provider column, and for a body the catalog does
    not hold (validation dropped it), since then nothing was published.
    """
    sel = pd.Series(pd.NA, index=df.index, dtype="boolean")
    if catalog is None or df.empty or "designation" not in catalog.columns:
        df["catalog_selected"] = sel
        return df
    unique = catalog.drop_duplicates("designation")
    by_des = unique.set_index(unique["designation"].astype(str))
    des = df["designation"].astype(str)
    for prop, col in _PROVIDER_COLUMN.items():
        if col not in by_des.columns:
            continue
        rows = (df["property"] == prop) & des.isin(by_des.index)
        provider = by_des[col].reindex(des[rows]).astype("string")
        sel.loc[rows] = (provider == SSODNET_PROVIDER).fillna(False).to_numpy()
    df["catalog_selected"] = sel
    return df


def mass_method(catalog: pd.DataFrame, refs: Optional[pd.DataFrame]) -> pd.Series:
    """`mass_method` (1.18.0): how the provider reached the published mass.

    The ssoCard's method label for the mass ("Bin-Genoid", "EPHEM",
    "DEFLECT", ... or "Computed", a mass SsODNet derived from a density and a
    diameter rather than measured), for the rows the map covers whose
    published mass is SsODNet's and whose card agrees with it.  Empty
    elsewhere: not "unknown method", only "not mapped".  `mass_measured`
    keeps its meaning (the owner's decision on General_Research rc-904);
    this column is what lets a reader tell a computed mass from a measured
    one.
    """
    out = pd.Series(pd.NA, index=catalog.index, dtype="string")
    if refs is None or refs.empty or "designation" not in catalog.columns:
        return out
    m = refs[(refs["property"] == "estimated_mass_kg")
             & refs["catalog_selected"].fillna(False).astype(bool)
             & refs["values_agree"].fillna(False).astype(bool)
             & refs["method"].fillna("").astype(str).ne("")]
    by_des = dict(zip(m["designation"].astype(str), m["method"].astype(str)))
    mapped = catalog["designation"].astype(str).map(by_des)
    return out.where(mapped.isna(), mapped.astype("string"))


def property_refs(ssodnet: pd.DataFrame, config: CatalogConfig,
                  catalog: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """The companion map for one build's SsODNet frame.

    `catalog`, the published rows, fills `catalog_selected`; without it that
    column is empty.
    """
    rows = bodies_to_map(ssodnet)
    if rows.empty:
        return pd.DataFrame(columns=REFS_COLUMNS)
    say(f"\n  SsODNet property references: {len(rows):,} bodies with a mass "
        f"or density, ssoCards in batches of {BATCH} ...")
    ids = [str(x) for x in rows["ssodnet_id"].tolist()]
    cards = _fetch_cards(ids, config)
    # A card the id did not find is asked for again by number.  ssoBFT's `id`
    # for a name with click consonants (469705 "ǂKá̦gára", 229762) arrives as
    # U+FFFD replacement characters, measured 2026-11-19, which matches no
    # card; the number does.
    by_number: Dict[str, dict] = {}
    retry = [str(d) for i, d in zip(ids, rows["designation"].astype(str))
             if i not in cards and d.isdigit()]
    if retry:
        for card in _fetch_cards(retry, config).values():
            if card.get("number") is not None:
                by_number[str(card["number"])] = card
    out = []
    for _, row in rows.iterrows():
        card = cards.get(str(row["ssodnet_id"])) or by_number.get(str(row["designation"]))
        out.extend(property_rows(row, card))
    df = mark_selected(pd.DataFrame(out, columns=REFS_COLUMNS), catalog)
    vc = df["status"].value_counts()
    say(f"     OK  {len(df):,} property rows; "
        + ", ".join(f"{k}: {int(v):,}" for k, v in vc.items()))
    return df


def refs_summary(df: pd.DataFrame) -> dict:
    """Counts for build_info.json and the release notes."""
    if df is None or df.empty:
        return {"bodies": 0, "rows": 0, "status": {}}
    return {"bodies": int(df["ssodnet_id"].nunique()), "rows": int(len(df)),
            "status": {str(k): int(v) for k, v in df["status"].value_counts().items()},
            "scope": "bodies with an SsODNet mass or density; every other "
                     "SsODNet value's reference is in the ssoCard of its ssodnet_id"}

