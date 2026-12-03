# USD Action Graphs

The selected USD owns its OmniGraph nodes. They evaluate during simulation playback, so a paused stage can contain correct-looking wiring without publishing data or moving the rover. `isaac/diagnostics/validate_action_graph.py` checks saved structure; actual output requires a runtime check.

For each graph's ROS topic, purpose, downstream consumer, mode-specific
ownership, and acceptance evidence, see the [published interface contract](../interfaces.md).

## Graph inventory

| Graph path | Main nodes / job | Output or risk |
| --- | --- | --- |
| `/jackal/ActionGraph` | ROS2SubscribeTwist → BreakVector3 → DifferentialController → articulation controllers | Verified `/cmd_vel` to wheel command path; direct linear connection is valid at 1 meter per stage unit |
| `/jackal/ROS2_Graph/DriveGraph` | Imported Jackal's standalone drive path | Active in the reusable asset; deactivated by the rover scene's USD layer so it does not evaluate in the composed simulation |
| `/ActionGraph` | CreateRenderProduct, depth/RGB camera helpers, camera-info helpers | OAK ROS image, depth, and camera-info streams |
| `/jackal/ROS2_Graph/LiDARGraph` | Read PhysX lidar beams → ROS2PublishLaserScan | `/scan` |
| `/jackal/ROS2_Graph/TFGraph` | Read pose/odometry → transform/odometry publishers | TF and odometry outputs |
| `/jackal/ROS2_Graph/ClockGraph` | Read simulation time → ROS2PublishClock | `/clock` |
| `/ROS2_Connection_Test` | Playback tick, time, clock publication | Separate `/isaac_test_clock` path |

The camera graph is at the stage root (`/ActionGraph`); rover drive and pose/lidar graphs are under `/jackal`. The scene's inactive override on the imported drive graph applies even when the USD is opened manually. The saved odometry publisher explicitly uses `/odom`, `odom`, and `base_link`; its raw TF publisher explicitly uses `odom → base_link`. The launch hook checks that no second drive graph is active, configures OAK rate or fast teleop mode, and attaches sand runtime when requested. `-VisualOdom` disables Isaac's raw odometry TF and moves pose-derived odometry to `/sim/ground_truth/odom` in memory. Manually opening the saved USD bypasses those in-memory settings.

## Drive graph ownership

The imported asset's standalone graph uses a 0.09 m wheel radius and 0.335 m wheel distance. The scene controller uses 0.098 m and 0.3755 m. Both graphs previously subscribed to Twist and sent commands to the same articulation. The rover scenes now author `active = false` on the imported graph, while the asset keeps it for standalone use. In the canonical scene, the stage-unit conversion node returned zero despite a nonzero input. The saved scene now feeds the ROS linear velocity directly to BreakVector3, which is correct because the stage uses exactly one meter per unit. It also reconnects subscriber execution and angular velocity to the differential controller and uses playback `deltaSeconds` for `dt`. A live 0.1 m/s ROS pulse moved odometry, followed by the physical Stadia forward/reverse test. In a prior controlled straight command, deactivating the duplicate changed travel from about 0.93 m to 1.28 m over three simulated seconds.

The intended graph sends four wheel tokens: `front_left_wheel`, `front_right_wheel`, `rear_left_wheel`, and `rear_right_wheel`. These match the four composed revolute joints under `/jackal/base_link/`. Its saved max acceleration, angular acceleration, angular speed, deceleration, linear speed, and wheel speed inputs are approximately 29.0, 55.0, 29.6, 87.3, 97.7, and 202.5 respectively. Their effective physical limits have not been independently calibrated.

## Camera and lidar graph checks

The OAK camera prim is `/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB`. The canonical camera graph's `CreateRP` node targets 1280 × 800 at a 30 Hz sensor tick. Its OpenCV pinhole model supplies the matching image size and coefficients. `Depth_CameraHelper` publishes `/oak/depth`; `RGBImageRaw_CameraHelper` publishes `/oak/rgb/image_raw`; `DepthCameraInfo_CameraInfoHelper` and `RGBCameraInfo_CameraInfoHelper` publish `/oak/depth/camera_info` and `/oak/rgb/camera_info`. The extra `DepthCameraInfo_CameraHelper_probably_bad_look_at_type_delete_tomorrow` image helper is disabled. The frame ID is `oak_d_optical_frame`. The existing graph met the target on a clean launch with dynamic TCP data transport and Minimal Textured rendering, so a graph rebuild was unnecessary. See [performance analysis](../performance-analysis.md). `-NoOak` remains available for controller-only sessions.

The lidar graph reads `/jackal/base_link/laser/Lidar` beams and publishes a LaserScan. The lidar asset's `drawLines` and `drawPoints` settings control the viewport overlay and do not gate ROS scan publication. The launch hook replaces the deprecated `ROS2PublishTransformTree` target-prim path with `IsaacComputeTransformTree`, which handles camera and lidar Xforms without the repeated PhysX `eInvalid` warnings. It also expands the `/jackal` articulation into individual rigid-link targets, excluding `/jackal/base_link`: the raw transform publisher already owns `odom → base_link`, and including the articulation root created a duplicate `base_link` child in `/tf`. The hook routes graph-local ROS2Context consumers to the bridge-owned default context to avoid context teardown before publisher teardown. These changes are in memory; opening the saved USD directly bypasses them. Verify `/tf` frames and graceful stop behavior after a fresh launcher run.

## How to inspect safely

```powershell
py -m pip install -e ".[usd-audit]"
py isaac/diagnostics/validate_action_graph.py --local-jackal scenes/CAMERASYNCSSMOETIMES.usd
```

The script needs Python with `pxr` USD bindings; the [Isaac integration index](../../isaac/README.md) lists other helpers. In Isaac Sim, open the intended graph, press Play, and check one link at a time: received Twist, differential output, articulation wheel commands, and actual base movement. For sensors, check render product, publisher node, message payload, and timestamp. Isaac Sim 6.1 can migrate old node types in memory and mark a stage unsaved; review the resulting diff before saving the canonical scene.
