# ROS 2 control and data flow

ROS 2 Humble runs in `aiaa_rover_dev` under WSL/Docker. Isaac Sim runs on Windows with its ROS 2 Bridge. Both sides use Fast DDS (`rmw_fastrtps_cpp`) and normally domain 0. The default profiles use UDP discovery and dynamic TCP data transport so full-size camera images can cross Windows–WSL without the earlier UDP loss. In joystick mode, the container has host networking in WSL and bind-mounts `/dev/input`; a Windows USB controller must also appear as `/dev/input/jsN` in WSL and be readable in the container. The launcher passes selected numeric device IDs to the Joy launch. The GUI keyboard mode reads keys in Kit and needs no USB controller or ROS container. The current working tree also supports an optional two-device layout for a split controller; the previously confirmed controller drive used a single device.

The canonical `scenes/Rover_Simulation.usd` now routes the ROS graphs through
`/Rover`. A December 16, 2026 full-GUI probe delivered image, CameraInfo, scan,
clock, odometry, and TF to WSL/Docker over 15 wall seconds. A separate
`/cmd_vel` drive probe moved the rover, but a [time-series diagnostic](handling-diagnostic-2026-12-16.md) found a forward stall and erratic wheel-speed tracking at a depression. Joystick and mapping measurements later in this guide predate the
Conveyor Rover unless explicitly stated otherwise.

See [Published interfaces](interfaces.md) for the authoritative topic/frame
contract, why each stream exists, its implementation owner, and current
acceptance evidence. This guide expands the command, odometry, and runtime
ownership details.

```text
controller → joy_node → /joy → teleop_publisher ─┐
Isaac GUI W/S/A/D + Space → keyboard_drive.py ───┼→ /cmd_vel (one publisher at a time)
Nav2 velocity smoother ──────────────────────────┘
                                             ↓ Fast DDS / ROS 2 Bridge
                                 Isaac drive graph → wheel articulation
Isaac camera/lidar/pose/clock graphs → image, depth, scan, TF, odometry, clock
mapping launch hook → /joint_states → wheel_odometry → /odom + odom → base_link
                                                  ↓
                     RTAB-Map consumes RGB-D + wheel odom → /map + map → odom → Nav2
```

## Topic and owner map

| Topic | Type | Publisher → consumer | What to verify |
| --- | --- | --- | --- |
| `/joy` | `sensor_msgs/msg/Joy` | Docker `joy_node` → `teleop_publisher` | Axis values change with the selected controller |
| `/joy_left`, `/joy_right` | `sensor_msgs/msg/Joy` | Optional paired Joy nodes → `teleop_publisher` | Both devices must be fresh; left axis 1 requests linear motion and right axis 0 requests turning in the current launch code |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Isaac GUI keyboard helper, teleop, **or** Nav2 velocity smoother → Isaac drive graph | Run one command source at a time; verify subscriber and wheel response |
| `/oak/rgb/image_raw` | `sensor_msgs/msg/Image` | Isaac OAK graph → ROS consumers | Frame content, 1280 × 800 acceptance target, timestamps |
| `/oak/depth` | `sensor_msgs/msg/Image` | Isaac OAK graph → ROS consumers | Encoding, depth units, usable pixels |
| `/oak/rgb/camera_info`, `/oak/depth/camera_info` | `sensor_msgs/msg/CameraInfo` | Isaac camera-info helpers | Frame ID and calibration match corresponding stream |
| `/scan` | `sensor_msgs/msg/LaserScan` | Isaac lidar graph | Range data and frame ID, independent of viewport ray display |
| `/tf` | `tf2_msgs/msg/TFMessage` | Isaac plus RTAB-Map and static OAK optical TF in mapping mode | One owner per transform; verify connectivity while driving |
| `/joint_states` | `sensor_msgs/msg/JointState` | Isaac articulation encoder publisher in mapping mode | Four wheel joint names and rad/s velocities |
| `/odom` | `nav_msgs/msg/Odometry` | Isaac pose-derived odometry in teleop mode; wheel encoder node in mapping mode | Matching `odom → base_link` TF |
| `/sim/ground_truth/odom` | `nav_msgs/msg/Odometry` | Isaac in mapping mode | Evaluation only |
| `/map` | `nav_msgs/msg/OccupancyGrid` | RTAB-Map in mapping mode → Nav2 | Occupancy grid content and frame |
| `/clock` | `rosgraph_msgs/msg/Clock` | Isaac `ClockGraph` | Advances during Play; `/ROS2_Connection_Test` uses `/isaac_test_clock` |

The canonical USD explicitly authors `/odom` and `/clock` on their graph publishers. Mapping mode changes Isaac's odometry topic in memory and disables its raw odom TF so `wheel_odometry` can own `odom → base_link`; RTAB-Map publishes the separate `map → odom` correction. Topic names alone cannot prove message content or synchronized timing. See [mapping](mapping.md), [sensors](sensors.md), and [Action Graphs](isaac/action-graph.md).

### Isaac GUI keyboard driving

The GUI launch hook starts [`isaac/keyboard_drive.py`](../isaac/keyboard_drive.py). It reads W/S for forward/reverse and A/D for turning, and Space doubles linear speed while held with W or S. It publishes `geometry_msgs/msg/Twist` on `/cmd_vel` at up to 20 wall Hz only while a direction key is held. The requested normal speeds are 0.15 m/s and 0.35 rad/s; Space raises the linear request to 0.30 m/s. It sends zero on release, pause, or loss of Isaac window focus. The helper checks the ROS graph and suppresses its publisher while another `/cmd_vel` publisher exists, so stop joystick teleop or Nav2 before keyboard driving. The saved USD remains the `/cmd_vel` subscriber and wheel controller. Space is no longer the GUI Play/Pause shortcut in this mode; click the toolbar Play button. A live GUI/WSL check on December 18, 2026 observed W produce `linear.x = 0.15` and release produce a zero Twist, with one Isaac subscriber. Space no longer paused playback. A synthetic held-key sequence through the live Kit helper produced `linear.x = 0.30` and then zero in WSL. Sustained physical-key drive and accelerated rover motion remain open.

### Wheel encoder odometry in mapping mode

The `start_mapping.ps1` scene hook connects the rover articulation to Isaac's
`JointStateGraph`, which publishes wheel positions and angular velocities on
`/joint_states`. The ROS node
[`wheel_odometry.py`](../ros2/cometbot_ws/src/cometbot_control/cometbot_control/wheel_odometry.py)
integrates the left and right wheel pairs and publishes `/odom` plus
`odom → base_link`. Its Conveyor Rover wheel radius is configured as 0.155 m and effective skid-steer track as 1.5 m. Physical wheel separation remains 0.58 m; the effective track is a provisional control/odometry calibration for rigid DEM slip. Mapping acceptance with the new rover remains open.
In this mode, Isaac's pose-based odometry is moved to
`/sim/ground_truth/odom` for evaluation. Normal teleoperation mode continues
to use Isaac's pose-based `/odom` publisher. This ownership split prevents two
publishers from competing for the same `/odom` topic or TF edge.

To check the live mapping path, inspect the topic types and values while the
simulation is playing and the rover is moving:

```bash
ros2 topic info /joint_states
ros2 topic echo --once /joint_states
ros2 topic info /odom
ros2 topic echo --once /odom
ros2 run tf2_ros tf2_echo odom base_link
```

Wheel encoder odometry is dead reckoning and can drift from wheel slip. In the
current launch, RTAB-Map consumes this wheel odometry and uses RGB-D for SLAM
and `map → odom` correction; a separate `rtabmap_odom/rgbd_odometry` node and
`/rtabmap/odom` output are not configured. The mapping guide records this gap
against the visual-odometry requirement and explains how
`/sim/ground_truth/odom` is retained as a reference. See
[Visual SLAM, navigation, and terrain evaluation](mapping.md#wheel-encoder-odometry).

To turn the OAK depth stream into a point cloud, use the rover ROS container image, which includes `depth_image_proc`, then run `ros2 launch cometbot_control pointcloud.launch.py` in a ROS-sourced Humble shell. Do not leave an unneeded point-cloud node running in a second WSL distro: one stale `/oak/depth` subscriber caused major image-publish backpressure during the performance investigation. The launch maps `image_rect` to `/oak/depth`, the node's resolved `/camera_info` topic to `/oak/depth/camera_info`, and publishes `/oak/points`. From the repository root, run `python3 scripts/linux/check_camera_sync.py --seconds 30 --warmup-seconds 2 --target-profile` in the ROS container to measure RGB/depth wall rates, image-stamp rates, exact CameraInfo pairs, payload sizes, and `/clock` RTF against the 1280×800/30 Hz target. Image subscribers use sensor-data QoS by default; `--image-streams none`, `depth`, `rgb`, or `both` isolate receiving paths. The clean Minimal Textured teleop and a 60-second headless RTAB-Map/Nav2 route passed the camera/simulation target. The route had only a small FPS margin, while `/scan` and Nav2 planner rates missed their targets; see [benchmarking](benchmarking.md).

## Joystick-to-Twist mapping

`ros2/cometbot_ws/src/cometbot_control/cometbot_control/teleop_publisher.py` normally subscribes to `/joy` and publishes `/cmd_vel` every 1/20 s. In the optional paired layout it subscribes to `/joy_left` and `/joy_right`, using one device for linear and the other for angular input. `mapping.py` clips selected axes to [-1, 1], applies a radial deadzone, then preserves sign while cubing each value. Single-source input older than 0.5 s produces zero; in paired mode both sources must be fresh. Missing axes also produce zero. Teleop now fails closed until a neutral stick sample has been seen and a configured deadman button is pressed; an unset or missing button index leaves `/cmd_vel` at zero. Verify the device's button ordering before setting `enable_button_index`.

| Setting | Current value | File / effect |
| --- | ---: | --- |
| `linear_axis` | 1 | `config/controller.yaml`; forward/back command in single layout and left device in paired layout |
| `angular_axis` | 3 single; 0 paired | `config/controller.yaml` single default; paired launch overrides to right-device axis 0 |
| `deadzone` | 0.1 | `config/controller.yaml`; suppresses small combined stick movement |
| `joystick_power` | 3 | `config/controller.yaml`; finer control near center |
| `cmd_vel_pub_frequency` | 20 Hz | `config/controller.yaml`; repeated Twist output |
| `enable_button_index` | 0 | `config/controller.yaml`; hold Stadia button 0 to drive after a neutral sample. Verified with live `/joy`, `/cmd_vel`, and `/odom` on December 2. |
| `joy_node.deadzone` | 0.05 | `config/joy.yaml`; driver-side stick filtering before mapping |
| `joy_node.autorepeat_rate` | 20 Hz | `config/joy.yaml`; repeated Joy samples |
| `ROS_DOMAIN_ID` | 0 by default | `.env`, `config/ros.yaml`, Compose and Isaac launcher must agree |
| Middleware | `rmw_fastrtps_cpp` | Docker and Isaac startup select Fast DDS |

The mapping output is a requested velocity pair; actual rover speed depends on the saved graph, wheel contact, physics, and terrain. In the December 2 single-controller test, button 0 with forward/reverse stick input produced nonzero `/cmd_vel`, and rover odometry moved forward from x=0.562 m to 1.522 m, then reversed to -0.265 m. Releasing the button produced zero `/cmd_vel`. The rover coasted roughly 0.32 m during one two-second wall-time zero-command hold after a full-speed input, while simulation was running slowly; establish a safe stopping limit before precision driving. The optional paired-controller layout has not received this physical test.

## Runtime ownership and commands

| Component | Source | Runtime behavior |
| --- | --- | --- |
| ROS image and workspace | `docker/Dockerfile`, `docker/compose.yaml`, `ros2/cometbot_ws` | Builds Humble package in `/workspace`, starts `aiaa_rover_dev` |
| Teleop launch | `ros2/cometbot_ws/src/cometbot_control/launch/teleop.launch.py` | Starts one Joy node or optional left/right Joy nodes, plus `teleop_publisher` |
| Host orchestration | `scripts/windows/start_rover.ps1` | Checks USB/WSL, chooses joystick, starts or reuses container and nodes |
| Isaac ROS environment | `scripts/windows/start_isaac_sim.ps1` | Selects bundled Humble, Fast DDS, ROS domain, and intended scene before Kit starts |
| Legacy container | `cometbot_dev` | Separate prior work; launcher checks for duplicate Joy/teleop processes |

In the repository root, run `.\scripts\windows\start_rover_all.ps1 -Mode Diagnostics` before Start. For a live check from a shell inside the ROS container:

```bash
source /opt/ros/humble/setup.bash
source /workspace/install/setup.bash
ros2 node list
ros2 topic info /joy
ros2 topic info /cmd_vel
ros2 topic echo --once /joy
ros2 topic echo --once /cmd_vel
```

Run the `echo` commands while Isaac is playing and the controller is safely operated. A physical Stadia button-0 forward/reverse test moved the previous Jackal rover, and the December 3 camera session showed one `/joy` publisher/subscriber and one `/cmd_vel` publisher/Isaac subscriber. The Conveyor Rover and paired-controller paths have not had the same physical-controller end-to-end check. An already-running Kit process does not inherit a new ROS domain, renderer, or DDS profile; restart it when testing those settings. A topic name alone is not evidence of command delivery. The dynamic TCP profiles resolve the current Windows and WSL addresses at launch, rather than retaining a fixed old peer.

## If a link fails

| Symptom | First check |
| --- | --- |
| No `/dev/input/jsN` | `usbipd list` on Windows; device attachment and Linux HID support in WSL |
| Joystick visible in WSL, not container | `/dev/input` mount, character-device permission, input group; rerun launcher after attachment |
| `/joy` stays zero | Selected joystick ID, Joy axis numbering, physical controller input |
| `/joy` moves, `/cmd_vel` stays zero | Mapping axis indices, deadzone, freshness timeout, optional button gate |
| `/cmd_vel` has no Isaac subscriber | Press Play; check ROS Bridge, matching domain/middleware, Kit process environment |
| Subscriber exists but rover does not move | Inspect both saved drive graphs, articulation target, wheel joints, physics contact |
| Images/scans/TF absent | Inspect the matching USD graph and sensor prim; see [sensors](sensors.md) |

`ros2 topic info` and message sampling are read-only checks. Coordinate any deliberate nonzero command with the operator when the rover is in a safe scene. The [mapping tests](../ros2/cometbot_ws/src/cometbot_control/test/test_mapping.py) cover pure axis/deadzone behavior; they do not test the Windows-to-Isaac network or wheel contact.
