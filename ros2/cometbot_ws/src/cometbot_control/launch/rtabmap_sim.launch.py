"""Standalone RTAB-Map SLAM launch file for Isaac Sim (no hardware depthai_ros_driver)."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")
    database_path = LaunchConfiguration("database_path")
    rtabmap_viz = LaunchConfiguration("rtabmap_viz")
    publish_camera_tf = LaunchConfiguration("publish_camera_tf")

    remappings = [
        ("rgb/image", "/oak/rgb/image_raw"),
        ("rgb/camera_info", "/oak/rgb/camera_info"),
        ("depth/image", "/oak/depth"),
        ("odom", "/odom"),
    ]

    rtabmap_params = {
        "use_sim_time": use_sim_time,
        "frame_id": "base_link",
        "odom_frame_id": "odom",
        "map_frame_id": "map",
        "subscribe_depth": True,
        "subscribe_rgb": True,
        "subscribe_scan": False,
        "subscribe_odom_info": False,
        "approx_sync": True,
        "sync_queue_size": 30,
        "database_path": database_path,
        "Grid/Sensor": "1",
        "Grid/CellSize": "0.05",
        "Grid/RangeMax": "10.0",
    }

    return LaunchDescription([
        DeclareLaunchArgument(
            "use_sim_time",
            default_value="true",
            description="Use simulation /clock published by Isaac Sim.",
        ),
        DeclareLaunchArgument(
            "database_path",
            default_value="~/.ros/rtabmap_sim.db",
            description="RTAB-Map SQLite database path (exportable via rtabmap-export).",
        ),
        DeclareLaunchArgument(
            "rtabmap_viz",
            default_value="false",
            description="Launch RTAB-Map GUI visualizer.",
        ),
        DeclareLaunchArgument(
            "publish_camera_tf",
            default_value="true",
            description="Publish static base_link -> oak_d_optical_frame TF from USD mount pose.",
        ),
        Node(
            package="tf2_ros",
            executable="static_transform_publisher",
            name="oak_optical_tf_publisher",
            condition=IfCondition(publish_camera_tf),
            parameters=[{"use_sim_time": use_sim_time}],
            arguments=[
                "--x", "0.5",
                "--y", "0.0",
                "--z", "0.696",
                "--qx", "0.560985526796931",
                "--qy", "-0.5609855267969311",
                "--qz", "0.43045933457687957",
                "--qw", "-0.4304593345768795",
                "--frame-id", "base_link",
                "--child-frame-id", "oak_d_optical_frame",
            ],
        ),
        Node(
            package="cometbot_control",
            executable="wheel_odometry",
            name="wheel_odometry",
            output="screen",
            parameters=[{
                "use_sim_time": use_sim_time,
                "odom_topic": "/odom",
                "odom_frame": "odom",
                "base_frame": "base_link",
                "wheel_radius_m": 0.155,
                "track_width_m": 1.5,
            }],
        ),
        Node(
            package="rtabmap_slam",
            executable="rtabmap",
            namespace="rtabmap",
            name="rtabmap",
            output="screen",
            parameters=[rtabmap_params],
            remappings=[*remappings, ("cloud_map", "/rtabmap/cloud_map")],
            arguments=["--delete_db_on_start"],
        ),
        Node(
            package="rtabmap_viz",
            executable="rtabmap_viz",
            namespace="rtabmap",
            name="rtabmap_viz",
            output="screen",
            condition=IfCondition(rtabmap_viz),
            parameters=[rtabmap_params],
            remappings=remappings,
        ),
    ])
