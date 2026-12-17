#!/usr/bin/env python3
"""
Rig, rescale (~1.98 m), relax rest pose, and bake 7 looping humanoid animations
(Idle, Walk, Run, Jump, Sit, Climb, LobbyPose) for godot_project/assets/characters/hero_sakura_player.glb.

Run via Blender:
  blender -b --python tools/rig_hero_sakura.py -- \
    --input /tmp/hero_sakura_base.glb \
    --output godot_project/assets/characters/hero_sakura_player.glb \
    --render-previews
"""

import argparse
import math
import os
import sys
from collections import defaultdict

import bmesh
import bpy
import mathutils
from mathutils import Vector, Euler


TARGET_HEIGHT = 1.98
BASE_Y_CENTER_OFFSET = -0.120  # centers body core (feet/hips/spine/head) at Y=0 in Blender


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="/tmp/hero_sakura_base.glb")
    p.add_argument("--output", default="godot_project/assets/characters/hero_sakura_player.glb")
    p.add_argument("--render-previews", action="store_true")
    return p.parse_args(argv)


def deg(d: float) -> float:
    return math.radians(d)


def import_base_mesh(filepath: str) -> tuple[bpy.types.Object, float]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=filepath)
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh found in {filepath}")
    mesh_obj = mesh_objs[0]
    mesh_obj.name = "Hero_Sakura"
    mesh_obj.data.name = "Hero_Sakura_Mesh"

    # Unparent if already rigged and clear transforms
    if mesh_obj.parent is not None:
        mw = mesh_obj.matrix_world.copy()
        mesh_obj.parent = None
        mesh_obj.matrix_world = mw
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    zs = [v.co.z for v in mesh_obj.data.vertices]
    cur_h = max(zs) - min(zs)
    min_z = min(zs)
    scale_factor = TARGET_HEIGHT / cur_h if cur_h > 0.1 else 1.0

    for v in mesh_obj.data.vertices:
        v.co.x *= scale_factor
        v.co.y = (v.co.y + BASE_Y_CENTER_OFFSET) * scale_factor
        v.co.z = (v.co.z - min_z) * scale_factor
    mesh_obj.data.update()

    # Delete any non-mesh objects from import
    for o in list(bpy.data.objects):
        if o != mesh_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    return mesh_obj, scale_factor


def build_armature(scale_factor: float) -> bpy.types.Object:
    """Create a 19-bone humanoid armature aligned inside the scaled A-pose mesh."""
    arm_data = bpy.data.armatures.new("HeroArmature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def pt(x: float, y: float, z: float) -> Vector:
        return Vector((x * scale_factor, (y + BASE_Y_CENTER_OFFSET) * scale_factor, z * scale_factor))

    def add_bone(name: str, head: Vector, tail: Vector, parent: str | None = None,
                 connect: bool = False, roll_dir: tuple[float, float, float] = (0.0, 1.0, 0.0)):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        b.use_deform = True
        if parent is not None:
            b.parent = eb[parent]
            b.use_connect = connect
        b.align_roll(Vector(roll_dir))
        return b

    # Spine chain (upward +Z; roll aligned to -Y so local +X = world +X)
    add_bone("hips", pt(0.0, 0.132, 0.78), pt(0.0, 0.132, 0.94), None, False, (0, -1, 0))
    add_bone("spine", pt(0.0, 0.132, 0.94), pt(0.0, 0.136, 1.10), "hips", True, (0, -1, 0))
    add_bone("chest", pt(0.0, 0.136, 1.10), pt(0.0, 0.128, 1.30), "spine", True, (0, -1, 0))
    add_bone("neck", pt(0.0, 0.128, 1.30), pt(0.0, 0.128, 1.39), "chest", True, (0, -1, 0))
    add_bone("head", pt(0.0, 0.128, 1.39), pt(0.0, 0.128, 1.63), "neck", True, (0, -1, 0))

    # Limbs (L = -X, R = +X; roll aligned to +Y forward so +rx swings/bends forward)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_bone(f"shoulder.{side}", pt(sgn * 0.032, 0.120, 1.265), pt(sgn * 0.142, 0.105, 1.275),
                 "chest", False, (0, 1, 0))
        add_bone(f"upper_arm.{side}", pt(sgn * 0.142, 0.105, 1.275), pt(sgn * 0.242, 0.102, 1.035),
                 f"shoulder.{side}", True, (0, 1, 0))
        add_bone(f"forearm.{side}", pt(sgn * 0.242, 0.102, 1.035), pt(sgn * 0.332, 0.125, 0.855),
                 f"upper_arm.{side}", True, (0, 1, 0))
        add_bone(f"hand.{side}", pt(sgn * 0.332, 0.125, 0.855), pt(sgn * 0.382, 0.135, 0.775),
                 f"forearm.{side}", True, (0, 1, 0))

        add_bone(f"thigh.{side}", pt(sgn * 0.092, 0.120, 0.785), pt(sgn * 0.104, 0.105, 0.415),
                 "hips", False, (0, 1, 0))
        add_bone(f"shin.{side}", pt(sgn * 0.104, 0.105, 0.415), pt(sgn * 0.088, 0.100, 0.075),
                 f"thigh.{side}", True, (0, 1, 0))
        add_bone(f"foot.{side}", pt(sgn * 0.088, 0.100, 0.075), pt(sgn * 0.084, 0.215, 0.018),
                 f"shin.{side}", True, (0, 0, 1))

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def point_to_segment_dist(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    denom = ab.dot(ab)
    if denom < 1e-10:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / denom))
    proj = a + ab * t
    return (p - proj).length


def compute_clean_weights(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object, scale_factor: float) -> None:
    """
    Use Blender's bone-heat ARMATURE_AUTO on a temporarily welded manifold copy,
    apply anatomical domain guards (so long back hair, hanging sleeves, and back
    coat-tails never grab wrong limbs), smooth along connected edges, fill any
    unweighted vertices via nearest-bone fallback, and transfer back to the
    UV-preserved original mesh.
    """
    shadow = mesh_obj.copy()
    shadow.data = mesh_obj.data.copy()
    bpy.context.collection.objects.link(shadow)

    bm = bmesh.new()
    bm.from_mesh(shadow.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005 * scale_factor)
    bm.to_mesh(shadow.data)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    shadow.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    bone_names = [b.name for b in arm_obj.data.bones]
    bone_segs = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm_obj.data.bones}
    vg_idx_to_name = {vg.index: vg.name for vg in shadow.vertex_groups}

    # Extract per-vertex weight dicts on shadow mesh
    n_s = len(shadow.data.vertices)
    weights: list[dict[str, float]] = []
    for v in shadow.data.vertices:
        w = {}
        for g in v.groups:
            if g.weight > 1e-5:
                bname = vg_idx_to_name[g.group]
                w[bname] = g.weight
        weights.append(w)

    def normalize(w: dict[str, float]) -> dict[str, float]:
        tot = sum(w.values())
        if tot <= 1e-6:
            return {}
        return {k: val / tot for k, val in w.items() if val / tot > 1e-4}

    def smooth_step(t: float) -> float:
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)

    # Anatomical domain refinement in normalized (unscaled, centered-Y) coordinates
    for i, v in enumerate(shadow.data.vertices):
        x0 = v.co.x / scale_factor
        y0 = v.co.y / scale_factor
        h = v.co.z / scale_factor
        side = "L" if x0 < 0.0 else "R"
        opp = "R" if side == "L" else "L"
        w = dict(weights[i])

        # 1. Head & crown above neck
        if h >= 1.40:
            w = {"head": 1.0}
        elif h >= 1.33 and y0 >= -0.095 and abs(x0) < 0.14:
            t = smooth_step((h - 1.33) / 0.07)
            w = {"neck": 1.0 - t, "head": t}

        # 2. Long back hair (hangs behind torso/shoulders; must NOT follow arms)
        elif y0 < -0.095 and abs(x0) < 0.265 and 0.84 <= h < 1.40:
            if h >= 1.20:
                t = smooth_step((h - 1.20) / 0.18)
                w = {"chest": 1.0 - t, "head": t}
            elif h >= 1.02:
                t = smooth_step((h - 1.02) / 0.18)
                w = {"spine": 0.40 * (1.0 - t), "chest": 0.60 + 0.40 * t}
            else:
                t = smooth_step((h - 0.84) / 0.18)
                w = {"hips": 0.35 * (1.0 - t), "spine": 0.65 + 0.35 * t}

        # 3. Back coat-tails (hang behind hips/legs; must NOT follow hands)
        elif y0 < -0.085 and abs(x0) < 0.22 and h < 0.84:
            if h >= 0.65:
                w = {"hips": 0.90, "spine": 0.10}
            else:
                # Blend toward thighs at lower coat-tail hem so sitting drapes forward instead of clipping floor
                t_hem = smooth_step((0.65 - h) / 0.35)
                if abs(x0) > 0.03:
                    w = {"hips": 1.0 - 0.45 * t_hem, f"thigh.{side}": 0.45 * t_hem}
                else:
                    w = {"hips": 1.0 - 0.35 * t_hem, "thigh.L": 0.175 * t_hem, "thigh.R": 0.175 * t_hem}

        # 4. Arms & hanging kimono sleeves (|x0| >= 0.185, h >= 0.50)
        elif abs(x0) >= 0.185 and h >= 0.50:
            # Strip opposite side, leg, spine/hips, head/neck weights
            cleaned = {k: val for k, val in w.items()
                       if k.endswith(f".{side}") and ("arm" in k or "hand" in k or "shoulder" in k)}
            if y0 < -0.06:
                # Hanging kimono sleeve fabric behind the arm: smooth upper_arm + forearm
                if h >= 1.18:
                    t = smooth_step((h - 1.18) / 0.12)
                    cleaned = {f"upper_arm.{side}": 1.0 - 0.4 * t, f"shoulder.{side}": 0.4 * t}
                elif h >= 0.90:
                    t = smooth_step((0.90 - h + 0.28) / 0.28)
                    cleaned = {f"upper_arm.{side}": 0.70, f"forearm.{side}": 0.30}
                else:
                    cleaned = {f"upper_arm.{side}": 0.55, f"forearm.{side}": 0.45}
            elif not cleaned:
                # Nearest arm bone segment fallback
                arm_bones = [f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"]
                dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in arm_bones]
                dists.sort(key=lambda it: it[1])
                b0, d0 = dists[0]
                b1, d1 = dists[1]
                w0 = 1.0 / (d0 * d0 + 1e-5)
                w1 = 1.0 / (d1 * d1 + 1e-5)
                cleaned = {b0: w0, b1: w1}
            w = cleaned

        # 5. Legs & skirt (y0 >= -0.085, |x0| < 0.195, h < 0.73)
        elif y0 >= -0.085 and abs(x0) < 0.195 and h < 0.73:
            allowed_leg = {f"thigh.{side}", f"shin.{side}", f"foot.{side}"}
            if h >= 0.55:
                # Skirt / upper hip area: allow hips + matching thigh (or both thighs near X=0)
                allowed = allowed_leg | {"hips"}
                if abs(x0) <= 0.02:
                    allowed |= {f"thigh.{opp}"}
            else:
                # Pure legs/boots below skirt hem: strict L/R separation
                allowed = allowed_leg

            cleaned = {k: val for k, val in w.items() if k in allowed}
            if h < 0.055:
                t = smooth_step(h / 0.055)
                cleaned = {f"foot.{side}": 1.0 - 0.35 * t, f"shin.{side}": 0.35 * t}
            elif not cleaned:
                leg_bones = list(allowed)
                dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in leg_bones]
                dists.sort(key=lambda it: it[1])
                b0, d0 = dists[0]
                b1, d1 = dists[1]
                cleaned = {b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)}
            w = cleaned

        # 6. Core torso (clean stray limb/foot weights)
        else:
            for bad in list(w.keys()):
                if bad.startswith(("foot.", "shin.", "hand.", "forearm.")):
                    del w[bad]
                elif bad.endswith(f".{opp}") and abs(x0) > 0.04:
                    del w[bad]

        # Nearest-bone fallback if anything ended up empty
        w = normalize(w)
        if not w:
            dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in bone_names]
            dists.sort(key=lambda it: it[1])
            b0, d0 = dists[0]
            b1, d1 = dists[1]
            w = normalize({b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)})

        weights[i] = w

    # Edge-neighbor Laplacian smoothing (2 passes) keeping strict lower-leg L/R barrier
    adj: list[list[int]] = [[] for _ in range(n_s)]
    for e in shadow.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    for _ in range(2):
        new_weights: list[dict[str, float]] = []
        for i, v in enumerate(shadow.data.vertices):
            h = v.co.z / scale_factor
            x0 = v.co.x / scale_factor
            y0 = v.co.y / scale_factor
            is_lower_leg = (h < 0.55 and y0 >= -0.085 and abs(x0) < 0.195)
            side = "L" if x0 < 0.0 else "R"

            acc: dict[str, float] = defaultdict(float)
            for k, val in weights[i].items():
                acc[k] += val * 0.65
            nbrs = adj[i]
            if nbrs:
                nw = 0.35 / len(nbrs)
                for nb in nbrs:
                    for k, val in weights[nb].items():
                        if is_lower_leg and not k.endswith(f".{side}"):
                            continue
                        acc[k] += val * nw
            # Keep top 4 influences (glTF skinning limit)
            top4 = dict(sorted(acc.items(), key=lambda it: it[1], reverse=True)[:4])
            new_weights.append(normalize(top4) or weights[i])
        weights = new_weights

    # Build KDTree on shadow mesh and transfer weights to UV-preserved mesh_obj
    kd = mathutils.kdtree.KDTree(n_s)
    for i, v in enumerate(shadow.data.vertices):
        kd.insert(v.co, i)
    kd.balance()

    # Delete shadow object cleanly
    shadow_data = shadow.data
    bpy.data.objects.remove(shadow, do_unlink=True)
    bpy.data.meshes.remove(shadow_data, do_unlink=True)

    # Create vertex groups on original mesh_obj and assign weights
    mesh_obj.vertex_groups.clear()
    vg_map = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_names}
    for v in mesh_obj.data.vertices:
        _, idx, _ = kd.find(v.co)
        for bname, val in weights[idx].items():
            vg_map[bname].add([v.index], val, "REPLACE")

    # Parent mesh_obj to arm_obj with Armature Deform (preserve our custom weights)
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE")


def apply_relaxed_rest_pose(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    """
    Bring arms down from the wide A-pose into a relaxed natural stance,
    then bake that into the mesh & armature Rest Pose so Rest/Idle start cleanly.
    """
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    # Bring arms down ~13 deg toward torso, slight 10 deg natural elbow bend, subtle wrist relax
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        pb[f"shoulder.{side}"].rotation_euler = Euler((0.0, 0.0, sgn * deg(2.5)), "XYZ")
        # For align_roll(0, 1, 0): +rz on .R rotates arm inward; -rz on .L rotates arm inward
        pb[f"upper_arm.{side}"].rotation_euler = Euler((deg(3.0), 0.0, sgn * deg(13.0)), "XYZ")
        pb[f"forearm.{side}"].rotation_euler = Euler((deg(10.0), 0.0, sgn * deg(2.0)), "XYZ")
        pb[f"hand.{side}"].rotation_euler = Euler((deg(3.0), 0.0, sgn * deg(3.0)), "XYZ")

    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bake posed mesh shape into mesh vertices via Armature modifier apply
    bpy.context.view_layer.objects.active = mesh_obj
    arm_mod = next((m for m in mesh_obj.modifiers if m.type == "ARMATURE"), None)
    if arm_mod is None:
        raise RuntimeError("Missing Armature modifier on Hero_Sakura")
    bpy.ops.object.modifier_apply(modifier=arm_mod.name)

    # Apply Pose as Rest Pose on Armature
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Re-add Armature modifier
    new_mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    new_mod.object = arm_obj

    # Re-verify feet are cleanly grounded at Z = 0.0
    min_z = min(v.co.z for v in mesh_obj.data.vertices)
    if abs(min_z) > 1e-4:
        for v in mesh_obj.data.vertices:
            v.co.z -= min_z
        mesh_obj.data.update()
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        for eb in arm_obj.data.edit_bones:
            eb.head.z -= min_z
            eb.tail.z -= min_z
        bpy.ops.object.mode_set(mode="OBJECT")


def set_bone_pose(pb, name: str, rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
                  loc: tuple[float, float, float] | None = None) -> None:
    b = pb[name]
    b.rotation_mode = "XYZ"
    b.rotation_euler = Euler((deg(rot_deg[0]), deg(rot_deg[1]), deg(rot_deg[2])), "XYZ")
    if loc is not None:
        b.location = Vector(loc)


def key_all_bones(arm_obj: bpy.types.Object, frame: int) -> None:
    for b in arm_obj.pose.bones:
        b.keyframe_insert(data_path="rotation_euler", frame=frame)
        if b.name == "hips":
            b.keyframe_insert(data_path="location", frame=frame)


def clear_pose(arm_obj: bpy.types.Object) -> None:
    for b in arm_obj.pose.bones:
        b.rotation_mode = "XYZ"
        b.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        b.location = Vector((0.0, 0.0, 0.0))


def make_action(arm_obj: bpy.types.Object, name: str, frame_end: int,
                pose_fn, fps: int = 30) -> bpy.types.Action:
    bpy.context.scene.render.fps = fps
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act

    pb = arm_obj.pose.bones
    for f in range(0, frame_end + 1):
        u = f / float(frame_end)  # 0.0 .. 1.0
        clear_pose(arm_obj)
        pose_fn(pb, u)
        key_all_bones(arm_obj, f)

    # Set smooth Bezier handles in Blender 5.0 (action layers/channelbags or fcurves)
    fcurves = []
    if hasattr(act, "fcurves") and act.fcurves:
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        fcurves.extend(cb.fcurves)
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"

    # Push to NLA track with matching name so both ACTIONS & NLA exports find it
    track = arm_obj.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, act)
    strip.name = name
    arm_obj.animation_data.action = None
    return act


def author_animations(arm_obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    # 1. Idle (60 frames = 2.0s smooth breathing)
    def pose_idle(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        b2 = math.sin(a * 0.5 + 0.4)
        # Note: hips bone points UP (+Z), so bone local Y is world +Z!
        set_bone_pose(pb, "hips", (0.0, 0.0, 0.0), (0.005 * math.sin(a), 0.005 * b, 0.0))
        set_bone_pose(pb, "spine", (-1.0 + 1.2 * b, 0.0, 0.6 * b2))
        set_bone_pose(pb, "chest", (1.2 * b, 0.0, -0.6 * b2))
        set_bone_pose(pb, "neck", (-0.6 * b, 0.0, 0.0))
        set_bone_pose(pb, "head", (-0.8 * b, 1.4 * math.sin(a), 0.8 * math.cos(a)))
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            set_bone_pose(pb, f"upper_arm.{side}", (2.5 + 1.8 * b, 0.0, sgn * (-1.5 - 1.2 * b)))
            set_bone_pose(pb, f"forearm.{side}", (6.0 + 2.0 * b, 0.0, 0.0))
            set_bone_pose(pb, f"thigh.{side}", (2.0, 0.0, sgn * 1.5))
            set_bone_pose(pb, f"shin.{side}", (-4.0, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (2.0, 0.0, 0.0))

    # 2. Walk (32 frames = 1.067s natural stride)
    def pose_walk(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        bob = -0.018 + 0.016 * abs(c)
        yaw = 5.5 * s
        set_bone_pose(pb, "hips", (0.0, yaw, 2.0 * s), (0.014 * s, bob, 0.0))
        set_bone_pose(pb, "spine", (-3.5, -0.5 * yaw, -1.5 * s))
        set_bone_pose(pb, "chest", (-1.5, -0.6 * yaw, -1.0 * s))
        set_bone_pose(pb, "neck", (2.0, 0.0, 0.0))
        set_bone_pose(pb, "head", (2.5, 0.3 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            # Thigh swings +30 forward, -24 back
            thigh_x = 28.0 * sp + 2.0
            # Knee bends strongly during swing-through (when cp < 0 or swinging forward)
            knee_x = -24.0 - 20.0 * max(0.0, -cp) - 8.0 * max(0.0, -sp)
            foot_x = -0.35 * thigh_x - 0.5 * knee_x - 8.0
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 1.0))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            # Arms swing opposite to legs
            arm_x = -22.0 * sp + 2.0
            elbow_x = 18.0 + 10.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * (-1.5)))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    # 3. Run (20 frames = 0.667s energetic sprint)
    def pose_run(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        bob = -0.042 + 0.032 * abs(c)
        yaw = 8.5 * s
        set_bone_pose(pb, "hips", (-3.0, yaw, 2.5 * s), (0.016 * s, bob, 0.0))
        set_bone_pose(pb, "spine", (-7.5, -0.5 * yaw, -2.0 * s))
        set_bone_pose(pb, "chest", (-5.5, -0.6 * yaw, -1.5 * s))
        set_bone_pose(pb, "neck", (5.5, 0.0, 0.0))
        set_bone_pose(pb, "head", (7.5, 0.4 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            thigh_x = 46.0 * sp + 6.0
            knee_x = -38.0 - 34.0 * max(0.0, -cp) - 12.0 * max(0.0, -sp)
            foot_x = -12.0 + 14.0 * sp
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 1.5))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            arm_x = -42.0 * sp + 4.0
            elbow_x = 54.0 + 18.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * (-3.0)))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    # 4. Jump (24 frames = 0.80s launch tuck -> mid-air hold -> landing cushion)
    def pose_jump(pb, u: float):
        # Smooth envelope: 0..0.2 launch -> 0.2..0.75 mid-air tuck -> 0.75..1.0 landing cushion
        air = math.sin(math.pi * u)  # 0 at ends, 1 at u=0.5
        tuck = math.pow(air, 0.75)
        hips_z = -0.04 + 0.14 * tuck
        set_bone_pose(pb, "hips", (-2.0 * tuck, 0.0, 0.0), (0.0, hips_z, 0.0))
        set_bone_pose(pb, "spine", (-5.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "chest", (-4.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "neck", (3.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "head", (5.0 * tuck, 0.0, 0.0))

        # Asymmetric dynamic hero jump (left knee tucked high, right leg trailing slightly)
        set_bone_pose(pb, "thigh.L", (14.0 + 42.0 * tuck, 0.0, -3.0))
        set_bone_pose(pb, "shin.L", (-26.0 - 46.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (-14.0 * tuck, 0.0, 0.0))

        set_bone_pose(pb, "thigh.R", (10.0 + 14.0 * tuck, 0.0, 3.0))
        set_bone_pose(pb, "shin.R", (-20.0 - 30.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (-18.0 * tuck, 0.0, 0.0))

        for side, sgn, arm_bias in (("L", -1.0, 8.0), ("R", 1.0, -6.0)):
            set_bone_pose(pb, f"upper_arm.{side}", (18.0 * tuck + arm_bias * tuck, 0.0, sgn * (-12.0 * tuck)))
            set_bone_pose(pb, f"forearm.{side}", (22.0 + 26.0 * tuck, 0.0, 0.0))

    # 5. Sit (48 frames = 1.60s grounded/step sit pose with relaxed breathing)
    def pose_sit(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        # Hips lowered to ~0.48 m (step/seat height) with thighs ~88 deg & knees ~82 deg so soles rest right at Z=0
        set_bone_pose(pb, "hips", (4.0, 0.0, 0.0), (0.0, -0.435 + 0.004 * b, 0.0))
        set_bone_pose(pb, "spine", (-3.5 + 1.0 * b, 0.0, 0.0))
        set_bone_pose(pb, "chest", (-1.5 + 1.2 * b, 0.0, 0.0))
        set_bone_pose(pb, "neck", (1.0 - 0.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "head", (2.0 - 0.8 * b, 2.0 * math.sin(a * 0.5), 0.0))

        # Knees bent cleanly (~84 deg) so boots/soles sit flat on Z=0 without sinking
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            set_bone_pose(pb, f"thigh.{side}", (86.0, 0.0, sgn * 7.5))
            set_bone_pose(pb, f"shin.{side}", (-80.0, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (-4.0, 0.0, 0.0))

            # Relaxed arms resting gently near lap/thighs
            set_bone_pose(pb, f"upper_arm.{side}", (14.0 + 1.5 * b, 0.0, sgn * (4.0 - 1.0 * b)))
            set_bone_pose(pb, f"forearm.{side}", (38.0 + 1.5 * b, 0.0, sgn * 5.0))
            set_bone_pose(pb, f"hand.{side}", (6.0, 0.0, 0.0))

    # 6. Climb (28 frames = 0.933s purposeful stair-climbing with high knee lifts & forward lean)
    def pose_climb(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        bob = -0.018 + 0.026 * abs(c)
        yaw = 6.5 * s
        set_bone_pose(pb, "hips", (-5.0, yaw, 2.5 * s), (0.012 * s, bob, 0.0))
        set_bone_pose(pb, "spine", (-8.5, -0.5 * yaw, -2.0 * s))
        set_bone_pose(pb, "chest", (-6.0, -0.6 * yaw, -1.5 * s))
        set_bone_pose(pb, "neck", (5.5, 0.0, 0.0))
        set_bone_pose(pb, "head", (7.5, 0.3 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            # High upward knee lift (+62 deg peak) and strong step push-off (-14 deg)
            thigh_x = 38.0 * sp + 24.0
            knee_x = -32.0 - 46.0 * max(0.0, sp) - 16.0 * max(0.0, -cp)
            foot_x = -8.0 + 18.0 * max(0.0, sp) - 8.0 * max(0.0, -sp)
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 2.0))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            # Balanced counter-arm swing for stair climbing
            arm_x = -28.0 * sp + 10.0
            elbow_x = 38.0 + 16.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * (-2.0)))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    # 7. LobbyPose (120 frames = 4.0s exact 3/4 Changli contrapposto + gentle breeze)
    def pose_lobby(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)                  # 4.0s chest breathing
        w0 = math.sin(a + 0.45)          # lower body / hip breeze wave
        w1 = math.sin(a - 0.35)          # torso wave
        w2 = math.sin(a - 0.95)          # shoulder / chest wave
        w3 = math.sin(a - 1.55)          # forearm / sleeve / head wave
        w4 = math.sin(2.0 * a - 0.60)    # subtle secondary shimmer

        # Root/Pelvis: turn body so right side (.R, viewer's left) is closer to camera
        # and left side (.L, viewer's right) is angled back (+28 deg in Blender hips Y),
        # shift pelvis +0.035m toward viewer's left (+X), subtle pelvis roll -3.5 deg
        # (weight on viewer-left leg .R -> +X hip slightly raised).
        set_bone_pose(
            pb,
            "hips",
            (-0.8 + 0.3 * b, 28.0 + 0.5 * w0, 3.5 + 0.5 * w0),
            (0.035 + 0.003 * w0, -0.005 + 0.003 * b, 0.0),
        )
        # Spine / Chest: counter-twist -6 deg back toward camera, proud chest lift (+3 deg pitch),
        # subtle S-curve sway (+-0.8 deg breathing cycle)
        set_bone_pose(pb, "spine", (1.2 + 0.8 * b, -3.0 + 0.3 * w1, -1.5 + 0.4 * w1))
        set_bone_pose(pb, "chest", (3.0 + 0.8 * b, -3.0 + 0.4 * w2, -1.2 + 0.4 * w2))
        # Neck & Head: counter-rotate +22 deg back toward camera (28 - 6 - 22 = 0 deg facing player),
        # chin tucked down (+4.5 deg -> -4.5 in Blender X), delicate head tilt (-3 deg roll)
        set_bone_pose(pb, "neck", (-1.5 - 0.3 * b, -5.0 + 0.3 * w2, 0.8 + 0.3 * w3))
        set_bone_pose(
            pb,
            "head",
            (-4.5 - 0.6 * b + 0.4 * w3, -17.0 + 0.7 * w3, -3.0 + 0.5 * math.cos(a - 1.2) + 0.25 * w4),
        )

        # Legs: weight-bearing right leg (.R, viewer's left) straight & grounded;
        # left leg (.L, viewer's right) relaxed with knee softly bent 8 deg and foot angled slightly outward
        set_bone_pose(pb, "thigh.R", (-0.5, 2.0, -2.5))
        set_bone_pose(pb, "shin.R", (-1.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (1.5, -2.0, 0.0))

        set_bone_pose(pb, "thigh.L", (5.5 + 0.4 * w0, -10.0, 3.0))
        set_bone_pose(pb, "shin.L", (-8.0 - 0.4 * w0, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (2.5, -6.0, 0.0))

        # Right Arm (.R, viewer's left): natural poised drop along thigh — NEVER crosses torso/obi!
        # Upper arm abducted 10 deg outward (-10 rz) and 4 deg back (-4 rx),
        # elbow very softly bent 12 deg (+12 rx), wrist gracefully relaxed outward 8 deg (-8 rz)
        set_bone_pose(pb, "shoulder.R", (0.5 + 0.5 * b, 0.0, -2.0 + 0.4 * w2))
        set_bone_pose(pb, "upper_arm.R", (-4.0 + 0.9 * b, 2.0, -10.0 - 0.7 * w2))
        set_bone_pose(pb, "forearm.R", (12.0 + 1.1 * b + 0.8 * w3, -2.0, -2.5 + 0.6 * w3))
        set_bone_pose(pb, "hand.R", (4.0 + 1.2 * w3 + 0.4 * w4, -4.0, -8.0 + 0.7 * w3))

        # Left Arm (.L, viewer's right — signature sweeping diagonal Changli silhouette):
        # Upper arm angled 24 deg outward (+24 rz) and 18 deg backward (-18 rx),
        # elbow softly bent 22 deg (+22 rx), forearm sweeping out-and-back with 12 deg outward wrist extension
        set_bone_pose(pb, "shoulder.L", (-1.0 + 0.5 * b, 0.0, 3.5 + 0.5 * w2))
        set_bone_pose(pb, "upper_arm.L", (-18.0 + 1.0 * b + 0.8 * w2, -6.0, 24.0 + 1.1 * w2))
        set_bone_pose(pb, "forearm.L", (22.0 + 1.2 * b + 1.1 * w3, 8.0, 6.0 + 0.9 * w3))
        set_bone_pose(pb, "hand.L", (-6.0 + 1.4 * w3 + 0.5 * w4, 6.0, 12.0 + 1.0 * w3))

    make_action(arm_obj, "Idle", 60, pose_idle)
    make_action(arm_obj, "Walk", 32, pose_walk)
    make_action(arm_obj, "Run", 20, pose_run)
    make_action(arm_obj, "Jump", 24, pose_jump)
    make_action(arm_obj, "Sit", 48, pose_sit)
    make_action(arm_obj, "Climb", 28, pose_climb)
    make_action(arm_obj, "LobbyPose", 120, pose_lobby)

    clear_pose(arm_obj)
    bpy.ops.object.mode_set(mode="OBJECT")


def export_glb(filepath: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_bake_animation=True,
        export_anim_slide_to_zero=True,
        export_optimize_animation_size=False,
        export_skins=True,
        export_def_bones=True,
        export_rest_position_armature=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )


def render_pose_preview(arm_obj: bpy.types.Object, action_name: str, frame: int, out_png: str) -> None:
    scene = bpy.context.scene
    act = bpy.data.actions[action_name]
    arm_obj.animation_data_create()
    # Disable NLA evaluation briefly and play action directly at frame
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True
    arm_obj.animation_data.action = act
    scene.frame_set(frame)
    bpy.context.view_layer.update()

    # Add temporary ground disc at Z=0 + lighting + camera
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.3, depth=0.02, location=(0.0, 0.0, -0.01))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("PreviewGround")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.36, 0.39, 0.44, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    ground.data.materials.append(gmat)

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.62, 0.66, 0.72, 1.0)
        bg.inputs["Strength"].default_value = 0.8

    key_data = bpy.data.lights.new("KeyLight", type="AREA")
    key_data.energy = 140.0
    key_data.size = 2.5
    key = bpy.data.objects.new("KeyLight", key_data)
    key.location = (2.0, 2.8, 3.0)
    key.rotation_euler = Euler((deg(52.0), 0.0, deg(145.0)), "XYZ")
    bpy.context.collection.objects.link(key)

    fill_data = bpy.data.lights.new("FillLight", type="AREA")
    fill_data.energy = 55.0
    fill_data.size = 3.0
    fill = bpy.data.objects.new("FillLight", fill_data)
    fill.location = (-2.4, 2.0, 1.8)
    fill.rotation_euler = Euler((deg(68.0), 0.0, deg(-130.0)), "XYZ")
    bpy.context.collection.objects.link(fill)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 48.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam)

    # 3/4 view target center depends on standing/run vs sit
    target_z = 0.52 if action_name == "Sit" else 0.96
    cam.location = Vector((-1.95, 2.85, target_z + 0.35))
    direction = Vector((0.0, 0.08, target_z)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 720
    scene.render.resolution_y = 840
    scene.render.filepath = os.path.abspath(out_png)
    bpy.ops.render.render(write_still=True)

    # Cleanup temporary preview objects
    for tmp in (ground, key, fill, cam):
        bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.materials.remove(gmat, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)
    arm_obj.animation_data.action = None
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = False


def _srgb_hex_to_linear(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    vals = []
    for idx in (0, 2, 4):
        c = int(h[idx : idx + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], 1.0)


def render_lobby_studio_shot(
    arm_obj: bpy.types.Object,
    action_name: str,
    frame: int,
    out_png: str,
    res_x: int,
    res_y: int,
    cam_loc: Vector,
    target: Vector,
    fov_deg: float,
    bg_hex: str = "#091124",
) -> None:
    scene = bpy.context.scene
    act = bpy.data.actions[action_name]
    arm_obj.animation_data_create()
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True
    arm_obj.animation_data.action = act
    scene.frame_set(frame)
    bpy.context.view_layer.update()

    world = bpy.data.worlds.new("LobbyStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = _srgb_hex_to_linear(bg_hex)
        bg.inputs["Strength"].default_value = 0.85

    # 1. Soft front-left 35 deg key light (#FFF2E6, no harsh washout on face)
    key_data = bpy.data.lights.new("StudioKey", type="AREA")
    key_data.energy = 64.0
    key_data.size = 3.4
    key_data.color = (1.0, 0.949, 0.902)  # #FFF2E6
    key = bpy.data.objects.new("StudioKey", key_data)
    key.location = Vector((1.55, 2.25, 2.15))  # front-left (viewer's left = +X in Blender)
    key.rotation_euler = (Vector((0.0, 0.0, 1.45)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key)

    # 2. Soft cool shadow fill light (#8FB2FF) from front-right
    fill_data = bpy.data.lights.new("StudioFill", type="AREA")
    fill_data.energy = 36.0
    fill_data.size = 3.6
    fill_data.color = (0.561, 0.698, 1.0)  # #8FB2FF
    fill = bpy.data.objects.new("StudioFill", fill_data)
    fill.location = Vector((-1.80, 2.15, 1.65))
    fill.rotation_euler = (Vector((0.0, 0.0, 1.38)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill)

    # 3. Crisp icy-blue rim light (#BCE0FF) from back-right separating hair & shoulders
    rim_data = bpy.data.lights.new("StudioRim", type="AREA")
    rim_data.energy = 115.0
    rim_data.size = 1.8
    rim_data.color = (0.737, 0.878, 1.0)  # #BCE0FF
    rim = bpy.data.objects.new("StudioRim", rim_data)
    rim.location = Vector((-1.40, -1.65, 2.05))  # back-right (viewer's right = -X, back = -Y)
    rim.rotation_euler = (Vector((0.0, 0.0, 1.48)) - rim.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(rim)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.lens_unit = "FOV"
    cam_data.angle = math.radians(fov_deg)
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (target - cam_loc).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    prev_vt = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Standard"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64 if res_x <= 512 else 40
    scene.cycles.use_denoising = False
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    scene.render.filepath = os.path.abspath(out_png)
    bpy.ops.render.render(write_still=True)

    scene.view_settings.view_transform = prev_vt
    for tmp in (key, fill, rim, cam):
        bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)
    arm_obj.animation_data.action = None
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = False


def main():
    args = parse_args()
    mesh_obj, scale_factor = import_base_mesh(args.input)
    arm_obj = build_armature(scale_factor)
    compute_clean_weights(mesh_obj, arm_obj, scale_factor)
    apply_relaxed_rest_pose(mesh_obj, arm_obj)
    author_animations(arm_obj)
    export_glb(args.output)

    zs = [v.co.z for v in mesh_obj.data.vertices]
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    print(f"[HERO RIG OK] out={args.output} verts={len(mesh_obj.data.vertices)} tris={tris} "
          f"min_z={min(zs):.4f} max_z={max(zs):.4f} height={max(zs)-min(zs):.4f} "
          f"actions={[a.name for a in bpy.data.actions]}")

    if args.render_previews:
        os.makedirs("previews", exist_ok=True)
        # 1. Exact LobbyCamera framing: vertical FOV 30 deg, mid-thighs to ~10% headroom above crescent hairpin,
        #    hero centered at screen x = 0.51 (camera shifted slightly to viewer's left = +0.055 in Blender X
        #    to account for +0.035 pelvis shift + 1% right-of-center framing).
        render_lobby_studio_shot(
            arm_obj=arm_obj,
            action_name="LobbyPose",
            frame=30,
            out_png="previews/hero_lobby_pose.png",
            res_x=1280,
            res_y=720,
            cam_loc=Vector((0.045, 2.82, 1.41)),
            target=Vector((0.045, 0.0, 1.39)),
            fov_deg=30.0,
            bg_hex="#091124",
        )
        # 2. Crisp 256x256 character portrait thumbnail (collarbone/shoulders to above crescent hairpin)
        render_lobby_studio_shot(
            arm_obj=arm_obj,
            action_name="LobbyPose",
            frame=30,
            out_png="godot_project/assets/ui/hero_sakura_portrait.png",
            res_x=256,
            res_y=256,
            cam_loc=Vector((0.03, 1.26, 1.70)),
            target=Vector((0.03, 0.02, 1.67)),
            fov_deg=30.5,
            bg_hex="#091124",
        )
        print("[PREVIEWS OK] rendered previews/hero_lobby_pose.png and godot_project/assets/ui/hero_sakura_portrait.png")


if __name__ == "__main__":
    main()
