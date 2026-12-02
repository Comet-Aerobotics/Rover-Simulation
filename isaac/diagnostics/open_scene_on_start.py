"""Open the requested rover USD inside the running Isaac Sim application.

This is passed to ``isaac-sim.bat --exec`` by the Windows launcher because a
bare USD positional argument starts Isaac Sim but does not open that stage.
"""
from __future__ import annotations

import os
import asyncio
import math
from pathlib import Path
import re
import sys

import omni.kit.app
import omni.graph.core as og
import omni.timeline
import omni.usd
from pxr import Gf, Sdf


scene_path = os.environ.get("AIAA_ROVER_SCENE")
if not scene_path:
    raise RuntimeError("AIAA_ROVER_SCENE is not set")

if not omni.usd.get_context().open_stage(scene_path):
    raise RuntimeError(f"Isaac Sim could not open the rover scene: {scene_path}")

print(f"AIAA rover scene opened: {scene_path}")

physics_mode = os.environ.get("AIAA_ROVER_CPU_PHYSICS", "1")
if physics_mode not in ("0", "1"):
    raise ValueError("AIAA_ROVER_CPU_PHYSICS must be 1 (CPU) or 0 (GPU)")
cpu_physics = physics_mode == "1"
sand_deformation = os.environ.get("AIAA_ROVER_SAND_DEFORMATION") == "1"
oak_enabled = os.environ.get("AIAA_ROVER_OAK_ENABLED", "1") != "0"
visual_odom = os.environ.get("AIAA_ROVER_VISUAL_ODOM", "0") == "1"
oak_tick_rate = float(os.environ.get("AIAA_ROVER_OAK_TICK_RATE_HZ", "10"))
if not math.isfinite(oak_tick_rate) or oak_tick_rate < 0:
    raise ValueError("AIAA_ROVER_OAK_TICK_RATE_HZ must be nonnegative")
oak_resolution = os.environ.get("AIAA_ROVER_OAK_RESOLUTION", "640x400")
resolution_match = re.fullmatch(r"([1-9][0-9]{0,3})x([1-9][0-9]{0,3})", oak_resolution)
if not resolution_match:
    raise ValueError("AIAA_ROVER_OAK_RESOLUTION must be WIDTHxHEIGHT, with each dimension from 1 to 4096")
oak_width, oak_height = (int(value) for value in resolution_match.groups())
if oak_width > 4096 or oak_height > 4096:
    raise ValueError("AIAA_ROVER_OAK_RESOLUTION dimensions must not exceed 4096")


async def _configure_scene():
    app = omni.kit.app.get_app()
    for _ in range(180):
        await app.next_update_async()
        stage = omni.usd.get_context().get_stage()
        if not stage or not stage.GetPrimAtPath("/physicsScene").IsValid():
            continue
        if sand_deformation and not stage.GetPrimAtPath(
                "/Lunalab/Terrain/terrain_mesh/RutCollisionTiles").IsValid():
            continue

        # The scene owns the /cmd_vel controller. Its USD layer must deactivate
        # the imported Jackal asset's standalone drive graph before playback.
        main_drive = stage.GetPrimAtPath("/jackal/ActionGraph")
        legacy_drive = stage.GetPrimAtPath("/jackal/ROS2_Graph/DriveGraph")
        if (main_drive.IsValid() and main_drive.IsActive() and
                legacy_drive.IsValid() and legacy_drive.IsActive()):
            raise RuntimeError("Scene has two active drive graphs; deactivate "
                               "/jackal/ROS2_Graph/DriveGraph in the USD scene layer")

        if visual_odom:
            raw_tf = stage.GetPrimAtPath(
                "/jackal/ROS2_Graph/TFGraph/ros2_publish_raw_transform_tree")
            odom_pub = stage.GetPrimAtPath(
                "/jackal/ROS2_Graph/TFGraph/ros2_publish_odometry")
            if not raw_tf.IsValid() or not odom_pub.IsValid():
                raise RuntimeError("Visual odometry mode requires the saved TFGraph")
            raw_tf.SetActive(False)
            odom_pub.CreateAttribute("inputs:topicName", Sdf.ValueTypeNames.String).Set(
                "/sim/ground_truth/odom")
            print("AIAA_ODOM_OWNER rtabmap; simulator_topic=/sim/ground_truth/odom",
                  flush=True)

        joint_graph_path = "/jackal/ROS2_Graph/JointStateGraph"
        if not stage.GetPrimAtPath(joint_graph_path).IsValid():
            og.Controller.edit(
                {"graph_path": joint_graph_path, "evaluator_name": "push",
                 "pipeline_stage": og.GraphPipelineStage.GRAPH_PIPELINE_STAGE_SIMULATION},
                {
                    og.Controller.Keys.CREATE_NODES: [
                        ("OnPlaybackTick", "omni.graph.action.OnPlaybackTick"),
                        ("ReadJointState", "isaacsim.sensors.physics.IsaacReadJointState"),
                        ("ROS2Context", "isaacsim.ros2.bridge.ROS2Context"),
                        ("PublishJointState", "isaacsim.ros2.bridge.ROS2PublishJointState"),
                    ],
                    og.Controller.Keys.CONNECT: [
                        ("OnPlaybackTick.outputs:tick", "ReadJointState.inputs:execIn"),
                        ("ReadJointState.outputs:execOut", "PublishJointState.inputs:execIn"),
                        ("ROS2Context.outputs:context", "PublishJointState.inputs:context"),
                        ("ReadJointState.outputs:jointNames", "PublishJointState.inputs:jointNames"),
                        ("ReadJointState.outputs:jointPositions", "PublishJointState.inputs:jointPositions"),
                        ("ReadJointState.outputs:jointVelocities", "PublishJointState.inputs:jointVelocities"),
                        ("ReadJointState.outputs:jointEfforts", "PublishJointState.inputs:jointEfforts"),
                        ("ReadJointState.outputs:jointDofTypes", "PublishJointState.inputs:jointDofTypes"),
                        ("ReadJointState.outputs:stageMetersPerUnit", "PublishJointState.inputs:stageMetersPerUnit"),
                        ("ReadJointState.outputs:sensorTime", "PublishJointState.inputs:sensorTime"),
                    ],
                    og.Controller.Keys.SET_VALUES: [
                        ("ReadJointState.inputs:prim", Sdf.Path("/jackal")),
                        ("PublishJointState.inputs:topicName", "/joint_states"),
                    ],
                },
            )
            print("AIAA_JOINT_STATE topic=/joint_states prim=/jackal", flush=True)

        if not oak_enabled:
            for graph_path in ("/ActionGraph", "/CameraActionGraph"):
                camera_graph = stage.GetPrimAtPath(graph_path)
                if camera_graph.IsValid() and camera_graph.IsActive():
                    camera_graph.SetActive(False)
                    print(f"AIAA_OAK_CAMERA enabled=False graph={graph_path}", flush=True)
        camera = stage.GetPrimAtPath("/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB")
        if oak_enabled and camera.IsValid() and oak_tick_rate > 0:
            camera.ApplyAPI("OmniSensorAPI")
            camera.CreateAttribute("omni:sensor:tickRate", Sdf.ValueTypeNames.Float).Set(
                oak_tick_rate)
            print(f"AIAA_OAK_TICK_RATE_HZ {oak_tick_rate:g}", flush=True)
        if oak_enabled and camera.IsValid():
            graph = stage.GetPrimAtPath("/ActionGraph")
            if not graph.IsValid():
                graph = stage.GetPrimAtPath("/CameraActionGraph")
            render_product = stage.GetPrimAtPath(f"{graph.GetPath()}/CreateRP") if graph.IsValid() else None
            if not render_product or not render_product.IsValid():
                raise RuntimeError("OAK is enabled but its CreateRP render-product node is missing")
            render_product.GetAttribute("inputs:width").Set(oak_width)
            render_product.GetAttribute("inputs:height").Set(oak_height)

            camera_size = camera.GetAttribute("omni:lensdistortion:opencvPinhole:imageSize")
            previous_size = camera_size.Get()
            if not previous_size or previous_size[0] <= 0 or previous_size[1] <= 0:
                raise RuntimeError("OAK camera has no valid OpenCV pinhole imageSize")
            scale_x = oak_width / float(previous_size[0])
            scale_y = oak_height / float(previous_size[1])
            for name, scale in (("fx", scale_x), ("cx", scale_x), ("fy", scale_y), ("cy", scale_y)):
                intrinsic = camera.GetAttribute(f"omni:lensdistortion:opencvPinhole:{name}")
                if not intrinsic:
                    raise RuntimeError(f"OAK camera is missing OpenCV pinhole intrinsic {name}")
                intrinsic.Set(float(intrinsic.Get()) * scale)
            camera_size.Set(Gf.Vec2i(oak_width, oak_height))
            print(f"AIAA_OAK_RESOLUTION {oak_width}x{oak_height}; intrinsics scaled to match",
                  flush=True)

        physics_scene = stage.GetPrimAtPath("/physicsScene")
        gpu_dynamics = physics_scene.GetAttribute("physxScene:enableGPUDynamics")
        broadphase = physics_scene.GetAttribute("physxScene:broadphaseType")
        if not gpu_dynamics or not broadphase:
            raise RuntimeError("Physics scene is missing GPU dynamics or broadphase attributes")
        gpu_dynamics.Set(not cpu_physics)
        broadphase.Set("MBP" if cpu_physics else "GPU")
        print(f"AIAA_PHYSICS_MODE cpu_dynamics={cpu_physics} "
              f"broadphase={'MBP' if cpu_physics else 'GPU'}", flush=True)
        if sand_deformation:
            repo = Path(__file__).resolve().parents[2]
            if str(repo) not in sys.path:
                sys.path.insert(0, str(repo))
            from isaac.terrain.sand_runtime import start
            start(stage)
        if os.environ.get("AIAA_ROVER_HEADLESS") == "1":
            omni.timeline.get_timeline_interface().play()
            print("AIAA_HEADLESS_AUTOPLAY started", flush=True)
        return
    if not cpu_physics and not sand_deformation:
        print("AIAA_SCENE_CONFIG skipped: no rover physics scene", flush=True)
        return
    raise RuntimeError("Physics scene or sand tiles did not compose within 180 Kit updates")


asyncio.ensure_future(_configure_scene())
