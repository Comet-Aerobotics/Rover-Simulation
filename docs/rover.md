# Rover model and motion

The selected robot is a local Jackal USD asset composed under `/jackal`. Its body, four wheel links, collision shapes, revolute joints, and sensor mounts are in the USD hierarchy. ROS supplies a desired planar velocity; an Isaac Sim differential controller turns it into wheel commands. The saved scene, not `config/simulation.yaml`, determines the actual physics values at runtime.

The [interface contract](interfaces.md) distinguishes the teleop/Nav2
`/cmd_vel` sources, Isaac drive graph, teleop odometry, and mapping wheel
odometry. This guide focuses on the physical path, geometry authority, and
checks needed to judge rover motion.

## Motion path

```text
/cmd_vel (linear.x, angular.z) → ROS2SubscribeTwist → BreakVector3
  → DifferentialController → IsaacArticulationController
  → four revolute wheel joints → contact with terrain and obstacles
```

| Part | Saved path or value | Why it matters |
| --- | --- | --- |
| Articulation root | `/jackal` | Target for wheel commands and pose reads |
| Chassis | `/jackal/base_link` | Main mass and rover-mounted sensor parent |
| Wheel links | `/jackal/{front,rear}_{left,right}_wheel_link` | Wheel pose and collision; sand runtime samples these links |
| Wheel joint tokens passed to controller | `front_left_wheel`, `front_right_wheel`, `rear_left_wheel`, `rear_right_wheel` | These match the four composed revolute joints under `/jackal/base_link/` |
| Active intended drive graph | `/jackal/ActionGraph` | Subscribes to `/cmd_vel`; radius 0.098 m, wheel separation 0.3755 m |
| Imported standalone drive graph | `/jackal/ROS2_Graph/DriveGraph` | Kept active in the reusable Jackal asset, but inactive in composed rover scenes; it does not compete with the scene controller |
| Wheel collision | Four cylinder colliders | Contact geometry is distinct from wheel render meshes |

The saved drive graph connects subscriber execution, direct linear velocity, angular velocity, and playback `deltaSeconds` to the differential controller. Direct linear velocity is correct at 1 meter per USD unit; the previous conversion node returned zero. A physical Stadia button-0 forward/reverse test moved the canonical rover, and a later 0.1 m/s probe moved odometry about 7 cm while the camera was active. The graph's numerical acceleration and speed limits have not been calibrated as SI limits; stopping distance and long route handling still need acceptance. [Action Graphs](isaac/action-graph.md) lists the graph and audit procedure.

## Mass and physics variants

| Scene | Authored base-link mass | Wheel mass | Interpretation |
| --- | ---: | ---: | --- |
| Canonical `scenes/CAMERASYNCSSMOETIMES.usd` | `53.092` kg | Four × `0.477` kg | Explicit 55 kg total, using the user's measured value. The base-link mass is authored in the scene root layer. |
| Generated sand derivative | Copied from canonical | Same four wheel values | The current generated sand scene inherits the same 55 kg total. |

The user confirmed 55 kg as the modified rover's measured total mass. `config/simulation.yaml` retains this value under its legacy `estimated_total_mass_kg` key. The canonical USD now authors 53.092 kg on the base link and retains the four 0.477 kg wheel masses. PhysX still derives the base link's center of mass and inertia from the geometry because those values are not physically measured; contact and handling require runtime acceptance. The former 55 kg working candidate is no longer in the active scene directory.

The stage is Z-up, 1 m per USD unit. The saved `/physicsScene` now uses CPU dynamics and MBP broadphase with 60 physics steps per second. A headless comparison found CPU dynamics substantially faster for this small rover scene while retaining powered motion. Use `-GpuPhysics` for a comparison launch; GUI handling and soil calibration still need acceptance. See [performance analysis](performance-analysis.md).

## Checks to make after a change

| Test | Observe | If it fails, inspect |
| --- | --- | --- |
| Joint mapping | Four wheel DOFs present and commanded by one graph | Graph joint tokens, articulation target, referenced asset variant |
| At rest | Wheels settle on visible terrain without persistent bounce or sinking | Body mass, wheel collision, terrain collider, overlapping obstacles |
| Straight command | Base moves forward and wheels rotate in the expected direction | `/cmd_vel`, imported graph activation, wheel ordering, radius |
| Turn command | Rover yaws in the commanded direction | Left/right order, angular axis mapping, wheel separation |
| Sand traversal | Ruts form beneath contacted wheels and rover responds to them | Sand runtime readiness, tile collision, wheel pose/ground query |
| Stop input | Motion command returns to zero after stale Joy input | Teleop's 0.5 s freshness timeout and ROS topic flow |

Use `isaac/diagnostics/validate_action_graph.py` for saved graph structure and `isaac/diagnostics/runtime_acceptance.py` for a controlled runtime contact check. A structural pass cannot establish traction or safe driving. Record the exact scene variant and physics setting with every handling result.

**Terms:** an *articulation* is the connected rigid-body/joint model; a *revolute joint* lets a wheel rotate about one axis; a *collider* is the contact shape PhysX uses; a *render mesh* is what the camera/viewport sees. These can disagree even when the scene looks correct.
