# Example: a Python extension that links namespaced Qt6

A complete, buildable version of the snippets in the repository README.

**Most extensions do not need this.** If yours exists for speed and never calls
a Qt API, drop Qt from your link line and it will still build — see
[Do you actually need this?](../../README.md#do-you-actually-need-this). This
example is deliberately the uncommon case: it calls `qVersion()` from `Qt6Core`
and `QColor::name()` from `Qt6Gui`, so it genuinely requires both import
libraries on Windows.

## Build

```cmd
curl -LO https://github.com/mahmoudimus/ida-qt-libs/releases/download/ida-9.4.0-qt-6.8.2-win64/ida-9.4.0-qt-6.8.2-win64.zip
tar -xf ida-9.4.0-qt-6.8.2-win64.zip

set IDA_QT=%CD%\ida-9.4.0-qt-6.8.2-win64
python setup.py build_ext --inplace
```

Use the Python that IDA itself uses, so the extension matches its ABI. From
IDA's Python console: `import sys; print(sys.executable)`.

## Run

```python
import qt_probe
qt_probe.qt_version()            # '6.8.2'
qt_probe.color_name(43, 43, 43)  # '#2b2b2b'
```

`qt_version()` works anywhere. `color_name()` constructs a `QColor`, which is
fine without a running `QGuiApplication`, but as a rule call Qt from the UI
thread when inside IDA.

## What the three required pieces are

| Piece | Why |
|---|---|
| `define_macros=[("QT_NAMESPACE", "QT")]` | IDA's Qt lives in `namespace QT`; without this the headers declare un-namespaced names IDA does not export |
| `QT_USE_NAMESPACE` in the source | `QT_BEGIN_NAMESPACE` only opens the namespace *inside* Qt's headers; your code sits outside it |
| `/Zc:__cplusplus /permissive-` | Qt 6 headers do not compile under MSVC's default non-conformant mode |

Omit any one and the failure appears **inside Qt's own headers**, which makes
the cause easy to misread. The exact diagnostics are listed in the repository
README.

## Other platforms

Windows only. On Linux and macOS a shared object may leave Qt symbols undefined
and bind them against IDA's process at load time, so no import libraries exist
or are needed — `setup.py` here degrades to a plain build on those platforms.
