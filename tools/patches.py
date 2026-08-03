"""Hex-Rays' Qt patches, reapplied to Qt 6.8.2.

IDA does not ship a stock Qt. Two Hex-Rays modifications are visible in the
import libraries Hex-Rays shipped through IDA SDK 9.3, and the identical
mangled symbols appear in IDA 9.1's Qt 5.15.2 libraries, so both predate the
Qt 5 -> Qt 6 migration.

Provenance: the patch text below is taken from Hex-Rays' own published, LGPL
source archive for IDA 8.4,

    https://hex-rays.com/products/ida/support/freefiles/qt-5.15.2-full-IDA84.tar.bz2
    "the original 5.15.2 source + KDE patches + Hex-Rays patches"

re-anchored onto Qt 6.8.2, whose surrounding code is unchanged in these three
places. Hex-Rays has committed to publishing an equivalent archive for Qt 6.8
but had not done so at the time of writing; when they do, these patches should
be replaced with theirs verbatim.

Why it matters: `openEditor` is declared as the last member of
QAbstractItemView, which places it at the end of that class's vtable (slot 96
of 97, measured from IDA 9.4's shipped QtWidgets). Omitting it shifts every
virtual that derived classes declare afterwards - QTreeView::drawRow,
QTreeView::drawBranches, QColumnView::createColumn, and four QHeaderView
methods - by one slot, so a plugin overriding any of them would dispatch to the
wrong function.
"""

from __future__ import annotations

import dataclasses
import pathlib

SOURCE_ARCHIVE = (
    "https://hex-rays.com/products/ida/support/freefiles/"
    "qt-5.15.2-full-IDA84.tar.bz2"
)


class PatchError(Exception):
    """Raised when a patch does not apply exactly as expected."""


@dataclasses.dataclass(frozen=True)
class Patch:
    name: str
    relative_path: str
    anchor: str
    replacement: str
    rationale: str

    def apply(self, source_root: pathlib.Path) -> None:
        target = source_root / self.relative_path
        if not target.is_file():
            raise PatchError(f"{self.name}: {self.relative_path} not found")

        text = target.read_text(encoding="utf-8")

        if self.replacement in text:
            raise PatchError(f"{self.name}: already applied to {self.relative_path}")

        occurrences = text.count(self.anchor)
        if occurrences != 1:
            raise PatchError(
                f"{self.name}: anchor matched {occurrences} times in "
                f"{self.relative_path}, expected exactly 1; Qt's source has "
                "changed and the patch must be re-derived"
            )

        target.write_text(text.replace(self.anchor, self.replacement), encoding="utf-8")


# Hex-Rays exports this helper; stock Qt defines it with no export macro and
# no header declaration, so it never reaches the import library.
EXPORT_QT_TLW_FOR_WINDOW = Patch(
    name="export-qt_tlw_for_window",
    relative_path="src/widgets/kernel/qapplication.cpp",
    anchor="\nQWidget *qt_tlw_for_window(QWindow *wnd)\n{",
    replacement="\nQ_WIDGETS_EXPORT extern QWidget *qt_tlw_for_window(QWindow *wnd)\n{",
    rationale=(
        "Hex-Rays exports qt_tlw_for_window from Qt6Widgets. Stock Qt gives it "
        "no export macro, so it is absent from the import library."
    ),
)

# Declared last in the class so it occupies the final vtable slot, matching
# what Hex-Rays ships. Do not move it: the position is the ABI.
DECLARE_OPEN_EDITOR = Patch(
    name="declare-QAbstractItemView-openEditor",
    relative_path="src/widgets/itemviews/qabstractitemview.h",
    anchor="    friend class QAbstractSlider;\n};",
    replacement=(
        "    friend class QAbstractSlider;\n"
        "\n"
        "public:\n"
        "    virtual void openEditor(const QModelIndex &index, QEvent *event);\n"
        "};"
    ),
    rationale=(
        "Hex-Rays adds a public virtual openEditor as the final member of "
        "QAbstractItemView. It must stay last: it occupies vtable slot 96 of "
        "97, and moving it shifts every virtual declared by derived classes."
    ),
)

DEFINE_OPEN_EDITOR = Patch(
    name="define-QAbstractItemView-openEditor",
    relative_path="src/widgets/itemviews/qabstractitemview.cpp",
    anchor=(
        "/*!\n"
        "    \\internal\n"
        "    Updates the data shown in the open editor widgets in the view.\n"
        "*/\n"
        "void QAbstractItemView::updateEditorData()"
    ),
    replacement=(
        "void QAbstractItemView::openEditor(const QModelIndex &index, QEvent *event)\n"
        "{\n"
        "  Q_D(QAbstractItemView);\n"
        "  d->openEditor(index, event);\n"
        "}\n"
        "\n"
        "/*!\n"
        "    \\internal\n"
        "    Updates the data shown in the open editor widgets in the view.\n"
        "*/\n"
        "void QAbstractItemView::updateEditorData()"
    ),
    rationale=(
        "Forwards to the existing QAbstractItemViewPrivate::openEditor, "
        "reproduced from Hex-Rays' published IDA 8.4 archive."
    ),
)

PATCHES: tuple[Patch, ...] = (
    EXPORT_QT_TLW_FOR_WINDOW,
    DECLARE_OPEN_EDITOR,
    DEFINE_OPEN_EDITOR,
)


def apply_all(source_root: pathlib.Path) -> list[str]:
    """Apply every patch to an extracted qtbase tree; return their names."""
    applied = []
    for patch in PATCHES:
        patch.apply(source_root)
        print(f"applied patch: {patch.name} ({patch.relative_path})")
        applied.append(patch.name)
    return applied


def manifest() -> list[dict]:
    """Patch metadata for BUILDINFO.json."""
    return [
        {
            "name": p.name,
            "file": p.relative_path,
            "rationale": p.rationale,
            "source": SOURCE_ARCHIVE,
        }
        for p in PATCHES
    ]
