# Launch, scene selection, and shutdown

The teleop entry point is `scripts/windows/start_rover_all.ps1`, a short wrapper around `start_rover.ps1`. Visual SLAM and Nav2 use `scripts/windows/start_mapping.ps1`. Both use the simulation-only ROS container and, if needed, Isaac Sim; neither launches physical CAN/micro-ROS hardware. Use PowerShell from the repository root for the commands below.

The [interface contract](../interfaces.md) shows which topics each mode
publishes, the active owner, and the downstream consumers. Select one mode
before launch: keyboard driving, joystick teleop, or Nav2 owns `/cmd_vel`.

## Choose a mode

| Command | Result |
| --- | --- |
| `.\scripts\windows\start_rover_all.ps1 -Mode Diagnostics` | Checks WSL, Docker context, USB/joystick visibility, container and ROS state; does not start teleop |
| `.\scripts\windows\start_rover_all.ps1` | Starts or reuses ROS container/teleop, and opens the canonical USD if Kit is closed |
| `.\scripts\windows\start_isaac_sim.ps1` | Opens the canonical scene with GUI keyboard driving, without requiring a controller or ROS container |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation` | Uses the generated sand derivative of the canonical scene with CPU physics and attaches live rut runtime when starting a fresh Kit process |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation -NoOak` | Fast teleop: preserves driving, sand, lidar, TF, and clock while disabling OAK RGB/depth/CameraInfo publication |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation -GpuPhysics` | Comparison run with GPU dynamics and GPU broadphase |
| `.\scripts\windows\start_mapping.ps1` | Builds the ROS image and opens the canonical scene for wheel-odometry-backed RTAB-Map RGB-D SLAM and Nav2; no joystick required |
| `.\scripts\windows\start_mapping.ps1 -NoNav2` | Same mapping launch without Nav2 |
| `.\scripts\windows\start_mapping.ps1 -Headless -Mcp -MappingDatabase /tmp/rtabmap_benchmark.db` | Starts a headless, MCP-controlled full-stack benchmark with an isolated mapping database; add `-Tracy` only for profiling |
| `.\scripts\windows\run_demo_mapping.ps1` | Optional RTAB-Map/Nav2 demo windows and Foxglove bridge; uses the rover container's resolved dynamic TCP DDS profile and rejects duplicate mapping launches |
| `.\scripts\windows\stop_mapping.ps1` | Signals the mapping and Nav2 launch processes for a clean RTAB-Map database close |
| `.\scripts\windows\stop_rover.ps1` | Signals this project's Joy/teleop processes; keeps container and Isaac Sim open |

On a normal start, the Isaac launcher selects `scenes/Rover_Simulation.usd` directly. It contains the articulated Conveyor Rover Chassis and has no `/jackal` prim. An explicit `-Scene` selects another file; the previous Jackal baseline is `scenes/historical/jackal_base_simulation.usd`. The `-SandDeformation` switch selects the generated `scenes/Rover_Simulation_SAND_CANDIDATE.usd`; rebuild and verify that derivative for the new rover before relying on rut behavior. See [terrain](../terrain.md) and the [scene README](../../scenes/README.md).

The saved canonical scene and launcher default to a 1280×800 OAK render product at a 30 Hz simulation-time tick. The launch helper scales the OpenCV pinhole intrinsics when another resolution is requested. Windows and WSL use UDP discovery with dynamic TCP data transport by default; this is needed for reliable full-size image delivery across the host boundary. The renderer defaults to `MinimalTextured` whether OAK is enabled or disabled. `start_isaac_sim.ps1 -RenderMode RealTime` or `ROVER_RENDER_MODE=RealTime` explicitly selects lit RTX Real-Time 2.0 with AA mode 4 (DLAA). The launch hook keeps `/rtx/minimal/mode=2` in either renderer mode; setting it to 0 made the RealTime viewport black in the December 18 live GUI check. The launcher leaves an already-running Kit process unchanged.

To switch the open Isaac GUI without restarting or saving the USD, open **Window → Script Editor** and run either snippet. The change applies to the current Kit session and its active viewport; it does not edit the scene lights.

```python
# Basic lighting: textured diffuse preview.
import carb
s = carb.settings.get_settings()
s.set("/rtx/minimal/mode", 2)
s.set("/rtx/post/aa/op", 3)
s.set("/rtx/rendermode", "MinimalRendering")
```

```python
# Regular lighting: RTX Real-Time 2.0 with DLAA.
import carb
s = carb.settings.get_settings()
s.set("/rtx/minimal/mode", 2)
s.set("/rtx/post/aa/op", 4)
s.set("/rtx/rendermode", "RealTimePathTracing")
```

Allow a few seconds for the frame to settle after switching. On December 18, both directions produced visible rover captures in the existing Isaac Sim 6.1 GUI. The edited launch hook has not yet been checked in a fresh process. See [performance analysis](../performance-analysis.md) for dated throughput conditions; the image-quality check is separate from an FPS acceptance test.

The green ray fan, when visible, is the lidar's debug drawing rather than a lighting effect. For a clear viewport, run this separately in the Script Editor; it changes only the current session. Set the two values to `True` to show the rays and hit points again. The lidar's `/scan` publisher is independent of this drawing.

```python
import omni.usd
stage = omni.usd.get_context().get_stage()
stage.SetEditTarget(stage.GetSessionLayer())
lidar = stage.GetPrimAtPath("/Rover/base_link/laser/Lidar")
lidar.GetAttribute("drawLines").Set(False)
lidar.GetAttribute("drawPoints").Set(False)
```

Interactive Kit launches install `isaac/keyboard_drive.py` as a runtime helper. Click **Play**, focus the Isaac window, and use **W/S** for forward/reverse and **A/D** for left/right turning. Hold **Space** with W or S to double the requested linear speed; Space alone sends no motion. Normal requests are 0.15 m/s and 0.35 rad/s; accelerated linear requests are 0.30 m/s. Releasing the keys, pausing, or switching away from Isaac sends zero velocity. The helper temporarily removes Isaac's Space Play/Pause shortcut, so use the Play/Pause toolbar controls. It creates a `/cmd_vel` publisher only while driving and refuses to drive when joystick teleop or Nav2 already publishes that topic. To switch an existing joystick session to keyboard, run `.\scripts\windows\stop_rover.ps1`; the helper then becomes available in the already-open Kit session. For a keyboard-only fresh launch, run `.\scripts\windows\start_isaac_sim.ps1` directly; no USB controller or ROS container is needed. Headless launches do not install the keyboard helper.

For repository MCP control, launch a fresh Kit process with `start_isaac_sim.ps1 -Mcp` (or set `ROVER_MCP_ENABLED=1` in the local ignored `.env`). The launcher loads the sibling `isaacsim-mcp-server` extension and starts its HTTP server if needed. `scripts/diagnostics/isaac_mcp_call.py` lists and invokes MCP tools from the server's Python environment. `-Tracy` adds NVIDIA's profiler startup flags for an isolated diagnostic launch; it does not automatically capture a trace. Save the stage before closing a running Kit process to change these startup options.

The canonical scene authors CPU dynamics with MBP broadphase, so directly opening it uses CPU physics. The launch helper also selects CPU physics by default and prints `AIAA_PHYSICS_MODE cpu_dynamics=True broadphase=MBP`. Use `-GpuPhysics` for one GPU comparison run or set `ROVER_CPU_PHYSICS=0` in `.env`; the launcher override changes the mode in memory for that process. The existing `-CpuPhysics` switch is still accepted for explicit CPU selection. Do not pass both switches. In CPU sand mode, visible ruts update at the configured interval, while a collider beneath a wheel is rebuilt after that wheel clears the tile. This avoids the steering loss measured when CPU physics repeatedly replaced a contacted tile; physical contact with a new rut is therefore delayed until the tile is clear.

On a fresh launch, the helper sets the OAK sensor rate to 30 Hz by default (`ROVER_OAK_TICK_RATE_HZ=0` keeps the scene's saved cadence). The canonical scene contains one active drive graph for `/Rover`. For fast teleop, `-NoOak` or `ROVER_OAK_ENABLED=0` disables the OAK render and ROS image graph for that launch. Re-enable it for RGB, depth, or CameraInfo work. The [performance analysis](../performance-analysis.md) records historical Jackal runs; the December 16 Conveyor Rover GUI/WSL route probe is described in [rover verification](../rover.md).

Mapping uses a fresh Kit process and a separate ROS launch. `-VisualOdom` leaves Isaac's `/clock` and sensors active, moves its pose-derived odometry to `/sim/ground_truth/odom`, and disables Isaac's raw `odom → base_link` TF so the wheel encoder node can publish it. `start_mapping.ps1` also avoids starting teleop, since Nav2 owns `/cmd_vel` in that mode. The current ROS launch does not start a separate RGB-D visual-odometry node; see the [mapping guide](../mapping.md) for the implemented path, this requirement gap, validation, waypoints, and exports.

For repeatable Kit, camera, ROS, GPU, and Tracy measurements, follow the
[benchmarking guide](../benchmarking.md). Normal FPS runs should omit `-Tracy`.

## Start sequence and what each check proves

1. The script reads `.env`, wakes the chosen Ubuntu WSL distro, and queries Docker **inside WSL**. The Windows Docker CLI may point at another context.
2. On Start, it checks local USB devices and discovers online Tailscale peers exporting USB/IP devices, then enumerates `/dev/input/jsN` in WSL. It asks which host/device to use when multiple choices are available and saves the selection in the local, ignored `.env`; no machine-specific settings need to be committed. If more than one joystick is present, Start can select one or a split-controller pair. The chosen node(s) are checked for readability inside Docker. For source-PC sharing, drivers, and Joy-Con 2 setup, see [remote controller setup](remote-controller.md).
3. It checks the separate legacy `cometbot_dev` for duplicate Joy/teleop processes, reconciles `aiaa_rover_dev` with the current Compose configuration and DDS peers, and starts the selected Joy node layout and `teleop_publisher` if needed. It waits for those processes and opens WSL, Docker, and Joy monitor terminals.
4. If Kit is closed, the Isaac launcher selects the canonical USD even when generated derivatives exist, configures bundled ROS Humble, the current Fast DDS peers, and the renderer, then opens the chosen USD using `isaac/diagnostics/open_scene_on_start.py`. The helper checks that only the scene drive graph is active and configures OAK size/rate and rendering mode before Play. Sand mode attaches `isaac/terrain/sand_runtime.py` after the stage composes.
5. Click **Play**. The saved graphs then evaluate. In joystick mode, verify a nonzero Joy message; in keyboard mode, press W and verify a nonzero `/cmd_vel`. In either mode, check the Isaac subscriber and actual motion separately. For sensors, inspect actual image, scan, and TF payloads.

If any Isaac Sim/Kit process is already running, the launcher leaves its scene and environment untouched. This protects unsaved work but means a new `-Scene`, `-SandDeformation`, `-CpuPhysics`, `-GpuPhysics`, `-NoOak`, ROS domain, or middleware setting cannot take effect until you save and close the existing Kit process, then relaunch. The launcher creates a checked `_aiaa_rover_simulation_repo` junction under the Isaac installation because Kit's `--exec` parser does not accept the repository's spaced path reliably.

## Manual drive probe

With `scenes/Rover_Simulation.usd` open, press **Stop** and then **Play** to reset the rover. Stop joystick teleop or Nav2 if either owns `/cmd_vel`. In **Windows PowerShell 5.1**, run these as two separate commands; the wrapper avoids nested `bash -lc` quoting:

```powershell
wsl.exe -d Ubuntu --exec docker start aiaa_rover_dev
wsl.exe -d Ubuntu --exec docker exec aiaa_rover_dev bash /opt/rover/scripts/run_drive_probe.sh
```

The probe publishes forward, reverse, left, and right commands for four wall seconds each, sends zero velocity between phases and at exit, and prints `/odom` before and after each phase. To test just forward movement, append `--only forward` to the second command. `--phase-seconds 4`, `--linear-speed 0.15`, and `--angular-speed 0.35` are the defaults. The script reports endpoint odometry; it does not record per-wheel contact traces. The container must already exist with the repository's `scripts/linux` bind mount and current DDS settings; `start_rover.ps1` provisions it, but its teleop process should be stopped before this probe.

## Sand launch

The sand candidate is generated and ignored by Git. Close any open Isaac stage first. Then, from the repository root:

```powershell
$isaacPython = 'C:\isaac-sim\_build\windows-x86_64\release\python.bat'
& $isaacPython terrain/build_sand_scene.py --overwrite
& $isaacPython terrain/validate_sand_scene.py
.\scripts\windows\start_rover_all.ps1 -SandDeformation
```

You only need the build step when the sand scene is missing or you want a fresh generated file. With the default `persist_deformation_on_reset: false`, pressing **Stop** restores touched sand tiles; **Pause** keeps them. Do not overwrite a sand stage with ruts you intentionally saved. During Play, look for `AIAA_SAND_READY` followed by `AIAA_SAND_RUT`; Stop prints `AIAA_SAND_RESET` after a rut. See [terrain](../terrain.md) for model variables and persistence.

## Stop and recover

```powershell
.\scripts\windows\stop_rover.ps1
```

The stop script targets launch/node processes in the specified container; it does not save or close Isaac Sim. Use `-Container cometbot_dev` only when intentionally stopping old teleop processes there. If a launcher fails after starting the container, run Diagnostics, inspect `/tmp/aiaa_rover_teleop.log` inside `aiaa_rover_dev`, and check the open Kit process before launching another copy. For ROS discovery, controller, or terrain failures, use [troubleshooting](../troubleshooting.md).

For manual WSL checks, `scripts/linux/ros_health.sh` prints ROS and input state. `scripts/linux/start_teleop.sh` defaults to the legacy `/root/CAN/cometbot_ws`; set `ROS_WORKSPACE=/workspace` for this container and avoid running it alongside the Windows-owned teleop process.

To capture Kit's raw stdout and stderr on the next fresh launch, close Isaac Sim first, then set `AIAA_CAPTURE_KIT_STDIO=1` in the PowerShell session before running either `start_rover_all.ps1` or `start_mapping.ps1`. The launcher writes separate `kit_*.stdout.log` and `kit_*.stderr.log` files under `$env:TEMP\aiaa-isaac-stdio` and prints their paths. This preserves untagged ROS/Fast DDS messages that the Kit log file does not record.
