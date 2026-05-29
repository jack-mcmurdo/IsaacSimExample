#!/usr/bin/env bash
# Build the workspace WITHOUT polluting /home/ros/ws.
# Build/install/log artifacts go under /home/ros, never the project dir.
set -e

source /opt/ros/jazzy/setup.bash

colcon build \
    --symlink-install \
    --merge-install \
    --base-paths /home/ros/ws \
    --build-base /home/ros/build \
    --install-base /home/ros/install \
    "$@"

echo "Done. Source with: source /home/ros/install/setup.bash"
