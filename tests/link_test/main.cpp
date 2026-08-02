// Links against namespaced Qt import libraries the way an IDA plugin does.
//
// QT_NAMESPACE=QT makes Qt's headers declare everything inside `namespace QT`,
// so these references only resolve against a correctly namespaced build. A
// stock Qt fails to link here with unresolved externals, which is the point.
//
// Each reference below must pull a real out-of-line symbol from its module.
// Including a header or taking sizeof() of a pointer creates no link
// dependency, so those would silently prove nothing.
#include <QtCore/QString>
#include <QtCore/QtGlobal>
#include <QtGui/QColor>
#include <QtPrintSupport/QPrinterInfo>
#include <QtWidgets/QWidget>

#include <cstdio>

// QT_BEGIN_NAMESPACE only opens the namespace *inside* Qt's own headers;
// consumer code sits outside it. Qt defines QT_USE_NAMESPACE as
// `using namespace ::QT;` for a plain namespace build and as nothing at all
// for an inline one (-DQT_INLINE_NAMESPACE), so it is the portable spelling
// regardless of which the shipped headers were configured for.
QT_USE_NAMESPACE

int main()
{
    // Qt6Core: out-of-line QString machinery and qVersion().
    const QString text = QStringLiteral("ida-qt-libs");
    const QString version = QString::fromLatin1(qVersion());

    // Qt6Gui: QColor::name() is exported by QtGui.
    const QString colour = QColor(0x2b, 0x2b, 0x2b).name();

    // Qt6Widgets: staticMetaObject is an exported data symbol.
    const char *widget_class = QWidget::staticMetaObject.className();

    // Qt6PrintSupport: static function exported by QtPrintSupport.
    const int printers = QPrinterInfo::availablePrinterNames().size();

    std::printf("%s qt=%s colour=%s widget=%s printers=%d\n",
                text.toLatin1().constData(),
                version.toLatin1().constData(),
                colour.toLatin1().constData(),
                widget_class,
                printers);
    return 0;
}
