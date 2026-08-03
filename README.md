# ida-qt-libs

[![tests](https://github.com/mahmoudimus/ida-qt-libs/actions/workflows/tests.yml/badge.svg)](https://github.com/mahmoudimus/ida-qt-libs/actions/workflows/tests.yml)

Prebuilt, namespaced Qt6 import libraries and headers for IDA Pro plugin
authors. A drop-in replacement for the `lib/x64_win_qt` directory that IDA SDK
9.4 stopped shipping.

## Table of contents

- [Why this exists](#why-this-exists)
- [Do you actually need this?](#do-you-actually-need-this)
- [Quick start](#quick-start)
- [Using it from CMake](#using-it-from-cmake)
- [Using it from setup.py](#using-it-from-setuppy)
- [Required MSVC flags](#required-msvc-flags)
- [The namespace, on the consumer side](#the-namespace-on-the-consumer-side)
- [What is in a release](#what-is-in-a-release)
- [Verifying an artifact](#verifying-an-artifact)
- [IDA's Qt is patched, and so is this one](#idas-qt-is-patched-and-so-is-this-one)
- [Supported releases](#supported-releases)
- [Adding a new IDA release](#adding-a-new-ida-release)
- [How these are built](#how-these-are-built)
- [Licensing](#licensing)
- [Acknowledgements](#acknowledgements)

## Why this exists

IDA builds Qt with `-DQT_NAMESPACE=QT`, so every Qt symbol lives in
`namespace QT`. A stock, vcpkg, or aqt Qt6 will not link against it — the
mangled names do not match. IDA's own `ida` executable carries 2,667 undefined
`QT`-namespaced Qt imports and zero un-namespaced ones.

Through IDA SDK 9.3, Hex-Rays shipped matching import libraries in
`src/lib/x64_win_qt`:

| SDK tag | `x64_win_qt` |
|---|---|
| `v9.2` | present |
| `v9.3` | present |
| `v9.3.1-sdk.1` | present |
| `v9.4.0-release` | **absent** |

Since 9.4 you have to build Qt yourself, which takes 1-2 hours per machine.
This repo does that in CI and publishes the result.

## Do you actually need this?

Probably not. Check before wiring it in — the `x64_win_qt` line travels between
IDA plugin projects as boilerplate, and an unused `library_dirs` entry stays
silently harmless right up until SDK 9.4 deletes the directory.

**You do need it** if you are building a **native C++ plugin whose code calls
Qt APIs** — custom widgets, `Q_OBJECT` classes, anything touching `QWidget`,
`QString`, or the SDK's `__QT__` interop declarations. Hex-Rays' own `qwindow`
and `qproject` samples are this shape. On Windows those calls cannot link
without import libraries, and since SDK 9.4 there are none to link against.

**You do not need it** if:

- **You are writing Python.** Use PySide6 or PyQt. Hex-Rays say so themselves in
  `qwindow.cpp`: *"we discourage … using Qt widgets from C++ … Please consider
  using PyQt to create Qt widgets, it is more robust and does not suffer from
  these problems."*
- **Your C++ never references a Qt symbol.** Casting `TWidget*` to `QWidget*`
  costs nothing; *calling methods* on the result is what needs Qt.
- **You are on Linux or macOS.** ELF and Mach-O resolve undefined symbols
  against the host process at load time, so no import libraries exist or are
  needed. This project is Windows-only for that reason, not by neglect.

Two real examples, both of which turned out **not** to need it:

| Project | Declared | Referenced a Qt symbol? |
|---|---|---|
| [d810-ng](https://github.com/w00tzenheimer/d810-ng) | linked `Qt6Core/Gui/Widgets` | no — removing them links clean, and the `.pyd` import tables are unchanged |
| [ida-sigmaker](https://github.com/mahmoudimus/ida-sigmaker) | added the search path, linked nothing | no |

The cheap test: drop Qt from your link line and rebuild. If it links, you never
needed it.

## Quick start

Download and verify a release:

```bash
python -m tools.fetch_ida_qt --tag ida-9.4.0-qt-6.8.2-win64 --dest ./ida-qt
```

Or by hand:

```bash
TAG=ida-9.4.0-qt-6.8.2-win64
curl -LO "https://github.com/mahmoudimus/ida-qt-libs/releases/download/$TAG/$TAG.zip"
curl -LO "https://github.com/mahmoudimus/ida-qt-libs/releases/download/$TAG/SHA256SUMS"
sha256sum --check --ignore-missing SHA256SUMS
unzip "$TAG.zip"
```

## Using it from CMake

This is the primary case: native C++ plugins are the ones that genuinely need
import libraries.

```cmake
set(IDA_QT "$ENV{IDA_QT}")

target_include_directories(my_plugin PRIVATE "${IDA_QT}/include")
target_link_directories(my_plugin PRIVATE "${IDA_QT}/lib")
target_compile_definitions(my_plugin PRIVATE QT_NAMESPACE=QT)
target_link_libraries(my_plugin PRIVATE Qt6Core Qt6Gui Qt6Widgets Qt6PrintSupport)

# Required on MSVC - see below.
if(MSVC)
    target_compile_options(my_plugin PRIVATE /Zc:__cplusplus /permissive-)
endif()
```

### Limitation: `find_package(Qt6)` does not work

Releases ship `include/` and `lib/` only. They do **not** contain Qt's CMake
package files (`lib/cmake/Qt6*`) or the host tools (`moc`, `rcc`, `uic`), so
`find_package(Qt6 ...)` will not locate them. Use the explicit paths above.

This matters if you build through the IDA SDK's own CMake. `idasdkConfig.cmake`
does:

```cmake
find_package(Qt6 QUIET COMPONENTS Core Gui Widgets)
```

and **silently skips the target** when it fails — so an `ida_add_plugin(TYPE QT ...)`
target will report `Qt6 ... not found; target skipped` rather than erroring.
If a Qt plugin quietly fails to build, this is why.

Supporting `find_package` properly would mean shipping Qt's CMake config plus
`moc`/`rcc`/`uic` for `AUTOMOC`, and those tools link `Qt6Core.dll` — which
would reintroduce the DLL redistribution this project deliberately avoids. It
is not done yet, and the tradeoff is open. If you need it, please
[open an issue](https://github.com/mahmoudimus/ida-qt-libs/issues) saying
whether your plugin uses `Q_OBJECT`, since that decides whether `AUTOMOC` is
required.

## Using it from setup.py

Uncommon — see [Do you actually need this?](#do-you-actually-need-this). A
Python extension needs Qt import libraries only when its own C++ calls Qt: for
instance bridging a PySide6 widget into C++ via `shiboken6.getCppPointer`, or
using the SDK's `__QT__` interop declarations. If the extension exists for
speed, it almost certainly touches no Qt at all.

Replace a hardcoded SDK path:

```python
# Before: relies on lib/x64_win_qt, which SDK 9.4 no longer ships.
library_dirs.append(IDA_SDK / "lib" / "x64_win_qt")
```

with an extracted release:

```python
import os
import pathlib

# Point IDA_QT at an extracted ida-qt-libs release.
IDA_QT = pathlib.Path(os.environ["IDA_QT"])

include_dirs.append(IDA_QT / "include")
library_dirs.append(IDA_QT / "lib")

# Qt's headers read QT_NAMESPACE to decide which namespace to open.
define_macros.append(("QT_NAMESPACE", "QT"))

# Required on MSVC - Qt 6 headers do not compile without conformance mode.
extra_compile_args += ["/Zc:__cplusplus", "/permissive-"]
```

On Windows that leaves `extra_compile_args` looking like
`["/TP", "/EHa", "/Zc:__cplusplus", "/permissive-"]`. See
[Required MSVC flags](#required-msvc-flags) for why both are mandatory.

A complete, buildable version — `setup.py` plus a small extension that really
does call Qt — is in [`examples/qt-extension`](./examples/qt-extension).

## Required MSVC flags

Qt 6 headers need MSVC in conformance mode. Two flags are mandatory, and
without them the build fails **inside Qt's own headers**, which makes the cause
easy to misread:

| Flag | Without it |
|---|---|
| `/Zc:__cplusplus` | `C1189: Qt requires a C++17 compiler, and a suitable value for __cplusplus` |
| `/permissive-` | `C2666` on `comparesEqual` / `compareThreeWay` in `qbytearray.h` and `qlatin1stringview.h`, and `C2139` on the forward-declared `QString` in `qanystringview.h` |

MSVC reports `__cplusplus` as `199711L` no matter which `-std:c++NN` you pass
unless `/Zc:__cplusplus` is given. And outside conformance mode, argument-
dependent lookup finds Qt's comparison helpers ambiguously while delayed
template parsing trips over an incomplete `QString`.

Neither is specific to these libraries — both apply to any MSVC build against
Qt 6 headers — but they are the first two things you will hit.

IDA SDK 9.4's own `idasdkConfig.cmake` additionally applies
`/EHsc /Zc:wchar_t /Zc:inline /utf-8` to plugin targets, and `/GR` to Qt ones.
The link fixture in [`tests/link_test`](./tests/link_test) uses the full set and
is the reference for a known-good configuration.

## The namespace, on the consumer side

Defining `QT_NAMESPACE=QT` is necessary but not sufficient. `QT_BEGIN_NAMESPACE`
only opens `namespace QT` *inside* Qt's own headers; your code sits outside it,
so unqualified `QString` does not resolve on its own.

Use Qt's own macro once, after the includes:

```cpp
#include <QtCore/QString>
#include <QtWidgets/QWidget>

QT_USE_NAMESPACE   // `using namespace ::QT;`, or nothing for an inline build

QString hello = QStringLiteral("hi");
```

`QT_USE_NAMESPACE` is the portable spelling: Qt expands it to
`using namespace ::QT;` for a plain namespace build and to nothing at all for an
inline one (`-DQT_INLINE_NAMESPACE`). Alternatively, qualify explicitly with
`QT::QString` or `QT_PREPEND_NAMESPACE(QString)`.

Whether the namespace is inline has no effect on the ABI — an inline namespace
mangles identically — so it cannot be detected from IDA's shipped binaries.

## What is in a release

```
ida-9.4.0-qt-6.8.2-win64/
├── lib/            # Qt6Core.lib, Qt6Gui.lib, Qt6Widgets.lib, Qt6PrintSupport.lib, ...
├── include/        # QtCore/, QtGui/, QtWidgets/, ...
├── LICENSES/       # Qt's own license texts, copied from the source tree
└── BUILDINFO.json  # Qt version, source checksum, toolset, configure command
```

**No DLLs.** Plugins load into IDA's process and resolve Qt from IDA's own
installation at runtime. Shipping DLLs would add no capability while risking
users shadowing IDA's binaries with a subtly different build — and the original
`x64_win_qt` shipped import libraries only, too.

`Core`, `Gui`, `Widgets`, and `PrintSupport` are guaranteed: packaging fails if
any is missing, because without them the artifact is not a drop-in replacement.
`OpenGL`, `OpenGLWidgets`, `Network`, `Xml`, and `DBus` are included when the
build produces them.

## Verifying an artifact

Every release includes `SHA256SUMS` and an `abi-report.md` diffing the built
symbols against the last import libraries Hex-Rays shipped
(`HexRaysSA/ida-sdk@v9.3.1-sdk.1`).

The current build reproduces them **exactly — 26,703 of 26,703 symbols, none
missing and none added**:

| Library | Symbols | Missing | Added |
|---|---:|---:|---:|
| `Qt6Core.lib` | 7,955 | 0 | 0 |
| `Qt6Gui.lib` | 9,827 | 0 | 0 |
| `Qt6Widgets.lib` | 8,450 | 0 | 0 |
| `Qt6PrintSupport.lib` | 471 | 0 | 0 |

Because parity is exact, the check is a **hard release gate**
(`strict_abi: true`): a missing symbol fails the build rather than being
reported as advisory.

## IDA's Qt is patched, and so is this one

IDA does not link a stock Qt. Two Hex-Rays modifications are visible in the
import libraries they shipped through SDK 9.3, and the identical mangled
symbols appear in IDA 9.1's Qt **5.15.2** libraries, so both predate the Qt 5 to
Qt 6 migration:

| Symbol | Stock Qt | IDA's Qt |
|---|---|---|
| `qt_tlw_for_window(QWindow *)` | defined in `qapplication.cpp` with no export macro and no header declaration | exported from `Qt6Widgets` |
| `QAbstractItemView::openEditor(const QModelIndex &, QEvent *)` | only `bool QAbstractItemViewPrivate::openEditor(...)`, non-virtual, private class | **public virtual**, returns `void`, public class |

This build reapplies both, taken from Hex-Rays' own published LGPL source
archive for IDA 8.4 and re-anchored onto Qt 6.8.2 (their surrounding code is
unchanged in all three places). See [`tools/patches.py`](./tools/patches.py);
every release records them in `BUILDINFO.json`.

**`openEditor` must stay last in the class.** Measured against IDA 9.4's shipped
`QtWidgets`, it occupies vtable slot 96 of 97 — the final slot. Omitting it
shifts every virtual that derived classes declare afterwards by one:

| Class | Slots | Virtuals after `openEditor` |
|---|---:|---|
| `QAbstractItemView`, `QListView`, `QTableView` | 97 | — |
| `QTreeView` | 99 | `drawRow`, `drawBranches` |
| `QColumnView` | 98 | `createColumn` |
| `QHeaderView` | 101 | `paintSection`, `sectionSizeFromContents`, `initStyleOptionForIndex`, `initStyleOption` |

Without the patch, a plugin overriding any of those seven methods dispatches to
the wrong function. With it, the vtables match.

**What this does not prove.** The symbol diff only detects patches that change
the exported symbol set; a Hex-Rays change to the body of an existing function
is invisible to it. Hex-Rays has
[committed](https://community.hex-rays.com/t/ida-pro-9-1-and-qt-any-updates/212)
to publishing a Qt 6.8 source archive but had not done so at the time of
writing. When they do, these patches should be replaced with theirs verbatim.

## Supported releases

| IDA | Qt | Tag |
|---|---|---|
| 9.3 | 6.8.2 | `ida-9.3-qt-6.8.2-win64` |
| 9.4.0 | 6.8.2 | `ida-9.4.0-qt-6.8.2-win64` |

Windows x64 only. On Linux and macOS, plugins link against IDA's own bundled Qt
directly.

## Adding a new IDA release

Add one entry to [`matrix.yaml`](./matrix.yaml). Read the Qt version off the
**shipped IDA binary**, never from the SDK docs — SDK 9.3's README claims Qt
6.5.3 while its own shipped artifacts are 6.8.x.

```bash
# macOS: which Qt does this IDA actually ship?
plutil -p "/Applications/IDA Professional 9.4.app/Contents/Frameworks/QtCore.framework/Resources/Info.plist" \
  | grep CFBundleVersion

# Is the namespace still QT? Expect many hits, then zero.
IDA="/Applications/IDA Professional 9.4.app/Contents/MacOS/ida"
nm -u "$IDA" | grep -cE '_ZN2QT|_ZNK2QT'
nm -u "$IDA" | grep -cE '_ZN7QString|_ZN7QWidget'
```

A scheduled job opens an issue when `HexRaysSA/ida-sdk` publishes a release the
matrix does not cover, so new IDA versions do not sit unnoticed.

## How these are built

`qtbase` is fetched from `download.qt.io` at a pinned checksum and configured
with Qt's own defaults plus the namespace:

```
cmake -GNinja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON \
      -DQT_NAMESPACE=QT -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF \
      -DCMAKE_INSTALL_PREFIX=<prefix> <source>
```

Only `qtbase` is fetched (~48 MB), not `qt-everywhere` (~994 MB); every module
shipped here lives in qtbase, including PrintSupport.

Features are **not** speculatively disabled. `printsupport` in particular stays
enabled, because `Qt6PrintSupport.lib` shipped in every historical
`x64_win_qt`. Hex-Rays' own Qt 5 build script corroborates this — it passes
`-qtnamespace QT` and `-nomake tests` and disables nothing else of consequence.

Hex-Rays' two source patches are then applied; see
[above](#idas-qt-is-patched-and-so-is-this-one).

## Licensing

Qt is licensed under the LGPLv3. Each release bundles Qt's own `LICENSES/`
directory, and `BUILDINFO.json` records the exact source URL and checksum so the
corresponding source is always identifiable. Because these artifacts contain no
Qt DLLs and consumers link against IDA's own Qt at runtime, the LGPL relinking
obligation is satisfied by construction.

This repository's own scripts and workflows are MIT licensed.

## Acknowledgements

[`allthingsida/ida-cmake`](https://github.com/allthingsida/ida-cmake) solves the
adjacent problem of building Qt for IDA plugin development inside a CMake tree.
It is an independent project under a different license; this repo shares no code
with it, and its existence corroborates the Qt version and namespace findings
documented here.
