# Cameras, lidar, and robot state outputs

Sensors are prims in the saved canonical USD. Action Graph nodes create render products or read sensor/pose data and publish ROS 2 messages during playback. A visible camera or lidar model alone does not prove that a ROS topic is publishing useful data; topic delivery and image content depend on the running stage and bridge.

The [published interface contract](interfaces.md) lists every sensor, timing,
and frame output with its ROS type, owner, purpose, implementation file, and
recorded acceptance status. This guide explains the physical model represented
by the simulated streams and the limits of that model.

## OAK-style RGB and depth camera

**OAK** is Luxonis's OpenCV AI Kit camera family. An actual OAK-D Pro combines a color camera with two monochrome stereo cameras; its processor matches left/right image features to estimate depth. The Pro infrared dot projector adds texture to plain surfaces such as a floor, and its IR flood illumination helps in low light. OAK hardware can also run vision models on-device through DepthAI and report motion from an integrated IMU. Those hardware capabilities are described in the [Luxonis overview](https://docs.luxonis.com/overview), [depth guide](https://docs.luxonis.com/hardware/platform/features/depth), and [OAK-D Pro comparison](https://docs.luxonis.com/hardware/platform/comparison/vs-realsense).

On a rover, RGB can support visual inspection, object detection, and terrain classification. Depth gives a range for many image pixels, enabling obstacle geometry, local 3D mapping, and checks on a path ahead; RGB plus depth can assign color to 3D points. CameraInfo carries the projection parameters needed to turn image pixels into rays, and TF places those rays relative to the rover. These are potential consumers of the streams, not autonomous behaviors supplied by the current graph. The VLP-16 lidar is a separate range sensor with a `/scan` publisher and viewport ray/point display. Controller commands and wheel response do not require the OAK image streams.

| Item | Saved value or path | Use and limit |
| --- | --- | --- |
| Camera prim | `/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB` | Camera attached to the rover enclosure |
| Active camera graph | `/ActionGraph` | Creates a configurable render product (640 × 400 by default) and publishes RGB, depth, and camera info |
| RGB image | `/oak/rgb/image_raw` | `sensor_msgs/msg/Image`; inspect pixels and timestamps, not topic existence alone |
| Depth image | `/oak/depth` | `sensor_msgs/msg/Image`; inspect encoding, units, and invalid pixels in the consumer |
| Camera info | `/oak/rgb/camera_info` and `/oak/depth/camera_info` | Separate graph nodes; compare intrinsics and frame IDs with the chosen image stream |
| Frame ID | `oak_d_optical_frame` | Authored on camera publisher nodes; verify it connects to the robot TF tree |
| Clipping range | 0.05–1000 m | Geometry outside the range does not render into this camera |
| Authored lens values | Focal length about 23.9075; horizontal aperture 19.2; vertical aperture 12.0 | USD camera parameters, not a physical calibration certificate |

The stage also contains two infrared camera prims under `camera_link`, a `third_person` camera, three fixed `/World/Cameras/*` views, and a second authored 640 × 480 render product aimed at the OAK RGB camera. The active ROS2 image helpers use the separate configurable product under `/ActionGraph` (320 × 200 in the local launch). The additional product is not referenced by that graph; a brief live toggle did not show a repeatable cadence improvement. A legacy camera-info helper is disabled. Camera-info calibration has not been checked against hardware.

This simulation currently models an OAK-like **output interface**, not the OAK-D Pro's complete sensing process. The active graph renders one rover-mounted camera viewpoint and derives RGB and depth images from Isaac Sim's scene renderer; it does not stereo-match the two infrared prims, project IR dots, model low-texture depth failures, emulate the onboard DepthAI processor, or publish an OAK IMU stream. Rendered depth is therefore an idealized geometry measurement, not a validated prediction of real OAK stereo accuracy on sand. The camera model and CameraInfo still require content and calibration acceptance before using them for physical sensor validation.

The launcher sets the OAK prim's `omni:sensor:tickRate` to 10 Hz in memory unless `ROVER_OAK_TICK_RATE_HZ` selects another rate. `ROVER_OAK_RESOLUTION` sets the render-product size (default `640x400`); the helper scales `fx`, `fy`, `cx`, `cy`, and the CameraInfo image size to stay consistent. A fresh no-mapping 320×200 helper isolation measured RTF 2.333 with both image helpers disabled, 0.130 with depth only, 0.190 with RGB only, and 0.093 with both enabled. Image/CameraInfo pairs were exact in those samples; CameraInfo remained at 10 Hz, while image stamps stayed at 5.38–7.14 Hz. With both helpers active, WSL image-topic subscribers further reduced RTF from 0.296 to 0.058 in adjacent windows. A temporary best-effort QoS profile did not remove the receiver-associated slowdown. Tracy identified long image-publisher worker and wait-for-previous-publish zones; the GPU was not saturated and a Kit thread used about one full core. This confirms the image-helper/publisher path is the bottleneck, with extra cost when image data is consumed over WSL. The exact cost split among rendering, GPU readback, ROS serialization, and DDS/network transport remains open. The local ignored `.env` selects 320×200 for fresh launches. For fast controller use, `-NoOak` disables the active OAK graph before Play; image and camera-info streams then stop, while lidar, TF, clock, and driving remain. See the [acceptance record](acceptance-2026-12-01.md) and [performance analysis](performance-analysis.md).

## VLP-16 lidar and visualization

| Item | Saved value or path | Use and limit |
| --- | --- | --- |
| Lidar prim | `/jackal/base_link/laser/Lidar` | Enabled PhysX lidar on the rover |
| Publish graph | `/jackal/ROS2_Graph/LiDARGraph` | Reads lidar beams and publishes `sensor_msgs/msg/LaserScan` on `/scan` |
| Horizontal field of view / resolution | 360° / about 0.4° | Saved sensor configuration |
| Vertical field of view / resolution | 40° / about 2.7° | Saved sensor configuration; `/scan` is still a 2D ROS message |
| Rotation rate | 10 Hz | Shared asset setting; a full 900-range scan was received with `scan_time = 0.1 s` |
| Viewport display | `drawLines = true`, `drawPoints = true` | Controls visible rays/hits; separate from `/scan` delivery |

The shared Jackal lidar USD was edited to enable ray and point drawing. Reload the stage after saving unrelated edits to see those asset settings. An actual `/scan` message reached WSL; the current viewport appearance still needs direct GUI acceptance. This repository does not document an active lidar point-cloud publisher.

## TF, odometry, and simulation clock

| Graph | Data path | Check |
| --- | --- | --- |
| `/jackal/ROS2_Graph/TFGraph` | Pose-derived `/odom` and transforms in normal mode; `/sim/ground_truth/odom` without Isaac's raw odom TF in mapping mode | Inspect frame names and continuity |
| `/jackal/ROS2_Graph/ClockGraph` | Simulation time → `/clock` | Verify it advances only during Play |
| `/ROS2_Connection_Test` | Connection-test clock → `/isaac_test_clock` | Does not publish a second `/clock` |

A prior `/tf` sample contained laser and camera frames despite earlier PoseTree warnings. The mapping launch adds `base_link → oak_d_optical_frame` from the canonical camera mount. Verify the full TF tree during a drive. Camera and lidar graphs also depend on the ROS 2 Bridge, matching domain/middleware, and a playing timeline. See [mapping](mapping.md) for TF ownership.

In mapping mode, `/joint_states` feeds the wheel encoder node, which owns
`/odom` and `odom → base_link`; Isaac's pose-derived reference is published as
`/sim/ground_truth/odom`. See [Wheel encoder odometry](mapping.md#wheel-encoder-odometry)
for the wheel geometry, ownership split, and live verification commands.

## Practical acceptance sequence

1. Start the intended scene, press **Play**, and confirm the ROS 2 Bridge loaded. Record the exact scene and domain.
2. In the ROS container, inspect `ros2 topic info /oak/rgb/image_raw`, `/oak/depth`, `/scan`, `/tf`, and `/clock`. A topic with a publisher is only a wiring check.
3. Receive a real image and scan. Check image dimensions/content, depth encoding, scan range array, timestamps, and frame IDs. Compare the camera image against a visible landmark.
4. Move the rover gently. Confirm the camera view and laser/TF frames change with it, and compare the viewport ray/point overlay with `/scan` separately.
5. If frames stop during sand updates, verify that the scene was built with visible collision tiles and the runtime printed `AIAA_SAND_READY`; see [terrain](terrain.md).

For graph ownership and helper node names, use [Action Graphs](isaac/action-graph.md). For current acceptance limits, use [known issues](known-issues.md).
