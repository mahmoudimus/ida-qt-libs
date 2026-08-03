"""Complete setup.py for a Python extension that links namespaced Qt6.

Build it against an extracted ida-qt-libs release:

    set IDA_QT=C:\\path\\to\\ida-9.4.0-qt-6.8.2-win64
    python setup.py build_ext --inplace

Then, from IDA's Python console:

    import qt_probe
    qt_probe.qt_version()          # '6.8.2'
    qt_probe.color_name(43, 43, 43)  # '#2b2b2b'

Only Windows needs any of this. On Linux and macOS a shared object may leave Qt
symbols undefined and bind them against the host process when IDA loads it, so
there are no import libraries to point at.
"""

from __future__ import annotations

import os
import pathlib
import platform
import sys

from setuptools import Extension, setup

WINDOWS = platform.system() == "Windows"

# Modules this extension actually calls into. Ask only for what you use: every
# entry becomes a hard link-time dependency on Windows.
QT_MODULES = ["Qt6Core", "Qt6Gui"]


def ida_qt_root() -> pathlib.Path:
    """Locate an extracted ida-qt-libs release.

    Accepts either the release root or its lib/ directory, so both of these
    work:

        set IDA_QT=C:\\qt\\ida-9.4.0-qt-6.8.2-win64
        set IDA_QT=C:\\qt\\ida-9.4.0-qt-6.8.2-win64\\lib
    """
    raw = os.environ.get("IDA_QT")
    if not raw:
        raise SystemExit(
            "Set IDA_QT to an extracted release from\n"
            "  https://github.com/mahmoudimus/ida-qt-libs/releases\n"
            "for example: set IDA_QT=C:\\qt\\ida-9.4.0-qt-6.8.2-win64"
        )

    root = pathlib.Path(raw)
    if root.name.lower() == "lib":
        root = root.parent

    missing = [m for m in QT_MODULES if not (root / "lib" / f"{m}.lib").is_file()]
    if missing:
        raise SystemExit(
            f"IDA_QT={root} is missing {', '.join(m + '.lib' for m in missing)}. "
            "Point it at an extracted ida-qt-libs release."
        )
    return root


def build_config() -> dict:
    if not WINDOWS:
        # Qt symbols resolve against IDA's process at load time; nothing to
        # link and no headers of ours to add.
        print(
            "note: non-Windows build - Qt is resolved at load time, "
            "not linked here",
            file=sys.stderr,
        )
        return {
            "include_dirs": [],
            "library_dirs": [],
            "libraries": [],
            "define_macros": [],
            "extra_compile_args": [],
        }

    root = ida_qt_root()
    return {
        "include_dirs": [str(root / "include")],
        "library_dirs": [str(root / "lib")],
        "libraries": QT_MODULES,
        # Qt's headers read QT_NAMESPACE to decide which namespace to open.
        # Without it they declare the un-namespaced names IDA does not export.
        "define_macros": [("QT_NAMESPACE", "QT")],
        # Both are mandatory for Qt 6 headers under MSVC:
        #   /Zc:__cplusplus  MSVC otherwise reports __cplusplus as 199711L
        #                    whatever /std: says, and qcompilerdetection.h
        #                    raises C1189.
        #   /permissive-     outside conformance mode ADL resolves Qt's
        #                    comparesEqual/compareThreeWay ambiguously (C2666)
        #                    and an incomplete QString trips C2139.
        "extra_compile_args": ["/EHsc", "/Zc:__cplusplus", "/permissive-"],
    }


setup(
    name="qt-probe",
    version="1.0.0",
    description="Example Python extension linking namespaced Qt6 for IDA",
    ext_modules=[Extension("qt_probe", ["qt_probe.cpp"], **build_config())],
)
