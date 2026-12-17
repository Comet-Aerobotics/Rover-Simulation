#!/usr/bin/env python3
"""Drive the playing canonical Isaac rover through short, visible ROS commands.

Run inside the rover ROS container. Publishes a zero Twist at the end even if
interrupted, and reports the odometry pose before and after each phase.
"""

from __future__ import annotations

import argparse
import json
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


def pose_from_odom(message: Odometry) -> dict[str, float]:
    position = message.pose.pose.position
    rotation = message.pose.pose.orientation
    yaw = math.atan2(
        2.0 * (rotation.w * rotation.z + rotation.x * rotation.y),
        1.0 - 2.0 * (rotation.y * rotation.y + rotation.z * rotation.z),
    )
    return {"x": float(position.x), "y": float(position.y), "yaw": yaw}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linear-speed", type=float, default=0.15)
    parser.add_argument("--angular-speed", type=float, default=0.35)
    parser.add_argument("--phase-seconds", type=float, default=4.0)
    parser.add_argument("--rate-hz", type=float, default=20.0)
    parser.add_argument("--only", choices=("forward", "reverse", "turn_left", "turn_right"))
    args = parser.parse_args()
    if not (0 < args.linear_speed <= 0.3 and 0 < args.angular_speed <= 0.6):
        parser.error("Speeds must be positive and at most 0.3 m/s and 0.6 rad/s")
    if not (0 < args.phase_seconds <= 10 and 5 <= args.rate_hz <= 50):
        parser.error("Phase duration must be 0–10 s and rate 5–50 Hz")

    rclpy.init()
    node = rclpy.create_node("aiaa_rover_drive_probe")
    publisher = node.create_publisher(Twist, "/cmd_vel", 10)
    latest_pose: dict[str, float] | None = None

    def on_odom(message: Odometry) -> None:
        nonlocal latest_pose
        latest_pose = pose_from_odom(message)

    subscription = node.create_subscription(Odometry, "/odom", on_odom, 10)
    period = 1.0 / args.rate_hz

    def send(linear: float, angular: float, duration: float) -> None:
        end = time.monotonic() + duration
        while time.monotonic() < end:
            message = Twist()
            message.linear.x = linear
            message.angular.z = angular
            publisher.publish(message)
            rclpy.spin_once(node, timeout_sec=period)

    phases = [
        ("forward", args.linear_speed, 0.0),
        ("reverse", -args.linear_speed, 0.0),
        ("turn_left", 0.0, args.angular_speed),
        ("turn_right", 0.0, -args.angular_speed),
    ]
    if args.only:
        phases = [phase for phase in phases if phase[0] == args.only]
    report: dict[str, object] = {"phase_seconds_wall": args.phase_seconds, "phases": []}
    try:
        deadline = time.monotonic() + 8.0
        while (publisher.get_subscription_count() == 0 or latest_pose is None) and time.monotonic() < deadline:
            send(0.0, 0.0, 0.1)
        if publisher.get_subscription_count() == 0 or latest_pose is None:
            raise RuntimeError("No Isaac /cmd_vel subscriber or /odom payload; press Play and check ROS DDS")
        report["initial_pose"] = latest_pose.copy()
        for name, linear, angular in phases:
            before = latest_pose.copy()
            print(f"PHASE_START {name} linear={linear} angular={angular}", flush=True)
            send(linear, angular, args.phase_seconds)
            send(0.0, 0.0, 0.5)
            after = latest_pose.copy() if latest_pose else None
            report["phases"].append(
                {"name": name, "command_linear_m_s": linear,
                 "command_angular_rad_s": angular, "before": before, "after": after}
            )
            print(f"{name}: {before} -> {after}", flush=True)
        report["status"] = "complete"
    except Exception as error:
        report["status"] = "error"
        report["error"] = str(error)
        raise
    finally:
        send(0.0, 0.0, 0.75)
        print(json.dumps(report, indent=2), flush=True)
        node.destroy_subscription(subscription)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
