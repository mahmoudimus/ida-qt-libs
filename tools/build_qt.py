"""Configure and build namespaced Qt from source.

The recipe is deliberately minimal: Qt's own defaults plus the namespace IDA
requires. We do not speculatively disable features. Hex-Rays publishes no build
recipe, so guessing a feature-flag list would risk ABI drift against the Qt that
IDA actually links; the ABI report measures the result instead.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

from tools.fetch_source import extract, fetch_qtbase
from tools.matrix import Release, find_release, load_matrix
from tools.patches import apply_all as apply_patches

# Departures from a stock Qt build, recorded in BUILDINFO.json so consumers can
# audit exactly how these libraries differ from an off-the-shelf Qt.
DEVIATIONS: dict[str, str] = {
    "QT_NAMESPACE": (
        "Set to QT. IDA's binaries import Qt symbols through namespace QT; "
        "a stock Qt cannot satisfy those references."
    ),
    "QT_BUILD_TESTS": "OFF. Tests are not shipped and roughly double build time.",
    "QT_BUILD_EXAMPLES": "OFF. Examples are not shipped.",
}


def configure_args(
    release: Release,
    source_dir: pathlib.Path,
    build_dir: pathlib.Path,
    prefix: pathlib.Path,
) -> list[str]:
    """CMake configure arguments for a namespaced qtbase build."""
    return [
        "cmake",
        "-GNinja",
        "-B",
        str(build_dir),
        f"-DCMAKE_INSTALL_PREFIX={prefix}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=ON",
        "-DQT_NAMESPACE=QT",
        "-DQT_BUILD_TESTS=OFF",
        "-DQT_BUILD_EXAMPLES=OFF",
        str(source_dir),
    ]


def build_commands(build_dir: pathlib.Path, jobs: int | None = None) -> list[list[str]]:
    parallel = ["--parallel"]
    if jobs:
        parallel.append(str(jobs))
    return [
        ["cmake", "--build", str(build_dir), "--config", "Release", *parallel],
        ["cmake", "--install", str(build_dir), "--config", "Release"],
    ]


def _run(command: list[str]) -> None:
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ida-version", required=True)
    parser.add_argument(
        "--matrix", type=pathlib.Path, default=pathlib.Path("matrix.yaml")
    )
    parser.add_argument("--work", type=pathlib.Path, default=pathlib.Path("work"))
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    options = parser.parse_args(argv)

    release = find_release(load_matrix(options.matrix), options.ida_version)

    cache = options.work / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    archive = fetch_qtbase(release.qt_version, release.qt_sha256, cache)
    source_dir = extract(archive, options.work / "src")

    # IDA does not link a stock Qt. Reapply Hex-Rays' own modifications before
    # building, or the result is missing two exported symbols and lays out
    # QAbstractItemView's vtable differently from the Qt IDA actually loads.
    apply_patches(source_dir)

    build_dir = options.work / "build"
    prefix = options.work / "prefix"

    _run(configure_args(release, source_dir, build_dir, prefix))
    for command in build_commands(build_dir, options.jobs):
        _run(command)

    print(f"Qt {release.qt_version} installed to {prefix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
