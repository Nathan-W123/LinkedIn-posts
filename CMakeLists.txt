cmake_minimum_required(VERSION 3.16)
project(apollo13_return CXX)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_CXX_FLAGS_RELEASE "-O3")
# No -ffast-math or fused multiply-add: results should repeat on other machines.
add_compile_options(-Wall -Wextra -ffp-contract=off)
add_compile_definitions(_USE_MATH_DEFINES _DEFAULT_SOURCE)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

find_package(Threads REQUIRED)

add_library(physics STATIC
  src/ephemeris.cpp src/gravity.cpp src/geodesy.cpp src/dop853.cpp src/events.cpp src/coast.cpp)
target_include_directories(physics PUBLIC src)

add_library(apollo13 SHARED src/c_api.cpp)
target_link_libraries(apollo13 PRIVATE physics)

add_executable(apollo13_dispersion src/dispersion_main.cpp src/config.cpp src/burn_errors.cpp)
target_link_libraries(apollo13_dispersion PRIVATE physics Threads::Threads)
