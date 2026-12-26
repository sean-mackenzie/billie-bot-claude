from glob import glob

from setuptools import find_packages, setup

package_name = "billiebot_base"

setup(
    name=package_name,
    version="0.2.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/config", ["config/base_driver.yaml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="billie",
    maintainer_email="billie@todo.todo",
    description="BillieBot Motor Nano and Sensor Nano drivers, their serial protocols, differential-drive "
                "kinematics and wheel odometry",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "motor_nano_driver = billiebot_base.motor_nano_driver:main",
            "sensor_nano_driver = billiebot_base.sensor_nano_driver:main",
        ],
    },
)
