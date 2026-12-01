# Focused simulation inventory

**Reviewed December 1, 2026.** `scenes/CAMERASYNCSSMOETIMES.usd` is the only tracked scene. It now authors the user's measured 55 kg rover mass. The adjacent archive and `legacy/archived_scripts/` preserve earlier sources.

## Runtime components

| Component | Active source | Current saved or observed state |
| --- | --- | --- |
| Canonical stage | `scenes/CAMERASYNCSSMOETIMES.usd` | Z-up, 1 m/USD unit; local VLP-16 Jackal, corrected terrain DEM, placed-rock colliders |
| Ground | `/Lunalab/Terrain/terrain_mesh`, source DEM and `config/terrain.yaml` | 650,000 points, 1,296,702 triangles, enabled static triangle-mesh collider |
| Sand derivative | Optional generated `scenes/CAMERASYNCSSMOETIMES_SAND_CANDIDATE.usd` | Builder copies the canonical scene and creates 176 visible/colliding tiles |
| Rover | `/jackal`, referenced `assets/robots/jackal/ros2_jackal_PhysX_vlp16.usd` | Four wheel revolute joints; the scene now authors 53.092 kg on the base plus four 0.477 kg wheels, matching the user's measured 55 kg total |
| Drive graphs | `/jackal/ActionGraph`, imported `/jackal/ROS2_Graph/DriveGraph` | The scene controller is active with radius/distance 0.098/0.3755 m; the imported standalone graph is inactive in composed rover scenes |
| OAK camera | `/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB`, `/ActionGraph` | 640 × 400 RGB/depth graph publishes `/oak/rgb/image_raw`, `/oak/depth`, and matching CameraInfo |
| VLP-16 lidar | `/jackal/base_link/laser/Lidar`, `LiDARGraph` | 360° field of view, viewport draw lines/points enabled, `/scan` publisher graph |
| Pose/time graphs | `TFGraph`, `ClockGraph`, `/ROS2_Connection_Test` | `/odom` and `/clock` authored; mapping launch moves Isaac pose odometry to `/sim/ground_truth/odom`; `wheel_odometry` owns `odom → base_link`, and RTAB-Map owns `map → odom` |
| ROS teleop | `ros2/cometbot_ws/src/cometbot_control`, `config/{joy,controller}.yaml` | Humble `joy_node` and `teleop_publisher` in `aiaa_rover_dev`; `/joy` to `/cmd_vel` |
| ROS mapping/navigation | `mapping.launch.py`, `navigation.launch.py`, `fixed_trajectory.py`, `config/nav2.yaml`, `config/waypoints.yaml` | Canonical headless run produced `/map` and `/rtabmap/cloud_map`; Nav2 completed W1→W2→W3; a separate visual-odometry node is not launched; planner/controller cadence and progress-recovery quality remain open |
| Evaluation | `evaluation/` and `scripts/linux/export_rtabmap_mesh.sh` | World-frame terrain PLY, reconstructed cloud/mesh export, Chamfer and elevation metrics |
| Host orchestration | `scripts/windows/`, `docker/` | WSL Docker context, USB/IP joystick selection, scene launch, opt-in sand runtime |
| Lab assets | `assets/environments/lunalab/` | Room geometry, materials, seven placed rock convex-hull colliders, six ceiling lights and projector light |

The canonical terrain audit reports 650,000 vertices, 1,296,702 triangles, one enabled triangle-mesh ground collider, and seven placed rock colliders. The authoritative topic/frame/artifact list, implementation map, and criterion status is in [published interfaces](interfaces.md). See [performance analysis](performance-analysis.md) for historical timing comparisons.

## Evidence and open acceptance

| Behavior | Evidence | Limit |
| --- | --- | --- |
| Canonical visual scene | Opened/rendered and structurally audited in Isaac Sim 6.1 | GUI handling and long-duration contact are not established |
| Canonical mass and drive | Saved total is 55 kg; headless CPU ROS Twist moved 1.392 m in 3 simulated seconds | Center of mass, inertia, settling, GUI handling, and prolonged contact remain open |
| ROS sensor delivery | Canonical headless run received RGB, depth, matching CameraInfo, scan, clock, and TF; a WSL Humble point-cloud node produced a 640-column `/oak/points` message | Sustained camera cadence and RGB appearance still need review |
| Sand repair | Headless CPU and GPU ROS drives formed ~3 cm ruts with previous coefficients while maintaining RGB/depth/scan cadence; a later direct-wheel headless drive with shallow defaults formed a 7.7 mm rut and reset to baseline on Stop | GUI appearance, controller feel, repeated ROS/sensor benchmark, and soil calibration remain open |
| Lidar overlay | Saved asset has `drawLines` and `drawPoints` enabled | Needs visual confirmation after scene reload |
| Performance | Controlled headless tests identified GPU physics/contact and camera rendering costs | Operator GUI FPS cannot be inferred directly from those numbers |

For detailed variables, use [terrain](terrain.md), [rover](rover.md), [sensors](sensors.md), [ROS 2](ros2.md), [mapping](mapping.md), [environment](environment.md), and [known issues](known-issues.md). `work/` and ROS `build/`, `install/`, and `log/` are generated outputs, not authoritative source files.
