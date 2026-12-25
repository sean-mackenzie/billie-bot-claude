from glob import glob

from setuptools import find_packages, setup

package_name = "billiebot_sim"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/scenarios", glob("scenarios/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="billie",
    maintainer_email="billie@todo.todo",
    description="BillieBot device simulators (Motor Nano RevB, Sensor Nano) with fault injection; E1/E2 test equipment",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "device_simulator = billiebot_sim.serve:main",
            "mock_scan = billiebot_sim.mock_scan:main",
        ],
    },
)
