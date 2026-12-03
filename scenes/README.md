# USD scenes

`CAMERASYNCSSMOETIMES.usd` is the only tracked scene and the current source of
truth for the rover, OAK camera, LunaLab terrain, lidar, and Action Graphs. The
Windows scene picker selects it automatically even when generated derivatives
are present. Record its revision and launch mode with every test result.
It saves the 1280×800 OAK render product, 30 Hz camera tick, matching pinhole
intrinsics, repaired drive graph, and a 24-hour playback range. The launcher
selects Minimal Textured rendering and matched dynamic TCP camera transport;
those process settings are not baked into the USD. See
[performance analysis](../docs/performance-analysis.md) for the live target
check and visual tradeoff.

The scene authors Isaac-side publishers and the `/cmd_vel` subscriber graph.
Mapping mode adds `/joint_states` and changes odometry ownership in memory via
the launcher hook. See the [published interface contract](../docs/interfaces.md)
for the full ROS topic/frame map and acceptance state.

The canonical root composes [`rover_rgb_material.usda`](rover_rgb_material.usda)
to bind the terrain to a project-local diffuse material. Keep this sublayer
alongside the scene so the ground appearance does not depend on missing texture
files.

`terrain/build_sand_scene.py` can generate the Git-ignored
`CAMERASYNCSSMOETIMES_SAND_CANDIDATE.usd` beside the source for optional rut
experiments. The generated file is a derivative, not a second maintained
scene. Its camera topics and graphs come from the canonical source at build
time. Rebuild it after canonical USD changes if sand mode needs those changes.
The sand launcher rejects a derivative older than the canonical scene.

The older 55 kg scene used by historical performance and controller probes is
no longer in this directory. Its results do not establish the current scene's
mass, handling, or sensor performance. See [launch](../docs/setup/launch.md),
[terrain](../docs/terrain.md), and [mapping](../docs/mapping.md).
