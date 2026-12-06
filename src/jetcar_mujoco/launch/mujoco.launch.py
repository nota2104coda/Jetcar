"""MuJoCo simulation of the Jetcar (specs/mujoco-sim/design.md, component 6). Replaces gazebo.launch.py.

Builds the MuJoCo model from the URDF and the SDF world, then starts mujoco_sim_node, plus
robot_state_publisher and sim_mcu_node as gazebo.launch.py does. Run sim_robot.launch.py on top, as today.

  ros2 launch jetcar_mujoco mujoco.launch.py [headless:=true] [enable_infra1:=false] [world:=<file.sdf>]
"""
import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, ExecuteProcess, LogInfo, OpaqueFunction,
                            RegisterEventHandler)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node

VENV = os.environ.get('JETCAR_MUJOCO_VENV', os.path.expanduser('~/.venvs/jetcar-mujoco'))


def _bool(context, name):
    return LaunchConfiguration(name).perform(context).lower() in ('true', '1', 'yes')


def _sim(context):
    python = os.path.join(VENV, 'bin', 'python')
    if not os.path.exists(python):
        raise RuntimeError(f'MuJoCo venv not found at {VENV}. Run scripts/setup-mujoco-venv.sh '
                           '(or set JETCAR_MUJOCO_VENV to the venv path).')

    world = LaunchConfiguration('world').perform(context)
    if not os.path.isabs(world):
        world = os.path.join(get_package_share_directory('jetcar_sim'), 'worlds', world)
    if not os.path.exists(world):
        raise RuntimeError(f'world file not found: {world}')

    model_dir = tempfile.mkdtemp(prefix='jetcar_mujoco_model_')
    builder = ExecuteProcess(
        cmd=[python, '-m', 'jetcar_mujoco.build_model', '--out', model_dir, '--world', world],
        name='build_model', output='screen')

    sim_node = Node(
        package='jetcar_mujoco',
        executable='mujoco_sim_node',
        name='mujoco_sim_node',
        output='screen',
        parameters=[
            os.path.join(get_package_share_directory('jetcar_mujoco'), 'config', 'mujoco_sim.yaml'),
            {
                'model_dir': model_dir,
                'headless': _bool(context, 'headless'),
                'enable_depth': _bool(context, 'enable_depth'),
                'enable_infra1': _bool(context, 'enable_infra1'),
                'enable_infra2': _bool(context, 'enable_infra2'),
            },
        ])

    def after_build(event, _context):
        if event.returncode == 0:
            return [sim_node]
        return [LogInfo(msg=f'build_model failed (exit code {event.returncode}); stopping the launch.'),
                EmitEvent(event=Shutdown(reason='build_model failed'))]

    return [builder, RegisterEventHandler(OnProcessExit(target_action=builder, on_exit=after_build))]


def generate_launch_description():
    xacro_path = os.path.join(get_package_share_directory('jetcar_description'), 'urdf', 'jetcar.urdf.xacro')

    # Same as gazebo.launch.py
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': Command(['xacro ', xacro_path, ' sim_mode:=true']),
            'use_sim_time': True,
        }])
    sim_mcu_node = Node(
        package='jetcar_sim',
        executable='sim_mcu_node',
        output='screen',
        parameters=[{'use_sim_time': True, 'stop_button_state': False}])

    return LaunchDescription([
        DeclareLaunchArgument(
            'headless', default_value='false' if os.environ.get('DISPLAY') else 'true',
            description='true: no viewer window (default: true when DISPLAY is unset)'),
        DeclareLaunchArgument('enable_depth', default_value='true'),
        DeclareLaunchArgument('enable_infra1', default_value='true',
                              description='infra cameras are on by default, for Isaac ROS Visual SLAM'),
        DeclareLaunchArgument('enable_infra2', default_value='true'),
        DeclareLaunchArgument(
            'world', default_value='room_with_obstacles.sdf',
            description='SDF world: a file name in jetcar_sim/worlds, or an absolute path'),
        OpaqueFunction(function=_sim),
        robot_state_publisher,
        sim_mcu_node,
    ])
