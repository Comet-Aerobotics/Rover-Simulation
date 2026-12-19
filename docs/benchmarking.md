# Repeatable Isaac Sim performance benchmarks

This page separates three measurements: NVIDIA's reference scenes, this rover's
sensor/ROS delivery, and a detailed profiler trace. Do not compare their FPS
values as if the scene, renderer, sensors, and publication paths were identical.

## Workstation and interpretation

On December 4, 2026, Windows reported an **NVIDIA RTX A4000** (16 GB, 140 W,
WDDM), an AMD Ryzen Threadripper PRO 7975WX (32 cores/64 threads), and 256 GB
system RAM. NVIDIA describes the A4000 as an Ampere workstation GPU; its
[specifications](https://www.nvidia.com/en-us/products/workstations/rtx-a4000/)
list 16 GB and a 140 W maximum. It is capable, but it is not the RTX 5080 or
RTX PRO 6000 Blackwell used in the published Isaac Sim 6.1 workstation
[benchmark table](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/reference_material/benchmarks.html).
That table reports 28.08 and 38.27 ROS 2 render/publish FPS on Windows for
those newer reference GPUs, using Nova Carter with eight 1920×1200 stereo
render products plus lidar. That workload differs from this rover's one
1280×800 RGB/depth render product, Windows-to-WSL DDS, mapping, and Nav2.

[`nvidia-smi` GPU utilization](https://docs.nvidia.com/deploy/nvidia-smi/index.html#utilization)
is sampled activity; one 95% sample does not
identify which rendering stage was busy or prove a sustained compute limit.
Capture utilization with power, clocks, memory-controller activity, frame
time, and ROS rates in the same run. On WDDM, this workstation's `nvidia-smi`
process table reports `N/A` for per-process GPU memory. The prior 95%
observation was one Minimal Textured camera sample, not a controlled clean
average. Before the December 4 tests, ANSYS Discovery and SOLIDWORKS were
open and whole-device memory reached about 13.6/16.4 GB; after they and
Isaac closed it fell to about 3.8 GB. Record background load with each run.

## NVIDIA reference workloads

Close other Isaac Sim processes before each reference run. The wrapper invokes
the **installed Isaac Sim 6.1** benchmark scripts and captures their native
`isaacsim.benchmark.services` output under ignored `work/benchmarks/`:

```powershell
./scripts/windows/run_isaac_reference_benchmark.ps1 -Scenario CameraPair -Frames 600
./scripts/windows/run_isaac_reference_benchmark.ps1 -Scenario CameraOak -Frames 600
./scripts/windows/run_isaac_reference_benchmark.ps1 -Scenario CameraOak -Frames 600 -GpuFrameTime
./scripts/windows/run_isaac_reference_benchmark.ps1 -Scenario NovaCarterRos2 -Frames 600
```

`CameraPair` matches NVIDIA's two-camera 1280×720 warehouse rendering setup;
`CameraOak` uses one 1280×800 camera for a resolution-matched hardware
reference. `NovaCarterRos2` uses NVIDIA's 3D lidar, two 2D lidars, and four
stereo camera pairs. It requires more GPU memory and a working ROS 2 bridge.
The wrapper uses NVIDIA's public Isaac 6.1 asset root; loading the warehouse
may take time on a cold cache. Compare native `Mean FPS for phase: benchmark`
only within the same scenario and flags. `-GpuFrameTime` enables NVIDIA's GPU
frame-time recorder and adds measurement overhead, so run a normal FPS pass
separately. NVIDIA's [methodology](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/reference_material/benchmarks.html)
uses 600 measured frames.

## Rover camera and full ROS stack

The benchmark requires the repository's Isaac MCP extension and an active,
playing canonical scene. It starts the Kit FPS probe through MCP, then runs
the full-size camera delivery checker and ROS stack monitor inside the WSL
container while sampling `nvidia-smi` every 0.5 seconds. The JSON includes
all samples and acceptance checks in ignored `work/benchmarks/`. A failed
acceptance still writes the result. The benchmark does not modify the stage.

Use the Python interpreter from the local `isaacsim-mcp-server` virtual
environment (or another interpreter with the `mcp` package):

```powershell
$mcpPython = 'C:\Users\AIAA UT Dallas\Documents\Aerobotics\isaacsim-mcp-server\.venv\Scripts\python.exe'
& $mcpPython scripts/diagnostics/benchmark_rover_stack.py --mode teleop --seconds 30 --play
```

For full mapping/Nav2, save and close the previous Isaac Sim process, stop
teleop so `/cmd_vel` has one owner, then launch a fresh canonical stage in
mapping mode with MCP. Headless starts Play automatically:

```powershell
./scripts/windows/start_mapping.ps1 -Headless -Mcp -MappingDatabase /tmp/rtabmap_benchmark.db
& $mcpPython scripts/diagnostics/benchmark_rover_stack.py --mode full --seconds 60
```

Wait for `/clock`, `/rtabmap/rgbd_sync`, `/rtabmap/rtabmap`, wheel odometry,
and Nav2 nodes before the full run. The full-mode checks require 1280×800
RGB/depth at 30 wall Hz with CameraInfo pairing, Kit FPS ≥ 30, `/clock` RTF ≥ 1,
scan at 9.5 wall Hz or higher, odom, joint states, map, and the expected
mapping/Nav2 nodes. The JSON
also records map cells, cloud-map output if any, nonzero velocity commands,
and odometry displacement. An idle full-stack pass proves the nodes can run
together but does **not** prove waypoint navigation throughput. For a moving
comparison, start the configured `fixed_trajectory.py` W1→W2→W3 route in a
separate container shell during the same timed window and record its result.
Do not run teleop and Nav2 command publishers together.

## Detailed profiler trace

The rover launcher exposes `-Tracy`, including GPU tracing flags. Use it on a
**fresh** process; NVIDIA notes that Tracy has overhead and should be disabled
for final FPS acceptance. In Tracy, compare GPU zones and main-thread
`waitUntilDone` rendering stalls with PhysX and ROS publication zones. The
[NVIDIA profiling guide](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/utilities/debugging/profiling_performance.html)
explains the zones and capture workflow. On Windows, start a fresh
`start_mapping.ps1 -Headless -Mcp -Tracy` run, wait for `/clock`, then capture
the live process with:

```powershell
./scripts/windows/capture_rover_tracy.ps1 -Seconds 45
```

This uses the `capture.exe` and `csvexport.exe` shipped with the installed
Tracy extension and writes `.tracy` and zone-summary `.csv` files under
ignored `work/benchmarks/`. The second CSV reports self-time, excluding nested
zones. Capture a non-Tracy FPS run separately to avoid
reporting profiler overhead as normal application cost.

## December 4 runs

The saved canonical USD was changed by an operator save immediately before
these runs and is not part of this benchmark tooling change. Its SHA-256 was
`5c5caf8aa17fd88317cb30f4158eebdfb6c91cf7d001db5674809b2f42be88f9`.
Both rover runs used Isaac Sim 6.1, ROS 2 Humble, Minimal Textured rendering,
1280×800/30 Hz RGB and depth, CPU physics, RTAB-Map, Nav2, the camera probe,
and the ROS stack monitor. ANSYS and SOLIDWORKS were closed. Each measured
60 wall seconds after a 3-second warmup; output JSON is in ignored
`work/benchmarks/` (`20261204_181306_full.json` and
`20261204_181537_full.json`).

| Run | Kit updates/s | RGB/depth images/s | `/clock` RTF | `/scan` wall Hz | Mean GPU activity | Mean power |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mapping/Nav2 idle | 30.67 | 30.70 / 30.70 | 1.022 | 5.12 | 32.35% | 36.26 W |
| W1→W2→W3 route during window | 30.21 | 30.25 / 30.25 | 1.008 | 5.05 | 28.94% | 37.18 W |

Both runs passed the camera resolution, 30 Hz wall/stamp delivery, exact
CameraInfo pairing, 30 Kit FPS, and real-time `/clock` criteria. The route
returned `TaskResult.SUCCEEDED`; 507 nonzero `/cmd_vel` messages were observed
and the map grew to 8,953 known cells. The route window included both motion
and a period after completion. **The full-stack acceptance is still open:**
`/scan` was about 5 wall Hz against its documented 10 Hz target, and Nav2
logged missed desired planner rates and timeouts. The benchmark now flags
sub-9.5 Hz scan rate separately. Its idle/moving result files predate that
additional check; their `pass: true` applies to the camera/clock/node checks
recorded at the time. An idle or route-completed map is not a calibrated SLAM
quality acceptance.

The 45-second Tracy-enabled headless mapping trace is
`work/benchmarks/rover_20261204_181759.tracy`; its zone and self-time CSVs
have the same stem. Trace capture includes startup, and zones on different
threads overlap, so their totals cannot be added into one frame time. Across
the captured process, the ROS image publisher's `publish()` span averaged
12.16 ms over 3,794 images; image copy averaged 1.31 ms; the traced RTX render
zone averaged 2.43 ms; and `PhysXUpdateNonRender` averaged 7.13 ms over 1,904
steps. `waitUntilDone` averaged 0.03 ms and the image writer's “wait for
previous publish” zone averaged 0.16 ms. The installed Isaac Sim source
locates the long publish span around the ROS 2 publisher call. This implicates
image publication/transport and physics more than GPU render completion in
this clean configuration, while the precise DDS-copy versus socket split is
still unmeasured. The profiler adds overhead; use the unprofiled table above
for FPS acceptance.

NVIDIA's 600-frame two-camera warehouse benchmark was attempted twice. The
first had no explicit public asset root; the second used the public Isaac 6.1
S3 root. The second remained in its scene-loading phase for about five
minutes while Kit logged failed/incompatible remote texture reads, so it was
stopped before `phase: benchmark`. There is **no local NVIDIA reference FPS**
from those attempts. The wrapper and logs remain available for a repeat after
the remote material-loading issue is resolved.

The Kit probe also recorded a USD timeline delta that exceeded `/clock` by
about 25% in these runs (24 stage time codes/s while physics uses 60 steps/s).
Use `/clock` as the simulation real-time factor; `timeline_seconds` is only
the USD playback position. The timing mismatch needs a separate correctness
check before changing stage timing or interpreting animations.

## Render modes (`RealTime` vs. `MinimalTextured`) and the ~45 FPS run

`scripts/windows/start_isaac_sim.ps1 -RenderMode` and
`isaac/diagnostics/open_scene_on_start.py` expose two Isaac Sim 6.1 Kit render
modes:

- **`MinimalTextured`** (launcher default with or without OAK): sets
  `/rtx/rendermode = "MinimalRendering"` and `/rtx/minimal/mode = 2` (Textured
  Diffuse), plus `/rtx/post/aa/op = 3`, disabling indirect light transport for
  higher throughput.
- **`RealTime`** (explicit `-RenderMode RealTime` or `ROVER_RENDER_MODE=RealTime`):
  sets `/rtx/rendermode = "RealTimePathTracing"` and
  keeps `/rtx/minimal/mode = 2`, with `/rtx/post/aa/op = 4` (DLAA). A December 18
  live GUI comparison found that the previous minimal-mode value 0 made this
  viewport black despite the RealTime selection; AA mode 4 gave a clean lit
  image where mode 3 was heavily speckled. See the [live switch instructions](setup/launch.md).

Do not compare the **~45 FPS** `RealTime` observation directly against the
**30.21 Kit FPS** December 4 `MinimalTextured` run without accounting for
workload differences:

- The **40.0–44.7 FPS** (`43.9 FPS` in Tracy) full-GUI measurement in
  [Performance Analysis](performance-analysis.md) ran with real-time rendering
  and 10 Hz OAK (640×400) on the 55 kg sand scene, **without** RTAB-Map, Nav2,
  or 1280×800/30 Hz streaming.
- The **30.21 Kit FPS** December 4 run used `MinimalTextured` headless with
  1280×800/30 Hz RGB-D, RTAB-Map, and Nav2 routing simultaneously.
- A formal `benchmark_rover_stack.py` capture under `-RenderMode RealTime` has
  not yet been recorded under `work/benchmarks/`; run it before claiming a
  `RealTime` full-stack Nav2/RTAB-Map FPS figure.

## Next controlled comparisons

NVIDIA's [performance handbook](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/reference_material/sim_performance_optimization_handbook.html)
notes that a headless Kit process may still render the default viewport, and
that excessive worker threads can slow Isaac Sim; it cites 32 threads as a
useful starting point. On this 64-thread host, compare one setting at a time
against the unprofiled 60-second full-stack baseline: default viewport versus
disabled viewport updates, default worker counts versus 32, and one image
consumer versus the full mapping graph. Preserve RGB/depth payload quality,
`/clock`, TF, controller motion, and Nav2 behavior in each comparison. Do not
assume a faster Kit FPS is a valid win if simulation time or sensor delivery
falls below target. Isolate why the 0.1-second lidar scan time yielded only
about 5 wall Hz before changing its publish rate or Nav2 costmap parameters.
