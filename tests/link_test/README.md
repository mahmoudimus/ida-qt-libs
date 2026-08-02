# Link test

Compiles and links a translation unit against an extracted ida-qt-libs release,
pulling a real out-of-line symbol from each required module. A successful link
proves the import libraries are usable; the ABI report separately proves they
match what Hex-Rays shipped.

| Module | Symbol referenced |
|---|---|
| `Qt6Core` | `QString` machinery, `qVersion()` |
| `Qt6Gui` | `QColor::name()` |
| `Qt6Widgets` | `QWidget::staticMetaObject` |
| `Qt6PrintSupport` | `QPrinterInfo::availablePrinterNames()` |

Including a header or taking `sizeof()` of a pointer creates no link
dependency, so the fixture deliberately calls into each library instead.

## The namespace, on the consumer side

`QT_BEGIN_NAMESPACE` only opens `namespace QT` *inside* Qt's own headers.
Consumer code sits outside it, so unqualified `QString` does not resolve on its
own. Qt defines `QT_USE_NAMESPACE` as `using namespace ::QT;` for a plain
namespace build and as nothing at all for an inline one
(`-DQT_INLINE_NAMESPACE`), which makes it the portable spelling whichever way
the headers were configured. The fixture uses it, and plugins should too.

Whether the namespace is inline has no effect on the ABI — an inline namespace
mangles identically — so it cannot be detected from IDA's shipped binaries.

## /Zc:__cplusplus

MSVC reports `__cplusplus` as `199711L` regardless of `-std:c++17` unless
`/Zc:__cplusplus` is passed, and Qt's `qcompilerdetection.h` hard-errors on it.
The fixture sets it for MSVC; consumers must too.

```cmd
cmake -S . -B build -G Ninja -DIDA_QT=C:\path\to\ida-9.4.0-qt-6.8.2-win64
cmake --build build
```

A stock (non-namespaced) Qt fails this test with unresolved externals, which is
the intended behaviour.
