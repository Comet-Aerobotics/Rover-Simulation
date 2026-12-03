# Simulation architecture and ownership

The saved USD stage is the center of the simulation. It composes the LunaLab environment, terrain, local Jackal asset, physics scene, cameras, lidar, render products, lights, and OmniGraph Action Graphs. The Windows launcher selects a stage, the Minimal Textured or full RTX renderer, and the Windows Fast DDS profile; it does not regenerate the robot or its graphs. WSL/Docker runs joystick acquisition and Joy-to-Twist conversion with the matching dynamic TCP data/UDP discovery profile. Sand mode adds a runtime that changes terrain tile geometry while Isaac Sim plays.

```text
Windows USB controller                     Isaac Sim on Windows
       │                                          ↑ /cmd_vel (ROS 2 Bridge)
       ▼                                          │
usbipd → WSL /dev/input/jsN → Docker ROS 2 Humble
                         /joy → teleop_publisher  │
                                                  │
USD stage: LunaLab + terrain + Jackal + sensors + physics + graphs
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
| Scene hierarchy and prim transforms | USD | `scenes/CAMERASYNCSSMOETIMES.usd` | Make a candidate scene; inspect composed references before promotion |
| Rover articulation, colliders, and graphs | USD plus referenced Jackal asset | `/jackal`, `assets/robots/jackal/` | Validate wheel joints and graph connections in the composed stage |
| Elevation source and offline processing | Source arrays and Python | `assets/terrain/source/`, `terrain/generate.py` | Generate an archive; compare it to the saved mesh before editing a stage |
| Static terrain and placed rocks | USD | `/Lunalab/Terrain/terrain_mesh`, `/package/rock*` | Run `terrain/validate.py` after scene changes |
| Live sand response | Python plus generated USD | `terrain/deformation.py`, `isaac/terrain/sand_runtime.py` | Build and validate a separate sand scene |
| Joystick mapping | ROS package and YAML | `ros2/cometbot_ws/src/cometbot_control/`, `config/joy.yaml`, `config/controller.yaml` | Run mapping tests and check live Joy/Twist values |
| Camera, lidar, TF, and clock publication | USD Action Graphs | `/ActionGraph`, `/jackal/ROS2_Graph/*` | Inspect graph and verify actual messages during Play |
| Camera render mode and ROS transport | Windows launcher plus WSL Compose | `scripts/windows/start_isaac_sim.ps1`, `docker/fastdds_tcp_dynamic_{windows,wsl}.xml`, `docker/compose.yaml` | Test a fresh launch; the USD alone does not choose renderer or DDS transport |
| WSL/Docker and Isaac startup | PowerShell, Compose, Python hook | `scripts/windows/`, `docker/`, `isaac/diagnostics/open_scene_on_start.py` | Use Diagnostics before Start; inspect process environment if Kit is already open |

The YAML files record project settings and parity targets; some geometry and limits are authored in USD and must be checked there. There is no second project-owned graph or controller implementation outside the saved USD. `legacy/archived_scripts/` and the adjacent source archive preserve older approaches; they are not launch dependencies.

For the runtime data contract, see [Published interfaces](interfaces.md): it
records each ROS publisher/subscriber, purpose, launch mode, source file, and
acceptance result. In brief, the USD owns sensor and drive graphs, the mapping
launcher adds wheel joint states in memory, ROS nodes own teleop/mapping/Nav2,
and the evaluation scripts produce PLY/JSON/PNG artifacts.

## Scene and runtime boundaries

| Boundary | Practical consequence |
| --- | --- |
| Historical candidate versus current scene | Earlier candidate tests alone did not prove canonical handling. The canonical scene has since passed a physical Stadia forward/reverse check; record the scene and revision in new reports. |
| Visible mesh versus collision | A surface can render without supporting a wheel. Visibility and collision are separate USD properties. |
| ROS topic versus end-to-end behavior | A publisher proves that a node exists; verify subscribers, a nonzero command, and rover motion separately. |
| Saved USD versus open Kit stage | Isaac may migrate nodes or hold unsaved edits in memory. Inspect or save intentionally before rebuilding or reopening. |
| Headless benchmark versus GUI | Headless frame times measure relative costs; the operator viewport, GPU contention, and controller feel need GUI checks. |

See [scene variants](../scenes/README.md), [ROS flow](ros2.md), and [launch](setup/launch.md).
