import pathlib

from tools.build_qt import DEVIATIONS, build_commands, configure_args
from tools.matrix import Release

RELEASE = Release(
    ida_version="9.4.0",
    sdk_tag="v9.4.0-release",
    qt_version="6.8.2",
    qt_sha256="0" * 64,
    vs_version="2022",
    golden_libs_ref="v9.3.1-sdk.1",
    strict_abi=False,
    modules_required=["Core", "Gui", "Widgets", "PrintSupport"],
    modules_optional=["OpenGL", "OpenGLWidgets", "Network", "Xml", "DBus"],
)

SOURCE = pathlib.Path("/work/qtbase-everywhere-src-6.8.2")
BUILD = pathlib.Path("/work/build")
PREFIX = pathlib.Path("/work/prefix")


def args():
    return configure_args(RELEASE, SOURCE, BUILD, PREFIX)


def test_namespace_is_always_set():
    # IDA's linkage contract. Without this the import libraries are useless.
    assert "-DQT_NAMESPACE=QT" in args()


def test_uses_ninja_and_release_configuration():
    assert "-GNinja" in args()
    assert "-DCMAKE_BUILD_TYPE=Release" in args()


def test_installs_to_the_requested_prefix():
    assert f"-DCMAKE_INSTALL_PREFIX={PREFIX}" in args()


def test_builds_shared_libraries():
    # Import libraries only exist for a shared build.
    assert "-DBUILD_SHARED_LIBS=ON" in args()


def test_skips_tests_and_examples():
    assert "-DQT_BUILD_TESTS=OFF" in args()
    assert "-DQT_BUILD_EXAMPLES=OFF" in args()


def test_does_not_pass_submodule_selection():
    # QT_BUILD_SUBMODULES only applies to a qt-everywhere superbuild. We build
    # qtbase directly, so passing it would be meaningless.
    assert not any("QT_BUILD_SUBMODULES" in arg for arg in args())


def test_does_not_disable_printsupport():
    # x64_win_qt shipped Qt6PrintSupport.lib; disabling the feature makes a
    # drop-in replacement impossible.
    assert not any("printsupport=OFF" in arg.lower() for arg in args())


def test_does_not_disable_any_feature():
    # Baseline is Qt's defaults plus the namespace. Speculatively disabling
    # features risks ABI drift against the Qt that IDA actually links.
    assert not any(
        arg.lower().endswith("=off") and "feature" in arg.lower() for arg in args()
    )


def test_source_directory_is_passed_last():
    assert args()[-1] == str(SOURCE)


def test_build_commands_build_then_install():
    commands = build_commands(BUILD, jobs=4)
    assert commands[0][:3] == ["cmake", "--build", str(BUILD)]
    assert "--parallel" in commands[0]
    assert "4" in commands[0]
    assert commands[1][:3] == ["cmake", "--install", str(BUILD)]


def test_deviations_are_documented():
    # Every departure from stock Qt defaults must carry a reason that ends up
    # in BUILDINFO.json.
    assert "QT_NAMESPACE" in DEVIATIONS
    assert DEVIATIONS["QT_NAMESPACE"]
