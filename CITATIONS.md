# Citations

This package is a **merger**, not a measurement. Almost nothing in a built
catalog was observed by this code: it was observed by the surveys below, and
this package cross-matched, validated and tagged it.

**Two of the sources ask to be cited as a condition of use.** Those are
marked "citation required". If you publish anything derived from a catalog
built with this package, those citations travel with it.

**One source is non-commercial.** Gaia DR4's values are CC BY-NC 3.0 IGO
(section 1, Gaia), and so is what a catalog derives from them.

**Cite the build, not just the package**: the release tag, or for a build
of your own the `catalog_date` and `pipeline_version` every row carries. JPL
adds bodies daily, so two builds are two different tables.

---

## 1. Upstream data sources

Fetched at run time. None is vendored or redistributed here, except twelve
Gaia DR4 rows kept as a test fixture (see Gaia below).

### IMCCE SsODNet / ssoBFT (citation required)

Best-of-literature compilation: diameter, albedo, mass, density, rotation and
taxonomy, cross-matched from roughly 3,000 published catalogs. Fetched as a
bulk parquet by `fetch_ssodnet`.

> Berthier, J., Carry, B., Mahlke, M., and Normand, J. (2023). SsODNet:
> Solar system Open Database Network. *Astronomy & Astrophysics*, 671, A151.
> https://doi.org/10.1051/0004-6361/202244878

**The service asks explicitly**: "For any use of the table, we ask the citation
of the article: Berthier et al., 2023." It further asks that, where possible,
the bibliographic references of the underlying articles be published too, since
ssoBFT is a compilation of other people's measurements.

The bulk table carries no references; each value's `bibref` is in that body's
ssoCard, about 23 kB per body. Since 0.13.13 every build reads the ssoCards of
the bodies whose **mass or density** comes from SsODNet (541 in the 2026-11
table) and writes `ssodnet_property_refs.csv`: one row per body and imported
property (diameter, albedo, mass, density, taxonomy, H) with the reference's
shortbib, bibcode and DOI, the card's value beside the imported one, and a
status (`resolved`, `no bibref in card`, `card unavailable`, or a flag where
the live card's value differs from the snapshot). A release ships the file.
`resolved` means the card agrees with what SsODNet supplied and names a
reference; it does not mean the catalog published SsODNet's value. Since
0.17.0 `catalog_selected` says whether it did (False where JPL's or another
source's value won the merge, empty for density and taxonomy, which have no
provider column), and each row adds the card's `method` (e.g. `Computed`), its
`selection` link to the DataCloud entries behind a combined value, and, for a
Computed value, `computed_from`: the same card's references for the diameter
and H behind an albedo, or the mass and diameter behind a density
(General_Research rc-1002). The rotation period is mapped too, to the card's
spin solution whose period matches the imported one (rc-871).
Every other SsODNet value (about 150,000 diameters and albedos and 1.56 M H)
is not mapped, because that would be some 36 GB of cards per build: its
reference is in the ssoCard of the row's `ssodnet_id`,
`https://ssp.imcce.fr/webservices/ssodnet/api/ssocard.php?q=<ssodnet_id>`
(General_Research rc-768).

- API: `https://ssp.imcce.fr/webservices/ssodnet/api/ssobft`
- Bulk file: `https://ssp.imcce.fr/data/ssoBFT-latest_Asteroid.parquet`

### NEOWISE Diameters and Albedos V2.0 (citation required)

Thermal-infrared diameters and albedos for ~150,000 asteroids. Fetched over
IPAC IRSA's TAP service by `fetch_neowise`.

> Mainzer, A., Bauer, J., Cutri, R., Grav, T., Kramer, E., Masiero, J.,
> Sonnett, S., and Wright, E., Eds. (2019). *NEOWISE Diameters and Albedos
> V2.0*, urn:nasa:pds:neowise_diameters_albedos::2.0. NASA Planetary Data
> System. https://doi.org/10.26033/18S3-2Z54

- TAP endpoint: `https://irsa.ipac.caltech.edu/TAP` (table `neowisesbpropv2`)
- Dataset landing page: `https://sbn.psi.edu/pds/resource/doi/neowise_2.0.html`

### AKARI AcuA (Asteroid catalog using AKARI) V1.0

Mid-infrared (9 and 18 µm) diameters and geometric albedos for 5,120
asteroids from the AKARI/IRC all-sky survey, May 2006 to August 2007. Fetched
from JAXA's DARTS archive by `fetch_akari`. It is the one source here that is
not, in part, NEOWISE quoted again: a different spacecraft, epoch and thermal
model (the STM, where NEOWISE fits NEATM).

> Usui, F., Kuroda, D., Müller, T. G., Hasegawa, S., Ishiguro, M., Ootsubo, T.,
> Ishihara, D., Kataza, H., Takita, S., Oyabu, S., Ueno, M., Matsuhara, H., and
> Onaka, T. (2011). Asteroid Catalog Using Akari: AKARI/IRC Mid-Infrared
> Asteroid Survey. *Publications of the Astronomical Society of Japan*, 63,
> 1117–1138. 2011PASJ...63.1117U

- Data: `https://data.darts.isas.jaxa.jp/pub/akari/AKARI-IRC_Catalogue_AllSky_AcuA_1.0/`
  (`AcuA_V1.txt.gz`, layout in `ReadMe.AcuA.txt`)
- Dataset page: `https://darts.isas.jaxa.jp/astro/akari/data/AKARI-IRC_Catalogue_AllSky_AcuA_1.0.html`

**Terms**: the ISAS Data Policy (2018-03-14, section 6,
`https://www.isas.jaxa.jp/en/researchers/data-policy/`) allows commercial and
non-commercial use, copying and modification, and calls itself compatible with
CC BY 4.0. It asks that the origin be given as "ISAS/JAXA" and that a
modification be described. Two are made here: the file's `HMAG` and `GPAR`,
which its ReadMe says are Lowell Observatory's of 2011 rather than AKARI's,
are not imported; and each value enters the merge under the screens and
precedence the README describes. A release to which AKARI contributed bodies
says both in its notes.

### ESA Gaia Data Release 4 (Solar System objects)

Spin periods, poles and triaxial shapes from Gaia's photometric inversion, the
spin sense, DR4's own taxonomic class numbers, and the mean reflectance
spectra this package classifies (`fetch_gaia`, `gaia_taxonomy.py`). Released
2026-12-02.

ESA asks for this acknowledgement (DR4 documentation, "Credit and citation
instructions", read 2026-12-02), which a release with Gaia values carries in
its notes:

> This work has made use of data from the European Space Agency (ESA) mission
> Gaia (https://www.cosmos.esa.int/gaia), processed by the Gaia Data
> Processing and Analysis Consortium (DPAC,
> https://www.cosmos.esa.int/web/gaia/dpac/consortium). Funding for the DPAC
> has been provided by national institutions, in particular the institutions
> participating in the Gaia Multilateral Agreement.

and asks that both of these be cited:

> Gaia Collaboration, Prusti, T., et al. (2016). The Gaia mission.
> *Astronomy & Astrophysics*, 595, A1.
> https://doi.org/10.1051/0004-6361/201629272

> Gaia Collaboration et al. (2026b). Gaia Data Release 4: content and
> properties. (Listed by ESA; not yet in print on 2026-12-02.)

The papers behind the Solar System products are listed as "Expected 2027"
(https://www.cosmos.esa.int/web/gaia/dr4-papers): "Physical properties of
small Solar System bodies from G, BP, and RP photometry" (Cellino et al., the
spin solutions) and "Reflectance spectra and taxonomy of Solar System small
bodies" (Galluccio & Delbo, the spectra and DR4's classes). Cite them once
they are out.

- Data: `https://cdn.gea.esac.esa.int/Gaia/gdr4/Solar_system/SsoSource/` and
  `.../SsoReflectanceSpectrum/` (20 Parquet files each, `_MD5SUM.txt` beside),
  and from `https://cdn.gea.esac.esa.int/Gaia/gdr4/Performance_verification/`,
  `AsteroidFamilyProperElements/` and `AstrometricSatellitePhysModel/` (one
  file each). The DR4 papers on these, "Asteroid families as seen by Gaia"
  and "Dynamical and physical properties of small bodies from epoch
  astrometry", are also listed as "Expected 2027".
- Data model: `https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_solar_system/`

**Terms: CC BY-NC 3.0 IGO** (`https://www.cosmos.esa.int/web/gaia-users/license`),
with ESA's Terms and Conditions for the use of ESA space-science archive data
governing commercial use. Unlike every other source here, **Gaia's terms are
non-commercial**, and they travel with what is derived from Gaia's values:
the `gaia_*` columns, `spectral_type_gaia_agrees`, a `rotation_period_h`
whose provider is `Gaia DR4`, a
`spectral_type` whose source is `gaia_placeholder` (or `gaia_dr4`), and the
diameters, compositions and masses that follow from those
(`diameter_source = "derived_h_gaia_class_albedo"`). `build_catalog(
CatalogConfig(use_gaia=False))` builds without any of it. Two things in this
repository derive from Gaia data too: `asteroid_catalog/gaia_class_model.py`
(class means and covariance fitted to DR4 spectra) and the twelve DR4 rows
copied into `tests/gaia_dr4_sample.json` as a test fixture.

**The placeholder classes are this package's, not ESA's.** They are a
classification of Gaia's spectra by a model trained here on the catalog's
measured classes (`gaia_taxonomy.py`); cite this package for them, and
Galluccio & Delbo for DR4's own classes once their paper is out.

### NASA JPL Small-Body Database (SBDB)

The orbital and physical backbone: designations, elements, absolute magnitude,
diameter, albedo, taxonomy, the element epoch and the orbit-quality fields.

- Query API: `https://ssd-api.jpl.nasa.gov/sbdb_query.api`
- Field discovery: `https://ssd-api.jpl.nasa.gov/sbdb_query.api?info=field`

Warning: `condition_code` is the **MPC orbit uncertainty parameter U**, and its
definition belongs to the Minor Planet Center rather than to JPL. It runs 0
(well determined) to 9 (barely constrained). The MPC defines it, and how it is
computed, in "Uncertainty Parameter U and Orbit Quality Codes"
(`https://docs.minorplanetcenter.net/mpc-ops-docs/orbits/uncertainty-parameter/`),
which also cautions against reading U as a prediction of a near-Earth object's
future positional uncertainty. The JPL field table above remains the reference
for the column itself.

**The paper behind a JPL physical value.** The bulk query returns values with
no per-field reference, so a row whose diameter, albedo, rotation period or
density came from JPL (`<stem>_provider` = `JPL SBDB`) is cited this way, one
body at a time: `https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=<designation>&phys-par=1`
returns `phys_par`, one entry per field with `value`, `sigma`, `ref` and
`notes`. Check that `value` still equals the catalog's: the record is live and
the catalog is a snapshot, so a differing value cites a different measurement.
The catalog does not run this lookup per build (General_Research rc-1003). Read
2026-12-03 for 2 Pallas: albedo 0.155, `ref` Vernazza et al. (2021), A&A 654,
A56, whose Table 1 gives 0.155 computed from diameter and H; that is the paper
for the catalog's Pallas albedo. Other examples from the same read are in
section 3, "Measured bodies".

### MP3C (Observatoire de la Côte d'Azur)

Physical-properties compilation, used as a supplement: best diameter, albedo,
mass and H per body, plus collisional family and proper elements.

- TAP service: `https://dachs.oca.eu/tap`, tables `mp3c_main.best`,
  `mp3c_main.body` and `mp3c_main.name`
- Documentation: `https://mp3c.oca.eu/doc/tap/`
- The service asks that you record the database version you used:
  `SELECT * FROM mp3c_main.version`. Each build reads it and writes it to
  `build_info.json`; a release carries it in `manifest.json` (`build_info`)
  and in its release notes, or says it could not be read.

MP3C asks to be acknowledged by name rather than through a single paper;
`https://mp3c.oca.eu/citations/` lists publications that have done so. A
release to which MP3C contributed bodies says so in its release notes.

### Minor Planet Center (cross-source identity)

Designations that JPL's own columns cannot place are resolved through the MPC's
designation links: the `Number`, `Name`, `Principal_desig` and `Other_desigs`
fields of `mpcorb_extended.json.gz`.

- `https://minorplanetcenter.net/Extended_Files/mpcorb_extended.json.gz`

Acknowledge the MPC as the source of the links, for example with the wording
widely used for MPC data (check the MPC's current policy before publishing):

> This research has made use of data and/or services provided by the
> International Astronomical Union's Minor Planet Center.

Whether a build used the links, and how many it read, is in its
`build_info.json` and a release's `manifest.json` (`build_info`), kept apart
from the per-source body counts because the MPC supplies no measured value.
A release whose build used them prints this acknowledgement in its notes.

---

## 2. The reference tables in this repository

### Taxonomy and composition

`TAXONOMY_COMPOSITION` maps a spectral class to a bulk density estimate and
four mass fractions. The taxonomy itself is Bus-DeMeo; the per-row `notes`
field carries the reasoning, and section 3 below lists the literature each
sourced value rests on. Not every value has one: the silicate fractions,
carbon outside the hydrated C-complex, and every ice fraction are estimates
with no publication behind them, and the module says so.

> DeMeo, F. E., Binzel, R. P., Slivan, S. M., and Bus, S. J. (2009). *An
> extension of the Bus asteroid taxonomy into the near-infrared.* Icarus,
> 202(1), 160–180.

- PDS Small Bodies Node bundle `urn:nasa:pds:ast.bus-demeo.taxonomy`
- Tholen classes are also accepted and mapped, for the bodies where that is
  the only classification available. The original scheme:

> Tholen, D. J. (1984). *Asteroid taxonomy from cluster analysis of
> photometry.* Ph.D. dissertation, University of Arizona.
> <https://repository.arizona.edu/handle/10150/187738> (hdl:10150/187738)

**The fractions do not sum to 1, and must not be normalised**; see
[README > Composition](README.md#composition).

### Diameter from absolute magnitude

    D_km = (1329 / sqrt(p_V)) * 10 ** (-H / 5)

> Fowler, J. W., and Chillemi, J. R. (1992). *IRAS asteroid data processing.*
> In *The IRAS Minor Planet Survey*, Tech. Report PL-TR-92-2049.

The constant is 2 AU × 10^(V_sun/5) with the Sun's V = −26.762 ± 0.017
(Campins et al. 1985), 1329 ± 10 km, derived in Appendix A of:

> Pravec, P., and Harris, A. W. (2007). *Binary asteroid population. 1.
> Angular momentum content.* Icarus, 190, 250–259.

Its two components come from:

> Campins, H., Rieke, G. H., and Lebofsky, M. J. (1985). *Absolute
> calibration of photometry at 1 through 5 microns.* The Astronomical
> Journal, 90, 896. <https://doi.org/10.1086/113799> — V_sun = −26.762 ±
> 0.017 (p. 898).

> International Astronomical Union (2012). *Resolution B2 on the
> re-definition of the astronomical unit of length.* XXVIII General Assembly.
> <https://syrte.obspm.fr/IAU_resolutions/Res_IAU2012_B2.pdf> — 1 AU =
> 149,597,870,700 m exactly: `physics.AU_KM`.

Two more routes give the same constant. The IRAS survey's own Eq. (31) is
D = 10^(3.1236 − 0.2H − 0.5 log p), and 10^3.1236 = 1329.2 (Fowler & Chillemi
1992, chapter 4 p. 43, read off the page image); and SsODNet derives its
albedos with the same relation and constant (Berthier et al. 2023, Eq. 5).

The V_sun uncertainty is a ~1% systematic in diameter. H is measured; the only
estimated quantity is the geometric albedo `p_V`, which is why every row
produced this way is tagged in `diameter_source` and flagged in
`derived_diameter_is_estimate`. The albedo tables are medians over a release;
`tools/albedo_tables.py` recomputes them from any built catalog.

### PGM enrichment by spectral type

`PGM_ENRICHMENT_BY_TYPE` is a **valuation layer, not an observation**; what it
does is in [README > Composition](README.md#the-precious-metal-layer-is-optional-and-labelled).
Warning: Neither its baseline (~37 ppm total PGM + Au in the metal, a model
assumption standing for iron-meteorite metal) nor the differentiated classes'
factors trace to a publication; the factors are scenarios. Since 1.9.0 the S complex, Q, K and L are computed: CI bulk PGM
+ Au (Lodders 2010, Table 2) over each class's metal fraction, over the
baseline. Kargel (1994, section 3) is the second route: LL-chondrite metal
carries 50–220 ppm precious metals (the S complex computes to 57), while iron
meteorites range up to several hundred ppm.

---

## 3. The literature behind the reference values

Each entry names what it backs, so a number in the code can be traced here and
back. Values checked against the publication (or its abstract) when this
section was written; where only the journal is given, the volume and pages
were not.

The entries added in data contract 1.6.0 came through
[General_Research](https://github.com/loggger101/General_Research), the
evidence registry that extracts each source's numbers with their page
locations and records where they contradict this repo
(`revision_candidates.csv`). Each value used here was re-read from the paper's
PDF, or from its Crossref abstract where marked, except where an entry says
otherwise; volumes and pages are Crossref's.

**Diameters, albedos and absolute magnitudes**

- Fowler, J. W., and Chillemi, J. R. (1992), IRAS Minor Planet Survey,
  PL-TR-92-2049 — the 1329 km constant.
- Pravec, P., and Harris, A. W. (2007), Icarus 190, 250 — its derivation from
  V_sun = −26.762 (Campins et al. 1985).
- Mainzer, A., et al. (2011), *Thermal model calibration for minor planets
  observed with WISE/NEOWISE*, ApJ 736, 100 — ±10% diameter and ±25% albedo
  against radar and spacecraft: the merge's agreement tolerances.
- Mainzer, A., et al. (2011), *NEOWISE studies of spectrophotometrically
  classified asteroids: preliminary results*, ApJ 741, 90 — Table 1, Tholen M:
  median p_V 0.125, n = 33, SD 0.037, beside the catalog's 0.133 (n = 139);
  visible-selected samples bias class albedos upward. A comparator, not a
  replacement (General_Research rc-386, R520; not re-read here).
- Pravec, P., et al. (2012), *Absolute magnitudes of asteroids and a revision
  of asteroid albedo estimates from WISE thermal observations*, Icarus 221,
  365 — catalog H too bright by 0.4–0.5 mag near H ≈ 14: the H tolerance, and
  the independent confirmation of the NEOWISE-era albedo offset (README
  section 4).
- Buratti, B. J., et al. (2004), *Deep Space 1 photometry of the nucleus of
  Comet 19P/Borrelly*, Icarus 167, 16 — p_V 0.029 ± 0.006, the darkest
  measured whole body: `ALBEDO_FLOOR`.
- Buratti, B., and Veverka, J. (1984), *Voyager photometry of Rhea, Dione,
  Tethys, Enceladus and Mimas*, Icarus 58(2), 254–264,
  <https://doi.org/10.1016/0019-1035(84)90042-3> — Enceladus p_V 1.04 ±
  0.15, Bond albedo 0.9 ± 0.1 (publisher abstract); and Verbiscer, A.,
  French, R., Showalter, M., and Helfenstein, P. (2007), *Enceladus: cosmic
  graffiti artist caught in the act*, Science 315(5813), 815,
  <https://doi.org/10.1126/science.1134681> — E-ring satellites' mean
  geometric albedos "approximate or exceed unity". Why `ALBEDO_CEILING` is
  called a policy and not physics. They show a geometric albedo above 1 is
  physically possible; they do not show that a radiometric catalog fit at or
  above 1.0 is valid, which is what the ceiling screens (General_Research
  rc-780).
- Santos-Sanz, P., Lellouch, E., Fornasier, S., et al. (2012), *"TNOs are
  Cool": A survey of the trans-Neptunian region IV. Size/albedo
  characterization of 15 scattered disk and detached objects observed with
  Herschel-PACS*, A&A 541, A92, <https://doi.org/10.1051/0004-6361/201118541>
  — Table 6, p. 12: p_V falls with H across its 15 scattered-disk and
  detached objects (ρ = −0.88). This is the size-albedo trend
  `derive.ALBEDO_BEYOND_JUPITER_BY_H` mentions, as a sample-specific
  comparator only: the sample is small, and p. 3 says target selection
  favoured bright (low-H) objects. The bins' values are release medians, not
  taken from it (General_Research rc-779).
- Berthier, J., et al. (2023), A&A 671, A151 (the SsODNet citation above) —
  also Eq. (5), the same 1329 km relation; Fig. 5, X-complex densities bimodal
  by albedo (P sub-class, mean p_V 0.044, below 2000 kg/m³; M, 0.129, above),
  the first route to the X split;
  and ssoBFT at publication, 591 fields for 1,223,984 bodies.
- Campins et al. (1985) and IAU 2012 Resolution B2, in section 2 above — V_sun
  and the AU inside the 1329 km constant (General_Research rc-781).
- Trilling, D. E., et al. (2010), *ExploreNEOs. I. Description and first
  results from the Warm Spitzer Near-Earth Object Survey*, AJ 140(3),
  770–784, <https://doi.org/10.1088/0004-6256/140/3/770> (arXiv:1007.1009) —
  arXiv v1 printed p. 7: S asteroids in general have albedos above 0.15, C asteroids below
  0.10. Context for `enrich._class_from_albedo`'s 0.10 split, which is a coarse
  fallback convention: the paper leaves 0.10–0.15 unassigned, and does not
  support calling every p_V ≥ 0.10 body S. The 84.0% / 85.2% accuracies in the
  docstring are this catalog's own check, not the paper's (General_Research
  rc-695).

**Densities**

- Carry, B. (2012), *Density of asteroids*, Planet. Space Sci. 73, 98
  (arXiv:1203.4336) — the class averages in `DENSITY_EVIDENCE` (Table 3), the
  comet and TNO averages behind the density floor, and the Hygiea and
  Interamnia masses; Table 2's meteorite bulk densities (H 3.42, L 3.36,
  LL 3.22, CI 1.60, CM 2.25, CO 3.03, CV 2.79, CK 2.85, EH 3.47, HED 3.25,
  pallasite 4.76, mesosiderite 4.35 g/cm³) are `METEORITE_ANALOGUE_GCM3`; and
  Table 1's 617 Patroclus, 0.88 ± 0.17, is one of the P-type densities.
- Hanuš, J., et al. (2017), *Volumes and bulk densities of forty asteroids
  from ADAM shape modeling*, A&A 601, A114 — 87 Sylvia, "the only P-type
  asteroid in our sample", 1.39 ± 0.08 (the P density); and in its Table 6,
  433 Eros 2.67 ± 0.10 from NEAR (Veverka et al. 2000), the S macroporosity
  check. (General_Research files it as `adam_2017`.)
- Yeomans, D. K., et al. (2000), *Radio science results during the
  NEAR-Shoemaker spacecraft rendezvous with Eros*, Science 289, 2085 —
  Eros's mass, 6.687e15 kg, and its volume, 2503 ± 25 km³: since 1.9.0 the
  catalog's Eros diameter, the 16.846 km sphere of that volume
  (`merge.SHAPE_MODEL_VOLUMES`), so its density is 2.67. The volume as JPL
  SBDB quotes it from this paper (diameter 16.84 ± 0.06, "sphere having the
  measured volume", density 2.67 ± 0.03), and the mass as SsODNet's ssoCard
  cites it; the paper itself not re-read here. General_Research rc-174.
- Thomas, P. C., et al. (2000), *The Shape of Eros from NEAR Imaging Data*,
  Icarus 145(2), 348-350, <https://doi.org/10.1006/icar.2000.6406> (SsODNet
  BibRef 2000Icar..145..348T) — the source ssoBFT gives for its 17.6 km Eros
  diameter, which is not a volume-equivalent sphere and which the catalog
  replaces with Yeomans et al.'s volume (`merge.SHAPE_MODEL_VOLUMES`). Cited
  as ssoBFT attributes it; the paper itself not read here (General_Research
  rc-841).
- Park, R. S., et al. (2025), *A small core in Vesta inferred from Dawn's
  observations*, Nat. Astron. 9, 824 (CC BY) — p. 830: Vesta's volume (7.49
  ± 0.01) × 10⁷ km³ from the SPC shape, mass 2.59028 × 10²⁰ kg, bulk density
  3.458 ± 0.005 g/cm³. Since 1.10.0 the catalog's Vesta diameter, 522.99 km.
  Read here; JPL SBDB quotes the same paper (522.77 km, 3.460).
- Daly, M. G., et al. (2020), *Hemispherical differences in the shape and
  topography of asteroid (101955) Bennu*, Sci. Adv. 6, eabd3649 (CC BY) —
  Table 1: OLA shape volume 0.061354 ± 0.00006 km³, bulk density 1194 ± 3
  kg/m³, average radius 242.22 m (which JPL SBDB doubles into its 0.48444
  km). Since 1.10.0 the catalog's Bennu diameter, 0.48934 km. Read here.
- Kretlow, M. (2022), *An astrometric mass estimate for asteroid (223) Rosa*,
  A&A 668, A141 — Rosa 1.2 ± 0.5 g/cm³, and ~1.3 as the typical P-type
  density: the P density.
- Dziadura, K., et al. (2023), *The Yarkovsky effect and bulk density of
  near-Earth asteroids from Gaia DR3*, A&A 680, A77 — Yarkovsky densities of
  57 NEAs (Table A.1): S-types median 1.37 over 23, Q-types 1.47 over 9, at
  most 2.79 (1862 Apollo); 2100 Ra-Shalom, K, 1.28 +0.33/−0.51. The `small`
  entries of `DENSITY_EVIDENCE` and the Q density. Read by General_Research
  (R73) from the CC BY publisher PDF; not re-read here.
- Chesley, S. R., et al. (2014), *Orbit and bulk density of the OSIRIS-REx
  target asteroid (101955) Bennu*, Icarus 235, 5 — 1260 ± 70 kg/m³ from the
  Yarkovsky drift, before the spacecraft, and macroporosity 40 ± 10% against
  likely analogue meteorites: the second Bennu route, and the C-complex
  macroporosity check.
- Carry, B., Vachier, F., Berthier, J., et al. (2019), *Homogeneous internal
  structure of CM-like asteroid (41) Daphne*, A&A 623, A132,
  <https://doi.org/10.1051/0004-6361/201833898>, Table 3 — Daphne's mass
  from Peneius's orbit, (6.10 ± 0.89) × 10¹⁸ kg, with "Uncertainties are
  given at 3σ." SsODNet carries the bar with no confidence field; since 1.17.0
  the catalog publishes it unchanged with `estimated_mass_sigma_level` 3
  (`merge.MASS_SIGMA_LEVELS`; General_Research rc-1023). Its Table 1 diameter,
  187 ± 21.5 km, is also 3 sigma; the catalog's 187.611 ± 6.365 km is
  SsODNet's combination of three estimates. Read by General_Research (R1106),
  not re-read here.
- Siltala, L., and Granvik, M. (2021), *Mass and density of asteroid (16)
  Psyche*, ApJL 909, L14 — 3.88 ± 0.25 g/cm³ from ten close encounters.
- Farnocchia, D., et al. (2024), *Mass, density, and radius of asteroid (16)
  Psyche from high-precision astrometry*, AJ 168, 21 — GM 1.601 ± 0.017
  km³/s², volume 5.75 × 10⁶ km³, 4172 ± 145 kg/m³ (Crossref abstract; the GM
  over the volume reproduces the density). With Siltala & Granvik and
  SsODNet's 4.14, the Psyche range 3.8–4.2 in the M and Xk rows.
- Elkins-Tanton, Asphaug, Bell III, et al. (2020),
  *Observations, meteorites, and models: A preflight assessment of the
  composition and formation of (16) Psyche*, JGR Planets 125, e2019JE006296,
  <https://doi.org/10.1029/2019JE006296> — the Psyche density and
  metal-content scope the M row's note cites: between ~30 and ~60 vol% metal
  (conclusions, PDF p. 19). A preflight review of one body, not a class value
  (General_Research rc-665).
- Rubin and Burbine (2026), *No exotic matter in asteroids*,
  Eur. Phys. J. Plus 141, 175, <https://doi.org/10.1140/epjp/s13360-026-07415-z>
  — §2.2, p. 175: ~8 g/cm³, a non-porous Fe-Ni core fragment (~90 wt% Fe,
  ~10 wt% Ni), is the approximate upper limit on an asteroid's density.
  `physics._IRON_CEILING`, the release gate's 8.0, is that rounded
  composition limit; the named groups are screened by their stricter 3.6 and
  5.0 ceilings (General_Research rc-609).
- Ferrais, M., et al. (2022), *M-type (22) Kalliope: A tiny Mercury*, A&A 662,
  A71 — 4.40 ± 0.46 g/cm³, the densest asteroid measured: the 5.0 ceiling.
- Consolmagno, G. J., Britt, D. T., and Macke, R. J. (2008), *The significance
  of meteorite density and porosity*, Chemie der Erde 68, 1; Macke, R. J., et
  al. (2011), *Density, porosity, and magnetic susceptibility of carbonaceous
  chondrites*, MAPS 46, 1842 — carbonaceous grain densities, CI 2.42 to CB
  5.66: the 3.6 carbonaceous ceiling. Warning: Macke et al. measure CO grain
  densities of 2.99–3.78 over 33 stones (p. 1854; Lance CO3.5 3.78 ± 0.04,
  Table 1), and a Type 3 average of 3.63, maximum 3.74 (Table 2), so 3.6 is
  not the densest CO/CV grain density. It is kept as a provisional screen:
  these are meteorite grain densities, not asteroid bulk densities, and they
  do not by themselves give a replacement (General_Research rc-610).
- Macke, R. J., et al. (2010), *Enstatite chondrite density, magnetic
  susceptibility, and porosity*, MAPS 45, 1513 — bulk 3.55, grain 3.66: the Xe
  estimate.
- Pätzold, M., et al. (2016), *A homogeneous nucleus for comet
  67P/Churyumov–Gerasimenko from its gravity field*, Nature 530, 63 — 0.533 ±
  0.006 g/cm³; Thomas, P., A'Hearn, M., Veverka, J., et al. (2013), *The
  nucleus of Comet 9P/Tempel 1: Shape and geology from two flybys*, Icarus
  222(2), 453-466, <https://doi.org/10.1016/j.icarus.2012.02.037> (NASA NTRS
  20140010174) — 9P/Tempel 1, 470 +780/−230 kg/m³ (p. 455), so 0.47
  +0.78/−0.23 g/cm³ and a lower end of 0.24: the density floor. Until 0.13.6
  this read −0.24, the lower end written as the uncertainty (General_Research
  rc-847, rc-848).
- Lauretta, D. S., et al. (2019), *The unexpected surface of asteroid (101955)
  Bennu*, Nature 568, 55 — 1.190 ± 0.013 g/cm³; Fujiwara, A., et al. (2006),
  *The rubble-pile asteroid Itokawa as observed by Hayabusa*, Science 312,
  1330 — 1.9 ± 0.13: why the B and Sq estimates sit below Carry's large-body
  averages.
- Newer solutions beside Carry (2012) Table 1's historical values in
  `DENSITY_EVIDENCE` (1.14.0; General_Research rc-911, rc-912, rc-918,
  rc-919, rc-927), read by General_Research and not re-read here:
  Pajuelo, M., et al. (2018), *Physical, spectral, and dynamical properties of
  asteroid (107) Camilla and its satellites*, Icarus 309, 134,
  <https://doi.org/10.1016/j.icarus.2018.03.003> — 254 km volume-equivalent,
  1.12 × 10¹⁹ kg, 1.28 ± 0.13 g/cm³ at 3 sigma; Marchis, F., et al. (2021),
  *(216) Kleopatra, a low density critically rotating M-type asteroid*, A&A
  653, A57, <https://doi.org/10.1051/0004-6361/202140874> — 118.75 km primary,
  3.38 ± 0.50 g/cm³, with Brož, M., et al. (2021), *An advanced multipole
  model for (216) Kleopatra triple system*, A&A 653, A56,
  <https://doi.org/10.1051/0004-6361/202140901> — primary mass 2.97 × 10¹⁸
  kg; Vernazza et al. (2021, above), Table 1 — 45 Eugenia 188 km, 5.8 × 10¹⁸
  kg, 1.66 ± 0.07, and 130 Elektra 199 km, 6.4 × 10¹⁸ kg, 1.55 ± 0.07;
  Hanuš et al. (2017, above), §4.1 — Eugenia 186 km, 1.69 ± 0.11; Fuksa et
  al. (2023), *An advanced multipole model of the (130) Elektra quadruple
  system*, A&A 677, A189, <https://doi.org/10.1051/0004-6361/202346386> —
  201 km, 6.606 × 10¹⁸ kg, 1.536 ± 0.038; Carry, B., et al. (2021),
  *Evidence for differentiation of the most primitive small bodies*, A&A 650,
  A129, <https://doi.org/10.1051/0004-6361/202140342> — 87 Sylvia 271 ± 5
  km, (1.44 ± 0.01) × 10¹⁹ kg, 1.378 ± 0.045.
- Kretlow, M. (2024), *Size, Mass and Density of Asteroids (SiMDA)*,
  <https://astro.kretlow.de/simda/catalog/> (EPSC 2020, doi:10.5194/epsc2020-690)
  — Cb median 1.79 g/cm³ (N = 13, mean 1.72), above the Cb estimate's 1.40,
  which keeps Carry (2012) Table 3's tighter subsets (1.43 ± 0.74, N = 6, at
  50%; 1.25 ± 0.21, N = 3, at 20%). The gap is recorded, not reconciled
  (General_Research rc-562).

**Measured bodies: the papers behind selected values**

A body's measured diameter and mass come from whichever source wins the merge
(README, "What it does"), and the catalog row names the source, not the paper.
Since 0.13.13 a release's `ssodnet_property_refs.csv` gives the ssoCard
reference for each SsODNet value of a body with an SsODNet mass or density,
and says whether the card still agrees with the imported value. The entries
below name the papers behind the values for bodies General_Research checked
(R1054–R1068), with the ssoCards and JPL SBDB physical parameters as read on
2026-12-03; the papers are not re-read here. Where SsODNet combines several
estimates into one, its value and sigma are a weighted combination of its
DataCloud entries (Berthier et al. 2023, Eqs. 1–2; General_Research
reproduced Daphne's diameter so, rc-1023): a formal uncertainty of the
combination, which can be far smaller than any one study's, not a study's own
error bar. A density is this catalog's calculation from the selected mass and
diameter unless a row says otherwise.

- **253 Mathilde** (rc-937). Diameter 53.0 ± 2.6 km and mass (1.030 ±
  0.0438) × 10¹⁷ kg, both SsODNet, whose card cites Thomas et al. (1999) and
  Yeomans et al. (1997). Thomas, P. C., et al. (1999), *Mathilde: size,
  shape, and geology*, Icarus 140, 17, <https://doi.org/10.1006/icar.1999.6121>,
  Table I, p. 19 — mean radius 26.5 ± 1.3 km, doubled to the catalog's 53.0 ±
  2.6; nominal volume 78,000 km³, a 53.011 km sphere, so the two agree.
  Yeomans, D. K., et al. (1997), *Estimating the mass of asteroid 253 Mathilde
  from tracking data during the NEAR flyby*, Science 278, 2106,
  <https://doi.org/10.1126/science.278.5346.2106> — (1.033 ± 0.044) × 10¹⁷ kg;
  the catalog's 1.030 ± 0.0438 is Carry (2012) Table A.1's entry M14 for it.
- **21 Lutetia** (rc-938). Diameter 98 ± 2 km (JPL SBDB, citing Sierks et
  al.) and mass (1.700 ± 0.014) × 10¹⁸ kg (SsODNet, citing Pätzold et al.).
  Sierks, H., et al. (2011), *Images of asteroid 21 Lutetia*, Science 334,
  487, <https://doi.org/10.1126/science.1207325> — 98 ± 2 km, volume (5.0 ±
  0.4) × 10⁵ km³, 3.4 ± 0.3 g/cm³. Pätzold, M., et al. (2011), *Asteroid 21
  Lutetia: low mass, high density*, Science 334, 491,
  <https://doi.org/10.1126/science.1209389> — (1.700 ± 0.017) × 10¹⁸ kg. The
  catalog's sigma is 17.6% smaller than the paper's and equals Carry (2012)
  Table A.1's entry M104, which cites Pätzold et al.; where SsODNet took the
  smaller sigma from is not established.
- **951 Gaspra** (rc-939). Diameter 12.2 km with no sigma, from JPL SBDB,
  which cites a 2001 e-mail from D. Yeomans; SsODNet's card gives 12.2 ± 0.8
  km citing Thomas et al. (1994). Veverka, J., et al. (1994), *Galileo's
  encounter with 951 Gaspra: overview*, Icarus 107, 2,
  <https://doi.org/10.1006/icar.1994.1002> — average radius 6.1 ± 0.4 km,
  doubled to 12.2 ± 0.8, the uncertainty of the doubled average radius;
  principal diameters 18.2, 10.5 and 8.9 km. JPL wins the merge, so the row
  keeps JPL's convention and no sigma.
- **2867 Šteins** (rc-940). Diameter 5.160 ± 0.167 km from JPL SBDB, which
  cites the NEOWISE fit (Mainzer et al. 2011, ApJ 741, 68; PDS
  EAR_A_COMPIL_5_NEOWISEDIAM_V1_0). The Rosetta shape, a comparison only:
  Farnham and Jorda (2013), *Plate Shape Model of Asteroid Steins V1.0*,
  NASA PDS RO-A-OSINAC/OSIWAC-5-STEINS-SHAPE-V1.0 — mean radius 2.70 ± 0.2 km,
  volume-equivalent radius 2.63 ± 0.2 km, volume 76 ± 11 km³, so an
  equal-volume diameter of 5.26 ± 0.40 km, which SsODNet's card also gives
  (5.26 ± 0.26). The inferred mass uses 5.160; 5.26 would raise it 5.93%.
- **243 Ida** (rc-960). Diameter 31.4 ± 1.2 km and mass (4.2 ± 0.6) × 10¹⁶
  kg, both SsODNet, whose card cites Thomas et al. (1996) and Belton et al.
  (1996). Thomas, P. C., et al. (1996), *The shape of Ida*, Icarus 120, 20,
  <https://doi.org/10.1006/icar.1996.0033> — mean radius 15.7 ± 0.6 km,
  volume 16,100 ± 1,900 km³. Belton, M. J. S., et al. (1996), *Galileo's
  encounter with 243 Ida: an overview of the imaging experiment*, Icarus
  120, 1, <https://doi.org/10.1006/icar.1996.0032> — the mass from Dactyl's
  orbit and a density of 2.6 ± 0.5. The catalog's 2.59 is computed from size
  and mass.
- **2 Pallas** (rc-961). Diameter 512.588 ± 5.336 km, SsODNet's combination
  of four shape solutions (Vernazza et al. 2021, Carry et al. 2010, Marsset
  et al. 2020, Hanuš et al. 2017); mass (2.0526 ± 0.0049) × 10²⁰ kg, its
  combination of 33 estimates. Comparators: Marsset, M., et al. (2020), *The
  violent collisional history of aqueously evolved (2) Pallas*, Nat. Astron.
  4, 569, <https://doi.org/10.1038/s41550-019-1007-5>, p. 570 — 513 ± 6 km,
  (2.04 ± 0.03) × 10²⁰ kg; Vernazza, P., et al. (2021), *VLT/SPHERE imaging
  survey of the largest main-belt asteroids*, A&A 654, A56,
  <https://doi.org/10.1051/0004-6361/202141781>, Table 1 — 511 ± 4 km,
  (2.042 ± 0.027) × 10²⁰ kg, a mass sigma 5.56 times the catalog's. The
  catalog's density agrees with both.
- **10 Hygiea** (rc-962). Diameter 428.923 ± 11.522 km, SsODNet's
  combination of three shape solutions; mass (8.2173 ± 0.0497) × 10¹⁹ kg, of
  33 estimates; the release flags the mass sources as disagreeing, and that
  flag stays. Comparators: Vernazza, P., et al. (2020), *A basin-free
  spherical shape as an outcome of a giant impact on asteroid Hygiea*, Nat.
  Astron. 4, 136, <https://doi.org/10.1038/s41550-019-0915-8>, pp. 136–137 —
  434 ± 14 km, (8.32 ± 0.80) × 10¹⁹ kg; Vernazza et al. (2021), Table 1 —
  433 ± 8 km, (8.74 ± 0.69) × 10¹⁹ kg.
- **704 Interamnia** (rc-963). Diameter 332.0 ± 5.41 km (SsODNet, of
  Vernazza et al. 2021 and Hanuš et al. 2020); mass (3.2274 ± 0.0458) × 10¹⁹
  kg, of 31 estimates. Hanuš, J., et al. (2020), *(704) Interamnia: a
  transitional object between a dwarf planet and a typical irregular-shaped
  minor body*, A&A 633, A65, <https://doi.org/10.1051/0004-6361/201936639>,
  Table 2 — 332 ± 6 km and a combined mass of (3.79 ± 1.28) × 10¹⁹ kg; its
  Table A.4 restates INPOP08 (Fienga, A., et al. 2009, *INPOP08, a 4-D
  planetary ephemeris*, A&A 507, 1675, Table 3) as (3.23 ± 0.02) × 10¹⁹ kg,
  close to the catalog's central value, but INPOP08 is one of the 31 inputs,
  so closeness is not attribution. JPL SBDB lists GM 5 km³/s² (Landgraf
  1992, IAU Symp. 152), with no sigma.
- **1620 Geographos** (rc-964). Diameter 2.441 ± 0.044 km and density 2.100
  g/cm³, SsODNet, citing Rozitis and Green (2014); SsODNet's mass, 1.599 ×
  10¹³ kg, is its own product of that density and diameter (the card cites
  Berthier et al. 2023 for it), not an independent measurement. Rozitis, B.,
  and Green, S. F. (2014), *Physical characterisation of near-Earth asteroid
  (1620) Geographos*, A&A 568, A43, <https://doi.org/10.1051/0004-6361/201323090>,
  Tables 3–4 — a light-curve shape's effective diameter 2.46 ± 0.03 km (the
  radar equatorial diameter is 5.04 ± 0.07), and from the Yarkovsky drift a
  density of 2,100 +550/−450 kg/m³ and mass (1.62 +0.39/−0.33) × 10¹³ kg.
- **4179 Toutatis** (rc-965). Diameter 2.725 ± 0.194 km (SsODNet, citing
  Huang et al. 2013), density 0.727 g/cm³ (citing Dziadura et al. 2023), and
  a mass SsODNet computes from the two. Huang, J., et al. (2013), *The
  ginger-shaped asteroid 4179 Toutatis*, Sci. Rep. 3, 3411,
  <https://doi.org/10.1038/srep03411>, Table 1 — the cube root of its three
  maximum extents is 2.72457 km, a mean extent, not a volume-equivalent
  diameter; Hudson, R. S., Ostro, S. J., and Scheeres, D. J. (2003),
  *High-resolution model of asteroid 4179 Toutatis*, Icarus 161, 346,
  <https://doi.org/10.1016/S0019-1035(02)00042-8> — the radar
  equal-volume ellipsoid is 2.44973 km, so the catalog's sphere is 1.376
  times the radar volume. Dziadura et al. (2023), Table A.1, fit 727
  +226/−245 kg/m³ with 2.73 ± 0.19 km citing Huang, which is why the
  density and the catalog's diameter reproduce the mass. Whether to move
  Toutatis to the radar volume is open (General_Research rc-965).
- **185851 (2000 DP107)** (rc-894). Since 1.16.0 the diameter is the
  primary's radar volume, 0.337 km³ ± 15%, as a 0.863 km sphere
  (`merge.SHAPE_MODEL_VOLUMES`), beside SsODNet's mass, 4.62 × 10¹¹ kg: 1.37
  g/cm³, where SsODNet's 0.960 km gave 1.00. Naidu et al. (2015),
  *Radar imaging and characterization of the binary near-Earth asteroid
  (185851) 2000 DP107*, AJ 150, 54,
  <https://doi.org/10.1088/0004-6256/150/2/54>, Table 3 and §3.5 — primary
  extents 0.992, 0.938 and 0.964 km, primary mass (4.656 ± 0.43) × 10¹¹ kg,
  density 1.381 ± 0.244 g/cm³. Read by General_Research (R1028).
- **Binaries: the row is the system** (rc-895, rc-903, rc-904). Until 1.18.0
  one row held one component's or an area-equivalent diameter beside the
  system's mass, and the density was computed from the two. Since 1.18.0, by
  the owner's decision, the diameter is the sphere of both components'
  summed volume (`merge.SHAPE_MODEL_VOLUMES`): Patroclus 128.71 km and 1.27
  g/cm³, Antiope 101.55 km and 1.52, Hermes 0.7131 km with its measured 1.81
  g/cm³ setting the mass, 3.44 × 10¹¹ kg. What each source gave:
  - *617 Patroclus*. Diameter 106 ± 11 km, SsODNet, whose card cites
    MacLennan et al. (2022); it equals Patroclus's own thermal diameter in
    Mueller et al. (2010), *Eclipsing binary Trojan asteroid Patroclus:
    thermal inertia from Spitzer observations*, Icarus 205, 505,
    <https://doi.org/10.1016/j.icarus.2009.07.043> (Menoetius 98 ± 10 km;
    system area-equivalent 145 ± 15 km). Mass 1.418 × 10¹⁸ kg, SsODNet,
    citing Marchis et al. (2006) and Brozović et al. (2024), the SYSTEM's, as
    Grundy et al. (2018), *The upcoming mutual event season for the
    Patroclus–Menoetius Trojan binary*, Icarus 305, 198, Table 2, gives it
    (1.410 ± 0.029 × 10¹⁸ kg). System mass over one component's sphere gives
    the row's 2.27 g/cm³; over both components' volumes (a 128.71 km
    sphere) it is 1.27.
  - *90 Antiope*. Diameter 97.64 ± 3.08 km, SsODNet, citing Bartczak et al.
    (2014, MNRAS 443, 1802), whose two SAGE components (radii 40.4 and 40.2
    km) make a 101.55 km equal-volume sphere; mass 8.31 × 10¹⁷ kg, SsODNet's
    combination of Merline et al. (2002), Descamps et al. (2007) and
    Bartczak et al. (2014), a system mass. Descamps et al. (2009), *A
    giant crater on 90 Antiope?*, Icarus 203, 102, Tables 1 and 3: (8.3 ±
    0.2) × 10¹⁷ kg and 1.28 ± 0.04 g/cm³ with the crater; the row gives 1.71.
    Which published figure the 97.64 km reproduces is not established.
  - *69230 Hermes*. Diameter 0.80 ± 0.037 km (SsODNet, citing Marchis et al.
    2012 and Masiero et al. 2020): the SYSTEM's area-equivalent thermal size
    in Marchis, F., et al. (2012), *Multiple asteroid systems: dimensions and
    thermal properties from Spitzer Space Telescope and ground-based
    observations*, Icarus 221, 1130, §6.4.10 (each component 566 ± 71 m;
    two such spheres are a 0.713 km equal-volume sphere). Density 1.81
    g/cm³, citing Descamps (2008), from mutual events (card method
    `Bin-PheMu`); the MASS, 4.85 × 10¹¹ kg with no sigma, is SsODNet's
    product of that density and the 0.80 km sphere (card method `Computed`,
    Berthier et al. 2023), not an independent measurement, though the row
    marked it measured. With the 0.713 km volume the same density gives 3.44
    × 10¹¹ kg, which the catalog now publishes, `mass_measured` False and
    `density_measured` True.
- **3548 Eurybates** (rc-928, open). Diameter 69.3 ± 1.4 km and mass (1.499 ±
  0.034) × 10¹⁷ kg, both SsODNet, whose card cites Mottola et al. (2023) for
  the diameter and Brown et al. (2021) with Varfolomeev & Emelyanov (2025)
  for the mass. Mottola et al. (2023), *Shape models of Lucy targets
  (3548) Eurybates and (21900) Orus from disk-integrated photometry*, PSJ 4,
  18, <https://doi.org/10.3847/PSJ/acaf79>, Table 3 and §4.5 — 69.3 km is a
  SURFACE-equivalent diameter,
  and the convex model's volume is 1.67 × 10⁵ km³, which at the catalog's mass
  gives 0.898 g/cm³ against the sphere's 0.860; it is not adopted because the
  volume's uncertainty was not read. Brown et al. (2021), *The orbit
  and density of the Jupiter Trojan satellite system Eurybates–Queta*, PSJ 2,
  170, <https://doi.org/10.3847/PSJ/ac07b0>, §3 — (1.51 ± 0.03) × 10¹⁷ kg,
  1.1 ± 0.3 g/cm³ on a WISE volume. Mottola et al. classify
  Eurybates C by its phase curve; the catalog's P is SsODNet's label.

**Composition**

- DeMeo, F. E., et al. (2009), Icarus 202, 160 — the Bus-DeMeo classes.
- Fornasier, S., Clark, B. E., and Dotto, E. (2011), *Spectroscopic survey of
  X-type asteroids*, Icarus 214, 131 — p. 5, the convention for Tholen's
  classes: an X-type with a measured albedo is E above p_V 0.3, M from 0.1 to
  0.3, P below 0.1. `taxonomy.X_SPLIT_BOUNDS`; on the release they reproduce
  80 of JPL's 83 E, M and P labels.
- Fornasier, S., et al. (2010), *Spectroscopic survey of M-type asteroids*,
  Icarus, doi:10.1016/j.icarus.2010.07.001 — 13 of 24 Tholen M-types are
  Bus-DeMeo Xk: why Xk, not Xe, carries the metal-rich row.
- Pearson, V. K., et al. (2006), *Carbon and nitrogen in carbonaceous
  chondrites*, MAPS 41, 1899 — CI chondrites 3.5–3.9 wt% C.
- Lauretta, D. S., et al. (2024), *Asteroid (101955) Bennu in the laboratory*,
  MAPS, doi:10.1111/maps.14227 — Bennu 4.5–4.7 wt% C, Ryugu ~4.0: the
  C-complex carbon fraction. Also p. 2481: the sample holds 0.84–0.95 wt% H,
  at most 7.5–8.5 wt% H2O, beside the B row's 0.20 ice, a class scenario
  (General_Research rc-334); and p. 2475, Fig. 18: one aggregate,
  OREX-803079-0, shows ~0.3% pentlandite against 15.6% Fe,Ni-sulfide by
  SEM-EDS count, beside the CI sulfide split's 0.30 (rc-1094).
- Kaplan et al. (2026), *Water and hydroxyl on asteroid Bennu*, MAPS (early
  view), and King, A. J., et al. (2026), MAPS 61, 1077, p. 1088 — Bennu's
  hydration mostly OH, interlayer water up to ~2 wt%: the same review
  (rc-334). Read by General_Research, not re-read here.
- Smith, C. L., et al. (2004), MAPS 39, 2009, p. 2028 — CV chondrites
  0.3–1.8 wt% C, mean 0.77: beside K's 0.08, a scenario with no source
  (rc-350).
- DeMeo, F. E., and Carry, B. (2015), *The compositional structure of the
  asteroid belt*, Asteroids IV, 13 — pp. 16–18, the X complex is
  compositionally degenerate (rc-346); Table 1, Gaffey's S subclasses against
  Bus-DeMeo labels, with no mass shares (rc-419).
- Kwon, Y. G., Hasegawa, Fornasier, Ishiguro and Agarwal (2022), *Probing the surface environment of large T-type asteroids*, A&A
  666, A173, <https://doi.org/10.1051/0004-6361/202243816> — large T-types
  match CI better than Tagish Lake, whose carbon T borrows (rc-353).
- Scott, E. R. D., et al. (2015), Asteroids IV, 573, p. 578 — A-type olivine
  ~70–90% (magnesian) to monomineralic (ferroan) (rc-351).
- Abell, P. A., and Gaffey, M. J. (2000), LPSC XXXI — 349 Dembowska OPX:OL
  45:55 (rc-348).
- Cloutis, E. A., et al. (2006), MAPS 41, 1147, p. 1159 — 3628 Božněmcová,
  clinopyroxene- and plagioclase-rich (rc-352).
- Lindgren, P., et al. (2020), GCA 289, 69, Table 2 — ALH 83100 pyrrhotite 0.9,
  pentlandite 1.2 vol% (rc-380).
- Grady, M. M., et al. (2002), MAPS 37, 713 — ~2% of Tagish Lake's organic
  matter solvent soluble, against the model's 0.60 (rc-384).
  These nine were read by General_Research as comparators for unsourced
  numbers; none supplies a replacement, and none is re-read here. Since
  0.15.1 the code labels each of those numbers a scenario beside its
  comparator.
- Comparators named in 0.15.1's comments, read by General_Research and not
  re-read here. Each keeps the sample, surface or body scope it was cited
  for, and none is a class value:
  - Rivkin, A. S., et al. (2025), *Observations and quantitative compositional
    analysis of Ceres, Pallas, and Hygiea using JWST/NIRSpec*, PSJ 6, 9,
    <https://doi.org/10.3847/PSJ/ad944c> — Table 3: weighted surface H 0.88
    (Pallas) and 0.53 wt% (Hygiea), beside the B and C water priors
    (rc-1078).
  - Milliken et al. (2026), *The role of composition in the spectral
    evolution of carbonaceous asteroids as informed by Bennu sample return*,
    MAPS, <https://doi.org/10.1111/maps.70179> — Fig. 14a: (142) Polana,
    blue in the visible and red in the near-IR, with a 2.71 µm OH band: one
    body that reads B or C by wavelength (rc-1075).
  - Arredondo et al. (2024), *Detection of molecular H2O on nominally
    anhydrous asteroids*, PSJ 5, 37, <https://doi.org/10.3847/PSJ/ad18b8> —
    trace molecular surface water on S-types 7 Iris and 20 Massalia; and
    Jarmak et al. (2024), *Estimate of water and hydroxyl abundance on
    asteroid (16) Psyche from JWST data*, PSJ,
    <https://doi.org/10.3847/PSJ/ad66b9> — mostly OH, molecular water at
    most 39 ppm. Beside the S, Xk and M zero ice credit (rc-1084).
  - Rivkin, A. S., et al. (2011), *Asteroid 21 Lutetia at 3 µm: observations
    with IRTF SpeX*, Icarus 216, <https://doi.org/10.1016/j.icarus.2011.08.009>;
    and Coradini, A., et al. (2011), *The surface composition and temperature
    of asteroid 21 Lutetia as observed by Rosetta/VIRTIS*, Science 334, 492,
    <https://doi.org/10.1126/science.1204062> — region-dependent band depths
    and chondritic surface material on the body whose albedo routes it to M's
    0.50 metal, a class inference (rc-1083).
  - Vernazza, P., et al. (2016), *Compositional homogeneity of CM parent
    bodies*, AJ 152, 54, <https://doi.org/10.3847/0004-6256/152/3/54>; and
    Sanderson et al. (2026), *Insights into the size and number of CM
    chondrite parent bodies from thermal modelling and links to asteroids*,
    J. Geol. Soc. 183, <https://doi.org/10.1144/jgs2026-033>, Tables 1–2 —
    Ch/Cgh spectra against CM, and CM1s tied to 13 Egeria and 19 Fortuna:
    why Cgh's CH/CK analogue is called a scenario (rc-1019).
- Glavin, D. P., et al. (2025), *Abundant ammonia and nitrogen-rich soluble
  organic matter in samples from asteroid (101955) Bennu*, Nat. Astron. 9,
  199 — Bennu's total C re-measured on their own extracts, 4.5–4.7 wt%; and
  in Extended Data Table 1, Tagish Lake 4.11 ± 0.12 and 4.13 ± 0.12 wt% C and
  Tarda 3.65–3.78, the D, Z, T, P carbon fraction since 1.10.0 (re-read from
  the page; General_Research rc-075).
- Wong, I., et al. (2024), *JWST near-infrared spectroscopy of the Lucy
  Jupiter Trojan flyby targets: evidence for OH absorption, aliphatic
  organics, and CO2*, PSJ 5, 87 (arXiv:2311.11531) — no
  surface water ice, modelled ice depleted to ~10 m depth: why 1.10.0 keeps
  D and P ice rather than a comet's 0.3–0.4 (General_Research rc-013). Read
  by General_Research (arXiv copy), not re-read here.
- Lodders, K. (2010), *Solar system abundances of the elements*, Astrophys.
  Space Sci. Proc., 379–417 (arXiv:1010.2746) — Table 2, CI chondrites: C
  34,800 ± 3,500 ppm (3.48 wt%), the carbon fraction; Ru 0.686, Rh 0.139,
  Pd 0.558, Os 0.493, Ir 0.469, Pt 0.947 ppm, 3.29 ppm in all, and Au
  0.146: 3.438 ppm PGM+Au, from which 1.9.0 computes the S-complex, Q, K and
  L PGM factors. Lodders, K., and Palme, H. (2009), 72nd Meteoritical Society
  meeting abstract, Table 1, gives the same seven values; both re-read from
  the PDFs.
- Yokoyama, T., et al. (2023), *Samples returned from the asteroid Ryugu are
  similar to Ivuna-type carbonaceous meteorites*, Science 379, eabn7850 —
  Ryugu total C 4.63 ± 0.23 wt%. Read by General_Research (R73) from the
  author's version; not re-read here. Also p. 8: 6.84 wt% H2O, 6.54 of it
  structural OH: the comparator for the C row's 0.15 ice fraction, which
  stands for bound water (General_Research rc-367, R501).
- Devogèle, M., Moskovitz, N., Thirouin, A., et al. (2019), *Visible
  spectroscopy from MANOS: taxonomic dependence on asteroid size*, AJ 158,
  196, <https://doi.org/10.3847/1538-3881/AB43DD>, Table 6 — 2018 DT is Q
  from its DCT spectrum of 2018-02-25; Virkki, A. K., et al. (2022), *Arecibo
  planetary radar observations of near-Earth asteroids: 2017 December–2019
  December*, PSJ 3, 222, <https://doi.org/10.3847/PSJ/ac8b72>, Table 1,
  repeats it. Since 1.17.0 the catalog takes Q over SsODNet's M (Mahlke et
  al. 2022, below), which needs an albedo 2018 DT has never had measured
  (`merge.SPECTRAL_TYPE_OBSERVATIONS`, General_Research rc-878). Read by
  General_Research, not re-read here.
- Mahlke, M., Carry, B., and Mattei, P.-A. (2022), *Asteroid taxonomy from
  cluster analysis of spectrometry and albedo*, A&A 665, A26 — the scheme
  SsODNet prefers, so its classes (Z, and the P, M and E labels) reach the
  catalog through ssoBFT.
- Jarosewich, E. (1990), *Chemical analyses of meteorites: A compilation of
  stony and iron meteorite analyses*, Meteoritics 25, 323 — Fe-Ni-Co metal in
  H 17.8, L 8.33 and LL 3.56 wt%: the S-complex metal fraction.
- Kargel, J. S. (1994), *Metalliferous asteroids as potential sources of
  precious metals*, JGR 99(E10), 21129 — LL-chondrite metal 1.2–5.3% carrying
  50–220 ppm precious metals: the PGM caveat.
- Cannon, K. M., Gialich, M., and Acain, J. (2023), *Precious and structural
  metals on asteroids*, Planet. Space Sci. 225, 105608 (CC BY-NC-ND) — Table
  2: measured iron-meteorite PGM (six PGMs, no Au) median 40.78 ppm, 10th–90th
  percentile 14.70–107.86 ppm; p. 6, no remote way to place an asteroid in
  that distribution. Why the 37 ppm baseline is called an assumption and the
  class factors scenarios (General_Research rc-368, rc-369). Read by
  General_Research (R502, R503), not re-read here.

**Everything in a class (`comp_makeup`, 0.22.0)**

Cited as `asteroid_catalog/makeup.py` cites them, beyond the entries below.

- Marty, B., Alexander, C. M. O'D., and Raymond, S. N. (2013), Rev. Mineral.
  Geochem. 75, 149 ([arXiv 1211.2814](https://arxiv.org/abs/1211.2814)) — Table
  4, bulk carbon by chondrite group, and the sentence on carbon lost by the type
  3-4 transition. Read from the arXiv copy.
- Dunn et al. (2010), Table 5, wt%, the L4-6 and LL4-6 rows; King et al. (2015),
  Table 1, vol%, Orgueil; Howard et al. (2011) in Lee & Lindgren (2016), Table 4,
  vol%, Murchison: full references below.
- Howard, K. T., et al. (2009), GCA 73, 4576 — CM2 serpentine and cronstedtite,
  vol%, from the abstract. Howard, K. T., et al. (2010), GCA 74, 5084 — reduced
  CV3 modes, vol%, from the abstract as a search result gave it; the page itself
  could not be opened.
- Ito et al. (2022), Nat. Astron. 6, 1163, and Nakamura et al. (2022), Science
  379, eabn8671 — Ryugu's minerals, vol%, as search results gave them; a
  comparator, in no row.
- Schmitt-Kopplin et al. (2010), PNAS 107, 2763 — the formula used for organics.
- The chemistry the table is checked against: Lodders (2010), Table 2;
  Jarosewich (1990), Table 4; Wasson & Kallemeyn (1988), a partly legible copy.

**Mineral phases (`comp_phases`, 1.7.0; `comp_phases_detailed`, 1.8.0)**

Cited here as `asteroid_catalog/mineralogy.py` cites them, which is where each
number is tied to the source behind it. Warning: **Not re-read from the papers for
this section**, unlike the entries above: volumes and pages are as the module
gives them, and the module lists what has no source at all.

- Dunn, T. L., Cressey, G., McSween, H. Y., and McCoy, T. J. (2010), MAPS 45,
  123 — XRD modal abundances of L and LL chondrites: the S-complex silicate
  split, troilite and chromite.
- King, A. J., Schofield, P. F., Howard, K. T., and Russell, S. S. (2015), GCA
  165, 148 — Orgueil and Ivuna by XRD: the CI phases, and pyrrhotite with
  lesser pentlandite as their sulfide. Its modes are by volume (Table 1,
  p. 154: phyllosilicate 83.0 and 82.5 vol%, olivine 1.0 and 2.0); the
  0.95 / 0.05 silicate split is an estimate, not a conversion (General_Research
  rc-344, R478).
- Howard, K. T., Alexander, C. M. O'D., Schrader, D. L., and Dyl, K. A.
  (2015), GCA 149, 206 — the CM phases. The 0.85 / 0.10 / 0.05 silicate split
  is an estimate; Lee, M. R., and Lindgren, P. (2016), MAPS 51, 1003, Table 4,
  reproduce Murchison's XRD modes (Howard et al. 2011), 72.5 vol%
  phyllosilicate and 23.4 olivine + orthopyroxene, as a one-sample comparator
  (General_Research rc-345, R479).
- Harrison et al. (2025), *Iron and copper sulfides in asteroid Ryugu:
  comparison to CI and CY chondrites*, MAPS 60, 506 (CC BY) — p. 510: CI
  sulfide mostly pyrrhotite, pentlandite rare, no ratio given. Why the CI
  70 / 30 sulfide split is called an estimate (General_Research rc-418,
  R552).
- Alexander, C. M. O'D., et al. (2007), GCA 71, 4380 — insoluble vs soluble
  organic carbon.
- Mittlefehldt, D. W. (2015), Chemie der Erde 75, 155 — the HED phases.
- Sunshine, J. M., et al. (2008), Science 320, 514 — L-types' CAI content.
- Rubin, M., et al. (2019), MNRAS 489, 594 — 67P's bulk volatiles, Table 2:
  H2O : CO2 : NH3 = 100 : 4.7 : 0.67 by number, normalised by mass over the
  three to the D, Z, P and T ice vector. For T it is a retained-species
  scenario (General_Research rc-973), beside Kwon et al. (2022, above: OH and
  no ice band on two large T-types) and two main-belt comets' JWST coma
  limits, CO2/H2O < 0.7% on 238P (Kelley, M. S. P., et al. 2023, Nature
  619, 720, <https://doi.org/10.1038/s41586-023-06152-y>) and < 0.2% on 358P
  (Hsieh, H. H., et al. 2025, PSJ 6, 3,
  <https://doi.org/10.3847/PSJ/ad9199>): gas ratios, not phase fractions.
- Hiroi, T., et al. (2001), Science 293, 2234 — Tagish Lake as the proposed
  D-type analogue: a meteorite-based scenario for which accessories D
  carries, and a model assumption for Z and P (General_Research rc-987).
  Gilmour, C. M., Herd, C. D. K., and Beck, P. (2019), *Water abundance in
  the Tagish Lake meteorite from TGA and IR spectroscopy*, MAPS 54, 1951,
  <https://doi.org/10.1111/maps.13362>, Tables 1 and 4 — Tagish Lake
  specimens match D, X, C and C/Xc spectra, and the D and X matches differ
  in siderite, 11.2 and 2.2 wt%; Vernazza, P., et al. (2013), *Paucity of
  Tagish Lake-like parent bodies in the asteroid belt and among Jupiter
  Trojans*, Icarus 225, 517, <https://doi.org/10.1016/j.icarus.2013.04.019>
  — one main-belt match, 368 Haidea, and < 0.02% of Trojans. Not their amounts:
  Hiroi gives only Tagish Lake's carbon (4–5 wt%) and defers the composition
  to Brown, P. G., et al. (2000), Science 290, 320, which is qualitative
  (magnetite far more abundant than in most CMs). The magnetite ~5, sulfide
  ~3 and carbonate ~3 wt% have no source; the module lists them so. Both
  papers read by General_Research (R155, R160; rc-085), not re-read here.
  Comparators for those amounts, neither a class value (General_Research
  rc-343): Izawa, M. R. M., et al. (2010), MAPS 45, 675, Table 3 — Tagish
  Lake samples range magnetite 6–17, siderite 4–24, pyrrhotite 10–18 wt%;
  Schrader, D. L., et al. (2024), GCA 380, 48, Table 2 — one carbonate-rich
  sample, Ca-carbonate 3.20, magnetite 4.59, Fe sulfide 1.86 vol%.
- Jones, R. H., McCubbin, F. M., Dreeland, L., Guan, Y., Burger, P. V., and
  Shearer, C. K. (2014), GCA 132, 120 — merrillite and chlorapatite in LL
  chondrites: the 1.8.0 phosphates.
- Keil, K. (1968), JGR 73, 6945 — the enstatite-chondrite sulfides
  (niningerite, oldhamite, daubreelite): Xe's 1.8.0 split, a scenario.
  Lodders, K. (1996), *Oldhamite in enstatite achondrites (aubrites)*, Proc.
  NIPR Symp. Antarct. Meteorites 9, 127, Table 1, p. 128 — EH3/4 ranges,
  troilite 5.8–13, niningerite 0.2–11.2, oldhamite < 0.1–2, daubreelite
  0–0.2 wt%: Xe's troilite (5) falls below and its daubreelite (0.3) above
  (General_Research rc-537).
- Keil, K. (2010), Chemie der Erde 70, 295 — aubrites, and their oldhamite:
  E's 1.8.0 split, a scenario. Wilbur et al. (2022), *The effects of
  highly reduced magmatism revealed through aubrites*, MAPS 57, 1387,
  <https://doi.org/10.1111/maps.13823>, Table 2 — sixteen aubrites' sulfide
  modes, 0.1–61 vol% in total, with alabandite, which the split omits
  (General_Research rc-420).
- Weisberg et al. (1995), *EH3 and EL3 chondrites: a
  petrologic-oxygen isotopic study*, LPSC XXVI, 1481 — ten EH3s average
  kamacite 9.3, perryite 0.8 and schreibersite 0.6 vol%: an EH3 metal option
  Xe does not model (General_Research rc-1046, rc-1047).
- Righter, K., et al. (2026), *Mineralogy, mineral chemistry, and redox
  equilibria in ten aggregate particles from asteroid Bennu*, MAPS 61, 1905,
  <https://doi.org/10.1111/maps.70182> — pentlandite at trace levels, 30.9–35.4
  wt% Ni against < 1.48 in pyrrhotite; with Lauretta et al. (2024) and
  Harrison et al. (2025) above, the comparators for the CI split's 0.30
  pentlandite (rc-1094). King et al. (2026, above), Table 2 — Bennu XRD
  subsamples, 5–7.2 vol% Fe-sulfide: the check on B's CI accessory vector
  (rc-1073).
- K's joint metal, magnetite and sulfide scenario (General_Research rc-1008):
  Bland, Cressey and Menzies (2004), *Modal mineralogy of
  carbonaceous chondrites by X-ray diffraction and Mössbauer spectroscopy*,
  MAPS 39, 3, <https://doi.org/10.1111/j.1945-5100.2004.tb00046.x>, Table 1
  (one Allende sample); Howard et al. (2009), below (oxidised CV3s); Bonato,
  E. (2020), *From protoplanetary dust to asteroidal heating: a mineralogical
  study of the CO3 chondrites*, University of Glasgow PhD thesis, Table 3.2
  (low-type COs); Tanbakouei et al. (2021), *The reflectance spectra of
  CV–CK carbonaceous chondrites from the near-infrared to the visible*, MNRAS
  507, 651, <https://doi.org/10.1093/mnras/stab2146>, Figs. 8–9 (spectra of
  221 Eos, 661 Cloelia and 742 Edisona, with no whole-body assay).
- Grady, M., Pratesi, G., and Moggi Cecchi, V. (2013), *Aubrites*, ch. 11 of
  *Atlas of Meteorites*, Cambridge University Press, 261-271,
  <https://doi.org/10.1017/9781139016308.012> — enstatite 75-98 vol% of
  aubrite whole rock: the comparator for E's scenario 95 / 3 / 2 silicate
  split, by volume and by analogy (General_Research rc-615).
- Jarosewich (1990), above — the metal fractions behind the 1.8.0 alloy
  split: metal falls from H to LL while bulk Ni barely moves, so the metal of
  an LL-leaning S-type is Ni-rich, taenite and tetrataenite rather than
  kamacite.
- Comparators named in 0.13.2's comments (General_Research rc-444 to
  rc-496). Each keeps the sample or surface scope it was cited for: none is
  a class value, and none establishes a class-level bulk composition or water
  fraction. Full references since 0.13.3 (General_Research rc-797, rc-798,
  rc-799, rc-804):
  - Beck, P., et al. (2021), *"Water" abundance at the surface of C-complex
    main-belt asteroids*, Icarus 357, 114125,
    <https://doi.org/10.1016/j.icarus.2020.114125> — C-complex surface water.
  - Kwon, Y. G., et al. (2022), *Probing the surface environment of large
    T-type asteroids*, A&A 666, A173 (above) — T-types.
  - Jones, T. D., et al. (1990), *The composition and origin of the C, P, and
    D asteroids: Water as a tracer of thermal evolution in the outer belt*,
    Icarus 88(1), 172–192, <https://doi.org/10.1016/0019-1035(90)90184-B> —
    P and D ice.
  - McAdam, M., et al. (2024), *Detection of hydration on nominally anhydrous
    S-complex main belt asteroids*, PSJ 5, 254,
    <https://doi.org/10.3847/PSJ/ad888d> — S-type 3 µm bands.
  - Rivkin, A. S., et al. (2000), *The nature of M-class asteroids from 3-µm
    observations*, Icarus 145(2), 351–368,
    <https://doi.org/10.1006/icar.2000.6354>; and Rivkin, A. S., et al.
    (1995), *3-µm spectrophotometric survey of M- and E-class asteroids*,
    Icarus 117(1), 90–100, <https://doi.org/10.1006/icar.1995.1144> — M and E
    hydration.
  - Dunn, T. L., et al. (2010), *Analysis of ordinary chondrites using powder
    X-ray diffraction: 1. Modal mineral abundances*, MAPS 45(1), 123–134,
    <https://doi.org/10.1111/j.1945-5100.2009.01011.x>, Table 5 — ordinary
    chondrite modes.
  - Martin et al. (2013), *REE and Hf distribution among mineral phases in the
    CV–CK clan*, GCA 120, 496–513,
    <https://doi.org/10.1016/j.gca.2013.07.006>, Table 2 — CV and CK maps.
  - de Kleer, K., Ehlmann, Jacobson, Wong, Tissot, Martin, Lane and King
    (2026), *The surface mineralogy of the spinel-rich asteroids from
    mid-infrared spectroscopy with JWST*, PSJ 7, 36,
    <https://doi.org/10.3847/PSJ/ae374e> — surface spectra of five L-types;
    it gives no bulk spinel or CAI share.
  - Li, S., and Milliken, R. E. (2015), *Estimating the modal mineralogy of
    eucrite and diogenite meteorites using visible–near infrared reflectance
    spectroscopy*, MAPS 50(11), 1821–1850,
    <https://doi.org/10.1111/maps.12513> — sample-level eucrite and diogenite
    modes; it does not derive the V-type mass vector.
  - Howard, K. T., Benedix, Bland and Cressey (2009), *Modal mineralogy of CV3
    chondrites by PSD-XRD: Mineralogic insights into a complex evolutionary
    history*, 40th LPSC, Abstract 1235,
    <https://www.lpi.usra.edu/meetings/lpsc2009/pdf/1235.pdf> — CV3 sulfide.
  - Zhang, P., Li, Y., Zhang, J., et al. (2023), *Compositional indication of
    E- and M-type asteroids by VIS-NIR reflectance spectra of meteorites*, A&A
    671, A77, <https://doi.org/10.1051/0004-6361/202245207>, Table 5 — M-type
    densities.

**Rotation and the outer Solar System**

- Warner, B., Harris, A. W., and Pravec, P. (2021), *Minor Planet
  Lightcurve Parameters*, in Ephemerides of Minor Planets 2021 (IAA RAS),
  <https://iaaras.ru/html/emp2021/emp_2021/parcur21.pdf> — 8812 Kravtsov,
  38535 (1999 UO42) and 66167 (1998 VG28) at > 1.90, > 1.02 and > 1.73 h.
  JPL SBDB's bulk `rot_per` drops the ">" and its per-object record keeps the
  Lightcurve Database's note, "lower-limit" (read 2026-12-03): why those
  three carry `rotation_period_relation` `>` (General_Research rc-1014).
  Read by General_Research, not re-read here. Two have independent point
  solutions in SsODNet that the merge does not select, because JPL ranks
  first for periods: 8812 at 8.046 ± 0.295 h (Sergeyev et al. 2025) and 38535
  at 55.11 ± 0.01 h (Ďurech & Hanuš 2023), both above JPL's bounds (ssoCards
  read 2026-12-03). Since 1.18.0 a point consistent with a known bound is
  published in its place, with `rotation_period_relation` `=` and the bound in
  `rotation_period_reference`; 66167 has no point and keeps its `>`.
- Alarcon, M. R., Licandro, J., and Serra-Ricart, M. (2026), *A dedicated
  survey of fast-rotating near-Earth asteroids with the Two-meter Twin
  Telescope. I*, A&A 707, A262, <https://doi.org/10.1051/0004-6361/202558528>,
  Table 2 — 2025 WR7 5.44 ± 0.22 s, 2025 KS1 8.012 ± 0.019 s, 2025 MP1 13.370
  ± 0.019 s. **Sub-minute periods arrive rounded.** SsODNet's ssoCards give
  these three as 0.002, 0.002 and 0.004 h with a zero error, citing this paper
  (read 2026-12-03), so the rounding to 0.001 h (3.6 s) happens before this
  catalog reads them. A period below about 0.1 h carries up to ±0.0005 h of
  rounding, 25% at 0.002 h; the published seconds are not substituted
  (General_Research rc-885).
- Pravec, P., and Harris, A. W. (2000), *Fast and slow rotation of asteroids*,
  Icarus 148, 12 — the breakup period, 3.3 h / √ρ.
- Holsapple, K. A. (2007), *Spin limits of Solar System bodies: From the small
  fast-rotators to 2003 EL61*, Icarus 187, 500 — gravity dominates strength
  above ~10 km.
- National Institute of Standards and Technology (2024), *CODATA recommended
  values of the fundamental physical constants: 2022*, NIST SP 961,
  <https://physics.nist.gov/cuu/pdf/wall_2022.pdf> — p. 1: Newtonian
  constant of gravitation G = 6.674 30(15) × 10⁻¹¹ m³ kg⁻¹ s⁻², the
  `physics.G_SI` used by `min_rotation_period_h` (General_Research rc-681).
- Emery, J. P., Burr, D. M., and Cruikshank, D. P. (2011), *Near-infrared
  spectroscopy of Trojan asteroids: evidence for two compositional groups*,
  AJ 141, 25 — the Trojans' D-type majority.
- Gil-Hutton, R., and Brunini, A. (2008), *Surface composition of Hilda
  asteroids from the analysis of the Sloan Digital Sky Survey colors*, Icarus
  193, 567 — the Hildas' P/D bimodality.

---

## 4. Provenance

Extracted from Module 1 of
[economicspace](https://github.com/loggger101/economicspace); see
[README > Provenance](README.md#provenance).
