# Documentation conventions

Use these rules when describing current project behavior. The purpose is to
make each Markdown page answer the same practical questions: what data or
artifact exists, why it exists, what publishes or creates it, how the pipeline
works, how to check it, and whether the required criterion has been met.

## Current behavior versus target behavior

- Mark observed behavior as **verified**, **partially verified**, or **open**;
  name the scene, launch mode, host/runtime, and evidence when those affect the
  result.
- Call a configured frequency, calibration, or quality level a **target** until
  a measurement meets it. Keep target and measured rate in the same passage.
- Distinguish structural audits, unit tests, headless simulation, and GUI or
  physical acceptance. None substitutes for the others.
- Keep dated migration/performance records historical. Point them to current
  guides and do not update a historical result as if it were a new measurement.
- Update the root changelog for every commit, naming the task, the detailed
  problem and affected service, the fix, verification, and remaining limits.
  Follow [AGENTS.md](../AGENTS.md) for the required entry format.
- Do not call mock, synthetic, or fixture data a live Isaac/ROS result. State
  any fallback behavior and its effect on the test's meaning.

## Describing a published output

For a ROS topic, document:

1. Exact topic name and message type.
2. Publisher and launch mode; identify the owning USD graph or ROS node.
3. Purpose and consumer.
4. Frame, units, time source, and expected rate when relevant.
5. Source file/script/config and the command that enables it.
6. A payload-level verification command and the acceptance result/limit.

For a generated file, document its producer, input frame/units, output path
and format, downstream use, and whether it contains RGB/metadata. Keep the
ground-truth and reconstructed frames explicit. Topics with only a discovered
publisher are not accepted as useful data until a payload and consumer are
checked.

## Source ownership and project names

- `scenes/Rover_Simulation.usd` is the only maintained scene of record.
  `scenes/historical/jackal_base_simulation.usd` is the archived Jackal baseline.
  Generated sand scenes are disposable derivatives; archived/candidate scenes
  are not current runtime sources.
- The saved USD owns composed prims, Action Graphs, and runtime-authored physics
  properties. YAML may configure ROS or terrain code, or record a parity
  target; identify which role applies instead of implying all YAML is loaded.
- Mapping launch hooks may add graph nodes or change publisher topics in
  memory. Explain that this does not permanently alter the canonical USD.
- Isaac GUI keyboard drive, joystick teleop, and Nav2 can each publish
  `/cmd_vel`; describe them as separate modes and avoid implying a mux or
  simultaneous ownership.
- Link to the implementation, not just a directory. Use repository-relative
  paths, exact topic spelling, ROS message types, SI units, and frame names.
- Document scripts as read-only audit, artifact generator, scene writer, or
  live runtime helper. State side effects and safe output location.

## Page structure

Subsystem guides should normally have sections for purpose/scope, current
outputs, implementation and script map, configuration/source authority,
verification, and open acceptance. A short README may summarize and link to a
deeper guide. Historical/archive/readme notices should clearly say when they do
not describe a current publisher or runtime. See the [published interface
contract](interfaces.md) for the current topic/frame/artifact index.
