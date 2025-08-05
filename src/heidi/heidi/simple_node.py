#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from mavros_msgs.srv import CommandBool, SetMode
from geometry_msgs.msg import PoseStamped
import time


class SubmarineNavigator(Node):
    def __init__(self):
        super().__init__('submarine_navigator')

        self.arm_client = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.mode_client = self.create_client(SetMode, '/mavros/set_mode')
        self.setpoint_pub = self.create_publisher(PoseStamped, '/mavros/setpoint_position/local', 10)

        self.get_logger().info("SubmarineNavigator node initialized.")

    def wait_for_services(self):
        self.get_logger().info("Waiting for MAVROS services...")
        while not self.arm_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn("Waiting for /cmd/arming service...")
        while not self.mode_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn("Waiting for /set_mode service...")

    def stream_dummy_setpoints(self, duration=3.0):
        pose = PoseStamped()
        pose.header.frame_id = "base_link"
        pose.pose.position.x = 0.0
        pose.pose.position.y = 0.0
        pose.pose.position.z = 0.0
        pose.pose.orientation.w = 1.0
        self.get_logger().info("Streaming dummy setpoints...")
        start = time.time()
        while time.time() - start < duration:
            pose.header.stamp = self.get_clock().now().to_msg()
            self.setpoint_pub.publish(pose)
            time.sleep(0.1)

    def set_mode(self, mode: str):
        request = SetMode.Request()
        request.custom_mode = mode
        future = self.mode_client.call_async(request)
        rclpy.spin_until_future_complete(self, future)

        if future.result() and future.result().mode_sent:
            self.get_logger().info(f"Mode set to {mode}.")
        else:
            self.get_logger().error("Failed to set mode.")

    def arm(self):
        request = CommandBool.Request()
        request.value = True
        future = self.arm_client.call_async(request)
        rclpy.spin_until_future_complete(self, future)

        if future.result() and future.result().success:
            self.get_logger().info("Submarine armed.")
        else:
            self.get_logger().error("Failed to arm submarine.")

    def go_to_position(self, x: float, y: float, z: float, duration: float = 5.0):
        pose = PoseStamped()
        pose.header.frame_id = "base_link"
        pose.pose.position.x = x
        pose.pose.position.y = y
        pose.pose.position.z = z
        pose.pose.orientation.w = 1.0

        self.get_logger().info(f"Sending position: x={x}, y={y}, z={z}")
        start = time.time()
        while time.time() - start < duration:
            pose.header.stamp = self.get_clock().now().to_msg()
            self.setpoint_pub.publish(pose)
            time.sleep(0.1)


def main(args=None):
    rclpy.init(args=args)
    node = SubmarineNavigator()
    node.wait_for_services()

    # Send setpoints for 3 seconds before switching to GUIDED
    node.stream_dummy_setpoints(duration=3.0)

    node.set_mode("GUIDED")
    time.sleep(1.0)
    node.arm()
    time.sleep(1.0)

    # Move to target position
    node.go_to_position(30.0, 53.0, -40.0, duration=5.0)
    time.sleep(10.0)

    # Return to origin
    node.go_to_position(0.0, 0.0, 0.0, duration=7.0)
    node.get_logger().info("Mission complete.")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
