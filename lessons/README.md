# Comet Rover Simulation Onboarding Curriculum

A progressive, hands-on learning path for the AIAA Isaac Sim rover scene, its ROS 2 simulation interfaces, and the offline agentic harness prototype. See the [published interface contract](../docs/interfaces.md) for current topics, scripts, and acceptance status. Lesson examples are explanatory; use current subsystem guides when they differ.

---

## Curriculum Structure

| Module | Title | Primary Objectives | Hands-On Exercise |
| :--- | :--- | :--- | :--- |
| **[Lesson 01](01_sim_environment.md)** | **OpenUSD & PhysX Stage Composition** | Understand USD prim hierarchies, CPU/MBP physics in the current scene, and mass properties | Audit scene geometry & correct vehicle mass properties |
| **[Lesson 02](02_ros2_teleop.md)** | **ROS 2 Bridging and Simulation Interfaces** | Learn Fast DDS, `/cmd_vel` ownership, wheel odometry, and sensor streams; physical CAN control is outside this project | Run teleop, inspect topics, and diagnose camera cadence/pairing |
| **[Lesson 03](03_agentic_testing.md)** | **Offline Agentic Harness Prototype** | Distinguish deterministic mock tests from live Isaac/ROS acceptance | Run mock tasks and inspect their JSON report |

---

## Prerequisites Before Starting
Before starting Lesson 01, ensure you have:
1. Windows 10/11 with WSL 2 (Ubuntu 22.04) and Docker Desktop running.
2. NVIDIA GPU with RTX driver 535+ installed.
3. NVIDIA Isaac Sim 6.1 installed via Omniverse Launcher.
4. Cloned this repository and verified basic diagnostics:
   ```powershell
   .\scripts\windows\start_rover_all.ps1 -Mode Diagnostics
   ```

---

## Learner Testing & Continuous Improvement Log
To ensure this onboarding curriculum remains friction-free, each lesson is cold-tested by incoming student engineers and interns. Key improvements made from learner feedback:

1. **WSL Joystick Permissions**: New learners frequently encountered permission errors accessing `/dev/input/js0`. The Windows launcher now checks selected WSL devices and container access. This repository does not install a keyboard teleop fallback.
2. **Timeline Play Requirement**: Learners observed `/cmd_vel` topics appearing active while the rover remained motionless. We added clear UI callouts emphasizing that Isaac Sim's timeline **Play** button must be running for PhysX and Action Graph subscribers to execute.
3. **CameraInfo Topic Namespaces**: Diagnosed and resolved the `PointCloudXyzNode` desynchronization warning when learners attempted pointcloud generation.
