#!/usr/bin/env python3
"""Build ``dist/<skill>.zip`` for upload to Claude apps or the Claude API.

The archive holds one top-level folder named after the skill, with
SKILL.md directly inside it, plus a LICENSE: the skill's own, else the one
next to the skill folder or at the repository root. Caches and OS files
are left out; timestamps are fixed so builds are reproducible. Runs the
validator first and refuses to package an invalid skill.

Usage:
    python3 tools/package_skill.py [SKILL_DIR] [--out DIR] [--license FILE]
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

from validate_skill import ROOT, default_skill_dir, validate

EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db"}
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def package_files(skill_dir: Path) -> list[Path]:
    """Files of the skill that belong in the archive, sorted."""
    return sorted(
        p for p in skill_dir.rglob("*")
        if p.is_file()
        and not EXCLUDE_DIRS.intersection(p.relative_to(skill_dir).parts)
        and p.suffix not in EXCLUDE_SUFFIXES
        and p.name not in EXCLUDE_NAMES
    )


def find_license(skill_dir: Path) -> Path | None:
    """LICENSE in the skill folder, the two folders above it or the root."""
    for place in (skill_dir, skill_dir.parent, skill_dir.parent.parent, ROOT):
        if (place / "LICENSE").is_file():
            return place / "LICENSE"
    return None


def build(skill_dir: Path, out_dir: Path,
          license_file: Path | None = None) -> Path:
    """Write the archive and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{skill_dir.name}.zip"
    entries = [(p, f"{skill_dir.name}/{p.relative_to(skill_dir).as_posix()}")
               for p in package_files(skill_dir)]
    license_file = license_file or find_license(skill_dir)
    if license_file is not None and not (skill_dir / "LICENSE").exists():
        entries.append((license_file, f"{skill_dir.name}/LICENSE"))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in entries:
            info = zipfile.ZipInfo(arcname, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if src.suffix == ".py" else 0o644) << 16
            zf.writestr(info, src.read_bytes())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("skill_dir", nargs="?")
    parser.add_argument("--out", default=str(ROOT / "dist"))
    parser.add_argument("--license", help="LICENSE file to bundle")
    args = parser.parse_args(argv)
    skill_dir = Path(args.skill_dir or default_skill_dir()).resolve()

    errors, _ = validate(skill_dir)
    if errors:
        for e in errors:
            print(f"ERROR    {e}")
        print("not packaged: fix the errors above")
        return 1
    target = build(skill_dir, Path(args.out),
                   Path(args.license) if args.license else None)
    with zipfile.ZipFile(target) as zf:
        for name in zf.namelist():
            print(f"  {name}")
    print(f"wrote {target} ({target.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
