#!/usr/bin/env python3
"""Observe live ROS outputs during a camera or mapping/Nav2 benchmark window."""

import argparse
import json
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import JointState, LaserScan, PointCloud2


TOPICS = {
    "clock": ("/clock", Clock),
    "scan": ("/scan", LaserScan),
    "odom": ("/odom", Odometry),
    "cmd_vel": ("/cmd_vel", Twist),
    "joint_states": ("/joint_states", JointState),
    "map": ("/map", OccupancyGrid),
    "cloud_map": ("/rtabmap/cloud_map", PointCloud2),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--warmup-seconds", type=float, default=2.0)
    args = parser.parse_args()
    if args.seconds <= 0 or args.warmup_seconds < 0:
        parser.error("seconds must be positive and warmup nonnegative")

    rclpy.init()
    node = rclpy.create_node("rover_stack_benchmark")
    records = {key: {"count": 0, "first_wall": None, "last_wall": None}
               for key in TOPICS}
    first_clock = last_clock = None
    first_pose = last_pose = None
    nonzero_commands = 0
    latest_map = None
    latest_cloud = None
    measuring = False

    def receive(key):
        def callback(message):
            nonlocal first_clock, last_clock, first_pose, last_pose
            nonlocal nonzero_commands, latest_map, latest_cloud
            if not measuring:
                return
            now = time.monotonic()
            record = records[key]
            record["count"] += 1
            if record["first_wall"] is None:
                record["first_wall"] = now
            record["last_wall"] = now
            if key == "clock":
                value = message.clock.sec + message.clock.nanosec / 1e9
                first_clock = value if first_clock is None else first_clock
                last_clock = value
            elif key == "odom":
                position = message.pose.pose.position
                xy = (position.x, position.y)
                first_pose = xy if first_pose is None else first_pose
                last_pose = xy
            elif key == "cmd_vel":
                if abs(message.linear.x) > 1e-4 or abs(message.angular.z) > 1e-4:
                    nonzero_commands += 1
            elif key == "map":
                latest_map = {"width": message.info.width,
                              "height": message.info.height,
                              "known_cells": sum(value >= 0 for value in message.data)}
            elif key == "cloud_map":
                latest_cloud = {"width": message.width,
                                "height": message.height,
                                "data_bytes": len(message.data)}
        return callback

    subscriptions = [node.create_subscription(msg_type, topic, receive(key),
                                             qos_profile_sensor_data)
                     for key, (topic, msg_type) in TOPICS.items()]
    try:
        deadline = time.monotonic() + args.warmup_seconds
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.05)
        nodes = {f"{namespace.rstrip('/')}/{name}".replace("//", "/")
                 for name, namespace in node.get_node_names_and_namespaces()}
        graph = {key: {"topic": topic,
                       "publishers": node.count_publishers(topic),
                       "subscribers": node.count_subscribers(topic)}
                 for key, (topic, _) in TOPICS.items()}
        measuring = True
        start = time.monotonic()
        end = start + args.seconds
        while time.monotonic() < end:
            rclpy.spin_once(node, timeout_sec=min(0.05, max(0.0, end - time.monotonic())))
        elapsed = time.monotonic() - start
        nodes.update(f"{namespace.rstrip('/')}/{name}".replace("//", "/")
                     for name, namespace in node.get_node_names_and_namespaces())
    finally:
        subscriptions.clear()
        node.destroy_node()
        rclpy.shutdown()

    for record in records.values():
        record["wall_hz"] = round(record["count"] / elapsed, 3)
        record.pop("first_wall")
        record.pop("last_wall")
    sim_seconds = (last_clock - first_clock) if first_clock is not None and last_clock is not None else None
    travel = (math.dist(first_pose, last_pose)
              if first_pose is not None and last_pose is not None else None)
    print(json.dumps({
        "wall_seconds": round(elapsed, 3),
        "clock_sim_seconds": round(sim_seconds, 3) if sim_seconds is not None else None,
        "real_time_factor": round(sim_seconds / elapsed, 3) if sim_seconds is not None else None,
        "topics": records,
        "graph": graph,
        "nodes": sorted(nodes),
        "odom_displacement_m": round(travel, 4) if travel is not None else None,
        "nonzero_cmd_vel_messages": nonzero_commands,
        "latest_map": latest_map,
        "latest_cloud_map": latest_cloud,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
