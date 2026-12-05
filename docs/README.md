# Simulation documentation

Start at the [root README](../README.md) for launch commands and scene selection. Use these guides for the details of each subsystem:

For the canonical topic, frame, export, and acceptance contract, start with
[Published interfaces and evaluation artifacts](interfaces.md). Subsystem
guides below explain the owning USD graphs, ROS nodes, configuration, and
scripts in context.

All current guides follow the [documentation conventions](documentation-conventions.md)
for source ownership, runtime evidence, target versus measured performance,
and the distinction between live and mock behavior.
The root [changelog](../CHANGELOG.md) records each commit's task, affected
service, problem, fix, and verification under the rule in
[AGENTS.md](../AGENTS.md).

| Guide | Questions it answers |
| --- | --- |
| [Architecture](architecture.md) | Which process or file owns each part of the simulation? |
| [Rover](rover.md) | Which body, joints, colliders, masses, and drive parameters move the vehicle? |
| [Terrain](terrain.md) | How are DEM heights, static collision, and live sand ruts produced and checked? |
| [2027 Lunabotics simulation requirements](lunabotics-2027-simulation-requirements.md) | Which guidebook and PDR values define the competition arena, BP-1 material, robot constraints, mission, and scoring? |
| [Regolith integration plan](regolith-integration-plan.md) | In what order should the Artemis scene, particles, conserved soil, mechanism, ROS, scoring, and validation be built? |
| [Regolith technology assessment](regolith-simulation-assessment.md) | Why is a hybrid Isaac Sim model recommended, and what is the OmniLRS fit? |
| [Environment](environment.md) | Which LunaLab structures, rocks, lights, and materials affect the scene? |
| [Sensors](sensors.md) | What camera, lidar, TF, and clock outputs exist and how can they be checked? |
| [ROS 2](ros2.md) | How does joystick input become a wheel command, and what are the topics? |
| [Published interfaces](interfaces.md) | What does each ROS topic or export publish, why does it exist, how is it implemented, and what acceptance evidence exists? |
| [Documentation conventions](documentation-conventions.md) | How do we distinguish saved configuration, live behavior, targets, measurements, and mock tests? |
| [Mapping](mapping.md) | How do RTAB-Map, Nav2, waypoints, ground truth, and metrics fit together? |
| [Action Graphs](isaac/action-graph.md) | Which graph in the USD owns each command or sensor path? |
| [Launch](setup/launch.md) | How do you start, select a scene, diagnose, and stop the stack? |
| [Remote controller](setup/remote-controller.md) | How do you share a controller over Tailscale/USB-IP and select a split pair? |
| [Troubleshooting](troubleshooting.md) | What should be checked when a visible or ROS behavior fails? |
| [Performance](performance-analysis.md) | Which costs were measured, under what conditions, and what remains to test? |
| [Benchmarking](benchmarking.md) | How do we repeat NVIDIA reference, rover full-stack, GPU sampling, and Tracy measurements? |
| [Known issues](known-issues.md) | Which findings are confirmed, provisional, or awaiting GUI acceptance? |
| [Acceptance record — 2026-12-01](acceptance-2026-12-01.md) | What did the earlier Windows/WSL camera, point-cloud, RGB, sand, and controller runs measure before the December 3 camera target update? |

The [inventory](inventory.md), [migration notes](migration.md), and [source manifest](source-manifest.md) record provenance and earlier snapshots. Their dated observations should not override the current code, saved USD, or a fresh runtime check. Paths and parameter values in the subsystem guides were checked against this repository's current source and scene composition; a modified working scene can differ from the tracked canonical USD.
