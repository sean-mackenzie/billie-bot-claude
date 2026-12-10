// E1 check that the V2 interfaces generate usable C++ types and that the interface version
// constant is available to C++ consumers (#94; V2-IF-005).
#include <gtest/gtest.h>

#include <cmath>
#include <string>

#include "billiebot_interfaces/action/execute_mission.hpp"
#include "billiebot_interfaces/msg/base_status.hpp"
#include "billiebot_interfaces/msg/dog_state_v2.hpp"
#include "billiebot_interfaces/msg/interface_version.hpp"
#include "billiebot_interfaces/msg/mission_status_v2.hpp"
#include "billiebot_interfaces/msg/motion_authorization.hpp"
#include "billiebot_interfaces/msg/power_status.hpp"
#include "billiebot_interfaces/msg/runtime_identity.hpp"
#include "billiebot_interfaces/msg/safety_status.hpp"
#include "billiebot_interfaces/srv/ingest_records.hpp"
#include "billiebot_interfaces/srv/request_motion.hpp"
// Legacy definitions still generate beside the V2 ones.
#include "billiebot_interfaces/msg/dog_state.hpp"
#include "billiebot_interfaces/msg/mission_status.hpp"

using billiebot_interfaces::msg::InterfaceVersion;

TEST(V2InterfacesCpp, VersionConstantIsAvailable)
{
  const std::string version = InterfaceVersion::VERSION;
  const std::string digest = InterfaceVersion::DEFINITIONS_SHA256;
  EXPECT_FALSE(version.empty());
  EXPECT_EQ(digest.size(), 64u);
}

TEST(V2InterfacesCpp, DefaultsAssertNothing)
{
  billiebot_interfaces::msg::PowerStatus power;
  EXPECT_EQ(power.validity, billiebot_interfaces::msg::PowerStatus::VALIDITY_UNKNOWN);
  EXPECT_FALSE(power.calibrated);
  billiebot_interfaces::msg::SafetyStatus safety;
  EXPECT_EQ(safety.system_mode, billiebot_interfaces::msg::SafetyStatus::MODE_STARTING);
  billiebot_interfaces::msg::RuntimeIdentity identity;
  EXPECT_EQ(identity.motor_nano_firmware.status,
    billiebot_interfaces::msg::IdentityElement::NOT_ESTABLISHED);
  billiebot_interfaces::msg::BaseStatus base;
  base.measured_wheel_speed[0] = std::nan("");
  EXPECT_TRUE(std::isnan(base.measured_wheel_speed[0]));
}

TEST(V2InterfacesCpp, CollidingNamesCoexist)
{
  billiebot_interfaces::msg::DogStateV2 v2_state;
  billiebot_interfaces::msg::DogState legacy_state;
  EXPECT_EQ(v2_state.presence, billiebot_interfaces::msg::DogStateV2::PRESENCE_UNKNOWN);
  EXPECT_EQ(legacy_state.NOT_FOUND, 0);
  billiebot_interfaces::msg::MissionStatusV2 v2_status;
  billiebot_interfaces::msg::MissionStatus legacy_status;
  EXPECT_EQ(v2_status.last_outcome.value, billiebot_interfaces::msg::MissionOutcome::NONE);
  EXPECT_EQ(legacy_status.SAFE, 5);
}

TEST(V2InterfacesCpp, ServicesAndActionsGenerate)
{
  billiebot_interfaces::srv::RequestMotion::Request request;
  request.source.value = billiebot_interfaces::msg::MotionSource::MANUAL;
  billiebot_interfaces::srv::IngestRecords::Response ingest;
  billiebot_interfaces::action::ExecuteMission::Goal goal;
  billiebot_interfaces::msg::MotionAuthorization lease;
  EXPECT_EQ(goal.mission_type.value, billiebot_interfaces::msg::MissionType::NONE);
  EXPECT_EQ(lease.source.value, billiebot_interfaces::msg::MotionSource::NONE);
  EXPECT_TRUE(ingest.accepted_ids.empty());
}
