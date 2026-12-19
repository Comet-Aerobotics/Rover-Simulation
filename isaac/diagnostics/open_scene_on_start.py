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

import carb
import omni.kit.app
import omni.graph.core as og
import omni.timeline
import omni.usd
from pxr import Gf, Sdf, UsdPhysics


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
render_mode = os.environ.get("AIAA_ROVER_RENDER_MODE", "MinimalTextured")
if render_mode not in ("MinimalTextured", "RealTime"):
    raise ValueError("AIAA_ROVER_RENDER_MODE must be MinimalTextured or RealTime")
oak_tick_rate = float(os.environ.get("AIAA_ROVER_OAK_TICK_RATE_HZ", "30"))
if not math.isfinite(oak_tick_rate) or oak_tick_rate < 0:
    raise ValueError("AIAA_ROVER_OAK_TICK_RATE_HZ must be nonnegative")
oak_resolution = os.environ.get("AIAA_ROVER_OAK_RESOLUTION", "1280x800")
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
        main_drive = stage.GetPrimAtPath("/Rover/ActionGraph")
        legacy_drive = stage.GetPrimAtPath("/Rover/ROS2_Graph/DriveGraph")
        if (main_drive.IsValid() and main_drive.IsActive() and
                legacy_drive.IsValid() and legacy_drive.IsActive()):
            raise RuntimeError("Scene has two active drive graphs; deactivate "
                               "/Rover/ROS2_Graph/DriveGraph in the USD scene layer")

        # Publisher teardown in isaacsim.ros2.core calls rcl_publisher_fini
        # with the publisher's ROS node handle. Scene-local ROS2Context graph
        # nodes can be destroyed before their publisher nodes, leaving that
        # handle invalid; the bridge logs "rcl node pointer is invalid". Use
        # the bridge-owned default context for these ROS nodes so its lifetime
        # spans graph teardown, then deactivate the now-unused local contexts.
        local_contexts = [
            prim for prim in stage.Traverse()
            if prim.GetAttribute("node:type").Get() == "isaacsim.ros2.bridge.ROS2Context"
        ]
        context_disconnects: dict[str, list[tuple[object, object]]] = {}
        context_consumers: dict[str, object] = {}
        for context in local_contexts:
            context_output = str(context.GetPath()) + ".outputs:context"
            for consumer in stage.Traverse():
                context_input = consumer.GetAttribute("inputs:context")
                if not context_input:
                    continue
                for source in context_input.GetConnections():
                    if str(source) == context_output:
                        graph_path = str(consumer.GetPath().GetParentPath())
                        source_attribute = og.Controller.attribute(context_output)
                        destination_attribute = og.Controller.attribute(
                            "inputs:context", str(consumer.GetPath().name), graph_path
                        )
                        context_disconnects.setdefault(graph_path, []).append(
                            (source_attribute, destination_attribute)
                        )
                        context_consumers[str(consumer.GetPath())] = consumer
        for graph_path, disconnects in context_disconnects.items():
            og.Controller.edit(
                og.Controller.graph(graph_path),
                {
                    og.Controller.Keys.DISCONNECT: disconnects,
                    og.Controller.Keys.SET_VALUES: [
                        (str(consumer.GetPath()) + ".inputs:context", 0)
                        for consumer in context_consumers.values()
                        if str(consumer.GetPath().GetParentPath()) == graph_path
                    ],
                },
            )
        for consumer in context_consumers.values():
            if consumer.IsActive():
                consumer.SetActive(False)
        for context in local_contexts:
            if context.IsActive():
                context.SetActive(False)
        for consumer in context_consumers.values():
            consumer.SetActive(True)
        if context_disconnects:
            print(
                "AIAA_ROS_CONTEXT using bridge-owned default; local contexts disabled="
                f"{len(local_contexts)}",
                flush=True,
            )

        if visual_odom:
            raw_tf = stage.GetPrimAtPath(
                "/Rover/ROS2_Graph/TFGraph/ros2_publish_raw_transform_tree")
            odom_pub = stage.GetPrimAtPath(
                "/Rover/ROS2_Graph/TFGraph/ros2_publish_odometry")
            if not raw_tf.IsValid() or not odom_pub.IsValid():
                raise RuntimeError("Visual odometry mode requires the saved TFGraph")
            raw_tf.SetActive(False)
            odom_pub.CreateAttribute("inputs:topicName", Sdf.ValueTypeNames.String).Set(
                "/sim/ground_truth/odom")
            print("AIAA_ODOM_OWNER rtabmap; simulator_topic=/sim/ground_truth/odom",
                  flush=True)

        # Isaac's deprecated ROS2PublishTransformTree targetPrim path asks the
        # PhysX simulation view for every target's object type. The camera and
        # lidar frame prims are USD Xforms, so that path logs eInvalid each
        # playback tick even though it later falls back to their USD poses.
        # Route those same targets through IsaacComputeTransformTree, which
        # supports both physics-backed and USD-only frames, then publish its
        # arrays through the ROS node's preferred external-data inputs.
        tf_graph_path = "/Rover/ROS2_Graph/TFGraph"
        tf_tick_path = tf_graph_path + "/on_playback_tick"
        tf_publisher_path = tf_graph_path + "/ros2_publish_transform_tree"
        tf_compute_path = tf_graph_path + "/ComputeTransformTree"
        tf_publisher = stage.GetPrimAtPath(tf_publisher_path)
        tf_tick = stage.GetPrimAtPath(tf_tick_path)
        if tf_publisher.IsValid() and tf_tick.IsValid():
            targets = tf_publisher.GetRelationship("inputs:targetPrims").GetTargets()
            parent_targets = tf_publisher.GetRelationship("inputs:parentPrim").GetTargets()
            if targets:
                # The PhysX articulation-root expansion includes /Rover/base_link
                # as a child frame. Since this graph's parentPrim is also
                # /Rover/base_link, it submits a base_link -> base_link edge.
                # The separate raw TF node correctly owns odom -> base_link;
                # Isaac's TF aggregation manager sees both contributors and
                # drops one. Target the rigid links individually (except their
                # shared parent) so their poses are computed relative to
                # base_link, while the raw node remains the only base_link child.
                articulation_root = stage.GetPrimAtPath("/Rover")
                articulation_parent = Sdf.Path("/Rover/base_link")
                if (Sdf.Path("/Rover") in targets and articulation_root.IsValid() and
                        articulation_root.HasAPI(UsdPhysics.ArticulationRootAPI) and
                        articulation_parent in parent_targets):
                    rigid_link_targets = [
                        prim.GetPath()
                        for prim in stage.Traverse()
                        if prim.GetPath().HasPrefix(Sdf.Path("/Rover"))
                        and prim.GetPath() != articulation_parent
                        and prim.HasAPI(UsdPhysics.RigidBodyAPI)
                    ]
                    if rigid_link_targets:
                        expanded_targets = []
                        for target in targets:
                            if target == Sdf.Path("/Rover"):
                                expanded_targets.extend(rigid_link_targets)
                            else:
                                expanded_targets.append(target)
                        targets = expanded_targets
                        print(
                            "AIAA_TF_GRAPH excluded articulation root frame=base_link "
                            f"rigid_links={len(rigid_link_targets)}",
                            flush=True,
                        )

                tf_compute_exists = stage.GetPrimAtPath(tf_compute_path).IsValid()
                tf_graph = og.Controller.graph(tf_graph_path)
                if not tf_compute_exists:
                    existing_exec = tf_publisher.GetAttribute(
                        "inputs:execIn").GetConnections()
                    disconnect = [
                        (
                            og.Controller.attribute(str(source)),
                            og.Controller.attribute(
                                "inputs:execIn", "ros2_publish_transform_tree", tf_graph_path
                            ),
                        )
                        for source in existing_exec
                    ]
                    og.Controller.edit(
                        tf_graph,
                        {
                            og.Controller.Keys.CREATE_NODES: [
                                ("ComputeTransformTree", "isaacsim.core.nodes.IsaacComputeTransformTree"),
                            ],
                            og.Controller.Keys.SET_VALUES: [
                                (tf_compute_path + ".inputs:targetPrims", targets),
                                (tf_compute_path + ".inputs:parentPrim", parent_targets),
                            ],
                            og.Controller.Keys.DISCONNECT: disconnect,
                            og.Controller.Keys.CONNECT: [
                                (tf_tick_path + ".outputs:tick", tf_compute_path + ".inputs:execIn"),
                                (tf_compute_path + ".outputs:execOut", tf_publisher_path + ".inputs:execIn"),
                                (tf_compute_path + ".outputs:parentFrames", tf_publisher_path + ".inputs:parentFrames"),
                                (tf_compute_path + ".outputs:childFrames", tf_publisher_path + ".inputs:childFrames"),
                                (tf_compute_path + ".outputs:translations", tf_publisher_path + ".inputs:translations"),
                                (tf_compute_path + ".outputs:orientations", tf_publisher_path + ".inputs:orientations"),
                            ],
                        },
                    )
                    print("AIAA_TF_GRAPH migrated to IsaacComputeTransformTree", flush=True)
                else:
                    # The scene may already contain the transform-tree node
                    # from a previous launch that was saved. Refresh its
                    # targets each time so later articulation corrections are
                    # not skipped just because the migration node exists.
                    og.Controller.edit(
                        tf_graph,
                        {
                            og.Controller.Keys.SET_VALUES: [
                                (tf_compute_path + ".inputs:targetPrims", targets),
                                (tf_compute_path + ".inputs:parentPrim", parent_targets),
                            ],
                        },
                    )
                    print("AIAA_TF_GRAPH targets refreshed", flush=True)

        # Wheel joint states are only consumed by the mapping launch's wheel
        # odometry node. The graph may already exist in the saved USD, so
        # explicitly disable it in teleop and repair its empty-array fallback
        # when mapping enables it.
        joint_graph_path = "/Rover/ROS2_Graph/JointStateGraph"
        joint_graph = stage.GetPrimAtPath(joint_graph_path)
        if not visual_odom:
            if joint_graph.IsValid() and joint_graph.IsActive():
                joint_graph.SetActive(False)
                print("AIAA_JOINT_STATE enabled=False mode=teleop", flush=True)
        else:
            if not joint_graph.IsValid():
                og.Controller.edit(
                    {"graph_path": joint_graph_path, "evaluator_name": "push",
                     "pipeline_stage": og.GraphPipelineStage.GRAPH_PIPELINE_STAGE_SIMULATION},
                    {
                        og.Controller.Keys.CREATE_NODES: [
                            ("OnPlaybackTick", "omni.graph.action.OnPlaybackTick"),
                            ("ReadJointState", "isaacsim.sensors.physics.IsaacReadJointState"),
                            ("PublishJointState", "isaacsim.ros2.bridge.ROS2PublishJointState"),
                        ],
                        og.Controller.Keys.CONNECT: [
                            ("OnPlaybackTick.outputs:tick", "ReadJointState.inputs:execIn"),
                            ("ReadJointState.outputs:execOut", "PublishJointState.inputs:execIn"),
                            ("ReadJointState.outputs:jointNames", "PublishJointState.inputs:jointNames"),
                            ("ReadJointState.outputs:jointPositions", "PublishJointState.inputs:jointPositions"),
                            ("ReadJointState.outputs:jointVelocities", "PublishJointState.inputs:jointVelocities"),
                            ("ReadJointState.outputs:jointEfforts", "PublishJointState.inputs:jointEfforts"),
                            ("ReadJointState.outputs:jointDofTypes", "PublishJointState.inputs:jointDofTypes"),
                            ("ReadJointState.outputs:stageMetersPerUnit", "PublishJointState.inputs:stageMetersPerUnit"),
                            ("ReadJointState.outputs:sensorTime", "PublishJointState.inputs:sensorTime"),
                        ],
                        og.Controller.Keys.SET_VALUES: [
                            ("ReadJointState.inputs:prim", Sdf.Path("/Rover")),
                            ("PublishJointState.inputs:topicName", "/joint_states"),
                        ],
                    },
                )
                joint_graph = stage.GetPrimAtPath(joint_graph_path)

            if joint_graph.IsValid():
                joint_graph.SetActive(True)
                joint_publisher_path = joint_graph_path + "/PublishJointState"
                joint_publisher = stage.GetPrimAtPath(joint_publisher_path)
                if joint_publisher.IsValid():
                    # ROS2PublishJointState only uses the sensor path while
                    # its arrays are nonempty. Keep a valid articulation path
                    # for startup/Stop and use the bridge-owned default ROS
                    # context instead of a graph-local context lifetime.
                    # targetPrim is an OmniGraph target relationship, not a
                    # value attribute. Newly created graphs may not yet have
                    # a registered Controller.graph handle; author the USD
                    # relationship directly so first-launch mapping works.
                    joint_publisher.GetRelationship("inputs:targetPrim").SetTargets(
                        [Sdf.Path("/Rover")])
                    context_input = joint_publisher.GetAttribute("inputs:context")
                    if context_input and context_input.GetConnections():
                        context_input.SetConnections([])
                        context_input.Set(0)
                    print("AIAA_JOINT_STATE enabled=True topic=/joint_states fallback=/Rover",
                          flush=True)

        if not oak_enabled:
            for graph_path in ("/ActionGraph", "/CameraActionGraph"):
                camera_graph = stage.GetPrimAtPath(graph_path)
                if camera_graph.IsValid() and camera_graph.IsActive():
                    camera_graph.SetActive(False)
                    print(f"AIAA_OAK_CAMERA enabled=False graph={graph_path}", flush=True)
        camera = stage.GetPrimAtPath("/Rover/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB")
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

        renderer_settings = carb.settings.get_settings()
        # Keep color rendering enabled across renderer transitions. Mode 0
        # produces a black viewport even with RealTimePathTracing selected.
        renderer_settings.set("/rtx/minimal/mode", 2)
        if render_mode == "MinimalTextured":
            renderer_settings.set("/rtx/post/aa/op", 3)
            renderer_settings.set("/rtx/rendermode", "MinimalRendering")
        else:
            renderer_settings.set("/rtx/post/aa/op", 4)
            renderer_settings.set("/rtx/rendermode", "RealTimePathTracing")
        print(f"AIAA_RENDER_MODE {render_mode}", flush=True)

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
        if os.environ.get("AIAA_ROVER_HEADLESS") != "1":
            repo = Path(__file__).resolve().parents[2]
            if str(repo) not in sys.path:
                sys.path.insert(0, str(repo))
            from isaac.keyboard_drive import start as start_keyboard_drive
            start_keyboard_drive()
        if os.environ.get("AIAA_ROVER_HEADLESS") == "1":
            omni.timeline.get_timeline_interface().play()
            print("AIAA_HEADLESS_AUTOPLAY started", flush=True)
        return
    if not cpu_physics and not sand_deformation:
        print("AIAA_SCENE_CONFIG skipped: no rover physics scene", flush=True)
        return
    raise RuntimeError("Physics scene or sand tiles did not compose within 180 Kit updates")


asyncio.ensure_future(_configure_scene())
