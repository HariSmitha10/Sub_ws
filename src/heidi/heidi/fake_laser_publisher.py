#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
import math
import numpy as np

class FakeLaserPublisher(Node):
    def __init__(self):
        super().__init__('fake_laser_publisher')
        # Topic should be '/scan' for compatibility with most SLAM packages
        self.publisher = self.create_publisher(LaserScan, '/scan', 10)
        self.timer = self.create_timer(0.5, self.publish_scan)
        self.angle_min = -math.pi / 2
        self.angle_max = math.pi / 2
        self.angle_increment = math.radians(1.0)
        self.range_min = 0.2
        self.range_max = 5.0

    def publish_scan(self):
        scan = LaserScan()
        now = self.get_clock().now().to_msg()
        scan.header.stamp = now
        scan.header.frame_id = 'base_scan'  # Frame must match TF tree

        scan.angle_min = self.angle_min
        scan.angle_max = self.angle_max
        scan.angle_increment = self.angle_increment
        scan.time_increment = 0.0
        scan.scan_time = 0.5
        scan.range_min = self.range_min
        scan.range_max = self.range_max

        num_readings = int(round((self.angle_max - self.angle_min) / self.angle_increment)) + 1
        # Sine wave simulates obstacles at different angles
        ranges = 2.0 + 0.5 * np.sin(np.linspace(0, 2 * math.pi, num_readings))
        # Clamp range values within limits
        ranges = np.clip(ranges, self.range_min, self.range_max)
        scan.ranges = ranges.tolist()
        scan.intensities = [1.0] * num_readings

        self.publisher.publish(scan)
        self.get_logger().info("Published fake LaserScan", throttle_duration_sec=5.0)

def main(args=None):
    rclpy.init(args=args)
    node = FakeLaserPublisher()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

