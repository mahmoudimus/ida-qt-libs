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
  `BUILDINFO.json` recording the Qt source URL and checksum, MSVC toolset, and
  exact configure command, and an ABI report diffing the built symbols against
  the last import libraries Hex-Rays shipped.
- **`tools/fetch_ida_qt.py`** downloads and checksum-verifies a pinned release,
  so a fresh CI runner needs no local Qt build.
- **Automated upstream tracking.** A daily job opens an issue when
  `HexRaysSA/ida-sdk` publishes a release `matrix.yaml` does not cover.

[Unreleased]: https://github.com/mahmoudimus/ida-qt-libs/compare/HEAD
