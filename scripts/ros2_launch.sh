#!/usr/bin/env bash
set -e

source /opt/ros/jazzy/setup.bash
if [ -f /workspaces/IsaacSimExample/install/setup.bash ]; then
    source /workspaces/IsaacSimExample/install/setup.bash
fi

exec ros2 launch robot_description isaac_sim.launch.py "$@"
