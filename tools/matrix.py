"""Load and validate the IDA release -> Qt build matrix."""

from __future__ import annotations

import dataclasses
import pathlib

import yaml

# The four import libraries that IDA SDK 9.2 and 9.3 shipped in
# src/lib/x64_win_qt. An artifact missing any of them is not a drop-in
# replacement, so packaging refuses to publish it.
HISTORICAL_MODULES = ("Core", "Gui", "Widgets", "PrintSupport")


@dataclasses.dataclass(frozen=True)
class Release:
    ida_version: str
    sdk_tag: str
    qt_version: str
    qt_sha256: str
    vs_version: str
    golden_libs_ref: str | None
    strict_abi: bool
    modules_required: list[str]
    modules_optional: list[str]


def qt_source_url(qt_version: str) -> str:
    """URL of the qtbase source archive for *qt_version*.

    We fetch qtbase alone (~48 MB) rather than qt-everywhere (~994 MB); every
    module this project ships lives in qtbase.
    """
    major, minor, _patch = qt_version.split(".")
    series = f"{major}.{minor}"
    return (
        f"https://download.qt.io/archive/qt/{series}/{qt_version}/submodules/"
        f"qtbase-everywhere-src-{qt_version}.tar.xz"
    )


def tag_name(release: Release) -> str:
    return f"ida-{release.ida_version}-qt-{release.qt_version}-win64"


def load_matrix(path: pathlib.Path) -> list[Release]:
    document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = document.get("releases") or []
    if not entries:
        raise ValueError(f"{path} defines no releases")

    releases = []
    for entry in entries:
        release = Release(
            ida_version=str(entry["ida_version"]),
            sdk_tag=str(entry["sdk_tag"]),
            qt_version=str(entry["qt_version"]),
            qt_sha256=str(entry["qt_sha256"]),
            vs_version=str(entry["vs_version"]),
            golden_libs_ref=entry.get("golden_libs_ref"),
            strict_abi=bool(entry.get("strict_abi", False)),
            modules_required=list(entry["modules_required"]),
            modules_optional=list(entry.get("modules_optional", [])),
        )
        missing = [m for m in HISTORICAL_MODULES if m not in release.modules_required]
        if missing:
            raise ValueError(
                f"release {release.ida_version} omits required module(s) "
                f"{', '.join(missing)}; x64_win_qt parity needs "
                f"{', '.join(HISTORICAL_MODULES)}"
            )
        releases.append(release)
    return releases


def find_release(releases: list[Release], ida_version: str) -> Release:
    for release in releases:
        if release.ida_version == ida_version:
            return release
    known = ", ".join(r.ida_version for r in releases)
    raise KeyError(f"no release {ida_version} in matrix (known: {known})")
