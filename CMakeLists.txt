cmake_minimum_required(VERSION 3.20)
project(streamguard VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(streamguard_c SHARED
    cpp/src/streamguard_c.cpp
)
target_include_directories(streamguard_c PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/cpp/include>
)
if(MSVC)
    target_compile_options(streamguard_c PRIVATE /W4 /WX)
else()
    target_compile_options(streamguard_c PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
set_target_properties(streamguard_c PROPERTIES
    OUTPUT_NAME "streamguard"
    CXX_VISIBILITY_PRESET hidden
)
