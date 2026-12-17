# Visual SLAM, navigation, and terrain evaluation

This workflow selects the canonical `scenes/Rover_Simulation.usd`.
Isaac Sim publishes simulated sensors and accepts `/cmd_vel`; ROS 2 Humble in
`aiaa_rover_dev` integrates wheel encoder odometry and runs RTAB-Map mapping
and Nav2.
The OAK stream is RGB plus renderer-derived depth from one view. It is an
idealized RGB-D sensor, not a simulated stereo-depth processor.

The wheel-odometry geometry and camera static TF below were updated for the
Conveyor Rover on December 15, 2026. Mapping, Nav2, and exported-map results
later in this guide were measured with the prior Jackal scene and need fresh
acceptance with `/Rover`.

For the complete topic/frame ownership and evaluation artifact contract, see
[Published interfaces](interfaces.md). This guide focuses on how mapping,
navigation, and terrain comparison are launched and configured.

## Topic and frame contract

| Topic or frame | Publisher | Consumer or purpose |
| --- | --- | --- |
| `/clock` | Isaac `ClockGraph` | Simulation time for ROS nodes |
| `/oak/rgb/image_raw`, `/oak/rgb/camera_info` | Isaac `/ActionGraph` | RTAB-Map RGB-D synchronization |
| `/oak/depth`, `/oak/depth/camera_info` | Isaac `/ActionGraph` | RTAB-Map depth and `depth_image_proc` |
| `/rtabmap/rgbd_image` | `rtabmap_sync/rgbd_sync` | Synchronized RGB-D input to RTAB-Map SLAM |
| `/oak/points` (optional) | `pointcloud.launch.py` | Depth point cloud from `depth_image_proc` |
| `/joint_states` | Isaac `JointStateGraph` attached by the scene launch hook | Wheel encoder positions and speeds |
| `base_link → oak_d_optical_frame` | Mapping launch static TF | Camera extrinsics derived from the canonical USD mount |
| `/odom`, `odom → base_link` | `wheel_odometry` integrates `/joint_states` | RTAB-Map and Nav2 odometry input |
| `/sim/ground_truth/odom` | Isaac `TFGraph` in mapping mode | Evaluation only; pose-derived, not wheel-encoder odometry |
| `/map`, `map → odom` | RTAB-Map SLAM | Nav2 global costmap and TF |
| `/rtabmap/cloud_map` | RTAB-Map SLAM | Reconstructed point-cloud export |
| `/scan` | Isaac lidar graph | Nav2 obstacle layers |
| `/cmd_vel` | Nav2 velocity smoother in mapping mode | Isaac drive graph |
| `/isaac_test_clock` | Separate Isaac connection-test graph | Diagnostic only; `/clock` remains the simulation clock |

The static `base_link → oak_d_optical_frame` transform is authored in
`mapping.launch.py` as translation `(0, -0.38, 0.55)` metres and quaternion
`(0.56098553, -0.56098553, 0.43045933, -0.43045933)` in ROS `x,y,z,w`
order. These values come from the canonical USD camera mount and must be
rechecked if that mount changes.

The saved scene explicitly names Isaac's odometry frames `odom` and `base_link`.
The normal teleop launch leaves Isaac's own `odom → base_link` publisher active
and publishes its pose-derived odometry on `/odom`. The mapping launcher passes
`-VisualOdom` to Isaac: the launch hook disables that raw TF publisher and
moves Isaac's odometry message to `/sim/ground_truth/odom`. The wheel encoder
node takes over the conventional `/odom` topic and publishes `odom → base_link`,
which RTAB-Map and Nav2 consume. Do not run the Joy-to-Twist teleop publisher alongside
Nav2: both would publish `/cmd_vel`. The mapping starter checks for an active
teleop process in this project's container. Do not save the mode-specific
in-memory TF edits over the canonical USD from Isaac's GUI.

## Wheel encoder odometry

In mapping mode, the scene launch hook attaches Isaac's `JointStateGraph` and
publishes `/joint_states` from articulation encoder state. The ROS package's
`wheel_odometry` node integrates the mean angular speeds of the left and right
wheel pairs using a 0.155 m wheel radius and provisional 1.5 m effective skid-steer track width (physical wheel spacing is 0.58 m). It publishes
`nav_msgs/msg/Odometry` on `/odom` and the matching `odom → base_link` transform.
RTAB-Map and Nav2 consume that odometry. This is dead reckoning, so wheel slip
and integration error accumulate; RTAB-Map visual loop closure corrects its map
trajectory. Isaac's pose-derived reference remains available as
`/sim/ground_truth/odom` for evaluation. The mapping-specific ownership and
verification commands are in [ROS 2: topic and owner map](ros2.md#topic-and-owner-map).

## Start a mapping run

From PowerShell in the repository root, with Isaac Sim closed:

```powershell
.\scripts\windows\start_mapping.ps1
```

The script rebuilds/starts the ROS image without a joystick requirement, opens
the canonical scene with wheel-odometry TF ownership, and starts the mapping
and navigation launches in the container. Use `-NoNav2` to run SLAM alone.
Add `-Headless` for an auto-playing headless runtime check; the normal GUI
launch waits for **Play**. In SLAM-only mode, add one deliberate `/cmd_vel`
source if you need motion. Logs are at `/tmp/aiaa_rover_mapping.log` and
`/tmp/aiaa_rover_navigation.log` inside `aiaa_rover_dev`. The RTAB-Map database
is `/workspace/work/rtabmap.db`, which persists in the mounted ROS workspace.
An already-running Kit process cannot inherit the mapping mode; close it first.

Check the live contract in a ROS-sourced shell inside the container:

```bash
ros2 topic info /clock
ros2 topic info /oak/depth
ros2 topic info /oak/depth/camera_info
ros2 topic info /odom
ros2 topic info /sim/ground_truth/odom
ros2 topic info /map
ros2 topic info /rtabmap/cloud_map
ros2 run tf2_ros tf2_echo map odom
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo base_link oak_d_optical_frame
```

`ros2 topic info` checks publishers; inspect messages, timestamps, and actual
TF continuity before sending navigation goals. The standalone
`python3 /opt/rover/scripts/check_camera_sync.py` compares `/oak/depth` with
`/oak/depth/camera_info` using exact header stamps and reports per-stream image
payload sizes, throughput, RGB/depth rates, CameraInfo rates, and `/clock` RTF.
The saved camera now targets 1280×800 at a 30 Hz simulation-time tick. A
30-second GUI/WSL teleop run delivered 38.6 RGB/depth images per wall second
with exact CameraInfo stamp matches; an additional `depth_image_proc`
consumer sustained 32.93 images/s. These runs did not include RTAB-Map or
Nav2. The older 60-second Windows/WSL run at the former 10 Hz setting
delivered 101 depth frames (1.68 Hz wall time), all paired with CameraInfo;
RTAB-Map nevertheless generated an occupancy grid and colored cloud. See the
[dated acceptance record](acceptance-2026-12-01.md) and the current
[performance analysis](performance-analysis.md).

The current `mapping.launch.py` starts RGB-D synchronization, wheel encoder
odometry, and the RTAB-Map SLAM node. It does **not** launch a separate
`rtabmap_odom/rgbd_odometry` visual-odometry node or configure a distinct
`/rtabmap/odom` output. Thus `/odom` is wheel-encoder dead reckoning and
RTAB-Map uses visual RGB-D data for mapping/loop closure and `map → odom`
correction. If the requirement is specifically for independent visual
odometry to be published and fused with wheel odometry, that criterion remains
unimplemented. Low-texture sand and timing can also challenge the visual map.

## Run W1 → W2 → W3

The current `config/waypoints.yaml` contains the project W1–W3 survey poses.
They fell on free cells and Nav2 produced a 63-pose plan ending exactly at W3
in a live canonical-scene run. The full `BasicNavigator.goThroughPoses` run
completed successfully. Nav2 logged slow planner/controller loops and several
progress-checker recoveries while moving; inspect a fresh map and costs before
reusing the same route after scene, camera, or navigation-parameter changes.
Preview and execute from the ROS container:

```bash
ros2 run cometbot_control fixed_trajectory --dry-run
ros2 run cometbot_control fixed_trajectory
```

The runner uses `BasicNavigator.goThroughPoses`. Nav2 plans paths between the
poses; these waypoints do not force an exact driven trace. It requires exactly
three finite poses named W1, W2, and W3 in the `map` frame.

## Export and compare terrain

Export the composed 1 cm terrain mesh from the canonical USD on Windows. The
output is in USD world coordinates and excludes rocks, walls, and rover:

```powershell
py -m pip install -e ".[evaluation]"
py evaluation/export_ground_truth.py --output work/ground_truth.ply
```

While mapping is active, capture a reconstructed point cloud in the mounted
ROS workspace:

```bash
ros2 run cometbot_control save_cloud --output /workspace/work/reconstructed_cloud.ply
```

The exporter preserves per-point RGB from RTAB-Map's `cloud_map` when present.

For a polygon mesh, stop mapping/navigation from PowerShell and wait for the
database to close, then run the RTAB-Map export tool in the container:

```powershell
.\scripts\windows\stop_mapping.ps1
```

```bash
bash /opt/rover/scripts/export_rtabmap_mesh.sh /workspace/work/rtabmap.db /workspace/work
```

This writes `reconstructed.ply` as a mesh. The live `cloud_map` export and
database mesh export are distinct outputs. The database mesh may include
obstacles and room surfaces; the comparison script filters for terrain overlap.

The ground truth uses the USD `world` frame, while RTAB-Map outputs `map`.
Measure or record a rigid `scene_from_map` transform before computing errors.
Supply a JSON file with a standard column-vector 4 × 4 `matrix`, for example:

```json
{"matrix": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]}
```

The identity example is valid only if the frames have been independently
aligned. Run:

```powershell
py evaluation/compare_clouds.py --ground-truth work/ground_truth.ply --reconstructed ros2/cometbot_ws/work/reconstructed_cloud.ply --scene-from-map work/scene_from_map.json --output-dir work/metrics
```

The result contains mean symmetric nearest-neighbor Chamfer distance over the
observed terrain, elevation RMSE, elevation bias, accepted/rejected point
counts, and an elevation-error PNG. Report the transform and filter thresholds
with each metric. For details on RGB prerequisites and outputs, see
[Color evaluation](#color-evaluation). For a sand run, capture a terrain
snapshot at the same simulation time as the reconstruction; the canonical mesh
is only the undeformed baseline.

## Color evaluation

`evaluation/compare_clouds.py` computes color metrics only when **both** the
ground-truth PLY and reconstructed PLY contain per-vertex RGB. It reports
mean absolute error and root-mean-square error across RGB channels on the
0–255 scale, and writes `color_error.png` in the selected output directory.
It matches each reconstructed point to the nearest ground-truth point in XY,
then accepts matches within the configured coverage radius (default 0.05 m)
and vertical-error limit (default 0.25 m). This is a reconstructed-to-reference
nearest-neighbor comparison, not a symmetric color distance. The same
`scene_from_map` transform is applied before comparison; measure and validate
that transform independently for meaningful results.

The reconstruction export path preserves RGB when RTAB-Map's
`/rtabmap/cloud_map` includes it ([`save_cloud.py`](../ros2/cometbot_ws/src/cometbot_control/cometbot_control/save_cloud.py)
writes RGB fields to PLY).
The current terrain ground-truth PLY is XYZ-only and has no calibrated
per-vertex color, so the script deliberately skips color scoring and produces
no `color_error.png` for the current reference. A rendered camera image or
un-calibrated material color is not a valid substitute for a calibrated
ground-truth color field.

## Validation status

The canonical-scene headless run verified `/clock`, `/joint_states`, wheel
encoder `/odom`, `odom → base_link`, camera inputs, `/map`, and `/rtabmap/cloud_map`.
Nav2 activated and completed W1→W2→W3. A 2,034-point colored cloud was exported
in the `map` frame. The ground-truth terrain PLY has no calibrated RGB, so color
error is implemented conditionally but was not scored. A December 4 headless
60-second full mapping/Nav2 run at 1280×800 sustained 30.21 Kit FPS, 30.25
RGB/depth images/s, and `/clock` RTF 1.008 while W1→W2→W3 completed. Scan
delivery was about 5 Hz against its 10 Hz target, with Nav2 planner-rate
warnings. GUI and sand versions of that full workload remain open. See
[benchmarking](benchmarking.md) and [known issues](known-issues.md).
