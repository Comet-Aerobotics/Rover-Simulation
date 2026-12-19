# Isaac Sim Lunar Rover (UTD AIAA / Comet Aerobotics)

A rover simulation connecting the canonical LunaLab USD scene in NVIDIA Isaac Sim 6.1 to ROS 2 Humble in WSL/Docker, with live LLM control via our [Isaac Sim MCP Server fork](https://github.com/coolguy157/isaacsim-mcp-server).

![Historical Jackal viewport on Lunar DEM terrain](docs/media/isaac_sim_viewport.jpg)

The image and the December 4 mapping benchmark below show the previous Jackal scene.

## Highlights

* **Mapping and navigation:** On the historical Jackal scene, RTAB-Map RGB-D mapping, wheel-encoder `/odom`, Nav2, and `W1 → W2 → W3` waypoints completed a 60-second headless 1280×800/30 Hz camera and real-time simulation benchmark (see [Expected Results & Verification](#expected-results--verification) and [benchmarking](docs/benchmarking.md) for throughput and caveats).
* **Terrain evaluation:** Exports the composed terrain mesh and RTAB-Map cloud/mesh, then compares aligned overlap with Chamfer distance and elevation RMSE.
* **One scene of record:** `scenes/Rover_Simulation.usd` contains the Conveyor Rover Chassis in the 1 cm LunaLab terrain, with articulated wheels, OAK camera, lidar, physics, and ROS Action Graphs. The saved stage is standalone and contains no `/jackal` prim or references to it. The previous Jackal baseline is archived at `scenes/historical/jackal_base_simulation.usd`; the source CAD and terrain material are under `assets/`.
* **Control & perception:** Isaac keyboard driving, joystick teleop, or Nav2 publishes `/cmd_vel` to the Isaac drive graph while Isaac publishes rendered RGB and depth on `/oak/*`, VLP-16 LaserScan on `/scan`, and `/clock`. The current Conveyor Rover scene delivered these routes to WSL/Docker; drive handling still needs tuning.

The [published interface contract](docs/interfaces.md) describes every current ROS topic, frame owner, export artifact, implementation path, and acceptance criterion. The [documentation index](docs/README.md) links the in-depth subsystem guides. Every commit must also update the [changelog](CHANGELOG.md) with the problem, affected service, fix, and verification; see [agent instructions](AGENTS.md).

---

## System Architecture

The current simulation has keyboard, joystick, and navigation command modes. Keyboard driving uses W/S for forward/reverse, A/D for turning, and Space to accelerate while held. Joystick teleop uses controller input. Mapping mode uses wheel odometry for `odom → base_link`, RTAB-Map for
`map → odom`, and Nav2 for `/cmd_vel`.
See [published interfaces](docs/interfaces.md) for the topic/frame contract
and [mapping](docs/mapping.md) for launch, SLAM, navigation, and evaluation.

```mermaid
flowchart LR
    DEM["Canonical LunaLab USD terrain"] --> GT["Ground-truth PLY"]
    ISAAC["Isaac Sim: Conveyor Rover + OAK + lidar"] -->|"RGB-D, /scan, /clock"| RTAB["RTAB-Map RGB-D SLAM"]
    ISAAC -->|"/joint_states"| WODOM["wheel_odometry"]
    WODOM -->|"/odom, odom → base_link"| RTAB
    RTAB -->|"/map, map → odom"| NAV["Nav2"]
    WAY["W1 → W2 → W3"] --> NAV
    NAV -->|"/cmd_vel"| ISAAC
    ISAAC -->|"/sim/ground_truth/odom"| EVAL["Evaluation"]
    RTAB -->|"cloud or mesh PLY"| EVAL
    GT --> EVAL
```

---

## Closed-Loop Agentic Testing (Offline SiTL Harness)

The [`agentic/`](agentic/README.md) directory contains an **offline SiTL harness** prototype. Its current CLI runs against deterministic mock stage and motion data; it does not read live USD/PhysX state or publish ROS topics. **Live LLM control of Isaac Sim** via MCP lives in our separate MCP server fork: [`coolguy157/isaacsim-mcp-server`](https://github.com/coolguy157/isaacsim-mcp-server). The offline report can check harness behavior, but it cannot establish physical rover motion, sensor delivery, or Action Graph correctness; see its guide for bridge limitations and [published interface acceptance](docs/interfaces.md).

```mermaid
flowchart LR
    Goal["Task objective"] --> Model["Local LLM or heuristic fallback"]
    Model -->|"Selects a hard-coded tool action"| Harness["Python task harness"]
    Harness -->|"Default: fixture request"| Mock["Mock bridge in agentic/base.py"]
    Mock -->|"Synthetic state"| Assertion["Task-specific assertion"]
    Assertion --> Report["JSON report under work/"]
```

**Historical MCP experiment screenshot (not evidence for the current offline harness):**
![Local LLM MCP Inspection](docs/media/lm_studio_isaac_mcp.png)

```powershell
# Run task passes: drive, onboarding stage audit, or camera sync
py agentic/sitl_harness.py --task drive
py agentic/sitl_harness.py --task onboarding
py agentic/sitl_harness.py --task camera

# Run harness unit and regression tests (passed 5/5 in 0.04s)
py -m pytest tests/test_agentic_harness.py
```
> For `llama.cpp` setup and MCP configuration details, see the **[Agentic SiTL Guide](agentic/README.md)**.

---

## Prerequisites & Environment

> **Why Windows + WSL 2?** NVIDIA Isaac Sim 6.1 runs natively on the Windows host for RTX GPU rendering and PhysX, while ROS 2 Humble and Docker run inside WSL 2 (Ubuntu 22.04), communicating across the host boundary over Fast DDS.

* **Host OS:** Windows 10/11 with WSL 2 (Ubuntu 22.04)
* **GPU:** NVIDIA RTX (Driver 535+)
* **Simulation:** NVIDIA Isaac Sim 6.1
* **Container Runtime:** Docker Desktop with WSL 2 integration
* **ROS 2:** Humble (`rmw_fastrtps_cpp`, Domain 0)
* **Hardware context only:** REV SPARK MAX + USB-to-CAN hardware is not driven by this repository; the configured `/cmd_vel` path targets Isaac Sim.

---

## Quickstart: Running the Simulation

From PowerShell in the repository root:

```powershell
# 1. Inspect WSL, Docker, and USB joystick availability
.\scripts\windows\start_rover_all.ps1 -Mode Diagnostics

# 2. Start/reuse ROS 2 teleop and open the canonical scene in Isaac Sim
.\scripts\windows\start_rover_all.ps1
```

For visual SLAM and Nav2, close Isaac Sim and stop teleop, then use
`.\scripts\windows\start_mapping.ps1`. This mode does not need a joystick.
See the [mapping guide](docs/mapping.md) for TF ownership, checks, waypoints,
and exports.

Once Isaac Sim opens:

1. Click **Play** in Isaac Sim to start the PhysX simulation and ROS 2 bridges. Space is reserved for keyboard acceleration during this GUI session.
2. Drive with the configured gamepad. For keyboard driving, first stop the joystick teleop node with `stop_rover.ps1`, focus the Isaac window, then use W/S, A/D, and hold Space for twice the speed. The keyboard publisher yields whenever another `/cmd_vel` publisher is present.

To launch keyboard driving without a controller, start a fresh GUI session with `.\scripts\windows\start_isaac_sim.ps1`, click **Play**, and use the keys above. See the [launch guide](docs/setup/launch.md) for source ownership and verification.

To stop teleop nodes while leaving Isaac Sim open:
```powershell
.\scripts\windows\stop_rover.ps1
```

---

## Expected Results & Verification

Verify active topic rates and data across the Fast DDS bridge. The canonical
camera is configured for 30 Hz RGB and depth at 1280×800. A 30-second clean
launch of the **previous Jackal scene** with the tested Minimal Textured renderer delivered 38.6 images/s per
stream, 38.8 Isaac updates/s, and 1.286× real-time simulation. The named Conveyor Rover scene delivered RGB/depth, CameraInfo, a scan, `/clock`, `/odom`, and `/tf` to WSL/Docker over 15 wall seconds. A separate 15-second GUI sample measured 65.2 Kit updates/s, above a same-mode 50.2 updates/s historical Jackal baseline. A real-terrain drive check moved in all four commanded directions, but a [time-series diagnostic](docs/handling-diagnostic-2026-12-16.md) found a forward stall at a depression and erratic actual wheel speeds. Unsaved solver, motor-limit, drive-gain, and compliant-contact trials did not clear the stall; the mechanical lead confirms fixed wheel mounts, while loaded tire radius, mass distribution, and motor limits still need measurement. Full RTX
Real-Time appearance remains available with `-RenderMode RealTime` but did not
meet the target consistently in historical fresh-launch measurements. A December 18 live GUI check restored clean lit Rover imagery by keeping Minimal mode 2 and selecting DLAA for RealTime. See [live lighting switches](docs/setup/launch.md) and [performance analysis](docs/performance-analysis.md); the edited launch hook has not yet had a fresh-launch image check.

| Stream / Topic | Expected Rate | Expected Data | Verification Command |
| :--- | :--- | :--- | :--- |
| `/scan` | 10 Hz sensor rotation target | 360° laser scan ranges (VLP-16) | `ros2 topic hz /scan` |
| `/oak/rgb/image_raw` | 30 Hz wall delivery target | 1280×800 RGB image target | `ros2 topic hz /oak/rgb/image_raw` |
| `/oak/depth` | 30 Hz wall delivery target | 1280×800 depth image target | `ros2 topic hz /oak/depth` |
| `/clock` | During Play | Simulation time | `ros2 topic echo --once /clock` |
| `/cmd_vel` $\to$ Articulation | Real-time | Joint motion on four wheel prims | Inspect Isaac Sim viewport |
| `/tf` | During Play | Transforms; mapping mode has `wheel_odometry` publish `odom` $\to$ `base_link` and RTAB-Map publish `map` $\to$ `odom` | `ros2 run tf2_ros tf2_echo odom base_link` |

The topic list above is a quick check; it does not cover mode-specific owners,
frames, optional outputs, or current acceptance limits. See the
[published-interface catalog](docs/interfaces.md) before evaluating a stream.

### Measured Performance & Caveats

Historical **Jackal scene** benchmarks on **NVIDIA RTX A4000 (16 GB VRAM)**, Isaac Sim 6.1, Windows 11 + WSL 2 Ubuntu 22.04 (`rmw_fastrtps_cpp`). These figures are not acceptance of `Rover_Simulation.usd`:

* **Physics backend:** Switched from GPU dynamics (12.3–14.9 FPS against the 1.3M-triangle terrain) to **CPU dynamics + MBP broadphase** as the scene and launcher default.
* **Full-GUI Kit (real-time rendering):** **~45 FPS** (**40.0–44.7 FPS** with 10 Hz OAK enabled); **56.0–61.7 FPS** with `-NoOak` (or **57.0–57.7 FPS** with `useFastMode=false`).
* **Headless powered sand:** **63–69 FPS** (14.5–15.8 ms/frame) with 10 Hz OAK, 10 Hz lidar, and single drive graph.
* **1280×800/30 Hz Nav2 + RTAB-Map headless benchmark:** **30.21 Kit FPS** while routing; `/scan` delivered ~5 wall Hz against its 10 Hz target, Nav2 logged planner-rate warnings, OAK depth is idealized renderer depth (not stereo matching), and a distinct RTAB-Map visual-odometry node is not currently launched. RGB error in terrain evaluation is conditional because the current reference terrain has no calibrated vertex colors. See [Benchmarking](docs/benchmarking.md), [Performance Analysis](docs/performance-analysis.md), and [Known Issues](docs/known-issues.md).

### Visual Verification

**Point Cloud & Camera Synchronization Diagnostics:**
![ROS 2 Camera Sync Warning](docs/media/ros2_camera_sync_warning.jpg)

---

## Hands-On Onboarding ("Try It Yourself")

For a guided walkthrough, explore the **[Onboarding Lessons](lessons/README.md)**:
* **[Lesson 01: OpenUSD Scene Composition & PhysX Dynamics](lessons/01_sim_environment.md)**
* **[Lesson 02: ROS 2 Bridging & Dual-Target Autonomy](lessons/02_ros2_teleop.md)**
* **[Lesson 03: Closed-Loop Agentic Testing (SiTL)](lessons/03_agentic_testing.md)**

### Quick Exercises
1. **Drive Parameter Assertion:** Open `agentic/tasks/wheel_motion.py`, change `min_displacement_expected` from `0.15` to `2.0`, and run `py agentic/sitl_harness.py --task drive`. Observe how the test fails on iteration 1 and how the harness returns the displacement deficit to the model for self-healing.
2. **Camera Desync Resolution:** In a ROS-sourced Humble shell, run `ros2 launch cometbot_control pointcloud.launch.py`, then `python3 scripts/linux/check_camera_sync.py --seconds 30 --warmup-seconds 2 --target-profile` from the repository root to measure 1280×800 RGB/depth delivery, CameraInfo pairing, and `/clock` real-time factor. The agentic harness uses mock camera state by default and cannot verify this stream.

### Knowledge Check
* *Why must the terrain collider use `physics:approximation = "none"` instead of a convex hull?*  
  *(Answer: A convex hull wraps outer vertices, bridging craters and causing the rover to float above depressions. Triangle mesh contact allows wheels to track exact terrain contours.)*
* *What caused the historical `[PointCloudXyzNode] Topics '/oak/depth' and '/camera_info' do not appear to be synchronized` warning?*
  *(Answer: The old consumer used the wrong CameraInfo name, and the reported window contained zero depth images. The current graph uses `/oak/depth` and `/oak/depth/camera_info`; inspect message counts and exact header pairs before attributing a new warning to timestamp drift.)*

---

## Learner Feedback & Usability Log

To ensure this repository serves as an effective learning resource, we tested the quickstart cold with student engineers and interns. Key improvements made from learner feedback:
1. **Controller access:** The launcher now checks selected WSL controller devices and container access. This repository does not install a keyboard teleop fallback; see the [remote controller guide](docs/setup/remote-controller.md) for supported input setup.
2. **WSL Device Permissions:** Fixed `/dev/input/js0` permissions inside Docker containers on Windows/WSL 2 to eliminate joystick bind errors.
3. **Isaac Sim Play Cue:** Clarified that Isaac Sim's timeline must be running (**Play** button active) for Action Graph subscribers to receive commands.

---

## Troubleshooting

| Symptom | First Check | Resolution |
| :--- | :--- | :--- |
| **Rover does not move on `/cmd_vel`** | Isaac Sim is paused | Click **Play** in Isaac Sim; confirm `ROS_DOMAIN_ID=0` matches across host and Docker. |
| **No gamepad detected** | WSL 2 controller node missing | Run `start_rover_all.ps1 -Mode Diagnostics`, then follow [remote controller setup](docs/setup/remote-controller.md); this repository does not install keyboard teleop. |
| **Lidar `/scan` topic empty** | Sensor Action Graph disabled | Inspect `/Rover/ROS2_Graph/LiDARGraph` in Isaac Sim. |
| **Images absent or wrong** | Camera render product uncomposed | Check OAK camera prim `/Rover/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB` and the `/ActionGraph` render product against the active launch resolution; the acceptance target is 1280×800. |

---

## Subsystem Reference

| Need | Read first | Authoritative file or prim |
| :--- | :--- | :--- |
| Scene layout, ownership, and variants | [Architecture](docs/architecture.md), [scenes](scenes/README.md) | Saved USD stage |
| Elevation, rocks, contact, and sand ruts | [Terrain](docs/terrain.md), [environment](docs/environment.md) | `config/terrain.yaml`, `/Lunalab/Terrain/terrain_mesh` |
| Rover mass, wheels, and drive mechanics | [Rover](docs/rover.md), [Action Graphs](docs/isaac/action-graph.md) | `/Rover`, `/Rover/ActionGraph` in USD |
| RGB/depth, lidar, TF, and clock | [Sensors](docs/sensors.md) | Camera/lidar prims and USD graphs |
| Visual SLAM, Nav2, waypoints, and terrain metrics | [Mapping](docs/mapping.md) | `mapping.launch.py`, `navigation.launch.py`, `evaluation/` |
| Controller mapping and ROS topics | [ROS 2](docs/ros2.md) | `config/{joy,controller,ros}.yaml`, `cometbot_control` |
| Startup and shutdown | [Launch guide](docs/setup/launch.md), [Windows scripts](scripts/windows/README.md) | `scripts/windows/` |
| Tests and performance benchmarks | [Tests](tests/README.md), [performance](docs/performance-analysis.md), [known issues](docs/known-issues.md) | Validators and recorded measurements |
