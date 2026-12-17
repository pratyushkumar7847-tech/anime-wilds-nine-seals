#!/usr/bin/env python3
"""
Optimize, decimate (~12,500-14,000 tris), resize textures to 1024x1024, rescale to 1.98m,
ground feet at min_z=0.0, rig to the 48-bone humanoid + cloth-compatible armature,
bake all 9 animations (Idle, Walk, Run, Jump, Sit, Climb, ClimbDown, ClimbIdle, LobbyPose),
and render 256x256 #14182B portraits + LobbyPose previews for hero_slot02 & hero_slot03.

Run via Blender:
  blender -b --python tools/rig_additional_heroes.py
"""

import math
import os
import sys
from collections import defaultdict

import bmesh
import bpy
import mathutils
from mathutils import Euler, Vector

TARGET_HEIGHT = 1.98


def deg(d: float) -> float:
    return math.radians(d)


def smooth_step(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def point_to_segment_dist(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    denom = ab.dot(ab)
    if denom < 1e-10:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / denom))
    proj = a + ab * t
    return (p - proj).length


HERO_CONFIGS = [
    {
        "id": "slot02",
        "name": "HeroSlot02",
        "input": "/sdcard/Download/11414bdcc00f025097d07cf57c300bed.glb",
        "output": "godot_project/assets/characters/hero_slot02.glb",
        "portrait": "godot_project/assets/ui/hero_slot02_portrait.png",
        "lobby_preview": "previews/hero_slot02_lobby.png",
        "decimate_ratio": 0.27,
        "rot_z_180": True,
        "has_skirt": True,
        "skirt_z_range": (0.72, 1.06),
        # Measured landmarks in 1.98m normalized space (after rot_z_180 & ground min_z=0)
        "hip_x": 0.115,
        "knee_x": 0.125,
        "ankle_x": 0.145,
        "hip_z": 0.92,
        "knee_z": 0.50,
        "ankle_z": 0.11,
        "shoulder_x": 0.185,
        "shoulder_z": 1.44,
        "elbow_x": 0.34,
        "elbow_z": 1.24,
        "wrist_x": 0.48,
        "wrist_z": 1.06,
        "hand_tip_x": 0.57,
        "hand_tip_z": 0.99,
        "arm_y": -0.010,
        "neck_z": 1.54,
        "head_z": 1.63,
        "crown_z": 1.88,
        "relax_upper_arm_deg": 22.0,
        "relax_forearm_deg": 10.0,
        "portrait_cam_z": 1.72,
        "portrait_tgt_z": 1.70,
        "portrait_fov": 26.0,
    },
    {
        "id": "slot03",
        "name": "HeroSlot03",
        "input": "/sdcard/Download/ae2fc2ad5bf090cac0d5921fdaafbabb.glb",
        "output": "godot_project/assets/characters/hero_slot03.glb",
        "portrait": "godot_project/assets/ui/hero_slot03_portrait.png",
        "lobby_preview": "previews/hero_slot03_lobby.png",
        "decimate_ratio": 0.27,
        "rot_z_180": True,
        "has_skirt": False,
        "skirt_z_range": (0.0, 0.0),
        "hip_x": 0.130,
        "knee_x": 0.138,
        "ankle_x": 0.175,
        "hip_z": 0.92,
        "knee_z": 0.50,
        "ankle_z": 0.11,
        "shoulder_x": 0.195,
        "shoulder_z": 1.45,
        "elbow_x": 0.34,
        "elbow_z": 1.23,
        "wrist_x": 0.46,
        "wrist_z": 1.02,
        "hand_tip_x": 0.52,
        "hand_tip_z": 0.95,
        "arm_y": 0.035,
        "neck_z": 1.56,
        "head_z": 1.65,
        "crown_z": 1.88,
        "relax_upper_arm_deg": 22.0,
        "relax_forearm_deg": 12.0,
        "portrait_cam_z": 1.68,
        "portrait_tgt_z": 1.66,
        "portrait_fov": 28.0,
    },
]


def import_and_optimize_mesh(cfg: dict) -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=cfg["input"])

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh found in {cfg['input']}")

    # Join multiple meshes if any exist
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    mesh_obj = bpy.context.active_object
    mesh_obj.name = cfg["name"]
    mesh_obj.data.name = cfg["name"] + "_Mesh"

    if mesh_obj.parent is not None:
        mw = mesh_obj.matrix_world.copy()
        mesh_obj.parent = None
        mesh_obj.matrix_world = mw
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Delete non-mesh imported objects
    for o in list(bpy.data.objects):
        if o != mesh_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # Rotate 180 deg around Z if model faces -Y so front faces +Y (matching hero_sakura)
    if cfg.get("rot_z_180", False):
        for v in mesh_obj.data.vertices:
            v.co.x = -v.co.x
            v.co.y = -v.co.y

    # Scale to exactly TARGET_HEIGHT (1.98m) and center X/Y at origin, feet at min_z=0.0
    xs = [v.co.x for v in mesh_obj.data.vertices]
    ys = [v.co.y for v in mesh_obj.data.vertices]
    zs = [v.co.z for v in mesh_obj.data.vertices]
    min_z = min(zs)
    cur_h = max(zs) - min_z
    s = TARGET_HEIGHT / cur_h if cur_h > 0.1 else 1.0

    # Center X and Y based on torso/leg median (exclude spiky back hair or out-of-center extras)
    core_pts = [
        v.co for v in mesh_obj.data.vertices
        if 0.15 * cur_h <= (v.co.z - min_z) <= 0.72 * cur_h and abs(v.co.x) < 0.22 * cur_h
    ]
    cx = sum(p.x for p in core_pts) / len(core_pts) if core_pts else (min(xs) + max(xs)) * 0.5
    cy = sum(p.y for p in core_pts) / len(core_pts) if core_pts else (min(ys) + max(ys)) * 0.5

    for v in mesh_obj.data.vertices:
        v.co.x = (v.co.x - cx) * s
        v.co.y = (v.co.y - cy) * s
        v.co.z = (v.co.z - min_z) * s
    mesh_obj.data.update()

    # Decimate cleanly to ~13,000-14,000 tris
    bpy.context.view_layer.objects.active = mesh_obj
    dec = mesh_obj.modifiers.new(name="MobileDecimate", type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = float(cfg["decimate_ratio"])
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)

    # Resize all embedded textures to 1024x1024 for lean mobile APK (~3-4 MB)
    for img in bpy.data.images:
        if img.size[0] > 1024 or img.size[1] > 1024:
            img.scale(1024, 1024)
            img.pack()

    # Smooth normals
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True

    return mesh_obj


def build_armature(cfg: dict) -> bpy.types.Object:
    """Create the 19 core humanoid bones + 29 HeroClothPhysics-compatible secondary bones (48 total)."""
    arm_data = bpy.data.armatures.new("HeroArmature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name: str, head: tuple, tail: tuple, parent: str | None = None,
                 connect: bool = False, roll_dir: tuple = (0.0, 1.0, 0.0)):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.use_deform = True
        if parent is not None:
            b.parent = eb[parent]
            b.use_connect = connect
        b.align_roll(Vector(roll_dir))
        return b

    hip_z = cfg["hip_z"]
    neck_z = cfg["neck_z"]
    head_z = cfg["head_z"]
    crown_z = cfg["crown_z"]
    spine_z = hip_z + (neck_z - hip_z) * 0.28
    chest_z = hip_z + (neck_z - hip_z) * 0.56

    # Core Spine (roll aligned to -Y so local +X = world +X)
    add_bone("hips", (0.0, 0.0, hip_z), (0.0, 0.0, spine_z), None, False, (0, -1, 0))
    add_bone("spine", (0.0, 0.0, spine_z), (0.0, 0.0, chest_z), "hips", True, (0, -1, 0))
    add_bone("chest", (0.0, 0.0, chest_z), (0.0, 0.0, neck_z), "spine", True, (0, -1, 0))
    add_bone("neck", (0.0, 0.0, neck_z), (0.0, 0.0, head_z), "chest", True, (0, -1, 0))
    add_bone("head", (0.0, 0.0, head_z), (0.0, 0.0, crown_z), "neck", True, (0, -1, 0))

    # Limbs (L = -X, R = +X; roll aligned to +Y forward)
    ay = cfg["arm_y"]
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        add_bone(
            f"shoulder.{side}",
            (sgn * 0.04, ay * 0.5, cfg["shoulder_z"] + 0.01),
            (sgn * cfg["shoulder_x"], ay, cfg["shoulder_z"]),
            "chest", False, (0, 1, 0),
        )
        add_bone(
            f"upper_arm.{side}",
            (sgn * cfg["shoulder_x"], ay, cfg["shoulder_z"]),
            (sgn * cfg["elbow_x"], ay, cfg["elbow_z"]),
            f"shoulder.{side}", True, (0, 1, 0),
        )
        add_bone(
            f"forearm.{side}",
            (sgn * cfg["elbow_x"], ay, cfg["elbow_z"]),
            (sgn * cfg["wrist_x"], ay, cfg["wrist_z"]),
            f"upper_arm.{side}", True, (0, 1, 0),
        )
        add_bone(
            f"hand.{side}",
            (sgn * cfg["wrist_x"], ay, cfg["wrist_z"]),
            (sgn * cfg["hand_tip_x"], ay, cfg["hand_tip_z"]),
            f"forearm.{side}", True, (0, 1, 0),
        )

        add_bone(
            f"thigh.{side}",
            (sgn * cfg["hip_x"], 0.0, cfg["hip_z"]),
            (sgn * cfg["knee_x"], 0.0, cfg["knee_z"]),
            "hips", False, (0, 1, 0),
        )
        add_bone(
            f"shin.{side}",
            (sgn * cfg["knee_x"], 0.0, cfg["knee_z"]),
            (sgn * cfg["ankle_x"], -0.01, cfg["ankle_z"]),
            f"thigh.{side}", True, (0, 1, 0),
        )
        add_bone(
            f"foot.{side}",
            (sgn * cfg["ankle_x"], -0.01, cfg["ankle_z"]),
            (sgn * cfg["ankle_x"], 0.14, 0.02),
            f"shin.{side}", True, (0, 0, 1),
        )

    # 29 Secondary Physics Bones (required by HeroClothPhysics for uniform 48-bone rig)
    add_bone("HairBack_L_1", (-0.11, -0.10, 1.56), (-0.13, -0.14, 1.42), "head", False, (0, -1, 0))
    add_bone("HairBack_L_2", (-0.13, -0.14, 1.42), (-0.14, -0.17, 1.28), "HairBack_L_1", True, (0, -1, 0))
    add_bone("HairBack_L_3", (-0.14, -0.17, 1.28), (-0.14, -0.17, 1.14), "HairBack_L_2", True, (0, -1, 0))

    add_bone("HairBack_C_1", (0.00, -0.11, 1.56), (0.00, -0.16, 1.42), "head", False, (0, -1, 0))
    add_bone("HairBack_C_2", (0.00, -0.16, 1.42), (0.00, -0.20, 1.28), "HairBack_C_1", True, (0, -1, 0))
    add_bone("HairBack_C_3", (0.00, -0.20, 1.28), (0.00, -0.20, 1.14), "HairBack_C_2", True, (0, -1, 0))

    add_bone("HairBack_R_1", (0.11, -0.10, 1.56), (0.13, -0.14, 1.42), "head", False, (0, -1, 0))
    add_bone("HairBack_R_2", (0.13, -0.14, 1.42), (0.14, -0.17, 1.28), "HairBack_R_1", True, (0, -1, 0))
    add_bone("HairBack_R_3", (0.14, -0.17, 1.28), (0.14, -0.17, 1.14), "HairBack_R_2", True, (0, -1, 0))

    add_bone("HairSide_L_1", (-0.09, 0.05, 1.56), (-0.10, 0.06, 1.44), "head", False, (0, 1, 0))
    add_bone("HairSide_L_2", (-0.10, 0.06, 1.44), (-0.11, 0.07, 1.32), "HairSide_L_1", True, (0, 1, 0))

    add_bone("HairSide_R_1", (0.09, 0.05, 1.56), (0.10, 0.06, 1.44), "head", False, (0, 1, 0))
    add_bone("HairSide_R_2", (0.10, 0.06, 1.44), (0.11, 0.07, 1.32), "HairSide_R_1", True, (0, 1, 0))

    add_bone("Sleeve_L_1", (-0.30, -0.05, 1.18), (-0.32, -0.09, 1.02), "forearm.L", False, (0, -1, 0))
    add_bone("Sleeve_L_2", (-0.32, -0.09, 1.02), (-0.33, -0.12, 0.86), "Sleeve_L_1", True, (0, -1, 0))

    add_bone("Sleeve_R_1", (0.30, -0.05, 1.18), (0.32, -0.09, 1.02), "forearm.R", False, (0, -1, 0))
    add_bone("Sleeve_R_2", (0.32, -0.09, 1.02), (0.33, -0.12, 0.86), "Sleeve_R_1", True, (0, -1, 0))

    add_bone("SkirtFront_1", (0.00, 0.09, 0.94), (0.00, 0.11, 0.84), "hips", False, (0, 1, 0))
    add_bone("SkirtFront_2", (0.00, 0.11, 0.84), (0.00, 0.12, 0.74), "SkirtFront_1", True, (0, 1, 0))
    add_bone("SkirtFront_3", (0.00, 0.12, 0.74), (0.00, 0.13, 0.64), "SkirtFront_2", True, (0, 1, 0))

    add_bone("SkirtBack_1", (0.00, -0.10, 0.94), (0.00, -0.14, 0.84), "hips", False, (0, -1, 0))
    add_bone("SkirtBack_2", (0.00, -0.14, 0.84), (0.00, -0.17, 0.74), "SkirtBack_1", True, (0, -1, 0))
    add_bone("SkirtBack_3", (0.00, -0.17, 0.74), (0.00, -0.19, 0.64), "SkirtBack_2", True, (0, -1, 0))

    add_bone("SkirtLeft_1", (-0.12, 0.00, 0.94), (-0.15, -0.01, 0.84), "hips", False, (0, -1, 0))
    add_bone("SkirtLeft_2", (-0.15, -0.01, 0.84), (-0.17, -0.02, 0.74), "SkirtLeft_1", True, (0, -1, 0))
    add_bone("SkirtLeft_3", (-0.17, -0.02, 0.74), (-0.19, -0.03, 0.64), "SkirtLeft_2", True, (0, -1, 0))

    add_bone("SkirtRight_1", (0.12, 0.00, 0.94), (0.15, -0.01, 0.84), "hips", False, (0, -1, 0))
    add_bone("SkirtRight_2", (0.15, -0.01, 0.84), (0.17, -0.02, 0.74), "SkirtRight_1", True, (0, -1, 0))
    add_bone("SkirtRight_3", (0.17, -0.02, 0.74), (0.19, -0.03, 0.64), "SkirtRight_2", True, (0, -1, 0))

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def compute_clean_core_weights(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object, cfg: dict) -> None:
    """
    Bind cleanly to the 19 core humanoid bones using Blender bone-heat on a welded
    manifold copy + strict anatomical guards (zero cross-leg contamination, smooth skirt
    blending, zero secondary hair/skirt twisting spikes), max 4 influences/vertex.
    """
    # Temporarily disable deform on secondary bones during ARMATURE_AUTO so bone heat ONLY uses core bones
    sec_bones = [b for b in arm_obj.data.bones if b.name.startswith(("Hair", "Sleeve", "Skirt"))]
    for b in sec_bones:
        b.use_deform = False

    shadow = mesh_obj.copy()
    shadow.data = mesh_obj.data.copy()
    bpy.context.collection.objects.link(shadow)

    bm = bmesh.new()
    bm.from_mesh(shadow.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bm.to_mesh(shadow.data)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    shadow.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    for b in sec_bones:
        b.use_deform = True

    bone_names = [b.name for b in arm_obj.data.bones]
    core_bones = [b.name for b in arm_obj.data.bones if not b.name.startswith(("Hair", "Sleeve", "Skirt"))]
    bone_segs = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm_obj.data.bones}
    vg_idx_to_name = {vg.index: vg.name for vg in shadow.vertex_groups}

    n_s = len(shadow.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_s)]
    for e in shadow.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    weights: list[dict[str, float]] = []
    for v in shadow.data.vertices:
        w = {}
        for g in v.groups:
            if g.weight > 1e-5:
                bname = vg_idx_to_name[g.group]
                if bname in core_bones:
                    w[bname] = g.weight
        weights.append(w)

    def normalize(w: dict[str, float]) -> dict[str, float]:
        tot = sum(w.values())
        if tot <= 1e-6:
            return {}
        return {k: val / tot for k, val in w.items() if val / tot > 1e-4}

    has_skirt = bool(cfg["has_skirt"])
    sk_lo, sk_hi = cfg["skirt_z_range"]
    neck_z = float(cfg["neck_z"])
    head_z = float(cfg["head_z"])
    sh_x = float(cfg["shoulder_x"])

    for i, v in enumerate(shadow.data.vertices):
        x = v.co.x
        y = v.co.y
        z = v.co.z
        side = "L" if x < 0.0 else "R"
        opp = "R" if side == "L" else "L"
        w = dict(weights[i])

        # 1. Head & neck
        if z >= head_z:
            w = {"head": 1.0}
        elif z >= neck_z - 0.02 and abs(x) < 0.14:
            # Back/side hair hanging around neck still follows head smoothly
            if y < -0.055 and z >= neck_z - 0.06:
                t_h = smooth_step((z - (neck_z - 0.06)) / 0.10)
                w = {"head": 0.45 + 0.55 * t_h, "chest": 0.55 * (1.0 - t_h)}
            else:
                t = smooth_step((z - neck_z) / (head_z - neck_z))
                w = {"neck": 1.0 - t, "head": t}

        # 2. Arms (|x| >= shoulder_x + 0.035)
        elif abs(x) >= sh_x + 0.035 and z >= 0.72:
            arm_bones = [f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"]
            cleaned = {k: val for k, val in w.items() if k in arm_bones}
            if not cleaned:
                dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in arm_bones]
                dists.sort(key=lambda it: it[1])
                b0, d0 = dists[0]
                b1, d1 = dists[1]
                cleaned = {b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)}
            cleaned = normalize(cleaned)
            if abs(x) < sh_x + 0.085:
                t_arm = smooth_step((abs(x) - (sh_x + 0.035)) / 0.05)
                arm_part = {k: val * t_arm for k, val in cleaned.items()}
                arm_part[f"shoulder.{side}"] = arm_part.get(f"shoulder.{side}", 0.0) + (1.0 - t_arm) * 0.60
                arm_part["chest"] = arm_part.get("chest", 0.0) + (1.0 - t_arm) * 0.40
                cleaned = arm_part
            w = dict(sorted(cleaned.items(), key=lambda it: it[1], reverse=True)[:4])

        # 3. Skirt (slot02) -> smooth hips + thigh.L/R blend so pleated skirt drapes over strides cleanly
        elif has_skirt and sk_lo <= z <= sk_hi and abs(x) < 0.28:
            t_hips = 0.40 + 0.56 * smooth_step((z - sk_lo) / (sk_hi - sk_lo))
            t_leg = 1.0 - t_hips
            lr_mix = smooth_step((x + 0.08) / 0.16)
            w = {
                "hips": t_hips,
                "thigh.L": t_leg * (1.0 - lr_mix),
                "thigh.R": t_leg * lr_mix,
            }

        # 4. Legs & boots below hip/skirt
        elif z < (sk_lo if has_skirt else 0.80) and abs(x) < 0.28:
            allowed_leg = {f"thigh.{side}", f"shin.{side}", f"foot.{side}"}
            if z < 0.085:
                cleaned = {f"foot.{side}": 1.0}
            elif z < 0.140:
                t = smooth_step((z - 0.085) / 0.055)
                cleaned = {f"foot.{side}": 1.0 - t, f"shin.{side}": t}
            else:
                cleaned = {k: val for k, val in w.items() if k in allowed_leg}
                if not cleaned:
                    dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in allowed_leg]
                    dists.sort(key=lambda it: it[1])
                    b0, d0 = dists[0]
                    b1, d1 = dists[1]
                    cleaned = {b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)}
            w = cleaned

        # 5. Core torso / pelvis
        else:
            for bad in list(w.keys()):
                if bad.startswith(("foot.", "shin.", "hand.", "forearm.")):
                    del w[bad]
                elif bad.endswith(f".{opp}") and abs(x) > 0.04:
                    del w[bad]

        w = normalize(w)
        if not w:
            dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in core_bones]
            dists.sort(key=lambda it: it[1])
            b0, d0 = dists[0]
            b1, d1 = dists[1]
            w = normalize({b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)})
        weights[i] = w

    # 3 Laplacian smoothing passes along edges (keeping rigid head & strict lower-leg L/R barrier)
    leg_cut = sk_lo if has_skirt else 0.72
    for _ in range(3):
        new_weights: list[dict[str, float]] = []
        for i, v in enumerate(shadow.data.vertices):
            x = v.co.x
            z = v.co.z
            if z >= head_z:
                new_weights.append({"head": 1.0})
                continue
            is_lower_leg = (z < leg_cut and abs(x) < 0.28)
            side = "L" if x < 0.0 else "R"

            acc: dict[str, float] = defaultdict(float)
            for k, val in weights[i].items():
                acc[k] += val * 0.68
            nbrs = adj[i]
            if nbrs:
                nw = 0.32 / len(nbrs)
                for nb in nbrs:
                    for k, val in weights[nb].items():
                        if is_lower_leg and not k.endswith(f".{side}"):
                            continue
                        acc[k] += val * nw
            top4 = dict(sorted(acc.items(), key=lambda it: it[1], reverse=True)[:4])
            new_weights.append(normalize(top4) or weights[i])
        weights = new_weights

    # Transfer back to decimated UV-preserved mesh_obj
    kd = mathutils.kdtree.KDTree(n_s)
    for i, v in enumerate(shadow.data.vertices):
        kd.insert(v.co, i)
    kd.balance()

    shadow_data = shadow.data
    bpy.data.objects.remove(shadow, do_unlink=True)
    bpy.data.meshes.remove(shadow_data, do_unlink=True)

    mesh_obj.vertex_groups.clear()
    vg_map = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_names}
    for v in mesh_obj.data.vertices:
        _, idx, _ = kd.find(v.co)
        for bname, val in weights[idx].items():
            vg_map[bname].add([v.index], val, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE")


def apply_relaxed_rest_pose(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object, cfg: dict) -> None:
    """Bring A-pose arms down into a relaxed natural stance and bake into Rest Pose."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    ua_deg = float(cfg["relax_upper_arm_deg"])
    fa_deg = float(cfg["relax_forearm_deg"])
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        pb[f"shoulder.{side}"].rotation_euler = Euler((0.0, 0.0, sgn * deg(3.0)), "XYZ")
        pb[f"upper_arm.{side}"].rotation_euler = Euler((deg(2.0), 0.0, sgn * deg(ua_deg)), "XYZ")
        pb[f"forearm.{side}"].rotation_euler = Euler((deg(fa_deg), 0.0, sgn * deg(2.0)), "XYZ")
        pb[f"hand.{side}"].rotation_euler = Euler((deg(3.0), 0.0, sgn * deg(3.0)), "XYZ")

    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.context.view_layer.objects.active = mesh_obj
    arm_mod = next((m for m in mesh_obj.modifiers if m.type == "ARMATURE"), None)
    if arm_mod is None:
        raise RuntimeError("Missing Armature modifier")
    bpy.ops.object.modifier_apply(modifier=arm_mod.name)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    new_mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    new_mod.object = arm_obj

    # Re-ground feet at exact Z = 0.0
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


def clear_pose(arm_obj: bpy.types.Object) -> None:
    for b in arm_obj.pose.bones:
        b.rotation_mode = "XYZ"
        b.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        b.location = Vector((0.0, 0.0, 0.0))


def key_all_bones(arm_obj: bpy.types.Object, frame: int) -> None:
    for b in arm_obj.pose.bones:
        b.keyframe_insert(data_path="rotation_euler", frame=frame)
        if b.name == "hips":
            b.keyframe_insert(data_path="location", frame=frame)


def make_action(arm_obj: bpy.types.Object, name: str, frame_end: int, pose_fn, fps: int = 30) -> bpy.types.Action:
    bpy.context.scene.render.fps = fps
    act = bpy.data.actions.new(name=name)
    act.use_fake_user = True
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = act

    pb = arm_obj.pose.bones
    for f in range(0, frame_end + 1):
        u = f / float(frame_end)
        clear_pose(arm_obj)
        pose_fn(pb, u)
        key_all_bones(arm_obj, f)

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

    track = arm_obj.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, act)
    strip.name = name
    arm_obj.animation_data.action = None
    return act


def author_animations(arm_obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    def pose_idle(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        b2 = math.sin(a * 0.5 + 0.4)
        set_bone_pose(pb, "hips", (0.0, 0.0, 0.0), (0.005 * b, 0.004 * b, 0.0))
        set_bone_pose(pb, "spine", (-1.0 + 1.2 * b, 0.0, 0.6 * b2))
        set_bone_pose(pb, "chest", (1.2 * b, 0.0, -0.6 * b2))
        set_bone_pose(pb, "neck", (-0.6 * b, 0.0, 0.0))
        set_bone_pose(pb, "head", (-0.8 * b, 1.4 * math.sin(a), 0.8 * math.cos(a)))
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            set_bone_pose(pb, f"upper_arm.{side}", (2.5 + 1.8 * b, 0.0, sgn * (2.5 - 1.0 * b)))
            set_bone_pose(pb, f"forearm.{side}", (6.0 + 2.0 * b, 0.0, 0.0))
            set_bone_pose(pb, f"thigh.{side}", (2.0, 0.0, sgn * 1.5))
            set_bone_pose(pb, f"shin.{side}", (-4.0, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (2.0, 0.0, 0.0))

    def pose_walk(pb, u: float):
        a = 2.0 * math.pi * u
        c = math.cos(a)
        bob = -0.022 + 0.022 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 4.2 * c
        set_bone_pose(pb, "hips", (0.0, yaw, 1.6 * c), (0.010 * c, bob, 0.0))
        set_bone_pose(pb, "spine", (-1.8, -0.45 * yaw, -1.2 * c))
        set_bone_pose(pb, "chest", (-1.2, -0.55 * yaw, -0.8 * c))
        set_bone_pose(pb, "neck", (1.2, 0.0, 0.0))
        set_bone_pose(pb, "head", (1.8, 0.30 * yaw, 0.0))
        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            cp = math.cos(phase)
            sp = math.sin(phase)
            thigh_x = 22.0 * cp + 2.0
            sw_raw = max(0.0, -math.sin(phase + 0.14 * math.pi))
            sw = sw_raw * sw_raw * (3.0 - 2.0 * sw_raw)
            st_c = max(0.0, sp) ** 2
            knee_x = -4.0 - 2.0 * st_c - 24.0 * sw
            heel = max(0.0, cp) ** 2
            toe_off = max(0.0, -cp) ** 2
            desired_world_foot = 4.0 * heel - 10.0 * toe_off
            foot_x = desired_world_foot - (thigh_x + knee_x)
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * (-1.5)))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))
            arm_x = -16.0 * cp + 1.0
            elbow_x = 16.0 + 4.0 * max(0.0, -cp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 3.5))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    def pose_run(pb, u: float):
        a = 2.0 * math.pi * u
        c = math.cos(a)
        bob = -0.042 + 0.034 * (0.5 + 0.5 * math.cos(2.0 * a))
        yaw = 7.0 * c
        set_bone_pose(pb, "hips", (-2.0, yaw, 2.0 * c), (0.012 * c, bob, 0.0))
        set_bone_pose(pb, "spine", (-7.5, -0.45 * yaw, -1.5 * c))
        set_bone_pose(pb, "chest", (-5.5, -0.55 * yaw, -1.2 * c))
        set_bone_pose(pb, "neck", (5.5, 0.0, 0.0))
        set_bone_pose(pb, "head", (7.0, 0.35 * yaw, 0.0))
        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            cp = math.cos(phase)
            sp = math.sin(phase)
            thigh_x = 38.0 * cp + 3.0
            rec_raw = max(0.0, -math.sin(phase + 0.08 * math.pi))
            rec = rec_raw * rec_raw * (3.0 - 2.0 * rec_raw)
            stance_c = max(0.0, sp) ** 2
            knee_x = -8.0 - 10.0 * stance_c - 56.0 * rec
            heel = max(0.0, cp) ** 2
            toe_off = max(0.0, -cp) ** 2
            desired_world_foot = 4.0 * heel - 16.0 * toe_off
            foot_x = desired_world_foot - (thigh_x + knee_x)
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * (-1.8)))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))
            arm_x = -38.0 * cp + 2.0
            elbow_x = 75.0 + 8.0 * max(0.0, cp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 3.0))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    def pose_jump(pb, u: float):
        air = math.sin(math.pi * u)
        tuck = math.pow(air, 0.75)
        hips_z = -0.04 + 0.14 * tuck
        set_bone_pose(pb, "hips", (-2.0 * tuck, 0.0, 0.0), (0.0, hips_z, 0.0))
        set_bone_pose(pb, "spine", (-5.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "chest", (-4.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "neck", (3.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "head", (5.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "thigh.L", (14.0 + 42.0 * tuck, 0.0, -3.0))
        set_bone_pose(pb, "shin.L", (-26.0 - 46.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (-14.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "thigh.R", (10.0 + 14.0 * tuck, 0.0, 3.0))
        set_bone_pose(pb, "shin.R", (-20.0 - 30.0 * tuck, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (-18.0 * tuck, 0.0, 0.0))
        for side, sgn, arm_bias in (("L", -1.0, 8.0), ("R", 1.0, -6.0)):
            set_bone_pose(pb, f"upper_arm.{side}", (18.0 * tuck + arm_bias * tuck, 0.0, sgn * (-12.0 * tuck)))
            set_bone_pose(pb, f"forearm.{side}", (22.0 + 26.0 * tuck, 0.0, 0.0))

    def pose_sit(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        set_bone_pose(pb, "hips", (4.0, 0.0, 0.0), (0.0, -0.435 + 0.004 * b, 0.0))
        set_bone_pose(pb, "spine", (-3.5 + 1.0 * b, 0.0, 0.0))
        set_bone_pose(pb, "chest", (-1.5 + 1.2 * b, 0.0, 0.0))
        set_bone_pose(pb, "neck", (1.0 - 0.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "head", (2.0 - 0.8 * b, 2.0 * math.sin(a * 0.5), 0.0))
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            set_bone_pose(pb, f"thigh.{side}", (86.0, 0.0, sgn * 7.5))
            set_bone_pose(pb, f"shin.{side}", (-80.0, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (-4.0, 0.0, 0.0))
            set_bone_pose(pb, f"upper_arm.{side}", (14.0 + 1.5 * b, 0.0, sgn * (4.0 - 1.0 * b)))
            set_bone_pose(pb, f"forearm.{side}", (38.0 + 1.5 * b, 0.0, sgn * 5.0))
            set_bone_pose(pb, f"hand.{side}", (6.0, 0.0, 0.0))

    # Calm royal stair climb (minimal vertical pelvis bob = 0.006m so silhouette stays silky smooth)
    def pose_climb(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        bob = 0.002 + 0.006 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 4.5 * s
        set_bone_pose(pb, "hips", (-1.5, yaw, 2.0 * s), (0.008 * s, bob, 0.0))
        set_bone_pose(pb, "spine", (2.5, -0.45 * yaw, -1.5 * s))
        set_bone_pose(pb, "chest", (3.5, -0.55 * yaw, -1.2 * s))
        set_bone_pose(pb, "neck", (-2.0, 0.0, 0.0))
        set_bone_pose(pb, "head", (-1.5, 0.25 * yaw, 0.0))
        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            thigh_x = 20.0 + 24.0 * sp
            knee_x = -16.0 - 48.0 * max(0.0, sp) - 10.0 * max(0.0, -cp)
            foot_x = -0.45 * thigh_x - 0.45 * knee_x - 2.0
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 1.8))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))
            arm_x = -18.0 * sp - 2.0
            elbow_x = 22.0 + 12.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 2.5))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))
            set_bone_pose(pb, f"hand.{side}", (4.0, 0.0, sgn * (-3.0)))

    def pose_climb_down(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        bob = -0.004 + 0.006 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 4.0 * s
        set_bone_pose(pb, "hips", (1.5, yaw, 1.8 * s), (0.008 * s, bob, 0.0))
        set_bone_pose(pb, "spine", (-1.8, -0.45 * yaw, -1.2 * s))
        set_bone_pose(pb, "chest", (-1.2, -0.55 * yaw, -1.0 * s))
        set_bone_pose(pb, "neck", (1.5, 0.0, 0.0))
        set_bone_pose(pb, "head", (1.5, 0.25 * yaw, 0.0))
        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            thigh_x = 18.0 + 18.0 * sp
            knee_x = -24.0 - 28.0 * max(0.0, -sp) - 14.0 * max(0.0, cp)
            foot_x = -0.35 * thigh_x - 0.45 * knee_x - 6.0
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 2.0))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))
            arm_x = -12.0 * sp - 3.0
            elbow_x = 24.0 + 10.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 2.5))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))
            set_bone_pose(pb, f"hand.{side}", (5.0, 0.0, sgn * (-4.0)))

    def pose_climb_idle(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        b2 = math.sin(a * 0.5 + 0.3)
        set_bone_pose(pb, "hips", (-1.0, 6.0, 1.5), (0.004 * b, -0.012 + 0.003 * b, 0.0))
        set_bone_pose(pb, "spine", (2.0 + 0.8 * b, -2.0, -0.8 + 0.4 * b2))
        set_bone_pose(pb, "chest", (3.0 + 0.9 * b, -2.0, -0.6 - 0.4 * b2))
        set_bone_pose(pb, "neck", (-1.5 - 0.4 * b, -1.0, 0.0))
        set_bone_pose(pb, "head", (-1.2 - 0.5 * b, -1.0 + 1.0 * b2, 0.6 * math.cos(a)))
        set_bone_pose(pb, "thigh.L", (24.0, 0.0, -2.0))
        set_bone_pose(pb, "shin.L", (-36.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (12.0, 0.0, 0.0))
        set_bone_pose(pb, "thigh.R", (-6.0, 0.0, 2.5))
        set_bone_pose(pb, "shin.R", (-12.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (18.0, 0.0, 0.0))
        set_bone_pose(pb, "upper_arm.L", (-4.0 + 1.2 * b, 0.0, -3.5))
        set_bone_pose(pb, "forearm.L", (22.0 + 1.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "hand.L", (4.0, 0.0, 4.0))
        set_bone_pose(pb, "upper_arm.R", (6.0 + 1.2 * b, 0.0, 3.5))
        set_bone_pose(pb, "forearm.R", (16.0 + 1.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "hand.R", (4.0, 0.0, -4.0))

    def pose_lobby(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        w0 = math.sin(a + 0.45)
        w1 = math.sin(a - 0.35)
        w2 = math.sin(a - 0.95)
        w3 = math.sin(a - 1.55)
        w4 = math.sin(2.0 * a - 0.60)
        set_bone_pose(pb, "hips", (-0.8 + 0.3 * b, 24.0 + 0.5 * w0, 2.6 + 0.4 * w0), (0.025 + 0.003 * w0, -0.004 + 0.003 * b, 0.0))
        set_bone_pose(pb, "spine", (1.2 + 0.7 * b, -2.5 + 0.3 * w1, -1.2 + 0.3 * w1))
        set_bone_pose(pb, "chest", (2.8 + 0.7 * b, -2.5 + 0.3 * w2, -1.0 + 0.3 * w2))
        set_bone_pose(pb, "neck", (-1.2 - 0.3 * b, -4.5 + 0.3 * w2, 0.5 + 0.2 * w3))
        set_bone_pose(pb, "head", (-3.5 - 0.5 * b + 0.3 * w3, -15.0 + 0.6 * w3, -2.2 + 0.4 * math.cos(a - 1.2) + 0.2 * w4))
        set_bone_pose(pb, "thigh.R", (-0.5, 2.0, -1.5))
        set_bone_pose(pb, "shin.R", (-1.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (1.5, -2.0, 0.0))
        set_bone_pose(pb, "thigh.L", (4.5 + 0.3 * w0, -8.0, 2.0))
        set_bone_pose(pb, "shin.L", (-7.0 - 0.3 * w0, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (2.5, -4.0, 0.0))
        set_bone_pose(pb, "shoulder.R", (0.5 + 0.4 * b, 0.0, 1.5 + 0.3 * w2))
        set_bone_pose(pb, "upper_arm.R", (-2.0 + 0.7 * b, 1.5, 4.0 + 0.5 * w2))
        set_bone_pose(pb, "forearm.R", (10.0 + 0.9 * b + 0.6 * w3, -1.5, -2.0 + 0.4 * w3))
        set_bone_pose(pb, "hand.R", (3.0 + 0.8 * w3 + 0.3 * w4, -3.0, -3.0 + 0.5 * w3))
        set_bone_pose(pb, "shoulder.L", (-1.0 + 0.4 * b, 0.0, -1.5 - 0.3 * w2))
        set_bone_pose(pb, "upper_arm.L", (-12.0 + 0.8 * b + 0.5 * w2, -4.0, -4.0 - 0.6 * w2))
        set_bone_pose(pb, "forearm.L", (16.0 + 1.0 * b + 0.7 * w3, 4.0, -1.5 + 0.5 * w3))
        set_bone_pose(pb, "hand.L", (-4.0 + 1.0 * w3 + 0.3 * w4, 4.0, 3.0 + 0.6 * w3))

    make_action(arm_obj, "Idle", 60, pose_idle)
    make_action(arm_obj, "Walk", 32, pose_walk)
    make_action(arm_obj, "Run", 20, pose_run)
    make_action(arm_obj, "Jump", 24, pose_jump)
    make_action(arm_obj, "Sit", 48, pose_sit)
    make_action(arm_obj, "Climb", 28, pose_climb)
    make_action(arm_obj, "ClimbDown", 28, pose_climb_down)
    make_action(arm_obj, "ClimbIdle", 60, pose_climb_idle)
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
        export_optimize_animation_size=True,
        export_skins=True,
        export_def_bones=True,
        export_rest_position_armature=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )


def _srgb_hex_to_linear(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    vals = []
    for idx in (0, 2, 4):
        c = int(h[idx : idx + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], 1.0)


def render_studio_shot(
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
        bg.inputs["Strength"].default_value = 0.90

    key_data = bpy.data.lights.new("StudioKey", type="AREA")
    key_data.energy = 52.0
    key_data.size = 3.4
    key_data.color = (1.0, 0.941, 0.886)
    key = bpy.data.objects.new("StudioKey", key_data)
    key.location = Vector((1.55, 2.25, 2.15))
    key.rotation_euler = (Vector((0.0, 0.0, 1.45)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key)

    fill_data = bpy.data.lights.new("StudioFill", type="AREA")
    fill_data.energy = 36.0
    fill_data.size = 3.6
    fill_data.color = (0.522, 0.659, 0.941)
    fill = bpy.data.objects.new("StudioFill", fill_data)
    fill.location = Vector((-1.80, 2.15, 1.65))
    fill.rotation_euler = (Vector((0.0, 0.0, 1.38)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill)

    rim_data = bpy.data.lights.new("StudioRim", type="AREA")
    rim_data.energy = 105.0
    rim_data.size = 1.8
    rim_data.color = (0.659, 0.831, 1.0)
    rim = bpy.data.objects.new("StudioRim", rim_data)
    rim.location = Vector((-1.40, -1.65, 2.05))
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
    scene.cycles.samples = 48 if res_x <= 512 else 36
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


def process_hero(cfg: dict) -> None:
    mesh_obj = import_and_optimize_mesh(cfg)
    arm_obj = build_armature(cfg)
    compute_clean_core_weights(mesh_obj, arm_obj, cfg)
    apply_relaxed_rest_pose(mesh_obj, arm_obj, cfg)
    author_animations(arm_obj)
    export_glb(cfg["output"])

    max_inf = max(len(v.groups) for v in mesh_obj.data.vertices)
    if max_inf > 4:
        raise RuntimeError(f"{cfg['id']}: Exceeded 4 bone influences/vert: {max_inf}")
    zs = [v.co.z for v in mesh_obj.data.vertices]
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    sz_mb = os.path.getsize(cfg["output"]) / (1024.0 * 1024.0)
    print(
        f"[{cfg['id'].upper()} RIG OK] out={cfg['output']} size={sz_mb:.2f}MB "
        f"bones={len(arm_obj.data.bones)} max_inf={max_inf} "
        f"verts={len(mesh_obj.data.vertices)} tris={tris} "
        f"min_z={min(zs):.4f} max_z={max(zs):.4f} height={max(zs)-min(zs):.4f} "
        f"actions={[a.name for a in bpy.data.actions]}"
    )

    # Render 1280x720 LobbyPose preview (full hero body from feet to head on #091124 studio backdrop)
    render_studio_shot(
        arm_obj=arm_obj,
        action_name="LobbyPose",
        frame=30,
        out_png=cfg["lobby_preview"],
        res_x=1280,
        res_y=720,
        cam_loc=Vector((0.04, 3.85, 1.04)),
        target=Vector((0.04, 0.0, 1.00)),
        fov_deg=34.0,
        bg_hex="#091124",
    )

    # Render 256x256 Portrait (#14182B dark background, collarbone to top of head)
    render_studio_shot(
        arm_obj=arm_obj,
        action_name="LobbyPose",
        frame=30,
        out_png=cfg["portrait"],
        res_x=256,
        res_y=256,
        cam_loc=Vector((0.02, 1.32, cfg["portrait_cam_z"])),
        target=Vector((0.02, 0.02, cfg["portrait_tgt_z"])),
        fov_deg=cfg["portrait_fov"],
        bg_hex="#14182B",
    )
    print(f"[{cfg['id'].upper()} PREVIEWS OK] {cfg['lobby_preview']}, {cfg['portrait']}")


def main():
    for cfg in HERO_CONFIGS:
        process_hero(cfg)


if __name__ == "__main__":
    main()
