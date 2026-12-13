import importlib.util
import os
from glob import glob

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py

package_name = "billiebot_common"
HERE = os.path.dirname(os.path.abspath(__file__))


class StampedBuild(build_py):
    """Writes the build stamp (runtime_identity/build_info.py) into the BUILT package, never into the
    source tree. A symlink or develop install has no stamp: its build identity is not established."""

    def run(self):
        super().run()
        spec = importlib.util.spec_from_file_location(
            "_billiebot_build_info", os.path.join(HERE, package_name, "runtime_identity", "build_info.py"))
        info = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(info)
        target = os.path.join(self.build_lib, package_name, "runtime_identity", info.STAMP_FILE)
        info.write(info.capture(HERE), __import__("pathlib").Path(target))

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
    cmdclass={"build_py": StampedBuild},
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="billie",
    maintainer_email="billie@todo.todo",
    description="BillieBot common library: Option C+ configuration resolver, schemas, identity, site configuration "
                "and runtime identity publication",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "resolve_config = billiebot_common.config.resolver:main",
            "config_probe = billiebot_common.config_probe:main",
            "host_monitor = billiebot_common.runtime_identity.host_monitor:main",
        ],
    },
)
