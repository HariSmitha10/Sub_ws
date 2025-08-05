from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os

def generate_launch_description():
    config_path = os.path.join(
        get_package_share_directory('heidi'),
        'config',
        'mapper_params_online_sync.yaml'
    )

    return LaunchDescription([
        # Fake LaserScan Publisher
        Node(
            package='heidi',
            executable='fake_laser_publisher',
            name='fake_laser_publisher',
            output='screen'
        ),

        # Static TF publisher for map -> odom -> base_link -> base_scan
        Node(
            package='heidi',
            executable='static_tf_publisher',
            name='static_tf_publisher',
            output='screen'
        ),
        
        #Node(
    	#    package='heidi',
        #    executable='fake_odom_publisher',
        #    name='fake_odom_publisher',
        #    output='screen'
        #),
        
        Node(
            package='heidi',
            executable='bl_to_bscan_tf_publisher',
            name='bl_to_bscan_tf_publisher',
            output='screen',
        ),
        
        Node(
            package='heidi',
            executable='cmd_vel_to_odom',
            name='cmd_vel_to_odom',
            output='screen',
        ),

        # SLAM Toolbox
        Node(
            package='slam_toolbox',
            executable='sync_slam_toolbox_node',
            name='slam_toolbox',
            output='screen',
            parameters=[config_path]
        )
    ])

