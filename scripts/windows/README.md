# scripts/windows/

Windows launch orchestration for Isaac Sim and WSL/Docker, including diagnostics, combined startup, compatibility entry point, and controlled shutdown.

## Contents

- start_isaac_sim.ps1
- select_rover_scene.ps1
- start_rover_all.ps1
- start_rover.ps1
- start_mapping.ps1
- run_demo_mapping.ps1
- stop_mapping.ps1
- stop_rover.ps1
- run_isaac_reference_benchmark.ps1
- capture_rover_tracy.ps1

## Entry-point effects

| Script | Runtime effect | Output/publisher consequence |
| --- | --- | --- |
| `start_rover_all.ps1` | Compatibility wrapper around `start_rover.ps1` | Same teleop mode; it does not publish a ROS topic itself. |
| `start_rover.ps1` | Diagnostics or teleop startup; selects controller device(s), reconciles `aiaa_rover_dev` with the current Compose/DDS profile, starts Joy and teleop nodes, and launches Isaac when needed | Teleop path creates `/joy` (or `/joy_left`, `/joy_right`) and `teleop_publisher` writes `/cmd_vel`. Isaac graphs must be playing to consume the command and publish sensors. |
| `start_mapping.ps1` | Starts the mapping ROS launch and fresh canonical-scene Kit process with visual-odometry TF ownership | Isaac's pose estimate moves to `/sim/ground_truth/odom`; the launch hook creates `/joint_states`; `wheel_odometry` owns `/odom`; RTAB-Map/Nav2 run. `-Mcp`, `-Tracy`, and `-MappingDatabase` support isolated profiling runs. No separate RGB-D VO node is currently launched. |
| `run_demo_mapping.ps1` | Starts the optional RTAB-Map/Nav2 demo windows after reconciling the rover container | Copies the container's rendered dynamic TCP DDS profile into the optional Foxglove bridge, avoiding the old UDP-only image path; checks for duplicate mapping launches. |
| `start_isaac_sim.ps1` | Starts Kit with the selected ROS environment, dynamic TCP/UDP-discovery DDS profile, renderer, and scene hook | Defaults to 1280×800/30 Hz OAK and Minimal Textured rendering; `-RenderMode RealTime` selects full RTX appearance, `-Mcp` enables the sibling Isaac MCP extension, and `-NoOak` disables camera publication. GUI launches also install the W/S/A/D keyboard drive helper with Space acceleration; click Play first, and stop joystick teleop or Nav2 so it can own `/cmd_vel`. |
| `select_rover_scene.ps1` | Resolves the canonical or explicit scene path | Selects a USD only; it does not edit or publish data. |
| `stop_mapping.ps1` | Stops mapping/Nav2 ROS launches and allows database close | Stops ROS map/cloud outputs; it does not stop or save Isaac. |
| `stop_rover.ps1` | Stops this project's Joy/teleop nodes in the chosen container | Stops teleop `/cmd_vel`; leaves the container and Kit open. |
| `run_isaac_reference_benchmark.ps1` | Starts the installed NVIDIA reference camera or Nova Carter benchmark in a separate Kit process | Writes a log under ignored `work/benchmarks`; requires other Isaac Sim processes to be closed. |
| `capture_rover_tracy.ps1` | Captures the active `-Tracy` Kit process through NVIDIA's bundled Tracy tools | Writes a trace and tab-separated zone summaries under ignored `work/benchmarks`. |

`-NoOak` disables the OAK camera output graph for a fresh launch; `/oak/*`
image and CameraInfo streams then stop, while drive, lidar, TF, and clock stay
enabled. The [interface contract](../../docs/interfaces.md) defines the topic
types and acceptance state for each launch mode.
Basic lighting is the default with or without `-NoOak`. `-RenderMode RealTime` selects lit RTX rendering with DLAA; the [launch guide](../../docs/setup/launch.md)
also shows how to switch Basic and regular lighting in an open GUI session.
The normal camera/teleop launch passed a 30-second 1280×800 target probe at
38.8 Kit FPS; a point-cloud consumer passed at 33.0 Kit FPS. See
[performance analysis](../../docs/performance-analysis.md) for conditions and
remaining mapping/sand limits. For measured full-stack throughput and repeatable
commands, see [benchmarking](../../docs/benchmarking.md).

## Simulation relevance
These helpers make startup and diagnostics repeatable across the Windows host and WSL runtime.

The launch scripts select the teleop or mapping publisher ownership mode and
configure the Kit process; they do not themselves produce sensor data. See
[Published interfaces](../../docs/interfaces.md) for the resulting ROS topics,
their consumers, and acceptance checks, and [launch workflow](../../docs/setup/launch.md)
for each option's effect.

## Controller selection

On Start, the Isaac launcher selects the canonical USD automatically, even if generated derivatives are present. Use `-Scene` for another file or `-SandDeformation` for the generated sand derivative. `start_mapping.ps1` always uses the canonical scene and does not start Joy teleop.

`start_rover.ps1 -Mode Start` lists joystick devices visible in WSL. It selects the only detected controller automatically, or prompts for a numbered selection when several are connected. Choose one device to use one gamepad, or enter two device numbers (for example, `1,2`) to combine a split-controller pair: the first device vertical axis drives forward/reverse and the second device horizontal axis steers. The selected input device(s) are used by `joy_node` and the teleop node.

For a controller connected to another Windows computer, install usbipd-win there and run `usbipd bind --busid <BUSID>` in an elevated PowerShell window for the controller device(s). The launcher discovers USB/IP devices on online Tailscale peers, prompts when there are multiple choices, and remembers selections in the simulation computer's ignored `.env`. It attaches the remote devices into WSL and selects from the joystick devices WSL exposes. See the [remote controller setup guide](../../docs/setup/remote-controller.md) for Windows sharing, firewall, WSL client and HID driver setup, and Joy-Con 2 pair selection. Remote attach is per session/device connection, while `usbipd bind` on the source computer persists.
