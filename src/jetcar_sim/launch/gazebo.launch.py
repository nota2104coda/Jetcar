import os
from launch.substitutions import Command
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, RegisterEventHandler, SetEnvironmentVariable, TimerAction
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
    pkg_jetcar_sim = get_package_share_directory('jetcar_sim')
    pkg_description = get_package_share_directory('jetcar_description')

    xacro_path = os.path.join(pkg_description, 'urdf', 'jetcar.urdf.xacro')
    robot_description_content = Command(['xacro ', xacro_path, ' sim_mode:=true'])

    world_path = os.path.join(pkg_jetcar_sim, 'worlds', 'room_with_obstacles.sdf')

    # headless:=true runs the Gazebo server only (no GUI window), with offscreen rendering so the
    # camera sensors still work. Use it on a Jetson without a display (e.g. over SSH).
    # Defaults to true when there is no DISPLAY, because the GUI's Qt aborts without one and
    # takes the whole simulation down with it.
    headless = LaunchConfiguration('headless')
    declare_headless = DeclareLaunchArgument(
        'headless', default_value='false' if os.environ.get('DISPLAY') else 'true',
        description='true: Gazebo server only, no GUI (default: true when DISPLAY is unset)')

    # 1. Gazebo Harmonic
    gz_sim_launch = os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gz_sim_launch),
        launch_arguments={'gz_args': ['-r ', world_path]}.items(),
        condition=UnlessCondition(headless),
    )
    gz_sim_headless = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gz_sim_launch),
        launch_arguments={'gz_args': ['-r -s --headless-rendering ', world_path]}.items(),
        condition=IfCondition(headless),
    )

    # 2. Robot State Publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_content,
            'use_sim_time': True
        }]
    )

    # 3. Spawn Robot (Delayed to ensure robot_description and Gazebo are ready)
    spawn_entity_node = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description', '-name', 'jetcar', '-z', '0.1'],
        output='screen'
    )
    # actually should be depdendet on brngup completion of robot_state_publisher
    # for now, just using a timer
    spawn_entity = TimerAction(
        period = 5.0,
        actions = [spawn_entity_node]
    )

    # 4. Standard Bridge (Lidar, IMU, Odom, Clock, Teleop)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/model/jetcar/sensor/ld06_lidar/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/model/jetcar/sensor/imu_sensor/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/model/jetcar/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            # '/model/jetcar/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
            '/model/jetcar/sensor/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            '/model/jetcar/sensor/camera_infra1/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            '/model/jetcar/sensor/camera_infra2/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            '/model/jetcar/sensor/front_sonar/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/model/jetcar/sensor/rear_sonar/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan'
        ],
        remappings=[
            ('/model/jetcar/sensor/ld06_lidar/scan', '/scan'),
            ('/model/jetcar/sensor/imu_sensor/imu', '/gz/imu'),
            ('/model/jetcar/odometry', '/gz/odom'),
            # ('/model/jetcar/tf', '/tf'),
            ('/model/jetcar/sensor/camera/camera_info', '/camera/camera/color/camera_info'),
            ('/model/jetcar/sensor/camera/camera_info', '/camera/camera/depth/camera_info'),
            ('/model/jetcar/sensor/camera_infra1/camera_info', '/camera/camera/infra1/camera_info'),
            ('/model/jetcar/sensor/camera_infra2/camera_info', '/camera/camera/infra2/camera_info'),
            ('/model/jetcar/sensor/front_sonar/scan', '/gz/range/front_scan'),
            ('/model/jetcar/sensor/rear_sonar/scan', '/gz/range/rear_scan')
        ],
        parameters=[{'use_sim_time': True}],
        output='screen'
    )
    
    # 5. Camera Image Bridge
    camera_bridge = Node(
        package='ros_gz_image',
        executable='image_bridge',
        arguments=[
            '/model/jetcar/sensor/camera/image', 
            '/model/jetcar/sensor/camera/depth_image',
            '/model/jetcar/sensor/camera_infra1/image',
            '/model/jetcar/sensor/camera_infra2/image'
        ],
        remappings=[
            ('/model/jetcar/sensor/camera/image', '/camera/camera/color/image_raw'),
            ('/model/jetcar/sensor/camera/depth_image', '/camera/camera/depth/image_rect_raw'),
            ('/model/jetcar/sensor/camera_infra1/image', '/camera/camera/infra1/image_rect_raw'),
            ('/model/jetcar/sensor/camera_infra2/image', '/camera/camera/infra2/image_rect_raw')
        ],
        parameters=[{'use_sim_time': True}],
        output='screen'
    )
    # 6. Simulation MCU Node (Sim-specific version)
    sim_mcu_node = Node(
        package='jetcar_sim',
        executable='sim_mcu_node',
        output='screen',
        parameters=[{
            'use_sim_time': True,
            'stop_button_state': False
        }]
    )
    # 7. Controller Spawners
    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_state_broadcaster"],
        parameters=[{'use_sim_time': True}]
    )

    effort_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["effort_controller"],
        parameters=[{'use_sim_time': True}]
    )

    spawn_controllers = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=spawn_entity_node,
            on_exit=[joint_state_broadcaster_spawner, effort_controller_spawner]
        )
    )

    # Gazebo, the spawner and the ROS bridges always run on this machine, so keep Gazebo's own
    # messaging on localhost. Over Wi-Fi its discovery can fail, and then the spawner times out
    # waiting for the world. ROS traffic between PC and Jetson goes through Zenoh, not this.
    gz_ip = SetEnvironmentVariable('GZ_IP', '127.0.0.1')

    return LaunchDescription([
        gz_ip,
        declare_headless,
        gz_sim,
        gz_sim_headless,
        robot_state_publisher,
        spawn_entity,
        bridge,
        camera_bridge,
        sim_mcu_node,
        spawn_controllers
    ])
