# -*- coding: utf-8 -*-
"""Give a published release this package's working catalog, under a tag of its own.

    gh release download data-2026-12-03b --dir old
    python tools/recut_release.py old --tag data-2026-12-03c --out dist

A build cannot be repeated, so a release gets `working_catalog.csv.gz` and
`composition.csv` (working.py) cut from its own catalog, in place of any it has:
one from before 0.21.0 has neither, and one from before 0.22.0 has no
`comp_makeup`.  Every other file is copied as it is, the catalog included: the same
bodies and the same numbers.  The manifest keeps what it said, names the release
it was cut from in `cut_from` and what that one had otherwise in `cut_again`, and
gains what `package` writes since.
"""
import argparse
import gzip
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asteroid_catalog import release, working  # noqa: E402


def _wrong(folder, manifest):
    """The files that are not the bytes the manifest says."""
    return [name for name, entry in manifest["files"].items()
            if not os.path.isfile(os.path.join(folder, name))
            or working.file_entry(os.path.join(folder, name)) != entry]


def recut(folder, tag, out_dir):
    """The new release's manifest, its files written to `out_dir`."""
    with open(os.path.join(folder, release.MANIFEST), encoding="utf-8") as fh:
        manifest = json.load(fh)
    if tag == manifest["release_tag"]:
        raise ValueError("%s is published, and a release is never replaced" % tag)
    wrong = _wrong(folder, manifest)
    if wrong:
        raise ValueError("not the bytes %s says: %s" % (release.MANIFEST, ", ".join(wrong)))
    above = os.path.dirname(os.path.abspath(out_dir))
    stage = tempfile.mkdtemp(prefix=".recut-", dir=above)
    try:
        whole = os.path.join(stage, release.CATALOG_CSV)
        with gzip.open(os.path.join(folder, release.CATALOG_GZ), "rb") as src, \
                open(whole, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        if working.file_entry(whole) != manifest["catalog_csv"]:
            raise ValueError("%s does not hold the catalog the manifest says" % release.CATALOG_GZ)
        had = manifest["files"]
        for name in had:
            shutil.copyfile(os.path.join(folder, name), os.path.join(stage, name))
        added = working.cut(whole, stage)          # after them: it may replace two
        os.remove(whole)
        again = [name for name, entry in added["files"].items() if had.get(name, entry) != entry]
        manifest = {**manifest, **added, "files": {**had, **added["files"]},
                    "cut_from": manifest["release_tag"], "release_tag": tag, "cut_again": again}
        wrong = _wrong(stage, manifest)
        if wrong:
            raise ValueError("written, and not what the manifest says: %s" % ", ".join(wrong))
        release.write_manifest(manifest, stage)
        os.rename(stage, out_dir)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return manifest


def main(argv=None):
    """The exit code: 1, with the reason, when nothing was written."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", help="the published release's assets")
    ap.add_argument("--tag", required=True, help="the new release's tag")
    ap.add_argument("--out", required=True, help="where to write its assets; must not exist")
    args = ap.parse_args(argv)
    try:
        if os.path.exists(args.out):
            raise ValueError("%s is there already" % args.out)
        made = recut(args.folder, args.tag, args.out)
    except (OSError, ValueError, KeyError) as exc:
        print("FAIL  %s" % exc)
        return 1
    print("%s: %d bodies, cut from %s -> %s"
          % (made["release_tag"], made["rows"], made["cut_from"], args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
