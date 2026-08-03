# Changelog

All notable user-visible changes are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Prebuilt Qt 6.8.2 import libraries and headers for IDA 9.3 and 9.4**, built
  with `QT_NAMESPACE=QT` for Windows x64, replacing the `x64_win_qt` directory
  that IDA SDK 9.4 stopped shipping.
- **Verifiable artifacts.** Every release carries `SHA256SUMS`, a
  `BUILDINFO.json` recording the Qt source URL and checksum, MSVC toolset,
  exact configure command, and applied patches, and an ABI report diffing the
  built symbols against the last import libraries Hex-Rays shipped. The build
  reproduces them exactly — 26,703 of 26,703 symbols, none missing or added —
  so the check is a hard release gate rather than advisory.
- **`tools/fetch_ida_qt.py`** downloads and checksum-verifies a pinned release,
  so a fresh CI runner needs no local Qt build.
- **Automated upstream tracking.** A daily job opens an issue when
  `HexRaysSA/ida-sdk` publishes a release `matrix.yaml` does not cover.

- **Hex-Rays' two Qt patches are reapplied**, taken from their published LGPL
  source archive for IDA 8.4 and re-anchored onto Qt 6.8.2. `qt_tlw_for_window`
  gains its export macro, and `QAbstractItemView::openEditor` is restored as
  the class's final public virtual. Without the latter, `QTreeView::drawRow`,
  `QTreeView::drawBranches`, `QColumnView::createColumn` and four `QHeaderView`
  methods sit one vtable slot below where IDA's runtime dispatches them.

### Known issues

- **Behavioural Hex-Rays patches, if any, are not reproduced.** The ABI report
  compares exported symbols, so a change to the body of an existing function is
  invisible to it. Hex-Rays has committed to publishing a Qt 6.8 source archive
  but had not done so at the time of writing.

[Unreleased]: https://github.com/mahmoudimus/ida-qt-libs/compare/HEAD
