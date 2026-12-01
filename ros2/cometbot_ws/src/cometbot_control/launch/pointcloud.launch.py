"""Convert the OAK depth stream to a point cloud with its matching CameraInfo."""

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package="depth_image_proc",
            executable="point_cloud_xyz_node",
            name="oak_depth_point_cloud",
            output="screen",
            parameters=[{"use_sim_time": True}],
            remappings=[
                ("image_rect", "/oak/depth"),
                # This node resolves the nonstandard /oak/depth base to /camera_info.
                # Map that resolved name to the simulator's nested CameraInfo topic.
                ("/camera_info", "/oak/depth/camera_info"),
                ("points", "/oak/points"),
            ],
        ),
    ])
