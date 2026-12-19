# Known issues and validation status

Reviewed December 16, 2026 against the named Conveyor Rover scene and
historical Jackal probes. `scenes/Rover_Simulation.usd` became canonical on
December 16. A full-GUI CPU PhysX/MBP launch delivered camera, lidar, clock,
odometry, and TF to WSL/Docker over 15 wall seconds; a 15-second Kit sample
measured 65.2 updates/s. The four-phase drive probe moved in all commanded
directions on the rigid DEM, but a time-series check found a crater stall and
erratic actual wheel speeds. The older rate and mapping
results below describe the Jackal unless labeled otherwise. The
[interface contract](interfaces.md) is the current topic and acceptance
record; [benchmarking](benchmarking.md) contains the full-stack measurements.
The [December 1 acceptance record](acceptance-2026-12-01.md)
is a dated snapshot of the older configuration.

## Current acceptance

- **Conveyor Rover bogs at the DEM depression.** A December 16 GUI time-series
  probe found that a four-wall-second forward command lasted about 11 simulation
  seconds, but the root advanced only 0.58 m against roughly 1.7 m commanded.
  Near world Y = -0.60 m, the rover advanced just 0.03 m over 4.5 simulation
  seconds. The rear-left wheel lost contact, the front-right touched a slope
  lightly, and two diagonal wheels carried nearly all the load. All four joint
  targets stayed at +0.968 rad/s while loaded wheels sometimes rotated backward.
  During reverse, the front-right wheel also frequently rotated against its
  steady -0.968 rad/s target while contacting the depression slope. Turn targets
  were steady while actual wheel speeds varied and yaw lagged.
  The [handling diagnostic](handling-diagnostic-2026-12-16.md) has the measurements.
  Unsaved tests of solver iterations, a motor-force cap, lower drive damping,
  and compliant sphere contact did not clear the forward stall. A spring-joint
  topology trial did not produce a valid articulation result and was discarded.
  The imported CAD gives wheel dimensions but no mass or
  motor specification. The mechanical lead confirms fixed wheel mounts;
  loaded tire properties, mapping/Nav2, and
  turn-rate calibration remain open.
- **Isaac startup still emits vendor warnings.** The missing LunaLab textures,
  invalid window icon, and TGS velocity-iteration warning were addressed.
  The full Isaac Sim 6.1 application still logs OpenUSD converter import-order,
  deprecated Semantics/timeline, animation-graph Python registration, USD
  stage-reference/material-binding, and diagnostics-muted warnings. Those were
  also seen with the historical scene; no warning-free startup is claimed.

## Historical Jackal acceptance

- **Camera target: verified in teleop, with one point-cloud consumer, and in a headless mapping/Nav2 route.**
  The saved scene has a 1280×800 render product, a 30 Hz camera tick, and
  matching pinhole intrinsics. A clean Minimal Textured GUI/WSL run delivered
  38.66 RGB and 38.63 depth images/s for 30 wall seconds, with 38.8 Kit FPS,
  /clock real-time factor 1.286, and exact CameraInfo stamp pairing. A
  separate 30-second run with one Humble depth_image_proc consumer delivered
  32.93 images/s per stream, 33.03 Kit FPS, and RTF 1.097. A December 4
  60-second headless mapping/Nav2 route delivered 30.25 RGB and depth images/s,
  30.21 Kit FPS, and `/clock` RTF 1.008. Its narrow margin, slow `/scan`,
  Nav2 warnings, full GUI mode, and live sand deformation remain open.
- **Rendering fidelity is a tradeoff.** Minimal Textured is the measured
  throughput default. Its captured frame showed textured terrain and rocks
  with simplified lighting and a black sky. The full RTX Real-Time renderer
  measured about 22 Kit FPS on an untouched fresh launch; switching modes
  during playback sometimes raised it above the target, but that behavior
  is not a validated startup configuration. Those were historical Jackal
  measurements. A December 18 GUI check on the Conveyor Rover found that the
  launch hook's `/rtx/minimal/mode=0` made RealTime black and AA mode 3 looked
  heavily speckled. The hook now keeps minimal mode 2 and selects AA mode 4;
  live switching produced a clean lit viewport, but a fresh launch and camera
  payload check of the edited hook remain open. See [launch](setup/launch.md).
- **Controller stopping and handling need calibration.** Holding Stadia
  button 0 after a neutral stick sample enabled forward/reverse driving in a
  physical test; release returned the requested Twist to zero. The teleop
  node also zeros commands when Joy input is older than 0.5 seconds. An
  earlier slow-simulation full-speed test coasted roughly 0.32 m during a
  two-second wall-time zero-command hold. Set and retest an acceptable
  stopping distance at real-time simulation speed before precision driving.
  The optional split-controller layout has not had the same physical check.
- **Dedicated RGB-D visual odometry is absent.** The mapping launch uses
  wheel /odom with RGB-D data for RTAB-Map SLAM and map correction. It does
  not start a separate rgbd_odometry node or publish a distinct visual
  odometry estimate. See [mapping](mapping.md).
- **Mapping, navigation, and sand remain scenario-specific checks.**
  The current 1280×800/30 Hz camera passed a 60-second headless canonical
  RTAB-Map/Nav2 route and produced map/cloud outputs, but `/scan` delivered
  about 5 wall Hz against its 10 Hz target and Nav2 logged planner-rate
  warnings. Sand rut shape, traction, and GUI handling are not calibrated
  against measured soil and wheel loads. See [mapping](mapping.md),
  [benchmarking](benchmarking.md), [terrain](terrain.md), and the dated
  [acceptance record](acceptance-2026-12-01.md).

## Resolved or ruled out

- **Terrain object count:** the saved scene has 66 active Mesh prims, not
  hundreds of thousands. Its terrain has 650,000 vertices and 1,296,702
  triangles in one Mesh. Hiding the terrain visual barely improved the
  earlier depth-slow condition. The current main camera bottleneck was in
  rendering, image publication, and transport.
- **Camera publication and Windows–WSL delivery:** an orphaned
  depth_image_proc process in another WSL distro subscribed to /oak/depth
  and added hidden backpressure. It was stopped. UDP delivery lost
  full-size images across the host boundary; the normal launcher and
  container now use matching dynamic TCP data transport with UDP discovery.
  One intentional in-container point-cloud consumer passed the target.
- **Short timeline:** the old saved end after 4.17 seconds caused playback
  loops during probes. The canonical scene now saves a 24-hour range.
  Extending the timeline alone did not cure the slow Real-Time renderer.
- **Controller command path:** the saved drive Action Graph now connects
  subscriber execution, linear and angular Twist components, and playback
  delta time to the differential controller. The former stage-unit
  conversion returned zero linear velocity. The imported standalone drive
  graph remains inactive in the composed rover scene. The saved validator
  reports zero graph issues, a physical Stadia test moved the rover, and a
  later low-speed direct command moved odometry with the camera active.
- **Image/CameraInfo timestamp mismatch:** the older warning involved a
  consumer using /camera_info instead of /oak/depth/camera_info. Current
  30-second RGB and depth probes paired every received image with its
  CameraInfo stamp. CameraInfo can arrive before its same-stamp image; a
  topic name or arrival order alone is not proof of timestamp skew.
- **Duplicate ROS ownership and shutdown warnings:** the launch hook
  deactivates the imported drive graph, routes TF through
  IsaacComputeTransformTree without a duplicate base_link edge, uses the
  bridge-owned ROS context for publishers, and disables the mapping-only
  JointStateGraph in teleop. The project stop script targets its selected
  container. The legacy cometbot_dev container may exist, but its Joy and
  teleop processes must not compete on the same ROS domain.
- **Mixed-distribution depth warnings:** a Jazzy point-cloud process on
  Isaac Humble's domain produced CDR sequence warnings in earlier tests.
  Run the project depth_image_proc launch in the Humble rover container.

Older referenced USDC assets may still emit crate-version deprecation
warnings, and Isaac Sim may migrate graph nodes in memory and mark a stage
unsaved. Review a proposed stage save instead of treating that marker as a
reason to overwrite the canonical USD.
