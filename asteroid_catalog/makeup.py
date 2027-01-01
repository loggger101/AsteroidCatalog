# -*- coding: utf-8 -*-
"""What a class is made of, ALL of it: every mineral, adding up to the whole body.

`comp_phases` and `comp_phases_detailed` divide the four coarse fractions and
leave the rest unnamed: 30% of a C-type, 40% of a Ch and 11% of an S are in no
mineral, so a consumer can only call them "other".  This module names them.
`comp_makeup` is one mass fraction per mineral, adding to 1, and
`element_fractions` works out the chemical elements from the minerals' formulas.

WHAT THE REST TURNS OUT TO BE.  Ordinary rock.  A C-type's four fractions and
its accessories hold 35% dry silicate and 15% bound water where the CI
chondrites are 81-84% clay by volume, water included: the missing 30% is clay.
An S-type's hold 75% silicate where the L and LL chondrites are 86%: the missing
11% is more of the same olivine, pyroxene and feldspar.

THE RULE, one line a class:

  1. metal and ice are the coarse row's own fractions, unchanged, and the metal
     divides as `comp_phases_detailed` has it.  They are the owner's decisions
     and this module does not reopen them.  Carbon is the row's too where the
     row was set from a measurement (CI, Tagish Lake, Bennu, Ryugu); elsewhere
     it is a placeholder up to ten times too high, and `CARBON` replaces it.
  2. what they leave is MINERAL, and divides as a measured analogue's mineral
     modes do (`ANALOGUE`).  A mode printed by volume is turned into mass with
     the densities in `MINERALS`; a mode printed by weight is taken as it is.
  3. a clay's mode is measured with its water in it.  The row's `ice` is that
     same water, so for the hydrated classes it is taken out of the clay's
     share, and the clay is listed dry.
  4. olivine, the pyroxenes, feldspar and the clays are solid solutions, so each
     is listed as its end members: "olivine (Mg)" and "olivine (Fe)".  They are
     one crystal, and nothing separates them; a consumer adds them back up.
     `IRON_SHARE` is how much of each is the iron end.

WHERE A NUMBER HAS A SOURCE

  CI   B C Cb F      King, Schofield, Howard & Russell 2015 (GCA 165, 148),
                     Table 1, Orgueil mean, vol%: clay 83.0, olivine 1.0,
                     magnetite 6.7, sulfide 5.7, carbonate 3.3.  Ryugu, a C-type
                     itself, agrees: clay 86-88, magnetite 5.3-5.7, sulfide
                     2.5-4.2, dolomite 1.6 vol% (Ito et al. 2022, Nat. Astron.;
                     Nakamura et al. 2022, Science), with no ferrihydrite or
                     sulfate, which in Orgueil are weathering on Earth and are
                     left out here.  The clay's iron share is set so that the
                     class's iron is Orgueil's 18.5 wt% (Lodders 2010, Table 2).
  CM   Cg Ch G Cgh   Murchison by XRD, vol%: clay 72.5, olivine + orthopyroxene
                     23.4, sulfide 1.8, calcite 1.2, magnetite 1.1 (Howard et
                     al. 2011, in Lee & Lindgren 2016, Table 4).  Mg-serpentine
                     25-33 against Fe-cronstedtite 43-50 vol% (Howard et al.
                     2009, abstract).  Cgh is here rather than with CK, whose
                     silicates `PHASE_SHARES` gives it: Vernazza et al. (2016)
                     match 70 Ch and Cgh asteroids with CM spectra.
  L/LL S* Q          Dunn et al. 2010 (MAPS 45, 123), Table 5, wt%, the mean of
                     the L4-6 and LL4-6 rows: olivine 46.5, low-Ca pyroxene
                     22.1, high-Ca pyroxene 7.8, feldspar 9.6, troilite 5.3.
                     Chromite 0.5 and phosphate 0.6 as in the coarser columns.
                     The Sa, Sr and Sv leans are those of `PHASE_SHARES`.
  CV   K L           Howard et al. 2010 (GCA 74, 5084), abstract, reduced CV3,
                     vol%: olivine 83-85, enstatite 6.5-8.1, anorthite 1.1-1.2,
                     magnetite 1.4-1.8, sulfide 2.4-5.1.
  EH   Xe            the sulfides of `comp_phases_detailed`, inside or beside
                     Lodders's ranges (1996, Table 1); the silicate shares are
                     an ESTIMATE that returns EH's magnesium and silicon.
  O                  3628 Boznemcova: 55-75 wt% clinopyroxene, 20-33 feldspar,
                     0-20 olivine (Cloutis et al. 2006, p. 1159), the middle.
  A                  magnesian olivine, Fo85-93 (Reddy et al., Asteroids IV).
  V                  the silicate shares of `PHASE_SHARES`; pyroxene Fs23-56
                     (Reddy et al.); 2% silica is an ESTIMATE.

  carbon             Marty, Alexander & Raymond 2013 (Rev. Mineral. Geochem.
                     75, 149; arXiv 1211.2814), Table 4, bulk wt%: CM 1.2-3.1,
                     CV 0.27-1.1, ordinary 0.01-0.59, enstatite 0.29-0.7, the
                     middle of each but the ordinary: "little or no carbon
                     remains by the type 3-4 transition", and the S-types'
                     analogues are types 4 to 6, so 0.2 there, the top of what
                     most of their matrices hold (0.03-0.2 wt%).  CV's middle is
                     what Smith et al. (2004, p. 2028) give as its mean, 0.77
                     (General_Research rc-350).

WHAT HAS NONE, and is a scenario: the carbon of the melted classes (A, V, O),
given as 0.1%; the aluminium end of CM's serpentine, set to its aluminium; the olivine-to-pyroxene split of CM; every
carbonate split; the anhydrous silicates of D, Z and P (Spitzer spectra of the
Trojans show fine forsterite, enstatite and amorphous silicate, Martin & Emery
2023, with no amounts); all of T; the silicates of M, Xk, E and R; the CAI
minerals of K and L.  The iron shares not named above are typical of the
analogue.  A class is a colour, not an assay: the figure for one body can be
far from its class's.

HOW IT IS CHECKED.  The elements are not an input.  They come out of the
formulas, and `MEASURED` holds what a laboratory found in the analogue:
tests/test_makeup.py keeps each within the stated distance.

X and Xc are the mass-weighted mixture of P, M and E, as everywhere else.
"""

import json
import re
from typing import Dict, List, Optional, Tuple

from .mineralogy import detailed_fractions
from .taxonomy import TAXONOMY_COMPOSITION, X_SPLIT_CLASSES, X_SPLIT_COUNTS, X_SPLIT_ROWS

ATOMIC_MASS: Dict[str, float] = {
    "H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "Na": 22.990, "Mg": 24.305,
    "Al": 26.982, "Si": 28.085, "P": 30.974, "S": 32.06, "Cl": 35.45, "K": 39.098,
    "Ca": 40.078, "Ti": 47.867, "Cr": 51.996, "Mn": 54.938, "Fe": 55.845,
    "Co": 58.933, "Ni": 58.693,
}

ELEMENT_NAME: Dict[str, str] = {
    "H": "hydrogen", "C": "carbon", "N": "nitrogen", "O": "oxygen", "Na": "sodium",
    "Mg": "magnesium", "Al": "aluminium", "Si": "silicon", "P": "phosphorus",
    "S": "sulfur", "Cl": "chlorine", "K": "potassium", "Ca": "calcium", "Ti": "titanium",
    "Cr": "chromium", "Mn": "manganese", "Fe": "iron", "Co": "cobalt", "Ni": "nickel",
}

# Every mineral a class may hold: (kind, formula, g/cm3).  A clay's formula is
# DRY, its water being a row of its own.  The three alloys have no formula: they
# are the nickel each saturates at, `ALLOY`.
MINERALS: Dict[str, Tuple[str, str, float]] = {
    "kamacite":                 ("metal", "", 7.90),
    "taenite":                  ("metal", "", 8.00),
    "tetrataenite":             ("metal", "", 8.25),
    "cohenite":                 ("metal", "Fe2.91Ni0.09C", 7.40),
    "schreibersite":            ("metal", "Fe2Ni1P", 7.40),
    "olivine (Mg)":             ("rock", "Mg2SiO4", 3.27),
    "olivine (Fe)":             ("rock", "Fe2SiO4", 4.39),
    "orthopyroxene (Mg)":       ("rock", "MgSiO3", 3.20),
    "orthopyroxene (Fe)":       ("rock", "FeSiO3", 3.96),
    "enstatite":                ("rock", "MgSiO3", 3.20),
    "pyroxene (Ca-Mg)":         ("rock", "CaMgSi2O6", 3.28),
    "pyroxene (Ca-Fe)":         ("rock", "CaFeSi2O6", 3.56),
    "plagioclase (Ca)":         ("rock", "CaAl2Si2O8", 2.76),
    "plagioclase (Na)":         ("rock", "NaAlSi3O8", 2.62),
    "plagioclase (K)":          ("rock", "KAlSi3O8", 2.56),
    "silica":                   ("rock", "SiO2", 2.30),
    "amorphous silicate (Mg)":  ("rock", "MgSiO3", 2.80),
    "amorphous silicate (Fe)":  ("rock", "FeSiO3", 3.40),
    # Mg3Si2O5(OH)4, cronstedtite Fe4SiO5(OH)4 and amesite Mg2Al2SiO5(OH)4, less
    # two waters each;
    # Na0.33(Mg,Fe)3Al0.33Si3.67O10(OH)2, less one
    "serpentine (Mg)":          ("clay", "Mg3Si2O7", 2.55),
    "serpentine (Fe)":          ("clay", "Fe4SiO7", 3.40),
    "serpentine (Al)":          ("clay", "Mg2Al2SiO7", 2.80),
    "saponite (Mg)":            ("clay", "Na0.33Mg3Al0.33Si3.67O11", 2.30),
    "saponite (Fe)":            ("clay", "Na0.33Fe3Al0.33Si3.67O11", 2.80),
    "carbon":                   ("carbon", "C", 2.10),
    # soluble organic matter of Murchison (Schmitt-Kopplin et al. 2010, PNAS)
    "organics":                 ("carbon", "C100H155O20N3S3", 1.20),
    "water":                    ("ice", "H2O", 1.00),
    "carbon dioxide":           ("ice", "CO2", 1.56),
    "ammonia":                  ("ice", "NH3", 0.82),
    "troilite":                 ("sulfide", "FeS", 4.61),
    "pyrrhotite":               ("sulfide", "Fe7S8", 4.61),
    "pentlandite":              ("sulfide", "Fe4.5Ni4.5S8", 4.80),
    "niningerite":              ("sulfide", "Mg0.65Fe0.27Mn0.08S", 3.50),
    "oldhamite":                ("sulfide", "CaS", 2.58),
    "daubreelite":              ("sulfide", "FeCr2S4", 3.81),
    "magnetite":                ("oxide", "Fe3O4", 5.17),
    "chromite":                 ("oxide", "FeCr2O4", 4.79),
    "ilmenite":                 ("oxide", "FeTiO3", 4.72),
    "perovskite":               ("oxide", "CaTiO3", 4.00),
    "spinel":                   ("oxide", "MgAl2O4", 3.64),
    "hibonite":                 ("oxide", "CaAl12O19", 3.84),
    "calcite":                  ("carbonate", "CaCO3", 2.71),
    "dolomite":                 ("carbonate", "CaMgC2O6", 2.86),
    "magnesite":                ("carbonate", "MgCO3", 3.00),
    "siderite":                 ("carbonate", "FeCO3", 3.96),
    "merrillite":               ("phosphate", "Ca9NaMgP7O28", 3.10),
    "chlorapatite":             ("phosphate", "Ca5P3O12Cl", 3.17),
}

# Mass fraction of nickel and cobalt; the rest is iron.  The nickel is what the
# consumer's alloys hold (spacevalue's `_KAMACITE_NI` and its two neighbours).
ALLOY: Dict[str, Tuple[float, float]] = {
    "kamacite": (0.065, 0.005), "taenite": (0.30, 0.002), "tetrataenite": (0.50, 0.002)}

CLAY = "clay"
_ATOM = re.compile(r"([A-Z][a-z]?)([0-9.]*)")


def mineral_elements(mineral: str) -> Dict[str, float]:
    """Mass fraction of each chemical element in one mineral, adding to 1."""
    if mineral in ALLOY:
        nickel, cobalt = ALLOY[mineral]
        return {"Fe": 1.0 - nickel - cobalt, "Ni": nickel, "Co": cobalt}
    mass: Dict[str, float] = {}
    for symbol, count in _ATOM.findall(MINERALS[mineral][1]):
        mass[symbol] = mass.get(symbol, 0.0) + ATOMIC_MASS[symbol] * float(count or 1)
    total = sum(mass.values())
    return {symbol: m / total for symbol, m in mass.items()}


def _by_volume(modes: Dict[str, float], density: Dict[str, float]) -> Dict[str, float]:
    """Volume modes as mass shares."""
    mass = {name: v * density[name] for name, v in modes.items()}
    total = sum(mass.values())
    return {name: m / total for name, m in mass.items()}


# A clay's own density with its water in it, which is how a mode sees it: the
# consumer's 2.60 for CI's magnesian clay, and 2.80 for CM's, half cronstedtite.
_CI = _by_volume({CLAY: 83.0, "olivine": 1.0, "magnetite": 6.7, "sulfide": 5.7,
                  "carbonate": 3.3},
                 {CLAY: 2.60, "olivine": 3.32, "magnetite": 5.17, "sulfide": 4.61,
                  "carbonate": 2.86})
_CM = _by_volume({CLAY: 72.5, "olivine": 15.6, "orthopyroxene": 7.8, "sulfide": 1.8,
                  "calcite": 1.2, "magnetite": 1.1},
                 {CLAY: 2.80, "olivine": 3.32, "orthopyroxene": 3.30, "sulfide": 4.61,
                  "calcite": 2.71, "magnetite": 5.17})


def _with(modes: Dict[str, float], **small: float) -> Dict[str, float]:
    """`modes` with a mineral no bulk mode reports, at its share of the mineral part."""
    extra = {name.replace("_", " "): f for name, f in small.items()}
    keep = 1.0 - sum(extra.values())
    out = {name: f * keep for name, f in modes.items()}
    out.update(extra)
    return out


# CI phosphorus is 0.097 wt% and chromium 0.265 (Lodders 2010): this much
# apatite and chromite holds them.
_CI = _with(_CI, chlorapatite=0.005, chromite=0.005)
_CM = _with(_CM, chlorapatite=0.005, chromite=0.006)


def _ordinary(olivine, orthopyroxene, pyroxene, plagioclase, **more):
    """An ordinary chondrite: 86.1 parts silicate, split as given, and the rest."""
    out = {"olivine": 0.861 * olivine, "orthopyroxene": 0.861 * orthopyroxene,
           "pyroxene": 0.861 * pyroxene, "plagioclase": 0.861 * plagioclase,
           "troilite": 0.053, "chromite": 0.005, "merrillite": 0.004,
           "chlorapatite": 0.002}
    out.update(more)
    return out


_L_LL = _ordinary(0.541, 0.257, 0.091, 0.111)      # Dunn's 46.5 / 22.1 / 7.8 / 9.6
_ANHYDROUS = {"amorphous silicate": 0.44, "olivine": 0.24, "orthopyroxene": 0.16,
              "magnetite": 0.07, "sulfide": 0.05, "carbonate": 0.04}

# What the mineral part of each class divides as: shares, put to a sum of 1 when
# read.  "sulfide" and "carbonate" are divided by `SPLIT`, and each solid
# solution by `IRON_SHARE`.
ANALOGUE: Dict[str, Dict[str, float]] = {
    "B": _CI, "C": _CI, "Cb": _CI, "F": _CI,
    "Cg": _CM, "Ch": _CM, "G": _CM, "Cgh": _CM,
    "S": _L_LL, "Sq": _L_LL, "Q": _L_LL,
    "Sk": dict(_L_LL, magnetite=0.02), "Sl": dict(_L_LL, spinel=0.03),
    "Sa": _ordinary(0.75, 0.12, 0.03, 0.10), "Sr": _ordinary(0.45, 0.35, 0.08, 0.12),
    "Sv": _ordinary(0.30, 0.30, 0.20, 0.20),
    "K": {"olivine": 0.78, "orthopyroxene": 0.06, "pyroxene": 0.05, "plagioclase": 0.02,
          "spinel": 0.03, "hibonite": 0.003, "perovskite": 0.002, "magnetite": 0.016,
          "sulfide": 0.04},
    "L": {"olivine": 0.74, "orthopyroxene": 0.05, "pyroxene": 0.08, "plagioclase": 0.04,
          "spinel": 0.05, "hibonite": 0.005, "perovskite": 0.003, "sulfide": 0.02},
    "M":  {"enstatite": 0.69, "plagioclase": 0.19, "olivine": 0.08, "troilite": 0.04},
    "Xk": {"enstatite": 0.69, "plagioclase": 0.19, "olivine": 0.08, "troilite": 0.04},
    "Xe": {"enstatite": 0.685, "plagioclase": 0.115, "silica": 0.075, "olivine": 0.005,
           "troilite": 0.08, "niningerite": 0.027, "oldhamite": 0.009,
           "daubreelite": 0.004},
    "E":  {"enstatite": 0.90, "plagioclase": 0.03, "olivine": 0.03, "pyroxene": 0.03,
           "troilite": 0.006, "oldhamite": 0.003, "daubreelite": 0.001},
    "P": _ANHYDROUS, "D": _ANHYDROUS, "Z": _ANHYDROUS,
    "T": {"amorphous silicate": 0.34, "olivine": 0.29, "orthopyroxene": 0.23,
          "troilite": 0.10, "magnetite": 0.04},
    "A": {"olivine": 0.93, "orthopyroxene": 0.05, "chromite": 0.01, "troilite": 0.01},
    "R": {"olivine": 0.59, "orthopyroxene": 0.295, "pyroxene": 0.05, "plagioclase": 0.05,
          "troilite": 0.01, "chromite": 0.005},
    "O": {"pyroxene": 0.64, "plagioclase": 0.26, "olivine": 0.08, "troilite": 0.02},
    "V": {"orthopyroxene": 0.485, "pyroxene": 0.115, "plagioclase": 0.355,
          "silica": 0.02, "chromite": 0.01, "ilmenite": 0.01, "troilite": 0.005},
}

# A family divided into its minerals, by analogue.  Every figure an estimate:
# the sources name the species (pyrrhotite with lesser pentlandite; dolomite
# with minor breunnerite and calcite) and give no ratio.
_CI_LIKE = {"sulfide": {"pyrrhotite": 0.70, "pentlandite": 0.30},
            "carbonate": {"dolomite": 0.75, "magnesite": 0.15, "siderite": 0.05,
                          "calcite": 0.05},
            CLAY: {"serpentine": 0.50, "saponite": 0.50}}
SPLIT: Dict[str, Dict[str, Dict[str, float]]] = {
    "B": _CI_LIKE, "C": _CI_LIKE, "Cb": _CI_LIKE, "F": _CI_LIKE,
    # Tagish Lake, the primitive classes' analogue: siderite-rich carbonate
    "P": dict(_CI_LIKE, carbonate={"siderite": 0.60, "dolomite": 0.25, "calcite": 0.15}),
    "K": {"sulfide": {"pentlandite": 0.50, "pyrrhotite": 0.50}},
    "L": {"sulfide": {"pentlandite": 0.50, "pyrrhotite": 0.50}},
}
for _row_name in ("Cg", "Ch", "G", "Cgh"):
    SPLIT[_row_name] = {"sulfide": {"pyrrhotite": 0.65, "pentlandite": 0.35},
                        CLAY: {"serpentine": 0.92, "serpentine (Al)": 0.08}}
for _row_name in ("D", "Z"):
    SPLIT[_row_name] = SPLIT["P"]
del _row_name

# How much of a solid solution is its iron end, by MASS, and what the ends are.
_ENDS = {"olivine": ("olivine (Mg)", "olivine (Fe)"),
         "orthopyroxene": ("orthopyroxene (Mg)", "orthopyroxene (Fe)"),
         "pyroxene": ("pyroxene (Ca-Mg)", "pyroxene (Ca-Fe)"),
         "amorphous silicate": ("amorphous silicate (Mg)", "amorphous silicate (Fe)"),
         "serpentine": ("serpentine (Mg)", "serpentine (Fe)"),
         "saponite": ("saponite (Mg)", "saponite (Fe)")}


def _iron(fa: float = 0.0, fs: float = 0.0, hd: float = 0.0, **more) -> Dict[str, float]:
    """Mole fractions of the iron ends of olivine and the pyroxenes, as mass shares."""
    def mass(iron_end: str, other: str, x: float) -> float:
        """The mass share of the iron end at mole fraction x."""
        def weight(name):
            """Grams in a mole."""
            return sum(ATOMIC_MASS[s] * float(n or 1)
                       for s, n in _ATOM.findall(MINERALS[name][1]))
        heavy, light = x * weight(iron_end), (1.0 - x) * weight(other)
        return heavy / (heavy + light)
    out = {"olivine": mass("olivine (Fe)", "olivine (Mg)", fa),
           "orthopyroxene": mass("orthopyroxene (Fe)", "orthopyroxene (Mg)", fs),
           "pyroxene": mass("pyroxene (Ca-Fe)", "pyroxene (Ca-Mg)", hd)}
    out.update({name.replace("_", " "): f for name, f in more.items()})
    return out


_FE_L_LL = _iron(fa=0.27, fs=0.22, hd=0.15)     # L: Fa 23-26, LL: Fa 27-32
_FE_CI = _iron(fa=0.01, serpentine=0.18, saponite=0.18)
_FE_CM = _iron(fa=0.10, fs=0.05, serpentine=0.40)
_FE_CV = _iron(fa=0.28, fs=0.03, hd=0.05)
_FE_DRY = _iron(fa=0.10, fs=0.08, **{"amorphous_silicate": 0.55})
_FE_POOR = _iron()                              # enstatite bodies: FeO-free
IRON_SHARE: Dict[str, Dict[str, float]] = {
    "B": _FE_CI, "C": _FE_CI, "Cb": _FE_CI, "F": _FE_CI,
    "Cg": _FE_CM, "Ch": _FE_CM, "G": _FE_CM, "Cgh": _FE_CM,
    "S": _FE_L_LL, "Sq": _FE_L_LL, "Q": _FE_L_LL, "Sk": _FE_L_LL, "Sl": _FE_L_LL,
    "Sa": _FE_L_LL, "Sr": _FE_L_LL, "Sv": _FE_L_LL,
    "K": _FE_CV, "L": _iron(fa=0.10, fs=0.03, hd=0.05),
    "M": _FE_POOR, "Xk": _FE_POOR, "Xe": _FE_POOR, "E": _FE_POOR,
    "P": _FE_DRY, "D": _FE_DRY, "Z": _FE_DRY,
    "T": _iron(fa=0.10, fs=0.08, **{"amorphous_silicate": 0.40}),
    "A": _iron(fa=0.11, fs=0.10), "R": _iron(fa=0.20, fs=0.18, hd=0.10),
    "O": _iron(fa=0.20, hd=0.20), "V": _iron(fs=0.48, hd=0.45),
}

# Feldspar: (Ca, Na, K) ends.  An84Or6 is every equilibrated L and LL's; a
# eucrite's is calcic, an enstatite body's nearly pure albite, a CAI's anorthite.
_FELDSPAR_OC = (0.10, 0.84, 0.06)
FELDSPAR: Dict[str, Tuple[float, float, float]] = {
    "K": (1.0, 0.0, 0.0), "L": (1.0, 0.0, 0.0), "V": (0.88, 0.11, 0.01),
    "O": (0.60, 0.38, 0.02), "Xe": (0.02, 0.94, 0.04), "E": (0.02, 0.94, 0.04),
    "M": (0.60, 0.38, 0.02), "Xk": (0.60, 0.38, 0.02)}

# Bulk carbon where the coarse row's is not a measurement (above).
CARBON: Dict[str, float] = {
    "Cg": 0.022, "Ch": 0.022, "G": 0.022, "Cgh": 0.022, "K": 0.008, "L": 0.008,
    "S": 0.002, "Sa": 0.002, "Sk": 0.002, "Sl": 0.002, "Sq": 0.002, "Sr": 0.002,
    "Sv": 0.002, "Q": 0.002, "R": 0.002, "M": 0.005, "Xk": 0.005, "Xe": 0.005,
    "E": 0.005, "A": 0.001, "V": 0.001, "O": 0.001}

# Laboratory chemistry of each class's analogue, wt%, for the check alone.
# CI: Lodders 2010, Table 2 (Orgueil).  L and LL: Jarosewich 1990, Table 4,
# falls, the mean of the two.  CM, CV, EH: Wasson & Kallemeyn 1988, the rows a
# copy at earthref.org/ERDA/75 shows legibly, the rest of the table unread.
MEASURED: Dict[str, Dict[str, float]] = {
    "C":  {"O": 45.9, "Fe": 18.5, "Si": 10.7, "Mg": 9.58, "S": 5.35, "C": 3.48,
           "Ni": 1.08, "Al": 0.85, "Ca": 0.922, "Na": 0.499, "P": 0.0967, "Cr": 0.265},
    "S":  {"Fe": 20.8, "Ni": 1.155, "Co": 0.055, "S": 2.11},
    "Cg": {"Al": 1.18, "Ni": 1.20},
    "K":  {"Al": 1.75, "Ni": 1.34, "Mg": 14.5, "Ca": 1.90},
    "Xe": {"Al": 0.81, "Ni": 1.75, "Fe": 29.0},
}


def _mineral_part(cls: str) -> Dict[str, float]:
    """The analogue's shares with every family and solid solution divided."""
    out: Dict[str, float] = {}

    def add(name: str, share: float) -> None:
        """Divide one entry as far as it goes."""
        family = SPLIT.get(cls, {}).get(name)
        if family:
            for member, part in family.items():
                add(member, share * part)
            return
        if name == "plagioclase":
            for end, part in zip(("Ca", "Na", "K"), FELDSPAR.get(cls, _FELDSPAR_OC)):
                if part:
                    out["plagioclase (%s)" % end] = share * part
            return
        if name in _ENDS:
            iron = IRON_SHARE[cls].get(name, 0.0)
            light, heavy = _ENDS[name]
            out[light] = out.get(light, 0.0) + share * (1.0 - iron)
            if iron:
                out[heavy] = out.get(heavy, 0.0) + share * iron
            return
        out[name] = out.get(name, 0.0) + share

    shares = ANALOGUE[cls]
    total = sum(shares.values())
    for name, share in shares.items():
        add(name, share / total)
    return out


def _typed(cls: str) -> Dict[str, float]:
    """The makeup of a class with an analogue of its own."""
    row = TAXONOMY_COMPOSITION[cls]
    detailed = detailed_fractions(cls)
    out = {name: f for name, f in detailed.items() if MINERALS.get(name, ("",))[0] == "metal"}
    carbon = CARBON.get(cls, row["carbon_fraction"])
    scale = carbon / row["carbon_fraction"] if row["carbon_fraction"] else 0.0
    for name in ("carbon", "organics"):
        if detailed.get(name):
            out[name] = detailed[name] * scale
    ices = {name: detailed[name] for name in ("water", "carbon dioxide", "ammonia")
            if detailed.get(name)}
    part = _mineral_part(cls)
    clays = [name for name in part if MINERALS[name][0] == "clay"]
    held = sum(ices.values()) if clays else 0.0       # the clay's own water
    left = 1.0 - sum(out.values()) - sum(ices.values()) + held
    wet = sum(part[name] for name in clays) * left
    if held >= wet > 0.0:
        raise ValueError("%s: more water than its clay" % cls)
    for name, share in part.items():
        dry = (wet - held) / wet if name in clays else 1.0
        out[name] = out.get(name, 0.0) + share * left * dry
    out.update(ices)
    return out


def _mixed(cls: str) -> Dict[str, float]:
    """X or Xc: P, M and E by mass, as `mineralogy._mixture` weights them."""
    counts = dict(zip(X_SPLIT_CLASSES, X_SPLIT_COUNTS[cls]))
    mass = {c: n * TAXONOMY_COMPOSITION[c]["density_est_gcm3"] for c, n in counts.items()}
    total = sum(mass.values())
    out: Dict[str, float] = {}
    for c, m in mass.items():
        for name, f in _typed(c).items():
            out[name] = out.get(name, 0.0) + f * m / total
    return out


def mineral_makeup(cls: str) -> Optional[Dict[str, float]]:
    """Mass fraction of the body in each mineral, adding to 1; None for Unknown.

    In `MINERALS`'s order, so a class's text is the same on every build.
    """
    if cls not in ANALOGUE and cls not in X_SPLIT_ROWS:
        return None
    found = _mixed(cls) if cls in X_SPLIT_ROWS else _typed(cls)
    return {name: found[name] for name in MINERALS if found.get(name, 0.0) > 0.0}


def makeup_json(cls: str) -> Optional[str]:
    """`mineral_makeup` as the compact JSON a build writes to `comp_makeup`."""
    found = mineral_makeup(cls)
    return None if found is None else json.dumps(found, separators=(",", ":"))


def element_fractions(cls: str) -> Optional[Dict[str, float]]:
    """Mass fraction of the body in each chemical element, adding to 1, largest first.

    From the formulas alone, so what a formula leaves out is left out here: no
    trace metal is in it, and the platinum group is `comp_pgm_enrichment`'s.
    """
    found = mineral_makeup(cls)
    if found is None:
        return None
    out: Dict[str, float] = {}
    for mineral, f in found.items():
        for symbol, share in mineral_elements(mineral).items():
            out[symbol] = out.get(symbol, 0.0) + f * share
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def makeup_table() -> List[dict]:
    """`reference/mineral_makeup.csv`: one row per class and mineral."""
    return [{"spectral_type": cls, "mineral": name, "kind": MINERALS[name][0],
             "formula": MINERALS[name][1] or "(Fe,Ni)", "mass_fraction": round(f, 6)}
            for cls in TAXONOMY_COMPOSITION for name, f in (mineral_makeup(cls) or {}).items()]


def element_table() -> List[dict]:
    """`reference/element_makeup.csv`: one row per class and element, with the check."""
    return [{"spectral_type": cls, "element": ELEMENT_NAME[symbol], "symbol": symbol,
             "mass_fraction": round(f, 6),
             "measured_in_analogue": (round(MEASURED[cls][symbol] / 100.0, 6)
                                      if symbol in MEASURED.get(cls, {}) else "")}
            for cls in TAXONOMY_COMPOSITION
            for symbol, f in (element_fractions(cls) or {}).items()]
