# Known issues and validation status

Reviewed December 3, 2026 against the saved canonical scene and live
Isaac Sim 6.1, ROS 2 Humble, and Windows–WSL probes. The
[interface contract](interfaces.md) is the current topic and acceptance
record; [performance analysis](performance-analysis.md) contains the camera
measurements. The [December 1 acceptance record](acceptance-2026-12-01.md)
is a dated snapshot of the older configuration.

## Current acceptance

- **Camera target: verified in teleop and with one point-cloud consumer.**
  The saved scene has a 1280×800 render product, a 30 Hz camera tick, and
  matching pinhole intrinsics. A clean Minimal Textured GUI/WSL run delivered
  38.66 RGB and 38.63 depth images/s for 30 wall seconds, with 38.8 Kit FPS,
  /clock real-time factor 1.286, and exact CameraInfo stamp pairing. A
  separate 30-second run with one Humble depth_image_proc consumer delivered
  32.93 images/s per stream, 33.03 Kit FPS, and RTF 1.097. Full RTAB-Map/Nav2,
  live sand deformation, and long route driving have not had the same
  sustained target check.
- **Rendering fidelity is a tradeoff.** Minimal Textured is the measured
  throughput default. Its captured frame showed textured terrain and rocks
  with simplified lighting and a black sky. The full RTX Real-Time renderer
  measured about 22 Kit FPS on an untouched fresh launch; switching modes
  during playback sometimes raised it above the target, but that behavior
  is not a validated startup configuration. Use the RealTime launcher option
  when its appearance matters more than the measured throughput.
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
  A prior headless canonical run produced a map and cloud and completed
  W1→W2→W3, but Nav2 logged missed controller/planner rates and progress
  recoveries. Sand rut shape, traction, and GUI handling are not calibrated
  against measured soil and wheel loads. The current 1280×800 camera target
  has not been validated while those full stacks run. See
  [mapping](mapping.md), [terrain](terrain.md), and the dated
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
