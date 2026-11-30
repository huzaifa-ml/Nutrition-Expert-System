"""Build a native Windows distribution for the current Python architecture."""

from __future__ import annotations

import argparse
import platform
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def normalized_architecture() -> str:
    machine = platform.machine().casefold()
    if machine in {"arm64", "aarch64"}:
        return "ARM64"
    if machine in {"amd64", "x86_64"}:
        return "x64"
    return machine


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a native Windows app distribution with PyInstaller."
    )
    parser.add_argument(
        "--architecture",
        choices=("ARM64", "x64"),
        required=True,
        help="Must match the architecture of the Python interpreter running this script.",
    )
    args = parser.parse_args(argv)

    actual_architecture = normalized_architecture()
    if actual_architecture != args.architecture:
        parser.error(
            f"Requested {args.architecture}, but this Python interpreter is "
            f"{actual_architecture}. Use a native {args.architecture} Python "
            "environment; PyInstaller does not cross-build Windows architectures."
        )

    distribution_name = f"NutritionExpertSystem-Windows-{args.architecture}"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--exclude-module",
        "pytest",
        "--hidden-import",
        "PySide6.QtMultimedia",
        "--name",
        distribution_name,
        "--icon",
        str(PROJECT_ROOT / "assets" / "images" / "branding" / "nutrition-expert-system.ico"),
        "--add-data",
        f"{PROJECT_ROOT / 'assets'};assets",
        "--distpath",
        str(PROJECT_ROOT / "dist"),
        "--specpath",
        str(PROJECT_ROOT / "build" / args.architecture),
        "--workpath",
        str(PROJECT_ROOT / "build" / args.architecture),
        str(PROJECT_ROOT / "main.py"),
    ]
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)
    print(
        f"Built {PROJECT_ROOT / 'dist' / distribution_name}\n"
        "The development database is not included."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
