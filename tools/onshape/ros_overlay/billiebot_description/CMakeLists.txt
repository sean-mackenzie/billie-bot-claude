cmake_minimum_required(VERSION 3.8)
project(billiebot_description)

find_package(ament_cmake REQUIRED)

# config/ holds geometry.yaml, the approved operational geometry read by the xacro.
install(DIRECTORY urdf launch rviz meshes config
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
