# -*- coding: utf-8 -*-
"""The mineral PHASES inside each class's four coarse fractions  (data contracts 1.7.0, 1.8.0).

1.8.0 resolves two of them further, into `comp_phases_detailed`: see the
section of that name at the foot of this module.

`TAXONOMY_COMPOSITION` gives every class four mass fractions (metal, silicate,
carbon, ice) and a `minerals` list that NAMES what is there without saying how
much.  A consumer valuing a body can therefore sell "silicate" but not the
olivine and plagioclase it is made of, "metal" but not the phosphide in it,
and nothing at all of the troilite, magnetite or carbonate that sits in the
residual those four leave.  This module says how much of each.

TWO TABLES, AND THE SPLIT BETWEEN THEM IS THE CONTRACT:

  `PHASE_SHARES`       how each coarse fraction divides among its phases, as
                       SHARES that sum to 1 within the group.  The absolute
                       fraction is share x the row's coarse fraction, so the
                       phases of a group always add back to the coarse figure
                       by construction, and a coarse fraction revised later
                       moves its phases with it rather than disagreeing.

  `ACCESSORY_PHASES`   phases that belong to NONE of the four groups -- the
                       sulfides, oxides and carbonates -- as ABSOLUTE fractions
                       of the body, carved out of the residual the four coarse
                       fractions leave (which a consumer otherwise floors at a
                       bulk-silicate value).  They may not exceed it.

So this module adds detail and moves no existing number: every `comp_*`
column a build wrote before 1.7.0 is unchanged, and `comp_phases` is new.

`PHASE_GROUP` is the vocabulary: every phase any row may name, and the group
it belongs to.  A phase outside it is a test failure, because a consumer keys
its prices on these names.

WHERE A NUMBER HAS A SOURCE, THIS IS IT (all shares are of the group, all
accessory figures of the body, all rounded):

  ordinary chondrite     S, Sq, Q: the L/LL mean of the XRD modal abundances
    (S complex, Q)       in Dunn, Cressey, McSween & McCoy (2010, MAPS 45,
                         123): olivine ~50 wt%, low-Ca pyroxene ~21, high-Ca
                         pyroxene ~5, plagioclase ~10, troilite ~5.5, chromite
                         ~0.5.  Normalised over the silicates that is olivine
                         0.58 / orthopyroxene 0.24 / pyroxene 0.06 /
                         plagioclase 0.12, and troilite and chromite are body
                         fractions.  Sa, Sr, Sv, Sk and Sl lean that split
                         toward the neighbour class their label names; the
                         lean is a judgement, not a measurement.
  CI chondrite           C, B, Cb, F: Orgueil and Ivuna by XRD (King, Schofield,
                         Howard & Russell 2015, GCA 165, 148): phyllosilicate
                         (serpentine + saponite) ~81-84 VOL%, magnetite ~6-10,
                         sulfide ~5-7, carbonate ~2-5, olivine a few percent.
                         The paper's modes are by volume (this line said wt%
                         until 0.13.1).  The silicate split, phyllosilicate
                         0.95 / olivine 0.05, is an ESTIMATE, not a
                         conversion: by volume, phyllosilicate is 0.988 of
                         the two in Orgueil (83.0 / 1.0) and 0.976 in Ivuna
                         (82.5 / 2.0; Table 1, p. 154), and no volume-to-mass
                         conversion was made (General_Research rc-344).
  CM chondrite           Cg, Ch, G: Howard, Alexander, Schrader & Dyl (2015,
                         GCA 149, 206): phyllosilicate 70-90 wt%, olivine +
                         pyroxene most of the rest, magnetite and sulfide a few
                         percent, carbonate ~1-2.  The split, phyllosilicate
                         0.85 / olivine 0.10 / pyroxene 0.05, is an ESTIMATE
                         inside that range, not computed from a mode.  One
                         comparator: Murchison, 72.5 vol% phyllosilicate and
                         23.4 vol% olivine + orthopyroxene, so 0.756 of the
                         two by volume (Howard et al. 2011 as reproduced in
                         Lee & Lindgren 2016, MAPS 51, 1003, Table 4, p. 1007).
                         One CM2.5 sample by volume does not set a class-wide
                         mass split (General_Research rc-345).
  carbon, C complex      0.70 insoluble macromolecular organic matter to 0.30
                         soluble organics: IOM is 70-99% of the organic carbon
                         in CI/CM chondrites (Alexander et al. 2007, GCA 71,
                         4380); the low end, so the split does not over-credit
                         the cheaper row.
  enstatite chondrite    Xe: EH, enstatite ~60-70 wt% with plagioclase, metal
                         ~20-25, sulfides (troilite, niningerite) ~10; the
                         schreibersite share of the metal is ~0.03 (E
                         chondrites carry 1-2 wt% schreibersite in bulk).
  aubrite                E: enstatite near 0.95 of the silicate, trace
                         plagioclase and forsterite, troilite ~1 wt%.
  iron / mesosiderite    M, Xk: the metal is kamacite + taenite with ~1.5%
                         schreibersite, (Fe,Ni)3P, at ~15.5 wt% P, which is
                         the 0.2-0.3 wt% bulk P of the common iron groups.
  HED                    V: eucrite pyroxene (pigeonite/augite) and
                         plagioclase in near-equal parts, diogenite
                         orthopyroxene, trace olivine; chromite and ilmenite
                         ~1 wt% each (Mittlefehldt 2015, Chem. Erde 75, 155).
  CV / CO                K, L: olivine-dominated with CAIs; spinel is the CAI
                         mineral.  L-types need the highest CAI content of any
                         spectrum (Sunshine et al. 2008, Science 320, 514), so
                         L carries the most spinel the residual allows.
  ices, D Z P            the cometary volatile mix, H2O : CO2 : NH3 =
                         100 : 4.7 : 0.67 by number (Rubin et al. 2019, MNRAS
                         489, 594, 67P bulk from ROSINA), CO dropped as too
                         volatile to survive at asteroid distances.  By mass
                         (molar masses, normalised over the three species)
                         that is water 0.892, carbon dioxide 0.102, ammonia
                         0.006.  T takes the same vector as a retained-
                         species SCENARIO (General_Research rc-973): on two
                         large T-types Kwon et al. (2022, A&A 666, A173) see
                         OH and no water-ice or other volatile band, and the
                         JWST coma limits CO2/H2O < 0.7% on 238P (Kelley et
                         al. 2023, Nature 619, 720) and < 0.2% on 358P
                         (Hsieh et al. 2025, PSJ 6, 3) are gas-production
                         ratios, not a body's phase fractions.  No T-type
                         nucleus composition has been measured.
  D, Z, P accessories    Tagish Lake, the proposed D-type analogue (Hiroi et al.
                         2001, Science 293, 2234), whose accessories are
                         magnetite, sulfide and Ca-Fe-Mg carbonate.  The
                         AMOUNTS are not from it: Hiroi gives only "carbon
                         rich (4 to 5 wt.%)" and defers the composition to
                         Brown et al. (2000, Science 290, 320), which says
                         magnetite is far more abundant than in most CMs and
                         replaces the sulfides, but gives no modal wt%.
                         Two modal comparators, neither a class amount
                         (General_Research rc-343): Izawa et al. (2010, MAPS
                         45, 675, Table 3) find the lithologies differ
                         widely, magnetite 6-17 wt%, siderite 4-24, pyrrhotite
                         10-18; Schrader et al. (2024, GCA 380, 48, Table 2)
                         point-count one carbonate-rich sample at Ca-carbonate
                         3.20, magnetite 4.59 and Fe sulfide 1.86 VOL%.
                         The assemblage is a meteorite-based SCENARIO for
                         D, and carrying it to Z and P is a model
                         assumption (General_Research rc-987): Tagish Lake
                         specimens match D, X, C and C/Xc spectra, and the
                         D and X matches, TL10a and TL4, differ in siderite,
                         11.2 and 2.2 wt% (Gilmour, Herd & Beck 2019, MAPS
                         54, 1951, Tables 1 and 4); Vernazza et al. (2013,
                         Icarus 225, 517) find one main-belt match, 368
                         Haidea, and put Tagish Lake-like bodies at < 0.02%
                         of the Jupiter Trojans.

WHAT HAS NO SOURCE: every split for A, R, O and T; the CI and CM silicate
splits as numbers (above: the phases are sourced, the shares estimated); the silicate split of the
X-complex members beyond "enstatite dominates"; the Sa/Sr/Sv/Sk/Sl leans;
the D, Z, T, P carbon split (organics 0.60 / carbon 0.40, left as it was when
1.10.0 cut their carbon to Tagish Lake's 0.04);
the D, Z, P accessory amounts (magnetite ~5, sulfide ~3, carbonate ~3 wt%:
the species are Tagish Lake's, the numbers are not, and the modal study,
Zolensky et al. 2002, MAPS 37, 737, is not read); and which accessory the
residual goes to in a class whose analogue is uncertain.
Those are the row's own `minerals` list turned into numbers, and are here so
that a consumer is never left to invent them per row.

X and Xc are NOT typed: like every other field of those rows they are the
mass-weighted mixture of P, M and E (taxonomy.X_SPLIT_COUNTS), derived here and
rescaled so each group still sums to the row's own coarse fraction.
"""

import json
from typing import Dict, Optional

from .taxonomy import TAXONOMY_COMPOSITION, X_SPLIT_CLASSES, X_SPLIT_COUNTS, X_SPLIT_ROWS


# The four coarse groups, in the order their fields appear in TAXONOMY_COMPOSITION.
GROUP_FIELDS: Dict[str, str] = {
    "metal":    "metal_fraction",
    "silicate": "silicate_fraction",
    "carbon":   "carbon_fraction",
    "ice":      "ice_fraction",
}
ACCESSORY = "accessory"

# Every phase a row may name, and the group it belongs to.  The names are the
# consumer's price keys, so they are spelled as its mineral table spells them.
PHASE_GROUP: Dict[str, str] = {
    "nickel-iron":     "metal",      # kamacite + taenite
    # 1.8.0: the alloy resolved into the phases it is made of, and a carbide
    "kamacite":        "metal",      # alpha-(Fe,Ni), ~6.5 wt% Ni
    "taenite":         "metal",      # gamma-(Fe,Ni), ~30 wt% Ni, with plessite
    "tetrataenite":    "metal",      # ordered FeNi, ~50 wt% Ni
    "cohenite":        "metal",      # (Fe,Ni)3C
    "schreibersite":   "metal",      # (Fe,Ni)3P
    "olivine":         "silicate",
    "orthopyroxene":   "silicate",   # low-Ca pyroxene
    "pyroxene":        "silicate",   # high-Ca / clinopyroxene, pigeonite
    "enstatite":       "silicate",
    "plagioclase":     "silicate",
    "phyllosilicates": "silicate",   # serpentine, saponite
    "silicates":       "silicate",   # anhydrous, unspecified
    "carbon":          "carbon",     # insoluble macromolecular organic matter, graphite
    "organics":        "carbon",     # soluble organic matter
    "water":           "ice",
    "carbon dioxide":  "ice",
    "ammonia":         "ice",
    "troilite":        ACCESSORY,    # FeS, standing for all Fe sulfides
    # 1.8.0: the sulfides troilite stood for, by species
    "pyrrhotite":      ACCESSORY,    # Fe(1-x)S, as Fe7S8
    "pentlandite":     ACCESSORY,    # (Fe,Ni)9S8
    "niningerite":     ACCESSORY,    # (Mg,Fe,Mn)S
    "oldhamite":       ACCESSORY,    # CaS
    "daubreelite":     ACCESSORY,    # FeCr2S4
    "magnetite":       ACCESSORY,    # Fe3O4
    "chromite":        ACCESSORY,    # FeCr2O4
    "ilmenite":        ACCESSORY,    # FeTiO3
    "perovskite":      ACCESSORY,    # CaTiO3, a CAI oxide (1.8.0)
    "spinel":          ACCESSORY,    # MgAl2O4, the CAI oxide
    "hibonite":        ACCESSORY,    # CaAl12O19, a CAI oxide (1.8.0)
    "carbonates":      ACCESSORY,    # calcite, dolomite, breunnerite
    # 1.8.0: the calcium phosphates, where a chondrite's phosphorus sits
    "merrillite":      ACCESSORY,    # Ca9NaMg(PO4)7
    "chlorapatite":    ACCESSORY,    # Ca5(PO4)3Cl
}

# ── Shares within a group, reused across the classes that share an analogue ──
_METAL_PLAIN     = {"nickel-iron": 1.0}
_METAL_IRON      = {"nickel-iron": 0.985, "schreibersite": 0.015}
_METAL_ENSTATITE = {"nickel-iron": 0.97,  "schreibersite": 0.03}

# _SIL_OC is a scenario shared by S, Sq, Q, Sk and Sl, with no derivation.
# Comparator (General_Research rc-466): Dunn et al. 2010 (MAPS 45, 123,
# Table 5) give XRD whole-rock modes for 48 equilibrated H, L and LL falls,
# by group, with high-Ca pyroxene and troilite as their own phases; mapping
# those groups onto Bus-DeMeo classes is a judgement.
_SIL_OC  = {"olivine": 0.58, "orthopyroxene": 0.24, "pyroxene": 0.06, "plagioclase": 0.12}
_SIL_CI  = {"phyllosilicates": 0.95, "olivine": 0.05}                    # estimate (rc-344)
_SIL_CM  = {"phyllosilicates": 0.85, "olivine": 0.10, "pyroxene": 0.05}  # estimate (rc-345)
# _SIL_CV (K) is a scenario, as are Cgh's, L's and V's shares below: none
# has a numerical derivation.  One mapped CV3, NWA 5772, is olivine 17%,
# low-Ca pyroxene 25% and phyllosilicate-rich matrix 47% (Martin et al.
# 2013, GCA 120, Table 2), one sample in categories that do not map onto
# these (General_Research rc-462).
_SIL_CV  = {"olivine": 0.75, "pyroxene": 0.20, "plagioclase": 0.05}

_CARBON_CC        = {"carbon": 0.70, "organics": 0.30}
# _CARBON_PRIMITIVE is a SCENARIO, kept as one until a like-for-like value
# exists, with phase definitions and an analogue transfer that match
# (General_Research rc-384).  Comparator: in
# one pristine Tagish Lake chip "around 2% of the organic material is
# thermally labile and solvent soluble" (Grady et al. 2002, MAPS 37, 713,
# abstract), a thirtieth of the 0.60 here.  One carbonate-rich chip is not a
# class, and the paper's fractions may not match these phase definitions.
_CARBON_PRIMITIVE = {"organics": 0.60, "carbon": 0.40}
_CARBON_PLAIN     = {"carbon": 1.0}

_ICE_BOUND = {"water": 1.0}                         # bound water, hydrated classes
_ICE_COMET = {"water": 0.892, "carbon dioxide": 0.102, "ammonia": 0.006}

_ACC_OC = {"troilite": 0.055, "chromite": 0.005}
# _ACC_CI and _ACC_CM are SCENARIOS in body-mass units with no recorded
# volume-to-mass conversion or class mapping.  CI: King et al. 2015 (GCA 165,
# p. 148 and Table 1) give modal VOLUME percentages, magnetite 6-10, sulphides
# 4-7 and carbonates <3 (Orgueil 6.7 / 5.7 / 3.3 vol%), and one CI vector is
# carried to all of B, C, Cb and F (General_Research rc-566).  CM: King,
# Schofield & Russell 2017 (MAPS 52, p. 1197) give CM1 magnetite 2-3,
# Fe-sulfide <5 and calcite <2 vol%, varying with petrologic subtype; one
# vector is carried to Cg, Ch and G, and Fe-sulfide is read as troilite
# (rc-570).  The vol% figures are comparators, not a mass replacement.
#
# B shares the CI vector.  Bennu's returned sample is a check on it, not a
# replacement (General_Research rc-1073): three XRD subsamples hold 5-7.2
# vol% combined Fe-sulfide (King et al. 2026, MAPS 61, 1077, Table 2), and
# density-normalising their modes gives about 8.1-11.9 wt% Fe-sulfide and
# 8.1-10.9 wt% magnetite on the XRD-phase basis, above the 5 and 7 here.
# A Bennu-specific case would need modal representativeness and a sulfide
# mass split; none is modelled.
_ACC_CI = {"magnetite": 0.07, "troilite": 0.05, "carbonates": 0.03}
_ACC_CM = {"troilite": 0.03, "magnetite": 0.02, "carbonates": 0.01}
_ACC_TL = {"magnetite": 0.05, "troilite": 0.03, "carbonates": 0.03}   # Tagish Lake's phases; amounts unsourced (rc-343 comparators above)


def _row(metal, silicate, carbon, ice=None):
    """One PHASE_SHARES row; a group left None has a zero coarse fraction."""
    out = {"metal": metal, "silicate": silicate, "carbon": carbon}
    if ice is not None:
        out["ice"] = ice
    return out


PHASE_SHARES: Dict[str, Dict[str, Dict[str, float]]] = {
    # ── C complex ───────────────────────────────────────────────────────────
    "B":   _row(_METAL_PLAIN, _SIL_CI, _CARBON_CC, _ICE_BOUND),
    "C":   _row(_METAL_PLAIN, _SIL_CI, _CARBON_CC, _ICE_BOUND),
    "Cb":  _row(_METAL_PLAIN, _SIL_CI, _CARBON_CC, _ICE_BOUND),
    "F":   _row(_METAL_PLAIN, _SIL_CI, _CARBON_CC, _ICE_BOUND),
    "Cg":  _row(_METAL_PLAIN, _SIL_CM, _CARBON_CC, _ICE_BOUND),
    "Ch":  _row(_METAL_PLAIN, _SIL_CM, _CARBON_CC, _ICE_BOUND),
    "G":   _row(_METAL_PLAIN, _SIL_CM, _CARBON_CC, _ICE_BOUND),
    # CH/CK: the row names olivine first; CK chondrites are olivine-rich.
    # 50/40/10 is a scenario.  One mapped CK4, NWA 5798, is olivine 54%,
    # low- and high-Ca pyroxene 15% and 5%, and matrix 9%, recrystallised to
    # olivine (Martin et al. 2013, Table 2): a sample, not a class (rc-461).
    # The CH/CK analogue is itself a scenario (General_Research rc-1019).
    # The measured spectral links are to CM: Vernazza et al. (2016, AJ 152,
    # 54) compare 70 Ch/Cgh asteroids with CM spectra, and Sanderson et al.
    # (2026, J. Geol. Soc. 183, Tables 1-2) tie CM1s NWA 4765 and MIL 05137,
    # 88 and 89 vol% phyllosilicate, to 13 Egeria and 19 Fortuna, which this
    # catalog classes Ch.  A spectral link, a meteorite analogue and a mass
    # split are three claims, and none here is a Cgh assay; moving Cgh to the
    # CM split would move its density comparator (CK 2.85) with it.
    "Cgh": _row(_METAL_PLAIN,
                {"phyllosilicates": 0.50, "olivine": 0.40, "pyroxene": 0.10},
                _CARBON_CC, _ICE_BOUND),
    # ── S complex and Q: ordinary chondrite ─────────────────────────────────
    "S":   _row(_METAL_PLAIN, _SIL_OC, _CARBON_PLAIN),
    "Sq":  _row(_METAL_PLAIN, _SIL_OC, _CARBON_PLAIN),
    "Q":   _row(_METAL_PLAIN, _SIL_OC, _CARBON_PLAIN),
    "Sk":  _row(_METAL_PLAIN, _SIL_OC, _CARBON_PLAIN),
    "Sl":  _row(_METAL_PLAIN, _SIL_OC, _CARBON_PLAIN),
    # Sa, Sr, Sv: the leans are scenarios, kept until a subtype-matched
    # quantitative basis exists.  DeMeo & Carry (2015, Asteroids IV,
    # Table 1, p. 17) tie these labels to Gaffey's olivine-to-orthopyroxene
    # classes but give no mass shares (General_Research rc-419).
    "Sa":  _row(_METAL_PLAIN,
                {"olivine": 0.75, "orthopyroxene": 0.12, "pyroxene": 0.03,
                 "plagioclase": 0.10}, _CARBON_PLAIN),
    "Sr":  _row(_METAL_PLAIN,
                {"olivine": 0.45, "orthopyroxene": 0.35, "pyroxene": 0.08,
                 "plagioclase": 0.12}, _CARBON_PLAIN),
    "Sv":  _row(_METAL_PLAIN,
                {"olivine": 0.30, "orthopyroxene": 0.30, "pyroxene": 0.20,
                 "plagioclase": 0.20}, _CARBON_PLAIN),
    # ── X complex members (X and Xc are derived below) ──────────────────────
    # M's and Xk's 70 / 20 / 10 and Xe's 90 / 10 are SCENARIOS
    # (General_Research rc-594): "enstatite dominates" names the phase, not
    # its share, and no modal measurement, volume-to-mass step or class scope
    # stands behind these numbers; their uncertainty is not quantified.
    "M":   _row(_METAL_IRON, {"enstatite": 0.70, "plagioclase": 0.20,
                              "olivine": 0.10}, _CARBON_PLAIN),
    "Xk":  _row(_METAL_IRON, {"enstatite": 0.70, "plagioclase": 0.20,
                              "olivine": 0.10}, _CARBON_PLAIN),
    "Xe":  _row(_METAL_ENSTATITE, {"enstatite": 0.90, "plagioclase": 0.10},
                _CARBON_PLAIN),
    # E's 95 / 3 / 2 is a SCENARIO: no source gives the conditional mass split.
    # Its comparator is the aubrites, whose whole rock is 75-98 vol% enstatite
    # with variable minor phases (Grady, Pratesi & Moggi Cecchi, Atlas of
    # Meteorites, ch. 11), by volume, not mass, and the aubrite-to-E mapping is
    # an analogy (General_Research rc-615).
    "E":   _row(_METAL_PLAIN, {"enstatite": 0.95, "plagioclase": 0.03,
                               "olivine": 0.02}, _CARBON_PLAIN),
    "P":   _row(_METAL_PLAIN, {"silicates": 1.0}, _CARBON_PRIMITIVE, _ICE_COMET),
    # ── primitive outer bodies ──────────────────────────────────────────────
    "D":   _row(_METAL_PLAIN, {"silicates": 1.0}, _CARBON_PRIMITIVE, _ICE_COMET),
    "Z":   _row(_METAL_PLAIN, {"silicates": 1.0}, _CARBON_PRIMITIVE, _ICE_COMET),
    # T's single "silicates" bucket is an intentional aggregate: nothing
    # T-matched gives mineral shares, and Kwon et al. 2022's CI-like spectra
    # are a surface comparison, not a modal one (General_Research rc-650).
    "T":   _row(_METAL_PLAIN, {"silicates": 1.0}, _CARBON_PRIMITIVE, _ICE_COMET),
    # ── the rest ────────────────────────────────────────────────────────────
    # A, R, O: SCENARIOS with no derivation, kept until a class-matched bulk
    # mass basis exists.  Each sits beside one spectral comparator, and none
    # of the three is a bulk mass split or a class value.
    #   A (rc-351): magnesian A-types ~70-90% olivine, ferroan ones consistent
    #     with olivine alone (Scott et al. 2015, Asteroids IV, p. 578).
    #   R (rc-348): 349 Dembowska's surface OPX:OL 45:55 +/- ~20% (Abell &
    #     Gaffey 2000, LPSC XXXI), against 33:67 here.
    #   O (rc-352): 3628 Boznemcova, assigned O, fits 55-75 wt% clinopyroxene,
    #     20-33 plagioclase, 0-20 olivine (Cloutis et al. 2006, MAPS 41, 1147,
    #     p. 1159), where the row holds olivine and orthopyroxene alone.
    "A":   _row(_METAL_PLAIN, {"olivine": 0.95, "orthopyroxene": 0.05}, _CARBON_PLAIN),
    "R":   _row(_METAL_PLAIN, {"olivine": 0.60, "orthopyroxene": 0.30,
                               "pyroxene": 0.05, "plagioclase": 0.05}, _CARBON_PLAIN),
    "O":   _row(_METAL_PLAIN, {"olivine": 0.50, "orthopyroxene": 0.50}, _CARBON_PLAIN),
    "K":   _row(_METAL_PLAIN, _SIL_CV, _CARBON_CC),
    # L and V are scenarios.  L: JWST spectra of five spinel-rich L-types
    # resemble oxidised CV3 Allende but give no silicate shares (de Kleer et
    # al. 2026) (rc-464).  V: 14 eucrites and 13 diogenites span
    # orthopyroxene 5-98% and plagioclase 0-61% (Li & Milliken 2015), and no
    # eucrite/diogenite mixture or volume-to-mass step is recorded (rc-467).
    "L":   _row(_METAL_PLAIN, {"olivine": 0.60, "pyroxene": 0.30,
                               "plagioclase": 0.10}, _CARBON_PLAIN),
    "V":   _row(_METAL_PLAIN, {"pyroxene": 0.45, "orthopyroxene": 0.15,
                               "plagioclase": 0.37, "olivine": 0.03}, _CARBON_PLAIN),
}

# SCENARIO ALLOWANCES, each an absolute body fraction with no class-matched
# modal derivation and an unquantified uncertainty (General_Research rc-563,
# rc-564, rc-565, rc-567, rc-569): A's chromite 0.01 and troilite 0.01; R's
# troilite 0.01 and chromite 0.005; O's troilite 0.02; Cgh's magnetite 0.05
# and troilite 0.02, where "CK: magnetite-rich" names the species and not the
# amount; and the magnetite 0.02 (Sk) and spinel 0.03 (Sl) added to the
# ordinary-chondrite vector, which Dunn et al. 2010's Table 5 modes (olivine,
# pyroxenes, plagioclase, troilite) do not give.  Also scenarios: M's and
# Xk's troilite 0.02, with no class- or analogue-matched amount (Zhang et al.
# 2023, A&A 671, A77, link M-types to enstatite chondrites and irons
# qualitatively; rc-571); and K's spinel 0.03 and L's 0.05, which no bulk
# source sets and no step maps from CAI spectra to body mass: de Kleer et
# al. 2026 find five L-types' JWST spectra need no CAI enhancement above
# CV3 while saying lab data cannot constrain CAI amounts, and CAIs are at
# most a few percent of a chondrite, spinel tens of percent of a CAI
# (rc-572).
#
# K's metal 0.08, magnetite 0.03 and sulfide 0.02 are one JOINT scenario
# (General_Research rc-1008): the CV/CO analogue names the phases, and no
# conversion from subtype modes to bulk mass is recorded.  Comparators, none
# a class value: one Allende sample, 0.2 wt% Fe-Ni metal, 0.3 magnetite and
# 11.1 pentlandite (Bland, Cressey & Menzies 2004, MAPS 39, 3, Table 1);
# oxidised CV3s, 0.2-1.1 vol% metal, 0.3-6.1 magnetite and 2.9-8.1
# sulfides (Howard et al. 2009, LPSC 40, 1235); low-type COs, 0.1-1.1 vol%
# kamacite, ~3-9.3 magnetite and ~0.2-4.4 sulfides (Bonato 2020, Glasgow
# thesis, Table 3.2).  Tanbakouei et al. (2021, MNRAS 507, 651, Figs. 8-9)
# compare CV and CK spectra with 221 Eos, 661 Cloelia and 742 Edisona and
# give no whole-body assay.
ACCESSORY_PHASES: Dict[str, Dict[str, float]] = {
    "B": _ACC_CI, "C": _ACC_CI, "Cb": _ACC_CI, "F": _ACC_CI,
    "Cg": _ACC_CM, "Ch": _ACC_CM, "G": _ACC_CM,
    "Cgh": {"magnetite": 0.05, "troilite": 0.02},          # CK: magnetite-rich
    "S": _ACC_OC, "Sq": _ACC_OC, "Q": _ACC_OC, "Sa": _ACC_OC, "Sr": _ACC_OC,
    "Sv": _ACC_OC,
    "Sk": {"troilite": 0.055, "chromite": 0.005, "magnetite": 0.02},
    "Sl": {"troilite": 0.055, "chromite": 0.005, "spinel": 0.03},
    "M":  {"troilite": 0.02},
    "Xk": {"troilite": 0.02},
    "Xe": {"troilite": 0.08},
    "E":  {"troilite": 0.01},
    "P": _ACC_TL, "D": _ACC_TL, "Z": _ACC_TL,
    # T's 8% troilite and 3% magnetite are scenario shares: T has no
    # meteorite analogue, Kwon et al. 2022's CI-like spectra give no wt%, and
    # the coarse T row's mineral list omits magnetite (General_Research
    # rc-480).
    "T":  {"troilite": 0.08, "magnetite": 0.03},            # the row names troilite
    "A":  {"chromite": 0.01, "troilite": 0.01},
    "R":  {"troilite": 0.01, "chromite": 0.005},
    "O":  {"troilite": 0.02},
    "K":  {"magnetite": 0.03, "spinel": 0.03, "troilite": 0.02},
    "L":  {"spinel": 0.05, "troilite": 0.02},
    "V":  {"chromite": 0.01, "ilmenite": 0.01, "troilite": 0.005},
}


# ─────────────────────────────────────────────────────────────────────────────
# X and Xc: the mixture of P, M and E, as every other field of those rows is
# ─────────────────────────────────────────────────────────────────────────────
def _mixture(row: str):
    """(shares by group, accessory) for X or Xc, mass-weighted over P, M, E."""
    counts = dict(zip(X_SPLIT_CLASSES, X_SPLIT_COUNTS[row]))
    mass = {c: n * TAXONOMY_COMPOSITION[c]["density_est_gcm3"] for c, n in counts.items()}
    total = sum(mass.values())
    mixed: Dict[str, float] = {}
    for c, m in mass.items():
        for phase, frac in phase_fractions(c).items():   # P, M, E are typed
            mixed[phase] = mixed.get(phase, 0.0) + m * frac / total
    shares: Dict[str, Dict[str, float]] = {}
    for group in GROUP_FIELDS:
        members = {p: f for p, f in mixed.items() if PHASE_GROUP[p] == group}
        s = sum(members.values())
        if s > 0:
            shares[group] = {p: f / s for p, f in members.items()}
    accessory = {p: f for p, f in mixed.items() if PHASE_GROUP[p] == ACCESSORY}
    return shares, accessory




# ─────────────────────────────────────────────────────────────────────────────
# What a build writes
# ─────────────────────────────────────────────────────────────────────────────
def _in_table_order(fracs: Dict[str, float]) -> Dict[str, float]:
    """Group order (metal, silicate, carbon, ice, accessory), then PHASE_GROUP's.

    A fixed order so `comp_phases` is byte-identical for one class on every
    build, whatever order the arithmetic produced its keys in.
    """
    order = list(PHASE_GROUP)
    groups = list(GROUP_FIELDS) + [ACCESSORY]
    return {p: fracs[p] for p in sorted(
        fracs, key=lambda p: (groups.index(PHASE_GROUP[p]), order.index(p)))}


def phase_fractions(cls: str) -> Optional[Dict[str, float]]:
    """Mass fraction of the body in each phase, or None for a class with none.

    The groups add back to the row's coarse fractions (to rounding), and the
    accessories fit inside the residual; tests/test_mineralogy.py holds both.
    Zero fractions are left out, so a key present is a phase present.
    """
    if cls not in PHASE_SHARES:
        return None
    entry = TAXONOMY_COMPOSITION[cls]
    out: Dict[str, float] = {}
    for group, field in GROUP_FIELDS.items():
        coarse = entry.get(field)
        if not coarse:
            continue
        for phase, share in PHASE_SHARES[cls][group].items():
            if share > 0:
                out[phase] = out.get(phase, 0.0) + coarse * share
    for phase, frac in ACCESSORY_PHASES.get(cls, {}).items():
        if frac > 0:
            out[phase] = out.get(phase, 0.0) + frac
    return _in_table_order(out)


def phases_json(cls: str) -> Optional[str]:
    """`phase_fractions` as the compact JSON a build writes to `comp_phases`.

    Floats are written by `repr`, so they read back as the same doubles.
    None (a missing value in the CSV) for a class with no phases: Unknown.
    """
    fracs = phase_fractions(cls)
    if fracs is None:
        return None
    return json.dumps(fracs, separators=(",", ":"))


# Derived last, because the mixture reads the typed rows through phase_fractions.
for _row_name in X_SPLIT_ROWS:
    PHASE_SHARES[_row_name], ACCESSORY_PHASES[_row_name] = _mixture(_row_name)
del _row_name


# ═════════════════════════════════════════════════════════════════════════════
# DATA CONTRACT 1.8.0: THE DETAILED PHASES  (`comp_phases_detailed`)
# ═════════════════════════════════════════════════════════════════════════════
# `comp_phases` stops at "nickel-iron" and "troilite", each standing for a
# family.  The detailed column resolves them, and adds the phosphates and the
# CAI oxides the residual was holding without a name:
#
#   the alloy       nickel-iron is kamacite (alpha, ~6.5 wt% Ni) and taenite
#                   (gamma, ~30%, taken with the plessite it grades into), and
#                   in slowly cooled chondrites tetrataenite (ordered FeNi,
#                   ~50%); irons add cohenite, (Fe,Ni)3C.  WHICH class holds
#                   WHICH mix is the point: siderophile metals ride with
#                   nickel, so a Ni-rich chondrite metal carries more platinum
#                   per kilogram than an iron meteorite's, which one
#                   "nickel-iron" for every class could not say.
#   the sulfides    "troilite" is FeS in the ordinary chondrites and the irons,
#                   and stays so there.  In the hydrated and primitive classes
#                   the sulfide is pyrrhotite with pentlandite, the nickel
#                   sulfide; in the enstatite classes it is troilite with the
#                   reduced sulfides niningerite, oldhamite and daubreelite.
#   the phosphates  merrillite and chlorapatite, ~0.6 wt% of an ordinary
#                   chondrite, carved out of the residual.
#   CAI oxides      perovskite and hibonite beside the spinel K and L carry.
#
# TWO TABLES, THE SAME CONTRACT AS 1.7.0'S, ONE LEVEL DOWN:
#
#   `PHASE_DETAIL`         per class, a phase of `comp_phases` divided into
#                          finer phases as SHARES that sum to one.  A phase
#                          with no entry passes through unchanged.  So the
#                          detailed phases of a `comp_phases` entry add back to
#                          it, every group adds back to its coarse fraction,
#                          and nothing in `comp_phases` moves.
#   `DETAIL_ACCESSORIES`   phases new to the residual, as absolute fractions of
#                          the body, which must fit inside what the four coarse
#                          fractions and `ACCESSORY_PHASES` leave.
#
# WHERE A NUMBER HAS A SOURCE (fractions are rounded; shares of the parent):
#
#   ordinary chondrite    metal: Fe-Ni-Co metal falls from 17.8 (H) to 8.33
#     (S complex, Q)      (L) to 3.56 wt% (LL) while bulk Ni barely moves
#                         (Jarosewich 1990, Meteoritics 25, 323): the iron
#                         oxidises into the silicate and the nickel stays, so
#                         Ni in the metal climbs from roughly 9 to 14 to 25+
#                         wt%, and LL metal is mostly taenite.  S-types lean
#                         LL (Itokawa), so kamacite 0.55, taenite 0.38,
#                         tetrataenite 0.07, which is ~18.5 wt% Ni at the
#                         consumer's alloy compositions, the L/LL middle.
#                         Phosphates: merrillite ~0.4 and chlorapatite ~0.2
#                         wt% (Jones et al. 2014, GCA 132, 120, LL chondrites).
#   iron meteorite        M, Xk: kamacite 0.88, taenite 0.11, cohenite 0.01 of
#                         the Fe-Ni: a Widmanstatten octahedrite whose bulk Ni
#                         (~9%) the lever rule between 6.5 and 30 wt% returns.
#   CI / CM / Tagish Lake the sulfide is pyrrhotite with lesser pentlandite
#                         (King et al. 2015; Howard et al. 2015); CK (Cgh) and
#                         the oxidised CV (K) are pentlandite-rich.  For CI,
#                         Harrison et al. (2025, MAPS 60, 506, p. 510) find
#                         Orgueil's and Ivuna's Fe sulfide (0.3-0.4 area%)
#                         predominantly pyrrhotite, pentlandite rare (<10 um
#                         blebs), with rare cubanite, and give no ratio: the
#                         CI 70 / 30 below is an estimate (General_Research
#                         rc-418).
#   enstatite chondrite   Xe (EH): troilite ~5, niningerite ~2, oldhamite ~0.7
#                         and daubreelite ~0.3 wt% of the body, within the 8%
#                         of sulfide the row already carries (Keil 1968, JGR
#                         73, 6945).  Aubrite (E): oldhamite and a little
#                         daubreelite beside troilite (Keil 2010, Chemie der
#                         Erde 70, 295).
#   CV / CO               K, L: perovskite and hibonite are CAI minerals; L,
#                         which needs the most CAI of any spectrum (Sunshine et
#                         al. 2008), carries the most.
#
#   enstatite / HED       E, Xe, V: the metal is KAMACITE alone.  Enstatite
#                         chondrite and aubrite metal is low-Ni kamacite (Keil
#                         1968; Keil 2010), and eucrite metal is nearly
#                         Ni-free (Mittlefehldt 2015), which kamacite's ~6.5%
#                         still overstates.
#
# WHAT HAS NO SOURCE: every sulfide split as a number (the sources name the
# species, not a ratio this table could quote); the CAI oxide fractions; and
# the metal of every class not named above -- the C complex, P, D, Z, T, A,
# R, O, K and L.
#
# K joined that list in 1.9.0 (General_Research rc-172).  1.8.0 gave it
# taenite 0.60 / kamacite 0.40 as an oxidised CV's metal, with no source for
# the ratio: at the nominal 6.5 / 30 wt% that is ~20.6 wt% Ni, 2.3x what
# "nickel-iron" meant, and the neutral taenite share, (9.0 - 6.5) / (30 - 6.5)
# = 0.106, is a sixth of it.  Howard et al. (2010, GCA 74, 5084; abstract,
# as General_Research read it) give CV3 metal ABUNDANCE (2-2.2 vol% reduced,
# 0.2-1.1 oxidised), not its Ni.
#
# WARNING:  NO SOURCE MEANS NO CHANGE, AND 1.8.0 GOT THAT WRONG.  It gave those
# classes pure kamacite, at ~6.5 wt% Ni, where the coarse column's
# "nickel-iron" had always meant an iron meteorite's ~9%: a consumer valuing
# nickel then read them 6-12% poorer for a choice nothing supports.  Since
# 1.8.1 they take `_ALLOY_OCTAHEDRITE`, kamacite and taenite in an
# octahedrite's proportions, which IS the alloy the coarse column assumed.
# A refinement may only move a number where a source moves it.
#
# The composition of each alloy belongs to whoever prices it; this table says
# only how much of each a class holds.
#
# WARNING:  `_ALLOY_OCTAHEDRITE` IS A GENERIC FALLBACK, NOT A CLASS MEASUREMENT
# (General_Research rc-699).  B, C, Cb, F, Cg, Ch, G, Cgh, P, D, Z, T, A, R, O,
# K and L all take it because no source gives their metal's kamacite /
# taenite split; it keeps each class's coarse nickel-iron fraction and only
# names the alloy the coarse column assumed.  What the choice is worth, at
# spacevalue 0.8.6 with quotes metals-2026-10-26, as the contained element
# value of 1 kg of the alloy (yields times element prices; no recovery):
# all kamacite (the 1.8.0 choice) $4.59, the 0.89 / 0.11 fallback $5.15, a
# taenite share of 0.45 (the ordinary-chondrite mix's non-kamacite part)
# $6.89, so -11% to +34% on the metal delivered to Earth.  At cislunar every
# alloy phase carries one structural price ($4,835/kg), and the split moves
# nothing.  On a body only the alloy's share of the value moves, in
# proportion to the class's metal fraction (1% of B, 5% of A); the
# General_Research record of rc-699 holds the computation.

_ALLOY_KAMACITE    = {"kamacite": 1.0}
_ALLOY_OCTAHEDRITE = {"kamacite": 0.89, "taenite": 0.11}     # ~9 wt% Ni: no change
_ALLOY_OC       = {"kamacite": 0.55, "taenite": 0.38, "tetrataenite": 0.07}
_ALLOY_IRON     = {"kamacite": 0.88, "taenite": 0.11, "cohenite": 0.01}

# _SULFIDE_CI's 0.30 pentlandite is the shared fallback for B, C, Cb and F.
# Returned grains put Bennu's lower (General_Research rc-1094): one Bennu
# aggregate shows ~0.3% pentlandite against 15.6% Fe,Ni-sulfide by SEM-EDS
# count (Lauretta et al. 2024, MAPS 59, 2453), ten aggregates carry it in
# trace amounts, at 30.9-35.4 wt% Ni against < 1.48 in pyrrhotite (Righter
# 2026, MAPS 61, 1905), and in CI-like Ryugu pyrrhotite predominates, with
# pentlandite inclusions in about a third of its grains (Harrison et al.
# 2025, MAPS 60, 506).  Counts of occurrence, not a modal mass split; a
# Bennu-specific lower-pentlandite case is not modelled.
_SULFIDE_CI = {"pyrrhotite": 0.70, "pentlandite": 0.30}      # estimate: no source gives a ratio
# _SULFIDE_CM is kept as an explicit assumption until like-for-like mass-mode
# evidence supports a change.  Comparator (General_Research rc-380): unheated
# ALH 83100, a CM2.1, has pyrrhotite 0.9 and pentlandite 1.2 vol% (Lindgren et
# al. 2020, GCA 289, 69, Table 2, p. 74), 43 / 57 by volume -- one highly
# altered meteorite, by volume, so not a class mass split.
_SULFIDE_CM = {"pyrrhotite": 0.65, "pentlandite": 0.35}      # also Tagish Lake
# _SULFIDE_NI is a scenario.  CV3 modes give total sulfide only, reduced
# 2.4-5.1 and oxidised 2.9-8.1 vol%, and use its Ni content to sort the
# subgroups (Howard et al. 2009, LPSC 40, 1235): no pyrrhotite-to-
# pentlandite ratio (General_Research rc-460).
_SULFIDE_NI = {"pentlandite": 0.50, "pyrrhotite": 0.50}      # CK, oxidised CV
# _SULFIDE_EH is a SCENARIO: with Xe's 0.08 sulfide it puts troilite 5,
# niningerite 2, oldhamite 0.7 and daubreelite 0.3 wt% in the body.  The
# EH3/4 ranges Lodders compiles (1996, Proc. NIPR Symp. Antarct. Meteorites
# 9, 127, Table 1, p. 128, after Keil 1968 and others) are troilite 5.8-13,
# niningerite 0.2-11.2, oldhamite < 0.1-2 and daubreelite 0-0.2 wt%: troilite
# sits below its range and daubreelite above.  Ranges, not a mean, so no
# replacement vector (General_Research rc-537).
_SULFIDE_EH = {"troilite": 0.625, "niningerite": 0.25, "oldhamite": 0.0875,
               "daubreelite": 0.0375}
# _SULFIDE_AUBRITE is a SCENARIO, by analogy, with no alabandite.  Sixteen
# aubrites' modal sulfides (Wilbur et al. 2022, MAPS 57, 1387, Table 2, vol%,
# +/- 2.3-7.2) total 0.1 to 61 vol% and include alabandite beside troilite,
# daubreelite and oldhamite: Bishopville A troilite 0.6 and oldhamite 1.9;
# Norton County 983 troilite 3.7, alabandite 5.6, daubreelite 0.5 and
# oldhamite 51.  Single-sample volume modes do not set a class mass split
# (General_Research rc-420).
_SULFIDE_AUBRITE = {"troilite": 0.60, "oldhamite": 0.30, "daubreelite": 0.10}

# A SCENARIO vector: one LL-derived split carried to every S-complex subtype
# and Q, in body-mass units.  Jones, McCubbin & Guan 2016 (Am. Mineral. 101,
# pp. 2460-2461) put type 4-6 H/L/LL phosphates mostly at 0.4-0.5 VOL%, with
# apatite/merrillite ratios varying by group (H 0.4-1.5, L 0.25-1.0, LL
# 0.1-0.5) and lower totals in type 4; no class-matched mass fraction or
# volume-to-mass step is recorded (General_Research rc-568).
_PHOSPHATE_OC = {"merrillite": 0.004, "chlorapatite": 0.002}


def _detail(alloy, sulfide=None):
    """One PHASE_DETAIL row: how nickel-iron divides, and troilite if it does."""
    out = {"nickel-iron": alloy}
    if sulfide is not None:
        out["troilite"] = sulfide
    return out


PHASE_DETAIL: Dict[str, Dict[str, Dict[str, float]]] = {
    # ── C complex ───────────────────────────────────────────────────────────
    "B":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CI),
    "C":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CI),
    "Cb":  _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CI),
    "F":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CI),
    "Cg":  _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    "Ch":  _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    "G":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    "Cgh": _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_NI),
    # ── S complex and Q: ordinary chondrite, whose sulfide IS troilite ──────
    "S":   _detail(_ALLOY_OC), "Sq": _detail(_ALLOY_OC), "Q":  _detail(_ALLOY_OC),
    "Sa":  _detail(_ALLOY_OC), "Sr": _detail(_ALLOY_OC), "Sv": _detail(_ALLOY_OC),
    "Sk":  _detail(_ALLOY_OC), "Sl": _detail(_ALLOY_OC),
    # ── X complex members (X and Xc are derived below) ──────────────────────
    "M":   _detail(_ALLOY_IRON),
    "Xk":  _detail(_ALLOY_IRON),
    # Xe's metal is kamacite alone, the generic default.  An EH3 two- or
    # three-phase option is not modelled (General_Research rc-1046, rc-1047):
    # ten EH3s average kamacite 9.3, perryite 0.8 and schreibersite 0.6 vol%
    # (Weisberg et al. 1995, LPSC XXVI, 1481, Table 1); neither perryite nor a
    # matched phase grade is in the consumer's vocabulary yet.
    "Xe":  _detail(_ALLOY_KAMACITE, _SULFIDE_EH),
    "E":   _detail(_ALLOY_KAMACITE, _SULFIDE_AUBRITE),
    "P":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    # ── primitive outer bodies ──────────────────────────────────────────────
    "D":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    "Z":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_CM),
    "T":   _detail(_ALLOY_OCTAHEDRITE),
    # ── the rest ────────────────────────────────────────────────────────────
    "A":   _detail(_ALLOY_OCTAHEDRITE),
    "R":   _detail(_ALLOY_OCTAHEDRITE),
    "O":   _detail(_ALLOY_OCTAHEDRITE),
    "K":   _detail(_ALLOY_OCTAHEDRITE, _SULFIDE_NI),
    "L":   _detail(_ALLOY_OCTAHEDRITE),
    "V":   _detail(_ALLOY_KAMACITE),
}

DETAIL_ACCESSORIES: Dict[str, Dict[str, float]] = {
    "S": _PHOSPHATE_OC, "Sq": _PHOSPHATE_OC, "Q": _PHOSPHATE_OC,
    "Sa": _PHOSPHATE_OC, "Sr": _PHOSPHATE_OC, "Sv": _PHOSPHATE_OC,
    "Sk": _PHOSPHATE_OC, "Sl": _PHOSPHATE_OC,
    "K":  {"perovskite": 0.002, "hibonite": 0.003},
    "L":  {"perovskite": 0.003, "hibonite": 0.005},
}


def _detail_mixture(row: str):
    """(PHASE_DETAIL, DETAIL_ACCESSORIES) for X or Xc, over P, M and E.

    A parent phase's split is the mixture of the members' splits of it,
    weighted by how much of that parent each member brings, so X's nickel-iron
    divides as M's, P's and E's metal would in those proportions.  Its new
    accessories are the members', by mass, as `_mixture` weights them.
    """
    counts = dict(zip(X_SPLIT_CLASSES, X_SPLIT_COUNTS[row]))
    mass = {c: n * TAXONOMY_COMPOSITION[c]["density_est_gcm3"] for c, n in counts.items()}
    total = sum(mass.values())
    num: Dict[str, Dict[str, float]] = {}
    den: Dict[str, float] = {}
    extra: Dict[str, float] = {}
    for c, m in mass.items():
        split = PHASE_DETAIL.get(c, {})
        for phase, frac in phase_fractions(c).items():   # P, M, E are typed
            w = m * frac
            den[phase] = den.get(phase, 0.0) + w
            into = num.setdefault(phase, {})
            for finer, share in split.get(phase, {phase: 1.0}).items():
                into[finer] = into.get(finer, 0.0) + w * share
        for phase, frac in DETAIL_ACCESSORIES.get(c, {}).items():
            extra[phase] = extra.get(phase, 0.0) + m * frac / total
    detail = {p: {q: v / den[p] for q, v in num[p].items()}
              for p in num if den[p] > 0 and set(num[p]) != {p}}
    return detail, extra


def detailed_fractions(cls: str) -> Optional[Dict[str, float]]:
    """`phase_fractions` with each family resolved, plus the new accessories.

    None for a class with no phases.  A phase of `comp_phases` with no
    `PHASE_DETAIL` entry passes through, so every entry of the coarser column
    is the sum of its detailed phases; tests/test_mineralogy.py holds it.
    """
    fracs = phase_fractions(cls)
    if fracs is None:
        return None
    split = PHASE_DETAIL.get(cls, {})
    out: Dict[str, float] = {}
    for phase, frac in fracs.items():
        for finer, share in split.get(phase, {phase: 1.0}).items():
            if share > 0:
                out[finer] = out.get(finer, 0.0) + frac * share
    for phase, frac in DETAIL_ACCESSORIES.get(cls, {}).items():
        if frac > 0:
            out[phase] = out.get(phase, 0.0) + frac
    return _in_table_order(out)


def phases_detailed_json(cls: str) -> Optional[str]:
    """`detailed_fractions` as the JSON a build writes to `comp_phases_detailed`."""
    fracs = detailed_fractions(cls)
    if fracs is None:
        return None
    return json.dumps(fracs, separators=(",", ":"))


# After the 1.7.0 derivation above, because the mixture reads phase_fractions.
for _row_name in X_SPLIT_ROWS:
    PHASE_DETAIL[_row_name], DETAIL_ACCESSORIES[_row_name] = _detail_mixture(_row_name)
del _row_name
