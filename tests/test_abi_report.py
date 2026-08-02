from tools.abi_report import diff_symbols, parse_symbols, render_report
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
    modules_optional=[],
)

# Modelled on real llvm-nm output for a COFF import archive: section symbols
# and @comp.id entries appear alongside the Qt symbols we care about.
NM_OUTPUT = """
Qt6Core.dll:
c0000040 i .idata$2
c0000040 ? .idata$4
010187fa a @comp.id
00000000 T ?noDebug@QMessageLogger@QT@@QEBAXPEBDZZ
00000000 T ?Forever@QDeadlineTimer@QT@@2W4F
00000000 I __imp_?NullCode@QDataStream@QT@@0IB
"""


def test_parse_symbols_keeps_only_qt_namespaced_entries():
    assert parse_symbols(NM_OUTPUT) == {
        "?noDebug@QMessageLogger@QT@@QEBAXPEBDZZ",
        "?Forever@QDeadlineTimer@QT@@2W4F",
        "?NullCode@QDataStream@QT@@0IB",
    }


def test_parse_symbols_strips_imp_prefix_so_thunks_are_not_duplicates():
    symbols = parse_symbols(NM_OUTPUT)
    assert not any(s.startswith("__imp_") for s in symbols)


def test_parse_symbols_ignores_section_and_compiler_entries():
    symbols = parse_symbols(NM_OUTPUT)
    assert not any(".idata" in s or "comp.id" in s for s in symbols)


def test_diff_reports_missing_and_added_separately():
    built = {"?a@QT@@", "?new@QT@@"}
    golden = {"?a@QT@@", "?gone@QT@@"}
    result = diff_symbols(built, golden)
    assert result["missing"] == ["?gone@QT@@"]
    assert result["added"] == ["?new@QT@@"]
    assert result["common"] == 1


def test_report_calls_out_missing_symbols_as_regressions():
    results = {"Qt6Core.lib": diff_symbols({"?a@QT@@"}, {"?a@QT@@", "?gone@QT@@"})}
    report = render_report(results, RELEASE)
    assert "REGRESSION" in report
    assert "?gone@QT@@" in report
    assert "advisory" in report.lower()


def test_report_is_clean_when_nothing_is_missing():
    results = {"Qt6Core.lib": diff_symbols({"?a@QT@@", "?new@QT@@"}, {"?a@QT@@"})}
    report = render_report(results, RELEASE)
    assert "REGRESSION" not in report
    assert "no missing symbols" in report.lower()
