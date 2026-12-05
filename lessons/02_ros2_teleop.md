# Lesson 02: ROS 2 Fast DDS Bridging and Simulation Interfaces

## Overview
In this lesson, you will learn how ROS 2 Humble in WSL/Docker communicates with Isaac Sim 6.1. The project implements the simulation path described here; physical CAN/micro-ROS motor control is outside this repository, so `/cmd_vel` is not evidence of a tested hardware deployment. See the [topic/frame contract](../docs/interfaces.md) and [ROS guide](../docs/ros2.md) for exact publishers and consumers.

---

## 1. Key Concepts

### The `/cmd_vel` Hardware Boundary
The project implements this simulated actuation boundary:
* **Simulation**: one command source (`teleop_publisher` in teleop mode or Nav2 in mapping mode) publishes `/cmd_vel` → Isaac ROS 2 Bridge → `/jackal/ActionGraph` differential controller → four PhysX wheel joints.
* **Physical target**: a future robot deployment could consume compatible `Twist` and sensor interfaces, but this repository does not include or validate the CAN motor-driver path.

In mapping mode, Isaac's launch hook publishes `/joint_states`; `wheel_odometry.py` integrates wheel velocities into `/odom` and `odom → base_link`. Isaac's pose-derived estimate is retained at `/sim/ground_truth/odom`. RTAB-Map estimates `map → odom`, while Nav2 consumes `/map` and `/scan`.

### Fast DDS Middleware & Domain Matching
Isaac Sim and Docker use eProsima Fast DDS (`rmw_fastrtps_cpp`). For nodes to communicate without a central master:
1. `ROS_DOMAIN_ID` must match (default: `0`).
2. Both host and container must share network visibility (WSL 2 host networking).
3. The Isaac Sim timeline must be in **Play** mode so Action Graph ROS subscribers run.

---

## 2. Guided Exercise: Driving & Verifying Sensor Streams

### Step 1: Start Simulation and Press Play
Launch the stack from PowerShell:
```powershell
.\scripts\windows\start_rover_all.ps1
```
In Isaac Sim, press the **Play** button (spacebar) in the left toolbar.

### Step 2: Test Actuation with the Selected Controller
The launcher starts `joy_node` and `teleop_publisher`; move the selected stick and inspect the resulting command:
```bash
ros2 topic echo /joy --once
ros2 topic echo /cmd_vel --once
```
Confirm the Isaac timeline is playing and the rover responds. Teleop and Nav2
must not publish `/cmd_vel` together. The current container does not include
`teleop_twist_keyboard` as a project-installed fallback.

### Step 3: Verify Topic Rates
Open another terminal and verify live sensor publication:
```bash
# Check lidar scan rate (10 Hz configured target; measure the delivered rate)
ros2 topic hz /scan

# Check RGB camera rate (30 Hz at 1280x800 is the current acceptance target)
ros2 topic hz /oak/rgb/image_raw
```

These commands measure wall-clock delivery, which may differ from simulation
time when Kit is not running at real time. The December 3 clean GUI/WSL probe
met the 30 Hz/1280×800 RGB/depth target with exact CameraInfo pairing while
Kit sustained 38.8 FPS. A point-cloud consumer also passed at 33.0 Kit FPS;
the full RTAB-Map/Nav2 headless route also passed the camera/simulation target
over 60 seconds at 30.21 Kit FPS, but `/scan` delivered only about 5 Hz and
Nav2 logged planner-rate warnings. The
[camera probe](../scripts/linux/check_camera_sync.py) reports
RGB/depth/CameraInfo rates, exact pairs, payload sizes, and `/clock` RTF.

---

## 3. Hands-On Experiment ("Try It Yourself")

### Experiment: Diagnosing Camera / Point Cloud Desynchronization
* **Context**: A historical `PointCloudXyzNode` session produced this warning when it subscribed to the wrong CameraInfo topic and received no depth frames:
  ```text
  [WARN] [PointCloudXyzNode]: [image_transport] Topics '/oak/depth' and '/camera_info' do not appear to be synchronized.
      Image messages received: 0
      CameraInfo messages received: 24
      Synchronized pairs: 0
  ```
* **Investigation**:
  1. Inspect the active topic namespaces:
     ```bash
     ros2 topic list | grep camera_info
     ```
  2. The old consumer listened for `/camera_info` while the old graph published `/oak/depth/camera_info`. The current working tree instead uses `/oak/depth/camera_info` for depth.
* **Current contract**: Depth CameraInfo is `/oak/depth/camera_info`, RGB CameraInfo is `/oak/rgb/camera_info`. Launch the configured point-cloud node to consume depth and depth CameraInfo:
  ```bash
  ros2 launch cometbot_control pointcloud.launch.py
  # Equivalent direct command:
  ros2 run depth_image_proc point_cloud_xyz_node --ros-args -r image_rect:=/oak/depth -r /camera_info:=/oak/depth/camera_info -r points:=/oak/points
  ```
* **Verify**: Run `python3 scripts/linux/check_camera_sync.py` from the repository root in a ROS-sourced Humble shell. It measures real depth and CameraInfo messages and exact header-stamp pairs. The agentic harness defaults to mock data and is not a live camera test.

---

## 4. Knowledge Check

**Question 1**: Why does the simulation publish a `/clock` topic to ROS 2, and what happens if ROS 2 nodes use system wall-clock time instead of simulation time?
<details>
<summary>Answer</summary>
When simulation physics runs faster or slower than real wall-clock time (or during frame drops), the simulation clock maintains consistent physics time steps. If ROS 2 nodes ignore simulation clock (`use_sim_time:=false`), sensor timestamp buffers and TF transform lookups will fail with extrapolation errors.
</details>

**Question 2**: Why should teleop and Nav2 not publish `/cmd_vel` at the same time?
<details>
<summary>Answer</summary>
The Isaac differential controller consumes the shared velocity topic, so competing command sources can overwrite one another and make motion hard to diagnose. Use teleop in teleoperation mode or Nav2 in mapping mode. This project has no Twist mux or validated physical motor-driver path.
</details>
