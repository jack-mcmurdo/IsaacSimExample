# Workspace guidance

## Building (colcon)

- **NEVER run `colcon` inside the project's working directory** (`/home/ros/ws`). It creates `build/`, `install/`, and `log/` that pollute the workspace setup.
- Always build with `colcon build --symlink-install --merge-install`, with artifacts kept out of `/home/ros/ws`.
- **Use the build script** [scripts/build.sh](scripts/build.sh) — it sets the correct base/build/install paths. Pass any extra colcon args through (e.g. `--packages-select <pkg>`).

```bash
/home/ros/ws/scripts/build.sh --packages-select tractor_trailer_description
source /home/ros/install/setup.bash
```
