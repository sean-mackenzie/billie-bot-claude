from glob import glob

from setuptools import find_packages, setup

package_name = "billiebot_common"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    package_data={"billiebot_common.config": ["schemas/*.yaml"]},
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/config", ["config/config_probe.yaml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/examples", glob("examples/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="billie",
    maintainer_email="billie@todo.todo",
    description="BillieBot common library: Option C+ configuration resolver, schemas, identity and site configuration",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "resolve_config = billiebot_common.config.resolver:main",
            "config_probe = billiebot_common.config_probe:main",
        ],
    },
)
