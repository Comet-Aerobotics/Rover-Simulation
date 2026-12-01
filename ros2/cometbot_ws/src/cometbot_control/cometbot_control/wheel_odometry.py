"""Integrate differential-drive wheel joint states into planar odometry."""

from __future__ import annotations

import math


def differential_twist(left_rad_s: float, right_rad_s: float,
                       wheel_radius_m: float, track_width_m: float) -> tuple[float, float]:
    if not all(math.isfinite(v) for v in
               (left_rad_s, right_rad_s, wheel_radius_m, track_width_m)):
        raise ValueError("Wheel speeds and geometry must be finite")
    if wheel_radius_m <= 0 or track_width_m <= 0:
        raise ValueError("Wheel radius and track width must be positive")
    left = wheel_radius_m * left_rad_s
    right = wheel_radius_m * right_rad_s
    return (left + right) / 2.0, (right - left) / track_width_m


def integrate_pose(x: float, y: float, yaw: float, linear: float,
                   angular: float, dt: float) -> tuple[float, float, float]:
    if not math.isfinite(dt) or dt < 0:
        raise ValueError("dt must be finite and nonnegative")
    half_turn = angular * dt * 0.5
    distance = linear * dt
    midpoint_yaw = yaw + half_turn
    return (x + distance * math.cos(midpoint_yaw),
            y + distance * math.sin(midpoint_yaw),
            math.atan2(math.sin(yaw + angular * dt), math.cos(yaw + angular * dt)))


def main(args=None) -> int:
    import rclpy
    from geometry_msgs.msg import TransformStamped
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from sensor_msgs.msg import JointState
    from tf2_ros import TransformBroadcaster

    class WheelOdometryNode(Node):
        def __init__(self):
            super().__init__("wheel_odometry")
            self.declare_parameter("joint_states_topic", "/joint_states")
            self.declare_parameter("odom_topic", "/odom")
            self.declare_parameter("odom_frame", "odom")
            self.declare_parameter("base_frame", "base_link")
            self.declare_parameter("wheel_radius_m", 0.098)
            self.declare_parameter("track_width_m", 0.3755)
            self.declare_parameter("left_wheels", ["front_left_wheel", "rear_left_wheel"])
            self.declare_parameter("right_wheels", ["front_right_wheel", "rear_right_wheel"])
            self.declare_parameter("publish_tf", True)
            self.radius = float(self.get_parameter("wheel_radius_m").value)
            self.track = float(self.get_parameter("track_width_m").value)
            self.left = list(self.get_parameter("left_wheels").value)
            self.right = list(self.get_parameter("right_wheels").value)
            self.frame = str(self.get_parameter("odom_frame").value)
            self.base = str(self.get_parameter("base_frame").value)
            self.send_tf = bool(self.get_parameter("publish_tf").value)
            self.x = self.y = self.yaw = 0.0
            self.last_stamp = None
            self.odom_pub = self.create_publisher(
                Odometry, str(self.get_parameter("odom_topic").value), 10)
            self.tf_pub = TransformBroadcaster(self) if self.send_tf else None
            self.sub = self.create_subscription(
                JointState, str(self.get_parameter("joint_states_topic").value),
                self.on_joint_state, 20)

        def on_joint_state(self, message):
            stamp = message.header.stamp
            now = (stamp.sec + stamp.nanosec * 1e-9
                   if stamp.sec or stamp.nanosec else self.get_clock().now().nanoseconds * 1e-9)
            if self.last_stamp is None:
                self.last_stamp = now
                return
            dt = now - self.last_stamp
            self.last_stamp = now
            if not 0.0 < dt <= 1.0:
                return
            velocities = dict(zip(message.name, message.velocity))
            if any(name not in velocities for name in self.left + self.right):
                return
            left_speed = sum(float(velocities[name]) for name in self.left) / len(self.left)
            right_speed = sum(float(velocities[name]) for name in self.right) / len(self.right)
            linear, angular = differential_twist(left_speed, right_speed, self.radius, self.track)
            self.x, self.y, self.yaw = integrate_pose(
                self.x, self.y, self.yaw, linear, angular, dt)
            header = message.header
            odom = Odometry()
            odom.header.stamp = header.stamp if stamp.sec or stamp.nanosec else self.get_clock().now().to_msg()
            odom.header.frame_id = self.frame
            odom.child_frame_id = self.base
            odom.pose.pose.position.x = self.x
            odom.pose.pose.position.y = self.y
            odom.pose.pose.orientation.z = math.sin(self.yaw / 2.0)
            odom.pose.pose.orientation.w = math.cos(self.yaw / 2.0)
            odom.twist.twist.linear.x = linear
            odom.twist.twist.angular.z = angular
            self.odom_pub.publish(odom)
            if self.tf_pub:
                tf = TransformStamped()
                tf.header = odom.header
                tf.child_frame_id = self.base
                tf.transform.translation.x = self.x
                tf.transform.translation.y = self.y
                tf.transform.rotation = odom.pose.pose.orientation
                self.tf_pub.sendTransform(tf)

    rclpy.init(args=args)
    node = WheelOdometryNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0
