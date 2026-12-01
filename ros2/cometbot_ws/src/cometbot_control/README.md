# `cometbot_control` package

| Path | Job |
| --- | --- |
| `cometbot_control/mapping.py` | Clips Joy axes, applies radial deadzone and signed cubic shaping; missing axes return zero |
| `cometbot_control/teleop_publisher.py` | Reads YAML parameters, subscribes to `/joy`, publishes `/cmd_vel` at 20 Hz; Joy older than 0.5 s yields zero |
| `launch/teleop.launch.py` | Starts one Joy node or a split left/right pair and `teleop_publisher`; layout/IDs come from `ROVER_JOY_LAYOUT` and `ROVER_JOY_DEVICE_IDS` |
| `launch/pointcloud.launch.py` | Converts `/oak/depth` and `/oak/depth/camera_info` to `/oak/points` |
| `launch/mapping.launch.py` | Adds canonical OAK optical TF, wheel odometry, RGB-D synchronization, and RTAB-Map SLAM; does not start a separate visual-odometry node |
| `launch/navigation.launch.py` | Starts Nav2 against RTAB-Map's `/map` and the Isaac `/scan` |
| `cometbot_control/fixed_trajectory.py` | Sends configured W1→W2→W3 map poses through `BasicNavigator` |
| `cometbot_control/wheel_odometry.py` | Integrates wheel `/joint_states` into mapping-mode `/odom` and `odom → base_link` |
| `cometbot_control/save_cloud.py` | Saves one `/rtabmap/cloud_map` message as binary XYZ PLY, preserving RGB fields if present |
| `test/test_mapping.py` | Mapping behavior tests independent of ROS runtime |
| `setup.py`, `package.xml` | Humble package entry point and dependencies |

The current project settings are in `config/joy.yaml` and `config/controller.yaml` at the repository root. In the single-controller default, axis 1 controls linear motion and axis 3 turning. The optional paired launch uses left axis 1 and right axis 0. The 0.1 teleop deadzone and cubic power shape the command. See [ROS 2 guide](../../../../docs/ros2.md) for the full parameter and topic table.

Docker mounts the parent colcon workspace at `/workspace` and builds this package there. `build/`, `install/`, `log/`, and `work/` are generated workspace outputs, not package source. Mapping and teleop are separate `/cmd_vel` ownership modes; see [mapping](../../../../docs/mapping.md).

The [published interface contract](../../../../docs/interfaces.md) documents
each ROS topic, its purpose and owner, which launch creates it, and the
recorded acceptance criteria. The package's `save_cloud.py` export is in the
RTAB-Map `map` frame; supply an independently measured `map`-to-world transform
before comparing it with the USD ground-truth PLY.
