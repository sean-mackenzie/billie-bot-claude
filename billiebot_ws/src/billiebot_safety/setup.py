from glob import glob

from setuptools import find_packages, setup

package_name = "billiebot_safety"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="billie",
    maintainer_email="billie@todo.todo",
    description="BillieBot safety supervisor, motion arbiter, battery monitor and shutdown coordinator",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "safety_supervisor = billiebot_safety.supervisor_node:main",
            "motion_arbiter = billiebot_safety.arbiter_node:main",
            "battery_monitor = billiebot_safety.battery_node:main",
            "shutdown_coordinator = billiebot_safety.shutdown_node:main",
        ],
    },
)
