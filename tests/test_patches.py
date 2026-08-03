import pathlib

import pytest

from tools.patches import (
    DECLARE_OPEN_EDITOR,
    DEFINE_OPEN_EDITOR,
    EXPORT_QT_TLW_FOR_WINDOW,
    PATCHES,
    PatchError,
    apply_all,
    manifest,
)

# Verbatim excerpts of Qt 6.8.2, so the anchors are exercised against the real
# surrounding code rather than a paraphrase.
HEADER_TAIL = """\
    QSize viewportSizeHint() const override;

private:
    Q_DECLARE_PRIVATE(QAbstractItemView)
    Q_DISABLE_COPY(QAbstractItemView)

    friend class ::tst_QAbstractItemView;
    friend class ::tst_QTreeView;
    friend class QTreeViewPrivate; // needed to compile with MSVC
    friend class QListModeViewBase;
    friend class QListViewPrivate;
    friend class QAbstractSlider;
};

Q_DECLARE_OPERATORS_FOR_FLAGS(QAbstractItemView::EditTriggers)
"""

CPP_EXCERPT = """\
    return true;
}

/*!
    \\internal
    Updates the data shown in the open editor widgets in the view.
*/
void QAbstractItemView::updateEditorData()
{
    Q_D(QAbstractItemView);
}
"""

QAPPLICATION_EXCERPT = """\
        }
    }
}

QWidget *qt_tlw_for_window(QWindow *wnd)
{
    while (wnd && !wnd->isTopLevel()) {
        QWindow *parent = wnd->parent();
    }
}
"""


def make_tree(tmp_path):
    root = tmp_path / "qtbase-everywhere-src-6.8.2"
    (root / "src" / "widgets" / "itemviews").mkdir(parents=True)
    (root / "src" / "widgets" / "kernel").mkdir(parents=True)
    (root / "src/widgets/itemviews/qabstractitemview.h").write_text(HEADER_TAIL)
    (root / "src/widgets/itemviews/qabstractitemview.cpp").write_text(CPP_EXCERPT)
    (root / "src/widgets/kernel/qapplication.cpp").write_text(QAPPLICATION_EXCERPT)
    return root


def test_apply_all_reports_every_patch(tmp_path):
    root = make_tree(tmp_path)
    assert apply_all(root) == [p.name for p in PATCHES]


def test_open_editor_is_declared_last_in_the_class(tmp_path):
    # The position is the ABI: it must occupy the final vtable slot.
    root = make_tree(tmp_path)
    apply_all(root)
    text = (root / "src/widgets/itemviews/qabstractitemview.h").read_text()
    decl = "virtual void openEditor(const QModelIndex &index, QEvent *event);"
    assert decl in text
    after = text.split(decl, 1)[1]
    # Nothing but the class close may follow the declaration.
    assert after.strip().startswith("};")


def test_open_editor_declaration_is_public(tmp_path):
    root = make_tree(tmp_path)
    apply_all(root)
    text = (root / "src/widgets/itemviews/qabstractitemview.h").read_text()
    before = text.split("virtual void openEditor", 1)[0]
    assert before.rstrip().endswith("public:")


def test_qt_tlw_for_window_gains_the_export_macro(tmp_path):
    root = make_tree(tmp_path)
    apply_all(root)
    text = (root / "src/widgets/kernel/qapplication.cpp").read_text()
    assert "Q_WIDGETS_EXPORT extern QWidget *qt_tlw_for_window(QWindow *wnd)" in text


def test_open_editor_definition_forwards_to_the_private_class(tmp_path):
    root = make_tree(tmp_path)
    apply_all(root)
    text = (root / "src/widgets/itemviews/qabstractitemview.cpp").read_text()
    assert "void QAbstractItemView::openEditor(const QModelIndex &index, QEvent *event)" in text
    assert "d->openEditor(index, event);" in text


def test_applying_twice_is_refused(tmp_path):
    root = make_tree(tmp_path)
    apply_all(root)
    with pytest.raises(PatchError, match="already applied"):
        apply_all(root)


def test_missing_anchor_fails_loudly(tmp_path):
    # If Qt's source moves, the build must stop rather than silently produce
    # libraries that no longer match IDA.
    root = make_tree(tmp_path)
    target = root / "src/widgets/kernel/qapplication.cpp"
    target.write_text("int main() { return 0; }\n")
    with pytest.raises(PatchError, match="matched 0 times"):
        EXPORT_QT_TLW_FOR_WINDOW.apply(root)


def test_missing_file_fails_loudly(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    with pytest.raises(PatchError, match="not found"):
        DECLARE_OPEN_EDITOR.apply(root)


def test_manifest_records_provenance_for_every_patch():
    entries = manifest()
    assert len(entries) == len(PATCHES)
    for entry in entries:
        assert entry["rationale"]
        assert "hex-rays.com" in entry["source"]


def test_patch_set_covers_both_missing_symbols():
    files = {p.relative_path for p in PATCHES}
    assert "src/widgets/kernel/qapplication.cpp" in files
    assert "src/widgets/itemviews/qabstractitemview.h" in files
    assert "src/widgets/itemviews/qabstractitemview.cpp" in files
    assert DEFINE_OPEN_EDITOR in PATCHES
