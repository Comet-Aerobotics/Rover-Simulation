# File ownership

This short table identifies authority and editing boundaries. The [published
interface contract](../interfaces.md) traces those owners to ROS outputs,
consumers, artifact producers, and acceptance evidence.

- Stage, robot articulation, sensors, and OmniGraph: canonical standalone `scenes/Rover_Simulation.usd` with the Conveyor Rover Chassis at `/Rover`. It contains the LunaLab environment and transferred sensor/control rig; there is no `/jackal` prim or dependency on the preserved source scene.
- Shared robot and terrain settings: `config/simulation.yaml`; Joy/Twist parameters: `config/controller.yaml`; middleware/domain: `config/ros.yaml`.
- ROS runtime code: `ros2/cometbot_ws/src/cometbot_control`; no application code is loaded from `legacy/`.
- Terrain generation/repair/audit: `terrain/`; validators do not launch simulation or send ROS commands.
- Container and DDS settings: `docker/`; no fixed DDS initial peer.
- Host setup and diagnostics: `scripts/`.
- Selected original scripts: `legacy/archived_scripts/`; full broad intake and Git state: adjacent `AIAA-Isaac-Sim-Rover-source-archive/`; scratch tools: ignored `work/`.

When a USD-owned property is mirrored in YAML, the USD remains runtime authority and docs identify the parity check. Never generate a second Action Graph that can drift from the stage.
