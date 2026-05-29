FROM ros:jazzy

RUN apt-get update && apt-get install -y --no-install-recommends \
    ros-jazzy-ros2-control \
    ros-jazzy-diff-drive-controller \
    ros-jazzy-joint-state-broadcaster \
    ros-jazzy-robot-state-publisher \
    ros-jazzy-rviz2 \
    ros-jazzy-xacro \
    sudo \
    curl \
    ca-certificates \
    # Vulkan loader, tools, and Mesa software fallback
    libvulkan1 \
    libvulkan-dev \
    vulkan-tools \
    mesa-vulkan-drivers \
    # EGL / GLX support
    libglx-mesa0 \
    libegl-mesa0 \
    libgles2 \
    # X11 utilities
    x11-utils \
    && rm -rf /var/lib/apt/lists/*

# Write a helper script that reports Vulkan device status at runtime.
# Run with: docker compose run ros2 check-vulkan
RUN printf '#!/bin/bash\nset -e\necho "=== Vulkan device info ==="\nvulkaninfo --summary 2>&1 | grep -E "(GPU|deviceName|deviceType|driverVersion|apiVersion|^\\s*(=|\\-|GPU))" || vulkaninfo --summary\necho ""\necho "If no NVIDIA device appears above, verify the NVIDIA Container Toolkit is"\necho "installed on the host and the container was started with GPU access."\n' > /usr/local/bin/check-vulkan \
    && chmod +x /usr/local/bin/check-vulkan

# Create a non-root 'ros' user at UID/GID 1000. Ubuntu 24.04 (noble), which the
# ros:jazzy image is based on, ships a default 'ubuntu' user already occupying
# 1000:1000, so remove it first.
ARG USERNAME=ros
ARG USER_UID=1000
ARG USER_GID=1000
RUN userdel -r ubuntu 2>/dev/null || true && \
    groupadd --gid ${USER_GID} ${USERNAME} && \
    useradd --uid ${USER_UID} --gid ${USER_GID} -m -s /bin/bash ${USERNAME} && \
    echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/${USERNAME} && \
    chmod 0440 /etc/sudoers.d/${USERNAME} && \
    mkdir -p /home/${USERNAME}/ws && \
    chown -R ${USER_UID}:${USER_GID} /home/${USERNAME} && \
    echo "source /opt/ros/jazzy/setup.bash" >> /home/${USERNAME}/.bashrc

USER ${USERNAME}
ENV PATH="/home/${USERNAME}/.local/bin:${PATH}"

# Install the Claude Code CLI into the user's home (~/.local/bin + ~/.local/share).
# This provides the `claude` executable for both the terminal and the VS Code
# extension. Mounting ~/.claude (see docker-compose.yml) only supplies the
# credentials/config, not the binary, so both are needed. The binary lives under
# ~/.local, so the ~/.claude mount does not shadow it.
RUN curl -fsSL https://claude.ai/install.sh | bash

WORKDIR /home/${USERNAME}/ws

COPY --chown=${USER_UID}:${USER_GID} . .

SHELL ["/bin/bash", "-c"]

# Build the colcon workspace at image build time (replaces postCreateCommand).
RUN source /opt/ros/jazzy/setup.bash && \
    colcon build --symlink-install --merge-install

ENTRYPOINT ["/bin/bash", "-c", "source /opt/ros/jazzy/setup.bash && \
    if [ -f /home/ros/ws/install/setup.bash ]; then \
        source /home/ros/ws/install/setup.bash; \
    fi && exec \"$@\"", "--"]
CMD ["bash"]
