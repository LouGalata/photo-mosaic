#!/usr/bin/env python3
"""Convert HEIC/HEIF photos to JPEG copies, ready to upload to Google Drive.

    python3 scripts/convert_heic.py ~/Pictures/my-photos
    python3 scripts/convert_heic.py ~/Pictures/my-photos --max-size 1200

Creates a "converted" subfolder inside the folder you give it and writes one
.jpg per HEIC photo there. Your originals are never changed or deleted.
Files that were already converted are skipped, so it is safe to run again.
Videos (.mp4, .mov) and other files are ignored.

Uses macOS's built-in `sips` tool, so nothing needs to be installed.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HEIC = {".heic", ".heif"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert HEIC photos to JPEG copies in a 'converted' subfolder.")
    ap.add_argument("folder", help="folder that contains your photos")
    ap.add_argument("--max-size", type=int, default=1600,
                    help="longest side in pixels (default 1600; the mosaic only needs small pictures). 0 = keep full size")
    ap.add_argument("--quality", type=int, default=88, help="JPEG quality 1-100 (default 88)")
    args = ap.parse_args()

    if not shutil.which("sips"):
        print("This script needs macOS (the 'sips' tool was not found).", file=sys.stderr)
        return 2
    src = Path(args.folder).expanduser().resolve()
    if not src.is_dir():
        print(f"Not a folder: {src}", file=sys.stderr)
        return 2

    out = src / "converted"
    files = sorted(p for p in src.iterdir() if p.is_file() and p.suffix.lower() in HEIC and not p.name.startswith("."))
    other = sum(1 for p in src.iterdir() if p.is_file() and p.suffix.lower() not in HEIC and not p.name.startswith("."))
    if not files:
        print(f"No HEIC photos found in {src}")
        return 0
    out.mkdir(exist_ok=True)

    done = skipped = failed = 0
    for i, p in enumerate(files, 1):
        dest = out / (p.stem + ".jpg")
        if dest.exists():
            skipped += 1
            continue
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(args.quality)]
        if args.max_size > 0:
            cmd += ["-Z", str(args.max_size)]
        cmd += [str(p), "--out", str(dest)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and dest.exists():
            done += 1
        else:
            failed += 1
            print(f"  failed: {p.name}: {(r.stderr or r.stdout).strip()[:120]}", file=sys.stderr)
        if i % 25 == 0 or i == len(files):
            print(f"  {i}/{len(files)}")

    print(f"\nConverted {done}, already done {skipped}, failed {failed}. "
          f"({other} other file(s) such as videos were left alone.)")
    print(f"JPEG copies are in: {out}")
    print("Next: upload the 'converted' folder into your ChristmassMosaic folder in Google Drive.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
