# Changelog

Each commit needs its own dated entry under **Unreleased**. Entries record
the task, the detailed problem and affected service, the fix, and the
verification or remaining limit. See [AGENTS.md](AGENTS.md).

## Unreleased

### 2026-12-18 — Record mechanical lead inputs for rover calibration

- **Tackled:** Record the confirmed wheel mounting and the measurements still needed to calibrate the Conveyor Rover simulation.
- **Problem and service:** The rover and scene guides treated suspension as unknown from the CAD export, while the mechanical lead had confirmed the physical rover uses fixed wheel mounts and independent left/right drive. The documentation workflow also lacked a clear method for measuring loaded wheel radius and center of mass; the Isaac Sim scene still uses provisional mass, tire radius, and steering calibration.
- **Fix:** Updated `docs/rover.md`, `docs/known-issues.md`, `docs/handling-diagnostic-2026-12-16.md`, `scenes/README.md`, and the root README with the lead's no-suspension report, estimated no-regolith mass and center-of-mass direction, and measurement instructions. Kept estimates distinct from measured parameters and historical test results.
- **Verification and limits:** Reviewed the documentation changes against the saved scene's existing fixed wheel topology and provisional values; Markdown diff and whitespace checks passed. This was a documentation-only update. Loaded rolling radius, mass, center of mass, motor limits, slip, and handling have not been measured or validated on the physical rover, and no Isaac Sim acceptance run was performed for these notes.

### 2026-12-18 — Restore lit RTX rendering while keeping Basic as the default

- **Tackled:** Restore a clean regular-lighting view of the Conveyor Rover, make Basic/Regular changes reliable in a running Isaac Sim session, and keep Basic lighting as the startup default.
- **Problem and services:** The December 3 Isaac Sim launch hook selected Minimal Textured by default and set `/rtx/minimal/mode=0` when requesting RTX Real-Time. On the current Isaac Sim 6.1 GUI, that combination produced an entirely black viewport. After changing the minimal mode to 2, the default AA mode 3 still left RTX imagery heavily speckled. The saved LunaLab lights were the same as in the historical Jackal scene; temporary brighter lights and a dome did not resolve the black frame.
- **Fix:** `isaac/diagnostics/open_scene_on_start.py` now keeps `/rtx/minimal/mode=2` for both renderer selections, selects AA mode 3 for Basic and AA mode 4 for RealTime. `scripts/windows/start_isaac_sim.ps1` now defaults to Minimal Textured even with `-NoOak`; RealTime requires an explicit switch or environment setting. Documented the December 3 transition, the live switch sequence, and the distinction between old and current image-quality evidence in the launch and rendering guides.
- **Verification and limits:** In the already-running Isaac Sim 6.1 GUI with `scenes/Rover_Simulation.usd`, a live A/B/A check showed RealTime black with minimal mode 0 and visible with mode 2; AA mode 4 removed the strong speckling seen with mode 3. A Basic → Regular live switch produced distinct visible captures with the rover in view. The temporary dome probe was removed; the lidar's ray/point debug overlay was hidden in the session layer. The live viewport was then returned to Basic mode. Checked launcher selection for default, `-NoOak`, explicit RealTime, and `ROVER_RENDER_MODE=RealTime` without starting Kit. Fresh-launch behavior with the edited hook, OAK image quality, and sustained driving in RealTime remain unverified. No scene light or canonical USD edit was made for this fix.

### 2026-12-18 — Add Isaac GUI WASD driving with Space acceleration

- **Tackled:** Let the Conveyor Rover receive W/S forward/reverse and A/D steering commands in the Isaac Sim GUI, with Space doubling the requested linear speed.
- **Problem and services:** The saved Isaac drive graph accepted `/cmd_vel`, but the available local teleop path required a USB controller through WSL/Docker. Isaac's Space shortcut also paused simulation playback, and a second keyboard publisher could conflict with joystick teleop or Nav2 on the shared ROS command topic.
- **Fix:** Added `isaac/keyboard_drive.py` to the GUI scene launch hook. It reads held keys, publishes `geometry_msgs/msg/Twist` on `/cmd_vel` only while driving, sends zero on release/pause/window-focus loss, checks for other command publishers, and temporarily removes the toolbar's Space Play/Pause hotkey. Documented the keyboard-only launch and source switching in the root README and ROS/launch/interface guides; added focused mapping tests.
- **Verification and limits:** Two offline mapping tests and Python compilation passed. In the existing Isaac Sim 6.1 GUI process with the canonical stage playing and the joystick teleop node stopped, a physical W key press produced `linear.x = 0.15` in the WSL/Docker ROS subscriber, and release produced a zero Twist; the Isaac graph was the sole subscriber and no other `/cmd_vel` publisher remained. A Space press left the timeline playing after its shortcut was removed. A synthetic W+Space key sequence through the live Kit helper produced `linear.x = 0.30` and zero in WSL. Sustained physical held-key rover travel, accelerated motion, and automatic helper installation on a fresh GUI launch remain unverified.

### 2026-12-16 — Archive the Jackal baseline and separate scene sources

- **Tackled:** Move the previous Jackal simulation to `scenes/historical/jackal_base_simulation.usd`, keep `scenes/Rover_Simulation.usd` as the only maintained scene, and update scene paths throughout the repository.
- **Problem and services:** The Jackal baseline, Conveyor Rover CAD import, terrain material layer, and generated sand candidate all appeared beside the canonical scene. Moving the Jackal USD without repairing its relative paths would break OpenUSD composition of its LunaLab, sensor, robot, and material assets. Configuration, diagnostics, evaluation, tests, and documentation still used the old location. The camera graph test also targeted the Jackal while its validator checked `/Rover` and expected the outdated 0.58 m controller track.
- **Fix:** Moved the Jackal USD under `scenes/historical/` and remapped its 16 external references; moved the CAD source to `assets/robots/conveyor_rover/` and material layer to `assets/materials/`. Updated configuration, scene builders and diagnostics, ground-truth export, documentation, and the camera regression test. Corrected the graph validator to expect the saved 1.5 m effective steering track. Added an ignore rule for historical generated candidates.
- **Verification and limits:** Offline OpenUSD opened both saved stages and found `/Rover` and `/jackal` respectively, with no missing local references. The camera graph suite passed 9 tests, the canonical graph audit passed, Python compilation and Git whitespace checks passed. The terrain audit passed topology and collider checks but found 29,937 saved elevations differing from the configured source DEM in both stages (maximum absolute difference about 0.060 m); strict parity remains open. The OpenUSD audit emitted deprecation warnings from older LunaLab assets. No live Isaac simulation was run. Automatic approval review rejected deletion of the ignored `scenes/CAMERASYNCSSMOETIMES_SAND_CANDIDATE.usd` with `blocked by policy`, so that one generated local scene remains on disk outside the commit.

### 2026-12-16 — Make the manual drive probe work in Windows PowerShell 5.1

- **Tackled:** Provide a pasteable command for running the Conveyor Rover's ROS movement test from Windows PowerShell 5.1.
- **Problem and services:** PowerShell 5.1 removed the inner quotes in the prior nested `wsl.exe` / Docker / `bash -lc` example, so Bash received `source` without `/opt/ros/humble/setup.bash` and the rover ROS container never started the drive probe.
- **Fix:** Added `scripts/linux/run_drive_probe.sh` to source ROS Humble inside the mounted container and forward probe arguments without nested quoting. Documented separate PowerShell commands in `docs/setup/launch.md` and linked them from `docs/rover.md`; updated the container script-mount description.
- **Verification and limits:** Checked the wrapper through Windows PowerShell 5.1 with `--help`, confirming that the container loaded ROS Python and accepted probe arguments. The help check did not publish `/cmd_vel` or measure motion; the prior live drive and contact results remain in the dated handling diagnostic. Existing teleop or Nav2 publishers must be stopped before a drive run.

### 2026-12-16 — Make the Conveyor Rover the canonical simulation rover

- **Tackled:** Replace the active Jackal with the Conveyor Rover Chassis in the LunaLab simulation and select `scenes/Rover_Simulation.usd` by default.
- **Problem and services:** The prior scene drove a Jackal while the imported team CAD was only a static two-rover preview. Isaac Sim physics, ROS 2 Bridge sensor routes, wheel odometry, the Windows launchers, and current guides still targeted `/jackal` and its 0.098 m/0.3755 m drive geometry.
- **Fix:** Imported the team CAD to `scenes/conveyor_rover_chassis.usd` and saved `scenes/Rover_Simulation.usd` as a standalone LunaLab scene containing the transferred sensor/control graphs and `/Rover` articulation. The old `/jackal` prim and its paths are absent. Four articulated wheel links retain original CAD detail in merged render meshes; 0.155 m sphere colliders match the tire outer radius and the chassis uses a box collider. Remounted OAK and lidar, set the differential drive and ROS wheel odometry to a provisional 1.5 m effective skid-steer track while preserving 0.58 m physical wheel spacing, and updated camera TF, launchers, sand defaults, configuration, and current documentation. Added a ROS movement probe. Restored seven missing LunaLab textures, provided a valid Isaac window icon, and kept the original lidar viewport ray and point drawing enabled. The inherited 55 kg mass remains provisional and the excavation/conveyor parts are visual-only.
- **Verification and limits:** A fresh Isaac Sim 6.1 GUI launch opened the saved canonical scene and played with CPU PhysX/MBP, Minimal Textured rendering, and 1280×800 OAK at 30 Hz. A saved-stage audit found no `/jackal` prim or path references. Over 15 wall seconds, WSL/Docker received 825 RGB and depth images each, 826 of each CameraInfo, 137 scans, 826 clocks, 824 odometry, and 824 TF messages. A separate 15-second GUI sample with lidar viewport drawing enabled measured 65.2 Kit updates/s versus 50.2 over 15 seconds for the historical Jackal in the same launch mode without ROS subscribers. A subsequent real-DEM time-series drive probe found that a four-wall-second command advanced about 11 simulation seconds; forward travel was only 0.58 m against roughly 1.7 m commanded, and the rover stalled at a depression while joint targets stayed constant and loaded wheels sometimes reversed. The dated handling diagnostic records terrain raycasts, contact forces, and unsaved solver, drive-force, damping, and compliant-contact trials that did not clear the stall. A proposed spring topology did not produce a valid articulation result and was discarded. An instance-aware CAD audit found no physics joints or mass APIs, so physical suspension, wheel, motor, and mass properties remain unknown. The icon, missing-texture, and TGS iteration warnings were resolved; inherited Kit/vendor warnings remain. Full mapping/Nav2, physical calibration, and excavation behavior remain unverified. Automatic approval review blocked deletion of generated candidate scene files (`blocked by policy`), so those files remain in the local ignored workspace.

### 2026-12-14 — Document Isaac Sim 6.1 render modes and ~45 FPS vs. 30.21 FPS workload split

- **Tackled:** Explain the Isaac Sim 6.1 `RealTime` rendering settings behind the ~45 FPS full-GUI observation in `docs/benchmarking.md` and clarify how it differs from the 30.21 Kit FPS December 4 full-stack run.
- **Problem and services:** `docs/benchmarking.md` referenced `MinimalTextured` for the December 4 1280×800/30 Hz RTAB-Map + Nav2 benchmark (30.21 Kit FPS) but did not document the exact Kit `/rtx/rendermode` and `/rtx/minimal/mode` settings or explain why the ~45 FPS `RealTime` figure is not directly comparable to the full-stack mapping/Nav2 run.
- **Fix:** Added a `Render modes (RealTime vs. MinimalTextured) and the ~45 FPS run` section to `docs/benchmarking.md` citing `scripts/windows/start_isaac_sim.ps1 -RenderMode` and `isaac/diagnostics/open_scene_on_start.py` (`/rtx/rendermode = "RealTimePathTracing"`, `/rtx/minimal/mode = 0` vs. `"MinimalRendering"`, mode `2`), and noting that a formal `benchmark_rover_stack.py` capture under `-RenderMode RealTime` has not yet been recorded.
- **Verification and limits:** Verified exact setting names in `isaac/diagnostics/open_scene_on_start.py` and `scripts/windows/start_isaac_sim.ps1`; no live Isaac Sim benchmark was run.

### 2026-12-14 — Restructure README first screen, highlights, and agentic/benchmark framing

- **Tackled:** Improve first-screen clarity for reviewers, reorder Highlights around Nav2/RTAB-Map/terrain evaluation, distinguish the offline SiTL harness from the live MCP fork, and align throughput numbers with measured benchmarks.
- **Problem and services:** `README.md` buried the LunaLab viewport screenshot and benchmark context below the fold, led with unmeasured 60/30 FPS claims, did not spell out AIAA or explain the Windows + WSL 2 host constraint, and did not separate the offline `agentic/` harness from [`coolguy157/isaacsim-mcp-server`](https://github.com/coolguy157/isaacsim-mcp-server).
- **Fix:** Promoted `docs/media/isaac_sim_viewport.jpg` and the MCP fork link to the top of `README.md`, reordered Highlights to lead with Nav2 `W1 → W2 → W3`, RTAB-Map, and Chamfer/RMSE terrain evaluation, moved benchmark caveats (`30.21 Kit FPS` routing, `/scan` rate, planner warnings) into Verification alongside the `~45 FPS` real-time rendering numbers, clarified the Windows/WSL 2 constraint, and renamed the agentic section to `Closed-Loop Agentic Testing (Offline SiTL Harness)`.
- **Verification and limits:** Verified Markdown links and `git diff --check` on `README.md` and `CHANGELOG.md`; no simulation or ROS runtime benchmark was re-run for this documentation change.

### 2026-12-07 — Regolith solver and simulator options review

- **Tackled:** Incorporate teammate concerns about PhysX particle soil behavior
  and assess Project Chrono, MuJoCo, YADE, Gazebo, and the shared Iowa State
  simulation repository for the 2027 Lunabotics integration plan.
- **Problem and services:** The regolith documentation treated the bounded
  PhysX particle pilot as the first implementation slice without clearly
  separating visual material transfer from validated wheel traction and
  excavation loads. It did not capture PhysX particle friction and contact
  reporting limits, Chrono's stronger soil models and integration boundary,
  MuJoCo's ROS 2 Humble sensor path, or the linked YADE wheel-only reference.
  These gaps affected the Isaac Sim terrain and ROS mission design workflow.
- **Fix:** Revised `docs/regolith-simulation-assessment.md` with evidence and
  limits for each solver and the team reports. Revised
  `docs/regolith-integration-plan.md` to build a conserved material interface
  first, compare PhysX and Chrono against physical soil tests, use YADE as an
  offline wheel reference, and reserve MuJoCo for a measured mission-stack
  alternative pilot. Recorded the inspected Iowa State repository revision
  and its procedural-arena role.
- **Verification and limits:** Checked published simulator documentation and
  the linked source repositories, reviewed the documentation diff, confirmed
  local Markdown links resolve, and ran `git diff --check`. No Isaac, Chrono,
  MuJoCo, YADE, Gazebo, ROS, or physical soil benchmark was run; solver
  fidelity, interoperability, and full-stack performance remain unverified.

### 2026-12-05 — Regolith integration plan and documentation review rule

- **Tackled:** Record the 2027 Lunabotics simulation requirements and a staged
  plan for excavating, carrying, and depositing BP-1 regolith, and require
  documentation review whenever repository behavior changes.
- **Problem and services:** The Isaac Sim terrain runtime currently models
  shallow empirical wheel ruts but has no conserved excavatable stock,
  chain-bucket/depositor material path, or competition berm-volume contract.
  The repository documentation did not gather the guidebook's arena, material,
  mission, and scoring values in one traceable reference, and agent rules did
  not require checking Markdown documentation when code, USD assets, or
  configuration changed.
- **Fix:** Added `docs/regolith-simulation-assessment.md`,
  `docs/lunabotics-2027-simulation-requirements.md`, and
  `docs/regolith-integration-plan.md`, indexed them in `docs/README.md`, and
  added a documentation review rule to `AGENTS.md`. The new guides separate
  guidebook rules, official FAQ clarification, team PDR targets, proposed
  model choices, and current runtime evidence; they define scene, particle,
  material-accounting, mechanism, scoring, and acceptance phases.
- **Verification and limits:** Checked the attached guidebook and PDR values
  against their source pages, confirmed local Markdown links resolve, and ran
  `git diff --check`. No particle, excavation, or deposition code or USD scene
  was changed; no Isaac Sim runtime or competition behavior was tested. Arena
  survey geometry, final mechanism CAD, material calibration, and particle
  performance remain open.

### 2026-12-04 — Full-stack benchmark and Isaac Sim profiler workflow

- **Tackled:** Measure the 1280×800/30 Hz camera and real-time simulation target
  under RTAB-Map, Nav2, and a moving route; establish repeatable GPU, ROS,
  Kit, NVIDIA reference, and Tracy profiling runs.
- **Problem and services:** The earlier 95% GPU reading was one `nvidia-smi`
  sample, while ANSYS Discovery and SOLIDWORKS were also open. Teleop camera
  throughput did not establish mapping/Nav2 throughput or the cause of slow
  frames. The rover ROS container had no full-stack rate monitor, and the
  Isaac Sim mapping launch hook failed when a newly created JointStateGraph
  lacked a registered OmniGraph handle; it tried to set a USD target
  relationship as a value. The Kit FPS probe also reported USD timeline delta
  as simulation time despite `/clock` advancing at a different rate.
- **Fix:** Added an MCP-driven Kit/camera/ROS/GPU benchmark, ROS topic and
  node monitor, NVIDIA reference benchmark wrapper, and Tracy trace/CSV
  capture script. Exposed MCP, Tracy, and an isolated RTAB-Map database in
  the mapping launcher. Authored the joint-state target relationship directly
  in the launch hook and corrected the Kit probe's warmup and timeline label.
  Documented hardware, method, results, and remaining acceptance gaps across
  the current guides.
- **Verification and limits:** Two unprofiled 60-second headless full-stack
  windows sustained 30.67/30.21 Kit FPS, 30.70/30.25 RGB and depth images/s,
  and `/clock` RTF 1.022/1.008 for idle and W1→W2→W3 route runs. The route
  succeeded, but `/scan` delivered only 5.12/5.05 wall Hz against 10 Hz and
  Nav2 logged planner warnings. Mean sampled GPU activity was 32.35%/28.94%.
  A separate 45-second Tracy capture found about 12.16 ms/image in the ROS
  image publish span and 7.13 ms in PhysXUpdateNonRender; overlapping zones
  and Tracy overhead limit direct frame-time attribution. NVIDIA's local
  600-frame reference benchmark did not reach its measured phase because
  remote warehouse textures failed during loading. GUI and live sand full
  stack throughput remain unverified. The operator-saved USD changed during
  setup; this commit does not include that scene change.

### 2026-12-03 — Camera throughput, controller repair, and documentation

- **Tackled:** Restore responsive rover control and deliver 1280×800 RGB and
  depth at a 30 Hz simulation-time tick while Isaac Sim sustains at least 30
  application FPS and real-time simulation.
- **Problem and services:** Isaac Sim Kit's ROS 2 image writer waited for its
  prior publish task, so depth publication could hold up rendering. Large
  image delivery over the Windows–WSL Fast DDS UDP path was poor. A stale
  `depth_image_proc` subscriber in a second WSL distro added hidden depth
  traffic. A clean launch with the full RTX Real-Time renderer measured about
  22 Kit FPS. The saved USD drive Action Graph also had disconnected
  subscriber execution and angular inputs, and its stage-unit conversion
  yielded zero linear velocity; controller input therefore did not reach the
  wheel controller reliably. Earlier documentation still named the old
  320×200/10 Hz camera as current, and the repository had no agent rule
  requiring a problem/service/fix record for each commit.
- **Fix:** Updated the canonical USD to save 1280×800 camera geometry,
  30 Hz tick, matching pinhole intrinsics, repaired drive connections, and a
  24-hour playback range. Changed the Isaac launcher and rover ROS container
  to matched dynamic TCP data transport with UDP discovery, selected Minimal
  Textured rendering for the throughput default, and stopped the orphaned
  point-cloud reader. Configured Stadia button 0 as hold-to-drive while
  retaining neutral-input and stale-input safeguards. Simplified the launch
  path to the measured dynamic TCP profile and removed one-off investigation
  scripts and transport profiles. Updated diagnostics, camera graph regression
  tests, and current documentation;
  full RTX appearance is selectable
  with `-RenderMode RealTime`. Added a root `AGENTS.md` requirement and this
  changelog so future commits record the task, affected service, detailed
  problem, fix, verification, and limits.
- **Verification and limits:** A clean 30-second GUI/WSL run measured 38.8 Kit
  FPS, 38.6 RGB and depth frames/s, `/clock` real-time factor 1.286, and exact
  CameraInfo stamp pairs. A later 30-second window passed at 37.9 Kit FPS;
  one intentional point-cloud consumer passed at 33.0 Kit FPS and 32.93 image
  pairs/s. The saved graph validator found zero issues, a physical Stadia
  forward/reverse test drove the rover, and a current low-speed command moved
  odometry while the camera ran. Full RTAB-Map/Nav2 and live sand workloads
  have not had the same sustained acceptance test. Minimal Textured rendering
  changes lighting and produces a black sky in the captured preview.
