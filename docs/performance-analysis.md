# Isaac Sim performance investigation

## December 18, 2026 rover lighting investigation

Commit `f901e0f` on December 3 changed the launcher default to Minimal Textured,
raised the OAK workload from 640×400 at 10 Hz to 1280×800 at 30 Hz, and added
`/rtx/minimal/mode=0` to the RealTime launch branch. In the running Isaac Sim
6.1 GUI on the canonical Conveyor Rover scene, RealTime with minimal mode 0
rendered black. Changing only that value to 2 restored visible lighting; an
A/B/A switch reproduced the black and visible states. The six ceiling lights
had the same intensity and exposure as the historical Jackal scene. With the
light probes removed, AA mode 3 produced heavy speckling, while mode 4 (DLAA)
gave a clean lit rover image. A Basic → Regular live switch worked without
reopening the scene. The launch hook now sets these values for RealTime; a
fresh launch of the edited hook remains unverified. [Launch instructions](setup/launch.md)
give the live switch commands.

A separate 30-wall-second probe in the already-running full GUI, canonical
Rover scene, RealTime mode with minimal mode 2 and AA mode 3, active 1280×800
OAK at 30 Hz, measured 17.69 Kit updates/s. It was taken before the AA mode 4
image-quality change and is not a performance result for the final setting.
The older 40–45 FPS figure below used the historical Jackal/sand scene and a
640×400, 10 Hz OAK workload, so it is not a matched comparison.

## December 4 full-stack benchmark and profiling

A fresh headless Minimal Textured run with RTAB-Map, Nav2, 1280×800 RGB/depth,
and the W1→W2→W3 route sustained 30.21 Kit updates/s, 30.25 image pairs/s,
and `/clock` real-time factor 1.008 over a 60-second window. This passes the
camera and simulation targets with little margin. `/scan` delivered 5.05 wall
Hz against its 10 Hz target, and Nav2 logged missed planner rates and
timeouts, so full-stack acceptance remains open. Clean-run GPU activity
averaged 28.94% (the earlier 95% figure was one sample), and a separate Tracy
trace found long ROS image-publisher spans and physics work with short GPU
render-completion waits. NVIDIA's local reference camera benchmark has no
valid FPS yet because remote warehouse textures failed during loading. See
[benchmarking](benchmarking.md) for conditions, raw result names, scripts,
trace caveats, and links to NVIDIA's published benchmarks.

## December 3 target configuration and acceptance

The canonical USD now saves a 1280 × 800 render product, a 30 Hz OAK sensor
tick, matching OpenCV pinhole image size/intrinsics, and a 24-hour timeline.
The Windows launcher and WSL container use matched Fast DDS profiles with UDP
discovery and **dynamic TCP data transport**. The launch renderer defaults to
**RTX Minimal, Textured Diffuse** (`MinimalTextured`); `-RenderMode RealTime`
selects full RTX Real-Time 2.0 appearance. Minimal rendering preserves
textured RGB and depth but simplifies lighting, shadows, and materials, as
described in NVIDIA's [rendering mode guide](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/reference_material/rendering_modes.html).

The acceptance probe used a newly launched Isaac Sim 6.1 GUI process, the
saved canonical stage, the rover Docker container with one Joy node and one
teleop node, and both full-size image subscribers in WSL. No temporary live
camera, timeline, or renderer overrides were applied. The probe measured 30
wall seconds after the first 12.7 simulation seconds of playback:

| Condition | Kit updates/s | RGB images/s | Depth images/s | `/clock` RTF | Pairing |
| --- | ---: | ---: | ---: | ---: | --- |
| Clean launch, Minimal Textured | **38.8** | **38.66** | **38.63** | **1.286** | Every image matched CameraInfo |
| Clean launch, full RTX Real-Time 2.0, before renderer transition | 21.96 | 21.97 | 21.93 | 0.730 | Every image matched CameraInfo |
| Same Real-Time process after a temporary Minimal→Real-Time switch | 39.13 | 38.97 | 39.00 | 1.298 | Every image matched CameraInfo |
| Minimal Textured, later 30-second window | 37.93 | 37.63 | 37.60 | 1.252 | Every image matched CameraInfo |
| Minimal Textured plus one optional depth-to-point-cloud node | 33.03 | 32.93 | 32.93 | 1.097 | Every image matched CameraInfo |

The clean Minimal Textured run met the user's 30 Hz/1280 × 800 camera target,
at least 30 application FPS, and real-time simulation simultaneously. Image
header stamps advanced at exactly 30 Hz in simulation time. A one-frame
content sample had varied RGB pixels (standard deviation 60.0) and 74.9%
finite positive depth pixels (1.25–5.60 m). A later independent run with the
normal renderer passed after a mode transition, but its fresh-start failure
means that transition is not a reliable normal-renderer launch recipe yet.
The Minimal Textured clean-start configuration is the tested default.
The optional in-container `depth_image_proc` consumer also passed a separate
30-second window, though its 33 FPS Kit result leaves a smaller margin. This
was one controlled consumer, not the full mapping and Nav2 launch. The
earlier stale point-cloud process ran in a separate WSL distro and used an
unmatched DDS environment.
Several minutes later, a low-speed 0.1 m/s direct `/cmd_vel` pulse moved
`/odom` from x=0.160 to 0.231 m while the camera remained enabled; the
overlapping 10-second Kit probe averaged 43.3 FPS. The teleop publisher was
briefly paused to isolate this command and then resumed. Its idle output was
zero, and the live ROS graph had one `/joy` publisher/subscriber and one
`/cmd_vel` publisher/Isaac subscriber. An earlier physical Stadia button-0
forward/reverse test confirmed the full Joy→Twist→rover path.

The decisive slowdown was not the claimed hundreds of thousands of mesh
objects: the current canonical stage contains **66 active Mesh prims**, with 650,000 terrain
vertices and 1,296,702 ground triangles in one Mesh (1,681,077 active mesh
triangles overall). Hiding that visual mesh
barely helped the earlier depth-slow run. Disabling an extra generated 320 ×
200 render product or the 1280 × 720 editor viewport did not improve the
fresh Real-Time run. The largest avoidable cost came from image publication
and Windows–WSL transport. A stale `depth_image_proc point_cloud_xyz_node`
in a separate `Ubuntu-22.04` distro was still reading `/oak/depth` and adding
major backpressure; it was stopped. Full-size UDP image delivery across the
host boundary also failed the target. The dynamic TCP profile allows the
full-size streams and multiple local ROS participants without the fixed TCP
port collision seen in an earlier diagnostic profile. A 30-second teleop
camera run with that profile measured 32.7 Kit FPS and 32.7 images/s before
the final renderer selection; a low-speed `/cmd_vel` pulse still moved the
rover. NVIDIA's [ROS 2 FAQ](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/ros2_tutorials/ros2_faq.html)
warns that large image topics over Windows-to-WSL DDS can be slower.

The short saved timeline previously looped after 4.17 seconds. Extending it
in memory did not by itself fix the Real-Time renderer's roughly 25 FPS fresh
run; the saved 24-hour range prevents routine playback resets and makes long
tests meaningful. A transient Isaac startup crash during one attempted
Minimal launch occurred before the stage opened; a second clean launch with
the same settings passed. The current acceptance covers teleop plus camera,
not the full RTAB-Map/Nav2 stack, sand deformation, or a long route drive.
The December 4 headless full-stack check is summarized above.

The reproducible receive check is `python3 scripts/linux/check_camera_sync.py
--seconds 30 --warmup-seconds 2 --target-profile` in a sourced ROS container
shell. `isaac/diagnostics/start_app_fps_probe.py` measures Kit update FPS via
the repo MCP extension. The scene audit is
`isaac/diagnostics/audit_scene_geometry.py`. These probes report wall delivery,
simulation-time stamps, and app FPS separately. Pixel statistics above came
from a one-frame investigation probe.

## Historical measurements before December 3

The sections below preserve earlier 320×200/10 Hz, sand, and renderer
experiments. References to the "current" scene or settings in those dated
notes mean current **at the time of that experiment**. Use the December 3
results above and the [interface contract](interfaces.md) for active
configuration and acceptance.

### December 2 target and terrain audit

#### Live reader A/B/A at the then-current low resolution

With the open canonical GUI stage playing at 320 × 200 and the 10 Hz saved
sensor tick, three consecutive 12-second WSL probes measured `/clock` real-time
factors of **0.506** (no image subscriptions), **0.261** (RGB and depth
subscriptions), and **0.364** (no image subscriptions again). The reader-on
window delivered 1.08 Hz depth and 1.50 Hz RGB in wall time, with exact
CameraInfo stamp pairs for each received frame. The no-reader windows still
ran below real time, so both the always-active camera/render path and
reader-associated publishing or transport deserve profiling. The sequence
shows run-to-run variation and does not assign the entire gap to DDS.

During these windows, a Kit CPU sample used about 2.4 of the 64 logical CPU
cores; GPU utilization snapshots ranged 23–47%. The GPU reported roughly
14.3 of 16.4 GiB VRAM in use across all desktop processes, so low GPU compute
utilization does not mean GPU memory is unconstrained. The rover container
used little CPU and had only Joy and teleop nodes; no duplicate mapping/Nav2
launch was found in this run. The later depth-only probe received no `/clock`
or Isaac ROS topics, so it was discarded rather than compared with these
playing-stage windows. A Kit-side frame-time trace and publisher-zone trace
are still required to separate the bottleneck.

The acceptance target is **30 Hz RGB and depth at 1280 × 800, with at least
30 Isaac Sim application FPS and real-time simulation**. The 10 Hz values
elsewhere on this page are dated baselines. The current canonical USD saves
320 × 200 at 10 Hz, and the sand candidate saves 640 × 400 at 10 Hz. The
ignored local `.env` also selects 320 × 200 for a fresh launch. None of these
settings meets the target. Raising the tick rate or render-product size alone
does not establish delivered frame rate or simulation throughput.

A composed-USD audit of the saved stages (not the unsaved open GUI stage) found:

| Scene | Mesh prims | Total mesh triangles | Ground triangles | Ground collider shapes |
| --- | ---: | ---: | ---: | ---: |
| Canonical | 70 | 1,895,923 | 1,296,702 in one mesh | 1 |
| Deformable sand | 246 | 1,895,923 | 1,296,702 across 176 tiles | 176 |

The repeatable read-only inventory is
[`isaac/diagnostics/audit_scene_geometry.py`](../isaac/diagnostics/audit_scene_geometry.py);
run it with Python and the `usd-audit` extra against either saved scene.

The terrain has 650,000 source-grid vertices. These are not 650,000 mesh
objects. The sand scene repeats tile-boundary vertices, so it has more vertex
records and collider shapes, but the same visible triangle count. The saved
stage has 24 time codes per second, which needs a coherent timeline/render
rate review before 30 Hz sensor timing can be trusted in the full GUI.

At 1280 × 800, one RGB8 plus one 32-bit depth image is about 6.84 MiB per
frame pair, or about 205 MiB/s at 30 pairs/s before DDS overhead. That is 16
times the pixel load of the current 320 × 200 canonical setting. The latest
320 × 200 reader-on Tracy run recorded image-publish worker zones averaging
316 ms and waits for the previous publish averaging 162 ms; a no-reader trace
was not captured. The camera/ROS path is therefore the first measured
bottleneck to isolate for this target. The terrain collider remains a separate
physics cost, but prior 2 cm/4 cm sand-collider proxy trials did not improve
full-GUI FPS.

The installed Isaac Sim 6.1 source confirms a serial backpressure point:
`OgnROS2PublishImage::publishImage` waits for the previous publish task and
queue future before starting the next image. The prior Tracy wait zones are
consistent with this behavior. They do not yet separate the cost of image
buffer generation/copy, GPU readback, DDS serialization, and network delivery.
The offline Action Graph validator now reads the saved render-product size and
checks it against camera intrinsics, while the agentic camera-sync fixture
invents 640 × 400/20 Hz metadata. Neither is a live throughput test for the
new requirement; use the ROS target probe plus a Kit-side application FPS
measurement.

#### Live publisher isolation in the canonical GUI stage

The later December 2 controlled run used the same open canonical stage, 320 ×
200 OAK render product, 10 Hz camera tick, 24 stage time codes/s, fast mode,
and 10-second windows. Each helper change was made while stopped, followed by
Play so Kit rebuilt its generated writer graph. The ROS probe subscribed to
`/clock` and both CameraInfo topics but **no image topics**. Kit FPS came from
the update event stream, and each ROS sample required a valid `/clock` window.
These are wall-time measurements, not the 30 Hz target.

| Live condition | Kit updates/s | `/clock` real-time factor | Diagnostic result |
| --- | ---: | ---: | --- |
| RGB and depth image helpers active | 5.54 | 0.213 | Both image topics present |
| Camera graph off | 47.4 | 1.73 | No OAK topics |
| Both image helpers off, CameraInfo and render product active | 43.7–44.1 | 1.57–1.60 | No image topics; CameraInfo present |
| RGB image helper only | 37.94 | 1.313 | Only RGB image topic present |
| Depth image helper only | 4.29 | 0.150 | Only depth image topic present |
| Depth helper active, generated `ROS2PublishImage` node disabled in memory | 43.8 | 1.427 | Upstream depth writer graph remained present |
| Depth helper active, subscriber verification bypassed | 5.3 | 0.187 | No useful throughput gain |

The active camera render product was confirmed at 320 × 200 with
`DistanceToImagePlaneSD` and `LdrColorSD` render variables. A second saved
640 × 480 OAK render product exists, but an earlier isolated deactivation did
not improve GUI FPS. Disabling only the generated depth `ROS2PublishImage`
node recovered nearly all throughput while its upstream nodes remained in the
graph. That makes the publisher node or a synchronization it triggers the
specific bottleneck in this session. The C++ node waits for any previous
publish before checking its subscriber count; it then copies GPU image data
with CUDA synchronization before queuing a publish when a subscriber exists.
We have not yet timed those suboperations in a trace for this live process.
The depth render variable remaining on the product when the writer is disabled
does not by itself prove that Kit still materializes every depth frame.

The terrain is not the main explanation for this run: hiding the 1.3-million
triangle terrain visual mesh during the depth-only condition raised Kit FPS
only to 5.77 and `/clock` RTF to 0.187, with the collider still active. The
terrain visual was restored after the trial. Changing the camera prim tick
from 10 to 1 Hz also left depth-only throughput near 4.9 FPS, so that change
alone did not gate the expensive writer in the tested live graph. The full
1280 × 800/30 Hz camera target remains unachieved; 320 × 200/10 Hz depth
already fails both simulation and wall-rate requirements.

A same-session depth-only resolution sweep, with the same three ANSYS
Discovery processes open and no image subscribers, found a steep pixel-cost
curve:

| Depth render product | Pixels | Kit updates/s | `/clock` real-time factor |
| --- | ---: | ---: | ---: |
| 64 × 40 | 2,560 | 45.6 | 1.457 |
| 160 × 100 | 16,000 | 41.4 | 1.620 |
| 256 × 160 | 40,960 | 18.1 | 0.533 |
| 320 × 200 | 64,000 | 4.29 | 0.150 |

This rejects a fixed per-frame subscriber lookup as the sole explanation.
The activated image pipeline has a large resolution-dependent cost, which may
include depth rendering, GPU synchronization/readback, or memory pressure.
The publisher-node-off test narrows where that cost is triggered, but does not
prove which CUDA or renderer operation dominates. RTX Minimal with its
depth-only shading mode at 320 × 200 raised Kit throughput to 10.2 FPS and
RTF to 0.327, still below the target and unsuitable for RGB output in that
mode. See NVIDIA's [rendering modes guide](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/reference_material/rendering_modes.html)
for the mode's quality tradeoff. The normal RealTimePathTracing mode was
restored after the trial.

These early windows were not yet steady-state comparisons. Later in the same
Kit process, the depth-only 320 × 200 helper reached 31.7 FPS and RTF 0.96
even after the default cached-retrace threshold was restored from 0.1 to
2.0. The apparent 28.1 FPS/RTF 0.84 benefit of lowering retrace was therefore
**not validated**; do not adopt it from this run. With both image helpers
enabled and no image readers, two warmed windows measured 28.4 and 25.9 FPS,
with `/clock` RTF 0.91 and 0.877. A matched helpers-off window between them
measured 52.2 FPS and RTF 1.907; only CameraInfo and `/clock` remained. This
confirms a substantial steady image-path cost even after the long warmup, but
the factor-of-six cold-to-warm variation means any smaller proposed setting
change needs a bracketed A/B/A test. In the warmed both-on run with WSL RGB and
depth subscribers, Kit measured 27.4 FPS and `/clock` RTF 0.847 while only
2.2 depth and 3.3 RGB frames/s arrived. All 22 depth and 33 RGB frames paired
exactly with their CameraInfo timestamps. The 30 Hz, 1280 × 800 target is
still far away in both delivered wall rate and resolution.

The remaining profiling step is to capture the depth-only writer's `wait for
previous publish`, image-copy, publish, OmniGraph, and render zones. Enabling
Tracy after Kit startup did not expose its capture port. A fresh launch using
the documented startup flags exposed port 8086, but `capture.exe` reported
that the client had already served another connection; no usable trace was
captured. That Kit process then stopped responding during stage close, so it
was terminated after confirming the saved USD contained the controller fix,
and a normal MCP-enabled GUI process was relaunched. The optional launcher
`-Tracy` switch makes a later isolated retry reproducible. NVIDIA's [Tracy guide](https://docs.isaacsim.omniverse.nvidia.com/6.0.1/utilities/debugging/profiling_performance.html)
documents the startup flags. Its [ROS 2 FAQ](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/ros2_tutorials/ros2_faq.html)
also warns that large image topics over Windows-to-WSL DDS can have lower
throughput; the no-image-subscriber slowdown above occurs before that
cross-host delivery is measured. The installed SRTX image path is Linux-only,
so it is not an immediate Windows-side switch for this Kit process.

Remaining controlled trials should use one unchanged scene and timeline setting:

1. Measure application frame time, physics update count, unique RGB/depth
   timestamps, wall delivery, `/clock` real-time factor, and exact CameraInfo
   pairs at the current setting, then at 1280 × 800/30 Hz. The ROS receiver
   check is `python3 scripts/linux/check_camera_sync.py --target-profile`;
   application FPS still requires a Kit-side measurement.
2. Capture a fresh-start Tracy comparison of depth writer on/off at the current
   resolution, then compare the target setting with no image readers, a
   Windows-local reader, and the WSL reader. Capture render, GPU readback,
   publish worker, and wait-for-previous-publish zones.
3. Only if camera rendering is dominant, compare render mode, lighting,
   viewport workload, and an isolated terrain visual-detail reduction. If
   publication or transport dominates, optimize that path before simplifying
   ground geometry. Check rut contact and visual fidelity after any terrain
   change.

NVIDIA's [Isaac Sim 6.1 performance handbook](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/reference_material/sim_performance_optimization_handbook.html),
[camera documentation](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/sensors/isaacsim_sensors_camera.html),
and [multi-tick rendering guide](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/sensors/isaacsim_sensors_multitick_rendering.html)
support separating scene geometry, physics, rendering, and publication costs.
The multi-tick guide warns that fixed GUI stepping, stage time codes, run-loop
rate, and fast mode must be aligned when interpreting sensor cadence.

Measured November 6–10, 2026, on the 55 kg rover scene in Isaac Sim 6.1. The operator reported about 16 FPS in the GUI. The November 9 live sand window showed 10.9–11.9 FPS while playing, with lidar rays displayed. The older controlled results below used separate headless processes; the November 10 results include fresh **full-GUI Kit** processes with the sand scene playing. Four full-GUI Tracy traces were captured for the OAK/timeline comparison below. On November 13, CPU dynamics with MBP broadphase became the saved rover-scene and launcher default; the original GPU results remain historical comparison data.

This page is a dated performance record. Current output names and acceptance
criteria live in [published interfaces](interfaces.md); current unresolved
timing and sensor delivery limits are summarized in [known issues](known-issues.md).

### November 10: Tracy trace separates camera work from timeline scheduling

The earlier OAK-on/off comparison was confounded: with the OAK graph enabled, Kit changed `/app/player/useFastMode` from `false` to `true` at Play. With the graph disabled before Play, it remained `false`. At the end of the same-length probes, the enabled case had advanced about three times as much simulation time (31.21 versus 10.42 seconds). NVIDIA's [multi-tick timing guide](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html) explains that fast mode bypasses timeline subsampling when the run loop exceeds stage `timeCodesPerSecond`; this can speed simulated time relative to wall time. The exact code path that toggles fast mode when this graph is active has not been isolated.

All four fresh processes used the same sand scene, CPU PhysX/MBP, rut runtime, 10 Hz OAK prim setting when active, ROS bridge, and 72 Hz run-loop limit after Play. Tracy was launched with CPU and GPU profiling settings; the exported comparison below uses CPU zones. The table reports the final 250 steady `App Main loop` CPU zones in each trace. The FPS column comes from 600 GUI update intervals in the same run. The matched pairs were changed **in memory** only.

The automated probes launched the full Kit GUI experience with its viewport render path active and a hidden-window process setting. Profiling adds overhead, and a hidden window can differ from an operator's visible session; use the matched differences to diagnose the cause, then confirm absolute FPS in the visible controller workflow.

| OAK graph | Timeline fast mode | Main loop, last 250 frames | Overall GUI FPS | Physics updates per 250 frames |
| --- | --- | ---: | ---: | ---: |
| On | True (Kit's Play behavior) | 22.68 ms | 43.9 | 200 |
| Off | False (Kit's Play behavior) | 16.10 ms | 61.5 | 66 |
| On | False (forced after Play) | 17.24 ms | 57.7 | 67 |
| Off | True (forced after Play) | 20.43 ms | 48.7 | 200 |

Thus the natural 6.58 ms/frame gap is **not** a pure camera rendering cost. Matching fast mode reduces the OAK-on penalty to 1.14 ms/frame with fast mode off or 2.25 ms/frame with fast mode on. The remaining differences include camera render-product work, ROS writers, and interactions with other graph/render work. Across the natural pair, `ExecutionController::execute` ran on 250 versus 83 of the selected GUI frames, accounting for 10.73 versus 3.40 ms per GUI frame; `PhysXUpdateNonRender` ran 200 versus 66 times and accounted for 4.99 versus 1.67 ms per GUI frame. These are overlapping Tracy zones, so their durations must not be added. When fast mode was matched off, physics ran 67 versus 66 times, the execution-controller difference fell to 0.25 ms/frame, and the CPU `SceneRenderer-rtx: render` zone differed by 1.12 ms/frame. With fast mode matched on, the corresponding renderer difference was 1.21 ms/frame. The trace identifies scheduling as the main reason for the large apparent camera penalty; it does not prove that the GPU renderer or image writer is individually free of stalls. See NVIDIA's [Tracy zone guide](https://docs.isaacsim.omniverse.nvidia.com/latest/utilities/debugging/profiling_performance.html).

An additional full-GUI, camera-on trial forced fast mode off and sent a 0.5 m/s ROS Twist while receiving sensor data. It averaged 17.53 ms / 57.0 FPS over 240 measured updates, received 39 RGB images, 39 depth images, and 32 lidar scans during the run, and formed a 7.7 mm rut. This establishes powered movement and continued camera/lidar delivery in that temporary mode. It does not validate exact ROS timestamp alignment, sensor rate, or handling equivalence, so the launcher still retains its previous default. The traces and export summary are in ignored `work/tracy_*.tracy` and `work/tracy_analysis.txt`; no USD scene was saved by these probes.

### November 10: simulation-side GUI bottleneck

CPU physics, 10 Hz OAK sensor scheduling, 10 Hz rotating PhysX lidar, and a single drive graph brought a powered headless sand run to 14.5–15.8 ms/frame (about 63–69 FPS). The same scene in full GUI Kit still measured about 40–45 FPS while playing. An empty full-GUI stage measured 111 FPS, so the remaining limit comes from scene work. The GUI probe used Kit's update event stream to time every frame after 90 warmup frames (240 measured frames per condition). It played the sand scene with ROS bridge and rut runtime attached but did **not** command rover movement; powered movement and sensor delivery were checked separately in headless Kit. Individual GUI runs vary by several FPS, so small differences should not be treated as wins.

| Fresh full-GUI condition | Mean frame time | FPS | What it isolates |
| --- | ---: | ---: | --- |
| Empty stage | 9.03 ms | 110.7 | Full application overhead without this scene |
| Sand scene paused, all geometry visible | 13.26 ms | 75.4 | Scene rendering without playback |
| Sand scene playing, full OAK/ROS/physics | 22.35–24.98 ms | 40.0–44.7 | Current optimized full-feature run |
| OAK camera graph off before Play | 16.21 ms | 61.7 | Removes camera work and changes Play-time timeline scheduling |
| All OAK image/info writers disabled, render-product node retained | 17.02 ms | 58.8 | Changes both writer attachment and scheduling; not a pure writer cost |
| OAK render-product node disabled before Play | 16.20 ms | 61.7 | Changes render-product work and scheduling together |
| RGB writer only / depth writer only | 24.37 / 24.26 ms | 41.0 / 41.2 | Either image stream keeps the slower natural scheduling condition |
| PhysX sand-tile collision replaced in memory by one support plane | 18.27 ms | 54.7 | 176 detailed colliders cost several ms; this is a fidelity-breaking upper bound |
| All authored graphs off before Play | 14.29 ms | 70.0 | Combined graph/sensor work; this condition cannot drive or publish ROS data |

At the same full-GUI settings, lidar off, lidar overlay off, smaller viewport render product, hidden sand geometry, and all lights off each changed FPS by at most a few frames. Lowering OAK tick rate from 10 to 5 or 2 Hz also did not materially change GUI FPS (44.4, 43.4, and 45.1 FPS respectively), although headless RGB/depth delivery fell from 36/36 to 6/6 messages across four simulated seconds when changed from 10 to 2 Hz. Limiting `/ActionGraph/OnTick` to every sixth update and disabling the extra saved `Replicator` render product likewise did not help. Those ablations leave the active camera's Play-time fast-mode change in place; the matched Tracy comparison above gives the more useful estimate of camera work. NVIDIA documents the camera sensor tick rate and [render-product scheduling](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html).

The supported launcher now sets OAK to 10 Hz and offers `-NoOak` for fast controller sessions. Rover scene layers deactivate the imported duplicate drive graph even when opened directly. The camera-off mode keeps lidar, TF, clock, physics, and sand active; RGB/depth/CameraInfo are unavailable until a fresh launch with OAK enabled. Clean full-GUI camera-off runs measured 58.0 and 61.7 FPS; a full-GUI camera-off run sending a 0.5 m/s ROS Twist measured **56.0 FPS** and formed a 6.0 mm rut. Thus **60 FPS is not yet consistently met**. A powered headless camera-off run moved 1.28 m, made a 6.6 mm rut, and delivered 38 full laser scans, 239 clock messages, and 239 TF messages over four simulated seconds. The shared Jackal asset now rotates its PhysX lidar at 10 Hz instead of firing a full sweep each physics step. Full 900-range `/scan` messages were observed with `scan_time = 0.1 s`. The saved asset's semantic USD content changed only in `rotationRate`. On headless powered sand runs, the 10 Hz sweep gave a 4 ms/frame gain in one A/B pair but almost no gain in another with a different GUI workload, so it is a scan-model correction and situational optimization rather than the main GUI fix. Disabling the competing drive graph also changed straight travel from about 0.93 m to 1.28 m over the measured command, making it a correctness fix.

Camera-off GUI controls with the sand runtime omitted still measured 57.9 FPS, so its idle update loop does not explain the shortfall. Keeping the visible 1 cm tiles while replacing their collider faces in memory with 2 cm or 4 cm proxies measured 56.7 FPS for both; simply reducing triangles did not help and adds a second mesh per tile. A single support plane reached 54.7 FPS **with OAK still enabled**, but removes wheel-rut contact. Collision shape count and render-product synchronization need separate profiling before changing terrain fidelity.

The saved stage uses 24 `timeCodesPerSecond` while the GUI timeline targets 60 FPS. With OAK active, the full app switched `/app/player/useFastMode` from false to true and changed its run-loop limit from 120 to 72 Hz at Play; the timeline then advanced one 24th of a second on most GUI updates. The matched trace above shows that this scheduling change explains most of the FPS gap. Setting stage time codes to 60 corrected the per-update simulated increment but left GUI throughput near 44 FPS. A forced `useFastMode=false` camera-on trial preserved driving, RGB/depth, and lidar delivery, but ROS timestamp alignment and handling equivalence need a coherent-clock check before making a persistent timing change. NVIDIA's [multi-tick timing guide](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html) describes the full GUI's fixed-stepping and fast-mode behavior.

### November 10: GPU dynamics against detailed ground

The scene originally enabled PhysX GPU dynamics and GPU broadphase for one five-link rover articulation contacting a 1,296,702-triangle terrain collider. On this small robot scene, GPU dynamics is the largest measured frame cost. The same pattern occurs with both the rigid terrain and the 176-tile deformable sand candidate. NVIDIA's [simulation performance guide](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/110.0/dev_guide/guides/physics-performance.html) says CPU simulation is often faster for a few rigid bodies or articulations; GPU simulation is aimed at large batches.

| November 9 controlled condition, ROS bridge on | Mean frame time | Throughput |
| --- | ---: | ---: |
| 55 kg rigid scene, saved GPU dynamics + GPU broadphase | 74.5 ms | 13.4 FPS |
| 55 kg rigid scene after a concurrent 10 Hz camera edit, GPU dynamics | 67.2 ms | 14.9 FPS |
| Same scene, original terrain collider replaced in memory by a plane | 45.7 ms | 21.9 FPS |
| Same scene, CPU dynamics + GPU broadphase | 30.0 ms | 33.4 FPS |
| Same scene, CPU dynamics + MBP broadphase | 29.0 ms | 34.5 FPS |
| Same scene, GPU dynamics, rover solver counts forced to 4 position / 1 velocity | 74.8 ms | 13.4 FPS |
| Sand candidate at the time of the trial, 176 visible/collision tiles and rut runtime, GPU dynamics | 76.4 ms | 13.1 FPS |
| Same saved sand candidate and runtime, CPU dynamics + MBP broadphase | 28.2 ms | 35.4 FPS |

Each run used 60 warmup frames and 90 timed frames in a fresh process; the GUI remained open. The plane trial left terrain rendering and all graphs in place, so its roughly 29 ms gain isolates detailed terrain *collision* cost under GPU dynamics. The CPU-dynamics-only trial remained near the full CPU setting, so GPU broadphase is not the main culprit. Lowering rover solver iteration counts did not help. The sand runtime rebuilt tiles and made shallow ruts in both backend trials, yet CPU dynamics still gained about 48 ms/frame. These are configuration-level A/B results; a Tracy trace would be needed to separate GPU contact kernels, synchronization, and scene writeback internally.

The 55 kg rigid candidate was edited during this investigation to add a 10 Hz OAK tick rate. A new GPU run on that revision still took 67.2 ms/frame. Its log also reported `cannot unpack non-iterable NoneType object` from both camera-info helper nodes; camera publication on that edited candidate needs validation. The earlier A/B rows used the pre-edit saved candidate, while both sand rows used the unchanged sand candidate.

The earlier GPU-mode lidar ablation found no measurable headless gain. The November 10 full-GUI ablation similarly found little benefit from removing its ray/point overlay. The repaired sand tile writes are not the main cause of the original 16 FPS result: the rigid scene without rut runtime exhibits the same GPU-dynamics slowdown.

### November 9 powered sand acceptance

CPU physics exposed a separate sand-handling problem. With a 2 rad/s spin Twist for three simulated seconds, the original rut runtime changed the rover's orientation by only 10.8°, compared with 38.6° under GPU physics. On CPU physics with the same sand tiles but no tile writes, orientation changed by about 46°; writing only the small tile point arrays also preserved turning. This isolated the loss to replacing a collision tile while a wheel was contacting it.

The CPU sand runtime now updates visible points immediately and postpones collision-tile replacement until no wheel is near that tile. A wheel does not feel its newly made rut until the tile has been cleared and rebuilt. The GPU path retains immediate collision updates. In isolated headless trials with the ROS bridge, 10 Hz camera, and both saved drive graphs active:

| Three simulated seconds | GPU physics, original rut sync | CPU physics, deferred contact rebuild |
| --- | ---: | ---: |
| 0.5 m/s straight command: mean frame time | 67.6 ms | 20.8 ms |
| Straight travel | 1.22 m | 1.09 m |
| Straight command: maximum rut depth | 7.1 mm | 6.6 mm |
| RGB / depth / scan messages, including warmup | 46 / 46 / 74 | 35 / 35 / 84 |
| 2 rad/s spin: orientation change with one drive graph | 38.6° | 45.6° |

The CPU mode rebuilt five cleared tiles during the straight run. With both saved drive graphs active, the CPU spin changed orientation by 47.4°. A separate direct-wheel trial moved 0.52 m, made a 7.0 mm rut, and found zero height difference between the runtime field and visible tile points. After Stop it measured zero depth, zero modified tiles, and zero pending tile rebuilds. The launch helper also passed an isolated check: `-CpuPhysics` applied CPU dynamics and MBP before attaching the sand runtime. The saved USD and open GUI were not changed. These tests establish powered movement and sensor delivery in headless Kit; they do not establish equal handling, exact sensor timing, or viewport FPS in the GUI. The roughly 13 cm straight-travel difference remains a handling-calibration limit.

### Historical hardware and scene inventory

- Threadripper PRO 7975WX: 32 cores / 64 logical processors; approximately 256 GiB RAM. The live Kit process used about five core-equivalents in one three-second sample, far below whole-CPU saturation.
- RTX A4000: 16.4 GB VRAM, approximately 7.4 GB used by the running GUI; sampled GPU utilization 67–78%, power about 97–101 W, temperature 75–78 °C. NVIDIA reported no active thermal or power throttling. VRAM exhaustion was not observed.
- The saved stage has 70 render meshes and about 1.90 million triangles. The terrain alone has 1,296,702 triangles on a 1 cm grid and is the sole large static triangle-mesh collider. There are 25 enabled colliders total.
- Three authored render products: 1280×720 viewport, 640×400 OAK camera, and a second 640×480 product pointing at the same OAK camera. Seven lights and seven OmniGraph hierarchies are present. Two drive graphs both subscribe to Twist and target the rover articulation.
- At the time of the original trials, `/physicsScene` used 60 physics steps/s, GPU dynamics, and GPU broadphase. The rover scenes now save CPU dynamics and MBP broadphase. The OAK camera has no authored `OmniSensorAPI` tick rate. RGB and depth were observed through ROS during the controlled runs.

The working 55 kg USD differs from Git HEAD mainly in saved viewport camera pose and several visibility opinions. Restoring the earlier, farther viewport pose in memory changed frame time by 8–9 ms. This is a real view-dependent cost, but the in-memory GUI view may differ from either saved pose.

### Historical controlled timing

Each main comparison used 60 warmup frames followed by 90–120 measured frames. `SimulationApp.update()` was timed around the complete frame. A 120-frame measurement advances simulation time by 2 s. The GUI continued using the GPU, so individual runs have some noise. Repeated GPU and CPU baselines stayed close.

| In-memory condition on the 55 kg scene | Mean frame time | Throughput | Interpretation |
| --- | ---: | ---: | --- |
| GPU physics, all graphs, ROS bridge | 81.3 ms | 12.3 FPS | Controlled baseline |
| CPU physics with MBP, all graphs, ROS bridge | 30.4 ms | 32.9 FPS | Largest measured gain; no render or sensor disabled |
| CPU physics, OAK tick rate 10 Hz | 22.9 ms | 43.7 FPS | RGB/depth still published at approximately 9–10 Hz over the full test interval |
| CPU physics, viewport 960×540 | 25.0 ms | 40.1 FPS | OAK sensor resolution unchanged |
| CPU physics, OAK 10 Hz, viewport 960×540 | 17.8 ms | 56.2 FPS | Combined trial; GUI result must be measured separately |
| CPU physics, camera graph off | 21.3 ms | 46.9 FPS | Camera-off comparison also changes timeline scheduling; see matched Tracy results above |
| GPU physics, earlier far viewport pose | 73.2 ms | 13.7 FPS | Current closer view adds about 8 ms |
| GPU physics, lidar prim and graph off | 82.1 ms | 12.2 FPS | No measurable headless gain; GUI ray/point overlay remains untested |
| GPU physics, all graphs off | 21.9 ms | 45.7 FPS | Playback graph or active-articulation work dominates paused cost |
| GPU physics, both drive graphs off | 30.6 ms | 32.7 FPS | Either drive graph alone keeps the rover active and costs 74–79 ms total |

The CPU-physics and GPU-physics runs settled the base link at approximately 0.0329 m and 0.0333 m in Z respectively after the same simulation duration. In a separate isolated ROS test, a 0.5 m/s Twist command moved the rigid-ground rover 1.20 m under CPU physics versus 1.27 m under GPU physics over three simulated seconds. CPU physics preserves powered movement, but the roughly 5% travel difference still calls for handling validation. Both RGB and depth published with the ROS bridge enabled: 57–58 messages per topic over three simulated seconds at the default cadence; the 10 Hz camera trial delivered 28 per topic over the same warmup-plus-measurement interval. The 640×480 render product had no measurable effect when deactivated alone; the graph may recreate or ignore it.

### Historical terrain collider isolation

With only one drive graph active, the full 1 cm terrain collider measured 79.4 ms/frame. Disabling its collision in memory reduced this to 36.6 ms, but the rover then lacked ground support, so this is an upper bound on contact cost. Keeping terrain support with a collision-only decimated mesh gave:

| Collision grid | Collider triangles | Mean frame time |
| --- | ---: | ---: |
| 1 cm original | 1,296,702 | 79.4 ms |
| 2 cm proxy | 325,000 | 72.3 ms |
| 5 cm proxy | 52,000 | 68.6 ms |
| 10 cm proxy | 13,000 | 60.3 ms |

The visible 1 cm terrain mesh was unchanged in these proxy tests. A 10 cm collision grid is coarse relative to the 9.8 cm wheel radius and requires traction, obstacle, sinkage, and slope acceptance before use. Built-in `meshSimplification` measured 72.8 ms, similar to the 2 cm proxy. CPU physics offers a larger gain without lowering ground resolution.

### Historical sand-mode finding and repair

The original sand scene rendered one 650,000-point terrain mesh while updating small collision tiles. A stationary rut benchmark missed a driving failure. With the ROS bridge enabled and a 0.5 m/s Twist command for three simulated seconds, static sand tiles moved the rover 1.03 m, but the full rut runtime moved it only 0.0085 m. A visual-only full-mesh update yielded zero measured travel. At a 10 Hz OAK rate over four simulated seconds, RGB/depth delivery fell from 38 pairs with static tiles to 5–6 pairs with full-mesh updates. Updating only the small collision tiles preserved 0.92 m travel, 38 RGB/depth pairs, 81 scans, and a 2.8 cm rut. These measurements used the earlier, deeper soil coefficients; the later shallow defaults have not had the same drive benchmark. This isolated the regression to the large rendered-mesh write; the exact renderer or physics invalidation mechanism remains unprofiled.

The repaired builder removes the original mesh faces but keeps its points as the undeformed reference. It renders the same 176 small tiles used for collision and updates only touched tiles. Isolated headless ROS results with a 0.5 m/s command for three simulated seconds were:

| Sand scene, 10 Hz OAK | CPU dynamics + MBP | GPU dynamics + GPU broadphase |
| --- | ---: | ---: |
| Rover travel | 0.91–0.93 m | 1.07 m |
| RGB/depth pairs | 38 | 38 |
| Laser scans | 81 | 81 |
| Maximum rut depth | 2.8–2.9 cm | 3.0 cm |
| Mean headless frame time | 24.1–24.2 ms | 79.3 ms |

A captured 640×400 RGB frame contained terrain imagery, and the earlier persistence behavior reconstructed the rutted height grid from tile geometry with zero measured height difference. Reset now restores the original ground by default unless persistence is explicitly enabled. These historical tests do not establish visual rut quality or controller feel in the GUI. The GUI remained open during the headless tests, and CPU/GPU travel differences include physics-setting and startup effects; they are not a soil calibration result.

### Historical recommendations (November 2026)

These recommendations were written before the December 3 camera and
transport acceptance above. They document the earlier sand/physics work;
do not use their 10 Hz camera setting as the current target.

1. **Use the default CPU physics for sand.** Powered headless driving and steering passed with deferred collision rebuilds. The full GUI now has an automated CPU-mode frame measurement, but controller handling, visible ruts, and lidar rays still need direct operator acceptance. NVIDIA [recommends CPU simulation for scenes with a few rigid bodies or articulations](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/110.0/dev_guide/guides/physics-performance.html). Revisit this setting if GPU-only grains, deformables, or particles replace the empirical sand model.
2. **Validate realtime timeline scheduling with OAK on.** A temporary `useFastMode=false` camera-on setting raised GUI throughput from 43.9 to 57.7 FPS in a static trial and delivered RGB/depth/lidar while driving at 57.0 FPS. It also changes simulation-time progression, so compare `/clock`, image/TF headers, wall time, and controller response before making this the default. The current 24 time codes/s and 60 Hz physics step need a coherent configuration; see Isaac Sim's [multi-tick timing guide](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html).
3. **Keep `-NoOak` for controller sessions that do not need images.** It leaves lidar, TF, clock, driving, and sand active, but its larger apparent FPS gain includes the same timeline scheduling change. With fast mode matched, camera work added about 1.1–2.3 ms/frame. Keep OAK enabled for perception work; reducing its sensor tick rate below 10 Hz did not solve the GUI cost. The 10 Hz default still controls image cadence, per Isaac Sim's [multi-tick rendering guide](https://docs.isaacsim.omniverse.nvidia.com/latest/sensors/isaacsim_sensors_multitick_rendering.html). The older helper `frameSkipCount` is deprecated in the [ROS 2 sensor migration guide](https://docs.isaacsim.omniverse.nvidia.com/latest/migration_guides/isaac_sim_6_0/ros2_sensor_graph_migration.html).
4. **Check sand handling and rut appearance in the GUI.** The tile repair passed powered ROS travel and sensor delivery in headless runs. Soil coefficients and nominal wheel loads still need measurements from the intended sand. A simple plane would gain several GUI FPS but remove wheel-rut contact, so it is only an ablation.

The headless logs also showed unresolved texture references during stage load and repeated PoseTree warnings with ROS enabled. Their per-frame cost was not isolated; the ROS-enabled CPU baseline remained close to the earlier CPU baseline without ROS. They warrant separate visual/TF checks, not prioritization over the measured physics setting.
