# Focused simulation inventory

**Reviewed December 16, 2026.** The maintained scene is the standalone `scenes/Rover_Simulation.usd`. It contains the LunaLab environment and transferred sensor/control rig, has no `/jackal` prim or references to it, and activates the Conveyor Rover Chassis at `/Rover`. The old scene and imported CAD USD are preserved source assets rather than runtime dependencies. The adjacent archive and `legacy/archived_scripts/` retain older work.

| Component | Current source | Status and limit |
| --- | --- | --- |
| Canonical stage | `scenes/Rover_Simulation.usd` | Z-up, 1 m/USD unit, LunaLab terrain and rocks, active `/Rover` articulation |
| CAD visual | `assets/robots/conveyor_rover/conveyor_rover_chassis.usd`, embedded render meshes in `Rover_Simulation.usd` | SolidWorks assembly converted through STEP; original CAD detail retained in five merged render meshes |
| Historical Jackal baseline | `scenes/historical/jackal_base_simulation.usd` | Archived source for comparison; not the launch default |
| Wheel physics | `/Rover/{front,rear}_{left,right}_wheel_link`, `/Rover/base_link/*_wheel` | Four full-detail CAD wheel visuals, sphere colliders, Y-axis revolute joints; 0.155 m radius and 0.58 m physical spacing; 1.5 m effective controller track |
| Chassis physics | `/Rover/base_link`, `/Rover/base_link/CADBodyCollision` | Box contact approximation; provisional 53.092 kg base plus four 0.477 kg wheels; CAD excavator/conveyor visual-only |
| Ground | `/Lunalab/Terrain/terrain_mesh`, `assets/terrain/source/` | 650,000 terrain points and an enabled mesh collider inherited from the preserved layer |
| OAK | `/Rover/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB`, `/ActionGraph` | Saved 1280×800 render product and 30 Hz tick; RGB, depth, and CameraInfo reached a WSL subscriber in a 15-second candidate run |
| Lidar | `/Rover/base_link/laser/Lidar`, `/Rover/ROS2_Graph/LiDARGraph` | `/scan` reached a WSL subscriber; viewport ray and point drawing are enabled in the saved scene |
| TF, odometry, clock | `/Rover/ROS2_Graph/{TFGraph,ClockGraph}` | Authored publishers retained; WSL received pose/clock/TF in a candidate run; mapping hook modifies ownership in memory |
| ROS teleop | `ros2/cometbot_ws/src/cometbot_control`, `config/{joy,controller}.yaml` | `/joy` to `/cmd_vel`; physical controller acceptance on new rover open |
| Mapping/navigation | `ros2/cometbot_ws/src/cometbot_control/launch/`, `config/nav2.yaml` | Wheel odometry configured for 0.155 m radius and provisional 1.5 m effective skid-steer track; full new-rover mapping/Nav2 acceptance open |
| Sand derivative | `terrain/build_sand_scene.py`, `isaac/terrain/sand_runtime.py` | Generates `scenes/Rover_Simulation_SAND_CANDIDATE.usd`; needs separate new-rover rut acceptance |
| Host orchestration | `scripts/windows/`, `docker/` | Default scene selection updated; Windows Isaac and WSL/Docker ROS 2 Humble remain the runtime stack |

December 16 full-GUI runs measured 65.2 Kit updates/s for the saved canonical scene over 15 wall seconds and 50.2 for the historical Jackal over 15 wall seconds in the same CPU PhysX/MBP, Minimal Textured, 1280×800 OAK mode without ROS subscribers. The canonical scene delivered images, CameraInfo, scan, clock, odometry, and TF to WSL/Docker over a separate 15 wall seconds. A real-DEM [handling diagnostic](handling-diagnostic-2026-12-16.md) found a forward stall at a depression and erratic actual wheel speeds under constant joint targets. Full mapping/Nav2 and physical controller acceptance remain open. Historical measurements in [performance analysis](performance-analysis.md) describe the prior Jackal scene unless explicitly identified otherwise.

For current behavior and checks, use [rover](rover.md), [sensors](sensors.md), [interfaces](interfaces.md), [launch](setup/launch.md), and [terrain](terrain.md). `work/` and ROS `build/`, `install/`, and `log/` are generated outputs.
