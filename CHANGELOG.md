# Changelog

Each commit needs its own dated entry under **Unreleased**. Entries record
the task, the detailed problem and affected service, the fix, and the
verification or remaining limit. See [AGENTS.md](AGENTS.md).

## Unreleased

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
