cmake_minimum_required(VERSION 3.8)
project(billiebot_interfaces)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(builtin_interfaces REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  # Legacy (pre-V2) definitions, kept beside the V2 ones until their last consumer is removed
  # (ICP §6.5; interface_register.yaml). Messages
  "msg/DogDetection3D.msg"
  "msg/DogState.msg"
  "msg/AudioEvent.msg"
  "msg/ThermalBlob.msg"
  "msg/MissionStatus.msg"
  # Services
  "srv/SetMode.srv"
  "srv/GetDogState.srv"
  # Actions
  "action/ApproachDog.action"
  "action/Retreat.action"
  "action/Speak.action"
  "action/DispenseTreat.action"
  "action/PatrolWaypoints.action"
  # V2 messages
  "msg/AcousticActivity.msg"
  "msg/AcousticEvent.msg"
  "msg/AuthorizationCondition.msg"
  "msg/BaseStatus.msg"
  "msg/BatteryRaw.msg"
  "msg/BudgetValue.msg"
  "msg/CapabilityReadiness.msg"
  "msg/CostmapStatus.msg"
  "msg/CycleJitter.msg"
  "msg/DataSource.msg"
  "msg/DogDetection.msg"
  "msg/DogDetectionArray.msg"
  "msg/DogEvent.msg"
  "msg/DogStateV2.msg"
  "msg/EvidenceTime.msg"
  "msg/HostStatus.msg"
  "msg/IdentityElement.msg"
  "msg/InterfaceVersion.msg"
  "msg/ItemRefusal.msg"
  "msg/LatchedFault.msg"
  "msg/LocalizationContext.msg"
  "msg/ManualCommand.msg"
  "msg/MissionOutcome.msg"
  "msg/MissionStatusV2.msg"
  "msg/MissionType.msg"
  "msg/MotionAuthorization.msg"
  "msg/MotionChainStatus.msg"
  "msg/MotionCommand.msg"
  "msg/MotionEnvelope.msg"
  "msg/MotionSource.msg"
  "msg/NavigationCommandContext.msg"
  "msg/NodeStatus.msg"
  "msg/OperatorHeartbeat.msg"
  "msg/PowerStatus.msg"
  "msg/QualificationStatus.msg"
  "msg/Readiness.msg"
  "msg/RoleVerification.msg"
  "msg/RuntimeIdentity.msg"
  "msg/SafetyStatus.msg"
  "msg/SensorNanoStatus.msg"
  "msg/SensorRecordStatus.msg"
  "msg/SourceAvailability.msg"
  "msg/StopEvidence.msg"
  "msg/ShutdownStatus.msg"
  "msg/StoreStatus.msg"
  "msg/StructuredRecord.msg"
  "msg/ThermalCandidate.msg"
  "msg/ThermalCandidateArray.msg"
  # V2 services
  "srv/ClearFault.srv"
  "srv/CloseSession.srv"
  "srv/ConfirmAreaClear.srv"
  "srv/IngestRecords.srv"
  "srv/OpenSession.srv"
  "srv/ReleaseMotion.srv"
  "srv/RequestMotion.srv"
  "srv/RequestStop.srv"
  "srv/RequestShutdown.srv"
  "srv/ShutdownStep.srv"
  # V2 actions
  "action/ExecuteMission.action"
  DEPENDENCIES
    std_msgs
    geometry_msgs
    sensor_msgs
    builtin_interfaces
)

# The V2 register (definition file -> IF-ROS identifier, legacy disposition, version history).
install(FILES interface_register.yaml DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  # E1 interface tests: register conformance, version digest, generated Python and C++ types.
  # They must run or fail; they are never skipped silently.
  find_package(ament_cmake_gtest REQUIRED)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  # The development image's pip-installed anyio registers a pytest plugin that needs a newer
  # pytest than the apt python3-pytest (6.2.5), so `python3 -m pytest` fails during plugin
  # autoload. The Python packages disable that plugin in setup.cfg; the same is done here.
  # ament_add_pytest_test() cannot pass the option to its availability probe and would skip the
  # test with only a warning, so the test is registered with ament_add_test() instead.
  execute_process(
    COMMAND "${Python3_EXECUTABLE}" -m pytest -p no:anyio --version
    RESULT_VARIABLE _pytest_rc OUTPUT_QUIET ERROR_QUIET)
  if(NOT _pytest_rc EQUAL 0)
    message(FATAL_ERROR "pytest cannot run ('python3 -m pytest -p no:anyio --version' failed): "
      "the E1 interface tests would not run")
  endif()
  set(_xunit "${AMENT_TEST_RESULTS_DIR}/${PROJECT_NAME}/test_v2_interfaces.xunit.xml")
  ament_add_test(test_v2_interfaces
    COMMAND "${Python3_EXECUTABLE}" -m pytest -p no:anyio
      "${CMAKE_CURRENT_SOURCE_DIR}/test/test_v2_interfaces.py"
      -o "cache_dir=${CMAKE_CURRENT_BINARY_DIR}/.pytest_cache"
      "--junit-xml=${_xunit}" "--junit-prefix=${PROJECT_NAME}"
    RESULT_FILE "${_xunit}"
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
    APPEND_ENV "PYTHONPATH=${CMAKE_CURRENT_BINARY_DIR}/rosidl_generator_py" "PYTHONDONTWRITEBYTECODE=1"
    APPEND_LIBRARY_DIRS "${CMAKE_CURRENT_BINARY_DIR}"
    TIMEOUT 120)

  rosidl_get_typesupport_target(cpp_typesupport_target ${PROJECT_NAME} "rosidl_typesupport_cpp")
  ament_add_gtest(test_v2_interfaces_cpp test/test_v2_interfaces_cpp.cpp)
  if(NOT TARGET test_v2_interfaces_cpp)
    message(FATAL_ERROR "gtest unavailable: the C++ interface test would not run")
  endif()
  target_link_libraries(test_v2_interfaces_cpp "${cpp_typesupport_target}")
endif()

ament_package()
