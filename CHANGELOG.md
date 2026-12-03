# Changelog

Each commit needs its own dated entry under **Unreleased**. Entries record
the task, the detailed problem and affected service, the fix, and the
verification or remaining limit. See [AGENTS.md](AGENTS.md).

## Unreleased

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
