"""Send W1 -> W2 -> W3 to Nav2 using NavigateThroughPoses."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import time


def load_waypoints(path: Path) -> list[tuple[str, float, float, float]]:
    import yaml

    with path.open(encoding="utf-8") as stream:
        data = yaml.safe_load(stream)
    if not isinstance(data, dict) or data.get("enabled") is not True:
        raise ValueError("Set enabled: true after assigning safe W1, W2, W3 map poses")
    if data.get("frame_id") != "map":
        raise ValueError("Waypoint frame_id must be map")
    rows = data.get("poses")
    if (not isinstance(rows, list) or len(rows) != 3 or
            not all(isinstance(row, dict) for row in rows) or
            [row.get("name") for row in rows] != ["W1", "W2", "W3"]):
        raise ValueError("Waypoints must be exactly W1, W2, W3 in order")
    poses = []
    for row in rows:
        try:
            x, y, yaw = (float(row[key]) for key in ("x", "y", "yaw_rad"))
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"{row['name']} needs numeric x, y, yaw_rad") from exc
        if not all(math.isfinite(value) for value in (x, y, yaw)):
            raise ValueError(f"{row['name']} has a nonfinite pose")
        poses.append((row["name"], x, y, yaw))
    return poses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--waypoints", type=Path, default=Path("/opt/rover/config/waypoints.yaml"))
    parser.add_argument("--timeout-s", type=float, default=600.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    poses = load_waypoints(args.waypoints)
    if args.dry_run:
        for name, x, y, yaw in poses:
            print(f"{name}: map x={x:.3f} y={y:.3f} yaw={yaw:.3f} rad")
        return 0
    if args.timeout_s <= 0:
        parser.error("--timeout-s must be positive")

    import rclpy
    from geometry_msgs.msg import PoseStamped
    from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
    from rclpy.parameter import Parameter

    rclpy.init()
    navigator = BasicNavigator()
    navigator.set_parameters([Parameter("use_sim_time", value=True)])
    try:
        # There is no AMCL lifecycle node: RTAB-Map owns map -> odom.
        navigator.waitUntilNav2Active(localizer="bt_navigator")
        goals = []
        for name, x, y, yaw in poses:
            goal = PoseStamped()
            goal.header.frame_id = "map"
            goal.header.stamp = navigator.get_clock().now().to_msg()
            goal.pose.position.x = x
            goal.pose.position.y = y
            goal.pose.orientation.z = math.sin(yaw / 2.0)
            goal.pose.orientation.w = math.cos(yaw / 2.0)
            goals.append(goal)
            navigator.info(f"Queued {name}: x={x:.3f}, y={y:.3f}, yaw={yaw:.3f}")
        if not navigator.goThroughPoses(goals):
            return 1
        deadline = time.monotonic() + args.timeout_s
        while not navigator.isTaskComplete():
            if time.monotonic() >= deadline:
                navigator.cancelTask()
                navigator.error("Waypoint task exceeded timeout")
                return 1
        result = navigator.getResult()
        navigator.info(f"Waypoint task result: {result}")
        return 0 if result == TaskResult.SUCCEEDED else 1
    except KeyboardInterrupt:
        navigator.cancelTask()
        return 130
    finally:
        navigator.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
