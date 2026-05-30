#!/usr/bin/env python3
"""
sync_link_xforms.py

Bake a PhysX articulation's joint frames into its link Xforms, so the
viewport (pre-Play) shows the SAME pose that PhysX will resolve at Play.

Why this exists
---------------
A URDF import lays links out FLAT (all rigid bodies are siblings, because
PhysX forbids nesting one rigid body under another). The kinematic chain
lives only in the joints. That means a joint stores the offset twice over:

    physics:localPos0 / localRot0   frame expressed in body0's space
    physics:localPos1 / localRot1   frame expressed in body1's space

At zero joint angle those two frames are physically the SAME frame. PhysX
uses them to place links at Play. But the viewport before Play just renders
each link's Xform, which is authored independently and does NOT have to
agree with the joint frames. Hence "nothing moves until I hit Play".

This script treats the JOINT FRAMES as the source of truth (edit those in
the .usda by hand), then recomputes every non-root link's Xform to match.

The math (USD uses row vectors: p' = p * M)
-------------------------------------------
For a joint, let T_s = rot(localRot_s) then translate(localPos_s), the
transform from the joint-frame coords into body_s coords (s = 0 or 1).
The joint frame's pose in the common parent space M_jf satisfies:

    M_jf = T0 * M_body0 = T1 * M_body1          (at zero joint angle)

Knowing the parent link's pose M_parent, the child link's pose is:

    M_child = inv(T_childSlot) * T_parentSlot * M_parent

We never look at joint TYPE: at zero angle, revolute/fixed/prismatic all
just impose frame coincidence, which is exactly the rest pose you want
baked into the viewport.

Assumptions
-----------
* Flat layout: every link (prim with PhysicsRigidBodyAPI) shares the same
  USD parent prim. The script asserts this and refuses if violated, because
  then "local transform == pose in common space" no longer holds.
* The root link keeps its current Xform; everything else is derived from it.

Usage
-----
    pip install usd-core           # if you don't already have pxr
    python3 sync_link_xforms.py input.usda -o output.usda
    python3 sync_link_xforms.py robot.usd            # writes robot.synced.usd
    python3 sync_link_xforms.py robot.usda --in-place
    python3 sync_link_xforms.py robot.usda --root /World/tractor_trailer/base_footprint

Works on .usd and .usda identically (USD opens both); no usdcat needed.
"""

import argparse
import os
import sys

try:
    from pxr import Usd, UsdGeom, UsdPhysics, Gf, Sdf
except ImportError:
    sys.exit("Could not import pxr. Install with:  pip install usd-core\n"
             "(or run with Isaac Sim's bundled python: ./python.sh sync_link_xforms.py ...)")


def slot_matrix(pos, rot):
    """Build T = rotate(rot) then translate(pos) as a USD row-vector Matrix4d.

    pos: Gf.Vec3f/Vec3d or None      rot: Gf.Quatf/Quatd or None
    """
    m = Gf.Matrix4d(1.0)
    if rot is not None:
        m.SetRotateOnly(Gf.Quatd(rot))      # upper-left 3x3
    if pos is not None:
        m.SetTranslateOnly(Gf.Vec3d(pos))   # bottom row
    return m


def get_joint_slot(joint, idx):
    """Return (body_path_or_None, T_matrix) for slot idx (0 or 1)."""
    if idx == 0:
        rel, pos_attr, rot_attr = (joint.GetBody0Rel(),
                                   joint.GetLocalPos0Attr(),
                                   joint.GetLocalRot0Attr())
    else:
        rel, pos_attr, rot_attr = (joint.GetBody1Rel(),
                                   joint.GetLocalPos1Attr(),
                                   joint.GetLocalRot1Attr())
    targets = rel.GetTargets() if rel else []
    body = targets[0] if targets else None
    pos = pos_attr.Get() if pos_attr else None
    rot = rot_attr.Get() if rot_attr else None
    return body, slot_matrix(pos, rot)


def collect(stage):
    """Return (links set of Sdf.Path, joints list of (prim, b0, T0, b1, T1))."""
    links = set()
    for prim in stage.Traverse():
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            links.add(prim.GetPath())

    joints = []
    for prim in stage.Traverse():
        if prim.IsA(UsdPhysics.Joint):
            j = UsdPhysics.Joint(prim)
            b0, T0 = get_joint_slot(j, 0)
            b1, T1 = get_joint_slot(j, 1)
            # Only keep joints whose both ends are rigid-body links.
            if b0 in links and b1 in links:
                joints.append((prim.GetPath(), b0, T0, b1, T1))
    return links, joints


def find_root(stage, links, joints, explicit):
    if explicit:
        p = Sdf.Path(explicit)
        if p not in links:
            sys.exit(f"--root {explicit} is not a rigid-body link.")
        return p
    # Prefer the link carrying the articulation root API.
    for prim in stage.Traverse():
        if (prim.HasAPI(UsdPhysics.ArticulationRootAPI)
                and prim.GetPath() in links):
            return prim.GetPath()
    # Fall back: the link that is never a child (never appears as body1).
    children = {b1 for (_, _, _, b1, _) in joints}
    candidates = [l for l in links if l not in children]
    if len(candidates) == 1:
        return candidates[0]
    sys.exit("Could not auto-detect the root link. Pass --root <prim path>.\n"
             f"Candidates not used as a child: {[str(c) for c in candidates]}")


def local_transform(stage, path):
    """Current local-to-parent transform of a link (Matrix4d)."""
    xf = UsdGeom.Xformable(stage.GetPrimAtPath(path))
    return xf.GetLocalTransformation()  # ignores time; default values


def set_local_transform(stage, path, mat):
    """Collapse the link's xformOps into one matrix op = mat.

    Authored on the stage's current (root) edit target: a single
    `xformOp:transform` plus `xformOpOrder = ["xformOp:transform"]`. This
    overrides any translate/orient/scale ops coming from a referenced
    sublayer (e.g. a URDF import's expanded.usd) and resolves correctly.
    """
    xf = UsdGeom.Xformable(stage.GetPrimAtPath(path))
    xf.ClearXformOpOrder()
    xf.AddTransformOp().Set(mat)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="input .usd or .usda")
    ap.add_argument("-o", "--output", help="output path (default: <name>.synced.<ext>)")
    ap.add_argument("--in-place", action="store_true", help="overwrite the input file")
    ap.add_argument("--root", help="explicit root-link prim path")
    ap.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    args = ap.parse_args()

    stage = Usd.Stage.Open(args.input)
    if not stage:
        sys.exit(f"Could not open {args.input}")

    links, joints = collect(stage)
    if not links:
        sys.exit("No PhysicsRigidBodyAPI links found.")
    if not joints:
        sys.exit("No joints connecting two links found.")

    # Enforce the flat-layout assumption.
    parents = {stage.GetPrimAtPath(l).GetParent().GetPath() for l in links}
    if len(parents) != 1:
        sys.exit("Links do not share a single parent prim (not a flat layout); "
                 "this script's local==common-space shortcut would be wrong.\n"
                 f"Parents seen: {[str(p) for p in parents]}")

    root = find_root(stage, links, joints, args.root)
    print(f"Root link: {root}")

    # Undirected adjacency: link -> list of (neighbor, joint_record)
    adj = {l: [] for l in links}
    for rec in joints:
        _, b0, _, b1, _ = rec
        adj[b0].append((b1, rec))
        adj[b1].append((b0, rec))

    # BFS from root, computing each child's local transform from its parent's.
    world = {root: local_transform(stage, root)}   # keep root as-is
    order = []
    queue = [root]
    seen = {root}
    while queue:
        parent = queue.pop(0)
        for child, rec in adj[parent]:
            if child in seen:
                continue
            jpath, b0, T0, b1, T1 = rec
            # Identify which slot is the parent and which is the child.
            if parent == b0:
                Tp, Tc = T0, T1
            else:
                Tp, Tc = T1, T0
            # M_child = inv(Tc) * Tp * M_parent   (row-vector convention)
            M_child = Tc.GetInverse() * Tp * world[parent]
            world[child] = M_child
            order.append((child, jpath))
            seen.add(child)
            queue.append(child)

    unreached = links - seen
    if unreached:
        print("WARNING: links not connected to root (left untouched): "
              + ", ".join(str(u) for u in unreached))

    for path, jpath in order:
        print(f"  set {path}  (via {jpath.name})")
        if not args.dry_run:
            set_local_transform(stage, path, world[path])

    if args.dry_run:
        print("dry-run: no file written.")
        return

    if args.in_place:
        out = args.input
    elif args.output:
        out = args.output
    else:
        base, ext = os.path.splitext(args.input)
        out = f"{base}.synced{ext}"

    if out == args.input:
        stage.GetRootLayer().Save()
    else:
        stage.GetRootLayer().Export(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
