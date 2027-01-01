cmake_minimum_required(VERSION 3.20)
project(dl2_player_shader_runtime LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

option(DL2_BUILD_RUNTIME_STUB "Build the future native runtime stub" OFF)

if(DL2_BUILD_RUNTIME_STUB)
  add_library(dl2_player_shader_runtime SHARED src/runtime_stub.cpp)
  target_compile_definitions(dl2_player_shader_runtime PRIVATE DL2_RUNTIME_STUB=1)
  set_target_properties(dl2_player_shader_runtime PROPERTIES
    OUTPUT_NAME "dl2_player_shader_runtime_stub"
    WINDOWS_EXPORT_ALL_SYMBOLS OFF
  )
endif()

# The current milestone is intentionally offline-only. No DLL is built by default.
