# Simulation architecture and ownership

The saved `scenes/Rover_Simulation.usd` stage is the simulation source of record. It embeds the LunaLab environment and transferred sensor/control rig, has no `/jackal` prim, and places the Conveyor Rover Chassis render meshes and four articulated wheel links under `/Rover`. The preserved old scene and imported CAD USD are source assets, not runtime composition dependencies. The Windows launcher selects a stage, renderer, and Fast DDS profile; its GUI helper can publish keyboard Twist commands when no other command publisher is present. WSL/Docker runs joystick acquisition and Joy-to-Twist conversion in controller mode. Sand mode adds a separate terrain runtime and needs new-rover acceptance.

```text
Windows USB controller                     Isaac Sim on Windows
       │                                          ↑ /cmd_vel (ROS 2 Bridge)
       ▼                                          │
usbipd → WSL /dev/input/jsN → Docker ROS 2 Humble
                         /joy → teleop_publisher  │
Isaac GUI W/S/A/D + Space → keyboard_drive.py ────┤
                                                  │
USD stage: LunaLab + terrain + Conveyor Rover + sensors + physics + graphs
       ├─ wheel contact / optional sand tile deformation
       ├─ RGB-D, scan, clock, pose and sensor TF → ROS 2
       └─ mapping launch hook: articulation → /joint_states
                                  ↓
                     wheel_odometry → /odom + odom→base_link
```

RTAB-Map consumes the RGB-D stream and wheel `/odom`, then publishes the live
map and its `map → odom` correction. The current launch does not add a separate
RGB-D visual-odometry node; see [the mapping requirement status](interfaces.md#acceptance-criteria-and-current-evidence).

## Source of truth by concern

| Concern | Owner | Important location | Change procedure |
| --- | --- | --- | --- |
| Scene hierarchy and prim transforms | USD | `scenes/Rover_Simulation.usd` | Make a candidate scene; audit paths and external references before promotion |
| Rover articulation, colliders, and graphs | Canonical USD | `/Rover` in `scenes/Rover_Simulation.usd`; original sources in `assets/robots/conveyor_rover/conveyor_rover_chassis.usd` and `scenes/historical/jackal_base_simulation.usd` | Validate wheel joints, contact, and graph payloads in the saved stage |
| Elevation source and offline processing | Source arrays and Python | `assets/terrain/source/`, `terrain/generate.py` | Generate an archive; compare it to the saved mesh before editing a stage |
| Static terrain and placed rocks | USD | `/Lunalab/Terrain/terrain_mesh`, `/package/rock*` | Run `terrain/validate.py` after scene changes |
| Live sand response | Python plus generated USD | `terrain/deformation.py`, `isaac/terrain/sand_runtime.py` | Build and validate a separate sand scene |
| Joystick mapping | ROS package and YAML | `ros2/cometbot_ws/src/cometbot_control/`, `config/joy.yaml`, `config/controller.yaml` | Run mapping tests and check live Joy/Twist values |
| Keyboard mapping | Isaac GUI runtime helper | `isaac/keyboard_drive.py`, started by `isaac/diagnostics/open_scene_on_start.py` | Click Play, stop other `/cmd_vel` publishers, and check W/S/A/D/Space commands in ROS |
| Camera, lidar, TF, and clock publication | USD Action Graphs | `/ActionGraph`, `/Rover/ROS2_Graph/*` | Inspect graph and verify actual messages during Play |
| Camera render mode and ROS transport | Windows launcher plus WSL Compose | `scripts/windows/start_isaac_sim.ps1`, `docker/fastdds_tcp_dynamic_{windows,wsl}.xml`, `docker/compose.yaml` | Test a fresh launch; the USD alone does not choose renderer or DDS transport |
| WSL/Docker and Isaac startup | PowerShell, Compose, Python hook | `scripts/windows/`, `docker/`, `isaac/diagnostics/open_scene_on_start.py` | Use Diagnostics before Start; inspect process environment if Kit is already open |

The YAML files record project settings and parity targets; some geometry and limits are authored in USD and must be checked there. The saved USD remains the only wheel-drive graph; the GUI keyboard helper and ROS teleop/Nav2 processes provide alternative `/cmd_vel` sources. `legacy/archived_scripts/` and the adjacent source archive preserve older approaches; they are not launch dependencies.

For the runtime data contract, see [Published interfaces](interfaces.md): it
records each ROS publisher/subscriber, purpose, launch mode, source file, and
acceptance result. In brief, the USD owns sensor and drive graphs, the mapping
launcher adds wheel joint states in memory, the Isaac GUI helper owns keyboard commands, ROS nodes own joystick teleop/mapping/Nav2,
and the evaluation scripts produce PLY/JSON/PNG artifacts.

## Scene and runtime boundaries

| Boundary | Practical consequence |
| --- | --- |
| Historical candidate versus current scene | Earlier Jackal tests do not prove Conveyor Rover handling. The December 16 saved canonical GUI/WSL run verified ROS routes and 65.2 Kit updates/s over 15 wall seconds; a [handling probe](handling-diagnostic-2026-12-16.md) found a forward stall at a depression despite motion in all commanded directions. |
| Visible mesh versus collision | A surface can render without supporting a wheel. Visibility and collision are separate USD properties. |
| ROS topic versus end-to-end behavior | A publisher proves that a node exists; verify subscribers, a nonzero command, and rover motion separately. |
| Saved USD versus open Kit stage | Isaac may migrate nodes or hold unsaved edits in memory. Inspect or save intentionally before rebuilding or reopening. |
| Headless benchmark versus GUI | Headless frame times measure relative costs; the operator viewport, GPU contention, and controller feel need GUI checks. |

See [scene variants](../scenes/README.md), [ROS flow](ros2.md), and [launch](setup/launch.md).
