# -*- coding: utf-8 -*-
"""The working catalog: the columns the programs that use the catalog read.

The catalog is 2.5 GB, and most of it is one of about 32 compositions written out
again on every row.  So a release also carries

    working_catalog.csv.gz  WORKING_COLUMNS, as the catalog has them, one row a body
    composition.csv         COMPOSITION_COLUMNS, one row a `comp_class`

and the second joined to the first on `comp_class` gives every one of those
columns back, character for character.  Both are cut from the catalog's text, so
no number is read or written on the way.  `composition.csv` has one column the
catalog has not, `comp_makeup` (makeup.py).

WORKING_COLUMNS is a contract with the programs that read it (economicspace,
spacemission, spacesheet).  A column is added when one of them comes to need it,
and `cut` refuses a catalog that lacks one: better here than in each of them.
"""

import collections
import csv
import hashlib
import os

from pandas import read_csv

from .makeup import makeup_json
from .mineralogy import phases_detailed_json

WORKING_CSV = "working_catalog.csv"
WORKING_GZ = WORKING_CSV + ".gz"
COMPOSITION_CSV = "composition.csv"

WORKING_COLUMNS = (
    # Stage 4's model
    "designation", "name", "is_neo", "spectral_type", "diameter_km", "rotation_period_h",
    "eccentricity", "semi_major_axis_au", "inclination_deg", "estimated_mass_kg",
    "density_gcm3", "comp_class", "catalog_date", "pipeline_version",
    # the dashboard: the orbit it draws, how well that is known, where the class is from
    "longitude_asc_node_deg", "arg_perihelion_deg", "orbit_condition_code",
    "observation_arc_days", "n_observations", "spectral_type_source",
    # the worksheet: what a value was worked out from, and who measured it
    "absolute_magnitude_h", "albedo", "albedo_assumed_for_diameter", "diameter_source",
    "derived_diameter_is_estimate", "density_measured", "mass_measured", "h_provider",
    "albedo_provider", "diameter_provider", "rotation_period_provider", "mass_provider",
    "orbit_provider", "orbit_solution_date", "element_epoch_jd", "element_epoch_timescale")

# Named, not every `comp_*`: `comp_class_albedo_range` is each body's own.
COMPOSITION_COLUMNS = (
    "comp_group", "comp_composition", "comp_minerals", "comp_notes", "comp_density_est_gcm3",
    "comp_metal_fraction", "comp_silicate_fraction", "comp_carbon_fraction",
    "comp_ice_fraction", "comp_phases", "comp_phases_detailed", "comp_pgm_enrichment")

# 0.22.0: every mineral in the class, adding to 1 (makeup.py).  In this table and
# not in the catalog, where it would be written out again on every row.
MAKEUP_COLUMN = "comp_makeup"

# How many bodies carry each value: a consumer checks it knows every one of them.
LABEL_COLUMNS = ("diameter_source", "spectral_type_source")
_STAMPS = ("catalog_date", "pipeline_version")


def file_entry(path):
    """A file's size and checksum, as a manifest gives them."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return {"bytes": os.path.getsize(path), "sha256": digest.hexdigest()}


def _write_composition(path, columns, found, stamps):
    """The table, and why it cannot be one: an empty list when it can."""
    problems = ["%s: expected one value, found %s" % (name, sorted(seen)[:5])
                for name, seen in stamps.items() if len(seen) != 1]
    problems += ["comp_class %s has %d compositions; the table holds one for each class"
                 % (kind, len(seen)) for kind, seen in sorted(found.items()) if len(seen) > 1]
    if problems:
        return problems
    with open(path, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, lineterminator="\r\n")
        out.writerow(["comp_class", *columns, MAKEUP_COLUMN, *_STAMPS])
        for kind, (cells,) in sorted(found.items()):
            out.writerow([kind, *cells, makeup_json(kind) or "",
                          *(value for name in _STAMPS for value in stamps[name])])
    if read_csv(path)["comp_class"].isna().any():
        problems.append("comp_class is blank, or a word pandas reads as blank, on some rows")
    # The makeup comes from this package's tables, so they must be the tables the
    # catalog was built from.
    detailed = columns.index("comp_phases_detailed")
    problems += ["comp_class %s was built from other composition tables than this package's"
                 % kind for kind, (cells,) in sorted(found.items())
                 if cells[detailed] != (phases_detailed_json(kind) or "")]
    return problems


def cut(catalog_csv, out_dir):
    """Write the two files, and return what a manifest says of them.

    Raises ValueError, with every reason, and leaves neither file behind when the
    catalog cannot be cut: a column missing, or a body whose composition is not
    its class's.
    """
    from .release import gzip_deterministic
    small = os.path.join(out_dir, WORKING_CSV)
    table = os.path.join(out_dir, COMPOSITION_CSV)
    found = collections.defaultdict(set)
    labels = {name: collections.Counter() for name in LABEL_COLUMNS}
    stamps = {name: set() for name in _STAMPS}
    try:
        with open(catalog_csv, encoding="utf-8", newline="") as src:
            body = csv.reader(src)
            at = {name: n for n, name in enumerate(next(body, []))}
            gone = [c for c in (*WORKING_COLUMNS, *COMPOSITION_COLUMNS) if c not in at]
            if gone:
                raise ValueError("the working catalog needs columns this one lacks: %s"
                                 % ", ".join(gone))
            columns = [c for c in at if c in WORKING_COLUMNS]
            keep = [at[c] for c in columns]
            told = [c for c in at if c in COMPOSITION_COLUMNS]
            tells, kind = [at[c] for c in told], at["comp_class"]
            counted = [(seen, at[name]) for name, seen in labels.items()]
            stamped = [(seen, at[name]) for name, seen in stamps.items()]
            with open(small, "w", encoding="utf-8", newline="") as dst:
                out = csv.writer(dst, lineterminator="\r\n")
                out.writerow(columns)
                for row in body:
                    out.writerow([row[n] for n in keep])
                    found[row[kind]].add(tuple(row[n] for n in tells))
                    for seen, n in counted:
                        seen[row[n]] += 1
                    for seen, n in stamped:
                        seen.add(row[n])
        problems = _write_composition(table, told, found, stamps)
        if problems:
            raise ValueError("; ".join(problems))
        gzip_deterministic(small, os.path.join(out_dir, WORKING_GZ))
        return {"working_csv": file_entry(small), "working_columns": columns,
                "labels": {name: dict(sorted(seen.items())) for name, seen in labels.items()},
                "files": {name: file_entry(os.path.join(out_dir, name))
                          for name in (WORKING_GZ, COMPOSITION_CSV)}}
    except ValueError:
        if os.path.exists(table):
            os.remove(table)
        raise
    finally:
        if os.path.exists(small):
            os.remove(small)
