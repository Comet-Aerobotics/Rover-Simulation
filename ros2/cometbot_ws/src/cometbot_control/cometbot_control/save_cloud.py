"""Save one RTAB-Map cloud_map message as a binary XYZ PLY point cloud."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import numpy as np


def write_xyz_ply(path: Path, points: np.ndarray) -> None:
    xyz = np.asarray(points, dtype="<f4")
    if xyz.ndim != 2 or xyz.shape[1] != 3:
        raise ValueError("Expected N x 3 XYZ points")
    if not np.isfinite(xyz).all():
        raise ValueError("Point cloud contains nonfinite coordinates")
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ("ply\nformat binary_little_endian 1.0\n"
              f"element vertex {len(xyz)}\n"
              "property float x\nproperty float y\nproperty float z\nend_header\n")
    with path.open("wb") as stream:
        stream.write(header.encode("ascii"))
        stream.write(xyz.tobytes(order="C"))


def write_rgb_ply(path: Path, points: np.ndarray, colors: np.ndarray) -> None:
    xyz = np.asarray(points, dtype="<f4")
    rgb = np.asarray(colors, dtype=np.uint8)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or rgb.shape != (len(xyz), 3):
        raise ValueError("Expected matching N x 3 XYZ and RGB arrays")
    if not np.isfinite(xyz).all():
        raise ValueError("Point cloud contains nonfinite coordinates")
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ("ply\nformat binary_little_endian 1.0\n"
              f"element vertex {len(xyz)}\n"
              "property float x\nproperty float y\nproperty float z\n"
              "property uchar red\nproperty uchar green\nproperty uchar blue\n"
              "end_header\n")
    vertex = np.empty(len(xyz), dtype=[
        ("x", "<f4"), ("y", "<f4"), ("z", "<f4"),
        ("red", "u1"), ("green", "u1"), ("blue", "u1")])
    for index, name in enumerate(("x", "y", "z")):
        vertex[name] = xyz[:, index]
    for index, name in enumerate(("red", "green", "blue")):
        vertex[name] = rgb[:, index]
    with path.open("wb") as stream:
        stream.write(header.encode("ascii"))
        stream.write(vertex.tobytes(order="C"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default="/rtabmap/cloud_map")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-s", type=float, default=30.0)
    args = parser.parse_args()
    if args.timeout_s <= 0:
        parser.error("--timeout-s must be positive")

    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import PointCloud2
    from sensor_msgs_py import point_cloud2

    messages = []
    rclpy.init()
    node = rclpy.create_node("rover_cloud_export")
    subscription = node.create_subscription(
        PointCloud2, args.topic, messages.append, qos_profile_sensor_data)
    try:
        deadline = time.monotonic() + args.timeout_s
        while not messages and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.2)
        if not messages:
            raise TimeoutError(f"No PointCloud2 received on {args.topic}")
        message = messages[0]
        fields = {field.name: field.datatype for field in message.fields}
        rgb_channels = all(name in fields for name in ("r", "g", "b"))
        packed_rgb = "rgb" if "rgb" in fields else ("rgba" if "rgba" in fields else None)
        selected = (("x", "y", "z", "r", "g", "b") if rgb_channels else
                    (("x", "y", "z", packed_rgb) if packed_rgb else ("x", "y", "z")))
        cloud = point_cloud2.read_points(message, field_names=selected, skip_nans=True)
        if not isinstance(cloud, np.ndarray):
            cloud = np.asarray(list(cloud))
        colors = None
        if getattr(cloud.dtype, "names", None):
            xyz = np.column_stack([cloud[name] for name in ("x", "y", "z")])
            if rgb_channels:
                colors = np.column_stack([cloud[name] for name in ("r", "g", "b")])
            elif packed_rgb:
                packed = cloud[packed_rgb]
                if fields[packed_rgb] == 7:  # sensor_msgs/PointField.FLOAT32 packs RGB bits
                    packed = packed.astype(np.float32, copy=False).view(np.uint32)
                else:
                    packed = packed.astype(np.uint32, copy=False)
                colors = np.column_stack(((packed >> 16) & 255,
                                          (packed >> 8) & 255, packed & 255))
        else:
            values = np.asarray(cloud)
            xyz = values[:, :3].astype(np.float32, copy=False)
            if rgb_channels and values.shape[1] >= 6:
                colors = values[:, 3:6]
            elif packed_rgb and values.shape[1] >= 4:
                packed = values[:, 3]
                packed = (packed.astype(np.float32, copy=False).view(np.uint32)
                          if fields[packed_rgb] == 7 else packed.astype(np.uint32))
                colors = np.column_stack(((packed >> 16) & 255,
                                          (packed >> 8) & 255, packed & 255))
        if colors is not None and colors.size and np.nanmax(colors) <= 1.0:
            colors = colors * 255.0
        if len(xyz) == 0:
            raise ValueError("The received cloud has no valid XYZ points")
        if colors is not None:
            write_rgb_ply(args.output, xyz, colors)
        else:
            write_xyz_ply(args.output, xyz)
        metadata = {
            "topic": args.topic,
            "frame_id": message.header.frame_id,
            "stamp_sec": message.header.stamp.sec,
            "stamp_nanosec": message.header.stamp.nanosec,
            "points": len(xyz),
            "format": ("binary_little_endian XYZ+RGB PLY point cloud" if colors is not None
                       else "binary_little_endian XYZ PLY point cloud"),
            "has_rgb": colors is not None,
        }
        args.output.with_suffix(".json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8")
        print(json.dumps(metadata, sort_keys=True))
        return 0
    finally:
        node.destroy_subscription(subscription)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
