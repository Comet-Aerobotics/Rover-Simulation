# Configuration and parity targets

These YAML files express project intent. Some values are loaded directly by ROS or terrain Python; others are checks against values authored in USD. Editing YAML alone does not necessarily change an open Isaac Sim stage.

Use the [published interface contract](../docs/interfaces.md) to connect each
configuration file to the topics or artifacts it controls and to see which
runtime check demonstrates that the configured behavior is actually active.

| File | Main values | Runtime consumer / authority |
| --- | --- | --- |
| `terrain.yaml` | DEM paths, grid size/resolution, collision expectation, rut coefficients | `terrain/` and sand runtime read it; ground prim is still authored in USD |
| `joy.yaml` | Driver deadzone, repeat rate, device defaults | ROS Joy node(s); launch overrides `device_id` with selected WSL `/dev/input/jsN` IDs |
| `controller.yaml` | Axis indices, shaping, Twist rate, deadman index | Teleop stays disarmed until a verified deadman index is configured and pressed |
| `ros.yaml` | Intended Humble/Fast DDS/domain 0 settings | Parity reference; actual container/Kit environment comes from Compose, `.env`, and launcher |
| `simulation.yaml` | Scene path, stage scale, robot joints/geometry, camera topics | Documentation/parity record; USD is authoritative for active prim values |
| `nav2.yaml` | Nav2 controllers, costmaps, footprint radius, speed limits | Loaded by `navigation.launch.py`; conservative targets need runtime acceptance |
| `waypoints.yaml` | W1→W2→W3 map poses | Loaded by `fixed_trajectory`; the current three map poses planned and completed in a live canonical-scene Nav2 run |

For example, `simulation.yaml` retains the legacy `estimated_total_mass_kg` name for the user's measured 55 kg total. The canonical USD authors 53.092 kg on the base link and 0.477 kg on each of four wheels; center of mass and inertia remain geometry-derived. The imported standalone differential drive graph has different wheel geometry, but it is inactive in the composed scene. Verify the composed scene before treating a YAML parity value as a physical measurement.

See [terrain variables](../docs/terrain.md), [rover parameters](../docs/rover.md), [ROS flow](../docs/ros2.md), [SLAM and navigation](../docs/mapping.md), and [sensor outputs](../docs/sensors.md). Local installation paths and ROS domain overrides belong in `.env`, not in these shared YAML files.
