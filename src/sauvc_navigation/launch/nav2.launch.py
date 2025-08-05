from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import os
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    nav2_bringup_dir = get_package_share_directory('nav2_bringup')
    config_dir = get_package_share_directory('sauvc_navigation')
    params_file = os.path.join(config_dir, 'config', 'nav2_params.yaml')
    map_file = os.path.join(config_dir, 'config', 'empty_map.yaml')  # <- Use your dummy map

    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(nav2_bringup_dir, 'launch', 'bringup_launch.py')),
            launch_arguments={
                'params_file': params_file,
                'use_sim_time': 'true',
                'map': map_file,  # <- Supply the map argument
            }.items()
        )
    ])

