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
        "front_run_preview": "previews/hero_slot02_front_run.png",
        "back_clean_preview": "previews/hero_slot02_back_clean.png",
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
        "shoulder_y": -0.024,
        "shoulder_z": 1.430,
        "elbow_x": 0.370,
        "elbow_y": -0.022,
        "elbow_z": 1.240,
        "wrist_x": 0.490,
        "wrist_y": -0.002,
        "wrist_z": 1.090,
        "hand_tip_x": 0.565,
        "hand_tip_y": -0.005,
        "hand_tip_z": 1.005,
        "arm_y": -0.015,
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
        "front_run_preview": "previews/hero_slot03_front_run.png",
        "back_clean_preview": "previews/hero_slot03_back_clean.png",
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
        "shoulder_y": -0.025,
        "shoulder_z": 1.450,
        "elbow_x": 0.370,
        "elbow_y": -0.020,
        "elbow_z": 1.225,
        "wrist_x": 0.455,
        "wrist_y": 0.020,
        "wrist_z": 1.035,
        "hand_tip_x": 0.520,
        "hand_tip_y": 0.028,
        "hand_tip_z": 0.955,
        "arm_y": -0.010,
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
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        sh_y = float(cfg["shoulder_y"])
        el_y = float(cfg["elbow_y"])
        wr_y = float(cfg["wrist_y"])
        ht_y = float(cfg["hand_tip_y"])
        add_bone(
            f"shoulder.{side}",
            (sgn * 0.04, sh_y * 0.5, cfg["shoulder_z"] + 0.01),
            (sgn * cfg["shoulder_x"], sh_y, cfg["shoulder_z"]),
            "chest", False, (0, 1, 0),
        )
        add_bone(
            f"upper_arm.{side}",
            (sgn * cfg["shoulder_x"], sh_y, cfg["shoulder_z"]),
            (sgn * cfg["elbow_x"], el_y, cfg["elbow_z"]),
            f"shoulder.{side}", True, (0, 1, 0),
        )
        add_bone(
            f"forearm.{side}",
            (sgn * cfg["elbow_x"], el_y, cfg["elbow_z"]),
            (sgn * cfg["wrist_x"], wr_y, cfg["wrist_z"]),
            f"upper_arm.{side}", True, (0, 1, 0),
        )
        add_bone(
            f"hand.{side}",
            (sgn * cfg["wrist_x"], wr_y, cfg["wrist_z"]),
            (sgn * cfg["hand_tip_x"], ht_y, cfg["hand_tip_z"]),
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
    Compute smooth, tear-free analytical anatomical skinning weights on a welded
    manifold topology copy across the 19 core humanoid bones (hips <-> thighs,
    spine <-> chest <-> shoulders <-> upper_arm <-> forearm, head <-> neck <-> upper chest/hair),
    followed by 4-pass Laplacian weight smoothing so NO adjacent triangle splits across rigid
    boundaries, then transfer to the UV-preserved mesh (<= 4 bone influences/vertex).
    """
    shadow = mesh_obj.copy()
    shadow.data = mesh_obj.data.copy()
    bpy.context.collection.objects.link(shadow)

    bm = bmesh.new()
    bm.from_mesh(shadow.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bm.to_mesh(shadow.data)
    bm.free()

    bone_names = [b.name for b in arm_obj.data.bones]
    n_s = len(shadow.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_s)]
    for e in shadow.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    def normalize(w: dict[str, float]) -> dict[str, float]:
        tot = sum(w.values())
        if tot <= 1e-6:
            return {}
        return {k: val / tot for k, val in w.items() if val / tot > 1e-4}

    has_skirt = bool(cfg["has_skirt"])
    hip_z = float(cfg["hip_z"])
    neck_z = float(cfg["neck_z"])
    head_z = float(cfg["head_z"])
    spine_z = hip_z + (neck_z - hip_z) * 0.28
    chest_z = hip_z + (neck_z - hip_z) * 0.56
    sh_x = float(cfg["shoulder_x"])

    arm_planes = {}
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        p_sh = Vector((sgn * float(cfg["shoulder_x"]), float(cfg["shoulder_y"]), float(cfg["shoulder_z"])))
        p_el = Vector((sgn * float(cfg["elbow_x"]), float(cfg["elbow_y"]), float(cfg["elbow_z"])))
        p_wr = Vector((sgn * float(cfg["wrist_x"]), float(cfg["wrist_y"]), float(cfg["wrist_z"])))
        p_tip = Vector((sgn * float(cfg["hand_tip_x"]), float(cfg["hand_tip_y"]), float(cfg["hand_tip_z"])))
        n_ua = (p_el - p_sh).normalized()
        n_fa = (p_wr - p_el).normalized()
        n_ha = (p_tip - p_wr).normalized()
        n_el = (n_ua + n_fa).normalized()
        n_wr = (n_fa + n_ha).normalized()
        arm_planes[side] = (p_sh, p_el, p_wr, n_ua, n_el, n_wr)

    def arm_inner_x(zv: float) -> float:
        if zv < 1.08:
            return 0.320
        if zv < 1.26:
            t_z = smooth_step((zv - 1.08) / 0.18)
            return 0.320 * (1.0 - t_z) + 0.210 * t_z
        if zv < 1.40:
            t_z = smooth_step((zv - 1.26) / 0.14)
            return 0.210 * (1.0 - t_z) + (sh_x - 0.025) * t_z
        return sh_x - 0.025

    weights: list[dict[str, float]] = []
    hand_solid_mask: list[bool] = [False] * n_s

    for i, v in enumerate(shadow.data.vertices):
        x = v.co.x
        y = v.co.y
        z = v.co.z
        side = "L" if x < 0.0 else "R"
        in_x = arm_inner_x(z)
        is_bob_hair_edge = (cfg["id"] == "slot02" and z >= 1.56 and abs(x) < 0.225 and y > -0.15)
        w: dict[str, float] = {}

        # 1. Boots & lower legs (strict L/R separation, solid boot sole below z=0.045, smooth knee bend)
        if z < 0.64 and abs(x) < 0.28:
            if z < 0.065:
                w = {f"foot.{side}": 1.0}
            elif z < 0.155:
                t = smooth_step((z - 0.065) / 0.090)
                w = {f"foot.{side}": 1.0 - t, f"shin.{side}": t}
            elif z < 0.44:
                w = {f"shin.{side}": 1.0}
            elif z < 0.56:
                t = smooth_step((z - 0.44) / 0.12)
                w = {f"shin.{side}": 1.0 - t, f"thigh.{side}": t}
            else:
                if has_skirt:
                    t_h = 0.16 * smooth_step((z - 0.58) / 0.06)
                    w = {"hips": t_h, f"thigh.{side}": 1.0 - t_h}
                else:
                    w = {f"thigh.{side}": 1.0}

        # 2. Head, ponytail & neck/collar (solid crown/face/ponytail; smooth head <-> neck <-> chest/bob hair)
        elif (abs(x) < in_x and z >= neck_z - 0.06) or (y < -0.11 and z >= neck_z - 0.02) or is_bob_hair_edge:
            if z >= head_z + 0.01 or (y < -0.11 and z >= neck_z) or (is_bob_hair_edge and z >= head_z - 0.02):
                w = {"head": 1.0}
            elif cfg["id"] == "slot02" and (y < -0.05 or is_bob_hair_edge) and z >= 1.44:
                t_h = smooth_step((z - 1.44) / 0.18)
                w = {
                    "head": 0.35 + 0.65 * t_h,
                    "neck": 0.30 * (1.0 - t_h),
                    "chest": 0.35 * (1.0 - t_h),
                }
            elif z >= neck_z:
                t = smooth_step((z - neck_z) / (head_z + 0.01 - neck_z))
                w = {"neck": 1.0 - t, "head": t}
            else:
                t = smooth_step((z - (neck_z - 0.06)) / 0.06)
                w = {"chest": 1.0 - t, "neck": t}

        # 3. Arms & shoulders (chest <-> shoulder <-> upper_arm <-> forearm <-> hand)
        elif abs(x) >= in_x and 0.85 <= z < head_z + 0.01:
            p_sh, p_el, p_wr, n_ua, n_el, n_wr = arm_planes[side]
            s_el = (v.co - p_el).dot(n_el)
            s_wr = (v.co - p_wr).dot(n_wr)
            s_sh = (v.co - p_sh).dot(n_ua)

            if s_wr >= 0.065:
                w = {f"hand.{side}": 1.0}
                hand_solid_mask[i] = True
            elif s_wr >= -0.035:
                t = smooth_step((s_wr + 0.035) / 0.100)
                w = {f"forearm.{side}": 1.0 - t, f"hand.{side}": t}
            elif s_el >= 0.060:
                w = {f"forearm.{side}": 1.0}
            elif s_el >= -0.060:
                t = smooth_step((s_el + 0.060) / 0.120)
                w = {f"upper_arm.{side}": 1.0 - t, f"forearm.{side}": t}
            else:
                t_armpit = smooth_step((z - 1.27) / 0.11)
                t_ua = smooth_step((s_sh + 0.035) / 0.100)
                t_outer = smooth_step((abs(x) - in_x) / 0.085)
                # Below armpit (t_armpit == 0), upper_arm stays clean without torso/chest contamination
                chest_blend = ((1.0 - t_outer) * 0.55 + (1.0 - t_ua) * (1.0 - t_outer) * 0.25) * t_armpit
                sh_blend = ((1.0 - t_ua) * t_outer + (1.0 - t_outer) * 0.35) * t_armpit
                ua_blend = max(1.0 - t_armpit, t_ua * t_outer)
                w = {
                    "chest": chest_blend,
                    f"shoulder.{side}": sh_blend,
                    f"upper_arm.{side}": ua_blend,
                }
                if z >= neck_z - 0.03 and abs(x) < sh_x + 0.03:
                    w["neck"] = 0.22 * smooth_step((z - (neck_z - 0.03)) / 0.09) * (1.0 - t_outer)

        # 4. Hips, skirt & pelvis (smooth hips <-> thighs across z=0.64..0.96, zero skirt-hem cliff)
        elif 0.64 <= z < 0.96 and abs(x) < in_x:
            if has_skirt:
                t_hips = 0.16 + 0.74 * smooth_step((z - 0.64) / 0.32)
                t_leg = 1.0 - t_hips
                half_w = 0.02 + 0.08 * smooth_step((z - 0.64) / 0.12)
                lr_mix = smooth_step((x + half_w) / (2.0 * half_w))
                w = {
                    "hips": t_hips,
                    "thigh.L": t_leg * (1.0 - lr_mix),
                    "thigh.R": t_leg * lr_mix,
                }
            elif z < 0.80:
                t_hips = 0.25 * smooth_step((z - 0.68) / 0.12)
                w = {"hips": t_hips, f"thigh.{side}": 1.0 - t_hips}
            else:
                t_hips = 0.25 + 0.65 * smooth_step((z - 0.80) / 0.16)
                t_leg = 1.0 - t_hips
                half_w = 0.02 + 0.06 * smooth_step((z - 0.80) / 0.12)
                lr_mix = smooth_step((x + half_w) / (2.0 * half_w))
                w = {
                    "hips": t_hips,
                    "thigh.L": t_leg * (1.0 - lr_mix),
                    "thigh.R": t_leg * lr_mix,
                }

        # 5. Core torso (hips <-> spine <-> chest <-> shoulder)
        else:
            if z < spine_z:
                t = smooth_step((z - 0.96) / max(0.05, spine_z - 0.96))
                w = {"hips": 0.90 * (1.0 - t) + 0.15 * t, "spine": 0.10 * (1.0 - t) + 0.85 * t}
            elif z < chest_z:
                t = smooth_step((z - spine_z) / max(0.05, chest_z - spine_z))
                w = {"spine": 1.0 - t, "chest": t}
            else:
                t_sh = smooth_step((abs(x) - (sh_x - 0.07)) / 0.07) * smooth_step((z - 1.32) / 0.14)
                w = {"chest": 1.0 - 0.35 * t_sh, f"shoulder.{side}": 0.35 * t_sh}

        w = normalize(w)
        top4 = dict(sorted(w.items(), key=lambda it: it[1], reverse=True)[:4])
        weights.append(normalize(top4))

    # 4-pass Laplacian weight smoothing along connected edges so NO adjacent triangle splits across rigid boundaries
    leg_cut = 0.64 if has_skirt else 0.78
    for _ in range(4):
        new_weights: list[dict[str, float]] = []
        for i, v in enumerate(shadow.data.vertices):
            x = v.co.x
            y = v.co.y
            z = v.co.z
            side = "L" if x < 0.0 else "R"
            opp = "R" if side == "L" else "L"

            # Keep core face/crown/ponytail, boot soles, and fingertips solid
            if z >= head_z + 0.03 or (y < -0.12 and z >= 1.60):
                new_weights.append({"head": 1.0})
                continue
            if z < 0.045:
                new_weights.append({f"foot.{side}": 1.0})
                continue
            if hand_solid_mask[i]:
                new_weights.append({f"hand.{side}": 1.0})
                continue

            is_lower_leg = (z < leg_cut and abs(x) < 0.28)
            acc: dict[str, float] = defaultdict(float)
            for k, val in weights[i].items():
                acc[k] += val * 0.62
            nbrs = adj[i]
            if nbrs:
                nw = 0.38 / len(nbrs)
                for nb in nbrs:
                    for k, val in weights[nb].items():
                        # Strict L/R leg barrier only (allows hips <-> thigh smooth transition)
                        if is_lower_leg and k.endswith(f".{opp}"):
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
        export_optimize_animation_size=False,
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
    add_ground: bool = False,
    back_fill: bool = False,
) -> None:
    scene = bpy.context.scene
    act = bpy.data.actions[action_name]
    arm_obj.animation_data_create()
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True
    arm_obj.animation_data.action = act
    scene.frame_set(frame)
    bpy.context.view_layer.update()

    ground = None
    gmat = None
    if add_ground:
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.4, depth=0.02, location=(0.0, 0.0, -0.01))
        ground = bpy.context.active_object
        gmat = bpy.data.materials.new("StudioGround")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.24, 0.28, 0.36, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.88
        ground.data.materials.append(gmat)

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
    rim_data.energy = 120.0 if back_fill else 105.0
    rim_data.size = 2.6 if back_fill else 1.8
    rim_data.color = (0.85, 0.91, 1.0) if back_fill else (0.659, 0.831, 1.0)
    rim = bpy.data.objects.new("StudioRim", rim_data)
    rim.location = Vector((1.20 if back_fill else -1.40, -2.25 if back_fill else -1.65, 2.05))
    rim.rotation_euler = (Vector((0.0, 0.0, 1.25)) - rim.location).to_track_quat("-Z", "Y").to_euler()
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
    if ground is not None:
        bpy.data.objects.remove(ground, do_unlink=True)
    if gmat is not None:
        bpy.data.materials.remove(gmat, do_unlink=True)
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

    # Render front mid-Run preview
    render_studio_shot(
        arm_obj=arm_obj,
        action_name="Run",
        frame=0,
        out_png=cfg["front_run_preview"],
        res_x=960,
        res_y=840,
        cam_loc=Vector((0.0, 2.85, 1.02)),
        target=Vector((0.0, 0.0, 0.96)),
        fov_deg=38.0,
        bg_hex="#182236",
        add_ground=True,
    )

    # Render 180-deg rear mid-Run preview
    render_studio_shot(
        arm_obj=arm_obj,
        action_name="Run",
        frame=0,
        out_png=cfg["back_clean_preview"],
        res_x=960,
        res_y=840,
        cam_loc=Vector((0.0, -2.85, 1.02)),
        target=Vector((0.0, 0.0, 0.96)),
        fov_deg=38.0,
        bg_hex="#182236",
        add_ground=True,
        back_fill=True,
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
    print(
        f"[{cfg['id'].upper()} PREVIEWS OK] {cfg['front_run_preview']}, "
        f"{cfg['back_clean_preview']}, {cfg['lobby_preview']}, {cfg['portrait']}"
    )


def main():
    for cfg in HERO_CONFIGS:
        process_hero(cfg)


if __name__ == "__main__":
    main()
