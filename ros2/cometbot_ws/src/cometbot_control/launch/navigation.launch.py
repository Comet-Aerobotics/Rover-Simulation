"""Nav2 navigation against RTAB-Map's live /map; no AMCL or map server."""

import os
from pathlib import Path

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config_root = Path(os.environ.get("ROVER_CONFIG_DIR", "/opt/rover/config"))
    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare("nav2_bringup"), "launch", "navigation_launch.py",
        ])),
        launch_arguments={
            "use_sim_time": "true",
            "autostart": "true",
            "use_composition": "False",
            "params_file": str(config_root / "nav2.yaml"),
        }.items(),
    )
    return LaunchDescription([nav2])
