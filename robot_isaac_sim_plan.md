# Diffdrive + Trailer Robot: URDF & Isaac Sim Configuration Plan

---

## YOUR STEPS (Manual — Cannot Be Automated)

These require host setup or the Isaac Sim UI. Do them in order.

### 1. Install Isaac Sim 5.1 on Fedora host

Download and install the standalone binary. Confirm `$ISAAC_SIM_PATH/isaac-sim.sh` works.

### 2. Enable ROS2 bridge in Isaac Sim UI

Open Isaac Sim → `Window > Extensions` → search `ROS2` → enable `omni.isaac.ros2_bridge`.

### 3. Expand URDF and import into Isaac Sim

```bash
# Run inside the container or on any machine with xacro installed.
# A pre-expanded copy already exists at urdf/expanded.urdf; regenerate it with:
xacro tractor_trailer_description/urdf/robot.urdf.xacro > /tmp/tractor_trailer.urdf
```

Then in Isaac Sim: `File > Import` → select `/tmp/tractor_trailer.urdf`

Import settings:
- Fix base link: **No**
- Self collision: **No**
- Default density: leave empty
- USD output: `tractor_trailer_description/usd/tractor_trailer.usd`

Verify the joint tree in the Stage panel matches the URDF kinematic tree, then save as `tractor_trailer.usd`.

**Articulation Root** — the importer normally applies this automatically. Note two gotchas:
- It is an **API applied *onto* the root link prim**, not a separate prim. It will **not**
  appear as its own row in the Stage tree — don't go looking for an "Articulation" entry.
- The tree/joint view you want is in **Window → Physics → Physics Inspector** (select the
  robot → it draws the full joint tree), *not* the Stage panel.
- **To verify it exists:** select the top robot prim (and/or `base_link`), and in the
  **Property** tab look for an **Articulation Root** section (filter with `articulation`).
- **If it is genuinely missing, add it via the Property panel — NOT right-click:** select the
  **top robot prim** (the single ancestor of all links — tractor + hitch + trailer), then in the
  **Property** tab click **`+ Add` → `Physics → Articulation Root`**. The Stage-tree
  right-click menu does **not** list it in 5.1; only the Property panel `+ Add` does.

**Ground plane** — a fresh stage has no floor; pressing Play makes the robot free-fall
forever. Add one: **Create → Physics → Ground Plane** (creates `/World/GroundPlane`, an
infinite static collider at z=0). If the wheels clip through it, raise the top robot prim's
Transform `translateZ` to ~`0.10–0.15 m`. Always press **Stop** (not pause) before re-playing
so the robot resets to its authored pose.

The URDF defines these sensor mount links you will attach prims to in step 4:
`imu_link`, `lidar_link`, `gps_link` (all fixed to `base_link`).

### 4. Add sensor prims (in Isaac Sim Stage panel)

**There is no "IMU schema" to search for** — that was a mistake in an earlier draft of this
plan. In Isaac Sim 5.1 the IMU is an **Isaac physics sensor prim** created from the `Create`
menu, not a USD schema you pick. `PhysicsScene` is the unrelated global gravity/solver prim;
ignore it here.

After import, attach each sensor as a child prim of the matching mount link — do **not**
re-add sensors via URDF `<sensor>`/`<gazebo>` tags.

**IMU**
1. In the **Stage** panel, select `imu_link`.
2. Menu bar: **Create → Sensors → Imu Sensor**.
3. This adds a prim named `Imu_Sensor` at `…/imu_link/Imu_Sensor`. Leave its Transform
   translate/orient at zero so it coincides with the link frame.
4. In the **Property** tab, defaults are fine to start. Tunable fields (expand *Raw USD
   Properties* if needed): `enabled`, `sensorPeriod`, `linearAccelerationFilterWidth`,
   `angularVelocityFilterWidth`, `orientationFilterWidth`.

**2D Lidar (RTX)**
1. Select `lidar_link` in the Stage panel.
2. Menu bar: **Create → Sensors → RTX Lidar → Rotating** (pick a 2D rotating profile, e.g.
   a single-row config). The prim lands at `…/lidar_link/<RtxLidar>`.
3. Keep Transform at zero relative to `lidar_link`.

**GPS**
- Isaac Sim 5.1 has no built-in NavSat/GPS sensor prim. Leave `gps_link` as a plain frame and
  synthesize the fix in OmniGraph (step 5) from the robot's world pose, **or** skip GPS for the
  initial bring-up. The checklist treats GPS as optional.

### 5. Wire OmniGraph (Isaac Sim 5.1)

Two distinct mechanisms in 5.1 — don't expect everything in one menu:
- **`Tools → Robotics → ROS 2 OmniGraphs`** has helpers for only a few *complex* graphs
  (notably **RTX Lidar**, and camera/TF helpers). **There is no Twist / differential-drive
  helper here** — the drive chain is built by hand.
- The **drive, joint-state, IMU, and odometry** nodes are placed manually in the Action Graph
  editor: `Window → Graph Editors → Action Graph` → **New Action Graph**. All ROS2 nodes are
  listed under **"Isaac Ros2"** in the left node-list panel (or search by name); drag each into
  the canvas.

**Drive** (manual — no helper exists)
- `On Playback Tick`
- `ROS2 Subscribe Twist` — drag from the "Isaac Ros2" list; Property tab → `topicName: /cmd_vel`
- **Break out the velocity arrays:** the Twist node outputs `linearVelocity` and
  `angularVelocity` as 3-vectors, but `Differential Controller` takes two scalars. Use
  `Break 3-Vector` (or `Get Array Element`) to extract `linearVelocity[0]` (forward) and
  `angularVelocity[2]` (yaw rate).
- `Differential Controller`:
  - **Type into the Property tab** (do *not* wire Const nodes): `wheelRadius = 0.065`,
    `wheelDistance = 0.430` (matches
    [config/controllers.yaml](tractor_trailer_description/config/controllers.yaml)). These
    default to `0.0`, which produces no motion — they must be set.
    - *UI gotcha:* if the field is stuck at `0` and won't accept a double-click,
      **Ctrl+click** the field to activate text entry, type the value, press **Enter**.
  - **Wire** `linearVelocity` ← breakout `x`, `angularVelocity` ← breakout `z`.
  - **Wire** `On Playback Tick.deltaSeconds → dt` (avoids a zero-`dt` ramp glitch).
  - Leave all `max*` inputs (`maxLinearSpeed`, `maxAcceleration`, `maxAngularSpeed`, …) at
    their `0.0` default — `0.0` means "no limit," which is correct for bring-up.
- `Articulation Controller` → targets the four wheel joints
  (`front_left_wheel_joint`, `front_right_wheel_joint`, `rear_left_wheel_joint`,
  `rear_right_wheel_joint`)

**Joint state publisher** — also publishes the passive `hitch_joint`
- `Isaac Read Joint State` (root = the robot articulation) → `ROS2 Publish Joint States` →
  `/joint_states`

**Odometry**
- `Differential Base` / odometry node → `ROS2 Publish Odometry` → `/odom`
- `ROS2 Publish Transform Tree` for the `odom → base_link` TF

**Sensor bridges**
- **IMU:** `Isaac Read IMU` — set its `imuPrim` to the `Imu_Sensor` prim from step 4
  (e.g. `/World/tractor_trailer/imu_link/Imu_Sensor`) → `ROS2 Publish IMU` → `/imu/data`
- **Lidar:** use **`Tools → Robotics → ROS 2 OmniGraphs → RTX Lidar`**; in the form set the
  Lidar Prim to your step-4 lidar, `frameId: lidar_link`, type **`laser_scan`** → publishes
  `/scan`. (Equivalent manual chain: RTX lidar → `Isaac Create Render Product` →
  `ROS2 RTX Lidar Helper` with `type=laser_scan`.)
- **GPS (optional):** if enabled, drive a `ROS2 Publish NavSat` node from the robot world
  pose → `/gps/fix`.

### 6. Build the ROS2 workspace (inside container)

> The container build path differs from the host build rules in `CLAUDE.md` (which apply to
> the host `/home/ros/ws`). Inside the container, build under the mounted workspace.

```bash
docker compose run ros2 bash
# inside container:
cd /workspaces/IsaacSimExample
colcon build --symlink-install --packages-select tractor_trailer_description
source install/setup.bash
```

### 7. Launch ROS2 side alongside Isaac Sim

```bash
# Isaac Sim already running on host with the Action Graph playing
docker compose run ros2 bash scripts/ros2_launch.sh
```

Or with the devcontainer open:
```bash
ros2 launch tractor_trailer_description isaac_sim.launch.py
```

### 8. Run the validation checklist

```bash
# URDF parse check (on host or container with check_urdf)
check_urdf /tmp/tractor_trailer.urdf

# Drive test
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.2}}'

# Passive hitch + wheels appear in joint states
ros2 topic echo /joint_states

# Lidar scan in RViz2
ros2 run rviz2 rviz2
```

Full checklist:
- [ ] URDF parses cleanly: `check_urdf /tmp/tractor_trailer.urdf`
- [ ] RViz2 shows correct kinematic tree with no broken TF frames
- [ ] `hitch_joint` appears in `/joint_states` and moves when the trailer is pushed
- [ ] Diffdrive responds to `ros2 topic pub /cmd_vel`
- [ ] Lidar scan visible in RViz2 on `/scan` from Isaac Sim via the ROS2 bridge
- [ ] IMU data publishing on `/imu/data`
- [ ] Odometry TF chain: `odom → base_link` publishing correctly
- [ ] GPS publishing on `/gps/fix` (optional — only if the NavSat graph was added)

---

## Overview

Build a ROS2-compatible URDF/xacro robot description for a Jackal-scale differential drive robot
with passive trailer, then import and configure it in Isaac Sim with full sensor setup.

---

## Assumptions

| Parameter | Value |
|---|---|
| Robot chassis (L×W×H) | 508 × 430 × 250 mm |
| Wheelbase (front-rear) | 370 mm |
| Track width | 430 mm |
| Wheel radius / width | 65 mm / 50 mm |
| Ground clearance | 65 mm |
| Robot mass | 17 kg |
| Trailer chassis (L×W×H) | 500 × 430 × 200 mm |
| Trailer mass (unloaded) | 10 kg |
| Hitch point offset (rear of robot) | 80 mm behind rear axle, centerline, 65 mm above ground |
| Trailer axle position | 300 mm forward of trailer rear end |
| Hitch joint type | Revolute, yaw (Z) only, ±60°, passive (no transmission) |

---

## Files Created (Automated — Done)

```
.devcontainer/
├── devcontainer.json          ✓
└── Dockerfile                 ✓
docker-compose.yml             ✓
scripts/
└── ros2_launch.sh             ✓
tractor_trailer_description/
├── urdf/
│   ├── robot.urdf.xacro       ✓  top-level assembly
│   ├── base.urdf.xacro        ✓  chassis + wheels + ros2_control
│   ├── trailer.urdf.xacro     ✓  trailer body + hitch joint
│   ├── sensors.urdf.xacro     ✓  IMU / lidar / GPS macros
│   └── expanded.urdf          ✓  pre-expanded URDF (xacro output)
├── config/
│   ├── sensors.yaml           ✓
│   ├── joint_limits.yaml      ✓
│   └── controllers.yaml       ✓
├── launch/
│   ├── view_robot.launch.py   ✓  RViz2 visualisation
│   └── isaac_sim.launch.py    ✓  ROS2 side for Isaac Sim
├── usd/
│   └── tractor_trailer.usd    ✓  (Isaac Sim writes the imported USD here)
├── package.xml                ✓
└── CMakeLists.txt             ✓
```

---

## Stack Architecture

| Component | Where it runs |
|---|---|
| Isaac Sim 5.1 | Native on Fedora 44 host (standalone binary install) |
| ROS2 Jazzy | Docker container (`ros:jazzy`) |
| ROS2 bridge | Isaac Sim's bundled bridge (not from the container) |
| GPU | Host only — container needs no GPU passthrough |

Communication: `--network host` on `localhost`.

---

## Key Differences from Gazebo

| Concern | Gazebo | Isaac Sim |
|---|---|---|
| Robot description | URDF/xacro with `<gazebo>` plugin tags | URDF imported to USD; no plugin tags |
| Sensors | `<sensor>` + `<plugin>` in URDF/SDF | USD prims attached post-import |
| Drive controller | `libgazebo_ros_diff_drive.so` plugin | OmniGraph `Differential Controller` node |
| ROS2 bridge | `ros_gz_bridge` | Isaac ROS2 OmniGraph nodes |
| Ground truth odom | Gazebo odom plugin | OmniGraph `Differential Base` node |
| Passive joint state | Published via `joint_state_publisher` | Published via OmniGraph `Joint State` node |

---

## Phase 5: Extensions / Future Work

- Add 3D lidar variant (swap 2D lidar prim for RTX 3D lidar)
- Add camera (RGB or depth) as additional USD prim + OmniGraph bridge
- Add trailer payload mass parameter to xacro
- Add Isaac Lab `ArticulationCfg` Python config for RL/training workflows
- Add nav2 configuration (costmap, planner) for autonomous navigation testing
- Physics material tuning: wheel-ground friction coefficients
