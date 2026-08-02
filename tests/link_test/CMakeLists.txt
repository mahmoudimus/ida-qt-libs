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

target_link_libraries(link_test PRIVATE
    Qt6Core
    Qt6Gui
    Qt6Widgets
    Qt6PrintSupport
)
