"""RTAB-Map visual odometry and mapping for the canonical Isaac scene."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # USD camera -Z is forward and +Y is up. The ROS optical frame is +Z
    # forward, +X right, +Y down. Values are relative to /jackal/base_link.
    # Recompute if the canonical camera mount changes.
    optical_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="oak_optical_tf",
        arguments=[
            "--x", "0.5", "--y", "0.0", "--z", "0.696",
            "--qx", "0.560985526796931", "--qy", "-0.5609855267969311",
            "--qz", "0.43045933457687957", "--qw", "-0.4304593345768795",
            "--frame-id", "base_link", "--child-frame-id", "oak_d_optical_frame",
        ],
        output="screen",
    )
    sync = Node(
        package="rtabmap_sync", executable="rgbd_sync", name="rgbd_sync",
        namespace="rtabmap", output="screen",
        parameters=[{
            "use_sim_time": True, "approx_sync": True,
            "approx_sync_max_interval": 0.5,
            "topic_queue_size": 30, "sync_queue_size": 30,
            "qos": 2, "qos_camera_info": 2,
        }],
        remappings=[
            ("rgb/image", "/oak/rgb/image_raw"),
            ("depth/image", "/oak/depth"),
            ("rgb/camera_info", "/oak/rgb/camera_info"),
        ],
    )
    wheel_odometry = Node(
        package="cometbot_control", executable="wheel_odometry",
        name="wheel_odometry", output="screen",
        parameters=[{
            "use_sim_time": True, "joint_states_topic": "/joint_states",
            "odom_topic": "/odom", "odom_frame": "odom",
            "base_frame": "base_link", "wheel_radius_m": 0.098,
            "track_width_m": 0.3755,
        }],
    )
    slam = Node(
        package="rtabmap_slam", executable="rtabmap", name="rtabmap",
        namespace="rtabmap", output="screen",
        parameters=[{
            "use_sim_time": True, "frame_id": "base_link",
            "odom_frame_id": "odom",
            "map_frame_id": "map", "publish_tf": True,
            "subscribe_depth": False, "subscribe_rgb": False,
            "subscribe_rgbd": True, "subscribe_scan": False,
            "subscribe_odom_info": False,
            "topic_queue_size": 30, "sync_queue_size": 30,
            "database_path": LaunchConfiguration("database_path"),
            "qos_image": 2, "qos_odom": 2,
            # Tuned RTAB-Map parameters from lunabotics-oak-rtabmap
            "Reg/Force3DoF": "true",
            "Rtabmap/DetectionRate": "2.0",
            "RGBD/LinearUpdate": "0.1",
            "RGBD/AngularUpdate": "0.1",
            "Mem/STMSize": "10",
            "Mem/NotLinkedNodesKept": "false",
            "Vis/MaxDepth": "5.0",
            "Kp/MaxFeatures": "500",
            "Vis/MaxFeatures": "1000",
            "Vis/MinInliers": "15",
            "RGBD/ProximityMaxGraphDepth": "0",
            "RGBD/ProximityAngle": "60",
            "RGBD/OptimizeMaxError": "3.0",
            "Optimizer/Iterations": "100",
            "RGBD/LocalBundleOnLoopClosure": "true",
            "RGBD/NeighborLinkRefining": "true",
            "Grid/3D": "false",
            "Grid/Sensor": "1",
            "Grid/RangeMin": "0.2",
            "Grid/RangeMax": "4.0",
            "Grid/DepthDecimation": "4",
            "Grid/NoiseFilteringRadius": "0.1",
            "Grid/NoiseFilteringMinNeighbors": "5",
            "Grid/CellSize": "0.05",
            "Grid/MaxObstacleHeight": "1.0",
            "Grid/RayTracing": "true",
            "Grid/MaxGroundAngle": "25",
            "Grid/MinClusterSize": "20",
        }],
        remappings=[
            ("rgbd_image", "/rtabmap/rgbd_image"),
            ("odom", "/odom"),
            ("map", "/map"),
        ],
    )
    return LaunchDescription([
        DeclareLaunchArgument("database_path", default_value="/tmp/rtabmap.db"),
        optical_tf,
        sync,
        wheel_odometry,
        slam,
    ])
