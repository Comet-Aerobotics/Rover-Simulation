# USD Action Graphs

The selected USD owns its OmniGraph nodes. They evaluate during simulation playback, so a paused stage can contain correct-looking wiring without publishing data or moving the rover. `isaac/diagnostics/validate_action_graph.py` checks saved structure; actual output requires a runtime check.

For each graph's ROS topic, purpose, downstream consumer, mode-specific
ownership, and acceptance evidence, see the [published interface contract](../interfaces.md).

## Graph inventory

| Graph path | Main nodes / job | Output or risk |
| --- | --- | --- |
| `/Rover/ActionGraph` | ROS2SubscribeTwist → BreakVector3 → DifferentialController → articulation controllers | Verified `/cmd_vel` to wheel command path; direct linear connection is valid at 1 meter per stage unit |
| `/Rover/ROS2_Graph/DriveGraph` | Imported rig's standalone drive path | Inactive in the canonical scene; `/Rover/ActionGraph` is the sole drive graph |
| `/ActionGraph` | CreateRenderProduct, depth/RGB camera helpers, camera-info helpers | OAK ROS image, depth, and camera-info streams |
| `/Rover/ROS2_Graph/LiDARGraph` | Read PhysX lidar beams → ROS2PublishLaserScan | `/scan` |
| `/Rover/ROS2_Graph/TFGraph` | Read pose/odometry → transform/odometry publishers | TF and odometry outputs |
| `/Rover/ROS2_Graph/ClockGraph` | Read simulation time → ROS2PublishClock | `/clock` |
| `/ROS2_Connection_Test` | Playback tick, time, clock publication | Separate `/isaac_test_clock` path |

The camera graph is at the stage root (`/ActionGraph`); rover drive and pose/lidar graphs are under `/Rover`. The standalone scene contains one active drive graph under `/Rover`. The saved odometry publisher explicitly uses `/odom`, `odom`, and `base_link`; its raw TF publisher explicitly uses `odom → base_link`. The launch hook checks that no second drive graph is active, configures OAK rate or fast teleop mode, and attaches sand runtime when requested. `-VisualOdom` disables Isaac's raw odometry TF and moves pose-derived odometry to `/sim/ground_truth/odom` in memory. Manually opening the saved USD bypasses those in-memory settings.

## Drive graph ownership

The canonical scene uses a 0.155 m CAD tread radius and 0.58 m physical left-right wheel spacing. Its saved `inputs:wheelDistance` is 1.5 m, an empirical effective track that raises left/right wheel speed difference to compensate for four-wheel skid-steer slip on the rigid DEM. This is a control parameter, not the measured wheel separation. The saved scene feeds ROS linear velocity directly to BreakVector3 at one meter per stage unit, connects angular velocity and playback `deltaSeconds` to the differential controller, and targets four joints under `/Rover/base_link`. A December 16, 2026 GUI time-series probe found that the four joint velocity targets stayed constant within each command but actual speeds varied greatly, including reverse rotation on loaded wheels during a forward stall. Four wall seconds of command advanced about 11 simulation seconds; measured straight and turn motion was far below the commanded no-slip distance and yaw. See the [handling diagnostic](../handling-diagnostic-2026-12-16.md). Earlier 0.1 m/s and Stadia runs used the previous Jackal scene.

The intended graph sends four wheel tokens: `front_left_wheel`, `front_right_wheel`, `rear_left_wheel`, and `rear_right_wheel`. These match the four composed revolute joints under `/Rover/base_link/`. Its saved max acceleration, angular acceleration, angular speed, deceleration, linear speed, and wheel speed inputs are approximately 29.0, 55.0, 29.6, 87.3, 97.7, and 202.5 respectively. Their effective physical limits have not been independently calibrated.

## Camera and lidar graph checks

The OAK camera prim is `/Rover/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB`. The canonical camera graph's `CreateRP` node targets 1280 × 800 at a 30 Hz sensor tick. Its OpenCV pinhole model supplies the matching image size and coefficients. `Depth_CameraHelper` publishes `/oak/depth`; `RGBImageRaw_CameraHelper` publishes `/oak/rgb/image_raw`; `DepthCameraInfo_CameraInfoHelper` and `RGBCameraInfo_CameraInfoHelper` publish `/oak/depth/camera_info` and `/oak/rgb/camera_info`. The extra `DepthCameraInfo_CameraHelper_probably_bad_look_at_type_delete_tomorrow` image helper is disabled. The frame ID is `oak_d_optical_frame`. On December 16, 2026, a 15-second WSL/Docker subscriber run on the named canonical scene received 807 RGB and depth images each and 808 of each CameraInfo. Image timestamp pairing and content still need review. See historical [performance analysis](../performance-analysis.md). `-NoOak` remains available for controller-only sessions.

The lidar graph reads `/Rover/base_link/laser/Lidar` beams and publishes a LaserScan. The lidar asset's `drawLines` and `drawPoints` settings control the viewport overlay and do not gate ROS scan publication. The launch hook replaces the deprecated `ROS2PublishTransformTree` target-prim path with `IsaacComputeTransformTree`, which handles camera and lidar Xforms without the repeated PhysX `eInvalid` warnings. It also expands the `/Rover` articulation into individual rigid-link targets, excluding `/Rover/base_link`: the raw transform publisher already owns `odom → base_link`, and including the articulation root created a duplicate `base_link` child in `/tf`. The hook routes graph-local ROS2Context consumers to the bridge-owned default context to avoid context teardown before publisher teardown. These changes are in memory; opening the saved USD directly bypasses them. Verify `/tf` frames and graceful stop behavior after a fresh launcher run.

## How to inspect safely

```powershell
py -m pip install -e ".[usd-audit]"
py isaac/diagnostics/validate_action_graph.py scenes/Rover_Simulation.usd
```

The script needs Python with `pxr` USD bindings; the [Isaac integration index](../../isaac/README.md) lists other helpers. In Isaac Sim, open the intended graph, press Play, and check one link at a time: received Twist, differential output, articulation wheel commands, and actual base movement. For sensors, check render product, publisher node, message payload, and timestamp. Isaac Sim 6.1 can migrate old node types in memory and mark a stage unsaved; review the resulting diff before saving the canonical scene.
