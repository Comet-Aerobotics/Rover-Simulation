# Rover model and motion

The canonical [Rover Simulation scene](../scenes/Rover_Simulation.usd) embeds the team's [Conveyor Rover Chassis CAD asset](../assets/robots/conveyor_rover/conveyor_rover_chassis.usd) in the LunaLab environment. `/Rover` is the active articulation. The standalone saved USD contains no `/jackal` prim or paths targeting it; the [preserved Jackal scene](../scenes/historical/jackal_base_simulation.usd) is a historical source, not a runtime dependency.

## Drive and physics

```text
/cmd_vel (Twist: linear.x, angular.z) -> /Rover/ActionGraph
  -> DifferentialController -> four articulation wheel joints
  -> sphere wheel colliders -> LunaLab terrain
```

| Component | Saved path or value | Role |
| --- | --- | --- |
| Articulation root | `/Rover` | Controller and pose target |
| Chassis | `/Rover/base_link` | Main rigid body and sensor parent |
| CAD body | `/Rover/base_link/CADBody/RenderProxy` | Original CAD geometry merged into one embedded render mesh; excavator and conveyor are visual-only |
| Wheel links | `/Rover/{front,rear}_{left,right}_wheel_link` | Separate full-detail CAD wheel visuals and sphere colliders |
| Wheel joints | `/Rover/base_link/{front,rear}_{left,right}_wheel` | Revolute, Y-axis joints recognized by the controller |
| Drive geometry | 0.155 m tire and collider radius; 0.58 m physical left-right spacing | Measured from the imported CAD |
| Effective steering track | 1.5 m | Empirical skid-steer controller and wheel-odometry setting; not a physical dimension |
| Body contact | 0.53 × 0.36 × 0.25 m box | Approximation for the central chassis; excavator/conveyor remain visual-only |
| Mass | 53.092 kg base + four 0.477 kg wheels | Provisional 55 kg simulation setting inherited from the old rover, **not** a measurement of the new CAD |

The CAD source uses centimeters with Y vertical and Z along its wheelbase. `/Rover/base_link/CADBody` scales it by 0.01 and rotates it into the Z-up, meter-based scene; the rover base frame points +X forward and +Y left. The saved scene embeds the original CAD geometry in merged meshes rather than referencing the CAD at runtime. Wheel joints use axle centers derived from the CAD geometry. The 0.155 m sphere wheel colliders match the tread's outer radius; the diagonal visual treads do not themselves collide with the rigid terrain. Spheres extend farther sideways than the 0.12 m visual tires. The 1.5 m effective track accounts for lateral scrub of four-wheel skid steering, while actual wheel spacing remains 0.58 m. It is a terrain-specific control calibration, not an assertion of physical geometry. [NVIDIA's Isaac performance guide](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/reference_material/sim_performance_optimization_handbook.html) lists cylinders and spheres as wheel contact approximations. The saved scene has 60 physics steps/s; the launcher selects CPU PhysX/MBP by default. Mass, tire forces, and handling still need physical calibration.

The imported CAD establishes visible dimensions and approximate wheel-center spacing. A read-only traversal including instanced mesh proxies found no physics joints or mass properties. It does not specify loaded tire radius, compliance, wheel suspension travel, motor limits, or the new rover's operating mass and center of mass. Four parts named linear bearings are under `MidSup`; their names do not establish wheel suspension. The **simulation** has rigid wheel mounts, but this export does not prove the physical rover does. See the [handling diagnostic](handling-diagnostic-2026-12-16.md) before interpreting motion as hardware performance.

A December 16 saved-USD triangle count found 3,109,416 triangles in the raw Conveyor CAD. The historical Jackal rig had 87,531 triangles, including 63,276 in the shared OAK enclosure and 24,255 in the body and wheels. An earlier heavily simplified rover visual was rejected because it looked jagged. The canonical scene preserves the original CAD geometry in five merged render meshes (body plus four wheels). The initial raw-CAD GUI run measured 14.47 Kit updates/s; separate diagnostics found expensive cylinder wheel contact. With sphere contact and merged visuals, the canonical scene measured 65.2 Kit updates/s over 15 wall seconds with lidar viewport drawing enabled. These comparisons implicate both draw-call/scene complexity and wheel-terrain collision cost; triangle count alone did not explain the slowdown.

The CAD includes excavation and conveyor shapes but no verified actuator, bucket collision, material-transfer model, motor curve, or ROS interface. Those mechanisms are not controllable yet. The retained behaviors are drive, sensing, TF, odometry, and clock publication. See [Action Graphs](isaac/action-graph.md) and the [interface contract](interfaces.md).

## Verification

On December 16, 2026, the saved canonical scene ran in the Isaac Sim 6.1 GUI with CPU PhysX/MBP, Minimal Textured rendering, and 1280×800 OAK at 30 Hz. A 15-wall-second sample measured 65.2 Kit updates/s without ROS subscribers; a separate same-mode 15-second historical Jackal baseline measured 50.2. A separate 15-wall-second WSL/Docker subscriber check received 825 RGB and depth images each, 826 of each CameraInfo, 137 900-range scans, 826 clocks, 824 odometry messages, and 824 TF messages. A four-phase real-DEM probe moved in all commanded directions, but a subsequent time-series check exposed a forward stall at a depression and large gaps between constant wheel-speed targets and actual wheel speeds. Four wall seconds of command advanced about 11 simulation seconds, so endpoint motion alone did not establish normal handling. Unsaved trials of extra solver iterations, a finite motor-force cap, lower drive damping, and compliant wheel contact did not clear the forward stall; an unsaved spring-joint topology trial did not produce a valid articulation result. See the [dated handling diagnostic](handling-diagnostic-2026-12-16.md). Sustained mapping/Nav2, physical tire and motor calibration, and excavation/conveyor behavior remain open.

On December 18, a GUI keyboard-drive check with this stage playing sent W as `linear.x = 0.15` on `/cmd_vel` to the Isaac subscriber, then sent zero on release. Pressing Space left playback running after the keyboard helper removed the Play/Pause shortcut. A synthetic W+Space key sequence sent `linear.x = 0.30` through the live ROS path. The checks establish keyboard input and ROS command delivery; sustained rover travel under held keys and accelerated motion remain unverified. See the [keyboard launch instructions](setup/launch.md).

Run `isaac/diagnostics/validate_action_graph.py` in an Isaac Kit Python environment to audit saved routes. Launch the canonical scene using [launch instructions](setup/launch.md), press Play, and use the [PowerShell-safe drive probe command](setup/launch.md#manual-drive-probe) for a visible forward/reverse/turn sequence. The container wrapper `scripts/linux/run_drive_probe.sh` sources ROS Humble and forwards options to `drive_rover_probe.py`. Check actual odometry deltas, wheel motion, `/scan`, RGB/depth/CameraInfo, TF, and `/clock` payloads independently. The historical December Jackal controller measurements do not establish handling for this new rover.
