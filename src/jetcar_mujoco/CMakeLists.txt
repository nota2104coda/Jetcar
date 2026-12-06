cmake_minimum_required(VERSION 3.16)
project(jetcar_mujoco)

set(CMAKE_CXX_STANDARD 17)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(rosgraph_msgs REQUIRED)
find_package(yaml_cpp_vendor REQUIRED)

# MuJoCo comes from the pip package in the sim venv (scripts/setup-mujoco-venv.sh), so the Python
# model builder and this C++ node always use the same MuJoCo version.
if(DEFINED ENV{JETCAR_MUJOCO_VENV})
  set(MUJOCO_VENV "$ENV{JETCAR_MUJOCO_VENV}")
else()
  set(MUJOCO_VENV "$ENV{HOME}/.venvs/jetcar-mujoco")
endif()
file(GLOB MUJOCO_PKG_DIR "${MUJOCO_VENV}/lib/python3*/site-packages/mujoco")
find_path(MUJOCO_INCLUDE_DIR mujoco/mujoco.h PATHS ${MUJOCO_PKG_DIR}/include NO_DEFAULT_PATH)
file(GLOB MUJOCO_LIBRARY "${MUJOCO_PKG_DIR}/libmujoco.so.*")
if(NOT MUJOCO_INCLUDE_DIR OR NOT MUJOCO_LIBRARY)
  message(FATAL_ERROR "MuJoCo not found in ${MUJOCO_VENV}. Run scripts/setup-mujoco-venv.sh "
                      "(or set JETCAR_MUJOCO_VENV to the venv path).")
endif()
list(GET MUJOCO_LIBRARY 0 MUJOCO_LIBRARY)
message(STATUS "MuJoCo: ${MUJOCO_LIBRARY}")
add_library(mujoco::mujoco SHARED IMPORTED)
set_target_properties(mujoco::mujoco PROPERTIES
  IMPORTED_LOCATION "${MUJOCO_LIBRARY}"
  INTERFACE_INCLUDE_DIRECTORIES "${MUJOCO_INCLUDE_DIR}")

add_executable(mujoco_sim_node src/sim_node.cpp)
target_link_libraries(mujoco_sim_node mujoco::mujoco rclcpp::rclcpp)
# Find libmujoco at run time without LD_LIBRARY_PATH
set_target_properties(mujoco_sim_node PROPERTIES INSTALL_RPATH "${MUJOCO_PKG_DIR}" BUILD_RPATH "${MUJOCO_PKG_DIR}")

install(TARGETS mujoco_sim_node DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})
ament_python_install_package(${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_gtest(test_mujoco_link test/test_mujoco_link.cpp)
  target_link_libraries(test_mujoco_link mujoco::mujoco)
  set_target_properties(test_mujoco_link PROPERTIES BUILD_RPATH "${MUJOCO_PKG_DIR}")
  # Python tests run with the sim venv's interpreter, which has mujoco
  ament_add_pytest_test(test_python test PYTHON_EXECUTABLE "${MUJOCO_VENV}/bin/python" TIMEOUT 300)
endif()

ament_package()
