from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='heidi',
            executable='fake_odom_publisher',
            name='fake_odom_publisher',
            output='screen',
        ),
        Node(
            package='heidi',
            executable='fake_laser_publisher',
            name='fake_laser_publisher',
            output='screen',
        ),
        Node(
            package='heidi',
            executable='static_tf_publisher',
            name='static_tf_publisher',
            output='screen',
        )
    ])

