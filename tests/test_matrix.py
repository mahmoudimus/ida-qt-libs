import pathlib

import pytest

from tools.matrix import (
    find_release,
    load_matrix,
    qt_source_url,
    tag_name,
)

MATRIX = pathlib.Path(__file__).resolve().parents[1] / "matrix.yaml"


def test_qt_source_url_uses_qtbase_submodule_archive():
    assert qt_source_url("6.8.2") == (
        "https://download.qt.io/archive/qt/6.8/6.8.2/submodules/"
        "qtbase-everywhere-src-6.8.2.tar.xz"
    )


def test_matrix_ships_93_and_94():
    releases = load_matrix(MATRIX)
    assert {r.ida_version for r in releases} == {"9.3", "9.4.0"}


def test_every_release_pins_qt_682_with_verified_checksum():
    # Checksum verified against download.qt.io on 2026-08-02.
    expected = "012043ce6d411e6e8a91fdc4e05e6bedcfa10fcb1347d3c33908f7fdd10dfe05"
    for release in load_matrix(MATRIX):
        assert release.qt_version == "6.8.2"
        assert release.qt_sha256 == expected


def test_required_modules_match_historical_x64_win_qt():
    # SDK 9.2/9.3 shipped exactly these four import libraries.
    for release in load_matrix(MATRIX):
        assert release.modules_required == ["Core", "Gui", "Widgets", "PrintSupport"]


def test_94_reuses_93_golden_libs_because_94_ships_none():
    release = find_release(load_matrix(MATRIX), "9.4.0")
    assert release.golden_libs_ref == "v9.3.1-sdk.1"


def test_tag_name_follows_release_scheme():
    release = find_release(load_matrix(MATRIX), "9.4.0")
    assert tag_name(release) == "ida-9.4.0-qt-6.8.2-win64"


def test_find_release_rejects_unknown_version():
    with pytest.raises(KeyError, match="9.9.9"):
        find_release(load_matrix(MATRIX), "9.9.9")


def test_loader_rejects_release_missing_a_required_module(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "releases:\n"
        "  - ida_version: '9.4.0'\n"
        "    sdk_tag: 'v9.4.0-release'\n"
        "    qt_version: '6.8.2'\n"
        "    qt_sha256: 'deadbeef'\n"
        "    vs_version: '2022'\n"
        "    golden_libs_ref: 'v9.3.1-sdk.1'\n"
        "    strict_abi: false\n"
        "    modules_required: ['Core', 'Gui']\n"
        "    modules_optional: []\n"
    )
    with pytest.raises(ValueError, match="PrintSupport"):
        load_matrix(bad)


def test_abi_check_is_a_hard_gate():
    # The patched build reproduces Hex-Rays' shipped symbols exactly
    # (26,703/26,703), so a missing symbol now indicates a real regression and
    # must fail the release rather than being reported as advisory.
    for release in load_matrix(MATRIX):
        assert release.strict_abi is True
