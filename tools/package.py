"""Package a built Qt prefix into a release artifact.

The artifact carries headers and import libraries only. Plugins load into IDA's
process and resolve Qt from IDA's own installation at runtime, so shipping DLLs
would add no capability while risking users shadowing IDA's binaries with a
subtly different build.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import zipfile

from tools.build_qt import DEVIATIONS, configure_args
from tools.fetch_source import sha256_file
from tools.matrix import Release, find_release, load_matrix, qt_source_url, tag_name
from tools.patches import manifest as patch_manifest


class MissingModuleError(Exception):
    """Raised when a required import library is absent from the build."""


def import_lib_name(module: str) -> str:
    return f"Qt6{module}.lib"


def collect_libs(
    lib_dir: pathlib.Path, release: Release
) -> tuple[list[pathlib.Path], list[str]]:
    """Return the import libraries to ship and any absent optional modules."""
    found: list[pathlib.Path] = []
    missing_required: list[str] = []

    for module in release.modules_required:
        candidate = lib_dir / import_lib_name(module)
        if candidate.is_file():
            found.append(candidate)
        else:
            missing_required.append(module)

    if missing_required:
        names = ", ".join(import_lib_name(m) for m in missing_required)
        raise MissingModuleError(
            f"build produced no {names}; "
            "the artifact would not be a drop-in x64_win_qt replacement"
        )

    missing_optional: list[str] = []
    for module in release.modules_optional:
        candidate = lib_dir / import_lib_name(module)
        if candidate.is_file():
            found.append(candidate)
        else:
            missing_optional.append(module)

    return found, missing_optional


def build_info(
    release: Release,
    configure_command: list[str],
    toolset: str,
    recipe_sha: str,
) -> dict:
    return {
        "ida_version": release.ida_version,
        "ida_sdk_tag": release.sdk_tag,
        "qt_version": release.qt_version,
        "qt_source_url": qt_source_url(release.qt_version),
        "qt_source_sha256": release.qt_sha256,
        "msvc_toolset": toolset,
        "vs_version": release.vs_version,
        "configure_command": configure_command,
        "deviations": DEVIATIONS,
        "qt_patches": patch_manifest(),
        "recipe_git_sha": recipe_sha,
        "contains_dlls": False,
        "platform": "windows-x64",
    }


def package(
    prefix: pathlib.Path,
    source_dir: pathlib.Path,
    release: Release,
    out_dir: pathlib.Path,
    configure_command: list[str],
    toolset: str,
    recipe_sha: str,
) -> pathlib.Path:
    root = tag_name(release)
    libs, missing_optional = collect_libs(prefix / "lib", release)
    if missing_optional:
        print(f"note: optional modules not built: {', '.join(sorted(missing_optional))}")

    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{root}.zip"
    info = build_info(release, configure_command, toolset, recipe_sha)
    info["modules"] = sorted(p.stem.removeprefix("Qt6") for p in libs)
    info["modules_missing_optional"] = sorted(missing_optional)

    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for lib in libs:
            bundle.write(lib, f"{root}/lib/{lib.name}")

        include_dir = prefix / "include"
        for path in sorted(include_dir.rglob("*")):
            if path.is_file():
                bundle.write(path, f"{root}/include/{path.relative_to(include_dir)}")

        licenses = source_dir / "LICENSES"
        for path in sorted(licenses.rglob("*")):
            if path.is_file():
                bundle.write(path, f"{root}/LICENSES/{path.relative_to(licenses)}")

        bundle.writestr(f"{root}/BUILDINFO.json", json.dumps(info, indent=2) + "\n")

    return archive_path


def write_checksums(paths: list[pathlib.Path], dest: pathlib.Path) -> pathlib.Path:
    lines = [f"{sha256_file(p)}  {p.name}" for p in paths]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ida-version", required=True)
    parser.add_argument(
        "--matrix", type=pathlib.Path, default=pathlib.Path("matrix.yaml")
    )
    parser.add_argument("--prefix", type=pathlib.Path, required=True)
    parser.add_argument("--source", type=pathlib.Path, required=True)
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path("artifacts"))
    parser.add_argument("--toolset", default="unknown")
    parser.add_argument("--recipe-sha", default="unknown")
    parser.add_argument("--configure-command", default="")
    options = parser.parse_args(argv)

    release = find_release(load_matrix(options.matrix), options.ida_version)

    # Reconstruct the configure line from the same function the build driver
    # uses, so BUILDINFO.json cannot drift from the recipe that produced these
    # libraries.
    configure_command = options.configure_command.split() or configure_args(
        release, options.source, options.prefix.parent / "build", options.prefix
    )

    archive = package(
        options.prefix,
        options.source,
        release,
        options.out,
        configure_command=configure_command,
        toolset=options.toolset,
        recipe_sha=options.recipe_sha,
    )
    write_checksums([archive], options.out / "SHA256SUMS")
    print(f"packaged {archive}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
