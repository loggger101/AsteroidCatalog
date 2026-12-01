# asteroid_catalog

One merged, provenance-tagged table of the known asteroids.

Five public surveys, cross-matched body by body, validated, and enriched with a
cited composition estimate per taxonomy class. About 1.59 million bodies, one
row each, one CSV. A body several sources know carries all of their data, and
says which source supplied each value and whether the sources agree.

**Most people should not build it.** Every published build is a
[release](https://github.com/loggger101/AsteroidCatalog/releases): one frozen
catalog per `data-YYYY-MM-DD` tag, gzipped CSV and Parquet, with a manifest
that names its build date, data contract and checksums. Pin a tag and you have
the same rows every time. See [Published releases](#published-releases).

The current release is
[`data-2026-12-01`](https://github.com/loggger101/AsteroidCatalog/releases/tag/data-2026-12-01):
1,589,984 bodies, data contract 1.12.0, built by asteroid_catalog 0.14.0. It
is the first with AKARI AcuA as a fifth source, and its newest columns are
`akari_n_detections` and `source_akari` (see
[section 4](#4-one-body-is-one-row-and-agreement-is-not-independence)).
Every earlier release stays published, and [CHANGELOG.md](CHANGELOG.md) says
what each one changed. `data-2026-09-23` (contract 1.3.0) is the last built
before the physical limits in
[section 5](#5-nothing-physically-impossible-is-published), and carries the
impossible values that section lists.

To build your own from the live sources:

```bash
pip install git+https://github.com/loggger101/AsteroidCatalog@v0.12.0
asteroid-catalog build --out ./data
```

```python
import asteroid_catalog as ac

ac.set_verbose(True)                  # progress output; off by default
df = ac.build_catalog()               # fetch, merge, validate, enrich, write
ac.lookup_asteroid(df, "Bennu")
```

---

## What it does

| stage | what happens |
|---|---|
| **fetch** | JPL SBDB, SsODNet ssoBFT, NEOWISE V2.0, AKARI AcuA and MP3C, in that order |
| **merge** | every row re-keyed onto JPL's designation for that body, duplicates combined; JPL is the backbone and wins on conflicts (SsODNet first for masses), the rest fill gaps, and every measured value records who supplied it and whether the sources agree. A source value that is physically impossible or a suspect fit is refused before precedence applies. An orbit is one record: a row takes a source's elements and epoch whole or not at all (`orbit_provider` says whose) |
| **derive** | a diameter for the ~90% of bodies nobody measured one for, from absolute magnitude and an estimated albedo |
| **validate** | quality gates, with every rejection logged and counted |
| **enrich** | bulk density and four mass fractions per Bus-DeMeo class, plus an optional precious-metal layer; mass, diameter and density made to agree in every row |

### The sources

| source | contributes | size |
|---|---|---|
| [NASA JPL SBDB](https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html) | orbital elements, H, designations, orbit quality, measured masses (GM); the authority on which body is which | ~1.59 M bodies |
| [IMCCE SsODNet ssoBFT](https://ssp.imcce.fr/) 🔔 | best-of-literature diameter, albedo, mass, density, rotation, taxonomy | ~1.56 M rows, ~850 MB parquet, cached |
| [NEOWISE V2.0](https://sbn.psi.edu/pds/resource/doi/neowise_2.0.html) 🔔 | thermal-IR diameters and albedos; repeat fits of a body averaged | 183 k fits of 143 k bodies |
| [AKARI AcuA V1.0](https://darts.isas.jaxa.jp/astro/akari/data/AKARI-IRC_Catalogue_AllSky_AcuA_1.0.html) | mid-IR diameters and albedos from a second spacecraft, the one comparison here that is not NEOWISE quoted again; credit ISAS/JAXA | 5,120 bodies |
| [MP3C](https://mp3c.oca.eu/) | best diameter, albedo, mass and H; collisional family; proper elements | ~1.34 M bodies |

🔔 **These two ask to be cited as a condition of use.** See
[CITATIONS.md](CITATIONS.md).

---

## Published releases

Each `data-YYYY-MM-DD` release on the
[Releases page](https://github.com/loggger101/AsteroidCatalog/releases) is one
build, frozen. Releases are never overwritten or rebuilt under the same tag.

| asset | what it is |
|---|---|
| `asteroid_catalog.csv.gz` | the catalog exactly as the build wrote it (CRLF), gzipped deterministically |
| `asteroid_catalog.parquet` | the same rows, typed: designations are strings, flag columns nullable booleans |
| `rejected_entries.csv` | why validation dropped rows: one row per reason, with a count and examples |
| `ssodnet_property_refs.csv` | the paper behind each SsODNet value, for the bodies whose mass or density SsODNet supplies (see CITATIONS.md) |
| `taxonomy.json` | the tables this build read, so its `comp_*` columns can be re-derived without installing the package: `TAXONOMY_COMPOSITION`, `PGM_ENRICHMENT_BY_TYPE`, `DENSITY_LIMITS_GCM3` (which measured masses and densities it accepted), `DENSITY_EVIDENCE` (from 1.5.0), `METEORITE_ANALOGUE_GCM3` (1.6.0), `PHASE_GROUP`, `PHASE_SHARES` and `ACCESSORY_PHASES` (1.7.0), and `PHASE_DETAIL` and `DETAIL_ACCESSORIES` (1.8.0) |
| `manifest.json` | release tag, `catalog_date`, `pipeline_version`, package version and commit, row count, bodies per source, the MP3C database version and whether the MPC's designation links were used (`build_info`), and a sha256 for every asset and for the CSV inside the gzip |

Download by tag, so you always get the same file:

```
https://github.com/loggger101/AsteroidCatalog/releases/download/<tag>/asteroid_catalog.csv.gz
https://github.com/loggger101/AsteroidCatalog/releases/download/<tag>/manifest.json
```

```python
import pandas as pd
df = pd.read_parquet("asteroid_catalog.parquet")
# or, from the CSV; the identifier columns MUST be read as strings
df = pd.read_csv("asteroid_catalog.csv.gz", low_memory=False,
                 dtype={"designation": str, "provisional_designation": str,
                        "name": str, "spk_id": str})
```

### How a release is made

The **publish catalog** workflow (Actions > publish catalog > Run workflow)
builds from the five live sources on a GitHub runner, then runs
`asteroid-catalog package`, which **refuses to publish** a build that:

- has fewer than 1.5 M bodies, or under 135 k measured diameters;
- has any source known to fewer bodies than its floor (JPL 1.5 M, SsODNet
  1.4 M, MP3C 1.2 M, NEOWISE 130 k, AKARI 4,800): the signature of a fetch
  that failed quietly;
- has a null or duplicated designation, or more than one `catalog_date` or
  `pipeline_version`, or a `pipeline_version` other than this package's;
- is smaller than the previous release by more than 0.5% of rows, or 2% of any
  source's bodies (the `allow_shrink` input overrides this one gate only);
- carries anything physically impossible: a mass and diameter implying a
  bulk density outside 0.25–8 g/cm³, a mass that is not density × volume, a
  diameter, mass, density or semi-major axis that is not finite, a mass sigma
  beside a mass that was not measured, an albedo of 1 or more (a suspect fit,
  see below) or below 0.01, a measured diameter that its H puts at an
  albedo no surface has, or a body 10 km or more across spinning faster than
  it could without flying apart. See [5](#5-nothing-physically-impossible-is-published).

Every failed gate is listed and nothing is published. `dry_run` builds and
gates without publishing. The same command works locally:

```bash
asteroid-catalog build --out ./data
asteroid-catalog package ./data --out ./dist --tag data-2026-09-25 --previous manifest.json
```

---

## Five things to understand before you use a built catalog

### 1. It is not reproducible, and that is a property of the data

JPL adds bodies daily. A catalog built today is a different length from one
built last week, so **a result measured against one build must name the build
it used**. Every row carries `catalog_date` and `pipeline_version`.

This is also why `asteroid-catalog build` asks before overwriting an existing catalog:
the file it would replace cannot be fetched again. And it is why builds are
published as [releases](#published-releases): a tag is a build you can name
and fetch again.

### 2. Most diameters are derived, not measured

Only 9.5% of bodies have a measured diameter (149,718 of 1,568,641 in
`data-2026-09-27`). The rest are sized from
absolute magnitude and an **estimated** albedo:

    D_km = (1329 / sqrt(p_V)) * 10 ** (-H / 5)

H is measured; `p_V` is not. So a derived diameter is uncertain by roughly the
square root of the albedo error — and a **mass** derived from it by that cubed.

`p_V` is the median measured albedo of bodies like this one, recomputed in 1.4.0
on the labels it is applied to (`asteroid_catalog/derive.py`): its spectral
class if a source gave one (47 classes); otherwise its orbital population. NEOs
and belt bodies have separate bins, because NEOs are 1.4–2.4× darker at the
same a; Hildas and Jupiter Trojans each have their own; and past 5.5 AU the
albedo follows H, because big TNOs are brighter (0.15 at H 3–6, 0.06 past
H 8).

Every such row is tagged in `diameter_source` and flagged in
`derived_diameter_is_estimate`. Filter on it to get the measured-only
population back:

```python
measured = df[~df["derived_diameter_is_estimate"]]
```

⚠️ **Read the provenance before comparing two catalogs.** Two builds with the
same row count and a different measured/derived split are not the same
population.

### 3. A failed source degrades the catalog silently — by design

An unreachable survey is tolerated rather than fatal, because a build that
dies whenever one of five hosts has a bad hour would be useless. But that means
**a source can fail and the run still looks fine**.

A tolerated failure hides a wrong address exactly as well as it hides an
outage: MP3C was once logged as unreachable for several releases while the
fetcher was asking an address that answered 404.

What is *not* tolerated is a source that fetched rows and matched none of them.
That is always a bug in the fetcher, never an empty upstream table, and it
prints whether or not you asked for progress output:

```
ALERT  NEOWISE matched ZERO backbone designations. Every one of its
       183,408 rows entered as a new body with no orbital elements...
```

That exact failure (a float-typed merge key stringifying to `"3.0"` and
joining nothing) once left a source contributing zero rows while its fetch
summary read 183,408. **Read the per-source match counts, not the fetch
counts.**

The same holds for a source whose format the fetcher no longer reads, which
needs a code change rather than a retry: SsODNet's merge keys renamed,
NEOWISE's CSV without its `asteroid_number` header, AKARI's records wider than
its ReadMe's 77 bytes (since 0.14.2). So does an HTTP 404 or 410 from any
source's address, the failure MP3C's once looked like an outage with
(0.14.2). Each prints in a quiet run too, and the build carries on without
that source.

### 4. One body is one row, and agreement is not independence

The same asteroid has several designations: provisional ones from each time it
was found, and later a number. Each source keys on whichever one it had when
its table was built. So before joining, every supplement row is **re-keyed
onto JPL's designation for that body**:

1. from JPL's own number, name and primary provisional designation
   (`433 Eros (A898 PA)`), which places bodies numbered since a source's table
   was made;
2. from the Minor Planet Center's designation links, for what that misses:
   mostly secondary designations (`2009 UH126` = `583031`). This is one cached
   ~180 MB download (`mpcorb_extended.json.gz`); `use_mpc_identifications=False`
   skips it.

On a full build this places 99.94% of NEOWISE's bodies (92.6% before) and
99.99% of MP3C's. The ~200 rows nothing can place are logged and dropped at
validation for having no orbit.

*Why not ask JPL one body at a time?* Its SBDB object API knows the same links.
Sequential lookups at ~5 per second drew HTTP 403 for the whole IP address
within about a thousand requests, which would also block the JPL bulk download
every build starts with. The MPC links agree with every one of the 938 answers
JPL gave before the block.

Rows that still name the same body are **combined**, not culled: each column
takes the first non-null value, most complete row first. NEOWISE's repeat fits
of one body are averaged, error-weighted.

Every quantity more than one source measures (`diameter_km`, `albedo`,
`absolute_magnitude_h`, `estimated_mass_kg`, `rotation_period_h`) carries:

| column | meaning |
|---|---|
| `<stem>_provider` | the source the value came from (JPL, then SsODNet, NEOWISE, AKARI, MP3C; for mass, SsODNet first) |
| `<stem>_n_sources` | how many sources report a value |
| `<stem>_spread` | max/min − 1 across them (max − min in magnitudes for H) |
| `<stem>_screened_out` | albedo, mass, rotation period (and diameter, see [5](#5-nothing-physically-impossible-is-published)): the sources whose value was refused by the screens or was not finite; empty when none was. A refused value still counts in `n_sources` and `spread`, which describe what the sources say |
| `<stem>_sources_agree` | spread within tolerance (10% diameter, 25% albedo and mass, 0.3 mag H, 2% rotation); empty with one source |

The value's sigma always comes from the same source as the value. Per body,
`n_sources` and `sources` list who knows it.

⚠️ **Agreement is not independent confirmation.** Most JPL diameters are
NEOWISE fits, and ssoBFT and MP3C both compile NEOWISE among others, so two
catalogs agreeing is often one measurement quoted twice. Agreement shows that no
catalog garbled the value; a *dis*agreement is always worth reading. Psyche's
diameter, for example, spreads 30% across the four sources.

Measured on the 2026-09-22 sources, pair by pair:

| quantity | what the sources say |
|---|---|
| diameter | all four agree to within 0.4% (median ratio 1.000): mostly one NEOWISE measurement, quoted four times |
| albedo | **SsODNet runs 22% lower than the other three** (median ratio 0.78), so only 39% of multi-source albedos agree within 25% |
| H | NEOWISE is 0.28 mag brighter than JPL's current H; the others agree to ~0.1 mag |

The albedo and H rows are one effect. Albedo from a thermal fit scales as
10^(−0.4 H). NEOWISE fitted with the brighter H of its day, and JPL and MP3C
quote those albedos; SsODNet re-derives albedo from today's H, and
10^(0.4 × 0.28) ≈ 1.29. The two rows were measured independently and agree:
a 0.28 mag H offset predicts an albedo ratio of 1/1.29 = 0.77, and the
observed one is 0.78. It is also the effect Pravec et al. (2012, Icarus 221,
365) found from their own photometry, catalog H too bright by 0.4–0.5 mag on
average near H ≈ 14, and the reason they revised the WISE albedos downward.
A third route, row by row on the published `data-2026-12-01`: where one
source supplied both a row's diameter and its albedo (148,105 rows), the
albedo is a median 1.26x the one that diameter and the row's H imply,
p = (1329 / D)² × 10^(−0.4 H), which is 0.25 mag of H; rows whose diameter
and albedo come from different sources sit at 1.00.
So the `albedo` column, JPL's by precedence, is the
NEOWISE-era value and is not consistent with the H beside it. The catalog does
not re-derive it; `albedo_spread` and `albedo_provider` are there to find the
rows where it matters.

AKARI AcuA, added in 0.14.0, is the one source here that is not NEOWISE quoted
again: a different spacecraft, epoch and thermal model (the STM). On its
5,119 bodies (measured 2026-11-30) its diameters run 7% above NEOWISE's
(median ratio 1.068), and only 49% of the pairs agree within 10%. Adding it
halves the AKARI bodies whose diameters agree (4,035 to 2,063). That is
what an independent measurement says about the agreement above. AKARI
supplies almost no values itself, because it ranks after NEOWISE. Its work
is the `n_sources`, `spread` and `sources_agree` it adds.

### 5. Nothing physically impossible is published

A value in a source is not evidence that the value is possible. The
`data-2026-09-23` release, the last built before data contract 1.4.0, carried:

| body | what the catalog said | why it cannot be |
|---|---|---|
| 1686 De Sitter | 6.76e18 kg on 29.7 km (MP3C) | 495 g/cm³; nothing is denser than iron, 7.9 |
| 152 Atala | 5.43e18 kg on 59 km (MP3C) | 51 g/cm³ |
| 704 Interamnia | 7.49e19 kg (JPL GM 5.0) | a B-type at 5.0 g/cm³; carbonaceous rock tops out at 3.6 |
| 10 Hygiea | 1.05e20 kg (JPL GM 7.0) | GM quoted to one figure; the literature has 8.7e19 |
| six TNO binaries | a system mass beside the primary's diameter | 9–16 g/cm³, at albedos up to 1.8 |
| Pluto, Makemake, Haumea, Sedna | typed V from albedo | basalt; a bright surface past Jupiter is ice |

An albedo of 1 or more is refused as a quality policy, not as an impossibility:
a geometric albedo can pass 1 (Enceladus measures 1.04 ± 0.15, Buratti &
Veverka 1984), but in these catalogs it is what a fit at its ceiling looks like
(`physics.ALBEDO_CEILING`). A size bound drawn from H alone holds only at that
ceiling.

Since 1.4.0, source by source and before precedence picks a value:

- **A mass must give the body a possible bulk density,** 0.25 g/cm³ up to the
  ceiling for its class (`asteroid_catalog/physics.py`). For the
  carbonaceous classes (C-complex, D, and the CV/CO analogues K and L) the
  ceiling is 3.6, the densest carbonaceous rock at zero porosity. For
  everything else it is 5.0, and that is the measured record, not physics.
  A stony-iron could be denser, but the densest asteroid measured is (22)
  Kalliope at 4.40 ± 0.46 (Ferrais et al. 2022), and 5.0 clears it by more
  than its one-sigma error. The densest of the 77 masses known to 5% in
  `data-2026-09-26` are Kalliope (4.18) and Psyche (4.14). The release
  gate still enforces iron's 8.0 as the absolute bound. A mass whose sigma is as large as itself
  is refused too: a policy requiring a one-sigma interval that stays above
  zero, not a claim that the estimate says nothing. These screens and the
  cross-source agreement tolerances are data-quality policies; `physics.py`
  and `merge.py` give each one's measured sensitivity.
- **SsODNet is preferred for mass.** JPL's `GM` covers 17 bodies, carries no
  uncertainty, and is superseded for Hygiea and Interamnia.
- **A mass is published beside its own source's diameter,** so `density_gcm3`
  is a real measurement. ssoBFT's diameters for massive bodies come from
  occultations and adaptive optics (Eunomia 271 km, where JPL has a radiometric
  232 km); pairing its mass with JPL's diameter put Eunomia at 4.9 g/cm³.
- **A spacecraft shape model's volume outranks both** (1.9.0). ssoBFT pairs
  NEAR's Eros mass with a 17.6 km diameter that is not the sphere of NEAR's
  volume, which gave 2.34 g/cm³; the 16.846 km sphere of NEAR's 2503 km³
  (Yeomans et al. 2000) gives 2.67, as JPL SBDB quotes. Since 1.10.0 Vesta
  (Dawn's 7.49 × 10⁷ km³, Park et al. 2025: 522.99 km, 3.458) and Bennu
  (OSIRIS-REx's 0.061354 km³, Daly et al. 2020: 0.48934 km, 1.195) are
  listed too (`merge.SHAPE_MODEL_VOLUMES`, provider `shape model`).
- **When every mass contradicts the diameter,** the quantity fewer sources
  report goes: De Sitter's lone MP3C mass, or a TNO binary's lone MP3C
  diameter, which is then re-derived.
- **Albedos of 1 or more are refused**, which are fits at their ceiling, and
  so are albedos below 0.01, darker than any whole body ever measured.
- **A measured diameter must fit the body's H:** together they imply an
  albedo, and outside 0.005–2.0 (the albedo limits widened by 0.75 mag of H
  error) the diameter belongs to another body or is a failed fit.
  **Rotation periods** faster than breakup, `sqrt(3π/Gρ)` at the class's
  density ceiling, are refused for bodies 10 km or more across.

After enrichment, **every row satisfies `estimated_mass_kg = density_gcm3 ×
π/6 × diameter_km³ × 10¹²`** (g/cm³ and km to kg). An H-derived diameter that a measured mass refutes is
re-derived from the mass at the class density (`diameter_source =
"derived_mass"`). Beyond 5.5 AU, composition comes from `D` whatever class a source gave,
because an asteroid class fitted to a TNO's colours says nothing about ice.
Bodies from the Trojans out (a > 4.6 AU) with no measured class are typed `D`
(`spectral_type_source = "orbit"`), not by albedo.

The release gate refuses a build that breaks any of this, and
`python tools/audit_catalog.py asteroid_catalog.parquet` runs the same checks,
plus the ones no limit can decide, on any build or release. It also lists the
heaviest bodies and five reference bodies with spacecraft or radar sizes
(Ceres, Pallas, Vesta, Psyche, Eros), and exits non-zero if any of the five is
not `measured`. That exit code is for a person running it: the publish workflow
runs the audit as information, into the run's summary, so a reference body that
fails there does not stop a release. Only the release gate does.

⚠️ **Possible is not the same as right.** Two things the limits cannot see:

- **A binary's mass is often the system's.** SsODNet gives Pluto 1.447e22 kg,
  the Pluto–Charon system; Pluto alone is 1.303e22, which MP3C has. Both are
  possible, so precedence decides, and `mass_spread` is how to find the rows.
- **Diameters beside a mass are the mass source's, and everywhere else
  JPL's.** For large bodies with no mass, JPL's radiometric diameter may be
  5–15% below the occultation value.

---

## Composition

`TAXONOMY_COMPOSITION` maps a spectral class to a bulk density estimate and
four mass fractions.

```python
ac.TAXONOMY_COMPOSITION["M"]
# {'group': 'X-complex', 'density_est_gcm3': 3.9, 'metal_fraction': 0.5, ...}
```

⚠️ **The fractions do not sum to 1, and must not be made to.** Every real class
sums to strictly less than one — `C` is 0.55, `S` 0.82. The residual is
the part the literature does not resolve. Floor it at a bulk-silicate value or
carry it as unknown; normalising it away invents composition.

**Where a number has a source, the table says which.** Since data contract
1.5.0, and where two or more routes agree, the table names each:

| what | value | backed by |
|---|---|---|
| carbon, hydrated C-complex (B, C, Cb, Cg, Cgh, Ch, F, G) | 0.04 | CI chondrites 3.5–3.9 wt% (Pearson et al. 2006) and 3.48 (Lodders 2010); Bennu 4.5–4.7 (Lauretta et al. 2024, and again Glavin et al. 2025) and Ryugu ~4.0–4.6 (Lauretta et al. 2024; Yokoyama et al. 2023). |
| carbon, D, Z, T, P | 0.04 | Tagish Lake, the D-type analogue, 4.11 and 4.13 wt%, and Tarda 3.65–3.78 (Glavin et al. 2025, Extended Data Table 1); Hiroi et al. 2001's "4 to 5 wt.%". 0.25–0.30 until 1.10.0 was a comet's. T takes the D-types' reading; X and Xc follow P through their mixture (0.02). |
| metal, S-complex and Q | 0.06 | the mean of LL (3.56 wt%) and L (8.33 wt%) chondrite metal (Jarosewich 1990), the analogues the rows name |
| metal, V | 0.01 | eucrites carry trace metal only |
| Xe and Xk | swapped | most Tholen M-types are Xk (13 of 24, Fornasier et al. 2010), Xe's 0.49 µm band is the E-types', and Carry (2012) pairs Xe with EH enstatite chondrites; the metal-rich row sat under Xe |
| X and Xc | split by albedo | P below p_V 0.10, M to 0.30, E above, the convention for Tholen's classes (Fornasier et al. 2011); see below. Since 1.6.0 |
| density, P | 1.20 | the P-types with a published density, 1.16 ± 0.26 (87 Sylvia, Hanuš et al. 2017; 617 Patroclus, Carry 2012; 223 Rosa, Kretlow 2022), and Kretlow's "~1.3 typical"; SsODNet's five Mahlke P-types known to 30% run 0.86–1.51. Since 1.6.0. |
| density, Q | 2.70 | S's value, the same ordinary-chondrite body unweathered; the nine Q-type NEAs with Yarkovsky densities have a median of 1.47, the densest 2.79 (Dziadura et al. 2023). Since 1.6.0. |

Every class density answers to three routes, each run by a test or a tool:

- **Asteroid masses, Carry's.** [Carry (2012)](https://arxiv.org/abs/1203.4336)'s
  average over the bodies measured to 20% (`taxonomy.DENSITY_EVIDENCE`; for P,
  the published P-types): never more than 2σ above it, and more than 2σ below
  it only with a named small body to say why (B: Bennu 1.19; Sq: Itokawa 1.9;
  K: one large body measured, and Ra-Shalom at 1.28).
- **Meteorites.** No asteroid is denser than the rock it is made of, so no
  estimate may exceed its analogue's laboratory bulk density
  (`taxonomy.METEORITE_ANALOGUE_GCM3`, Carry 2012 Table 2). The macroporosity
  each estimate implies reads like the spacecraft ones: S 20% against Eros's
  21%, the hydrated C-complex 33–44% against Bennu's 40 ± 10%.
- **The catalog's own masses.** `python tools/density_evidence.py <catalog>`
  holds each estimate to the bodies a build has masses for to 20%, grouped by
  the row each body's composition is read from. On `data-2026-09-27` every
  row it can test passes.

**The X complex is two populations, so it is split by albedo.** Tholen's E, M
and P share one featureless spectrum and differ only in albedo. Since 1.6.0 a
body whose class is X or Xc and which has a *measured* albedo takes the P, M
or E row; `spectral_type` keeps the source's label, and `comp_class` names the
row every body's `comp_*` columns were read from. Three routes agree the split
is real: X-complex densities are bimodal by albedo (Berthier et al. 2023); in
the release the dark X-types with good masses have a median of 1.44 g/cm³ and
the moderate ones 3.45; and the cuts reproduce 80 of the 83 E, M and P labels
JPL gives. An X or Xc with no albedo keeps its row, now the mixture of the
three as the bodies with an albedo divide (X: 2.29 g/cm³, 33% metal), and
measured masses and densities are still judged against the label's group, so
an inferred class never refuses a measurement.

The silicate fractions, carbon outside the hydrated C-complex, and every ice
fraction have no source; no meteorite constrains ice at all.

`Unknown` is the deliberate exception, with all four fractions `None`, so the
residual is the whole body.

**M-type is not a bare metal core.** No M-type has ever been measured near
iron-meteorite density; Psyche is 3.8–4.2 g/cm³ by three routes (Siltala &
Granvik 2021; Farnocchia et al. 2024; SsODNet), and the table is set
accordingly. `tests/test_traps.py` asserts it, because "restoring" 0.80/5.30 is
a tempting and wrong edit.

### Mineral phases: what the four fractions are made of (since 1.7.0)

The coarse fractions say how much of a body is metal or silicate; the
`minerals` list names what is there without saying how much. Since data
contract 1.7.0 every row also carries **`comp_phases`**, a JSON object of mass
fractions by mineral, read off the same `comp_class` row as every other
`comp_*` column:

```python
import json
json.loads(row["comp_phases"])
# S-type: {'nickel-iron': 0.06, 'olivine': 0.435, 'orthopyroxene': 0.18,
#          'pyroxene': 0.045, 'plagioclase': 0.09, 'carbon': 0.01,
#          'troilite': 0.055, 'chromite': 0.005}
```

It is **detail, not a second composition**, and it moves no existing column:

- **Within a group the table holds shares** (`mineralogy.PHASE_SHARES`), so
  the olivine, pyroxene and plagioclase of an S-type add back to its 0.75
  silicate exactly, and revising a coarse fraction moves its phases with it.
- **Accessory phases** (troilite, magnetite, chromite, ilmenite, spinel,
  carbonates) belong to none of the four groups. They are absolute fractions
  (`mineralogy.ACCESSORY_PHASES`) carved out of the residual, and never exceed
  it, so the residual a consumer floors at bulk silicate gets smaller, not
  larger.
- **Ices divide too:** the outer primitive classes (D, Z, P, T) carry the
  cometary H₂O : CO₂ : NH₃ mix (Rubin et al. 2019, 67P), where the hydrated
  C-complex's "ice" is bound water and stays water.
- **Metal carries its phosphide:** iron-meteorite and enstatite-chondrite
  classes put 1.5–3% of their metal in schreibersite, (Fe,Ni)₃P.
- **X and Xc are derived**, as the mass-weighted mixture of P, M and E, like
  every other field of those rows.

The splits follow each class's meteorite analogue: ordinary chondrites (Dunn
et al. 2010), CI and CM chondrites (King et al. 2015; Howard et al. 2015),
enstatite chondrites and aubrites, iron meteorites, HEDs, CV/CO, and Tagish
Lake for the D-types; `mineralogy.py` names each. A, R, O and T, the
leans of the S sub-classes toward their neighbours, and the amounts of the
D-types' Tagish Lake accessories have no source and say so. `Unknown` has no phases (the column is empty).
`tests/test_mineralogy.py` holds the sums, the residual bound and the X
mixture, and proves the checks can fail.

### Detailed phases: the alloy and the sulfides resolved (since 1.8.0)

`comp_phases` names two families as if each were one mineral: "nickel-iron"
and "troilite". Since data contract 1.8.0 every row also carries
**`comp_phases_detailed`**, the same JSON with both resolved, and
`comp_phases` is unchanged:

```python
json.loads(row["comp_phases_detailed"])
# S-type: {'kamacite': 0.033, 'taenite': 0.0228, 'tetrataenite': 0.0042,
#          'olivine': 0.435, ..., 'troilite': 0.055, 'chromite': 0.005,
#          'merrillite': 0.004, 'chlorapatite': 0.002}
```

- **The metal** is kamacite (~6.5 wt% Ni), taenite (~30%) and, in slowly
  cooled chondrites, tetrataenite (~50%); irons add cohenite, (Fe,Ni)₃C. A
  class whose metal has no source keeps the ~9% octahedrite alloy
  "nickel-iron" always meant (since 1.8.1; K too since 1.9.0). That 0.89 /
  0.11 kamacite / taenite split is a generic fallback, not a measurement:
  delivered to Earth, the alloy's contained element value runs from -11%
  (all kamacite) to +34% (the ordinary-chondrite taenite share) around it,
  and at cislunar it moves nothing (General_Research rc-699).
  Which class holds which mix is the point: ordinary-chondrite metal is
  Ni-rich because the iron oxidised into the silicate and the nickel stayed
  (Jarosewich 1990), so it is mostly taenite, where an M-type's is an
  octahedrite's kamacite.
- **The sulfides**: pyrrhotite and pentlandite in the hydrated and primitive
  classes; troilite with niningerite, oldhamite and daubreelite in the
  enstatite classes; troilite where it is troilite.
- **New accessories**: merrillite and chlorapatite in the S complex and Q,
  perovskite and hibonite in K and L.

It is a **refinement**: `mineralogy.PHASE_DETAIL` divides a `comp_phases`
entry into shares, so every entry adds back from its detailed phases, and
`mineralogy.DETAIL_ACCESSORIES` adds the new accessories inside the residual.
The module names the source of each split and the ones that have none.

### The precious-metal layer is optional and labelled

`PGM_ENRICHMENT_BY_TYPE` scales the platinum-group fraction of a metal phase by
parent-body differentiation history — core fragments enriched, basaltic crust
depleted — against a ~37 ppm PGM + Au baseline, a model assumption for
iron-meteorite metal: measured irons have a PGM-only median of 41 ppm and a
10th–90th percentile range of 15–108 (Cannon et al. 2023).

⚠️ **Neither the baseline nor the differentiated classes' factors trace to a
publication**; the factors are scenarios, since no published method places an
asteroid within the measured iron-meteorite spread. The undifferentiated, metal-bearing classes are computed (1.9.0):
PGMs are siderophile, so their little metal holds nearly all of the bulk's.
CI bulk PGM + Au, 3.438 ppm (Lodders 2010), divided by the metal fraction
gives 57 ppm for the S complex and Q (1.55×), 43 for K (1.16×) and 69 for L
(1.86×); LL-chondrite metal's 50–220 ppm (Kargel 1994) holds the S figure.
CI is not an ordinary chondrite or a CV, so these are first-order. The C
complex, whose metal is near zero, stays at 1.0.

It is a **valuation layer, not an observation**, and it is the one part of this
package that assumes you care about precious metals. If you do not, ignore the
`comp_pgm_enrichment` column; nothing else depends on it.

---

## Reference tables, without Python

[`reference/taxonomy_composition.csv`](reference/taxonomy_composition.csv),
[`reference/pgm_enrichment.csv`](reference/pgm_enrichment.csv) and
[`reference/mineral_phases.csv`](reference/mineral_phases.csv) (since 1.7.0) and
[`reference/mineral_phases_detailed.csv`](reference/mineral_phases_detailed.csv) (since 1.8.0)
are renderings of the tables in `asteroid_catalog/taxonomy.py` and
`asteroid_catalog/mineralogy.py`, browsable on GitHub.

The rendering is checked rather than trusted: `tests/test_reference_export.py`
regenerates them and holds them byte for byte against what is committed, so a
table edited without re-exporting turns the suite red instead of leaving two
answers in the repo.

---

## CLI

```bash
asteroid-catalog build --out ./data          # everything, ~1.59 M bodies
asteroid-catalog build --jpl-limit 5000 --no-ssodnet   # a fast sample
asteroid-catalog package ./data --out ./dist --tag data-2026-09-25   # gate + release assets
asteroid-catalog lookup Bennu --catalog ./data/asteroid_catalog.csv
asteroid-catalog taxonomy M                  # one class
asteroid-catalog taxonomy                    # all of them
```

A full build downloads ~435 MB from JPL, a ~850 MB SsODNet parquet and the
Minor Planet Center's ~180 MB designation links (both cached for 7 days by
default), and takes a few minutes on a warm connection.

---

## Library hygiene

Importing this package **writes nothing and creates nothing**. No stdout, no
output directory, no cache directory. Progress output is opt-in via
`set_verbose(True)` or the CLI, and `tests/test_library_hygiene.py` checks all
of it in a clean subprocess.

The exception is deliberate: a few messages print regardless, because they report
a defect rather than a condition. A diagnostic that has gone quiet reads
exactly like a clean result.

---

## Tests

```bash
pip install -e ".[test]"
pytest -q
ruff check          # unused imports and undefined names; CI runs it too
```

The tree lives in a synced folder, so `.githooks/` carries
[samebytes](https://github.com/loggger101/samebytes)' hook that repairs git's
stat cache after a checkout or merge; opt in once with
`git config core.hooksPath .githooks`. CI's `hooks` job holds the copies to
the samebytes release the test extra pins, and `tests/test_library_hygiene.py`
holds every git pin to one ref.

No network and no catalog required. The suite is mostly **the documented traps,
executed** — the designation regex that yields `"2024"` for `"2024 BX1"`, the
float-typed merge key, `str.contains` against regex metacharacters, an int64
designation column, and the NaN handling in the distinct-value optimisation.

`tests/test_physics.py` does the same for the physical limits: every case in it
is a row of the `data-2026-09-23` release that was impossible or unrealistic
(De Sitter at 495 g/cm³, Interamnia's one-figure JPL mass, TNO binaries, NEOs
sized off the belt), reduced to the columns that made it wrong. For a built
catalog, `python tools/audit_catalog.py <catalog>` runs the release gate plus
the checks no limit can decide, and `tools/albedo_tables.py` and
`tools/density_evidence.py` re-derive the albedo tables and re-check the class
densities against its measurements.

`python tools/sbdb_fields.py` asks SBDB for its field list (`?info=field`, one
call) and sorts it against `_JPL_FIELDS`: fields requested, fields declined
with a reason, fields nobody has reviewed, and requested fields SBDB no longer
lists. It exits 1 only on the last kind, since a dropped field fails the full
request and, if the safe fallback asks for it too, skips JPL altogether. On
2026-10-29 it listed 79 fields: `soln_date` is requested and unlisted but
still answers, and 31 are unreviewed, among them eleven `sigma_*`
uncertainties (the nine osculating-element sigmas, `sigma_q` and `sigma_ad`),
`first_obs` and `last_obs`, and `t_jup`. Requesting any of them
is a data-contract change.

---

## Provenance

Extracted from Module 1 of
[economicspace](https://github.com/loggger101/economicspace), an
asteroid-mining profitability pipeline, at `pipeline_version` 1.2.0
(commit `1ce0dba`). The
derivation chain was built there over fourteen releases; it is split out
because nothing in its schema knows what a mine is, and a merged asteroid
catalog with honest provenance is useful to anyone doing population statistics,
survey planning or target selection.

Nothing was re-typed. The package was built by slicing source line ranges, and
the extraction was verified in-process against the original module: reference
data leaf by leaf at raw IEEE bit patterns, and every pure function over a
stride sample of a real 1.55-million-row catalog. economicspace consumes its
published releases as its Stage 1: it downloads a pinned `data-*` release and
does not build.

MIT licensed. See [CITATIONS.md](CITATIONS.md) for what you owe the surveys.
