import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node


def generate_launch_description():
    pkg = get_package_share_directory('tractor_trailer_description')
    xacro_file = os.path.join(pkg, 'urdf', 'robot.urdf.xacro')
    controllers_yaml = os.path.join(pkg, 'config', 'controllers.yaml')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')

    robot_description = Command(['xacro ', xacro_file])

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{
                'robot_description': robot_description,
                'use_sim_time': use_sim_time,
            }],
        ),

        Node(
            package='controller_manager',
            executable='ros2_control_node',
            name='controller_manager',
            output='screen',
            parameters=[
                {'robot_description': robot_description},
                controllers_yaml,
                {'use_sim_time': use_sim_time},
            ],
        ),

        Node(
            package='controller_manager',
            executable='spawner',
            name='joint_state_broadcaster_spawner',
            arguments=['joint_state_broadcaster'],
            output='screen',
        ),

        Node(
            package='controller_manager',
            executable='spawner',
            name='diff_drive_controller_spawner',
            arguments=['diff_drive_controller'],
            output='screen',
        ),
    ])
