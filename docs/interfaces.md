# Published interfaces and evaluation artifacts

This page is the repository's current contract for data the simulation emits,
data ROS nodes consume, and files the workflow exports. Read it with the
[architecture](architecture.md) for ownership and the subsystem guides for
implementation detail. “Published” means a ROS 2 topic/action or a file written
by a project script; it does not imply that every output is enabled in every
launch mode.

**New rover acceptance status (December 16, 2026):** the standalone canonical
scene has no Jackal paths. A fresh full-GUI CPU PhysX launch played the scene;
over 15 wall seconds WSL/Docker received RGB, depth, both CameraInfo topics,
900-range scans, `/clock`, `/odom`, and TF including four wheel frames. The
four-phase drive probe moved in all commanded directions, but a [time-series diagnostic](handling-diagnostic-2026-12-16.md) found a forward stall at a depression and erratic wheel speeds under constant joint targets. Physical turn-rate calibration remains open. Older mapping, Nav2, and physical-controller
results below came from the prior Jackal scene unless stated otherwise.

## ROS 2 topic contract

Isaac Sim and ROS 2 Humble communicate over the Isaac ROS 2 Bridge and Fast DDS.
Both participants need the same `ROS_DOMAIN_ID` (default `0`) and compatible
`rmw_fastrtps_cpp`; Isaac's timeline must be playing for its Action Graphs to
evaluate. ROS nodes in mapping and navigation use `/clock` (`use_sim_time` is
enabled). Start in one mode at a time because keyboard drive, teleop, and Nav2
share the `/cmd_vel` command interface.

| Topic | Type | Publisher and mode | Why it exists / main consumer | Current check or status |
| --- | --- | --- | --- | --- |
| `/clock` | `rosgraph_msgs/msg/Clock` | Isaac `/Rover/ROS2_Graph/ClockGraph`, all Play modes | Gives ROS timestamps the same time base as simulation; used by sensor synchronization, TF, RTAB-Map, and Nav2 | Seen in canonical WSL acceptance; should advance during Play and stop while paused. `/isaac_test_clock` is diagnostic-only. |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Isaac GUI `keyboard_drive.py`, teleop `teleop_publisher`, **or** Nav2 velocity smoother | Shared planar motion request consumed by the Isaac `/Rover/ActionGraph` differential controller | Keyboard W produced `linear.x = 0.15` and release produced zero in a December 18 GUI/WSL check; joystick and Nav2 paths have separate recorded runs. Confirm one publisher, an Isaac subscriber, and actual motion independently. |
| `/joy` | `sensor_msgs/msg/Joy` | `joy_node` in single-controller teleop | Carries the selected controller axes/buttons into the teleop mapping node | Check that selected axes change; USB visibility alone is not proof of correct HID mapping. |
| `/joy_left`, `/joy_right` | `sensor_msgs/msg/Joy` | Two `joy_node` instances in optional paired teleop | Separates linear input (left axis 1) and steering (right axis 0) | Software pairing and timeout were checked; physical left/right assignment still needs operator confirmation. |
| `/oak/rgb/image_raw` | `sensor_msgs/msg/Image` | Isaac `/ActionGraph`, when OAK is enabled | Rendered RGB for inspection and RTAB-Map RGB-D SLAM | Clean Minimal Textured teleop launch: 1280×800 RGB8, 38.66 images/s over 30 wall seconds, 30 Hz simulation-time stamps. |
| `/oak/rgb/camera_info` | `sensor_msgs/msg/CameraInfo` | Isaac `/ActionGraph`, when OAK is enabled | RGB intrinsics and image geometry for the RGB-D synchronizer | All 1,160 RGB images in that probe matched a CameraInfo stamp; physical calibration remains open. |
| `/oak/depth` | `sensor_msgs/msg/Image` | Isaac `/ActionGraph`, when OAK is enabled | Renderer-derived range image for RGB-D mapping and optional point-cloud conversion | Clean teleop launch: 1280×800 32FC1, 38.63 images/s; depth is idealized renderer range, not stereo simulation. |
| `/oak/depth/camera_info` | `sensor_msgs/msg/CameraInfo` | Isaac `/ActionGraph`, when OAK is enabled | Intrinsics corresponding to the depth image | All 1,159 depth images in that probe matched a CameraInfo stamp. |
| `/oak/points` | `sensor_msgs/msg/PointCloud2` | `depth_image_proc` via `pointcloud.launch.py`, optional | Converts depth plus depth CameraInfo into 3D camera-frame points | Historical 640×400 clouds were received with `oak_d_optical_frame`. One current point-cloud consumer ran during a 30-second 1280×800 camera throughput pass; its own cloud payload was not sampled in that run. |
| `/scan` | `sensor_msgs/msg/LaserScan` | Isaac `/Rover/ROS2_Graph/LiDARGraph` | VLP-16 range observations for Nav2 obstacle layers | 360° scan, 900 ranges, 0.1 s scan time observed; December 4 headless mapping/Nav2 delivery was about 5 wall Hz against 10 Hz configured scan time. Viewport ray drawing is separate. |
| `/joint_states` | `sensor_msgs/msg/JointState` | `JointStateGraph` created by `open_scene_on_start.py` in mapping mode | Wheel encoder positions and angular velocities consumed by wheel odometry | Canonical headless/WSL acceptance confirmed the topic; verify the four configured wheel names and changing velocities while driving. |
| `/odom` | `nav_msgs/msg/Odometry` | Isaac pose graph in teleop; `wheel_odometry` node in mapping | Local rover motion estimate used by RTAB-Map/Nav2; parent/child frames are `odom` and `base_link` | Both mode-specific paths were observed. There must be only one owner of `/odom` and `odom → base_link` per run. |
| `/sim/ground_truth/odom` | `nav_msgs/msg/Odometry` | Isaac pose graph in mapping mode | Pose-derived reference for comparing wheel odometry and reconstructed motion | Mapping launcher remaps Isaac's pose estimate here and disables its `odom → base_link` TF. Evaluation/reference only. |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | Isaac pose/sensor graphs; mapping adds wheel odom, RTAB-Map, and camera static TF | Connects rover, sensor, odometry, and map frames | Check connectivity while moving; each dynamic edge must have one authority. See the frame ownership table below. |
| `/rtabmap/rgbd_image` | `rtabmap_msgs/msg/RGBDImage` | `rtabmap_sync/rgbd_sync` in mapping mode | Packages synchronized RGB, depth, and RGB CameraInfo for RTAB-Map SLAM | RTAB-Map subscribes to this synchronized input; inspect incoming count if the map stalls. This launch does not publish a separate visual-odometry topic. |
| `/map` | `nav_msgs/msg/OccupancyGrid` | RTAB-Map SLAM in mapping mode | Live 2D occupancy grid consumed by Nav2 global costmap | A 63×79 grid was observed in the canonical headless run; map coverage/quality depends on motion and visual features. |
| `/rtabmap/cloud_map` | `sensor_msgs/msg/PointCloud2` | RTAB-Map SLAM in mapping mode | Reconstructed 3D map used for point-cloud export and geometric comparison | A 2,034-point colored cloud was observed. RGB presence depends on RTAB-Map fields and must be checked in the message. |

### Frame ownership

| Transform | Owner in teleop | Owner in mapping | Purpose |
| --- | --- | --- | --- |
| `odom → base_link` | Isaac pose `TFGraph` | `wheel_odometry` from `/joint_states` | Local continuous rover motion estimate |
| `map → odom` | Not normally present | RTAB-Map SLAM | Corrects accumulated odometry drift and anchors the live map |
| `base_link → oak_d_optical_frame` | Camera TF from Isaac composition where available | Static transform in `mapping.launch.py`, derived from canonical USD mount | Places camera rays and features relative to rover |
| `base_link → laser` and other sensor links | Isaac `TFGraph` | Isaac `TFGraph` | Places lidar and sensor data in the robot tree |

### Navigation action

`cometbot_control/fixed_trajectory.py` is a client of Nav2's
`nav2_msgs/action/NavigateThroughPoses` action. It reads exactly three finite
map-frame poses (`W1`, `W2`, `W3`) from `config/waypoints.yaml`, sends the
sequence to `BasicNavigator.goThroughPoses`, and waits up to 600 seconds by
default. This action is not a ROS topic and does not prescribe an exact wheel
trace; Nav2 plans between the goal poses using `/map`, `/scan`, and TF, then
publishes its velocity commands on `/cmd_vel`. Use `--dry-run` to inspect the
loaded pose values without sending the action.

Mapping mode uses `/joint_states` from the scene launch hook; the canonical
USD itself does not permanently contain this generated graph. Likewise,
`-VisualOdom` changes Isaac's odometry topic and TF publishing in memory. See
[Action Graphs](isaac/action-graph.md) and [wheel encoder odometry](mapping.md#wheel-encoder-odometry).

## File outputs and evaluation

| Artifact | Producer | Contents and purpose | Acceptance limitation |
| --- | --- | --- | --- |
| `work/ground_truth.ply` | `evaluation/export_ground_truth.py` | Composed terrain surface in USD world coordinates, used as a geometry reference | Current export is XYZ-only; it does not provide calibrated color or a deformed-sand snapshot. |
| `reconstructed_cloud.ply` and adjacent JSON metadata | `cometbot_control/save_cloud.py` | One `/rtabmap/cloud_map` message as binary PLY; writes XYZ and RGB when the message carries RGB, otherwise XYZ only; JSON records topic, frame, timestamp, point count, and color presence | The map cloud is in RTAB-Map's `map` frame; align it to world before metric comparison. |
| `reconstructed.ply` / reconstructed mesh | `scripts/linux/export_rtabmap_mesh.sh` and RTAB-Map export tools | Offline RTAB-Map database export, including cloud/mesh where supported | Export type depends on database content and RTAB-Map version; record the selected frame and options. |
| `metrics.json` | `evaluation/compare_clouds.py` | Chamfer distance, elevation RMSE/bias, point coverage/rejection, alignment, and conditional RGB metrics | Requires explicit `--scene-from-map` transform or `--assume-aligned`; thresholds and transform must be reported. |
| `elevation_error.png` | `evaluation/compare_clouds.py` | Spatial view of accepted terrain elevation error | Geometry overlap only; does not indicate physical soil calibration. |
| `color_error.png` | `evaluation/compare_clouds.py`, only if both PLYs have RGB | Per-reconstruction-point mean absolute RGB error visualization | Current ground-truth PLY lacks calibrated RGB; this output is therefore skipped for the current reference. |
| Sand candidate USD | `terrain/build_sand_scene.py` | Git-ignored derivative of the canonical USD with tiled visible/colliding terrain for rut experiments | Rebuild after canonical USD changes; it is not a second maintained scene. |

`compare_clouds.py` transforms reconstructed XYZ into the reference/world
frame, matches each reconstructed point to its nearest reference point in XY,
and applies the configured coverage and vertical-error limits. Geometry
Chamfer uses terrain-overlap samples. Color MAE/RMSE use the same accepted
reconstructed-to-reference matches and RGB channels on a 0–255 scale. Color is
not meaningful unless frame alignment, exposure/material state, and reference
colors are calibrated for the capture conditions. See [terrain evaluation](mapping.md#export-and-compare-terrain)
and [color evaluation](mapping.md#color-evaluation).

## Acceptance criteria and current evidence

Use this table to distinguish wiring from useful behavior. A topic in
`ros2 topic list` only shows discovery; inspect payloads and downstream results.

| Criterion | Evidence required | Current recorded state |
| --- | --- | --- |
| Clocked ROS integration | `/clock` advances only with simulation; ROS mapping nodes use simulated time | Verified in the canonical headless run and the 30-second GUI camera probe (`/clock` RTF 1.286). Full mapping-mode GUI timing remains open. |
| Camera synchronization and rate | Receive 1280×800 RGB and depth at 30 Hz wall delivery, with matching CameraInfo timestamps, at least 30 Isaac Sim application FPS, and `/clock` RTF ≥ 1 during sustained Play | **Verified for teleop, one optional point-cloud consumer, and a headless mapping/Nav2 route.** Clean Minimal Textured GUI/WSL teleop: 38.8 Kit FPS, 38.66 RGB and 38.63 depth images/s, RTF 1.286, exact CameraInfo pairs. One `depth_image_proc` node: 33.03 Kit FPS, 32.93 images/s per stream, RTF 1.097. December 4 mapping/Nav2 route: 30.21 Kit FPS, 30.25 images/s per stream, RTF 1.008 over 60 seconds. Its margin is narrow; GUI mapping and live sand remain unmeasured. |
| Wheel odometry ownership | Changing wheel `/joint_states`, one `/odom`, and connected `odom → base_link` during motion | Verified in canonical headless mapping run; accumulated wheel slip/drift is expected and not physically calibrated. |
| Mapping and navigation | RTAB-Map publishes `/map` and cloud; Nav2 consumes map/scan and completes configured route, with `/scan` near its 10 Hz target | December 4 headless canonical route completed W1→W2→W3 and produced map/cloud, but `/scan` averaged 5.05 wall Hz and Nav2 logged missed planner rates and timeouts. Full acceptance remains open; see [benchmarking](benchmarking.md). |
| Independent RGB-D visual odometry | Launch a `rtabmap_odom/rgbd_odometry` producer, publish a named visual-odometry output, and document how it is fused/selected relative to wheel `/odom` | **Not met by current launch.** `mapping.launch.py` feeds wheel `/odom` to RTAB-Map SLAM; it does not start a separate visual-odometry node or `/rtabmap/odom` publisher. |
| RGB evaluation | Both cloud PLYs contain calibrated RGB, validated frame alignment, and repeatable capture conditions | Not currently met: reconstructed cloud can contain RGB, but ground-truth PLY is XYZ-only and uncalibrated. |
| Terrain evaluation | Reference/reconstruction aligned in a declared frame; report overlap thresholds and metrics | Tool is implemented; capture-specific transform and repeatable terrain evaluation remain operator inputs. |
| Physical/model fidelity | Compare geometry, mass, wheel loads, soil, camera calibration, and controller acceptance with measurements | The new CAD uses a provisional 55 kg physics setting inherited from the old rover; its actual mass, wheel/soil response, and camera calibration remain open. |

## Implementation map

| Responsibility | Current implementation |
| --- | --- |
| ROS teleop inputs and `/cmd_vel` | `isaac/keyboard_drive.py`, `launch/teleop.launch.py`, `teleop_publisher.py`, `mapping.py`, `config/{joy,controller}.yaml` |
| Isaac sensor, drive, clock, and pose publishers | `scenes/Rover_Simulation.usd`, its composed assets, `/ActionGraph`, and `/Rover/ROS2_Graph/*` |
| Mapping-mode `/joint_states` and odometry ownership | `scripts/windows/start_mapping.ps1`, `isaac/diagnostics/open_scene_on_start.py`, `launch/mapping.launch.py`, `wheel_odometry.py` |
| RGB-D sync, SLAM, and Nav2 | `mapping.launch.py`, `navigation.launch.py`, `config/nav2.yaml` |
| Route command | `fixed_trajectory.py`, `config/waypoints.yaml` |
| Depth-to-point-cloud conversion | `pointcloud.launch.py` (`depth_image_proc`) |
| Cloud and terrain artifacts | `save_cloud.py`, `scripts/linux/export_rtabmap_mesh.sh`, `evaluation/export_ground_truth.py`, `evaluation/compare_clouds.py` |
| Live sensor/bridge checks | `scripts/linux/check_camera_sync.py`, `scripts/linux/ros_health.sh`, `scripts/windows/start_rover_all.ps1 -Mode Diagnostics` |
| Camera renderer and cross-host transport | `scripts/windows/start_isaac_sim.ps1`, `isaac/diagnostics/open_scene_on_start.py`, `docker/compose.yaml`, `docker/fastdds_tcp_dynamic_{windows,wsl}.xml` |

All paths are repository-relative from the project root. The
[documentation index](README.md) links this contract to the subsystem guides.
