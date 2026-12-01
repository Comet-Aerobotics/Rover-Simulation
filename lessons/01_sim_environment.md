# Lesson 01: OpenUSD Scene Composition & PhysX Dynamics

## Overview
In this lesson, you will explore the canonical USD stage (`scenes/CAMERASYNCSSMOETIMES.usd`), understand how NVIDIA Isaac Sim composes robot and environment assets using OpenUSD, and verify physics collider and mass properties.

The stage owns its saved geometry, physics, and sensor/drive Action Graphs. For
the live ROS topics, publisher owners, launch-time changes, and evidence, see
the [interface catalog](../docs/interfaces.md); the audit below distinguishes
saved-stage structure from a playing ROS runtime.

---

## 1. Key Concepts

### OpenUSD Stage Hierarchy
In OpenUSD, 3D scenes are composed of primitive objects called **Prims**. The rover simulation organizes prims hierarchically:
* `/jackal`: The root robot prim referencing the Jackal chassis, wheel revolute joints, and sensors.
* `/Lunalab/Terrain/terrain_mesh`: The 1 cm digital elevation model (DEM) representing lunar surface topography.
* `/ActionGraph`: The Omniverse OmniGraph network translating between ROS 2 topics and Isaac Sim sensor/actuation nodes.

### Physics: Approximation Modes & Vehicle Mass
* **Terrain Collision**: The lunar terrain uses `physics:approximation = "none"`, meaning contact is computed directly against the irregular triangle mesh. Applying a convex hull to terrain would bridge depressions and make the rover appear to float.
* **Mass Configuration**: The canonical scene authors 53.092 kg on `/jackal/base_link` plus four 0.477 kg wheels, for the user-confirmed 55 kg total. Center of mass and inertia remain geometry-derived and are not physically calibrated.

---

## 2. Guided Exercise: Inspecting & Auditing Stage Properties

### Step 1: Open the Stage in Isaac Sim
Launch the simulation from PowerShell:
```powershell
.\scripts\windows\start_rover_all.ps1
```

### Step 2: Audit Scene Prims
1. In the **Stage Tree** panel (top right), expand `/jackal`.
2. Select `/jackal/base_link` and look at the **Property** panel under `Physics`:
   * Notice whether `Mass` is authored or inherited.
3. Select `/Lunalab/Terrain/terrain_mesh`:
   * Confirm `Collision Enabled` is checked and `Approximation` is set to `None`.

### Step 3: Run the Saved-Stage Audit
Use the USD-backed Action Graph audit to check authored wiring:
```powershell
py -m pip install -e ".[usd-audit]"
py isaac/diagnostics/validate_action_graph.py --local-jackal scenes/CAMERASYNCSSMOETIMES.usd
```

For scene inventory and physics properties, run
`py isaac/diagnostics/inspect_stage.py scenes/CAMERASYNCSSMOETIMES.usd`.
These are structural/read-only checks; they do not prove contact, ROS
publication, or movement. The similarly named agentic `onboarding` task uses
mock bridge state by default and must not be treated as a live stage audit; see
the [agentic harness limitations](../agentic/README.md).

---

## 3. Hands-On Experiment ("Try It Yourself")

### Experiment: Compare a Mass Candidate Safely
* **Action**: Create a separate 60 kg candidate from the canonical scene. This does not change the maintained scene:
  ```powershell
  py isaac/diagnostics/set_rover_mass.py --total-mass-kg 60 --output "scenes/in work/CAMERASYNCSSMOETIMES_60KG_CANDIDATE.usd"
  py isaac/diagnostics/inspect_stage.py "scenes/in work/CAMERASYNCSSMOETIMES_60KG_CANDIDATE.usd"
  ```
* **Prediction**: The helper should keep the four authored wheel masses and place the remaining mass on the base link. How does the candidate compare to the canonical 55 kg mass?
* **Verify**: Check the printed base and total mass. Do not replace or promote the canonical USD based on this structural check alone; contact, handling, and load distribution need runtime review. The helper refuses to overwrite an existing candidate.

---

## 4. Knowledge Check

**Question 1**: Why must the lunar terrain mesh use `physics:approximation = "none"` instead of a `convexHull` collider?
<details>
<summary>Answer</summary>
A convex hull wraps the outermost vertices of a mesh, bridging cavities, craters, and depressions. Using a convex hull on irregular ground prevents the rover wheels from tracking terrain contours and causes the chassis to float above crater hollows.
</details>

**Question 2**: If an authored stage has `physics:mass = 0` on the chassis root, what does PhysX do during runtime?
<details>
<summary>Answer</summary>
When mass is 0 or unauthored, PhysX attempts to infer mass from the volume of collision geometries and default material densities. This often produces unrealistic vehicle weight, erratic suspension dynamics, or severe wheel slippage.
</details>
