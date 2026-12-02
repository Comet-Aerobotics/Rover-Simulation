# Launch, scene selection, and shutdown

The teleop entry point is `scripts/windows/start_rover_all.ps1`, a short wrapper around `start_rover.ps1`. Visual SLAM and Nav2 use `scripts/windows/start_mapping.ps1`. Both use the simulation-only ROS container and, if needed, Isaac Sim; neither launches physical CAN/micro-ROS hardware. Use PowerShell from the repository root for the commands below.

The [interface contract](../interfaces.md) shows which topics each mode
publishes, the active owner, and the downstream consumers. Select one mode
before launch: teleop owns `/cmd_vel` in the rover flow; Nav2 owns it in
mapping mode.

## Choose a mode

| Command | Result |
| --- | --- |
| `.\scripts\windows\start_rover_all.ps1 -Mode Diagnostics` | Checks WSL, Docker context, USB/joystick visibility, container and ROS state; does not start teleop |
| `.\scripts\windows\start_rover_all.ps1` | Starts or reuses ROS container/teleop, and opens the canonical USD if Kit is closed |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation` | Uses the generated sand derivative of the canonical scene with CPU physics and attaches live rut runtime when starting a fresh Kit process |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation -NoOak` | Fast teleop: preserves driving, sand, lidar, TF, and clock while disabling OAK RGB/depth/CameraInfo publication |
| `.\scripts\windows\start_rover_all.ps1 -SandDeformation -GpuPhysics` | Comparison run with GPU dynamics and GPU broadphase |
| `.\scripts\windows\start_mapping.ps1` | Builds the ROS image and opens the canonical scene for wheel-odometry-backed RTAB-Map RGB-D SLAM and Nav2; no joystick required |
| `.\scripts\windows\start_mapping.ps1 -NoNav2` | Same mapping launch without Nav2 |
| `.\scripts\windows\stop_mapping.ps1` | Signals the mapping and Nav2 launch processes for a clean RTAB-Map database close |
| `.\scripts\windows\stop_rover.ps1` | Signals this project's Joy/teleop processes; keeps container and Isaac Sim open |

On a normal start, the Isaac launcher selects `scenes/CAMERASYNCSSMOETIMES.usd` directly, even if generated derivatives are present. This also applies to `start_isaac_sim.ps1` when no scene is specified. An explicit `-Scene` selects another file. The `-SandDeformation` switch selects `scenes/CAMERASYNCSSMOETIMES_SAND_CANDIDATE.usd` and enables live ruts; that generated file must exist. See [terrain](../terrain.md) for build/validate commands.

OAK image rendering defaults to `640x400`; the local ignored `.env` selects the measured `320x200` option for fresh launches. The launch helper updates the render product and scales the OpenCV pinhole intrinsics used by CameraInfo. In a 20-second GUI A/B capture, 320×200 increased wall-time delivery to 4.25 Hz depth and 6.70 Hz RGB from 0.95 Hz and 1.50 Hz at 640×400. Pairing remained exact and dimensions matched, but image delivery still fell below the configured 10 Hz simulation-time tick. Set `ROVER_OAK_RESOLUTION=640x400` to return to the full-resolution stream. An already-running Kit process is left unchanged.

The canonical scene authors CPU dynamics with MBP broadphase, so directly opening it uses CPU physics. The launch helper also selects CPU physics by default and prints `AIAA_PHYSICS_MODE cpu_dynamics=True broadphase=MBP`. Use `-GpuPhysics` for one GPU comparison run or set `ROVER_CPU_PHYSICS=0` in `.env`; the launcher override changes the mode in memory for that process. The existing `-CpuPhysics` switch is still accepted for explicit CPU selection. Do not pass both switches. In CPU sand mode, visible ruts update at the configured interval, while a collider beneath a wheel is rebuilt after that wheel clears the tile. This avoids the steering loss measured when CPU physics repeatedly replaced a contacted tile; physical contact with a new rut is therefore delayed until the tile is clear.

On a fresh launch, the helper sets the OAK sensor rate to 10 Hz by default (`ROVER_OAK_TICK_RATE_HZ` can set another positive rate; `0` keeps the scene's saved cadence). The rover scenes deactivate the imported standalone drive graph in their USD layers, so direct scene opens and script launches use the same single controller. For fast teleop, `-NoOak` or `ROVER_OAK_ENABLED=0` disables the OAK render and ROS image graph for that launch. Re-enable it for RGB, depth, or CameraInfo work. The [performance analysis](../performance-analysis.md) measured about 40–45 FPS in the full GUI with OAK active versus 58–62 FPS with its graph off while idle, and 56 FPS while driving with shallow ruts. The fast mode does not yet meet a sustained 60 FPS target.

Mapping uses a fresh Kit process and a separate ROS launch. `-VisualOdom` leaves Isaac's `/clock` and sensors active, moves its pose-derived odometry to `/sim/ground_truth/odom`, and disables Isaac's raw `odom → base_link` TF so the wheel encoder node can publish it. `start_mapping.ps1` also avoids starting teleop, since Nav2 owns `/cmd_vel` in that mode. The current ROS launch does not start a separate RGB-D visual-odometry node; see the [mapping guide](../mapping.md) for the implemented path, this requirement gap, validation, waypoints, and exports.

## Start sequence and what each check proves

1. The script reads `.env`, wakes the chosen Ubuntu WSL distro, and queries Docker **inside WSL**. The Windows Docker CLI may point at another context.
2. On Start, it checks local USB devices and discovers online Tailscale peers exporting USB/IP devices, then enumerates `/dev/input/jsN` in WSL. It asks which host/device to use when multiple choices are available and saves the selection in the local, ignored `.env`; no machine-specific settings need to be committed. If more than one joystick is present, Start can select one or a split-controller pair. The chosen node(s) are checked for readability inside Docker. For source-PC sharing, drivers, and Joy-Con 2 setup, see [remote controller setup](remote-controller.md).
3. It checks the separate legacy `cometbot_dev` for duplicate Joy/teleop processes, builds or reuses `aiaa_rover_dev`, and starts the selected Joy node layout and `teleop_publisher` if needed. It waits for those processes and opens WSL, Docker, and Joy monitor terminals.
4. If Kit is closed, the Isaac launcher selects the canonical USD when it is alone under `scenes/`, selects bundled ROS Humble, Fast DDS, and the configured domain, then opens the chosen USD using `isaac/diagnostics/open_scene_on_start.py`. The helper checks that only the scene drive graph is active and configures OAK mode/rate before Play. Sand mode attaches `isaac/terrain/sand_runtime.py` after the stage composes.
5. Press **Play**. The saved graphs then evaluate. Verify a nonzero Joy message, a nonzero `/cmd_vel`, an Isaac subscriber, and actual motion separately. For sensors, inspect actual image, scan, and TF payloads.

If any Isaac Sim/Kit process is already running, the launcher leaves its scene and environment untouched. This protects unsaved work but means a new `-Scene`, `-SandDeformation`, `-CpuPhysics`, `-GpuPhysics`, `-NoOak`, ROS domain, or middleware setting cannot take effect until you save and close the existing Kit process, then relaunch. The launcher creates a checked `_aiaa_rover_simulation_repo` junction under the Isaac installation because Kit's `--exec` parser does not accept the repository's spaced path reliably.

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
