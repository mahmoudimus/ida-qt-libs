"""Guards on the flags a consumer must pass.

These cannot be caught by compiling locally (there is no Windows Qt here), and
getting either one wrong produces a confusing hard error rather than a warning,
so they are asserted directly against the fixture and the documentation.
"""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK_TEST_CMAKE = ROOT / "tests" / "link_test" / "CMakeLists.txt"
LINK_TEST_MAIN = ROOT / "tests" / "link_test" / "main.cpp"
README = ROOT / "README.md"


def test_link_fixture_passes_zc_cplusplus():
    # MSVC reports __cplusplus as 199711L without this, and Qt's
    # qcompilerdetection.h raises C1189. This failed CI run 30770634274.
    assert "/Zc:__cplusplus" in LINK_TEST_CMAKE.read_text()


def test_link_fixture_passes_permissive():
    # Without conformance mode, ADL finds Qt's comparesEqual/compareThreeWay
    # ambiguously (C2666) and an incomplete QString trips C2139. This failed
    # CI run 30771596141.
    assert "/permissive-" in LINK_TEST_CMAKE.read_text()


def test_link_fixture_defines_the_namespace():
    assert "QT_NAMESPACE=QT" in LINK_TEST_CMAKE.read_text()


def test_link_fixture_uses_qt_use_namespace():
    # QT_BEGIN_NAMESPACE only opens namespace QT inside Qt's own headers.
    assert "QT_USE_NAMESPACE" in LINK_TEST_MAIN.read_text()


def test_link_fixture_links_every_required_module():
    cmake = LINK_TEST_CMAKE.read_text()
    for module in ("Qt6Core", "Qt6Gui", "Qt6Widgets", "Qt6PrintSupport"):
        assert module in cmake


def test_readme_documents_every_consumer_requirement():
    readme = README.read_text()
    assert "/Zc:__cplusplus" in readme
    assert "/permissive-" in readme
    assert "QT_USE_NAMESPACE" in readme
