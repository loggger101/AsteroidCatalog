# Changelog

Two numbers move independently here, and conflating them is the mistake this
file exists to prevent:

| | what it tracks | where it lives |
|---|---|---|
| `asteroid_catalog.__version__` | the **package** release: a loader fix, a new helper, a docs pass | `__init__.py` (pyproject.toml reads it from there) |
| `pipeline_version` | the **data contract**, stamped into every output row | `config.py` |

A package release can leave `pipeline_version` alone. A change that moves any
number a build produces **must** move it, and that rule is one-directional:
moving it is not evidence that a number changed.

---

## 0.22.0 - 2027-01-01 — data contract **1.18.0**, unchanged

**Everything in the asteroid has a name.** `comp_phases` and
`comp_phases_detailed` left 30% of a C-type, 40% of a Ch and 11% of an S in no
mineral. `composition.csv` gains `comp_makeup`, one mass fraction for each
mineral of the class, adding to 1; `mineral_makeup()` and `element_fractions()`
give the minerals and the chemical elements they come to. See `makeup.py` for the
rule, the sources, and what has none.

- The rest is the class's ordinary rock, divided as its meteorite analogue's
  measured minerals are. Metal and ice keep the class's fractions.
- Carbon does too in the classes set from a measurement (4%). The others were a
  placeholder: an S-type 0.2% for 1, a CM-like class 2.2 for 4, K 0.8 for 8, by
  Marty, Alexander & Raymond (2013), Table 4. **Only in this column**: no
  `comp_carbon_fraction` has moved.
- The elements are worked out from the formulas and held to laboratory analyses
  of the analogue. Most come within 15%; each that does not is named, with how
  far off it is, in `tests/test_makeup.py`.

**No catalog has to be built again.** The table is the same for every body of a
class, so it is written once in `composition.csv` and not on 1.6 million rows, and
`tools/recut_release.py` can give it to a published release, one that has an older
`composition.csv` included: that file is made again and every other copied as it is
(`cut_again` in the manifest). A catalog built from
other composition tables than this package's is refused, because the makeup would
be another composition's; `data-2026-12-03b`'s 32 classes were compared, and
match.

**`data-2026-12-03c` is `data-2026-12-03b` with that table**: its `composition.csv` is
new, and every other file is the same byte for byte, the catalog and the working catalog
among them.

## 0.21.0 - 2026-12-26 — data contract **1.18.0**, unchanged

**A release carries a working copy a fifth of the size.** `working_catalog.csv.gz`
has the 36 columns economicspace, spacemission and spacesheet read, and
`composition.csv` has the twelve composition columns once for each `comp_class`:
the catalog writes one of about 32 compositions out again on every row. Joined on
`comp_class` they are the catalog's own text (`working.py`). A build that lacks
one of those columns, or has a body whose composition is not its class's, is not
published.

**The manifest counts the labels.** `labels` says how many bodies carry each
`diameter_source` and `spectral_type_source`, so a consumer can check it knows
every one of them without reading the catalog.

**`data-2026-12-03b` is `data-2026-12-03` with these added**, cut from its own
files by `tools/recut_release.py`: the same 1,596,882 bodies at data contract
1.13.0, and every file it had byte for byte. All 48 columns of every row were
compared with the published catalog, as text and as pandas reads them, and none
differ. 0.49 GB instead of 2.5, a 140 MB download instead of 350.

Two tests of the build answered from a Gaia cache where a real build had left
one; they no longer look.

## 0.20.0 - 2026-12-03 — data contract **1.18.0**

Three decisions the owner took on 2026-12-03, on General_Research rc-895,
rc-903, rc-904 and rc-1014.

**A binary's row is the system.** A binary's mass is the mutual orbit's,
the system's, and its row now sizes the system too: the diameter is the
sphere of both components' summed volume (`merge.SHAPE_MODEL_VOLUMES`, with
each component's uncertainty propagated). 617 Patroclus: Mueller et al.
(2010)'s 106 and 98 km components, 128.71 km, density 2.27 → 1.27 (Grundy et
al. 2018's system mass over it gives 1.26, inside Mueller's 1.08 ± 0.33). 90
Antiope: Bartczak et al. (2014)'s two SAGE components, 101.55 km (was 97.64),
1.71 → 1.52 (Bartczak's own mass over it is their 1.67). 69230 Hermes:
Marchis et al. (2012)'s two 566 m components, 0.7131 km (was 0.80, their
area-equivalent system size). Hermes's SsODNet mass was that service's
product of Descamps (2008)'s density and the 0.80 km sphere; it is set aside
(`derived_mass_from`), and the measured 1.81 g/cm³ gives 3.44 × 10¹¹ kg on
the system volume, `mass_measured` False and `density_measured` True. Tests
pin all three, and keeping Hermes's computed mass puts its density at 2.56.

**A measured period outranks a known lower limit.** Where a body record says
the selected period is a bound and another source gives a point consistent
with it, the point is published, `rotation_period_relation` `=`, the bound
kept in `rotation_period_reference`. 8812 Kravtsov 1.9 → 8.046 h and 38535
1.02 → 55.11 h, both SsODNet's; 66167 has no point and keeps 1.73 h, `>`. A
point that contradicts the bound is not taken.

**`mass_method`: how the published mass was reached.** The ssoCard's method
label (`Bin-Genoid`, `EPHEM`, `DEFLECT`, … or `Computed`) for the rows the
SsODNet reference map covers whose published mass is SsODNet's and whose card
agrees; empty elsewhere. `mass_measured` keeps its meaning. The map now runs
before the catalog is saved, since it feeds a column.

**What moves.** Patroclus, Antiope and Hermes's `diameter_km`,
`diameter_sigma_km`, `diameter_provider` and density, Hermes's mass and its
two flags; 8812's and 38535's `rotation_period_h` and provider. New column
`mass_method`. No other row moves.

## 0.19.0 - 2026-12-03 — data contract **1.17.0**

**Body records: a paper's word on one body, kept beside the bulk value.**
`merge.py` gains three cited tables, applied after the measured values are
resolved. Each record names the value it was written against and is applied
only while the source still supplies that value; when a source has moved,
the build warns (in a quiet run too) and skips it.

- `SPECTRAL_TYPE_OBSERVATIONS`: **2018 DT reads Q, not M.** SsODNet's M
  (Mahlke et al. 2022) needs an albedo this 14 m body has never had
  measured; its MANOS spectrum is Q (Devogèle et al. 2019, Table 6; Virkki et
  al. 2022, Table 1). It now takes the Q row: assumed albedo, derived diameter,
  density 2.70 and metal 0.06 in place of M's 0.133, 13.9 m, 3.90 and 0.50.
  New column `spectral_type_reference` names both classifications
  (General_Research rc-878).
- `MASS_SIGMA_LEVELS`: **41 Daphne's mass bar is 3 sigma** (Carry et al.
  2019, Table 3). It is published unchanged, with the new column
  `estimated_mass_sigma_level` = 3; empty elsewhere, where bars are read as
  one sigma. The mass screen still reads it as one sigma, which is stricter,
  so no mass is admitted that should not be; the 2026-12-03 audit found no
  other input known to be at another level (rc-1023).
- `ROTATION_PERIOD_BOUNDS`: **three periods are lower limits.** 8812, 38535
  and 66167 keep JPL's 1.9, 1.02 and 1.73 h, and the new columns
  `rotation_period_relation` (`>`) and `rotation_period_reference` say they
  are the Lightcurve Database's lower limits, as JPL's per-object record and
  Warner, Harris & Pravec (EMP 2021) give them. JPL's bulk query carries no
  qualifier, so other periods are not audited and an empty relation means
  "not known" (rc-1014).

Tests apply each record, skip each when its input has moved, and show 2018
DT reading M again without its record.

**Sub-minute periods arrive rounded, and CITATIONS.md now says so.** SsODNet's
cards give 2025 WR7, KS1 and MP1 as 0.002, 0.002 and 0.004 h with a zero
error, citing Alarcon et al. (2026), whose Table 2 gives 5.44, 8.012 and
13.370 s: the rounding to 0.001 h happens upstream. Not substituted (rc-885).

**What moves.** 2018 DT's class and everything read off it. Four new
columns: `spectral_type_reference`, `estimated_mass_sigma_level`,
`rotation_period_relation`, `rotation_period_reference`. No other value
moves.

## 0.18.0 - 2026-12-03 — data contract **1.16.0**

**185851 (2000 DP107) takes its primary's radar volume.** SsODNet's 0.960
km for this binary's primary is no volume-equivalent sphere (the radar
extents are 0.992, 0.938 and 0.964 km), and beside its mass, 4.62 × 10¹¹ kg,
a primary's, it gave 1.00 g/cm³. Naidu et al. (2015, AJ 150, 54, Table 3)
give the primary's volume, 0.337 km³ ± 15%, now in
`merge.SHAPE_MODEL_VOLUMES`: 0.8634 ± 0.043 km, 1.372 g/cm³, against Naidu's
own 1.381 ± 0.244 from their primary mass, the second route the table
requires (General_Research rc-894). The first non-spacecraft entry: the
table's message now says "a published shape model". A test pins the row,
and the old 1.00 returns without the entry.

3548 Eurybates is not added (rc-928 stays open): its 69.3 km is Mottola et
al. (2023)'s surface-equivalent diameter, and their convex volume would give
0.898 g/cm³ for 0.860, but the volume's uncertainty was not read, and the
table takes no entry without one. CITATIONS.md records the trace.

**What moves.** On 185851 only: `diameter_km` 0.960 → 0.8634,
`diameter_sigma_km` 0.043 → 0.0432, `diameter_provider` SsODNet → `shape
model`, `density_gcm3` 0.998 → 1.372, and whatever the published diameter
feeds. Its mass and every other row are unchanged.

## 0.17.0 - 2026-12-03 — data contract **1.15.0**

**`comp_class_albedo_range`: how firmly an X-type's albedo picks its row.**
An X or Xc with a measured albedo takes P, M or E by the point estimate at
0.10 and 0.30, and the three rows' metal fractions run 0.02, 0.50, 0.10. The
new column gives the class at albedo − σ and at albedo + σ: one class where
they agree, `P-M` or `M-E` where the interval crosses a cut, empty where the
split does not apply or the albedo has no sigma. Mainzer et al. (2011)'s
11785 (Xc, 0.101 ± 0.021) reads M and `P-M`; 3367 (X, 0.303 ± 0.059) reads E
and `M-E`. `comp_class` and every `comp_*` value are unchanged; a build says
how many cross (General_Research rc-995).

**The SsODNet reference map says more, and says what "resolved" means.**
`ssodnet_property_refs.csv` gains four columns, appended after `status`:
`method` (the card's method labels, a spin's technique), `selection` (the
card's link to the DataCloud entries behind a combined value),
`computed_from` (for a Computed value, the same card's references for its
inputs: an albedo's diameter and H, a density's mass and diameter), and
`catalog_selected` (whether the published row took SsODNet's value: False
where another source won the merge, empty for density and taxonomy, which
have no provider column). `resolved` still means the card agrees with what
SsODNet supplied; on Pallas, whose card albedo is Computed and whose
published albedo is JPL's, the row now says both (rc-1002). The rotation
period joins the mapped properties, matched to the card's spin solution
whose period equals the imported one and otherwise reported against the
card's first, as differing (rc-871). Tests cover each; the spin test fails
when matching is disabled.

**JPL's per-field references are documented, not fetched.** CITATIONS.md
gives the `sbdb.api?sstr=…&phys-par=1` lookup, with the value check a live
record needs against a snapshot, and cites Vernazza et al. (2021) Table 1 for
the catalog's Pallas albedo, 0.155, which JPL SBDB names as its source
(rc-1003).

**What moves.** One new catalog column, `comp_class_albedo_range`; four new
columns in `ssodnet_property_refs.csv`, and rotation-period rows in it. No
existing column's values move.

## 0.16.0 - 2026-12-03 — data contract **1.14.0**

**`taxonomy.json`'s density evidence says where each body comes from, and
five bodies carry their newer solutions.** A `DENSITY_EVIDENCE` body was a
bare (name, density, sigma); shipped in the release asset it read as a current
measurement, though most were Carry (2012) Table 1's compilation at the
diameter Carry adopted. Each is now (name, density, sigma, reference), Carry's
marked "(historical)" with the diameter and mass he paired where
General_Research read them. Beside the historical values: 107 Camilla 1.28 ±
0.13 at 3 sigma (Pajuelo et al. 2018), 216 Kleopatra 3.38 ± 0.50 (Marchis et
al. 2021 with Brož et al. 2021's primary mass), 45 Eugenia 1.66 ± 0.07
(Vernazza et al. 2021) and 1.69 ± 0.11 (Hanuš et al. 2017), 130 Elektra 1.536
± 0.038 (Fuksa et al. 2023) and 1.55 ± 0.07 (Vernazza et al. 2021), and 87
Sylvia 1.378 ± 0.045 (Carry et al. 2021) under X; P's computed average keeps
its three bodies, so Sylvia is not counted twice. Carry's class averages
(`carry2012`) are unchanged, and every class estimate answers to the same
rule (General_Research rc-911, rc-912, rc-918, rc-919, rc-927). A test holds
every body to a reference and the five to both values; dropping Sylvia's new
entry, or "(historical)" from one of Carry's, fails it.

**B's notes name what Bennu holds that the model does not.** Niningerite
(Righter 2026) and the evaporites, Mg-Na phosphate, Na carbonates, Na sulfate,
halite, sylvite and Na fluoride (McCoy et al. 2025), are named in B's `notes`
and carry no mass: there is no modal abundance for them, and so no Na, P, S,
Cl or F yield. The notes also say the detailed pyrrhotite and pentlandite are
a mass allocation, not a Bennu mode (General_Research rc-1095, rc-1105).

**What moves.** `comp_notes` on every row whose composition is read from B,
and `reference/taxonomy_composition.csv`'s B row with it; the `DENSITY_EVIDENCE`
entries of `taxonomy.json`. No number in a catalog row moves. The B row count
was not measured for this entry: no built catalog was on hand.

## 0.15.1 - 2026-12-03 — data contract unchanged (**1.13.0**)

**Every composition number still called "under review" is now labelled a
scenario beside its comparator, and the measured bodies General_Research
traced have their papers cited.** Comments, docstrings, CITATIONS.md and
this file only: with docstrings set aside, `taxonomy.py` and `mineralogy.py`
parse to the same syntax trees as 0.15.0, the reference CSVs re-export
byte-identical, and no row moves.

- Relabelled as scenarios, each kept until a matched basis exists: B's 0.20
  ice (with the Pallas and Hygiea JWST surface hydrogen and Polana's B/C
  wavelength dependence beside it), K's 0.08 carbon, T's borrowed carbon, the
  X-complex silicate fractions, the A, R and O splits, the D, Z, P and T
  carbon split, the CM sulfide split, and M's 0.50 metal as a class inference
  (21 Lutetia's surface observations beside it). General_Research rc-334,
  rc-346, rc-348, rc-350, rc-351, rc-352, rc-353, rc-380, rc-384, rc-419,
  rc-1075, rc-1078, rc-1083.
- New scenario labels with their comparators: the M, Xk and Xe silicate
  shares (rc-594); the EH sulfide vector beside Lodders (1996) Table 1's EH3/4
  ranges (rc-537); the aubrite vector beside Wilbur et al. (2022)'s sixteen
  aubrites, alabandite included (rc-420); K's metal, magnetite and sulfide
  as one joint scenario beside Allende, CV3 and CO modes (rc-1008); Cgh's
  CH/CK analogue beside the CM spectral links (rc-1019); T's cometary ice
  vector as a retained-species transfer (rc-973); Tagish Lake's accessories
  as a D scenario and a Z and P assumption (rc-987).
- Comparators named, nothing modelled: Bennu's and Ryugu's pentlandite
  counts beside the CI sulfide split (rc-1094); Bennu's XRD sulfide and
  magnetite beside B's CI accessories (rc-1073); EH3 kamacite, perryite and
  schreibersite modes beside Xe's kamacite-only metal (rc-1046, rc-1047);
  surface water and OH on Iris, Massalia and Psyche beside the zero ice
  credits (rc-1084); SiMDA's Cb median beside the 1.40 estimate (rc-562).
- CITATIONS.md gains "Measured bodies": the papers behind the selected sizes
  and masses of Mathilde, Lutetia, Gaspra, Šteins, Ida, Pallas, Hygiea,
  Interamnia, Geographos and Toutatis, with what the ssoCards and JPL SBDB
  cite as read on 2026-12-03 (rc-937 to rc-940, rc-960 to rc-965). Among
  them: Šteins's 5.160 km is the NEOWISE fit; Geographos's and Toutatis's
  SsODNet masses are SsODNet's products of a Yarkovsky density and the
  diameter; and SsODNet's Pallas, Hygiea and Interamnia masses combine 31
  to 33 estimates, whose combined sigma is smaller than any one study's.

## 0.15.0 - 2026-12-02 — data contract **1.13.0**

**Gaia DR4 is the sixth source**, released by ESA today (`gaia.py`,
`fetch_gaia`, `use_gaia`, `gaia_limit`, `--no-gaia`). Its two Solar System
tables, `sso_source` and `sso_reflectance_spectrum`, come as 20 Parquet files
each from ESA's CDN (~157 MB, no key), every file checked against ESA's MD5
list and cached for as long as it matches; DR4 is frozen, so
`cache_max_age_days` does not apply. 104,081 asteroids carry a value: 30,669
reliable spin solutions and 100,608 spectra. DR4 lists 433 Eros twice under
one `source_id`; the more complete row is kept.

**Gaia data are CC BY-NC 3.0 IGO**, the first non-commercial source. A release
Gaia contributed to says so in its notes, with ESA's DR4 acknowledgement
verbatim (`release.GAIA_LICENCE_NOTE`, `GAIA_ACKNOWLEDGEMENT`); CITATIONS.md
gives the citations ESA asks for and what the terms cover.
`CatalogConfig(use_gaia=False)` builds the 1.12.0 way.

**Spin periods.** Only solutions with `phot_inversion_flags` 0 are taken, and
Gaia ranks last for `rotation_period_h`. Measured by merging the real Gaia
frame onto `data-2026-09-29c`: 16,089 bodies gain a period no source had;
14,580 are compared with another source and agree within 2% for 77.5%. New
columns: `gaia_spin_period_h` (Gaia's own, whoever's is published) and its
sigma, `gaia_spin_retrograde`, `gaia_pole_lon_deg`, `gaia_pole_lat_deg` and
their sigmas, `gaia_pole2_lon_deg`, `gaia_pole2_lat_deg`,
`gaia_axis_ratio_ba`, `gaia_axis_ratio_ca` and their sigmas and second
solutions, `gaia_n_photometry_transits`, `source_gaia`.

**A placeholder spectral classifier, pending the DR4 taxonomy paper.**
DR4's own 33 class numbers are carried as `gaia_dr4_class` and
`gaia_dr4_class_prob` and read as nothing until the paper names them.
`gaia_taxonomy.py` classifies the spectra into S, C, V and D
(`gaia_spectral_class`, `_prob`, `_classifier`) with a linear discriminant
that adds each spectrum's own noise, pinned in `gaia_class_model.py` by
`tools/train_gaia_classifier.py` (labels: the measured classes of
`data-2026-09-29c`). Cross-validated (5-fold): right for 76.5% of 58,529
bodies; committed at probability 0.8 or more for 66%, right for 86% of those
(S 90%, C 84%, V 75%, D 76%). Ten classes instead of four scored 57%, no
better than DR4's numbers by majority vote, which is why there are four. The
cross-checks: DR4's numbers by majority vote at four groups, 75.6%; agreement
with them on unlabelled bodies, 93.5%; the albedo rule, 74.5% against the
placeholder's 80.6% on the bodies with an albedo. Filling
`gaia_taxonomy.DR4_CLASS_MAP` switches to DR4's own classes.

**What moves.** A placeholder class fills `spectral_type` only where no source
gave one (`spectral_type_source = "gaia_placeholder"`), ahead of the orbit and
albedo inferences, and sizes an H-derived diameter
(`diameter_source = "derived_h_gaia_class_albedo"`), **inside 4.6 AU only**
(`gaia_taxonomy.in_domain`): the first full run typed Haumea and Bienor C,
and beyond the Trojans the orbit rule stands, as before. On
`data-2026-09-29c`: 23,904 bodies typed from their spectrum (14,758 were typed
by measured albedo, 9,146 by assumed albedo); 7,336 change class (S to C
3,380, C to S 2,514, S to V 1,287); 9,145 diameters re-derived (median 0.90x,
5th-95th percentile 0.61-2.58x); those bodies' summed mass about halves
(0.53x before the 4.6 AU rule). No measured class, measured diameter or
measured mass changes.

**A measured class, checked against its spectrum**: `spectral_type_gaia_agrees`,
by group, where a source measured the class and Gaia committed one (the
check runs beyond 4.6 AU too; it changes no value). On the full run 32,999
agree and 5,406 disagree, 86%, the agreement the placeholder was
cross-validated at; S measured and C from Gaia is the commonest disagreement
(1,849), then X/S (550) and S/V (581).

**Proper elements and binary candidates** from two DR4 performance-
verification tables (`parse_family`, `parse_binaries`; 1.8 MB):
`gaia_proper_semi_major_axis_au`, `gaia_proper_eccentricity`,
`gaia_proper_inclination_deg` and `gaia_family_id`, kept beside MP3C's
(on 96,552 bodies both have, e_p agrees to a median 0.0003 and a_p to 3e-5
AU; 751 bodies gain elements MP3C lacks; 1,808 records with e_p 1.03-1.06
are failed computations and are left out whole; family ids are filled for
four families only, so blank is not background); and `gaia_binary_candidate`
for 718 bodies, candidates only (Hygiea is one). Either table missing leaves
only its columns empty (`build_info.json` `gaia.tables_missing`), and the
release floor for Gaia DR4, 165,000 of the 180,513 bodies Gaia now
contributes to, refuses to publish such a build.

**The audit** (`tools/audit_catalog.py`) lists the measured classes a Gaia
spectrum contradicts and the measured masses on binary candidates (37).

**Not taken**: Gaia's orbits (JPL's fit already uses Gaia astrometry);
`extrapolated_mag`, a linear G-band extrapolation without the opposition
surge, which is not an H; and a spin obliquity, which would rest on DR4's
sign convention, which the data could not confirm (16 NEOs with a clean
solution, too few to show their 2:1 retrograde excess; Vesta, prograde,
called retrograde).

**Verified on real data, short of a live build**: the real Gaia fetch (all
four tables) merged onto `data-2026-09-29c`'s measured values, then derived,
validated, enriched and final-gated (1,568,882 rows), packaged through
`package_release`'s gate (passed, with the floors of the five sources that
stand-in does not carry set to 0), read back from the Parquet (the flags
nullable boolean), and audited.

**Published as `data-2026-12-03`** (1,596,882 bodies, 135 columns), built
from the live sources by the publish workflow with every gate passed. Read
back from its Parquet (sha256 matching the manifest), the live build gives the
same Gaia numbers as the stand-in above: 180,513 Gaia bodies, 16,089 rotation
periods provided by Gaia DR4, 23,904 `gaia_placeholder` classes and none
beyond 4.6 AU, 32,999 / 5,406 agree / disagree, 718 binary candidates, and no
proper eccentricity of 1 or more. 4 Vesta V, 10 Hygiea C, 17 Thetis S,
433 Eros S and 624 Hektor D all agree with their measured classes.

---

## 0.14.2 - 2026-12-01 — data contract unchanged (**1.12.0**)

**A format the fetcher no longer reads is said in a quiet run.** `_log.warn`'s
rule puts a schema renamed upstream with the defects, which always print, and
an outage with the progress lines, which print only when asked. SsODNet's
missing merge keys followed it; two fetchers did not. NEOWISE's check that the
CSV starts with `asteroid_number` (commented "fail loud") went through `say`,
and AKARI's "records wider than the ReadMe's 77 bytes" shared one quiet line
with an HTML page served as 200 and a truncated gzip. A quiet
`build_catalog()` lost either source with no word, and only a release build's
per-source floors would have noticed. Both now `warn`; AKARI's outages stay
quiet. Tests in `test_loud_diagnostics.py` run quiet: NEOWISE's keyless CSV
and AKARI's moved layout print, AKARI's HTTP 503 does not; the first two
failed before the change. README section 3 lists the three.

**So is an address that no longer exists.** MP3C's fetcher asked addresses
that answered 404 for several releases, and it read as an outage because an
outage is said quietly (mp3c.py's docstring). Every fetcher still said a 404
exactly as it said a 503. `_log.say_http_failure` now warns on 404 and 410,
naming the address as gone and the URL as what needs changing, and says
every other status as before; AKARI, MP3C, NEOWISE's synchronous TAP and
SsODNet's download use it. JPL already warns once every attempt has failed,
and the MPC links whenever they are unavailable. Each of the four is tested
quiet with a 404 (prints) and a 503 (does not); with the 404s made quiet, the
four 404 tests fail.

## 0.14.1 - 2026-11-30 — data contract unchanged (**1.12.0**)

**The SsODNet drift note speaks only when something drifted.** 0.13.0 asked
ssoBFT for `orbital_elements.ref_epoch_timescale`, which the file has never
carried (absent from the 266-column table of 2026-11-30), so every release
build since logged "Schema drift: 27/28 columns matched" for it, the
`data-2026-11-13` and `data-2026-12-01` runs included. A note that fires on
every build is one nobody reads, and a real rename would have shown only as
a second name on that line. The column is now optional: read when the file
has it, as before, and not counted when it does not. Tests write a ssoBFT
with only that column missing (no note), with a wanted column missing too
(the note, naming that column alone), and with every column (the time scale
is read); the first two fail with the change removed.
`element_epoch_timescale` stays blank on SsODNet's orbits, as 0.13.0 said.

Also checked against the published `data-2026-12-01` release, with nothing
to change: the audit's three ~1000x diameter disagreements (525484, 399308,
6037) each have MP3C's value refused and SsODNet's published; the four
diameters that imply an albedo above 1 have every source's albedo refused.
README now gives a third route to the NEOWISE-era albedo offset (below).
The release gate's "a source contributed nothing" test ran for MP3C alone;
it now runs for each of the five sources, and a zero AKARI floor fails it.
The publish workflow's header said four sources; it says five.

Verified on `data-2026-12-01`, nothing to change: the CSV inside the gzip
matches its manifest sha256, and read as README says it is the Parquet's
1,589,984 rows and 106 columns, every value equal. AKARI's joins hold: each
numbered body's AcuA name is JPL's (Hokule'a's apostrophe aside), the 40
provisional rows land on bodies whose H is within -0.13..+1.10 mag of
AKARI's 2011 one, and its ten 2x diameter outliers are AKARI fits at
albedo 0.012-0.06 against four sources that agree, none published. README's
download size now names the MPC's ~180 MB file; `.gitignore` gave ssoBFT as
~500 MB, and it is 856 MB.

## 0.14.0 - 2026-11-30 — data contract **1.12.0**

**AKARI AcuA, a fifth source: diameters and albedos from a second
spacecraft.** `fetch_akari` reads AcuA V1.0 (Usui et al. 2011, PASJ 63, 1117;
5,120 asteroids from the AKARI/IRC all-sky survey) from JAXA's DARTS archive:
one 120 kB fixed-width file, parsed against ReadMe.AcuA.txt's byte layout. It
takes diameter, albedo, their sigmas and the detection count
(`akari_n_detections`); it does not take the file's H and G, which the ReadMe
says are Lowell's of 2011, not AKARI's. Every other diameter here leans on
NEOWISE, so this is the first comparison that is not one measurement quoted
again. AKARI ranks after NEOWISE and before MP3C. Credit is ISAS/JAXA under
the ISAS Data Policy (CC BY 4.0-compatible); release notes give it, with how
the data were modified, when AKARI contributed. `use_akari`, `akari_limit`,
`--no-akari` and `--akari-limit` switch it; the release gate wants at least
4,800 AKARI bodies.

What it moves, measured by building twice from one fetch of every source on
2026-11-30, without and with AKARI:

- **Rows: none added or lost** (1,589,972). Two columns are added,
  `akari_n_detections` and `source_akari`.
- **5,119 of the 5,120 join.** The 41 AcuA rows that had only a provisional
  designation in 2011 re-key to their numbers since, all but one: P/2006 HR30
  (Siding Spring), which JPL now lists as a Halley-type comet, so the asteroid
  catalog has no row for it.
- **One value moves.** AKARI supplies no diameter: every one of its bodies
  already had a diameter from a source ranked above it. It supplies one
  albedo: 360439 (2002 JP121) goes from MP3C's 0.025 to AKARI's 0.014 because
  SsODNet's was screened out. AKARI's own diameter for that body (10.11 km) is
  refused by the H screen: AcuA fitted it with Lowell's 2011 H of 15.26, and
  today's is 16.36. The albedo from the same fit is not refused with it. That
  is the existing screen policy (each field is screened on its own), and this
  is the one row where AKARI meets it.
- **`n_sources` +1 and `spread` recomputed** on the 5,119 bodies (diameter
  spread changes on 4,276, albedo on 3,119).
- **Agreement falls, and that is the finding.** On the AKARI bodies,
  `diameter_sources_agree` goes from 4,035 true / 1,084 false to 2,063 / 3,056,
  and `albedo_sources_agree` from 1,655 / 3,464 to 717 / 4,402. Catalog-wide,
  diameter agreement goes from 143,194 / 4,832 to 141,222 / 6,804, and albedo
  from 57,663 / 88,726 to 56,725 / 89,664.

Pair by pair, on the raw source values (AKARI / other, bodies in both):

| other | diameter: median ratio (IQR), within 10% | albedo: median ratio (IQR), within 25% | diameter and albedo both equal to 0.05% |
|---|---|---|---|
| NEOWISE | 1.068 (0.986–1.164), 48.9% | 0.942 (0.740–1.167), 49.2% | 1 of 4,902 |
| JPL SBDB | 1.055 (0.968–1.158), 49.8% | 0.963 (0.762–1.210), 49.2% | 2 of 4,952 |
| SsODNet | 1.040 (0.980–1.130), 58.5% | 1.130 (0.894–1.425), 45.2% | 1 of 5,086 |
| MP3C | 1.027 (0.975–1.111), 63.2% | 1.036 (0.864–1.237), 58.6% | 0 of 5,087 |

AKARI's diameters run about 7% above NEOWISE's, and half the pairs differ by
more than the 10% tolerance. The four NEOWISE-derived sources agreed to
within 0.4% with each other (README, measured 2026-09-22), so most of their
agreement was one measurement quoted again. This build does not diagnose the
cause. Candidates are the thermal model (AcuA used the STM, NEOWISE NEATM) and
the H each fit used. The echo risk named when AKARI was proposed, ssoBFT
compiling AcuA so that AKARI and SsODNet agree only because they are one
number, barely occurs: one body of 5,086 (3476) has SsODNet's diameter and
albedo both equal to AKARI's.

## 0.13.13 - 2026-11-19 — data contract unchanged (**1.11.0**)

**The paper behind each SsODNet value, for the bodies it weighs.** IMCCE asks
that the references under ssoBFT's values be published where possible, and
the bulk table has none. Each build now reads the ssoCards of the bodies whose
mass or density comes from SsODNet (541; ~14 batched requests) and writes
`ssodnet_property_refs.csv`, one row per body and imported property, with the
reference and a status; `build_info.json` counts it, a release ships it, and
the notes say what it covers. A body whose ssoBFT `id` arrives garbled (two
names with click consonants) is found again by number. Every other SsODNet
value keeps the ssoCard route, which CITATIONS.md gives. Measured on the
2026-11-19 table: 3,068 property rows, 3,068 resolved once the two are found by
number, none whose card value differs. `use_ssodnet_property_refs=False` skips
it. General_Research rc-768. No catalog value changes.

## 0.13.12 - 2026-11-19 — data contract unchanged (**1.11.0**)

**Release notes acknowledge MP3C by name when it contributed.** MP3C asks to
be acknowledged by name rather than through a paper; the generated notes
named only SsODNet and NEOWISE. They now add MP3C's acknowledgement when its
body count is above zero, and CITATIONS.md says so. General_Research rc-866.
Source counts and catalog values unchanged.

## 0.13.11 - 2026-11-19 — data contract unchanged (**1.11.0**)

**The octahedrite metal split is labelled a generic fallback, with what it is
worth.** The seventeen classes whose metal has no source (the C complex, P,
D, Z, T, A, R, O, K and L) keep kamacite 0.89 / taenite 0.11 of their
nickel-iron. The comment and README now say it is a fallback and give its
sensitivity at spacevalue 0.8.6, quotes metals-2026-10-26: the alloy's
contained element value is $5.15/kg against $4.59 all kamacite and $6.89 at a
0.45 taenite share (-11% / +34%) delivered to Earth, and unchanged at
cislunar, where every alloy phase has one structural price. General_Research
rc-699. Comments and docs only; mineralogy.py parses to an identical AST.

## 0.13.10 - 2026-11-19 — data contract unchanged (**1.11.0**)

**A release says which MP3C database it read and whether the MPC's
designation links were used.** Each build now queries
`mp3c_main.version`, as MP3C asks users to record, and writes it with the
MPC identity-link use (enabled, used, number of links) to `build_info.json`
beside the catalog. `package` copies that into `manifest.json` as
`build_info`, kept apart from the measurement-source counts, and the release
notes print the MP3C version and, when the links were used, the MPC
acknowledgement from CITATIONS.md. A build directory without the file is
packaged as "not recorded". General_Research rc-772, rc-778. No row value
changes.

## 0.13.9 - 2026-11-19 — data contract unchanged (**1.11.0**)

**The screen sensitivity figures cite the right round.** 0.13.8 pointed them at
General_Research R991; they are R993's, and the comments now name its
extracted-data file (General_Research rc-862). Comments and changelog only.

## 0.13.8 - 2026-11-19 — data contract unchanged (**1.11.0**)

**The merge screens and agreement tolerances are labelled policies, with
their sensitivity measured** (General_Research rc-605, rc-606, rc-607,
rc-608, rc-814, rc-817, rc-818, rc-819, rc-820). A 2026-11-19 build with all
four sources was re-screened at nearby thresholds, and the published
data-2026-11-13 spreads were counted at nearby tolerances; `physics.py` and
`merge.py` give the results beside each constant. Two findings: the albedo
floor sits just under a steep rise (178 refusals at 0.01, 1,968 at 0.02), and
the 25% albedo agreement tolerance flags 61% of pairs. Comments, README
and changelog only; every threshold, value and output is unchanged.

## 0.13.7 - 2026-11-19 — data contract unchanged (**1.11.0**)

**Nine composition rules named for what they are** (General_Research
rc-481, rc-566, rc-568, rc-570, rc-571, rc-572, rc-580, rc-581, rc-685).
The CI and CM accessory vectors, the ordinary-chondrite phosphate split,
M's and Xk's troilite and K's and L's spinel are scenarios in body-mass
units, with the volume-percent comparators beside them. The X-complex
P/M/E split is a prior, and its reach on density, metal and PGM is
stated. The 4.6 AU D rule and the 5.5 AU icy override are heuristics, with
the rows each reaches. The unknown-type PGM default is the 37 ppm metal
baseline, no longer called chondritic. Comments and one docstring only;
every value and output is unchanged.

## 0.13.6 - 2026-11-19 — data contract unchanged (**1.11.0**)

**Two comet and asteroid references completed, and one transcription
fixed.** 9P/Tempel 1's density comparator reads 0.47 +0.78/−0.23 g/cm³, as
Thomas et al. (2013) print it (470 +780/−230 kg/m³, p. 455); it had read
−0.24, the lower end of the interval (General_Research rc-847). That paper
and Thomas et al. (2000), the source ssoBFT names for its Eros diameter, get
full entries in CITATIONS section 3 (rc-848, rc-841). Comments, CITATIONS
and the changelog only; the 0.25 g/cm³ floor and every value are unchanged.

## 0.13.5 - 2026-11-19 — data contract unchanged (**1.11.0**)

**`condition_code` cites the MPC's own definition of U** (General_Research
rc-809): CITATIONS section 1 links the MPC's "Uncertainty Parameter U and Orbit
Quality Codes" page beside the JPL field table, with its caution that U does
not predict a near-Earth object's future positional uncertainty. Comments,
CITATIONS and the changelog only; `jpl.py` parses to an identical AST.

## 0.13.4 - 2026-11-18 — data contract unchanged (**1.11.0**)

**Twelve General_Research citation candidates: which composition numbers are
scenarios, said where they are set.** Comments, CITATIONS and the changelog
only; no value, column or output changes. `taxonomy.py` and `mineralogy.py`
parse to identical ASTs.

- **Coarse fractions** (rc-555, rc-641, rc-648, rc-649): all 27 silicate
  fractions, the X-complex carbon, T's metal and silicate, and the eight
  zero ice fractions are scenarios; a zero credits no bulk water in any form
  and is not a claim of an anhydrous surface.
- **Z's density** (rc-546): 1.20 g/cm³ is D's used as a proxy; SiMDA's D
  median is not a Z measurement.
- **Accessory allowances** (rc-563, rc-564, rc-565, rc-567, rc-569): A, R,
  O, Cgh, and the magnetite and spinel added to Sk and Sl, are scenario
  allowances with no class-matched modal derivation.
- **Silicate splits** (rc-615, rc-650): E's 95 / 3 / 2 is a scenario beside
  the aubrites' 75-98 vol% enstatite (Grady et al. 2013); T's single
  "silicates" bucket is an intentional aggregate.

## 0.13.3 - 2026-11-18 — data contract unchanged (**1.11.0**)

**Thirteen General_Research citation candidates: the bibliography is
complete for what the code already cites.** Comments, CITATIONS and the
changelog only; no value, column or output changes. Ignoring comments and
docstrings, `physics.py`, `derive.py` and `enrich.py` parse to identical ASTs.

- **Full references for abbreviated or missing entries** (rc-665, rc-666,
  rc-781, rc-797, rc-798, rc-799, rc-804): Elkins-Tanton et al. 2020 for the
  M row's Psyche note; Tholen's 1984 dissertation, for the Tholen classes the
  catalog maps; Campins et al. 1985 and IAU 2012 Resolution B2, the V_sun and
  AU inside the 1329 km constant; and titles and DOIs for the twelve
  comparators 0.13.2 listed by author and year.
- **Constants cited where they are set** (rc-681): `G_SI` is CODATA 2022
  (NIST SP 961); `V_SUN` names Campins et al. 1985.
- **Albedo** (rc-779, rc-780, rc-695): Santos-Sanz et al. 2012 is the "TNOs
  are Cool" trend `ALBEDO_BEYOND_JUPITER_BY_H` mentions, a 15-object
  comparator, not the source of its release medians. Buratti & Veverka 1984
  and Verbiscer et al. 2007 show an albedo above 1 is possible, not that a
  fit at 1.0 is valid. `_class_from_albedo`'s 0.10 is a coarse convention
  beside Trilling et al. 2010, whose C < 0.10 and S > 0.15 leave 0.10–0.15
  unassigned; its 84.0% and 85.2% are this catalog's own check.
- **Density ceilings** (rc-609, rc-610): the release gate's 8.0 is Rubin &
  Burbine 2026's approximate ~8 g/cm³ limit for a non-porous Fe-Ni core
  fragment, rounded. The carbonaceous 3.6 is called a provisional screen:
  Macke et al. 2011 measure CO grain densities up to 3.78.

## 0.13.2 - 2026-11-12 — data contract unchanged (**1.11.0**)

**Seventeen General_Research citation candidates: the comments say what the
ice fractions mean and which shares are scenarios.** No value, column or output
changes. `taxonomy.py` and `mineralogy.py` parse to identical ASTs.

- **rc-444 to rc-449, rc-468 to rc-471: what `ice_fraction` is.** It is a
  bulk mass fraction of water in any form, not a surface reading or a reachable
  share, and every value is an unverified scenario. The comparators are Beck et
  al. 2021 for the C subtypes, Kwon et al. 2022 for T, and Jones et al. 1990 for
  D, Z and P. X and Xc are not computed from their count mixtures. The zeros
  credit no interior water, but they are not a claim of an anhydrous surface:
  3 µm bands appear on S-types (McAdam et al. 2024), M-types (Rivkin et al.
  2000) and 44 Nysa (Rivkin et al. 1995).
- **rc-461, rc-462, rc-464, rc-466, rc-467: silicate shares are scenarios.**
  This covers Cgh, K, L, the ordinary-chondrite vector and V. Each is beside
  its nearest modal comparator (Martin et al. 2013; de Kleer et al. 2026; Dunn
  et al. 2010; Li & Milliken 2015).
- **rc-460, rc-480: the CK/CV sulfide split and T's accessories are
  scenarios.**
- **rc-496: M's 3.9 g/cm³ is Psyche's density used as a prior.** Zhang et al.
  2023 list other measured M-types, but no class distribution.

## 0.13.1 - 2026-11-10 — data contract unchanged (**1.11.0**)

**Eighteen General_Research candidates: the comments now say which numbers
are estimates, and cite what they can be compared with.** No value, column or
output changes.

- **rc-344, rc-345: the CI and CM silicate splits are estimates.** King et
  al. (2015) report Orgueil and Ivuna by volume, not by weight as the module
  said: phyllosilicate is 0.988 and 0.976 of the two measured silicates, against
  the model's 0.95. Murchison (Lee & Lindgren 2016, Table 4) gives 0.756 by
  volume against the CM model's 0.85. Neither figure was converted to a mass
  share, and one sample does not set a class value.
- **rc-418: the CI 70 / 30 pyrrhotite-to-pentlandite split is an estimate.**
  Harrison et al. (2025) find CI sulfide mostly pyrrhotite with rare
  pentlandite, and give no ratio.
- **rc-368: the 37 ppm PGM baseline is a model assumption.** It was described
  as "a mean iron-meteorite figure", which no source supports. Cannon et al.
  (2023) give a measured iron-meteorite median of 40.78 ppm and a 10th–90th
  percentile range of 14.70–107.86 ppm. Those figures cover the six PGMs
  without Au, so they cannot replace a baseline that includes Au.
- **rc-369: the differentiated classes' PGM factors are scenarios.** Cannon et
  al. say no remote method places an asteroid within that distribution.
- **rc-386: the M albedo now cites a comparator.** NEOWISE's Tholen M median is
  0.125 (n = 33, SD 0.037; Mainzer et al. 2011), within the spread of the
  catalog's 0.133 (n = 139), so 0.133 stays.
- **rc-367: the C row's 0.15 ice fraction stands for bound water.** The
  returned Ryugu sample holds 6.84 wt% H2O, mostly structural OH (Yokoyama et
  al. 2023). One body does not give a class mean, so the 0.15 stays.
- **rc-343: the D, Z and P accessory amounts get two comparators.** Izawa et
  al. (2010) find Tagish Lake's lithologies span magnetite 6–17 wt%. Schrader
  et al. (2024) point-count one carbonate-rich sample by volume. The 5 / 3 / 3
  wt% amounts stay unsourced.
- **Ten value reviews are annotated, and the values stay.** Each number now
  sits beside the comparator that questions it:
  - **rc-334:** B ice is 0.20, but Bennu's hydrogen allows at most 0.085 as
    water.
  - **rc-350:** K carbon is 0.08, against 0.3–1.8 wt% C for CV chondrites.
  - **rc-384:** the D, Z, P and T soluble-organic share is 0.60, against ~2%
    in one Tagish Lake chip.
  - **rc-353:** T borrows Tagish Lake's carbon, but large T-types look more
    like CI.
  - **rc-346:** the X-complex silicate fractions have no source.
  - **rc-351, rc-348, rc-352:** the A, R and O silicate splits have one
    spectral comparator each.
  - **rc-419:** the Sa, Sr and Sv leans are labelled scenarios.
  - **rc-380:** the CM sulfide split sits beside ALH 83100's 43 / 57 by
    volume.

  No source gives a like-for-like replacement for any of them. They remain open
  in General_Research.

## 0.13.0 - 2026-11-04 — data contract **1.11.0**

**Thirteen General_Research candidates: a value now travels with what qualifies
it, and an identity survives its spelling.** Every one was shown on synthetic
rows. No published release has been rebuilt, so how many real rows move is not
known, and `data-2026-10-21b` is unchanged. The next `data-*` build carries all
of this, two new columns (`orbit_provider`, `element_epoch_timescale`) and a
`rejected_rows` that means something else.

- **rc-268: designations are read by grammar before a leading number.** "1999
  Kw4" became number 1999 (Hirayama) instead of 1999 KW4 (66391 Moshup), and
  "3568 ASCII" stayed a whole string that joined nothing. A year of 1800-2099
  with valid provisional letters, or a survey designation, is normalised in any
  case first; an all-capital or lower-case numbered name must be letters alone,
  three or more; "(N)" is a number outright. Anything else stays as it came.
- **rc-258: a duplicate no longer lends a sigma.** A preferred 1e13 kg with no
  sigma took the 1e16 of a 1e18 kg row, and the sigma screen then refused the
  mass. A measured value's sigma and provenance now come from the row that
  supplied the value; a group with no value has no sigma.
- **rc-269, rc-270: an orbit is one record.** SsODNet's elements now keep their
  epoch (`element_epoch_jd`), and `element_epoch_timescale` carries each
  source's own label, never a conversion: TDB for JPL, blank for SsODNet unless
  ssoBFT has the column (its ssoCard gives TT for Ceres). No element fills a
  gap beside another source's epoch: a row takes a source's orbit whole if it
  has none, or if its own is incomplete and the source's is complete, and
  otherwise what it lacks stays missing. `orbit_provider` says whose it is.
- **rc-259: NEOWISE fits are pooled once, from the raw fits, after re-keying.**
  `fetch_neowise` now returns one row per fit. Combining twice used a scatter-
  inflated sigma as a weight: fits of 10, 12 and 14 km at +/- 1 km, two under
  one alias, gave 12.5 rather than 12, 13% in mass.
- **rc-271: `min_diameter_km` judges the final diameter.** It moved out of
  `validate_and_filter` into the new `apply_final_gates`, after enrichment,
  which can move a diameter either way. **A caller of `validate_and_filter`
  alone no longer gets the floor.**
- **rc-260: infinity is no measurement.** Non-finite source values are refused
  before they can pick a provider or reach a screen and are named in
  `<stem>_screened_out`; validation refuses a non-finite diameter or semi-major
  axis by name; `apply_final_gates` rejects a diameter, mass or density computed
  to one, and the release gate checks all of them and a NaN density beside a
  mass and a diameter. A missing estimate stays missing.
- **rc-257: a dropped mass takes its sigma with it.** The derived mass that
  replaced it kept the rejected measurement's sigma. The release gate now
  refuses a mass sigma beside a mass that was not measured.
- **rc-272: one list of what "no class" looks like.** `-`, `nan`, `None` and the
  rest of `_BLANK_CLASSES` passed strict mode and, in `spectral_type_tholen`,
  blocked the albedo fallback. The raw cell is kept.
- **rc-283: the albedo ceiling is a quality policy.** The value and every
  result are unchanged: 1 or more is still screened, as what a fit at its
  ceiling looks like. It is no longer called physically impossible, since
  Enceladus measures 1.04 +/- 0.15, and an H-only size bound is described as
  conditional on it.
- **rc-229: the manifest's `rejected_rows` counts bodies.** It was the number of
  rows in the per-reason log: 3 in releases that dropped 273 and 267 bodies. The
  README row for `rejected_entries.csv` now says what the file holds.
- **rc-237, rc-256 (docs):** eleven unreviewed `sigma_*` fields, not nine; the
  mass identity carries its factor of 1e12.

## 0.12.0 - 2026-10-21 — data contract **1.10.0**

**The owner's calls on four more General_Research candidates, and two more
spacecraft volumes.** Two of the four move numbers.

- **rc-075: D, Z, T and P carry Tagish Lake's carbon, 0.04, not a comet's
  0.25–0.30.** `mineralogy.py` already read these classes' accessories from
  Tagish Lake, the proposed D-type analogue; its carbon is 4.11 ± 0.12 and
  4.13 ± 0.12 wt%, and Tarda's, the other C2-ungrouped, 3.65–3.78 (Glavin et
  al. 2025, Extended Data Table 1, re-read from the page), and Hiroi et al.
  2001 say "4 to 5 wt.%". 0.04 is the hydrated C complex's value since 1.5.0.
  The comet end-member (67P dust ~45 wt% organic-like matter) is what these
  rows no longer follow. T has no meteorite of its own and takes the D-types'
  reading. X and Xc, the mass-weighted mixture of P, M and E, follow P: 0.08
  to 0.02. The organics/IOM split of that carbon (0.60 / 0.40) has no source
  and is unchanged, now listed so.
- **rc-013, declined: D and P ice stay at 0.25 and 0.15.** 67P's 28–52 wt%
  bulk water is a comet's interior; JWST's spectra of the Lucy Trojans (Wong
  et al. 2024) show no surface water ice and model it depleted to ~10 m, so
  the ice within a miner's reach is near zero. The header says why, and that
  the same paper suggests the P-like Trojans hold more subsurface ice than
  the D-like ones, the reverse of these rows; nothing measures either.
- **rc-076, value kept: the C row's 0.01 metal is a ceiling.** Under the
  repo's own pairing (C with CM), Howard et al. 2011 do not contradict it;
  only the CI samples (Ryugu, Orgueil, Ivuna), with no metal grains, argue
  for ~0. The C row's notes now say 0.01 is an upper bound.
- **Vesta and Bennu take their mission volumes** (`merge.SHAPE_MODEL_VOLUMES`,
  as Eros since 1.9.0). Both read from the papers here, both CC BY:
  - Vesta, (7.49 ± 0.01) × 10⁷ km³ from Dawn's SPC shape (Park et al. 2025,
    p. 830): 522.99 ± 0.23 km and 3.458 g/cm³; JPL SBDB quotes 522.77 ± 0.1
    and 3.460 ± 0.005 from the same paper. SsODNet's 525.4 km is Russell et
    al. 2012's mean diameter, which gave 3.41.
  - Bennu, 0.061354 ± 0.00006 km³ from the OLA shape (Daly et al. 2020,
    Table 1): 0.48934 km and 1.195 g/cm³, against Daly's 1194 ± 3. JPL's
    0.48444 km is twice Daly's average radius, not the equal-volume sphere,
    so the test checks density, not JPL's diameter.
  `tests/test_physics.py` and `tests/test_traps.py` hold all of it, and were
  shown to fail with Vesta's entry removed and D's carbon put back.

**Predicted against `data-2026-10-21`** (this code's tables applied to that
release's `comp_class`; the volumes to its masses):

- `comp_carbon_fraction`, `comp_phases` and `comp_phases_detailed` move on
  **40,394 bodies**: D 28,352, X 6,899, P 5,051, T 51, Z 35 and Xc 6. No other
  `comp_*` number moves; `comp_pgm_enrichment` on none.
- `comp_notes` (text) moves on **1,031,420 bodies**: the 997,931 C bodies
  (rc-076's sentence) and the D, P, T and Z bodies above.
- **Vesta**: `diameter_km` 525.4 to 522.991 (−0.458%), `diameter_sigma_km`
  0.2 to 0.233, provider `shape model`, `density_gcm3` 3.4106 to 3.4579
  (+1.39%). **Bennu**: 0.488 to 0.489345 (+0.276%), sigma 0.019 to 0.00016,
  density 1.2047 to 1.1948 (−0.82%). Masses unchanged. In
  `tools/density_evidence.py` the V row's weighted mean goes 3.41 to 3.46 and
  B's 1.21 to 1.20; no row fails.
- Nothing else, apart from what the live sources change between builds.

**Published as [`data-2026-10-21b`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-10-21b)**,
built from `6915077` (the `b` because 1.9.0 already holds `data-2026-10-21`):
1,575,889 bodies, `tools/audit_catalog.py` with nothing impossible, the
parquet's and `taxonomy.json`'s sha256 as the manifest says,
`tools/albedo_tables.py` finds no table stale, and `tools/density_evidence.py`
fails no row. Against `data-2026-10-21`, compared by value at 1e-12 relative,
**exactly what the above predicts**:

- `comp_carbon_fraction`, `comp_phases` and `comp_phases_detailed` moved on
  the 40,394 bodies, in the predicted classes and counts, and on no other;
  every row equals the tables. `comp_pgm_enrichment` moved on none.
- `comp_notes` moved on the 1,031,420 bodies: C 997,931, D, P, T and Z.
- Vesta and Bennu moved to the predicted values, to the digit (522.991 km,
  3.4579; 0.489345 km, 1.1948, both `shape model`), and in
  `tools/density_evidence.py` only the V and B rows moved, as predicted.
- Nothing else: the same day's sources gave the same 1,575,889 bodies, and no
  other column moved on any of them.

---

## 0.11.0 - 2026-10-21 — data contract **1.9.0**

**Five of General_Research's revision candidates, applied.** Each was
re-checked here before it moved anything. Four of them move numbers.

- **rc-174: Eros's density is NEAR's, 2.67, not 2.34.** A mass is published
  beside its own source's diameter (1.4.0), and for Eros that source,
  ssoBFT, pairs NEAR's mass with a 17.6 km diameter it attributes to Thomas
  et al. 2000. That diameter is not the sphere of NEAR's volume, so the
  catalog's density was 12% low for the one asteroid with both a spacecraft
  mass and a spacecraft shape. New in `merge.py`: `SHAPE_MODEL_VOLUMES`, a
  cited table of shape-model volumes whose bodies take the diameter of the
  equal-volume sphere, provider `shape model`. Eros's 2503 ± 25 km³
  (Yeomans et al. 2000) makes 16.846 ± 0.056 km and 2.67 g/cm³; JPL SBDB
  gives 16.84 ± 0.06 and 2.67 ± 0.03, the second route. Only Eros is listed.
  Against JPL's densities the release has Ceres, Ryugu, Ida, Itokawa,
  Lutetia, Mathilde and Didymos within JPL's uncertainty, and Vesta (−1.4%)
  and Bennu (+0.9%) just outside it, which are candidates for the table.
  `tests/test_physics.py` holds Eros at 2.67 and gets 2.34 back with the
  entry removed.
- **rc-140: the chondritic classes' PGM factor is computed, not 1.0.**
  `PGM_ENRICHMENT_BY_TYPE` called its ~37 ppm baseline "chondritic", and its
  own warning said that was wrong: PGMs are siderophile, so a chondrite's
  little metal holds nearly all of its bulk PGM. The S complex, Q, K and L are
  now CI bulk PGM + Au over the class's metal fraction, over the baseline:
  3.438 ppm (Lodders 2010 Table 2; Lodders & Palme 2009 Table 1 gives the same
  seven values; both re-read from the PDFs) makes **S complex and Q 1.55**
  (57 ppm in 0.06 metal), **K 1.16** (43 ppm in 0.08) and **L 1.86** (69 ppm
  in 0.05). Second route: Kargel's (1994) LL-chondrite metal, 50–220 ppm,
  holds the S figure. The candidate proposed 1.48 / 1.11 / 1.78 on the six
  PGMs alone (3.29 ppm); Au is added because the baseline and the metals the
  factor multiplies both include it. First-order, as the header says: CI is
  not an ordinary chondrite or a CV. The C complex stays at 1.0, its metal
  being near zero and disputed (rc-076).
- **rc-172: K's alloy goes back to the octahedrite nickel-iron meant.** 1.8.0
  gave K taenite 0.60 / kamacite 0.40, ~20.6 wt% Ni at the nominal alloys,
  with no source for the ratio (the module said so). The 1.8.1 rule, no
  source means no change, now covers K too: kamacite 0.89, taenite 0.11.
  `tests/test_mineralogy.py` holds K to 9 ± 0.2 wt% Ni with the rest, and
  fails with the old split planted back. The sulfide ratios and the CAI oxide
  fractions remain unsourced and unchanged; the candidate's other half, to
  cite King et al. 2015 and Howard et al. 2010/2011 for them, waits on those
  papers being read.
- **rc-173: E's fallback albedo is re-anchored, 0.5828 (n=32) to 0.5964
  (n=37).** `derive.py` documented the drift since data-2026-09-26 without
  resolving it; on data-2026-09-29c `tools/albedo_tables.py` and a separate
  recount both give 37 measured E-types at median 0.5964, and E was the only
  table entry more than 0.005 off.
- **rc-085: the D, Z and P accessory amounts are listed as unsourced.**
  Hiroi et al. 2001 stays as the source for Tagish Lake as the D-type
  analogue, and so for which accessories those classes carry. It gives no
  modal abundances, and Brown et al. 2000, to which it defers, is
  qualitative, so magnetite ~5, sulfide ~3 and carbonate ~3 wt% join
  `mineralogy.py`'s WHAT HAS NO SOURCE. No value moves.

**Predicted against `data-2026-09-29c`** (by applying this code's tables to
that release's `comp_class`):

- `comp_pgm_enrichment` moves on **514,719 bodies**, from 1.0: 506,172 to
  1.55 (S 502,995, Q 1,961, Sq 861, Sv 119, Sa 104, Sl 59, Sr 41, Sk 32),
  5,953 L to 1.86 and 2,594 K to 1.16.
- `comp_phases_detailed` moves on the **2,594 K bodies** only: kamacite
  0.032 to 0.0712, taenite 0.048 to 0.0088 of the body.
- **One body** sizes off E's fallback, 745311: `albedo_assumed_for_diameter`
  0.5828 to 0.5964, `diameter_km` 0.088057 to 0.087047 (−1.147%, D ∝ p⁻¹ᐟ²)
  and `estimated_mass_kg` 1.144e9 to 1.105e9 (−3.401%).
- **Eros**: `diameter_km` 17.6 to 16.846, `diameter_sigma_km` 1.2 to 0.056,
  `diameter_provider` SsODNet to `shape model`, `density_gcm3` 2.3426 to
  2.6716; mass and the diameter spread unchanged. In
  `tools/density_evidence.py` the S row's weighted mean goes 2.34 to 2.67
  and its median 2.59 to 2.67 (Eros carries the weight of its tiny sigma),
  against the class estimate of 2.70; no row fails either way.
- Nothing else, apart from what the live sources change between builds.

**Published as [`data-2026-10-21`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-10-21)**,
built from `9d971b5`: 1,575,889 bodies, `tools/audit_catalog.py` with nothing
impossible and all five reference bodies `measured` (Eros at 16.846 km,
`shape model`, 2.672 g/cm³), the parquet's and `taxonomy.json`'s sha256 as
the manifest says, `tools/albedo_tables.py` finds no table stale (E committed
0.5964, catalog 0.5964, n=37), and `tools/density_evidence.py` fails no row
(S: weighted mean 2.67, median 2.67, against 2.70). Against
`data-2026-09-29c`, compared by value at 1e-12 relative, **exactly what the
above predicts**:

- `comp_pgm_enrichment` moved on 514,719 bodies whose class did not, in the
  predicted classes and counts, and on no other; every row equals the table.
- `comp_phases_detailed` moved on the 2,594 K bodies whose class did not,
  and on no other; `comp_phases` on none.
- 745311 and Eros moved to the predicted values, to the digit.
- Everything else is the live sources: 7,007 bodies JPL added and none gone,
  ~1,000 orbit refits, and 141 other diameter and mass changes, every one
  beside a moved H, albedo, class or orbit (141 H revisions; 2059
  Baboquivari among them, now sized off JPL's own 2.12 km and 0.15). One of
  them, 2026 SJ7, was reclassified C to S by its source, which is the 1
  extra row in each of the two `comp_*` counts above.

---

## 0.10.1 - 2026-09-29 — data contract **1.8.1**

**No source means no change: the unsourced classes' metal is put back.** 1.8.0
gave every class whose metal has no meteorite analogue (the C complex, P, D,
Z, T, A, R, O and L) pure kamacite, at ~6.5 wt% Ni, where the coarse column's
"nickel-iron" had always meant an iron meteorite's ~9%. A consumer valuing
nickel then read those classes **6 to 12% poorer at a terrestrial market**
(measured by economicspace on its valuation functions, O-type the worst) for
a choice nothing supports. They now take `_ALLOY_OCTAHEDRITE`, kamacite 0.89
and taenite 0.11, which is that alloy.

Pure kamacite stays where a source says so: E and Xe (enstatite-meteorite
metal is low-Ni kamacite, Keil 1968 and 2010) and V (eucrite metal is nearly
Ni-free, Mittlefehldt 2015). The ordinary chondrites, M/Xk and K are
unchanged. `comp_phases` is unchanged, as in 1.8.0.

`tests/test_mineralogy.py` now holds every unsourced class's metal to 9 ± 0.2
wt% Ni at the nominal alloy compositions, and was proved by planting A back
at pure kamacite. `data-2026-09-29b`, the one 1.8.0 release, stays published
and is superseded.

**Published as [`data-2026-09-29c`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-29c)**,
built from `9143185`: 1,568,882 bodies, `tools/audit_catalog.py` clean with
all five reference bodies `measured`, `tools/albedo_tables.py` finds no table
stale, and `tools/density_evidence.py` fails no row and recounts the X split as
committed. Against `data-2026-09-29b`, **exactly one column moved,
`comp_phases_detailed`, on the 1,048,389 bodies of the unsourced classes and
the X mixtures**; not one other value differs, to the last bit.

---

## 0.10.0 - 2026-09-29 — data contract **1.8.0**

**The alloy and the sulfides are resolved into the minerals they are.**
`comp_phases` stops at two family names: "nickel-iron" for every class's
metal, and "troilite" for every sulfide. Neither is one mineral, and the
difference is worth money: siderophile metals ride with nickel, so an
LL-leaning chondrite's Ni-rich metal carries more platinum per kilogram than
an iron meteorite's, and a CI chondrite's nickel sits in pentlandite, not in
metal at all.

**New column `comp_phases_detailed`**, beside `comp_phases`, which is
**unchanged**: identical on all 32 class/phase pairs of `data-2026-09-29`. It
is a refinement of it, by two new tables in `mineralogy.py`:

- `PHASE_DETAIL`: per class, a `comp_phases` entry divided into finer phases
  as shares that sum to one, so each entry adds back from its detail.
  - **nickel-iron** becomes **kamacite**, **taenite** and **tetrataenite**
    (ordinary chondrites, 0.55 / 0.38 / 0.07, LL-leaning), kamacite, taenite
    and **cohenite** (M and Xk, 0.88 / 0.11 / 0.01, an octahedrite), taenite
    and kamacite (K, oxidised CV), and kamacite everywhere else. It is gone
    from every detailed row.
  - **troilite** becomes **pyrrhotite** and **pentlandite** in the C complex,
    P, D, Z, Cgh and K, and troilite with **niningerite**, **oldhamite** and
    **daubreelite** in Xe and E. The ordinary chondrites', irons' and the
    rest's stays troilite, which is what it is there.
- `DETAIL_ACCESSORIES`: phases new to the residual, **merrillite** 0.004 and
  **chlorapatite** 0.002 in the S complex and Q, and **perovskite** and
  **hibonite** beside K's and L's spinel. They fit inside what the coarse
  fractions and 1.7.0's accessories leave.

X and Xc are derived as the P/M/E mixture, a parent's split weighted by how
much of that parent each member brings. Thirteen phases join `PHASE_GROUP`.
Sources: Jarosewich 1990 for the metal, King et al. 2015 and Howard et al.
2015 for the CI/CM sulfides, Keil 1968 and 2010 for the enstatite sulfides,
Jones et al. 2014 for the phosphates; every sulfide ratio, the K alloy split
and the CAI oxide fractions have none, and the module says so. The alloy
compositions themselves (Ni, PGMs) belong to whoever prices them.

`taxonomy.json` carries the two new tables; `reference/mineral_phases_detailed.csv`
renders them, one row per class and detailed phase with the `comp_phases`
entry it refines. `tests/test_mineralogy.py` holds the add-back of every
entry (1e-15), the group sums, the residual bound, the X mixture, that
nickel-iron is gone, that S-type metal is Ni-richer than M-type, and plants a
wrong split to prove the check fails.

**Published as [`data-2026-09-29b`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-29b)**
(the `b` because `data-2026-09-29` was taken that morning), and superseded the
same day by `data-2026-09-29c`; see 0.10.1. Built from `d30a34f`: 1,568,882
bodies, audit clean. Against `data-2026-09-29`: one new column,
`comp_phases_detailed`, missing only on the 4 Unknown-class bodies, and **no
`comp_*` column moved on any of the 1,568,748 bodies the two share**; 134
bodies JPL added, none gone, 82 orbit refits and 9 H revisions.

**74,414 diameters and 124,109 masses differ in the LAST BIT between the
two builds**, median 2.2e-16 relative; only the 9 H-revised bodies move by
more than 1e-12. Both builds ran on GitHub's hosted runners with the same
Python 3.12.14, numpy 2.5.3, pandas 3.0.6 and pyarrow 25.0.1, eleven hours
apart, and `data-2026-09-29c`, built three hours after `-29b`, differs from it
in nothing but the column 0.10.1 changed. The likeliest cause is the runner's
CPU, since numpy picks its SIMD float kernels per CPU and the hosted runners
are not one CPU; that is an inference, not a measurement. It is not data, and
it is why two releases are compared by value with a tolerance, never by hash.

---

## 0.9.0 - 2026-09-29 — data contract **1.7.0**

**Every row now says which minerals its composition is made of, and how much
of each.** The four coarse fractions let a consumer sell "silicate" but not
the olivine and plagioclase in it, "metal" but not the phosphide in it, and
nothing at all of the troilite, magnetite or carbonate sitting in the residual
the four leave. The `minerals` list named those phases without quantities.

**New column `comp_phases`**: a JSON object of mass fractions by mineral, read
off the same `comp_class` row as every other `comp_*` column, missing for
Unknown. The tables are in the new `asteroid_catalog/mineralogy.py`, exported
from the package, written into each release's `taxonomy.json`, and rendered as
`reference/mineral_phases.csv`.

**No existing column moves.** Within each coarse group the table holds SHARES,
so the phases add back to the coarse fraction exactly; the accessory phases
(troilite, magnetite, chromite, ilmenite, spinel, carbonates) are absolute
fractions carved out of the residual and never exceed it. X and Xc are derived
as the P/M/E mixture, as their other fields are. Twenty phases in all;
`PHASE_GROUP` is the vocabulary, and a row naming anything else fails the
suite.

| analogue | classes | source |
|---|---|---|
| ordinary chondrite (L/LL) | S, Sq, Q; Sa, Sr, Sv, Sk, Sl lean toward their neighbour | Dunn et al. 2010, XRD modal abundances |
| CI chondrite | B, C, Cb, F | King et al. 2015 (Orgueil, Ivuna) |
| CM chondrite | Cg, Ch, G | Howard et al. 2015 |
| IOM vs soluble organics | the C complex's carbon, 0.70 / 0.30 | Alexander et al. 2007 |
| enstatite chondrite / aubrite | Xe / E | EH and aubrite modes |
| iron / mesosiderite | M, Xk: 1.5% of the metal as schreibersite | bulk P of the common iron groups |
| HED | V: chromite and ilmenite ~1% each | Mittlefehldt 2015 |
| CV/CO | K, L: spinel as the CAI oxide | Sunshine et al. 2008 for L |
| comet ices | D, Z, P, T: H₂O 0.892 / CO₂ 0.102 / NH₃ 0.006 by mass | Rubin et al. 2019 (67P, ROSINA) |
| Tagish Lake | D, Z, P accessories | Hiroi et al. 2001 |

A, R and O, T's split, and the S sub-class leans have no source, and the
module says so. `tests/test_mineralogy.py` holds the group sums (to 1e-12),
the residual bound, the X mixture, the JSON round trip and byte order, and
plants a wrong share to prove the sum check fails.

**Published as [`data-2026-09-29`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-29)**,
the first 1.7.0 release: 1,568,748 bodies, built from `ff0812f`, audit clean
with all five reference bodies `measured`, every asset's sha256 as its
manifest says, `tools/albedo_tables.py` finds no table stale, and
`tools/density_evidence.py` passes every row it can test and recounts the
X split exactly as committed. Against `data-2026-09-27`, exactly what the
above predicts: one new column, `comp_phases`, missing only on the 4
Unknown-class bodies, and **no `comp_*` column moved on any of the 1,568,641
bodies the two share**. Apart from that, 107 bodies JPL added, none gone, 102
orbit refits, and 19 H revisions that moved those bodies' H-derived diameter
and mass.

---

## 0.8.0 - 2026-09-27 — data contract **1.6.0**

**The X complex is split by albedo, and every class density now answers to a
second route.** The evidence registry in
[General_Research](https://github.com/loggger101/General_Research) had
opened eight revision candidates against this repo (rc-001, -002, -007,
-012, -013, -014, -045, -046). Each was re-checked against the paper itself
(or Crossref, or the live service where the paper is not to hand), and
against the masses `data-2026-09-26b` publishes. That found the X complex
treated as one population when it is two.

**X and Xc, by albedo.** Tholen's E, M and P share one featureless spectrum
and differ in albedo; by convention an X-type with a measured albedo is a P
below p_V 0.10, an M from 0.10 to 0.30 and an E above (Fornasier, Clark &
Dotto 2011, p. 5). Until now a body labelled X or Xc read one row whatever its
albedo: 3.30 g/cm³ and 25–30% metal, for bodies 58% of which have P-type
albedos. Three routes agree that the albedo separates them:

- Berthier et al. (2023, Fig. 5): X-complex densities are bimodal, the P
  sub-class (mean p_V 0.044) below 2 g/cm³ and M (0.129) above.
- The release's own masses: the X-complex bodies known to 20% have a median
  of 1.44 below p_V 0.10 (N=15) and 3.45 from 0.10 to 0.30 (N=17).
- The cuts reproduce JPL's own Tholen labels: 80 of the 83 bodies it types E,
  M or P that carry an albedo in the release fall in the bin their label names.

So a body whose class resolves to X or Xc (X, Xc, and sub-types such as Xn or
Xt) and which has a **measured** albedo takes its composition from the P, M
or E row. `spectral_type` keeps the source's label; the new column
**`comp_class`** names the row every body's `comp_*` columns were read from
(D past 5.5 AU as before, P/M/E for a split X). A body with no albedo keeps
the X or Xc row, which is now the **mixture** of the three, weighted as the
bodies with that label and an albedo divide (X 58/37/4% P/M/E, Xc 54/36/9%;
`taxonomy.X_SPLIT_COUNTS`): the density by count, the fractions and PGM
factor by mass. A test recomputes both rows from P, M and E.

Measurements are still judged by the label. P's group is carbonaceous, with a
3.6 g/cm³ ceiling, but which of P, M or E a body is is this package's
inference, and an inference is not grounds to refuse a measured mass or
density; they stay screened against the X-complex's 5.0.

| class | was | now | routes that agree |
|---|---|---|---|
| X (no albedo) | 3.30 g/cm³; metal 0.30, silicate 0.50, carbon 0.05, ice 0; PGM 1.5 | 2.29; 0.33, 0.44, 0.08, 0.05; PGM 2.0 | the mixture of P, M and E; Carry (2012) averages X at 1.85 ± 0.81; the CV chondrites Carry pairs X with are 2.79, which 3.30 exceeded and 2.29 does not |
| Xc (no albedo) | 3.30; 0.25, 0.35, 0.20, 0; PGM 1.2 | 2.37; 0.32, 0.47, 0.08, 0.04; PGM 2.0 | the mixture; 1.5.0's 3.30 rested on Carry's two Xc-types, one of them Hestia at his lowest confidence rank, whose SsODNet mass (nine solutions, 2001–2026) now gives 1.11 ± 0.31, not 5.81; the five Xc-types the release has masses for to 20% run 1.02–2.08 |
| P | 1.80 | 1.20 | the P-types with a published density average 1.16 ± 0.26 (87 Sylvia 1.39 ± 0.08, Hanuš et al. 2017; 617 Patroclus 0.88 ± 0.17, Carry 2012; 223 Rosa 1.2 ± 0.5, Kretlow 2022), weighted mean 1.30; Kretlow calls ~1.3 typical of P; SsODNet's five Mahlke P-types known to 30% run 0.86–1.51. 1.80 was above the P-types' mean + 2σ (rc-007) |
| Q | 3.00 | 2.70 | Q is an unweathered S surface with S's analogue, so S's value; 3.00 implied less macroporosity than S (12% against 20%) although Q-types are the smaller bodies (median 1.37 km against 1.79), and was denser than all nine Q-type NEAs with Yarkovsky densities (median 1.47, at most 2.79; Dziadura et al. 2023) |
| S, Q | `notes` | + the small-body caveat | sub-km S-type NEAs have a Yarkovsky median of 1.37 over 23 bodies (rc-045, rc-046) |
| M, Xk | `notes` | Psyche 3.8–4.2 | Siltala & Granvik (2021) 3.88 ± 0.25; Farnocchia et al. (2024) 4.17 ± 0.15 (GM 1.601 km³/s² over their 5.75 × 10⁶ km³ reproduces it); SsODNet's 4.14 in the release |

**What moves**, counted on `data-2026-09-26b`: `density_gcm3` and
`estimated_mass_kg` for the 17,237 bodies whose density is the class estimate
and whose row changed:

| was | now | bodies | density × |
|---|---|---|---|
| X | P / M / E / X (no albedo) | 4,717 / 3,011 / 348 / 6,898 | 0.364 / 1.182 / 0.970 / 0.694 |
| Xc | P / M / E / Xc (no albedo) | 25 / 25 / 6 / 6 | 0.364 / 1.182 / 0.970 / 0.718 |
| P (and Pd) | P | 244 | 0.667 |
| Q (and Qv, Qo, Qw) | Q | 1,957 | 0.9 |

A net −4.7 × 10¹⁹ kg, 0.06% of the catalog's mass. Every `comp_*` column of
the 15,092 X and Xc rows (`comp_pgm_enrichment` included: 1.0 for P, 2.0 for M
and the no-albedo rows, 1.5 for E); `comp_density_est_gcm3` and `comp_notes`
for P and Q; `comp_notes` for S (502,673 rows), M and Xk; and `comp_class`,
new, in every row. No diameter, albedo, class or source moves: none of these
bodies has a diameter re-derived from its mass.

**Published as [`data-2026-09-27`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-27)**,
the first 1.6.0 release: 1,568,641 bodies, built from `1e772e0`, audit clean
with all five reference bodies `measured`, every asset's sha256 as its
manifest says, `tools/albedo_tables.py` finds no table stale, and
`tools/density_evidence.py` passes every row it can test and recounts the
split exactly as committed. Against `data-2026-09-26b`, exactly what the
above predicts: density and mass moved for 17,237 bodies (4,742 to P ×0.364,
3,036 to M ×1.182, 354 to E ×0.970, 6,898 X ×0.694 and 6 Xc ×0.718 with no
albedo, 244 P ×0.667, 1,957 Q ×0.9), −0.0598% of the catalog's mass; no
albedo or class moved. Apart from that, 782 bodies JPL added, none gone, and
5 H-derived diameters that moved with JPL's revised H.

**Declined, with the evidence recorded** (`taxonomy.DENSITY_EVIDENCE`):

- **K 2.50** (rc-001 proposed ~3.5). The 3.5 is one large body, Eunomia,
  which other catalogs class S. The CV/CO analogue (bulk 2.79/3.03, Carry 2012
  Table 2) at an S-type's 16–20% macroporosity gives 2.2–2.5, and the one small
  K-type measured, 2100 Ra-Shalom (2.3 km), is 1.28 +0.33/−0.51.
- **L 2.80** (rc-002 proposed ~3.2). Carry's L average is 3.22 ± 0.97 at 50%
  precision, which 2.80 sits within half a sigma of; the two L-types the
  release has masses for to 20%, 12 Victoria 2.73 and 42 Isis 2.62, agree with
  2.80; and SiMDA's median, 4.95, is above the carbonaceous ceiling, so the
  masses behind it are ones `physics.py` would refuse for an L-type.
- rc-012 (Cb/Xc metal), rc-013 (D/P ice) and rc-014 (C-complex water as
  structural) need a class-to-meteorite mapping or an end-member choice no
  source makes; unchanged.

**New: three routes to each class density, each re-runnable.**

- `taxonomy.METEORITE_ANALOGUE_GCM3`: the bulk density of each class's
  meteorite (Carry 2012 Table 2, from laboratory measurements). No asteroid is
  denser than the rock it is made of, so
  `test_no_class_is_denser_than_its_meteorite` holds every estimate at or under
  it, a bound independent of every asteroid mass. The implied macroporosities
  read like the spacecraft ones: S 20% against Eros's 21%, C-complex 33–44%
  against Bennu's 40 ± 10% (Chesley et al. 2014). Ships in `taxonomy.json`.
- `tools/density_evidence.py <catalog>` applies `DENSITY_EVIDENCE`'s rule
  (never above mean + 2 SD) to the masses a built catalog carries, grouped by
  the row each body's composition is read from, and recounts the X/Xc split.
  On `data-2026-09-26b`, with the split, every row it can test passes (S, Ch,
  C, P, M, B, Cb, Sl, Xk, Xe); before it, Xc failed.
- `DENSITY_EVIDENCE` gains P (`measured`, recomputed from its bodies by a
  test), Q, and second routes: Bennu 1.26 ± 0.07 from its Yarkovsky drift
  (Chesley et al. 2014) beside the spacecraft's 1.190 ± 0.013; Psyche by three
  methods; Eros from NEAR's shape volume, 2.67, beside Carry's 3.00 (the same
  mass over a sphere of the 16.2 km mean diameter).
- The 1329 km constant has three routes: the V_sun derivation, the IRAS
  survey's own Eq. (31), 10^3.1236 = 1329.2 (read off the page image of
  Fowler & Chillemi 1992; now a test), and SsODNet's Eq. (5) (Berthier et al.
  2023), so the ssoBFT albedos this catalog merges used it too.
- Hydrated C-complex carbon 0.04 has five sources that agree: CI 3.5–3.9 wt%
  (Pearson et al. 2006) and 3.48 (Lodders 2010 Table 2), Bennu 4.5–4.7
  (Lauretta et al. 2024; re-measured by Glavin et al. 2025), Ryugu 4.63 ± 0.23
  (Yokoyama et al. 2023, as General_Research read it; not re-read here).
- The PGM caveat gains a second route: CI's bulk PGM, 3.29 ppm (Lodders 2010),
  in S's 0.06 metal is 55 ppm, 1.5× the baseline and inside Kargel's LL-metal
  50–220 ppm. Only the X and Xc factors move, to their mixtures.

Also found, and only documented: a measured density is a mass over **a**
diameter, and ssoBFT's best diameter is not always the one the mass paper
used. 433 Eros is 2.34 in the release (SsODNet's 17.6 km), 2.67 on NEAR's
shape volume and 3.00 in Carry (2012), all one mass; 1862 Apollo is 3.70 (a
binary mass from 2014 over a 1.2 km radar diameter from 1981) where SsODNet's
own density is 2.05 ± 0.35; 617 Patroclus is 2.27 (the binary system's mass
over a 106 km diameter) where Carry, on the system's 143 km
volume-equivalent, has 0.88. All are within the limits, so nothing refuses
them; `density_gcm3` and `mass_provider` are where to look.

**Claims corrected, moving nothing**

| where | said | now |
|---|---|---|
| ssodnet.py, pyproject.toml | ssoBFT has "~915" or "244" columns | 266: the file of 2026-09-22 read from its footer, 1,563,708 rows in 7 row groups, and every column the fetcher projects is in it. General_Research R41 counted the same. (Berthier et al. 2023 describe 591 fields at publication.) Resolves the question 0.7.0 left open |
| config.py | SsODNet "by 2026-09-26 ~1.56 M bodies and ~850 MB" | the file of 2026-09-22: 1,563,708 rows, 856 MB |
| taxonomy.py | K: "no small K-type has been measured" | 2100 Ra-Shalom, 1.28 +0.33/−0.51 (Dziadura et al. 2023) |

---

## 0.7.0 - 2026-09-26 — data contract **1.5.0**

**Reference values the literature contradicts are corrected, and every value
that has a source now names it.** An audit of the numbers in the code against
the literature, and of the code's own claims against the published
`data-2026-09-26`, found five table rows that measurements contradict:

| class(es) | was | now | why |
|---|---|---|---|
| Xe, Xk | Xe carried the metal-rich M-type row (0.45 metal, 3.80 g/cm³, PGM 2.0), Xk the enstatite row (0.25, 3.60, 1.5) | swapped; Xe's density 2.90 | 13 of 24 Tholen M-types are Xk (Fornasier et al. 2010), Psyche and Lutetia among them; Xe's 0.49 µm band is the E-types'; and Carry (2012) independently pairs Xe with EH enstatite chondrites. Xe at 2.90: enstatite chondrites' 3.55 bulk (Macke et al. 2010) less macroporosity, and Carry (2012) has Xe at 2.60–2.91 |
| B C Cb Cg Cgh Ch F G | `carbon_fraction` 0.20–0.30 | 0.04 | CI chondrites 3.5–3.9 wt% C (Pearson et al. 2006), Bennu 4.5–4.7 and Ryugu ~4.0 (Lauretta et al. 2024) |
| S Sa Sk Sl Sq Sr Sv Q | `metal_fraction` 0.08–0.20 | 0.06 | the LL/L chondrites the rows name carry 3.56 and 8.33 wt% metal (Jarosewich 1990); 0.15 is H-chondrite metal |
| V | `metal_fraction` 0.05 | 0.01 | eucrites carry trace metal only |
| Xc | `density_est_gcm3` 2.50 | 3.30 | no density known to 20% supports lower than its complex, and the two Xc-types measured that well average 4.86 ± 0.81 (Carry 2012; one of them, Hestia, at his lowest confidence rank) |

**What moves:** `estimated_mass_kg` and `density_gcm3` only for the bodies
whose density is the class estimate, 37 Xe (×0.76), 60 Xk (×1.06) and 62 Xc
(×1.32), 0.013% of the catalog's mass between them; the `comp_*` fraction and
`comp_notes` columns of ~1.0 M hydrated C-complex rows, ~505 k S-complex and
Q rows and ~8 k V rows; every `comp_*` column of the 44 Xe and 74 Xk rows,
`comp_pgm_enrichment` included. No diameter, albedo, class or source moves,
except a diameter re-derived from a measured mass at an Xe, Xk or Xc class
density.

**Published as [`data-2026-09-26b`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-26b)**,
the first 1.5.0 release (`data-2026-09-26` was taken by the 1.4.1 build that
morning): 1,567,859 bodies, built from `ff47bde`, audit clean, every asset's
sha256 as its manifest says, and `tools/albedo_tables.py` finds no table
stale.  Against `data-2026-09-26`, exactly what the above predicts: density
and mass moved for 159 bodies (37 Xe ×0.763, 60 Xk ×1.056, 62 Xc ×1.32),
carbon for 999,051 rows, metal for 513,918 and the PGM factor for 118; no
albedo moved.  Apart from that, 202 bodies JPL added, none gone, and 13
H-derived diameters and masses moved because JPL revised those new bodies'
H and orbit.

**New: the evidence is in the code, and checked.**

- `taxonomy.DENSITY_EVIDENCE` holds Carry (2012)'s class averages over the
  bodies measured to 20%, and named bodies, beside each estimate.
  `test_density_estimates_answer_to_measured_bodies` holds every estimate at
  or under the average + 2σ, and at or over the average − 2σ unless a named
  small body says why (B: Bennu 1.19; Sq: Itokawa 1.9; K: one large body). The
  old Xe row fails it at 3.80 against 2.60 ± 0.20.
- `tools/albedo_tables.py <catalog>` recomputes derive.py's four albedo
  tables with one stated selection rule each, and exits non-zero on drift.
  On `data-2026-09-26` it reproduces 46 of 47 class medians to 0.005 (E has
  grown to n=37, 0.583 → 0.596) and every orbital bin to 0.001, so those
  tables are now a measurement anyone can re-run rather than a comment.
- The 1329 km constant has one definition (`physics.H_DIAMETER_CONSTANT`;
  `derive._H_DIAMETER_CONSTANT` is now the same object), and a test re-derives
  it as 2 AU × 10^(V_sun/5) with V_sun = −26.762 (Pravec & Harris 2007).
- A test holds every class's breakup period under the ~2.2 h observed spin
  barrier, so the spin screen refuses only what theory and observation both
  rule out.
- CITATIONS.md section 3 lists the literature behind every sourced value.
- The `taxonomy.json` release asset carries `DENSITY_EVIDENCE` beside the
  tables, so the evidence travels with every release built from here on.

**Claims corrected, moving nothing**

| where | said | now |
|---|---|---|
| physics.py, README, audit tool | no asteroid measured above ~4.2 g/cm³; M-types "run 3.4–4.2 (Psyche, Kalliope, Kleopatra)" | 22 Kalliope is 4.40 ± 0.46 (Ferrais et al. 2022); 5.0 still clears it by more than 1σ |
| physics.py, README | "of the 32 masses known to 5%, the densest is 3.54 (93 Lydia)" | it is 110 Lydia; in `data-2026-09-26`, 77 masses are known to 5% and the densest are Kalliope 4.18 and Psyche 4.14 |
| derive.py, README | NEOs 1.3–1.8× darker than the belt, beside an example that is 2.4× | 1.4–2.4× |
| physics.py | Trojans' C-complex "most of them P" | almost all labelled C; P is 1.7% |
| physics.py | 4.6 AU "the Hilda/Trojan boundary"; README "a ≥ 4.6" (the code tests >) | a choice in a sparse gap (469 bodies between 4.2 and 5.05 AU); moving it 0.2 AU re-types 59–89 of 23,311 bodies |
| physics.py | H tolerance "~0.75 at the NEOWISE-era worst" | a margin over Pravec et al. (2012)'s 0.4–0.5 mag mean offset; not a measured worst case |
| physics.py | pallasites 4.1–7.8, mesosiderites 3.1–7.2 (unsourced) | a stony-iron lies between its silicate and iron's 7.87 by its metal fraction |
| physics.py | CI grain density 2.43 | 2.42 (Macke et al. 2011) |
| derive.py | 1329 is "the same constant JPL and the MPC use" (unsourced) | the IRAS Minor Planet Survey's, derived by Pravec & Harris (2007) |
| taxonomy.py | the PGM baseline is "chondritic / mean-iron-meteorite" | the two differ: LL metal carries 50–220 ppm (Kargel 1994), 1.4–6× the baseline; the factors are unsourced and flagged as such |
| config.py, ssodnet.py | SsODNet "~1.2 M" rows, "~500 MB" | ~1.56 M (1,563,656 bodies of `data-2026-09-26`), ~850 MB |

Citations added where a number had none: Mainzer et al. (2011) for the 10% and
25% agreement tolerances, Pravec et al. (2012) for H, Pravec & Harris (2000)
and Holsapple (2007) for the spin limit, Buratti et al. (2004) for the albedo
floor, Pätzold et al. (2016), Thomas et al. (2013) and Carry (2012) for the
density floor, Emery et al. (2011) and Gil-Hutton & Brunini (2008) for the
Trojans and Hildas.

**Left alone, on purpose**

- The PGM factors. They have no source, but the known error is on the
  conservative side; replacing them with another guess would not fix that.
- B, Sq and K sit more than 2σ below Carry's large-body averages; each has a
  named reason in `DENSITY_EVIDENCE`, and the test fails if the reason goes
  stale.
- Ice fractions, silicate fractions, and carbon for D, Z, T, P, K and the
  X-complex: no measurement constrains them, and taxonomy.py now says so.
- ssodnet.py quotes 244 columns in ssoBFT, while pyproject.toml and a comment
  say ~915. The IMCCE host did not answer a request for the file's footer
  during this audit, so the count is unresolved.

---

## 0.6.0 - 2026-09-26 — data contract **1.4.1**

**A body's size and its class read "no classification" the same way.**
`derive_missing_diameters` recognised three spellings of an empty class
(`""`, `"nan"`, `"None"`) and `enrich_composition` eight (`"-"`, `"NA"`,
`"<NA>"`, ...).  So a Bus column holding `"-"` blocked the Tholen fallback in
the first and not the second: the body was sized off its orbit bin (p_V 0.066
in the outer belt) and typed by its Tholen class (S: 0.234), a diameter 1.9x
and a mass 6.6x what its own class implies.  Both now read
`taxonomy._BLANK_CLASSES`.  This moves numbers for such bodies, so the data
contract moves; **no row of `data-2026-09-25` is one** (checked against the
published parquet), and on synthetic sources built to contain them only those
rows' `albedo_assumed_for_diameter`, `diameter_km`, `diameter_source` and
`estimated_mass_kg` change.

**Published as [`data-2026-09-26`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-26)**,
the first 1.4.1 release: 1,567,657 bodies, built from `d912cd6`, audit clean,
every asset's sha256 as its manifest says.  Against `data-2026-09-25`: 188
bodies JPL added, none gone, and 19 H-derived diameters and masses moved
because JPL revised those bodies' H and orbit; no body's class, albedo,
density, source list or diameter source changed.

Everything else below moves no number: a full offline build against faked
services writes the same catalog, cell for cell, under pandas 3 and 2.2.

**Bugs fixed**

| where | what went wrong |
|---|---|
| `lookup_asteroid` | under pandas 2, `astype(str)` spells a missing name `"nan"`, so `lookup NA` or `lookup nan` returned ~1.54 M rows of the published catalog; and a blank query returned every row, which the CLI then printed |
| `build_catalog` | never created its output directory (only the CLI did), so a library build fetched everything and then failed writing the CSV |
| `CatalogConfig` | the default `output_dir` and `ASTEROID_CATALOG_OUTPUT_DIR` were read once, at import; set after `import asteroid_catalog`, they were ignored |
| SsODNet | a failed refresh threw away the cached parquet, and the whole source with it; it now falls back to the stale copy, as the MPC links already did |
| NEOWISE async | the wait ceiling counted only sleeps, not polls that may each take `request_timeout`; a relative job URL was used as-is; a refused `PHASE=RUN` was polled for the full ceiling; the session was never closed |
| `asteroid-catalog` | a malformed or missing `--previous` crashed `package` with a traceback; negative `--*-limit` values reached the APIs; `taxonomy m` or `taxonomy Sq2` found nothing; `lookup` printed every match (now 50, `--max-rows 0` for all); a failed `build` left an empty output directory |
| `pyproject.toml` | `license = "MIT"` needs setuptools 77 (PEP 639); the build requirement said 68, which fails on it |
| the tests | nothing kept them off the network; `tests/conftest.py` now refuses every socket connection |

**Documents corrected**: the SsODNet citation (the authors are Berthier,
Carry, Mahlke and Normand, A&A 671, A151; "Vachier" was wrong) with its DOI;
the column is `comp_pgm_enrichment`, not `pgm_enrichment`; the release gate
and section 5 of the README list all the checks that run, including an
albedo below 0.01 and a measured diameter its H cannot fit; the CLI, not
`build_catalog`, is what asks before overwriting; `filter_by_region` selects
on semi-major axis, so its docstring no longer offers it for NEOs, which are
defined by perihelion.

**Also, moving nothing: one copy of each thing.** The package was built by
slicing line ranges out of one 3,338-line module, and every slice kept that
module's whole import header and its own copy of the helpers around it.

| was | now |
|---|---|
| 116 unused imports: the same 13-line header in every sliced module | removed |
| four streamed downloads with a progress bar (JPL, NEOWISE, SsODNet, MPC) | `_http.read_body` / `_http.write_body` |
| "numeric column, or NaN if absent", a dozen times inline | `_frame.numeric` / `flag` / `coerce_numeric` |
| two cache-freshness checks, two identical designation keys | `config._cache_is_fresh`, `designations._designation_key` |
| exact-class-then-root-letter lookup and Bus-DeMeo capitalisation, each in three modules | `taxonomy.composition_entry`, `taxonomy._bus_demeo_case` |
| the CLI's own catalog reader | `query.read_catalog` (still importable from `release`) |
| the version in `pyproject.toml` and `__init__.py` | `__init__.py` only |
| "how to add a source" in three places, each incomplete | `build.py`, ADDING A SOURCE |
| three spellings of "no classification" (`"-"`, `"<NA>"`, ...) | `taxonomy._BLANK_CLASSES` |
| the tests' subprocess environment and tool loader, three copies | `tests/_support.py` |
| `test_reference_export` re-typing the exporter in a subprocess string | it calls `export_reference.export()` |

**`build_catalog` creates its output directory.** Only the CLI did, so a
library call with the default config fetched every source and then failed
writing the CSV.

**No pyarrow, no SsODNet, said loudly and before the download.** The fetcher
used to fall back to reading all ~915 columns, which `pyproject.toml` already
calls worse than failing; pyarrow is a declared dependency.

**A breaking change to the public surface**, which is why the minor version
moves: `CatalogConfig.preview_rows` and `top_n_spectral_types` are removed.
Nothing read them; the preview they configured stayed in economicspace. Code
passing either by keyword must drop it.

**`enrich_composition` is three steps you can read one at a time**:
`_classify`, `_add_composition`, `_reconcile_density_and_mass`.  The albedo
class inference in it is vectorised; it was a Python call per row, on ~1.4 M
rows, to choose between two letters.  Helpers that were nested inside long
fetch functions (`_as_designation`, `_first_period`, `_albedo_from_taxonomy`)
are module level, and imports that sat inside functions for no reason are at
the top.

**CI lints.**  `ruff check`, with correctness rules only (`F`, `E9`; see
`pyproject.toml`), so the dead imports cannot come back; no formatter, because
the code aligns columns by hand.  The publish workflow reads `allow_shrink`
through the environment like its other input, as its own header says every
input must.

Also: validation no longer logs `FAIL  Rejected : 0` for a clean run;
`say()` / `warn()` continuation lines realigned (they still sat where
`print(` had put them), SsODNet's parquet size corrected to the ~850 MB it now
is, the package docstring's "76-class table" (it has 32 classes) and "says so
on stderr" (`warn` writes to stdout) corrected, and comments that pointed at
economicspace's `versions.md`, at a `_lookup()` that no longer exists, or at
sections that do not exist here fixed.

---

## 0.5.0 - 2026-09-25

**The economicspace consumer contract is retired, because its consumer is
gone.** economicspace's Stage 1 has installed a pinned `data-*` release since
its master v1.34.0 and imports nothing from this package, which 0.3.0 recorded
and left "for a separate decision". This is that decision:

| removed | why it existed | why it can go |
|---|---|---|
| `build_catalog_table`, `lookup_body` | collision-proof second names for an adapter that `build_master.py`'s whole-word rewrite would otherwise break | no adapter imports them; `build_catalog` and `lookup_asteroid` are the names |
| `tests/test_consumer_contract.py` | pinned those names, and four private helpers, against that rewrite | it guarded a surface nothing reads; `test_data_version_matches_the_config` moved to `tests/test_release.py`, since a manifest is what a consumer checks now |
| `config._fmt_limit` | the adapter's banner rendered row caps with it | nothing calls it |

`config._resolve_cache_dir`, `taxonomy._by_distinct` and
`designations._extract_canonical_designation` stay: this package uses all
three itself.

**`tools/audit_catalog.py` lists five reference bodies** (Ceres, Pallas, Vesta,
Psyche, Eros) and exits non-zero if any is missing or not `measured`. It was
economicspace's `verify_stage1.py` check 6, which pinned their literature values
to three decimals and went red on `data-2026-09-25` for correct reasons (a mass
is published beside its own source's diameter now, so Vesta reads 525.400 km,
Pallas 512.588, Psyche 223.143 and Eros 17.600). The build is this repository's
question, so the check lives here, asserting the half that never goes stale.
`tests/test_audit_reference_bodies.py` holds it to that. The publish workflow
still runs the audit as information, so a failing reference body is reported
in the run's summary but does not stop a release; only the release gate does.

**A breaking change to the public surface**, which is why the minor version
moves: code calling `build_catalog_table` or `lookup_body` must call
`build_catalog` or `lookup_asteroid`. No number a build produces moved; the data
contract stays at **1.4.0**, and no catalog release is needed.

---

## 0.4.0 - 2026-09-25 — data contract **1.4.0**

**Nothing physically impossible is published.** An audit of the
`data-2026-09-23` release found values no body can have, every one of them
real in a real source and taken because its source came first:

| defect | in `data-2026-09-23` | fix |
|---|---|---|
| **Impossible masses.** MP3C's 6.76e18 kg for 1686 De Sitter (29.7 km) is 495 g/cm³; its 5.43e18 kg for 152 Atala, 51 g/cm³. | 26 bodies outside 0.25–8 g/cm³ | each source's mass is checked against the densest rock its class could be (`physics.py`) before precedence applies |
| **JPL masses quoted to one figure.** SBDB `GM` gives Hygiea 7.0 and Interamnia 5.0 km³/s² (1.05e20 and 7.49e19 kg): Interamnia a B-type at 5.0 g/cm³, Hygiea 20% heavy | 2 of 17 JPL masses | mass precedence is SsODNet first: ssoBFT combines every published mass, JPL's spacecraft ones included (0.2% agreement on Ceres, Vesta, Eros, Bennu) |
| **A mass beside another catalog's diameter.** SsODNet's mass over JPL's radiometric diameter put Eunomia at 4.9 g/cm³; SsODNet's own 271 km (adaptive optics) gives 3.1 | 349 of 487 SsODNet masses sat beside a diameter >2% from their own | a mass is published with its own source's diameter |
| **System masses beside primary diameters.** Six TNO binaries: SsODNet and MP3C give the system's mass, MP3C alone the primary's size, at implied albedos up to 1.8 | 6 | when every mass contradicts the diameter, the quantity fewer sources report is dropped |
| **Masses with no determination.** 153 Hilda: 3.04e18 ± 7.04e19 kg | 4 | a sigma as large as the value is refused |
| **Mass, diameter and density disagreed in the same row.** The density was SsODNet's or the class table's, the mass another's | 486 rows | `estimated_mass_kg = density_gcm3 × volume` in every row; a measured mass sets the density |
| **H-derived diameters a measured mass refutes.** 2003 QY90: 5.2e17 kg on 257 km, 0.06 g/cm³ | 14 of 20 | re-derived from the mass at the class density, `diameter_source = "derived_mass"` |
| **Impossible and unrealistic densities.** SsODNet Ch-types at 4.8–5.2 g/cm³ (Hedda, Aline), P-types at 5.3, a D-type at 6.3; S-, M- and X-types at 5.4–6.9 (Kallisto, Heidelberga, Prymno), above any asteroid ever measured | 20 above the carbonaceous ceiling, 12 above the measured record | dropped; the class estimate stands in |
| **Albedos at a fit's ceiling.** JPL's 1.000 (24) and SsODNet's 1.10 for Makemake | 25 | refused; the next source's value is used |
| **Rotation faster than breakup.** JPL periods under 1.5 h on 10–18 km bodies, where SsODNet has 48–180 h | 27 | refused for bodies ≥10 km at their class's density ceiling |
| **Icy bodies typed as rock.** Albedo inference made Pluto, Haumea, Makemake and Sedna basalt (V, 2.9 g/cm³), Quaoar and Gonggong S, and every H-sized TNO a main-belt C | 8,312 untyped bodies beyond 5.5 AU; 14,879 untyped Trojans typed C where D is their commonest class | an untyped body from the Trojans out (a ≥ 4.6 AU) is D, `spectral_type_source = "orbit"`; a measured class is never overridden |

**Every calculation and assumption re-checked against that release.** Each
derived column was recomputed from its own inputs across all 1,566,618 rows:
H-derived diameters, orbit-bin albedos, composition lookups, PGM factors,
class densities and derived masses reproduce to the last bit; q, Q, period and
mean motion to JPL's rounding (1e-7); 1329 km is 2 AU × 10^(V☉/5) = 1329.09;
Ceres, Vesta, Eros and Bennu come out at their spacecraft mass, period and
spin; SsODNet's asymmetric errors are offsets (median 24% of a diameter), not
bounds.  The orbit-bin albedo medians and the 0.078 fallback reproduce
exactly on the release's JPL albedos.  Three things did not survive:

| assumption | what the release says | fix |
|---|---|---|
| **The class albedo table sizes few bodies** ("fires rarely") | it sizes 105,873, typed mostly by SsODNet, while its medians came from 1,897 JPL-typed bodies: D 0.051 against 0.082 on 2,127 bodies, T 0.065 against 0.111, K 0.142 against 0.184, V 0.388 against 0.336; subclasses like Ds (0.127) fell to their root letter's 0.051 | recomputed on the labels it is applied to: 47 classes with n ≥ 5 over 65,159 bodies; E-types (32, median 0.583) are no longer sized as dark |
| **A class lookup matches the source's spelling** | "SQ" and "SA" missed "Sq" and "Sa" and sized off the S median: 663 bodies 6% too large, 20% too heavy | capitalised as enrich_composition capitalises |
| **p_V ≥ 0.35 means V** | of 4,191 bright bodies with a source class, 916 are V and 2,473 S-complex: right 22% of the time, and V carries basaltic crust's metal and a 0.2× PGM factor | bright bodies are S; the C/S split at 0.10 is right for 84.0% (the best split, 0.13, 85.2%) |

**A second pass**, over what the first could not see, found eight more:

| assumption | what the release says | fix |
|---|---|---|
| **One orbit bin fits everyone at that a** | NEOs are 1.3–1.8x darker than the belt at the same a (0.170 against 0.4135 at 1.3–2.0 AU); the 0.2885 there was a blend fitting neither | a NEO table beside the belt table: 38,367 NEOs were up to 2.2x too light, 30,232 Hungarias 1.7x too heavy |
| **a ≥ 5.2 AU is Centaur/TNO** | 1,228 of the bin's 1,231 measured bodies were Jupiter Trojans; half the Trojans sat in the Hilda bin | Hilda (3.7–4.6, 0.055), Trojan (4.6–5.5, 0.070), beyond 5.5 AU |
| **One albedo beyond Jupiter** | the median runs 0.147 at H 3–6 down to 0.0585 past H 8; at 0.069, 532037 Chiminigagua was 1,219 km against ~740 measured, the 8th-heaviest body | albedo by H past 5.5 AU (`ALBEDO_BEYOND_JUPITER_BY_H`), over every provider's 193 |
| **A measured diameter is this body's** | 18 beside an H that puts them at p_V 0.0001–5.6: a mislinked detection (2010 BK37, 1.95 km at H 23.97) or a failed fit | refused outside p_V 0.005–2.0 (the albedo range widened by 0.75 mag); the next source's, or H's, stands in |
| **A measured albedo is a surface** | 43 below 0.01, down to 0.0007 | refused below 0.01, half the darkest body measured |
| **Untyped Trojans are C** | D is the Trojans' commonest class (36.5% of 1,559 typed; C-complex 24.6%, mostly P) | D from the orbit from 4.6 AU out |
| **Every body with a diameter has a mass** | 63 did not: 32 Mahlke "Z" (very red, D-like, Trojans up to 118 km) unknown to the class table, 27 measured diameters with no albedo or class | class `Z` (as D); the orbit-bin albedo types the 27. The 4 Tholen "U" (unclassifiable) stay Unknown |
| **A sigma is an uncertainty** | 559 JPL H sigmas and 2 diameter sigmas are 0 | a zero sigma is no sigma |

The gate now also refuses an albedo below 0.01 and a measured diameter outside
the H-implied range, and `tools/audit_catalog.py` lists the 25 heaviest bodies
with the provenance of every number, since they dominate any mass total.

Two assumptions checked and kept, with what they cost: C and S class
densities (1.5, 2.7) sit inside the measured spread (medians 1.64 over 83
bodies, 2.79 over 48); X-complex's 3.3 is above its measured median of 2.21
(33 bodies), so an H-sized X-type's derived mass runs ~50% heavy. That class
carries the metal fraction the mining layer values, so it is left as a
modelling decision, not changed here.

The density ceilings were checked against the meteorite literature and the
measured record before release. Carbonaceous grain densities top out at about
3.6 (CO/CV), a physical limit. For every other class the ceiling is 5.0, and
that is the measured record, not physics: stony-irons could reach 7.8, but no
asteroid has been measured above about 4.2, and the densest of the 32 masses
known to 5% is 3.54. The release gate keeps iron's 8.0 as the absolute bound.
Past 5.5 AU, composition comes from D whatever class a source gave: Ixion's
colour-class "S" had made it 2.7 g/cm³ and 5.05e20 kg.

**New columns**: `albedo_screened_out`, `mass_screened_out`,
`rotation_period_screened_out` and `diameter_screened_out`, naming the sources
whose value was refused. A refused value still counts in `<stem>_n_sources` and
`<stem>_spread`, which describe what the sources say.

**Meanings that moved**: `density_measured` is True only for a density that rests
on measurements alone, a measured mass over a measured diameter or a source's
density. `diameter_provider` for a body with a measured mass is its mass's
source. New values: `diameter_source = "derived_mass"` and
`spectral_type_source = "orbit"`.

**The release gate** (`release.physical_problems`) refuses a build carrying any
of it; `data-2026-09-23` fails on six counts. **`tools/audit_catalog.py`** runs
the gate and the checks no limit can decide on any build or release, and the
publish workflow writes its report to the job summary. `taxonomy.json` gains
`DENSITY_LIMITS_GCM3`.

**Not fixed, and why**: a binary's mass in ssoBFT is often the system's. Pluto
carries 1.447e22 kg, the Pluto–Charon system; MP3C has Pluto's 1.30e22. Both are
possible, so no limit can choose, and precedence keeps SsODNet's. 4,755 bodies
have sources more than 1 mag apart in H, and 714 have rotation periods exactly
2x apart; the audit lists them.

**Verified on the live sources**, by three dry runs of the publish workflow
on 2026-09-25 (no release published): the final one built 1,567,469 bodies,
passed every gate including the physical one, and its audit lists the 25
heaviest bodies at their literature masses (Eris 1.649e22 kg, Haumea 4.04e21,
Ceres 9.384e20, Vesta 2.590e20, Pallas 2.053e20) and H-sized TNOs within ~15%
of their measured sizes. 4 bodies are left without a mass, all Tholen "U".

`pipeline_version` moves to **1.4.0**.

**Published as [`data-2026-09-25`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-09-25)**,
the first 1.4.0 release: 1,567,469 bodies, built from `140942b`, audit clean.
Hygiea's share of main-belt mass is back to 0.034, from the 0.041 that JPL's
one-figure GM had given it. The first attempt at it was refused by the release
gate: SsODNet's ~500 MB download timed out once, 135 s in, the build went ahead
without it, and the gate stopped it at 0 SsODNet bodies. A re-run published.
Since then, and changing no number a build produces:

- **the SsODNet download retries** a timeout, a dropped connection or an HTTP
  5xx/429 up to three times, 30 s then 60 s apart; a 4xx or a local error
  fails at once (`tests/test_ssodnet_download.py`);
- the merge's progress line for dropped diameters counts only the
  mass-diameter arbitration's drops, where it had also counted diameters the
  H check refused (25 reported, most of them H refusals);
- both workflows use `actions/checkout@v5` and `actions/setup-python@v6`,
  which run on Node 24; GitHub had begun forcing the Node 20 majors onto it.

---

## 0.3.0 - 2026-09-23

**The catalog is published, not just buildable.** A build cannot be repeated,
since JPL adds bodies daily, so every consumer that builds its own has its own
catalog. Builds are now published as GitHub Releases tagged `data-YYYY-MM-DD`,
and a consumer pins a tag.

- **`asteroid-catalog package`** (`release.py`) gates a build and writes the
  release assets: `asteroid_catalog.csv.gz` (the build's CSV byte for byte,
  gzipped with a zeroed header so the same CSV always gives the same sha256),
  `asteroid_catalog.parquet`, `rejected_entries.csv`, `taxonomy.json` (the
  composition tables the build used), and `manifest.json`.
- **The gates refuse a build that lost a source.** Floors on total rows,
  measured diameters and bodies per source, single-valued current stamps,
  unique designations, and no shrink against the previous release. A build
  tolerates a failed source by design; a published one must not.
- **`publish catalog` workflow**, run by hand from the Actions tab: build on a
  runner, gate, publish. `dry_run` and `allow_shrink` inputs. A tag that exists
  stops the run; releases are never overwritten.

**economicspace stops importing this package** once its master v1.34.0 lands:
its Stage 1 installs a pinned `data-*` release instead, so it no longer mirrors
`CatalogConfig` or `DATA_VERSION`, and a config field or contract change here
no longer breaks it at import. `build_catalog_table`, `lookup_body` and the
private names in `tests/test_consumer_contract.py` stay for now; retiring them
is a separate decision.

No number a build produces moved; the data contract stays at **1.3.0**.

---

## 0.2.0 - 2026-09-22 — data contract **1.3.0**

**An audit of every source against its live service, and a merge that joins
bodies instead of designations.** Every source was pulled in full on
2026-09-22 and joined back to JPL by hand. Six defects came out, all silent:
each build succeeded and printed plausible counts.

| defect | measured | fix |
|---|---|---|
| **MP3C never contributed.** Every URL the fetcher tried answered 404 or redirected; the service had moved to `dachs.oca.eu/tap` and renamed its tables. Documented as "regularly unreachable", so a wrong address read as an outage. | 0 rows, every build | new fetcher on `mp3c_main.best`: 1,335,502 bodies, 147,556 diameters, 436 masses, 139,961 family memberships, 1,031,612 proper-element sets |
| **NEOWISE bodies joined nothing** when NEOWISE carries them under a provisional designation JPL has since numbered, a secondary designation, or its own spelling `"1996 GQ0"` (a zero cycle count nobody else writes). They were dropped at validation. | 10,627 of 143,318 bodies (7.4%) | re-keyed onto JPL's designation (below): 99.94% match |
| **Duplicate bodies.** SsODNet rows keyed on a secondary designation carry their own orbit, so they survived validation beside the JPL row for the same body. | 182 in the 2026-08-11 build (`2001 FF217` beside `2015 KN450`) | same re-keying; 0 with the current ssoBFT |
| **Duplicates culled, not combined.** The dedup kept the most complete row and dropped the rest, and NEOWISE's repeat fits were settled by row order. A sigma could also be filled from a different source than its value. | 27,864 NEOWISE bodies with 2–8 fits | rows are combined column by column; NEOWISE fits error-weighted; a value's sigma always comes from the value's source |
| **`orbital_period_yr` was in days**, from both JPL (`per`) and SsODNet. | Ceres read 1679.85 | divided by 365.25 |
| **`name` held designations.** ssoBFT fills `name` with the provisional designation of every unnamed body, and the merge copied it into JPL's empty cells. | 1,537,189 unnamed bodies "named"; 26,520 real names | designation-shaped names masked at the source; `lookup_asteroid` also searches the new `provisional_designation` |

**Cross-source identity** (`identity.py`). Every supplement row is re-keyed
onto JPL's designation before the join: first from JPL's own number, name and
the primary provisional designation in `full_name`; then from the MPC's
designation links in `mpcorb_extended.json.gz`, one cached ~180 MB file. The
MPC links agreed with all 938 answers JPL's single-object API gave on a sample,
with 0 disagreements. That API is not used: sequential lookups at ~5/s drew an
HTTP 403 for the whole IP within about a thousand requests.

**Combined, not first-come.** `diameter_km`, `albedo`, `absolute_magnitude_h`,
`estimated_mass_kg` and `rotation_period_h` each gain `<stem>_provider`,
`<stem>_n_sources`, `<stem>_spread` and `<stem>_sources_agree`, and every row
gains `n_sources` and `sources`. Precedence is unchanged (JPL, SsODNet,
NEOWISE, MP3C). Agreement is not independence, since the catalogs share NEOWISE
upstream; the README says so where the columns are described.

**New columns**: `provisional_designation`, `absolute_magnitude_h_sigma`,
`albedo_sigma`, `estimated_mass_sigma_kg`, `neowise_n_fits`, `family`,
`proper_semi_major_axis_au`, `proper_eccentricity`, `proper_inclination_deg`,
plus the provenance columns above. JPL's `GM` now supplies a measured
`estimated_mass_kg` for the 17 bodies that have one (Ceres, Vesta, Bennu, ...).

**Also fixed**: `_extract_canonical_designation` turned a nullable-string NA
into the literal `"<NA>"`, a ghost key; it is now missing.

**Same-day A/B**: the 0.1.3 code and this one both run on the full
2026-09-22 sources.

| | 0.1.3 | 0.2.0 |
|---|---|---|
| bodies after validation | 1,566,600 | 1,566,616 (all 1,566,600 kept, +16) |
| rejected for no orbit | 10,632 | 210 |
| bodies with NEOWISE data | 132,691 | 143,015 |
| MP3C rows | 0 | 1,335,502 |
| measured diameters | 149,594 | 149,740 |
| measured masses | 532 | 540 |
| a measured diameter that changed value | | 0 of 149,594 |
| `name` non-null | 1,563,628 | 26,521 |
| columns | 64 | 95 |

143,010 bodies are known to all four sources, 1,192,036 to three.

**What the agreement columns found on day one**: SsODNet's albedos run 22%
below the other three sources (median ratio 0.78), and NEOWISE's H is 0.28 mag
brighter than JPL's. These are one effect: SsODNet re-derives albedo from
current H, and the others quote NEOWISE-era fits. Values are left as they were
(JPL precedence); the README documents it.

**Source validation, the same day.** Each source was then checked against its
own service and against the others:

| check | result |
|---|---|
| completeness | JPL 1,566,683 of 1,566,683; ssoBFT 1,563,708 of 1,563,708; MP3C 1,335,502 of 1,335,502; NEOWISE 183,408 of 183,412, the 4 left out being the comets 29P, 167P and 324P |
| JPL field mapping | 8 bodies against the SBDB object API: every physical field exact, every orbital field equal to the API's rounding |
| units across sources | masses of Ceres, Vesta, Eros and Bennu agree to 0.2% in all three sources; SsODNet densities match JPL's to 1.5% except Eros (12%, a literature difference) |
| re-keyed joins | re-keyed NEOWISE diameters reproduce JPL's or SsODNet's for the same body within 1% for 93-97%, better than direct matches; their larger H differences are NEOWISE's 2010-era H |
| SsODNet orbits | 4,711 differ from JPL's by >1% in a; 98% are U = 7-9 orbits with a median 4-day arc, and H agrees exactly |

It found five more things, fixed here:

- **NEOWISE's assumed values were read as measured.** A `-` (or `F`) in a
  `fit_code` slot means the parameter was assumed, but the number is still
  there: beaming ~1.0 ± 0.2 on all 104,788 `DV--` rows, beaming 0 ± 0 on
  `DVF-`, and IR albedo -0.999 as "no value". These are blanked now, as are
  zero sigmas, which would have taken infinite weight.
- **MP3C's placeholders are numbers.** H = 0 (342 bodies), H = 99.99 (96) and
  diameter = 0 (77), where JPL has H 14.6-27 for the same bodies. Blanked.
  They were not harmless: 26 bodies with no H from JPL took MP3C's H = 0 and
  were sized at 5,000-5,600 km, larger than Pluto. They now have no H from any
  source and are dropped for having no diameter.
- **SsODNet's H sigma is not an uncertainty.** 1.41 M of its 1.56 M values are
  exactly 0.001, 0.01, 0.1, 1 or 10, the precision H was quoted to. No longer
  fetched; JPL's `H_sigma` is a real fit uncertainty.
- **NEOWISE bodies under two designations** (214) took one designation's
  value; they are now averaged with the rest of the body's fits.
- The NEOWISE query's `type != 'comet'` clause matches nothing, since no row
  has that type; the identifier clause is what excludes comets.  The comment
  said otherwise.

Left as the sources give them, and flagged by the agreement columns: 24 JPL
albedos of exactly 1.000 (a fit at its ceiling; SsODNet gives 0.52-0.91 for
the same bodies), and 961 rotation periods where JPL and SsODNet differ by
exactly 2x or 0.5x (the half/double-period ambiguity).

**Config**: `use_mpc_identifications` (default True) is new.
`pipeline_version` moves to **1.3.0**.

**economicspace mirrors both.** Its Stage 1 adapter raises `SystemExit` at
import when its `CatalogConfig` fields or `pipeline_version` differ from this
package's, so it needs `use_mpc_identifications` added and its stamp moved to
1.3.0 when it repins.

---

## 0.1.3 - 2026-09-22

**`requirements.txt` is gone.** It listed the same five dependencies
`pyproject.toml` declares, by hand, with nothing holding the two to each
other -- and its own comment said *"pyproject.toml is the authority"*, which is
a request for a checker rather than a checker.

Nothing needed it. `pip install git+...`, `pip install -e .` and CI's
`pip install -e ".[test]"` all read `pyproject.toml`; no test, tool, workflow
or document referenced the file. The installed artifact is unchanged -- it was
never packaged.

No number moved; the data contract stays at **1.2.0**.

---

## 0.1.2 - 2026-09-22

**A redundancy audit of the split, and the trap that closing it opened.**

The audit asked two questions of every top-level name the pre-split module
bound: is it still reachable, and is it now defined more than once. **63 names
carried, 0 dropped.** Two were defined twice, and they were opposite kinds:

| | where it was dead | where it is used |
|---|---|---|
| `_PY` | economicspace's adapter | here, by `ssodnet`'s pyarrow hint |
| `_fmt_limit` | **here** | economicspace's adapter, for its banner |

Each is the same defect seen from one end: a split moves a helper's USERS
without moving the helper, or the other way round, and what is left behind
still imports, still parses, and is called by nothing.

The adapter dropped its `_PY` and now reaches this package's `_fmt_limit`
rather than keeping a copy, so each name has exactly one definition.

**THAT MADE `_fmt_limit` A PRIVATE NAME CONSUMED ACROSS A REPOSITORY
BOUNDARY, WHICH IS A NEW TRAP.** It is underscore-prefixed, absent from
`__all__`, and called by nothing here -- so a dead-code sweep run in this
repository flags it, and one did, on the day it was written. Deleting it
breaks the consumer's first banner.

`tests/test_consumer_contract.py` gains `PRIVATE_CONSUMER_SURFACE`: the four
private names economicspace reaches through a submodule, each with the reason
it is reached, each asserted to exist. Proved by deleting one and watching the
suite name it. `config.py` carries a note where a sweep will land, so the
finding explains itself rather than looking like dead code twice.

Same arrangement `spacecost` uses for the private names economicspace's Stage 2
reaches. No number moved; the data contract stays at **1.2.0**.

---

## 0.1.1 - 2026-09-22

Two module-level banner prints left `taxonomy.py`: "Taxonomy lookup ready" and
"PGM enrichment table ready".

**They could never fire.** Verbosity is always set *after* import -- the CLI
sets it in `main()`, a consumer sets it after `import asteroid_catalog` -- so
by the time anything turns output on, those two statements have already run
silently. They were dead code that looked alive.

They are also stage banner text rather than library behaviour, so they moved to
the economicspace adapter, where they still print. One home for the sentence,
and a reachable one.

No number moved; the data contract stays at **1.2.0**. `tools/extraction_probe.py`
reports 25 checks, 107,521 values, 0 differing against the pre-split module,
unchanged.

Also adds `tools/extraction_probe.py` itself -- the probe that verified the
extraction, kept because the method is the point. It needs the pre-split
module, recovered from economicspace's history; its docstring says how.

---

## 0.1.0 - 2026-09-22

Extracted from Module 1 of
[economicspace](https://github.com/loggger101/economicspace) at
`pipeline_version` 1.2.0, commit `1ce0dba`. Data contract **1.2.0**.

**Nothing was re-typed.** The package was built by slicing source line ranges —
2,953 of that module's 3,338 lines — so the derivation chain here is the one
fourteen releases of measurement were taken against, not a careful copy of it.

### Verified

The extraction was checked in-process against the original module, because
Stage 1 cannot be re-run to answer the question: JPL adds bodies daily, so a
rebuilt catalog is a different length and comparable with nothing already
measured.

**25 checks, 107,521 values, 0 differing:**

- every reference table leaf by leaf, at full `repr` **and** raw IEEE bit
  pattern, with dict **key order** compared too — a reordered table moves a CSV
  column order without moving a number, and a float probe alone would pass it
- every pure function run both ways over a stride sample of a real
  1,555,667-row catalog, compared cell by cell on bit patterns rather than with
  a tolerance: `enrich_composition`, `derive_missing_diameters`,
  `validate_and_filter`, `merge_sources`, `deduplicate_catalog`,
  `lookup_asteroid`, `filter_by_region`, `filter_by_spectral_group`
- all 24 function bodies compared as **source text** against the original's
  line range, normalised only for the output-call rename
- the config field surface and every default except the documented adaptations

The probe was then fed a wrong answer — one PGM factor moved 2.0 → 2.5 — and
went red on both the table and the function that reads it, which is what makes
the clean run worth quoting.

### Changed on the way out, and nothing else

- **output is opt-in.** All 114 `print` calls became `say()`, silent unless
  `set_verbose(True)`. A pipeline stage that is also the program should print
  its progress; a library imported to read one taxonomy row should not.
- **ten of them became `warn()` instead**, and that split is the substance
  rather than a detail. A blanket pass silenced the zero-match alert — the one
  diagnostic that catches a fetcher contributing nothing while its own fetch
  summary reads 183,408 — and a diagnostic that has gone quiet reads exactly
  like a clean result. A defect in this code or a fatal abort is loud; an
  external condition the design tolerates is progress output.
- **no import-time side effects.** The original created its output directory
  and its download-cache directory at import, and printed its configuration.
- **the output directory** defaults to `./asteroid_catalog_data` and reads
  `ASTEROID_CATALOG_OUTPUT_DIR`. The original's Colab detection went with the
  pipeline; a library has no business guessing it is in a notebook.

### Added

- `build_catalog_table` and `lookup_body`, **collision-proof second names**.
  These are not convenience aliases. economicspace concatenates four modules
  into one namespace and resolves collisions with a whole-word regex over each
  module's entire text, so an adapter there cannot spell `build_catalog`,
  `lookup_asteroid` or `CONFIG` in an import.
  `tests/test_consumer_contract.py` runs that real regex.
- a CLI: `asteroid-catalog build | lookup | taxonomy`, with an overwrite guard,
  because the catalog a build replaces cannot be fetched again.
- `reference/*.csv`, renderings of the taxonomy tables that are regenerated and
  compared byte for byte by the test suite rather than trusted.
- a test suite of the documented traps, executed. Every one was a rule written
  in prose first, and cost a release before anything ran it.
