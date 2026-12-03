"""Read-only structural checks for the canonical rover and camera OmniGraphs."""
import argparse
from pathlib import Path
from pxr import Gf, Usd, UsdGeom


def validate(scene: Path, *, local_jackal: bool = False,
             drive_only: bool = False) -> list[str]:
    stage = Usd.Stage.Open(str(scene))
    if not stage:
        return [f"Unable to open USD stage: {scene}"]
    issues = []

    def node(path, node_type):
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.IsValid():
            issues.append(f"Missing node {path}")
            return None
        actual = prim.GetAttribute("node:type").Get()
        if actual != node_type:
            issues.append(f"{path}: expected node:type {node_type}, got {actual}")
        return prim

    def value(prim, name, expected):
        if prim is None: return
        actual = prim.GetAttribute(name).Get()
        if actual != expected:
            issues.append(f"{prim.GetPath()} {name}: expected {expected!r}, got {actual!r}")

    def connection(prim, attr_name, expected):
        if prim is None: return
        actual = [str(x) for x in prim.GetAttribute(attr_name).GetConnections()]
        if actual != [expected]:
            issues.append(f"{prim.GetPath()} {attr_name}: expected connection {expected}, got {actual}")

    g = "/jackal/ActionGraph"
    main_drive = stage.GetPrimAtPath(g)
    if not main_drive.IsValid() or not main_drive.IsActive():
        issues.append("Scene /jackal/ActionGraph is missing or inactive")
    legacy_drive = stage.GetPrimAtPath("/jackal/ROS2_Graph/DriveGraph")
    if legacy_drive.IsValid() and legacy_drive.IsActive():
        issues.append("Imported /jackal/ROS2_Graph/DriveGraph is active alongside the scene controller")
    sub = node(g+"/ros2_subscribe_twist", "isaacsim.ros2.bridge.ROS2SubscribeTwist")
    value(sub, "inputs:topicName", "/cmd_vel")
    scale = node(g+"/scale_to_from_stage_units", "isaacsim.core.nodes.OgnIsaacScaleToFromStageUnit")
    linear = node(g+"/break_3_vector_01", "omni.graph.nodes.BreakVector3")
    linear_input = ([str(x) for x in linear.GetAttribute("inputs:tuple").GetConnections()]
                    if linear is not None else [])
    scaled_input = g+"/scale_to_from_stage_units.outputs:result"
    direct_input = g+"/ros2_subscribe_twist.outputs:linearVelocity"
    if linear_input == [scaled_input]:
        connection(scale, "inputs:value", direct_input)
        value(scale, "inputs:conversion", "toStage")
    elif linear_input == [direct_input]:
        if abs(UsdGeom.GetStageMetersPerUnit(stage) - 1.0) > 1e-9:
            issues.append("Direct Twist linear velocity requires 1 meter per stage unit")
    else:
        issues.append(f"{g}/break_3_vector_01.inputs:tuple: unexpected connection {linear_input}")
    angular = node(g+"/break_3_vector", "omni.graph.nodes.BreakVector3")
    connection(angular, "inputs:tuple", g+"/ros2_subscribe_twist.outputs:angularVelocity")
    diff = node(g+"/differential_controller", "isaacsim.robot.wheeled_robots.DifferentialController")
    value(diff, "inputs:wheelRadius", 0.098)
    value(diff, "inputs:wheelDistance", 0.3755)
    connection(diff, "inputs:linearVelocity", g+"/break_3_vector_01.outputs:x")
    connection(diff, "inputs:angularVelocity", g+"/break_3_vector.outputs:z")
    connection(diff, "inputs:execIn", g+"/ros2_subscribe_twist.outputs:execOut")
    connection(diff, "inputs:dt", g+"/on_playback_tick.outputs:deltaSeconds")
    expected_joints = (["front_left_wheel", "front_right_wheel", "rear_left_wheel", "rear_right_wheel"]
                       if local_jackal else
                       ["front_left_wheel_joint", "front_right_wheel_joint",
                        "rear_left_wheel_joint", "rear_right_wheel_joint"])
    token_paths = [g+"/constant_token",g+"/constant_token_01",g+"/constant_token_02",g+"/constant_token_03"]
    for path, joint in zip(token_paths, expected_joints):
        value(stage.GetPrimAtPath(path), "inputs:value", joint)
        if local_jackal:
            joint_prim = stage.GetPrimAtPath("/jackal/base_link/" + joint)
            if not joint_prim or not joint_prim.IsValid() or joint_prim.GetTypeName() != "PhysicsRevoluteJoint":
                issues.append(f"Local Jackal wheel joint is missing or not revolute: /jackal/base_link/{joint}")
    for suffix, token_pair in (("", token_paths[:2]),("_01", token_paths[2:])):
        arr=node(g+"/make_array"+suffix,"omni.graph.nodes.ConstructArray")
        value(arr,"inputs:arraySize",2)
        connection(arr,"inputs:input0",token_pair[0]+".inputs:value")
        connection(arr,"inputs:input1",token_pair[1]+".inputs:value")
        ctrl=node(g+"/articulation_controller"+suffix,"isaacsim.core.nodes.IsaacArticulationController")
        connection(ctrl,"inputs:jointNames",g+"/make_array"+suffix+".outputs:array")
        connection(ctrl,"inputs:velocityCommand",g+"/differential_controller.outputs:velocityCommand")

    if drive_only:
        print(f"Scene: {scene}\nRover graph: /cmd_vel to differential controller to 2 articulation controllers")
        return issues

    cam = "/ActionGraph"
    if not stage.GetPrimAtPath(cam).IsValid() and stage.GetPrimAtPath("/CameraActionGraph").IsValid():
        cam = "/CameraActionGraph"
    tick=node(cam+"/OnTick", "omni.graph.action.OnTick")
    value(tick,"inputs:onlyPlayback",True)
    rp=node(cam+"/CreateRP","isaacsim.core.nodes.IsaacCreateRenderProduct")
    width = rp.GetAttribute("inputs:width").Get() if rp else None
    height = rp.GetAttribute("inputs:height").Get() if rp else None
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        issues.append(f"Invalid camera render product resolution: {width}x{height}")
    connection(rp,"inputs:execIn",cam+"/OnTick.outputs:tick")
    camera_path = "/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB"
    if rp:
        targets = [str(path) for path in rp.GetRelationship("inputs:cameraPrim").GetTargets()]
        if targets != [camera_path]:
            issues.append(f"{rp.GetPath()} camera target: expected {camera_path}, got {targets}")
    camera = stage.GetPrimAtPath(camera_path)
    mount = stage.GetPrimAtPath("/jackal/base_link/DM9098Pro_enclosure")
    if not camera or not camera.IsA(UsdGeom.Camera) or not mount:
        issues.append(f"Missing camera or mount: {camera_path}")
    else:
        camera_world = UsdGeom.Xformable(camera).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        mount_world = UsdGeom.Xformable(mount).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        offset = camera_world.ExtractTranslation() - mount_world.ExtractTranslation()
        if offset.GetLength() > 1.0:
            issues.append(f"Camera is {offset.GetLength():.3f} m from its mount; expected within 1 m")
        forward = camera_world.TransformDir(Gf.Vec3d(0, 0, -1)).GetNormalized()
        mount_forward = mount_world.TransformDir(Gf.Vec3d(1, 0, 0)).GetNormalized()
        if Gf.Dot(forward, mount_forward) < 0.99:
            issues.append("Camera optical axis does not face forward along its mount")
        clipping = UsdGeom.Camera(camera).GetClippingRangeAttr().Get()
        if not clipping or not 0 < clipping[0] <= 0.1 or clipping[1] <= clipping[0]:
            issues.append(f"Invalid camera clipping range: {clipping}")
    depth=node(cam+"/Depth_CameraHelper","isaacsim.ros2.bridge.ROS2CameraHelper")
    value(depth,"inputs:topicName","/oak/depth"); value(depth,"inputs:type","depth")
    value(depth,"inputs:frameId","oak_d_optical_frame")
    rgb=node(cam+"/RGBImageRaw_CameraHelper","isaacsim.ros2.bridge.ROS2CameraHelper")
    value(rgb,"inputs:topicName","/oak/rgb/image_raw"); value(rgb,"inputs:type","rgb")
    value(rgb,"inputs:frameId","oak_d_optical_frame")
    info=node(cam+"/DepthCameraInfo_CameraInfoHelper","isaacsim.ros2.bridge.ROS2CameraInfoHelper")
    value(info,"inputs:topicName","/oak/depth/camera_info")
    value(info,"inputs:frameId","oak_d_optical_frame")
    rgb_info=node(cam+"/RGBCameraInfo_CameraInfoHelper","isaacsim.ros2.bridge.ROS2CameraInfoHelper")
    value(rgb_info,"inputs:topicName","/oak/rgb/camera_info")
    value(rgb_info,"inputs:frameId","oak_d_optical_frame")
    for helper in (depth, rgb, info, rgb_info):
        connection(helper,"inputs:execIn",cam+"/CreateRP.outputs:execOut")
        connection(helper,"inputs:renderProductPath",cam+"/CreateRP.outputs:renderProductPath")
        if helper:
            enabled = helper.GetAttribute("inputs:enabled")
            if enabled and enabled.HasAuthoredValueOpinion() and enabled.Get() is False:
                issues.append(f"{helper.GetPath()} is disabled")
    if camera:
        schemas = camera.GetMetadata("apiSchemas")
        for schema in ("OmniSensorAPI", "OmniLensDistortionOpenCvPinholeAPI"):
            if schemas is None or schema not in schemas.GetAppliedItems():
                issues.append(f"{camera_path} is missing {schema}")
        value(camera, "omni:sensor:tickRate", 30.0)
        value(camera, "omni:lensdistortion:model", "opencvPinhole")
        if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
            value(camera, "omni:lensdistortion:opencvPinhole:imageSize", Gf.Vec2i(width, height))
        for coefficient in ("s1", "s2", "s3", "s4"):
            value(camera, f"omni:lensdistortion:opencvPinhole:{coefficient}", 0.0)
    clock_g = "/jackal/ROS2_Graph/ClockGraph"
    clock_prim = stage.GetPrimAtPath(clock_g)
    if not clock_prim.IsValid() or not clock_prim.IsActive():
        issues.append(f"Clock graph {clock_g} is missing or inactive")
    else:
        pub_clock = node(clock_g + "/ros2_publish_clock", "isaacsim.ros2.bridge.ROS2PublishClock")
        value(pub_clock, "inputs:topicName", "/clock")
        connection(pub_clock, "inputs:execIn", clock_g + "/on_playback_tick.outputs:tick")
        connection(pub_clock, "inputs:timeStamp", clock_g + "/isaac_read_simulation_time.outputs:simulationTime")

    tf_g = "/jackal/ROS2_Graph/TFGraph"
    tf_prim = stage.GetPrimAtPath(tf_g)
    if not tf_prim.IsValid() or not tf_prim.IsActive():
        issues.append(f"TF/Odometry graph {tf_g} is missing or inactive")
    else:
        pub_odom = node(tf_g + "/ros2_publish_odometry", "isaacsim.ros2.bridge.ROS2PublishOdometry")
        value(pub_odom, "inputs:topicName", "/odom")
        value(pub_odom, "inputs:odomFrameId", "odom")
        value(pub_odom, "inputs:chassisFrameId", "base_link")
        pub_raw_tf = node(tf_g + "/ros2_publish_raw_transform_tree", "isaacsim.ros2.bridge.ROS2PublishRawTransformTree")
        # The node's schema default resolves to /tf when no authored value is present.
        if pub_raw_tf and pub_raw_tf.GetAttribute("inputs:topicName").Get() not in (None, "/tf"):
            issues.append(f"{pub_raw_tf.GetPath()} publishes a nonstandard TF topic")
        value(pub_raw_tf, "inputs:parentFrameId", "odom")
        value(pub_raw_tf, "inputs:childFrameId", "base_link")

    print(f"Scene: {scene}\nRover graph: /cmd_vel to differential controller to 2 articulation controllers\nCamera graph: {width}x{height} at 30 Hz, /oak/depth, /oak/rgb/image_raw, /oak/depth/camera_info, /oak/rgb/camera_info\nClock/Odom: /clock, /odom, /tf (odom -> base_link)")
    return issues


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("scene",nargs="?",type=Path,default=Path("scenes/CAMERASYNCSSMOETIMES.usd"))
    parser.add_argument("--local-jackal",action="store_true",
        help="Validate the local OmniLRS Jackal candidate's wheel-joint names and prims")
    parser.add_argument("--drive-only",action="store_true",
        help="Validate the single scene drive graph without requiring the OAK camera graph")
    args=parser.parse_args()
    errors=validate(args.scene,local_jackal=args.local_jackal,drive_only=args.drive_only)
    for error in errors: print("ERROR:",error)
    raise SystemExit(bool(errors))
