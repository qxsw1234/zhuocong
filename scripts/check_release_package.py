#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check release package for forbidden and required files."""

from __future__ import annotations

import argparse
import os
import sys
import zipfile
from pathlib import Path


FORBIDDEN = {
    ".env",
    "data/pet.db",
    "data/settings.json",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "tests",
}

FORBIDDEN_EXTENSIONS = {".pyc"}

REQUIRED = {
    "DesktopPetAI.exe",
    "LICENSE",
    "assets/skins/default/manifest.json",
    "docs/privacy.md",
    ".env.example",
}

REQUIRED_DIRS = {
    "assets/skins/default",
    "docs",
}


def scan_dir(dist_dir: str) -> tuple[list[str], list[str]]:
    """Scan a directory for forbidden/required files."""
    base = Path(dist_dir)
    if not base.exists():
        return [], [f"dist directory not found: {dist_dir}"]

    found_forbidden = []
    found_required = []

    # Check forbidden items
    for root, dirs, files in os.walk(str(base)):
        rel_root = os.path.relpath(root, str(base))
        if rel_root == ".":
            rel_root = ""
        # Check directories
        for d in list(dirs):
            rel_dir = (os.path.join(rel_root, d) if rel_root else d).replace(os.sep, "/")
            # Check against forbidden paths
            for forbid in FORBIDDEN:
                if forbid.startswith(rel_dir) or rel_dir.startswith(forbid):
                    found_forbidden.append(rel_dir)
            # Check forbidden extensions
            if rel_dir.endswith("__pycache__"):
                found_forbidden.append(rel_dir)
        # Check files
        for f in files:
            rel_file = (os.path.join(rel_root, f) if rel_root else f).replace(os.sep, "/")
            if rel_file in FORBIDDEN:
                found_forbidden.append(rel_file)
            if any(rel_file.endswith(ext) for ext in FORBIDDEN_EXTENSIONS):
                found_forbidden.append(rel_file)
            if rel_file in REQUIRED:
                found_required.append(rel_file)

    return found_forbidden, found_required


def scan_zip(zip_path: str) -> tuple[list[str], list[str]]:
    """Scan a zip file for forbidden/required files."""
    found_forbidden = []
    found_required = []

    try:
        with zipfile.ZipFile(zip_path, "r") as z:
            names = z.namelist()
    except Exception as exc:
        return [], [f"Could not open zip: {exc}"]

    for name in names:
        # Remove trailing / for directory checking
        clean = name.rstrip("/")
        # Remove any common prefix
        parts = clean.split("/")
        for i in range(len(parts)):
            partial = "/".join(parts[i:])
            if partial in FORBIDDEN:
                found_forbidden.append(clean)
                break
            if any(partial.endswith(ext) for ext in FORBIDDEN_EXTENSIONS):
                found_forbidden.append(clean)
                break
            for forbid in FORBIDDEN:
                if forbid.startswith(partial) and len(partial) <= len(forbid):
                    found_forbidden.append(clean)
                    break

        # Check required (relative from zip root)
        rel_name = clean
        if rel_name in REQUIRED:
            found_required.append(rel_name)

    return found_forbidden, found_required


def check_missing_required(found_required: list[str]) -> list[str]:
    """Return required items not found."""
    return sorted(REQUIRED - set(found_required))


def main() -> int:
    parser = argparse.ArgumentParser(description="Check release package for DesktopPetAI")
    parser.add_argument("--dist-dir", default=None, help="Path to dist directory")
    parser.add_argument("--zip", default=None, help="Path to release zip file")
    args = parser.parse_args()

    exit_code = 0

    if args.dist_dir:
        print(f"\n=== Checking dist directory: {args.dist_dir} ===")
        fb, req = scan_dir(args.dist_dir)
        missing = check_missing_required(req)

        if fb:
            print(f"  [FAIL] Forbidden files found: {len(fb)}")
            for f in fb[:10]:
                print(f"    - {f}")
            exit_code = 1
        else:
            print("  [OK] No forbidden files found")

        if missing:
            print(f"  [FAIL] Missing required items: {missing}")
            exit_code = 1
        else:
            print("  [OK] All required items present")

        if not fb and not missing:
            print("  [OK] Package check passed")

    if args.zip:
        print(f"\n=== Checking zip: {args.zip} ===")
        fb, req = scan_zip(args.zip)
        missing = check_missing_required(req)

        if fb:
            print(f"  [FAIL] Forbidden files in zip: {len(fb)}")
            for f in fb[:10]:
                print(f"    - {f}")
            if exit_code == 0:
                exit_code = 1
        else:
            print("  [OK] No forbidden files in zip")

        if missing:
            print(f"  [FAIL] Missing required items in zip: {missing}")
            exit_code = 1
        else:
            print("  [OK] All required items present in zip")

    if exit_code == 0:
        print("\n[OK] Release package check passed")
    else:
        print(f"\n[FAIL] Release package check failed (exit code: {exit_code})")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
