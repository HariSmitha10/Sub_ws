#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, QoSReliabilityPolicy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from mavros_msgs.msg import State
from mavros_msgs.srv import CommandBool, SetMode
import time
import traceback # Import traceback

class WaypointDepthController(Node):
    def __init__(self):
        super().__init__('waypoint_depth_controller')

        self.state = None
        self.current_pose = None
        self.connected = False
        self.armed = False
        self.mode = ''

        # For manual throttling of log messages
        self.last_navigate_log_time = self.get_clock().now()
        self.last_connection_warn_time = self.get_clock().now()
        self.last_mode_armed_warn_time = self.get_clock().now()
        self.last_odom_warn_time = self.get_clock().now()
        self.log_throttle_interval = 1.0 # seconds

        # Flags for one-time logging and state management
        self._navigation_started_logged = False

        # Waypoints: (x, y, z)
        # Assuming Z-up convention. Negative Z means going deeper.
        self.waypoints = [
            (0.0, 0.0, -1.0),  # Go 1 meter deep
            (2.0, 0.0, -2.0),  # Move forward and 2 meters deep
            (2.0, 2.0, -1.5),  # Move right and ascend slightly
            (0.0, 2.0, -3.0),  # Move back, go deeper
            (0.0, 0.0, -1.0)   # Return to initial depth
        ]
        self.waypoint_index = 0

        # QoS for reliable and best effort topics
        qos_default = QoSProfile(depth=10)
        qos_odom = QoSProfile(depth=10, reliability=QoSReliabilityPolicy.BEST_EFFORT)

        # Publishers and Subscribers
        self.pose_pub = self.create_publisher(PoseStamped, '/mavros/setpoint_position/local', 10)
        self.state_sub = self.create_subscription(State, '/mavros/state', self.state_cb, qos_default)
        self.odom_sub = self.create_subscription(Odometry, '/mavros/local_position/odom', self.odom_cb, qos_odom)

        # Service clients (will be used synchronously for initial setup)
        self.arming_client = self.create_client(CommandBool, '/mavros/cmd/arming')
        self.set_mode_client = self.create_client(SetMode, '/mavros/set_mode')

        # Message template for setpoint
        self.setpoint = PoseStamped()
        self.setpoint.header.frame_id = 'map' # Or 'odom' or 'fcu_ned' depending on your MAVROS setup
        self.setpoint.pose.orientation.w = 1.0  # Neutral orientation (no rotation)

        self.get_logger().info("Initialized waypoint depth controller node.")

        # Perform initial setup steps synchronously here
        self._initial_setup()

        # Timers (started AFTER initial setup is complete)
        self.setpoint_timer = self.create_timer(0.05, self.publish_setpoint) # 20 Hz
        self.control_timer = self.create_timer(0.1, self.navigate) # 10 Hz

        self.get_logger().info("Initial setup complete. Starting navigation timers.")


    def state_cb(self, msg):
        """Callback for MAVROS state messages."""
        self.state = msg
        self.connected = msg.connected
        self.armed = msg.armed
        self.mode = msg.mode

    def odom_cb(self, msg):
        """Callback for local position odometry messages."""
        self.current_pose = msg.pose.pose

    def publish_setpoint(self):
        """Publishes the current setpoint to MAVROS."""
        self.setpoint.header.stamp = self.get_clock().now().to_msg()
        self.pose_pub.publish(self.setpoint)

    def _wait_for_service(self, client, service_name):
        self.get_logger().info(f"Waiting for {service_name} service...")
        while not client.wait_for_service(timeout_sec=1.0):
            self.get_logger().warn(f"{service_name} service not ready, waiting...")
        self.get_logger().info(f"{service_name} service ready.")

    def _set_mode_blocking(self, mode: str):
        self._wait_for_service(self.set_mode_client, '/mavros/set_mode')
        req = SetMode.Request()
        req.custom_mode = mode
        self.get_logger().info(f"Attempting to set mode to {mode}...")
        future = self.set_mode_client.call_async(req)
        # Spin the node to allow the service call to complete
        rclpy.spin_until_future_complete(self, future)

        if future.result() and future.result().mode_sent:
            self.get_logger().info(f"Mode set to {mode} successfully via service call.")
        else:
            self.get_logger().error(f"Failed to set mode to {mode} via service call.")
            raise RuntimeError(f"Could not set mode to {mode}") # Crash if critical step fails

    def _arm_vehicle_blocking(self):
        self._wait_for_service(self.arming_client, '/mavros/cmd/arming')
        req = CommandBool.Request()
        req.value = True
        self.get_logger().info("Attempting to arm vehicle...")
        future = self.arming_client.call_async(req)
        # Spin the node to allow the service call to complete
        rclpy.spin_until_future_complete(self, future)

        if future.result() and future.result().success:
            self.get_logger().info("Vehicle armed successfully via service call.")
        else:
            self.get_logger().error("Failed to arm vehicle via service call.")
            raise RuntimeError("Could not arm vehicle") # Crash if critical step fails

    def _initial_setup(self):
        self.get_logger().info("Starting initial setup (blocking calls)...")

        # Wait for MAVROS connection
        self.get_logger().info("Waiting for MAVROS connection and state data...")
        start_time_connect = self.get_clock().now()
        while not self.connected:
            if (self.get_clock().now() - start_time_connect).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().warn("Still waiting for MAVROS connection...")
                start_time_connect = self.get_clock().now() # Reset warn timer
            rclpy.spin_once(self, timeout_sec=0.1) # Keep spinning to receive state updates

        self.get_logger().info("MAVROS connected.")

        # Stream dummy setpoints for 3 seconds (as per SubmarineNavigator)
        self.get_logger().info("Streaming dummy setpoints for 3 seconds...")
        dummy_pose = PoseStamped()
        dummy_pose.header.frame_id = self.setpoint.header.frame_id # Use same frame as main setpoint
        dummy_pose.pose.orientation.w = 1.0
        start = time.time()
        while time.time() - start < 3.0:
            dummy_pose.header.stamp = self.get_clock().now().to_msg()
            self.pose_pub.publish(dummy_pose)
            rclpy.spin_once(self, timeout_sec=0.1) # Spin to process callbacks while publishing
        self.get_logger().info("Dummy setpoint streaming complete.")

        # Set GUIDED mode
        self._set_mode_blocking('GUIDED')
        self.get_logger().info("Waiting for GUIDED mode to be confirmed via state topic...")
        start_time_mode = self.get_clock().now()
        while self.mode != 'GUIDED':
            if (self.get_clock().now() - start_time_mode).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().warn("Still waiting for GUIDED mode confirmation...")
                start_time_mode = self.get_clock().now()
            rclpy.spin_once(self, timeout_sec=0.1)
        self.get_logger().info("GUIDED mode confirmed.")

        # Arm vehicle
        self._arm_vehicle_blocking()
        self.get_logger().info("Waiting for armed state to be confirmed via state topic...")
        start_time_armed = self.get_clock().now()
        while not self.armed:
            if (self.get_clock().now() - start_time_armed).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().warn("Still waiting for armed confirmation...")
                start_time_armed = self.get_clock().now()
            rclpy.spin_once(self, timeout_sec=0.1)
        self.get_logger().info("Vehicle armed confirmed.")

        self.get_logger().info("All initial setup complete. Vehicle is ready.")


    def navigate(self):
        """
        Main navigation control loop. This runs on a timer after initial setup.
        """
        current_time = self.get_clock().now()

        # Phase 0: Re-check connection (in case it drops during navigation)
        if not self.connected:
            if (current_time - self.last_connection_warn_time).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().error("FCU connection lost during navigation!")
                self.last_connection_warn_time = current_time
            self._navigation_started_logged = False # Reset flag if connection lost
            return

        # Check if mode/armed state somehow changed (shouldn't happen in GUIDED)
        if self.mode != 'GUIDED' or not self.armed:
            if (current_time - self.last_mode_armed_warn_time).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().warn(f"Vehicle not in GUIDED mode ({self.mode}) or not armed ({self.armed}). Re-attempting setup is not automatically handled post-init.")
                self.last_mode_armed_warn_time = current_time
            return


        # Log once when navigation truly begins (after all checks pass)
        if not self._navigation_started_logged:
            self.get_logger().info("Vehicle is connected, in GUIDED mode, and armed. Starting waypoint progression.")
            self._navigation_started_logged = True


        # Phase 3: Ensure current_pose is available
        if self.current_pose is None:
            if (current_time - self.last_odom_warn_time).nanoseconds * 1e-9 > self.log_throttle_interval:
                self.get_logger().warn("Current pose not available. Waiting for odometry data.")
                self.last_odom_warn_time = current_time
            return

        # Phase 4: Check if all waypoints are completed
        if self.waypoint_index >= len(self.waypoints):
            self.get_logger().info("All waypoints completed. Holding position at final waypoint.")
            # Publish last waypoint continuously to hold position
            x, y, z = self.waypoints[-1] # Use the last waypoint as hold position
            self.setpoint.pose.position.x = x
            self.setpoint.pose.position.y = y
            self.setpoint.pose.position.z = z
            return

        # Phase 5: Navigate to current waypoint
        x, y, z = self.waypoints[self.waypoint_index]
        self.setpoint.pose.position.x = x
        self.setpoint.pose.position.y = y
        self.setpoint.pose.position.z = z
        # The setpoint is continuously published by self.setpoint_timer

        # Calculate distance to waypoint
        dx = abs(self.current_pose.position.x - x)
        dy = abs(self.current_pose.position.y - y)
        dz = abs(self.current_pose.position.z - z)

        # A small tolerance for reaching the waypoint
        tolerance = 0.3

        # Log navigation progress (manual throttling)
        if (current_time - self.last_navigate_log_time).nanoseconds * 1e-9 > self.log_throttle_interval:
            self.get_logger().info(
                f"Navigating to WPT {self.waypoint_index + 1}: ({x:.2f}, {y:.2f}, {z:.2f}) "
                f"Current: ({self.current_pose.position.x:.2f}, {self.current_pose.position.y:.2f}, {self.current_pose.position.z:.2f}) "
                f"Dist: (dx={dx:.2f}, dy={dy:.2f}, dz={dz:.2f})"
            )
            self.last_navigate_log_time = current_time

        if dx < tolerance and dy < tolerance and dz < tolerance:
            self.get_logger().info(f"Reached waypoint {self.waypoint_index + 1}: ({x:.2f}, {y:.2f}, {z:.2f})")
            self.waypoint_index += 1
            # Reset throttling timers when moving to a new waypoint
            self.last_navigate_log_time = self.get_clock().now()
            if self.waypoint_index < len(self.waypoints):
                next_x, next_y, next_z = self.waypoints[self.waypoint_index]
                self.get_logger().info(f"Moving to next waypoint {self.waypoint_index + 1}: ({next_x:.2f}, {next_y:.2f}, {next_z:.2f})")
            else:
                self.get_logger().info("Last waypoint reached. All waypoints completed.")


def main(args=None):
    rclpy.init(args=args)
    node = WaypointDepthController()
    try:
        rclpy.spin(node) # This will spin and call timers, state callbacks etc.
    except KeyboardInterrupt:
        node.get_logger().info('Node stopped cleanly by Ctrl+C')
    except Exception as e:
        node.get_logger().error(f"Node crashed with unexpected exception: {e}")
        node.get_logger().error(traceback.format_exc()) # Print full traceback
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
