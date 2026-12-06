#!/usr/bin/env python3
"""Task 5.2: record a running simulator's ROS interface, to compare Gazebo with MuJoCo.

Run with one simulator up (gazebo.launch.py or mujoco.launch.py, nothing else), then:
  check_parity.py record OUT.json      # topics, types, frame IDs, odometry at spawn and while driving
  check_parity.py compare A.json B.json
Driving goes through sim_mcu_node (/cmd_vel_manual), so both simulators get the same efforts.
Not run by colcon test: it needs a simulator running.
"""
import json
import math
import subprocess
import sys
import time

TOOLS = ('/parameter_events', '/rosout', '/cmd_vel_manual', '/cmd_vel_nav', '/stop_button', '/auto_mode_button',
         '/effort_controller/commands')


def record(out):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from rosidl_runtime_py.utilities import get_message
    from geometry_msgs.msg import Twist
    from std_msgs.msg import Bool
    from nav_msgs.msg import Odometry

    lines = subprocess.run(['ros2', 'topic', 'list', '-t'], capture_output=True, text=True).stdout.split('\n')
    topics = {}
    for ln in lines:
        if ln.strip():
            name, ty = ln.split(' [')
            topics[name] = ty.rstrip(']')
    rclpy.init()
    n = Node('check_parity')
    info = {t: {'type': ty, 'frame': None, 'count': 0} for t, ty in topics.items()}

    def cb(t):
        def f(m):
            i = info[t]
            i['count'] += 1
            h = getattr(m, 'header', None)
            if h is not None and i['frame'] is None:
                i['frame'] = h.frame_id
                if hasattr(m, 'child_frame_id'):
                    i['child_frame'] = m.child_frame_id
                if hasattr(m, 'encoding'):
                    i['encoding'] = '%s %dx%d' % (m.encoding, m.width, m.height)
        return f
    for t, ty in topics.items():
        if t not in TOOLS:
            n.create_subscription(get_message(ty), t, cb(t), qos_profile_sensor_data)
    odom = []
    n.create_subscription(Odometry, '/gz/odom', lambda m: odom.append(m), 10)

    def spin(sec, twist=None):
        end = time.monotonic() + sec
        nxt = 0
        while time.monotonic() < end:
            if time.monotonic() >= nxt:
                stop.publish(Bool(data=False))
                auto.publish(Bool(data=False))
                if twist is not None:
                    cmd.publish(twist)
                nxt = time.monotonic() + 0.05
            rclpy.spin_once(n, timeout_sec=0.005)
    cmd = n.create_publisher(Twist, '/cmd_vel_manual', 10)
    stop = n.create_publisher(Bool, '/stop_button', 10)
    auto = n.create_publisher(Bool, '/auto_mode_button', 10)

    def od(m):
        p, q, tw = m.pose.pose.position, m.pose.pose.orientation, m.twist.twist
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        return {'x': round(p.x, 3), 'y': round(p.y, 3), 'z': round(p.z, 3), 'yaw_deg': round(math.degrees(yaw), 1),
                'vx': round(tw.linear.x, 3), 'vy': round(tw.linear.y, 3), 'wz': round(tw.angular.z, 3)}
    spin(8.0)
    res = {'topics': info, 'odom_spawn': od(odom[-1])}
    turn = Twist()
    turn.angular.z = 0.5
    spin(4.0, turn)
    res['odom_after_turn'] = od(odom[-1])
    fwd = Twist()
    fwd.linear.x = 0.3
    spin(3.0, fwd)
    res['odom_driving_fwd'] = od(odom[-1])
    spin(1.5)
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != 'topics'}, indent=1))


def compare(a_path, b_path):
    a, b = json.load(open(a_path)), json.load(open(b_path))
    ta, tb = a['topics'], b['topics']
    print('%-45s %-45s %s' % ('topic', a_path, b_path))
    for t in sorted(set(ta) | set(tb)):
        if t in TOOLS:
            continue
        def desc(i):
            if i is None:
                return '(absent)'
            s = i['type'].split('/')[-1]
            if i.get('frame') is not None:
                s += ' ' + i['frame'] + ('->' + i['child_frame'] if i.get('child_frame') else '')
            if i.get('encoding'):
                s += ' ' + i['encoding']
            if not i['count']:
                s += ' (no msgs)'
            return s
        da, db = desc(ta.get(t)), desc(tb.get(t))
        print('%s %-43s %-45s %s' % (' ' if da == db else '*', t, da, db))
    for k in ('odom_spawn', 'odom_after_turn', 'odom_driving_fwd'):
        print('%-17s %s\n%-17s %s' % (k, a[k], '', b[k]))


if __name__ == '__main__':
    if sys.argv[1] == 'record':
        record(sys.argv[2])
    else:
        compare(sys.argv[2], sys.argv[3])
