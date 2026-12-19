# Isaac Sim integration

The USD stage owns the live robot, environment, sensor prims, and Action Graphs. This folder contains inspection, launch-hook, and sand-runtime code; it is not a second scene definition.

The launch hook is also responsible for mapping-only runtime wiring: it moves
Isaac's pose odometry to `/sim/ground_truth/odom` and creates the
`/joint_states` graph before ROS wheel odometry owns `/odom`. These changes
are in-memory. See the [interface contract](../docs/interfaces.md) and
[mapping guide](../docs/mapping.md) for mode-specific publications.

| Path | Role |
| --- | --- |
| `diagnostics/open_scene_on_start.py` | Opens the launcher-selected USD inside Kit, selects Basic or regular RTX rendering, and attaches sand runtime when requested |
| `diagnostics/validate_action_graph.py` | Read-only saved graph audit |
| `diagnostics/audit_scene_geometry.py` | Read-only composed mesh, collider, and camera inventory; counted 66 active Mesh prims in the current canonical scene |
| `diagnostics/start_app_fps_probe.py` | Samples live Kit update FPS through the repository Isaac MCP extension; writes results under ignored `work/` |
| `keyboard_drive.py` | GUI-only W/S/A/D rover commands with Space acceleration; publishes `/cmd_vel` while a direction is held and yields to joystick teleop or Nav2 publishers |
| `diagnostics/inspect_stage.py`, `runtime_acceptance.py` | Stage inventory and controlled runtime checks |
| `diagnostics/set_rover_mass.py` | Opt-in scene mass edit helper; inspect target before using |
| `diagnostics/prepare_local_jackal_scene.py` | Writes a separate candidate with local Jackal references |
| `terrain/sand_runtime.py` | Samples wheel motion/contact and rebuilds touched visible collision tiles during Play |

Read-only USD scripts need Python with `pxr` bindings (`py -m pip install -e ".[usd-audit]"`); live helpers need Isaac Sim's Python and an active stage. Scene-editing helpers should target separate candidate files. The selected stage has seven OmniGraph hierarchies: two drive paths, one OAK camera graph, lidar, TF, clock, and a connection-test clock graph. See [Action Graphs](../docs/isaac/action-graph.md), [rover](../docs/rover.md), [sensors](../docs/sensors.md), and [launch](../docs/setup/launch.md) before editing any of them.
