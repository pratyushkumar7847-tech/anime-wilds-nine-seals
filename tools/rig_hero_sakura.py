#!/usr/bin/env python3
"""
Rig, rescale (~1.98 m), relax rest pose, add 11 secondary cloth/hair physics chains (48 bones total),
and bake 9 looping humanoid animations (Idle, Walk, Run, Jump, Sit, Climb, ClimbDown, ClimbIdle, LobbyPose)
for godot_project/assets/characters/hero_sakura_player.glb.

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
    """Create a 19-bone humanoid core armature + 11 secondary physics chains (29 bones = 48 total)."""
    arm_data = bpy.data.armatures.new("HeroArmature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def pt(x: float, y: float, z: float) -> Vector:
        return Vector((x * scale_factor, (y + BASE_Y_CENTER_OFFSET) * scale_factor, z * scale_factor))

    def pt0(x0: float, y0: float, h: float) -> Vector:
        return Vector((x0 * scale_factor, y0 * scale_factor, h * scale_factor))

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

    # Core 19 humanoid bones: Spine chain (upward +Z; roll aligned to -Y so local +X = world +X)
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

    # --- 11 Secondary Physics Chains (29 bones) ---
    # 1-3. Back Hair (3 chains x 3 bones, parented to head)
    add_bone("HairBack_L_1", pt0(-0.120, -0.110, 1.380), pt0(-0.160, -0.180, 1.190), "head", False, (0, -1, 0))
    add_bone("HairBack_L_2", pt0(-0.160, -0.180, 1.190), pt0(-0.200, -0.240, 0.980), "HairBack_L_1", True, (0, -1, 0))
    add_bone("HairBack_L_3", pt0(-0.200, -0.240, 0.980), pt0(-0.200, -0.230, 0.770), "HairBack_L_2", True, (0, -1, 0))

    add_bone("HairBack_C_1", pt0(0.000, -0.120, 1.380), pt0(0.000, -0.210, 1.180), "head", False, (0, -1, 0))
    add_bone("HairBack_C_2", pt0(0.000, -0.210, 1.180), pt0(0.000, -0.310, 0.980), "HairBack_C_1", True, (0, -1, 0))
    add_bone("HairBack_C_3", pt0(0.000, -0.310, 0.980), pt0(0.000, -0.280, 0.780), "HairBack_C_2", True, (0, -1, 0))

    add_bone("HairBack_R_1", pt0(0.120, -0.110, 1.380), pt0(0.160, -0.180, 1.190), "head", False, (0, -1, 0))
    add_bone("HairBack_R_2", pt0(0.160, -0.180, 1.190), pt0(0.200, -0.240, 0.980), "HairBack_R_1", True, (0, -1, 0))
    add_bone("HairBack_R_3", pt0(0.200, -0.240, 0.980), pt0(0.200, -0.230, 0.770), "HairBack_R_2", True, (0, -1, 0))

    # 4-5. Side Hair Locks (2 chains x 2 bones, parented to head)
    add_bone("HairSide_L_1", pt0(-0.085, 0.055, 1.380), pt0(-0.095, 0.068, 1.250), "head", False, (0, 1, 0))
    add_bone("HairSide_L_2", pt0(-0.095, 0.068, 1.250), pt0(-0.102, 0.078, 1.120), "HairSide_L_1", True, (0, 1, 0))

    add_bone("HairSide_R_1", pt0(0.085, 0.055, 1.380), pt0(0.095, 0.068, 1.250), "head", False, (0, 1, 0))
    add_bone("HairSide_R_2", pt0(0.095, 0.068, 1.250), pt0(0.102, 0.078, 1.120), "HairSide_R_1", True, (0, 1, 0))

    # 6-7. Hanging Sleeves (2 chains x 2 bones, parented to forearm.L / forearm.R)
    add_bone("Sleeve_L_1", pt0(-0.245, -0.095, 1.020), pt0(-0.265, -0.155, 0.810), "forearm.L", False, (0, -1, 0))
    add_bone("Sleeve_L_2", pt0(-0.265, -0.155, 0.810), pt0(-0.275, -0.195, 0.580), "Sleeve_L_1", True, (0, -1, 0))

    add_bone("Sleeve_R_1", pt0(0.245, -0.095, 1.020), pt0(0.265, -0.155, 0.810), "forearm.R", False, (0, -1, 0))
    add_bone("Sleeve_R_2", pt0(0.265, -0.155, 0.810), pt0(0.275, -0.195, 0.580), "Sleeve_R_1", True, (0, -1, 0))

    # 8-11. Skirt / Coat-Tails / Ribbons (4 chains x 3 bones, parented to hips)
    add_bone("SkirtFront_1", pt0(0.000, 0.100, 0.790), pt0(0.000, 0.110, 0.710), "hips", False, (0, 1, 0))
    add_bone("SkirtFront_2", pt0(0.000, 0.110, 0.710), pt0(0.000, 0.100, 0.630), "SkirtFront_1", True, (0, 1, 0))
    add_bone("SkirtFront_3", pt0(0.000, 0.100, 0.630), pt0(0.000, 0.080, 0.540), "SkirtFront_2", True, (0, 1, 0))

    add_bone("SkirtBack_1", pt0(0.000, -0.115, 0.800), pt0(0.000, -0.175, 0.620), "hips", False, (0, -1, 0))
    add_bone("SkirtBack_2", pt0(0.000, -0.175, 0.620), pt0(0.000, -0.225, 0.440), "SkirtBack_1", True, (0, -1, 0))
    add_bone("SkirtBack_3", pt0(0.000, -0.225, 0.440), pt0(0.000, -0.265, 0.260), "SkirtBack_2", True, (0, -1, 0))

    add_bone("SkirtLeft_1", pt0(-0.125, 0.015, 0.790), pt0(-0.155, -0.005, 0.700), "hips", False, (0, -1, 0))
    add_bone("SkirtLeft_2", pt0(-0.155, -0.005, 0.700), pt0(-0.175, -0.025, 0.610), "SkirtLeft_1", True, (0, -1, 0))
    add_bone("SkirtLeft_3", pt0(-0.175, -0.025, 0.610), pt0(-0.190, -0.045, 0.510), "SkirtLeft_2", True, (0, -1, 0))

    add_bone("SkirtRight_1", pt0(0.125, 0.015, 0.790), pt0(0.155, -0.005, 0.700), "hips", False, (0, -1, 0))
    add_bone("SkirtRight_2", pt0(0.155, -0.005, 0.700), pt0(0.175, -0.025, 0.610), "SkirtRight_1", True, (0, -1, 0))
    add_bone("SkirtRight_3", pt0(0.175, -0.025, 0.610), pt0(0.190, -0.045, 0.510), "SkirtRight_2", True, (0, -1, 0))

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

    # Extract UV-to-albedo hair mask & topological edge distance on shadow mesh
    # so side hair locks never grab chest/skin vertices.
    n_s = len(shadow.data.vertices)
    adj: list[list[int]] = [[] for _ in range(n_s)]
    for e in shadow.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)

    is_hair_color = [False] * n_s
    if shadow.data.materials and shadow.data.uv_layers.active:
        mat0 = shadow.data.materials[0]
        img = None
        if mat0 and mat0.use_nodes:
            bsdf = mat0.node_tree.nodes.get("Principled BSDF")
            if bsdf and bsdf.inputs["Base Color"].links:
                src_node = bsdf.inputs["Base Color"].links[0].from_node
                if hasattr(src_node, "image"):
                    img = src_node.image
        if img is not None:
            iw, ih = img.size
            px = list(img.pixels)
            uv_data = shadow.data.uv_layers.active.data
            vert_uv: dict[int, tuple[float, float]] = {}
            for poly in shadow.data.polygons:
                for li in poly.loop_indices:
                    vi = shadow.data.loops[li].vertex_index
                    if vi not in vert_uv:
                        uv = uv_data[li].uv
                        vert_uv[vi] = (uv.x, uv.y)
            for vi, (u, v_uv) in vert_uv.items():
                ix = int(max(0, min(iw - 1, (u % 1.0) * iw)))
                iy = int(max(0, min(ih - 1, (v_uv % 1.0) * ih)))
                pidx = (iy * iw + ix) * 4
                r_c, g_c, b_c = px[pidx], px[pidx + 1], px[pidx + 2]
                if r_c < 0.28 and b_c > r_c * 1.15:
                    is_hair_color[vi] = True

    hair_dist = [0 if not is_hair_color[i] else 99 for i in range(n_s)]
    queue = [i for i in range(n_s) if hair_dist[i] == 0]
    head_q = 0
    while head_q < len(queue):
        cur = queue[head_q]
        head_q += 1
        d_next = hair_dist[cur] + 1
        if d_next > 4:
            continue
        for nb in adj[cur]:
            if hair_dist[nb] > d_next:
                hair_dist[nb] = d_next
                queue.append(nb)

    # Extract per-vertex weight dicts on shadow mesh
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

    def chain3_weights(prefix: str, u: float) -> dict[str, float]:
        u = max(0.0, min(1.0, u))
        c1 = max(0.0, 1.0 - abs(u - 0.18) / 0.34)
        c2 = max(0.0, 1.0 - abs(u - 0.52) / 0.34)
        c3 = max(0.0, 1.0 - abs(u - 0.86) / 0.36)
        return normalize({f"{prefix}_1": c1, f"{prefix}_2": c2, f"{prefix}_3": c3})

    # Anatomical domain refinement in normalized (unscaled, centered-Y) coordinates
    for i, v in enumerate(shadow.data.vertices):
        x0 = v.co.x / scale_factor
        y0 = v.co.y / scale_factor
        h = v.co.z / scale_factor
        side = "L" if x0 < 0.0 else "R"
        opp = "R" if side == "L" else "L"
        w = dict(weights[i])

        # 1. Head & crown above neck (100% rigid on head)
        if h >= 1.40:
            w = {"head": 1.0}
        elif h >= 1.33 and y0 >= -0.095 and abs(x0) < 0.14 and not is_hair_color[i]:
            t = smooth_step((h - 1.33) / 0.07)
            w = {"neck": 1.0 - t, "head": t}

        # 2. Front / side hair locks -> bind smoothly to head/chest (zero aggressive secondary tearing)
        elif (1.08 <= h < 1.40 and y0 > 0.005 and 0.04 <= abs(x0) <= 0.205 and hair_dist[i] >= 1):
            t_len = smooth_step((1.37 - h) / 0.26)
            w_head = 0.88 - 0.36 * t_len
            w_chest = 1.0 - w_head
            w = {"head": w_head, "chest": w_chest}

        # 3. Long back hair -> smooth continuous spine chain (head -> neck/chest -> spine)
        #    Catch outer back-hair locks (up to |x0| < 0.36) and hair-colored cape locks so upper_arm NEVER grabs hair!
        elif (y0 < -0.095 and abs(x0) < 0.36 and (0.84 <= h < 1.40 or (0.72 <= h < 0.84 and is_hair_color[i]))) or (is_hair_color[i] and y0 < -0.055 and 0.76 <= h < 1.40):
            t_head = smooth_step((h - 1.16) / 0.22)
            t_spine = smooth_step((1.02 - h) / 0.28)
            w_head = 0.12 + 0.84 * t_head
            w_spine = (1.0 - t_head) * 0.45 * t_spine
            w_chest = max(0.0, 1.0 - w_head - w_spine)
            w_tip = (1.0 - t_head) * 0.04 * smooth_step((1.06 - h) / 0.30)
            w = {
                "head": w_head * (1.0 - w_tip),
                "chest": w_chest * (1.0 - w_tip),
                "spine": w_spine * (1.0 - w_tip),
                "HairBack_C_3": w_tip,
            }

        # 4. Back coat-tails & ribbons (|x0| < 0.205, y0 < -0.085, h < 0.88):
        #    Strictly inner coat-tails behind hips/legs; outer hanging kimono sleeves (|x0| >= 0.205) are handled coherently below!
        elif y0 < -0.085 and h < 0.88 and abs(x0) < 0.205:
            t_hips = 0.65 + 0.30 * smooth_step((h - 0.54) / 0.28)
            t_leg = (1.0 - t_hips) * (1.0 - smooth_step((abs(x0) - 0.11) / 0.08)) * smooth_step((0.72 - h) / 0.18)
            t_spine = max(0.0, 1.0 - t_hips - t_leg)
            lr_mix = smooth_step((x0 + 0.09) / 0.18)
            w_tip = 0.04 * smooth_step((0.68 - h) / 0.36)
            w = {
                "hips": t_hips * (1.0 - w_tip),
                "spine": t_spine * (1.0 - w_tip),
                "thigh.L": t_leg * (1.0 - lr_mix) * (1.0 - w_tip),
                "thigh.R": t_leg * lr_mix * (1.0 - w_tip),
                "SkirtBack_3": w_tip,
            }

        # 5A. Hanging kimono sleeve curtain (|x0| >= 0.205, y0 < -0.060, 0.52 <= h < 1.18):
        #     Keep the ENTIRE hanging sleeve (top-to-bottom, front-to-back) as ONE unified smooth piece
        #     bound to upper_arm.{side} + chest + spine (NEVER forearm/hand or thigh!).
        elif abs(x0) >= 0.205 and y0 < -0.060 and 0.52 <= h < 1.18:
            t_arm = (0.35 + 0.45 * smooth_step((h - 0.62) / 0.44)) * smooth_step((abs(x0) - 0.19) / 0.08)
            t_chest = (1.0 - t_arm) * smooth_step((h - 0.72) / 0.30)
            t_spine = max(0.0, 1.0 - t_arm - t_chest)
            w = {
                f"upper_arm.{side}": t_arm,
                "chest": t_chest,
                "spine": t_spine,
            }

        # 5B. Arms, forearms & hands (front/mid arm zone y0 >= -0.035, plus shoulder cap h >= 1.18)
        elif abs(x0) >= 0.205 and h >= 0.68:
            arm_bones = [f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"]
            cleaned = {k: val for k, val in w.items() if k in arm_bones}
            if not cleaned:
                dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in arm_bones]
                dists.sort(key=lambda it: it[1])
                b0, d0 = dists[0]
                b1, d1 = dists[1]
                cleaned = {b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)}
            cleaned = normalize(cleaned)
            if abs(x0) < 0.255 and h > 1.02:
                t_arm = smooth_step((abs(x0) - 0.205) / 0.05)
                arm_part = {k: val * t_arm for k, val in cleaned.items()}
                arm_part["chest"] = arm_part.get("chest", 0.0) + (1.0 - t_arm) * 0.75
                arm_part[f"shoulder.{side}"] = arm_part.get(f"shoulder.{side}", 0.0) + (1.0 - t_arm) * 0.25
                cleaned = arm_part
            top4 = dict(sorted(cleaned.items(), key=lambda it: it[1], reverse=True)[:4])
            w = top4

        # 6. Front & Side Skirt + Legs/Boots (y0 >= -0.085, |x0| < 0.23, h < 0.82)
        elif y0 >= -0.085 and abs(x0) < 0.23 and h < 0.82:
            allowed_leg = {f"thigh.{side}", f"shin.{side}", f"foot.{side}"}
            if h >= 0.545:
                # Smooth hips -> thigh.L/R blend across centerline |x0| < 0.07 so skirt follows stride smoothly without flaring out
                t_hips = 0.42 + 0.52 * smooth_step((h - 0.55) / 0.22)
                t_leg = 1.0 - t_hips
                lr_mix = smooth_step((x0 + 0.07) / 0.14)  # smooth L->R across center pleat
                w = {
                    "hips": t_hips,
                    "thigh.L": t_leg * (1.0 - lr_mix),
                    "thigh.R": t_leg * lr_mix,
                }
            else:
                # Pure legs/boots below skirt hem: strict L/R separation, 100% rigid foot/heel below h=0.080
                cleaned = {k: val for k, val in w.items() if k in allowed_leg}
                if h < 0.080:
                    cleaned = {f"foot.{side}": 1.0}
                elif h < 0.130:
                    t = smooth_step((h - 0.080) / 0.050)
                    cleaned = {f"foot.{side}": 1.0 - t, f"shin.{side}": t}
                elif not cleaned:
                    dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in allowed_leg]
                    dists.sort(key=lambda it: it[1])
                    b0, d0 = dists[0]
                    b1, d1 = dists[1]
                    cleaned = {b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)}
                w = cleaned

        # 7. Core torso (clean stray limb/foot/secondary weights)
        else:
            for bad in list(w.keys()):
                if bad.startswith(("foot.", "shin.", "hand.", "forearm.", "Hair", "Sleeve", "Skirt")):
                    del w[bad]
                elif bad.endswith(f".{opp}") and abs(x0) > 0.04:
                    del w[bad]

        # Nearest-core-bone fallback if anything ended up empty
        w = normalize(w)
        if not w:
            core_bones = [b for b in bone_names if not b.startswith(("Hair", "Sleeve", "Skirt"))]
            dists = [(b, point_to_segment_dist(v.co, *bone_segs[b])) for b in core_bones]
            dists.sort(key=lambda it: it[1])
            b0, d0 = dists[0]
            b1, d1 = dists[1]
            w = normalize({b0: 1.0 / (d0 * d0 + 1e-5), b1: 1.0 / (d1 * d1 + 1e-5)})

        weights[i] = w

    # Edge-neighbor Laplacian smoothing (3 passes) keeping strict lower-leg L/R barrier & rigid head/torso
    for _ in range(3):
        new_weights: list[dict[str, float]] = []
        for i, v in enumerate(shadow.data.vertices):
            h = v.co.z / scale_factor
            x0 = v.co.x / scale_factor
            y0 = v.co.y / scale_factor
            is_lower_leg = (h < 0.545 and y0 >= -0.085 and abs(x0) < 0.22)
            is_rigid_head = (h >= 1.40)
            is_core_chest = (1.05 <= h < 1.38 and y0 >= -0.06 and abs(x0) < 0.18 and not is_hair_color[i])
            side = "L" if x0 < 0.0 else "R"

            if is_rigid_head:
                new_weights.append({"head": 1.0})
                continue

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
                        if is_core_chest and k.startswith(("Hair", "Sleeve", "Skirt")):
                            continue
                        acc[k] += val * nw
            # Keep top 4 influences (glTF / Godot mobile skinning limit <= 4)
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

    # 2. Walk (32 frames = 1.067s @ 30 fps: crisp female stride, grounded stance foot, zero tiptoeing)
    def pose_walk(pb, u: float):
        a = 2.0 * math.pi * u
        c = math.cos(a)
        s = math.sin(a)
        # Subtle 0.025m pelvis bob: lowest at double-support stride peaks (a=0,pi), highest at mid-stance (a=pi/2,3pi/2)
        bob = -0.025 + 0.025 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 4.5 * c
        set_bone_pose(pb, "hips", (0.0, yaw, 1.8 * c), (0.012 * c, bob, 0.0))
        # Upright graceful torso (+3 deg forward lean)
        set_bone_pose(pb, "spine", (-1.8, -0.45 * yaw, -1.2 * c))
        set_bone_pose(pb, "chest", (-1.2, -0.55 * yaw, -0.8 * c))
        set_bone_pose(pb, "neck", (1.2, 0.0, 0.0))
        set_bone_pose(pb, "head", (1.8, 0.30 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            cp = math.cos(phase)
            sp = math.sin(phase)
            # Front thigh +24 deg (phase=0), back thigh -20 deg (phase=pi)
            thigh_x = 22.0 * cp + 2.0
            # Knee nearly straight (-4 deg) at heel strike & mid-stance, +28 deg flexion on toe-off/pass-through
            sw_raw = max(0.0, -math.sin(phase + 0.14 * math.pi))
            sw = sw_raw * sw_raw * (3.0 - 2.0 * sw_raw)
            st_c = max(0.0, sp) ** 2
            knee_x = -4.0 - 2.0 * st_c - 24.0 * sw

            # Flat grounded stance foot (sole parallel to Z=0), subtle heel strike & toe-off
            heel = max(0.0, cp) ** 2
            toe_off = max(0.0, -cp) ** 2
            desired_world_foot = 4.0 * heel - 10.0 * toe_off
            foot_x = desired_world_foot - (thigh_x + knee_x)

            # Slight outward knee separation (-2 deg) so knees never stick together
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * (-2.0)))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            # Arms lowered beside hips swinging +-16 deg opposite to legs, soft 16 deg elbow bend
            arm_x = -16.0 * cp + 1.0
            elbow_x = 16.0 + 4.0 * max(0.0, -cp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 3.5))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))

    # 3. Run (20 frames = 0.667s @ 30 fps: wide scissor stride, trailing-leg recovery bend, +13 deg lean)
    def pose_run(pb, u: float):
        a = 2.0 * math.pi * u
        c = math.cos(a)
        # Double-frequency flight/absorption bounce
        bob = -0.044 + 0.036 * (0.5 + 0.5 * math.cos(2.0 * a))
        yaw = 7.5 * c
        set_bone_pose(pb, "hips", (-2.0, yaw, 2.2 * c), (0.014 * c, bob, 0.0))
        # +13 deg athletic forward torso lean
        set_bone_pose(pb, "spine", (-7.5, -0.45 * yaw, -1.6 * c))
        set_bone_pose(pb, "chest", (-5.5, -0.55 * yaw, -1.2 * c))
        set_bone_pose(pb, "neck", (5.5, 0.0, 0.0))
        set_bone_pose(pb, "head", (7.0, 0.35 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            cp = math.cos(phase)
            sp = math.sin(phase)
            # Wide clean scissor stride: +42 deg front thigh, -36 deg back thigh
            thigh_x = 39.0 * cp + 3.0
            # Knee bends (+65 deg) ONLY on trailing recovery leg; front leg reaches cleanly forward (-8 deg)
            rec_raw = max(0.0, -math.sin(phase + 0.08 * math.pi))
            rec = rec_raw * rec_raw * (3.0 - 2.0 * rec_raw)
            stance_c = max(0.0, sp) ** 2
            knee_x = -8.0 - 10.0 * stance_c - 57.0 * rec

            heel = max(0.0, cp) ** 2
            toe_off = max(0.0, -cp) ** 2
            desired_world_foot = 4.0 * heel - 16.0 * toe_off
            foot_x = desired_world_foot - (thigh_x + knee_x)

            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * (-2.2)))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            # Lowered arms with 75 deg elbow bend swinging +-38 deg
            arm_x = -38.0 * cp + 2.0
            elbow_x = 75.0 + 8.0 * max(0.0, cp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * 3.0))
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

    # 6. Climb (28 frames = 0.933s Electrolux-style commanding royal ascent)
    def pose_climb(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        # Smooth upward pelvis drive on each authoritative step plant
        bob = 0.008 + 0.026 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 5.0 * s
        set_bone_pose(pb, "hips", (-1.5, yaw, 2.2 * s), (0.010 * s, bob, 0.0))
        # Proud composed torso (+6 deg chest/spine lift: upright royal bearing, never hunched)
        set_bone_pose(pb, "spine", (2.5, -0.45 * yaw, -1.6 * s))
        set_bone_pose(pb, "chest", (3.5, -0.55 * yaw, -1.2 * s))
        set_bone_pose(pb, "neck", (-2.0, 0.0, 0.0))
        set_bone_pose(pb, "head", (-1.5, 0.25 * yaw, 0.0))

        for side, sgn, phase in (("L", -1.0, a), ("R", 1.0, a + math.pi)):
            sp = math.sin(phase)
            cp = math.cos(phase)
            # Deliberate high alternating knee lift (+44 deg hip, -64 deg knee) clearing risers cleanly
            thigh_x = 20.0 + 24.0 * sp
            knee_x = -16.0 - 48.0 * max(0.0, sp) - 10.0 * max(0.0, -cp)
            # Authoritative flat-foot step planting
            foot_x = -0.45 * thigh_x - 0.45 * knee_x - 2.0
            set_bone_pose(pb, f"thigh.{side}", (thigh_x, 0.0, sgn * 1.8))
            set_bone_pose(pb, f"shin.{side}", (knee_x, 0.0, 0.0))
            set_bone_pose(pb, f"foot.{side}", (foot_x, 0.0, 0.0))

            # Graceful poised opposite arm swing
            arm_x = -18.0 * sp - 2.0
            elbow_x = 22.0 + 12.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * (-5.5)))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))
            set_bone_pose(pb, f"hand.{side}", (4.0, 0.0, sgn * (-3.0)))

    # 7. ClimbDown (28 frames = 0.933s balanced regal descent)
    def pose_climb_down(pb, u: float):
        a = 2.0 * math.pi * u
        s = math.sin(a)
        c = math.cos(a)
        bob = -0.014 + 0.020 * (0.5 - 0.5 * math.cos(2.0 * a))
        yaw = 4.2 * s
        set_bone_pose(pb, "hips", (1.5, yaw, 1.8 * s), (0.008 * s, bob, 0.0))
        # Balanced regal descent (-3 deg pitch)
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

            # Poised balanced arms
            arm_x = -12.0 * sp - 3.0
            elbow_x = 24.0 + 10.0 * max(0.0, -sp)
            set_bone_pose(pb, f"upper_arm.{side}", (arm_x, 0.0, sgn * (-7.5)))
            set_bone_pose(pb, f"forearm.{side}", (elbow_x, 0.0, 0.0))
            set_bone_pose(pb, f"hand.{side}", (5.0, 0.0, sgn * (-4.0)))

    # 8. ClimbIdle (60 frames = 2.0s poised staggered mid-stair stance)
    def pose_climb_idle(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)
        b2 = math.sin(a * 0.5 + 0.3)
        set_bone_pose(pb, "hips", (-1.0, 6.0, 1.5), (0.004 * b, -0.015 + 0.004 * b, 0.0))
        set_bone_pose(pb, "spine", (2.0 + 0.8 * b, -2.0, -0.8 + 0.4 * b2))
        set_bone_pose(pb, "chest", (3.0 + 0.9 * b, -2.0, -0.6 - 0.4 * b2))
        set_bone_pose(pb, "neck", (-1.5 - 0.4 * b, -1.0, 0.0))
        set_bone_pose(pb, "head", (-1.2 - 0.5 * b, -1.0 + 1.0 * b2, 0.6 * math.cos(a)))

        # Staggered mid-stair stance: left foot planted on upper step, right foot braced behind
        set_bone_pose(pb, "thigh.L", (24.0, 0.0, -2.0))
        set_bone_pose(pb, "shin.L", (-36.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (12.0, 0.0, 0.0))

        set_bone_pose(pb, "thigh.R", (-6.0, 0.0, 2.5))
        set_bone_pose(pb, "shin.R", (-12.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (18.0, 0.0, 0.0))

        set_bone_pose(pb, "upper_arm.L", (-4.0 + 1.2 * b, 0.0, 6.5))
        set_bone_pose(pb, "forearm.L", (22.0 + 1.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "hand.L", (4.0, 0.0, 4.0))

        set_bone_pose(pb, "upper_arm.R", (6.0 + 1.2 * b, 0.0, -7.0))
        set_bone_pose(pb, "forearm.R", (16.0 + 1.5 * b, 0.0, 0.0))
        set_bone_pose(pb, "hand.R", (4.0, 0.0, -4.0))

    # 7. LobbyPose (120 frames = 4.0s exact 3/4 Changli contrapposto + gentle breeze)
    def pose_lobby(pb, u: float):
        a = 2.0 * math.pi * u
        b = math.sin(a)                  # 4.0s chest breathing
        w0 = math.sin(a + 0.45)          # lower body / hip breeze wave
        w1 = math.sin(a - 0.35)          # torso wave
        w2 = math.sin(a - 0.95)          # shoulder / chest wave
        w3 = math.sin(a - 1.55)          # forearm / sleeve / head wave
        w4 = math.sin(2.0 * a - 0.60)    # subtle secondary shimmer

        # Root/Pelvis: 3/4 body turn (26 deg yaw so right side .R is closer to camera)
        set_bone_pose(
            pb,
            "hips",
            (-0.8 + 0.3 * b, 26.0 + 0.5 * w0, 3.2 + 0.4 * w0),
            (0.032 + 0.003 * w0, -0.004 + 0.003 * b, 0.0),
        )
        # Spine / Chest: counter-twist -5 deg back toward camera, proud chest lift (+3 deg pitch)
        set_bone_pose(pb, "spine", (1.2 + 0.7 * b, -2.5 + 0.3 * w1, -1.4 + 0.3 * w1))
        set_bone_pose(pb, "chest", (3.0 + 0.7 * b, -2.5 + 0.3 * w2, -1.0 + 0.3 * w2))
        # Neck & Head: counter-rotate -21 deg back toward camera (26 - 5 - 21 = 0 deg facing player)
        set_bone_pose(pb, "neck", (-1.4 - 0.3 * b, -4.5 + 0.3 * w2, 0.6 + 0.2 * w3))
        set_bone_pose(
            pb,
            "head",
            (-4.0 - 0.5 * b + 0.3 * w3, -16.5 + 0.6 * w3, -2.6 + 0.4 * math.cos(a - 1.2) + 0.2 * w4),
        )

        # Legs: weight-bearing right leg (.R, viewer's left) straight & grounded;
        # left leg (.L, viewer's right) relaxed with knee softly bent 8 deg
        set_bone_pose(pb, "thigh.R", (-0.5, 2.0, -2.0))
        set_bone_pose(pb, "shin.R", (-1.0, 0.0, 0.0))
        set_bone_pose(pb, "foot.R", (1.5, -2.0, 0.0))

        set_bone_pose(pb, "thigh.L", (5.0 + 0.3 * w0, -9.0, 2.5))
        set_bone_pose(pb, "shin.L", (-7.5 - 0.3 * w0, 0.0, 0.0))
        set_bone_pose(pb, "foot.L", (2.5, -5.0, 0.0))

        # Right Arm (.R, viewer's left): lowered INWARD (+rz on .R) so arm hangs gracefully along right thigh
        # with clean gap from skirt (zero clipping), soft 10 deg elbow bend.
        set_bone_pose(pb, "shoulder.R", (0.5 + 0.4 * b, 0.0, 0.5 + 0.3 * w2))
        set_bone_pose(pb, "upper_arm.R", (-2.0 + 0.7 * b, 1.5, 2.0 + 0.5 * w2))
        set_bone_pose(pb, "forearm.R", (10.0 + 0.9 * b + 0.6 * w3, -1.5, -2.5 + 0.4 * w3))
        set_bone_pose(pb, "hand.R", (3.0 + 0.8 * w3 + 0.3 * w4, -3.0, -4.0 + 0.5 * w3))

        # Left Arm (.L, viewer's right): lowered INWARD (-rz on .L) and 14 deg BACKWARD (-14 rx)
        # with soft 18 deg elbow bend for poised Changli diagonal silhouette (NO A-pose!).
        set_bone_pose(pb, "shoulder.L", (-1.0 + 0.4 * b, 0.0, -1.5 - 0.3 * w2))
        set_bone_pose(pb, "upper_arm.L", (-14.0 + 0.8 * b + 0.5 * w2, -4.0, -2.5 - 0.6 * w2))
        set_bone_pose(pb, "forearm.L", (18.0 + 1.0 * b + 0.7 * w3, 4.0, -1.5 + 0.5 * w3))
        set_bone_pose(pb, "hand.L", (-4.0 + 1.0 * w3 + 0.3 * w4, 4.0, 4.0 + 0.6 * w3))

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
    add_ground: bool = False,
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
        bg.inputs["Strength"].default_value = 0.85

    # 1. Soft front-left 35 deg key light (#FFF0E2, zero harsh washout on face)
    key_data = bpy.data.lights.new("StudioKey", type="AREA")
    key_data.energy = 46.0
    key_data.size = 3.4
    key_data.color = (1.0, 0.941, 0.886)  # #FFF0E2
    key = bpy.data.objects.new("StudioKey", key_data)
    key.location = Vector((1.55, 2.25, 2.15))  # front-left (viewer's left = +X in Blender)
    key.rotation_euler = (Vector((0.0, 0.0, 1.45)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key)

    # 2. Soft cool shadow fill light (#85A8F0) from front-right
    fill_data = bpy.data.lights.new("StudioFill", type="AREA")
    fill_data.energy = 32.0
    fill_data.size = 3.6
    fill_data.color = (0.522, 0.659, 0.941)  # #85A8F0
    fill = bpy.data.objects.new("StudioFill", fill_data)
    fill.location = Vector((-1.80, 2.15, 1.65))
    fill.rotation_euler = (Vector((0.0, 0.0, 1.38)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill)

    # 3. Crisp icy-blue rim light (#A8D4FF) from back-right separating hair & shoulders
    rim_data = bpy.data.lights.new("StudioRim", type="AREA")
    rim_data.energy = 98.0
    rim_data.size = 1.8
    rim_data.color = (0.659, 0.831, 1.0)  # #A8D4FF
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
    if ground is not None:
        bpy.data.objects.remove(ground, do_unlink=True)
    if gmat is not None:
        bpy.data.materials.remove(gmat, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)
    arm_obj.animation_data.action = None
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = False


def render_stair_climb_preview(arm_obj: bpy.types.Object, out_png: str) -> None:
    """Render mid-step Climb pose with realistic secondary hair/skirt flow over stone steps."""
    scene = bpy.context.scene
    act = bpy.data.actions["Climb"]
    arm_obj.animation_data_create()
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True
    arm_obj.animation_data.action = act
    scene.frame_set(7)  # peak left-knee high lift (+44 deg hip, +64 deg knee)
    bpy.context.view_layer.update()

    # Apply subtle <= 3.5 deg unified secondary cloth/hair sway in pose mode for preview
    pb = arm_obj.pose.bones
    set_bone_pose(pb, "HairBack_L_1", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_L_2", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_L_3", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_C_1", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_C_2", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_C_3", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_R_1", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_R_2", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "HairBack_R_3", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairSide_L_1", (-1.5, 0.0, 0.0))
    set_bone_pose(pb, "HairSide_L_2", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "HairSide_R_1", (-1.5, 0.0, 0.0))
    set_bone_pose(pb, "HairSide_R_2", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "Sleeve_L_1", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "Sleeve_L_2", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "Sleeve_R_1", (2.0, 0.0, 0.0))
    set_bone_pose(pb, "Sleeve_R_2", (2.5, 0.0, 0.0))
    set_bone_pose(pb, "SkirtFront_1", (2.0, 0.0, 0.0))
    set_bone_pose(pb, "SkirtFront_2", (2.0, 0.0, 0.0))
    set_bone_pose(pb, "SkirtFront_3", (1.5, 0.0, 0.0))
    set_bone_pose(pb, "SkirtBack_1", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "SkirtBack_2", (-2.5, 0.0, 0.0))
    set_bone_pose(pb, "SkirtBack_3", (-2.0, 0.0, 0.0))
    set_bone_pose(pb, "SkirtLeft_1", (0.0, 0.0, 2.0))
    set_bone_pose(pb, "SkirtLeft_2", (0.0, 0.0, 2.0))
    set_bone_pose(pb, "SkirtLeft_3", (0.0, 0.0, 1.5))
    set_bone_pose(pb, "SkirtRight_1", (0.0, 0.0, -2.0))
    set_bone_pose(pb, "SkirtRight_2", (0.0, 0.0, -2.0))
    set_bone_pose(pb, "SkirtRight_3", (0.0, 0.0, -1.5))
    bpy.context.view_layer.update()

    # Build simple stone stair steps under feet for clear visual verification
    stair_objs = []
    smat = bpy.data.materials.new("PreviewStairs")
    smat.use_nodes = True
    bsdf = smat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.34, 0.36, 0.42, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.86
    for i in range(-2, 4):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, i * 0.36, i * 0.18 - 0.09))
        st = bpy.context.active_object
        st.scale = (1.6, 0.38, 0.18)
        st.data.materials.append(smat)
        stair_objs.append(st)

    world = bpy.data.worlds.new("StairPreviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.58, 0.64, 0.74, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    key_data = bpy.data.lights.new("KeyLight", type="AREA")
    key_data.energy = 135.0
    key_data.size = 2.6
    key = bpy.data.objects.new("KeyLight", key_data)
    key.location = (2.1, 2.6, 3.2)
    key.rotation_euler = (Vector((0.0, 0.0, 1.0)) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(key)

    fill_data = bpy.data.lights.new("FillLight", type="AREA")
    fill_data.energy = 60.0
    fill_data.size = 3.0
    fill = bpy.data.objects.new("FillLight", fill_data)
    fill.location = (-2.3, 1.8, 1.9)
    fill.rotation_euler = (Vector((0.0, 0.0, 1.0)) - fill.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(fill)

    cam_data = bpy.data.cameras.new("StairCam")
    cam_data.lens = 42.0
    cam = bpy.data.objects.new("StairCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector((-2.15, 2.35, 1.20))
    cam.rotation_euler = (Vector((0.0, 0.05, 0.96)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 760
    scene.render.resolution_y = 880
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    scene.render.filepath = os.path.abspath(out_png)
    bpy.ops.render.render(write_still=True)

    for tmp in stair_objs + [key, fill, cam]:
        bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.materials.remove(smat, do_unlink=True)
    bpy.data.worlds.remove(world, do_unlink=True)
    clear_pose(arm_obj)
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

    max_inf = max(len(v.groups) for v in mesh_obj.data.vertices)
    if max_inf > 4:
        raise RuntimeError(f"Exceeded 4 bone influences per vertex: max_inf={max_inf}")
    zs = [v.co.z for v in mesh_obj.data.vertices]
    tris = sum(len(p.vertices) - 2 for p in mesh_obj.data.polygons)
    print(f"[HERO RIG OK] out={args.output} bones={len(arm_obj.data.bones)} max_inf={max_inf} "
          f"verts={len(mesh_obj.data.vertices)} tris={tris} "
          f"min_z={min(zs):.4f} max_z={max(zs):.4f} height={max(zs)-min(zs):.4f} "
          f"actions={[a.name for a in bpy.data.actions]}")

    if args.render_previews:
        os.makedirs("previews", exist_ok=True)
        # 1. Side profile mid-stride of Walk (previews/hero_walk_side.png)
        render_lobby_studio_shot(
            arm_obj=arm_obj,
            action_name="Walk",
            frame=0,
            out_png="previews/hero_walk_side.png",
            res_x=960,
            res_y=840,
            cam_loc=Vector((2.85, 0.0, 0.98)),
            target=Vector((0.0, 0.0, 0.94)),
            fov_deg=38.0,
            bg_hex="#182236",
            add_ground=True,
        )
        # 2. Front lobby view (previews/hero_lobby_pose.png)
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
        # 3. 180-deg rear view during Run peak stride (previews/hero_back_clean.png)
        render_lobby_studio_shot(
            arm_obj=arm_obj,
            action_name="Run",
            frame=0,
            out_png="previews/hero_back_clean.png",
            res_x=960,
            res_y=840,
            cam_loc=Vector((0.0, -2.85, 1.02)),
            target=Vector((0.0, 0.0, 0.96)),
            fov_deg=38.0,
            bg_hex="#182236",
            add_ground=True,
        )
        # 4. Crisp 256x256 character portrait thumbnail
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
        print("[PREVIEWS OK] rendered previews/hero_walk_side.png, previews/hero_lobby_pose.png, previews/hero_back_clean.png, and godot_project/assets/ui/hero_sakura_portrait.png")


if __name__ == "__main__":
    main()
