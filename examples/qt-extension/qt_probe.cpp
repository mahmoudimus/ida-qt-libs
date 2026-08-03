// A minimal Python extension that genuinely calls Qt from C++.
//
// This is the uncommon case that needs ida-qt-libs. If your extension exists
// for speed and never touches Qt, you do not need any of this - see the
// "Do you actually need this?" section of the repository README.

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <QtCore/QString>
#include <QtCore/QtGlobal>
#include <QtGui/QColor>

// QT_BEGIN_NAMESPACE only opens `namespace QT` inside Qt's own headers; this
// translation unit sits outside it. Qt expands QT_USE_NAMESPACE to
// `using namespace ::QT;` for a plain namespace build and to nothing for an
// inline one, so it is correct either way.
QT_USE_NAMESPACE

// Pulls qVersion() from Qt6Core.
static PyObject *qt_version(PyObject *, PyObject *)
{
    return PyUnicode_FromString(qVersion());
}

// Pulls QColor::name() from Qt6Gui, so the example needs more than Core.
static PyObject *color_name(PyObject *, PyObject *args)
{
    int r = 0, g = 0, b = 0;
    if (!PyArg_ParseTuple(args, "iii", &r, &g, &b))
        return nullptr;

    const QString name = QColor(r, g, b).name();
    const QByteArray utf8 = name.toUtf8();
    return PyUnicode_FromStringAndSize(utf8.constData(), utf8.size());
}

static PyMethodDef qt_probe_methods[] = {
    {"qt_version", qt_version, METH_NOARGS,
     "Return the Qt version these libraries were built from."},
    {"color_name", color_name, METH_VARARGS,
     "Format an (r, g, b) triple through QColor::name()."},
    {nullptr, nullptr, 0, nullptr},
};

static struct PyModuleDef qt_probe_module = {
    PyModuleDef_HEAD_INIT,
    "qt_probe",
    "Minimal example of a Qt-linked Python extension for IDA.",
    -1,
    qt_probe_methods,
    nullptr,
    nullptr,
    nullptr,
    nullptr,
};

PyMODINIT_FUNC PyInit_qt_probe(void)
{
    return PyModule_Create(&qt_probe_module);
}
