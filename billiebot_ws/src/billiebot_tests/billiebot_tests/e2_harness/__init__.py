"""E2 mocked-integration harness (SW §31.2, §31.3; ICP §8.4; issue #104).

Building blocks for E2 tests (billiebot_tests/e2): non-physical environment preflight, managed
processes with guaranteed cleanup, device simulators on PTYs with validated endpoints, isolated ROS
domains, and per-test evidence properties. Nothing here opens a physical device, discovers serial
ports, uses host networking or falls back to anything when a simulator is missing.
"""
