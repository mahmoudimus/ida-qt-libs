"""Compare built import libraries against the last ones Hex-Rays shipped.

IDA SDK 9.2 and 9.3 shipped src/lib/x64_win_qt. Those archives are the only
public ground truth for the ABI a plugin must match, so a rebuild is diffed
against them.

Missing symbols are regressions. Added symbols are expected whenever Qt grows
its API, so the two are reported separately. In v1 this report is advisory:
`strict_abi` in matrix.yaml promotes it to a hard gate.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

from tools.matrix import Release, find_release, load_matrix

# A symbol built into a namespaced Qt carries the @QT@@ MSVC namespace
# component. Filtering on it excludes section symbols, @comp.id, and other
# archive bookkeeping without needing a full COFF parser.
_NAMESPACE_MARKER = "@QT@@"


def parse_symbols(nm_output: str) -> set[str]:
    symbols: set[str] = set()
    for line in nm_output.splitlines():
        parts = line.split()
        if not parts:
            continue
        name = parts[-1]
        if _NAMESPACE_MARKER not in name:
            continue
        symbols.add(name.removeprefix("__imp_"))
    return symbols


def extract_symbols(lib: pathlib.Path, nm: str = "llvm-nm") -> set[str]:
    completed = subprocess.run(
        [nm, str(lib)], capture_output=True, text=True, check=True
    )
    return parse_symbols(completed.stdout)


def diff_symbols(built: set[str], golden: set[str]) -> dict:
    return {
        "missing": sorted(golden - built),
        "added": sorted(built - golden),
        "common": len(built & golden),
    }


def render_report(results: dict[str, dict], release: Release) -> str:
    total_missing = sum(len(r["missing"]) for r in results.values())

    lines = [
        f"# ABI report - IDA {release.ida_version} / Qt {release.qt_version}",
        "",
        f"Reference: `HexRaysSA/ida-sdk@{release.golden_libs_ref}` "
        "`src/lib/x64_win_qt`",
        "",
        "Missing symbols are regressions against the last libraries Hex-Rays "
        "shipped. Added symbols are normal when Qt grows its API.",
        "",
        "| Library | Common | Missing | Added |",
        "|---|---:|---:|---:|",
    ]
    for name in sorted(results):
        result = results[name]
        lines.append(
            f"| `{name}` | {result['common']:,} | "
            f"{len(result['missing']):,} | {len(result['added']):,} |"
        )

    lines.append("")
    if total_missing:
        lines.append(f"**REGRESSION: {total_missing:,} symbol(s) missing.**")
        lines.append("")
        for name in sorted(results):
            missing = results[name]["missing"]
            if not missing:
                continue
            lines.append(f"<details><summary>{name} ({len(missing):,})</summary>")
            lines.append("")
            for symbol in missing[:200]:
                lines.append(f"- `{symbol}`")
            if len(missing) > 200:
                lines.append(f"- ...and {len(missing) - 200:,} more")
            lines.append("")
            lines.append("</details>")
    else:
        lines.append("**Clean: no missing symbols.**")

    lines.append("")
    status = "hard gate" if release.strict_abi else "advisory"
    lines.append(
        f"This check is currently **{status}** (`strict_abi: {release.strict_abi}`)."
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ida-version", required=True)
    parser.add_argument(
        "--matrix", type=pathlib.Path, default=pathlib.Path("matrix.yaml")
    )
    parser.add_argument("--built-libs", type=pathlib.Path, required=True)
    parser.add_argument("--golden-libs", type=pathlib.Path, required=True)
    parser.add_argument(
        "--out", type=pathlib.Path, default=pathlib.Path("abi-report.md")
    )
    parser.add_argument("--nm", default=os.environ.get("LLVM_NM", "llvm-nm"))
    options = parser.parse_args(argv)

    release = find_release(load_matrix(options.matrix), options.ida_version)

    results: dict[str, dict] = {}
    for golden in sorted(options.golden_libs.glob("*.lib")):
        built = options.built_libs / golden.name
        if not built.is_file():
            print(f"warning: no built counterpart for {golden.name}", file=sys.stderr)
            continue
        results[golden.name] = diff_symbols(
            extract_symbols(built, options.nm), extract_symbols(golden, options.nm)
        )

    if not results:
        print("error: no libraries compared", file=sys.stderr)
        return 1

    report = render_report(results, release)
    options.out.write_text(report, encoding="utf-8")
    print(report)

    total_missing = sum(len(r["missing"]) for r in results.values())
    if total_missing and release.strict_abi:
        print(
            f"error: {total_missing} missing symbol(s) with strict_abi", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
