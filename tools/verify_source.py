#!/usr/bin/env python3
"""Validate the pinned upstream TempleOS source checkout.

TempleOS uses HolyC and its own compiler. This script validates source
provenance and the upstream self-host build recipe; it is not a HolyC compiler.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

UPSTREAM_COMMIT = "c26482bb6ad3f80106d28504ec5db3c6a360732c"
REQUIRED_FILES = (
    "ReadMe.TXT",
    "Compiler/Compiler.PRJ",
    "Kernel/Kernel.PRJ",
    "Adam/Opt/Boot/BootDVDIns.HC",
    "Adam/Opt/Boot/BootHDIns.HC",
    "Kernel/EdLite.HC",
    "Kernel/SerialDev/Mouse.HC",
    "Kernel/BlkDev/FileSysRedSea.HC",
    "Adam/ABlkDev/FileMgr.HC",
    "Adam/Snd/MakeSnd.HC",
    "Adam/Snd/SndFile.HC",
    "Adam/Gr/GrPalette.HC",
    "Misc/DoDistro.HC",
)


def git_head(source: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.STDOUT,
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise RuntimeError(f"Cannot read upstream Git submodule revision: {exc}") from exc


def validate_source(source: Path) -> list[str]:
    if not source.is_dir():
        raise RuntimeError(f"Source directory does not exist: {source}")
    actual = git_head(source)
    if actual != UPSTREAM_COMMIT:
        raise RuntimeError(
            f"Unexpected TempleOS source revision: {actual}; expected {UPSTREAM_COMMIT}"
        )

    missing = [name for name in REQUIRED_FILES if not (source / name).is_file()]
    if missing:
        raise RuntimeError("Missing upstream source files: " + ", ".join(missing))

    readme = (source / "ReadMe.TXT").read_text(errors="replace")
    if "TempleOS compiler" not in readme or "cannot be compiled outside TempleOS" not in readme:
        raise RuntimeError("Upstream compiler/runtime constraint was not found in ReadMe.TXT")

    dvd_installer = (source / "Adam/Opt/Boot/BootDVDIns.HC").read_text(errors="replace")
    if 'Cmp("/Compiler/Compiler","Compiler",,':')' not in dvd_installer:
        raise RuntimeError("BootDVDIns does not contain the upstream Compiler build step")
    if 'Cmp("/Kernel/Kernel","Kernel",,':')' not in dvd_installer:
        raise RuntimeError("BootDVDIns does not contain the upstream Kernel build step")

    distro = (source / "Misc/DoDistro.HC").read_text(errors="replace")
    for token in ("BootDVDIns", "CopyTree", "RedSeaISO"):
        if token not in distro:
            raise RuntimeError(f"Upstream distribution recipe is missing {token}")

    return list(REQUIRED_FILES)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("upstream/TempleOS"))
    args = parser.parse_args()
    checked = validate_source(args.source)
    print(f"TEMPLEOS_SOURCE_OK: {UPSTREAM_COMMIT}")
    print(f"required source files checked: {len(checked)}")
    for path in checked:
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"TEMPLEOS_SOURCE_FAILED: {exc}")
