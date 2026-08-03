import json
import zipfile

import pytest

from tools.matrix import Release
from tools.package import (
    MissingModuleError,
    build_info,
    collect_libs,
    import_lib_name,
    package,
    write_checksums,
)

RELEASE = Release(
    ida_version="9.4.0",
    sdk_tag="v9.4.0-release",
    qt_version="6.8.2",
    qt_sha256="0" * 64,
    vs_version="2022",
    golden_libs_ref="v9.3.1-sdk.1",
    strict_abi=False,
    modules_required=["Core", "Gui", "Widgets", "PrintSupport"],
    modules_optional=["OpenGL", "Network", "DBus"],
)


def make_prefix(tmp_path, modules):
    prefix = tmp_path / "prefix"
    (prefix / "lib").mkdir(parents=True)
    (prefix / "include" / "QtCore").mkdir(parents=True)
    (prefix / "include" / "QtCore" / "qstring.h").write_text("// qstring\n")
    for module in modules:
        (prefix / "lib" / f"Qt6{module}.lib").write_bytes(b"\x00import\x00")
        # A DLL in the build tree must never reach the artifact.
        (prefix / "bin").mkdir(exist_ok=True)
        (prefix / "bin" / f"Qt6{module}.dll").write_bytes(b"MZ")
    return prefix


def make_source(tmp_path):
    source = tmp_path / "src"
    (source / "LICENSES").mkdir(parents=True)
    (source / "LICENSES" / "LGPL-3.0-only.txt").write_text("LGPL\n")
    (source / "LICENSES" / "GPL-3.0-only.txt").write_text("GPL\n")
    return source


def test_import_lib_name_uses_qt6_prefix():
    assert import_lib_name("PrintSupport") == "Qt6PrintSupport.lib"


def test_collect_libs_reports_missing_optional_modules(tmp_path):
    prefix = make_prefix(tmp_path, ["Core", "Gui", "Widgets", "PrintSupport", "OpenGL"])
    found, missing_optional = collect_libs(prefix / "lib", RELEASE)
    assert {p.name for p in found} == {
        "Qt6Core.lib",
        "Qt6Gui.lib",
        "Qt6Widgets.lib",
        "Qt6PrintSupport.lib",
        "Qt6OpenGL.lib",
    }
    assert sorted(missing_optional) == ["DBus", "Network"]


def test_collect_libs_rejects_a_missing_required_module(tmp_path):
    prefix = make_prefix(tmp_path, ["Core", "Gui", "Widgets"])
    with pytest.raises(MissingModuleError, match="PrintSupport"):
        collect_libs(prefix / "lib", RELEASE)


def test_build_info_records_provenance():
    info = build_info(RELEASE, ["cmake", "-DQT_NAMESPACE=QT"], "14.44.35207", "abc1234")
    assert info["qt_version"] == "6.8.2"
    assert info["qt_source_sha256"] == "0" * 64
    assert info["ida_version"] == "9.4.0"
    assert info["msvc_toolset"] == "14.44.35207"
    assert info["recipe_git_sha"] == "abc1234"
    assert "-DQT_NAMESPACE=QT" in info["configure_command"]
    assert "QT_NAMESPACE" in info["deviations"]
    assert info["contains_dlls"] is False


def test_package_produces_expected_layout_without_dlls(tmp_path):
    prefix = make_prefix(tmp_path, ["Core", "Gui", "Widgets", "PrintSupport"])
    source = make_source(tmp_path)
    out = tmp_path / "artifacts"

    archive = package(
        prefix,
        source,
        RELEASE,
        out,
        configure_command=["cmake", "-DQT_NAMESPACE=QT"],
        toolset="14.44.35207",
        recipe_sha="abc1234",
    )

    assert archive.name == "ida-9.4.0-qt-6.8.2-win64.zip"
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        root = "ida-9.4.0-qt-6.8.2-win64"
        assert f"{root}/lib/Qt6PrintSupport.lib" in names
        assert f"{root}/include/QtCore/qstring.h" in names
        assert f"{root}/LICENSES/LGPL-3.0-only.txt" in names
        assert f"{root}/BUILDINFO.json" in names
        # The artifact ships link-time inputs only.
        assert not [n for n in names if n.lower().endswith(".dll")]
        info = json.loads(bundle.read(f"{root}/BUILDINFO.json"))
        assert info["qt_version"] == "6.8.2"


def test_write_checksums_emits_sha256sums_format(tmp_path):
    one = tmp_path / "a.zip"
    one.write_bytes(b"a")
    sums = write_checksums([one], tmp_path / "SHA256SUMS")
    line = sums.read_text().strip()
    digest, name = line.split()
    assert len(digest) == 64
    assert name == "a.zip"


def test_main_records_the_real_configure_line(tmp_path, capsys):
    # BUILDINFO must show the recipe that actually built these libraries, so
    # main() reconstructs it rather than trusting a hand-passed string.
    import json
    import zipfile

    from tools.package import main

    prefix = make_prefix(tmp_path, ["Core", "Gui", "Widgets", "PrintSupport"])
    source = make_source(tmp_path)
    out = tmp_path / "artifacts"

    exit_code = main(
        [
            "--ida-version", "9.4.0",
            "--prefix", str(prefix),
            "--source", str(source),
            "--out", str(out),
        ]
    )
    assert exit_code == 0

    archive = out / "ida-9.4.0-qt-6.8.2-win64.zip"
    with zipfile.ZipFile(archive) as bundle:
        info = json.loads(bundle.read("ida-9.4.0-qt-6.8.2-win64/BUILDINFO.json"))

    assert "-DQT_NAMESPACE=QT" in info["configure_command"]
    assert "-DQT_BUILD_TESTS=OFF" in info["configure_command"]
    assert (out / "SHA256SUMS").is_file()


def test_build_info_records_the_qt_patches():
    # Consumers must be able to see that this is not a stock Qt, and why.
    info = build_info(RELEASE, ["cmake"], "14.44.35207", "abc1234")
    names = {p["name"] for p in info["qt_patches"]}
    assert names == {
        "export-qt_tlw_for_window",
        "declare-QAbstractItemView-openEditor",
        "define-QAbstractItemView-openEditor",
    }
    for patch in info["qt_patches"]:
        assert "hex-rays.com" in patch["source"]
