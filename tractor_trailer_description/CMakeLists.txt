cmake_minimum_required(VERSION 3.8)
project(tractor_trailer_description)

find_package(ament_cmake REQUIRED)

install(DIRECTORY
  urdf
  meshes
  config
  launch
  usd
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
