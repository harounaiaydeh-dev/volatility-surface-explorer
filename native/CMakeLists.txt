cmake_minimum_required(VERSION 3.15...3.31)
project(vol_native LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(pybind11 CONFIG REQUIRED)

pybind11_add_module(vol_native src/binomial_tree.cpp src/bindings.cpp)
if(MSVC)
  target_compile_options(vol_native PRIVATE /W4)
else()
  target_compile_options(vol_native PRIVATE -Wall -Wextra -Wpedantic)
endif()

install(TARGETS vol_native LIBRARY DESTINATION .)
