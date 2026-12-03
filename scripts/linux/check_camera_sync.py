#!/usr/bin/env python3
"""Measure live OAK image delivery, CameraInfo pairing, and clock rate."""

import argparse
from collections import Counter
import json
import time

import rclpy
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
    qos_profile_sensor_data,
)
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import CameraInfo, Image


def stamp(message):
    header = message.header.stamp if hasattr(message, "header") else message.clock
    return header.sec, header.nanosec


def summarize_messages(messages, elapsed):
    stamps = Counter(item[1] for item in messages)
    payload_bytes = sum(item[2] for item in messages)
    metadata = messages[0][3] if messages else {}
    stamp_elapsed = None
    stamp_hz = None
    if len(stamps) > 1:
        first_stamp = min(stamps)
        last_stamp = max(stamps)
        stamp_elapsed = ((last_stamp[0] - first_stamp[0])
                         + (last_stamp[1] - first_stamp[1]) / 1e9)
        if stamp_elapsed > 0:
            stamp_hz = round((len(stamps) - 1) / stamp_elapsed, 2)
    return {
        "messages": len(messages),
        "unique_stamps": len(stamps),
        "wall_hz": round(len(messages) / elapsed, 2),
        "stamp_hz": stamp_hz,
        "first_stamp": list(messages[0][1]) if messages else None,
        "last_stamp": list(messages[-1][1]) if messages else None,
        "payload_bytes": payload_bytes,
        "payload_mib_per_second": round(payload_bytes / elapsed / (1024 * 1024), 3),
        "message": metadata or None,
    }


def pair_count(images, infos):
    image_stamps = Counter(item[1] for item in images)
    info_stamps = Counter(item[1] for item in infos)
    return sum(min(count, info_stamps[key]) for key, count in image_stamps.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=15.0)
    parser.add_argument("--warmup-seconds", type=float, default=2.0)
    parser.add_argument("--drain-seconds", type=float, default=0.25)
    parser.add_argument("--min-depth-hz", type=float, default=1.0)
    parser.add_argument("--min-depth-stamp-hz", type=float, default=0.0)
    parser.add_argument("--min-pair-ratio", type=float, default=0.95)
    parser.add_argument("--max-info-ratio", type=float, default=1.5)
    parser.add_argument("--image-qos", choices=("sensor-data", "reliable"), default="sensor-data")
    parser.add_argument("--image-streams", choices=("none", "depth", "rgb", "both"), default="both")
    parser.add_argument("--depth-topic", default="/oak/depth", help="Depth Image topic for transport probes")
    parser.add_argument("--target-profile", action="store_true",
                        help="Require 1280x800 RGB and depth at 30 Hz wall/stamp rate, exact pairs, and RTF >= 1")
    args = parser.parse_args()
    if (args.seconds <= 0 or args.warmup_seconds < 0 or args.drain_seconds < 0
            or args.min_depth_hz < 0 or args.min_depth_stamp_hz < 0):
        parser.error("seconds must be positive; warmup, drain, and minimum rates cannot be negative")
    if args.target_profile and args.image_streams != "both":
        parser.error("--target-profile requires --image-streams both")

    received = {key: [] for key in ("depth", "depth_info", "rgb", "rgb_info", "clock")}

    def callback(key, *, image=False):
        def receive(message):
            header_stamp = stamp(message)
            size = len(message.data) if image else 0
            detail = ({
                "width": message.width,
                "height": message.height,
                "encoding": message.encoding,
                "step": message.step,
            } if image else ({
                "width": message.width,
                "height": message.height,
                "distortion_model": message.distortion_model,
            } if isinstance(message, CameraInfo) else {}))
            received[key].append((time.monotonic(), header_stamp, size, detail))
        return receive

    rclpy.init()
    node = rclpy.create_node("oak_camera_sync_probe")
    camera_info_qos = QoSProfile(
        history=QoSHistoryPolicy.KEEP_LAST,
        depth=10,
        reliability=QoSReliabilityPolicy.RELIABLE,
        durability=QoSDurabilityPolicy.VOLATILE,
    )
    image_qos = (camera_info_qos if args.image_qos == "reliable"
                 else qos_profile_sensor_data)
    subscriptions = [
        node.create_subscription(CameraInfo, "/oak/depth/camera_info", callback("depth_info"), camera_info_qos),
        node.create_subscription(CameraInfo, "/oak/rgb/camera_info", callback("rgb_info"), camera_info_qos),
        node.create_subscription(Clock, "/clock", callback("clock"), 10),
    ]
    image_subscriptions = []
    if args.image_streams in ("depth", "both"):
        image_subscriptions.append(node.create_subscription(
            Image, args.depth_topic, callback("depth", image=True), image_qos))
    if args.image_streams in ("rgb", "both"):
        image_subscriptions.append(node.create_subscription(
            Image, "/oak/rgb/image_raw", callback("rgb", image=True), image_qos))
    subscriptions.extend(image_subscriptions)
    try:
        warmup_start = time.monotonic()
        while time.monotonic() - warmup_start < args.warmup_seconds:
            rclpy.spin_once(node, timeout_sec=0.05)
        # Keep CameraInfo from warmup: its callback can precede the paired
        # image by more than a wall-time drain interval when simulation RTF is
        # low. Drop warmup images and clock samples from the reported metrics.
        for key, messages in received.items():
            if not key.endswith("info"):
                messages.clear()

        # Keep a short lead-in so CameraInfo that arrived just before the
        # measurement boundary can still be paired with a boundary image.
        start = time.monotonic() + args.drain_seconds
        end = start + args.seconds
        while time.monotonic() < end:
            rclpy.spin_once(node, timeout_sec=min(0.05, max(0.0, end - time.monotonic())))
        measured_end = time.monotonic()
        drain_end = measured_end + args.drain_seconds
        while time.monotonic() < drain_end:
            rclpy.spin_once(node, timeout_sec=min(0.05, max(0.0, drain_end - time.monotonic())))
    finally:
        subscriptions.clear()
        node.destroy_node()
        rclpy.shutdown()

    elapsed = measured_end - start
    streams = {}
    for key, messages in received.items():
        stream_end = drain_end if key.endswith("info") else measured_end
        sample = [item for item in messages if start <= item[0] <= stream_end]
        streams[key] = summarize_messages(sample, elapsed)

    for image, info in (("depth", "depth_info"), ("rgb", "rgb_info")):
        image_stamps = [item for item in received[image] if start <= item[0] <= measured_end]
        info_stamps = [item for item in received[info] if start <= item[0] <= drain_end]
        paired_info_stamps = [item for item in received[info]
                              if warmup_start <= item[0] <= drain_end]
        # Include the lead-in for exact stamp pairing, but keep the published
        # CameraInfo rate restricted to the requested measurement window.
        pairs = pair_count(image_stamps, paired_info_stamps)
        count = len(image_stamps)
        streams[image]["exact_pairs"] = pairs
        streams[image]["pair_ratio"] = round(pairs / count, 3) if count else 0.0
        streams[image]["info_to_image_ratio"] = round(len(info_stamps) / count, 3) if count else None
        image_counts = Counter(item[1] for item in image_stamps)
        info_counts = Counter(item[1] for item in paired_info_stamps)
        streams[image]["unmatched_image_stamps"] = [
            list(key) for key, image_count in image_counts.items()
            if info_counts[key] < image_count
        ]

    clock = [item for item in received["clock"] if start <= item[0] <= measured_end]
    sim_seconds = None
    if len(clock) >= 2:
        sim_seconds = ((clock[-1][1][0] - clock[0][1][0])
                       + (clock[-1][1][1] - clock[0][1][1]) / 1e9)
    result = {
        "seconds": round(elapsed, 2),
        "warmup_seconds": args.warmup_seconds,
        "drain_seconds": args.drain_seconds,
        "image_qos": args.image_qos,
        "image_streams": args.image_streams,
        "clock_sim_seconds": round(sim_seconds, 3) if sim_seconds is not None else None,
        "real_time_factor": round(sim_seconds / elapsed, 3) if sim_seconds is not None else None,
        "streams": streams,
    }
    if args.target_profile:
        target_checks = {}
        for key in ("depth", "rgb"):
            sample = streams[key]
            observed = [item[3] for item in received[key]
                        if start <= item[0] <= measured_end]
            target_checks[key] = (
                sample["messages"] / elapsed >= 30.0
                and sample["stamp_hz"] is not None and sample["stamp_hz"] >= 30.0
                and bool(observed)
                and all(item.get("width") == 1280 and item.get("height") == 800
                        for item in observed)
                and sample["pair_ratio"] >= 0.95
            )
        target_checks["real_time_factor"] = (
            sim_seconds is not None and sim_seconds / elapsed >= 1.0
        )
        result["target_checks"] = target_checks
        result["target_profile_pass"] = all(target_checks.values())
    print(json.dumps(result, sort_keys=True))

    if args.target_profile:
        return 0 if result["target_profile_pass"] else 1

    depth = streams["depth"]
    if args.image_streams == "none":
        return 0
    return 0 if (
        depth["messages"] > 0
        and depth["wall_hz"] >= args.min_depth_hz
        and (args.min_depth_stamp_hz == 0 or (depth["stamp_hz"] is not None
                                              and depth["stamp_hz"] >= args.min_depth_stamp_hz))
        and depth["pair_ratio"] >= args.min_pair_ratio
        and depth["info_to_image_ratio"] <= args.max_info_ratio
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
