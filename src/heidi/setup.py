from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'heidi'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    package_dir={'': '.'},
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    extras_require={
        'test': ['pytest'],
    },
    zip_safe=True,
    maintainer='hs',
    maintainer_email='harismitha.shankar2004@gmail.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    entry_points={
        'console_scripts': [
            'simple_node = heidi.simple_node:main',
            'waypoint_depth_control = heidi.waypoint_depth_control:main',
            'fake_laser_publisher = heidi.fake_laser_publisher:main',
            'static_tf_publisher = heidi.tf_static_publisher:main',
            'fake_odom_publisher = heidi.fake_odom_publisher:main',
            'bl_to_bscan_tf_publisher = heidi.bl_to_bscan_tf_publisher:main',
            'cmd_vel_to_odom = heidi.cmd_vel_to_odom:main',
        ],
    },
)

