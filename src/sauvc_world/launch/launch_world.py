from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess
import os

def generate_launch_description():
    world_path = os.path.join(
        os.getenv('HOME'), 'sub_ws', 'src', 'sauvc_world', 'worlds', 'sauvc_pool.world'
    )
    print(f"Launching world: {world_path}")  # 👈 Add this line

    return LaunchDescription([
        ExecuteProcess(
            cmd=[
                'gazebo', '--verbose', '-s', 'libgazebo_ros_factory.so', world_path
            ],
            output='screen'
        )
    ])

