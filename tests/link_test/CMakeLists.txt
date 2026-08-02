cmake_minimum_required(VERSION 3.16)
project(ida_qt_link_test CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Point at an extracted ida-qt-libs artifact.
set(IDA_QT "" CACHE PATH "Extracted ida-qt-libs release directory")
if(NOT IDA_QT)
    message(FATAL_ERROR "Set -DIDA_QT=<extracted release directory>")
endif()

add_executable(link_test main.cpp)

target_include_directories(link_test PRIVATE "${IDA_QT}/include")
target_link_directories(link_test PRIVATE "${IDA_QT}/lib")

# The namespace must be declared to consumers too: Qt's headers read
# QT_NAMESPACE to decide which namespace to open.
target_compile_definitions(link_test PRIVATE QT_NAMESPACE=QT)

# Qt 6 headers need MSVC in conformance mode. Without these flags the build
# fails inside Qt's own headers, not in user code:
#
#   /Zc:__cplusplus  MSVC reports __cplusplus as 199711L regardless of
#                    -std:c++17 otherwise, and qcompilerdetection.h raises
#                    C1189 "Qt requires a C++17 compiler".
#   /permissive-     Without conformance mode, ADL finds Qt's comparesEqual and
#                    compareThreeWay overloads ambiguously (C2666 in
#                    qbytearray.h / qlatin1stringview.h), and delayed template
#                    parsing trips C2139 on the forward-declared QString in
#                    qanystringview.h.
#
# The remaining flags mirror what IDA SDK 9.4's own idasdkConfig.cmake applies
# to plugin targets.
if(MSVC)
    target_compile_options(link_test PRIVATE
        /Zc:__cplusplus
        /permissive-
        /EHsc
        /Zc:wchar_t
        /Zc:inline
        /utf-8
        /GR
    )
endif()

target_link_libraries(link_test PRIVATE
    Qt6Core
    Qt6Gui
    Qt6Widgets
    Qt6PrintSupport
)
