"""
Headless Blender Python script to generate clean modular 3D blockout geometry
for Zone 1 (Harbour & Cliff Shrine) targeting Godot 4 Mobile Renderer (60 FPS).

Outputs:
  - godot_project/assets/zone01/Harbour_Pier_And_ArchBridge.glb
  - godot_project/assets/zone01/Cliff_Shrine_Building.glb
  - godot_project/assets/zone01/Village_House_Modular.glb
  - godot_project/assets/zone01/Sakura_Tree_Stylized.glb
  - renders/zone01_geo_check.png (4-angle geometry inspection sheet)

Usage:
  blender --background --python scripts/build_zone01_geo.py
"""

import math
import os
import random
import subprocess
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
GLB_OUT_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "zone01")
RENDER_OUT_DIR = os.path.join(PROJECT_ROOT, "renders")
FINAL_RENDER_PATH = os.path.join(RENDER_OUT_DIR, "zone01_geo_check.png")


# ---------------------------------------------------------------------------
# Scene & Material Utilities (Blockout clay/neutral tones only, no shaders)
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def make_blockout_mat(name, rgba, roughness=0.88):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def create_materials():
    return {
        "stone": make_blockout_mat("Mat_Blockout_Stone", (0.56, 0.56, 0.54, 1.0), 0.90),
        "stone_dark": make_blockout_mat("Mat_Blockout_StoneDark", (0.38, 0.39, 0.40, 1.0), 0.92),
        "wood": make_blockout_mat("Mat_Blockout_Wood", (0.44, 0.30, 0.20, 1.0), 0.84),
        "wood_dark": make_blockout_mat("Mat_Blockout_WoodDark", (0.26, 0.18, 0.13, 1.0), 0.85),
        "plaster": make_blockout_mat("Mat_Blockout_Plaster", (0.86, 0.84, 0.79, 1.0), 0.90),
        "roof": make_blockout_mat("Mat_Blockout_RoofTile", (0.20, 0.23, 0.29, 1.0), 0.78),
        "shrine_red": make_blockout_mat("Mat_Blockout_ShrineRed", (0.68, 0.20, 0.16, 1.0), 0.80),
        "gold_trim": make_blockout_mat("Mat_Blockout_Accent", (0.76, 0.62, 0.28, 1.0), 0.55),
        "bark": make_blockout_mat("Mat_Blockout_Bark", (0.32, 0.23, 0.18, 1.0), 0.92),
        "blossom": make_blockout_mat("Mat_Blockout_Sakura", (0.93, 0.68, 0.77, 1.0), 0.88),
        "water": make_blockout_mat("Mat_Ref_Water", (0.32, 0.56, 0.64, 1.0), 0.35),
        "terrain": make_blockout_mat("Mat_Ref_Terrain", (0.42, 0.50, 0.36, 1.0), 0.95),
    }


def link_obj(obj, col, parent=None, mat=None):
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if mat is not None and obj.type == "MESH":
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    return obj


def make_empty(name, col, location=(0, 0, 0)):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.location = location
    col.objects.link(empty)
    return empty


def finish_bmesh(bm, name, col, parent=None, mat=None, smooth=False, edge_split_deg=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col, parent=parent, mat=mat)
    if edge_split_deg is not None:
        mod = obj.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
        mod.split_angle = math.radians(edge_split_deg)
        mod.use_edge_angle = True
    return obj


def add_extruded_rect_strip(bm, center_pts, width_y, height_z):
    """Extrude a continuous rectangular beam along a 3D centerline in X-Z."""
    rings = []
    hy = width_y * 0.5
    hz = height_z * 0.5
    n = len(center_pts)
    for i, pt in enumerate(center_pts):
        p = Vector(pt)
        if i == 0:
            t = (Vector(center_pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(center_pts[i - 1])).normalized()
        else:
            t = (Vector(center_pts[i + 1]) - Vector(center_pts[i - 1])).normalized()
        up = Vector((-t.z, 0.0, t.x)).normalized()
        v0 = bm.verts.new(p + Vector((0, -hy, 0)) - up * hz)
        v1 = bm.verts.new(p + Vector((0, +hy, 0)) - up * hz)
        v2 = bm.verts.new(p + Vector((0, +hy, 0)) + up * hz)
        v3 = bm.verts.new(p + Vector((0, -hy, 0)) + up * hz)
        rings.append([v0, v1, v2, v3])

    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def add_box(bm, center, size, rot_euler=(0, 0, 0)):
    mat = (
        Matrix.Translation(center)
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    )
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_cylinder(bm, p0, p1, r0, r1=None, segments=10, cap_ends=True):
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    vec = v1 - v0
    length = vec.length
    if length < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )


def add_sphere(bm, center, radius, subdivisions=2, scale=(1, 1, 1)):
    mat = Matrix.Translation(center) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius, matrix=mat)


def add_stairs(bm, start_center, width, run_len, total_rise, num_steps, direction="+Y"):
    """Create stepped stone/wood staircase starting at bottom-front edge."""
    step_d = run_len / num_steps
    step_h = total_rise / num_steps
    sx, sy, sz = start_center
    for i in range(num_steps):
        h = (i + 1) * step_h
        if direction == "+Y":
            cx = sx
            cy = sy + (i + 0.5) * step_d
            size = (width, step_d + 0.01, h)
        elif direction == "-Y":
            cx = sx
            cy = sy - (i + 0.5) * step_d
            size = (width, step_d + 0.01, h)
        elif direction == "+X":
            cx = sx + (i + 0.5) * step_d
            cy = sy
            size = (step_d + 0.01, width, h)
        else:  # -X
            cx = sx - (i + 0.5) * step_d
            cy = sy
            size = (step_d + 0.01, width, h)
        add_box(bm, (cx, cy, sz + h * 0.5), size)


def add_curved_roof_shell(
    bm,
    center_xy,
    z_eaves,
    width_x,
    depth_y,
    ridge_height,
    ridge_len_x,
    thickness=0.14,
    nx=14,
    ny=8,
    corner_lift=0.45,
    eave_sag=0.35,
):
    """
    Build a classic stylized East-Asian irimoya/pagoda curved roof shell
    with concave slope sori and upturned eaves corners.
    """
    cx, cy = center_xy
    half_x = width_x * 0.5
    half_y = depth_y * 0.5
    half_rx = ridge_len_x * 0.5

    def eval_roof_z(u, v):
        # u in [-1, 1] along X, v in [-1, 1] along Y
        x = u * half_x
        y = v * half_y
        # Distance from ridge line segment ([-half_rx, half_rx], y=0)
        dx = max(0.0, abs(x) - half_rx)
        dy = abs(y)
        max_dx = max(0.001, half_x - half_rx)
        # Normalized slope parameter t in [0 (ridge), 1 (eaves)]
        tx = dx / max_dx if half_x > half_rx else 0.0
        ty = dy / half_y
        t = min(1.2, math.sqrt(tx * tx * 0.85 + ty * ty) if tx > 0 and ty > 0 else max(tx, ty))
        t_clamped = min(1.0, t)
        # Concave curve: drops fast near ridge, flattens toward eaves
        slope = (1.0 - t_clamped) ** 1.45
        z = z_eaves + ridge_height * slope - eave_sag * math.sin(t_clamped * math.pi) * 0.35
        # Upturned corner flare (sori)
        corner_factor = (abs(u) ** 2.2) * (abs(v) ** 2.2)
        edge_lift = max(abs(u), abs(v)) ** 3.0 * 0.16
        z += corner_lift * corner_factor + edge_lift
        return x + cx, y + cy, z

    top_grid = []
    bot_grid = []
    for i in range(nx + 1):
        u = -1.0 + 2.0 * (i / nx)
        top_row = []
        bot_row = []
        for j in range(ny + 1):
            v = -1.0 + 2.0 * (j / ny)
            px, py, pz = eval_roof_z(u, v)
            top_row.append(bm.verts.new((px, py, pz + thickness * 0.5)))
            bot_row.append(bm.verts.new((px, py, pz - thickness * 0.5)))
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    for i in range(nx):
        for j in range(ny):
            bm.faces.new([top_grid[i][j], top_grid[i + 1][j], top_grid[i + 1][j + 1], top_grid[i][j + 1]])
            bm.faces.new([bot_grid[i][j], bot_grid[i][j + 1], bot_grid[i + 1][j + 1], bot_grid[i + 1][j]])

    # Stitch perimeter rim
    for i in range(nx):
        bm.faces.new([top_grid[i][0], bot_grid[i][0], bot_grid[i + 1][0], top_grid[i + 1][0]])
        bm.faces.new([top_grid[i + 1][ny], bot_grid[i + 1][ny], bot_grid[i][ny], top_grid[i][ny]])
    for j in range(ny):
        bm.faces.new([top_grid[0][j + 1], bot_grid[0][j + 1], bot_grid[0][j], top_grid[0][j]])
        bm.faces.new([top_grid[nx][j], bot_grid[nx][j], bot_grid[nx][j + 1], top_grid[nx][j + 1]])


def add_stone_lantern(bm, base_pos, scale=1.0):
    """Traditional Japanese stone lantern (toro) silhouette."""
    x, y, z = base_pos
    s = scale
    add_box(bm, (x, y, z + 0.10 * s), (0.62 * s, 0.62 * s, 0.20 * s))
    add_cylinder(bm, (x, y, z + 0.20 * s), (x, y, z + 0.95 * s), 0.14 * s, 0.11 * s, segments=6)
    add_box(bm, (x, y, z + 1.03 * s), (0.48 * s, 0.48 * s, 0.16 * s))
    add_box(bm, (x, y, z + 1.28 * s), (0.34 * s, 0.34 * s, 0.34 * s))
    # Umbrella roof
    add_cylinder(bm, (x, y, z + 1.45 * s), (x, y, z + 1.70 * s), 0.46 * s, 0.10 * s, segments=6)
    add_sphere(bm, (x, y, z + 1.77 * s), 0.09 * s, subdivisions=1)


# ---------------------------------------------------------------------------
# 1. Harbour_Pier_And_ArchBridge.glb
# ---------------------------------------------------------------------------

def build_harbour_pier_and_bridge(col, mats):
    """
    Build modular Harbour Pier + Arched Wooden Bridge matching ref 02 & 13.
    Waterline is Z = 0.0. Bridge spans X in [-11, +11], pier extends along +Y on West bank.
    """
    root = make_empty("Harbour_Pier_And_ArchBridge", col)

    def bridge_z(x):
        # Graceful parabolic arch: 3.75m at center apex, 1.55m at X = +-11m abutments
        t = max(-1.0, min(1.0, x / 11.0))
        return 1.55 + 2.20 * (1.0 - t * t)

    # --- A. Bridge Wooden Deck & Plank Camber ---
    bm_deck = bmesh.new()
    n_seg = 32
    half_w = 2.05
    xs = [-11.0 + 22.0 * (i / n_seg) for i in range(n_seg + 1)]
    top_l, top_r, bot_l, bot_r = [], [], [], []
    for x in xs:
        z = bridge_z(x)
        top_l.append(bm_deck.verts.new((x, +half_w, z)))
        top_r.append(bm_deck.verts.new((x, -half_w, z)))
        bot_l.append(bm_deck.verts.new((x, +half_w, z - 0.24)))
        bot_r.append(bm_deck.verts.new((x, -half_w, z - 0.24)))

    for i in range(n_seg):
        bm_deck.faces.new([top_r[i], top_r[i + 1], top_l[i + 1], top_l[i]])
        bm_deck.faces.new([bot_l[i], bot_l[i + 1], bot_r[i + 1], bot_r[i]])
        bm_deck.faces.new([top_l[i], top_l[i + 1], bot_l[i + 1], bot_l[i]])
        bm_deck.faces.new([bot_r[i], bot_r[i + 1], top_r[i + 1], top_r[i]])
    bm_deck.faces.new([top_l[0], bot_l[0], bot_r[0], top_r[0]])
    bm_deck.faces.new([top_r[-1], bot_r[-1], bot_l[-1], top_l[-1]])

    # Continuous longitudinal side curb beams (no overlapping box seams)
    for side in (-1.0, 1.0):
        y_curb = side * 1.94
        curb_pts = [(x, y_curb, bridge_z(x) + 0.11) for x in xs]
        add_extruded_rect_strip(bm_deck, curb_pts, width_y=0.22, height_z=0.18)

    finish_bmesh(bm_deck, "Bridge_Deck", col, parent=root, mat=mats["wood"])

    # --- B. Under-Arch Ribs, Cross Beams & Timber Piers ---
    bm_struct = bmesh.new()
    # Continuous arched under-ribs
    for y_rib in (-1.80, -0.75, 0.75, 1.80):
        rib_pts = [(x, y_rib, bridge_z(x) - 0.38) for x in xs]
        add_extruded_rect_strip(bm_struct, rib_pts, width_y=0.22, height_z=0.30)

    # Lower curved strainer arch under center span & side spans
    def add_sub_arch(x_start, x_end, z_base, z_peak, steps=12):
        sxs = [x_start + (x_end - x_start) * (i / steps) for i in range(steps + 1)]
        for y_rib in (-1.78, 1.78):
            pts = []
            for x in sxs:
                u = (x - 0.5 * (x_start + x_end)) / (0.5 * (x_end - x_start))
                z = z_base + (z_peak - z_base) * (1.0 - u * u)
                pts.append((x, y_rib, z))
            add_extruded_rect_strip(bm_struct, pts, width_y=0.18, height_z=0.24)

    add_sub_arch(-4.8, 4.8, 1.45, 3.15, steps=14)
    add_sub_arch(-10.6, -4.8, 0.80, 1.95, steps=8)
    add_sub_arch(4.8, 10.6, 0.80, 1.95, steps=8)

    # Vertical timber support piers at X = -4.8 and +4.8 sitting on stone footings
    bm_stone = bmesh.new()
    for px in (-4.8, 4.8):
        z_top = bridge_z(px) - 0.18
        for py in (-1.78, 1.78):
            # Timber column above stone base
            add_box(bm_struct, (px, py, 0.5 * (0.65 + z_top)), (0.34, 0.34, z_top - 0.65))
            # Tapered octagonal stone piling down into water
            add_cylinder(bm_stone, (px, py, -1.3), (px, py, 0.68), 0.44, 0.30, segments=8)
            add_box(bm_stone, (px, py, 0.68), (0.66, 0.66, 0.16))
        # Horizontal tie beams between left/right columns
        add_box(bm_struct, (px, 0.0, 0.95), (0.24, 3.70, 0.26))
        add_box(bm_struct, (px, 0.0, 2.25), (0.24, 3.70, 0.24))

    # West Stone Quay Abutment & Stairs (X = -14.2 to -11.0, Y = -2.2 to +11.4)
    add_box(bm_stone, (-12.6, 0.0, 0.20), (3.2, 4.4, 2.70))
    add_stairs(bm_stone, (-13.6, 0.0, 0.95), 3.6, 2.6, 0.60, 5, direction="+X")
    # Sloped stone parapet cheeks flanking bridge entrance stairs
    for side in (-1.0, 1.0):
        add_box(bm_stone, (-12.3, side * 1.98, 1.55), (2.7, 0.36, 0.95), (0, -0.22, 0))
    # East cliff abutment base block (X = +10.5 to +11.6)
    add_box(bm_stone, (11.1, 0.0, 0.25), (1.3, 4.4, 2.60))

    # --- C. Ornate Bridge Railings & Giboshi Finials ---
    n_posts = 12
    post_xs = [-11.0 + 22.0 * (i / n_posts) for i in range(n_posts + 1)]
    for side in (-1.0, 1.0):
        ry = side * 1.94
        for px in post_xs:
            pz = bridge_z(px)
            add_box(bm_struct, (px, ry, pz + 0.54), (0.14, 0.14, 1.08))
            add_box(bm_struct, (px, ry, pz + 1.08), (0.19, 0.19, 0.06))
            add_sphere(bm_struct, (px, ry, pz + 1.19), 0.08, subdivisions=2, scale=(1, 1, 1.25))

        # Continuous curved top & mid rails + balusters
        top_rail_pts = [(x, ry, bridge_z(x) + 0.94) for x in xs]
        mid_rail_pts = [(x, ry, bridge_z(x) + 0.50) for x in xs]
        add_extruded_rect_strip(bm_struct, top_rail_pts, width_y=0.12, height_z=0.10)
        add_extruded_rect_strip(bm_struct, mid_rail_pts, width_y=0.08, height_z=0.07)
        for b_i in range(1, n_seg * 2):
            bx = -11.0 + 22.0 * (b_i / (n_seg * 2))
            if min(abs(bx - px) for px in post_xs) > 0.25:
                bz = bridge_z(bx)
                add_box(bm_struct, (bx, ry, bz + 0.50), (0.055, 0.055, 0.84))

    # Decorative triangular bridge boss shields at apex & piers
    bm_accent = bmesh.new()
    for bx in (-4.8, 0.0, 4.8):
        bz = bridge_z(bx) - 0.34
        for side in (-1.0, 1.0):
            add_box(bm_accent, (bx, side * 1.91, bz), (0.65, 0.08, 0.45), (0, 0.785, 0))

    # --- D. Harbour Quay Wall & Wooden Pier with Finger Spur ---
    # Stone quay extending along +Y (Y = +2.2 to +11.6)
    add_box(bm_stone, (-12.6, 6.9, 0.15), (3.2, 9.4, 2.30))
    add_stairs(bm_stone, (-12.5, 4.6, 0.85), 3.0, 1.6, 0.45, 4, direction="+X")

    bm_pier = bmesh.new()
    # Main boardwalk deck (X = -11.2 to -6.4, Y = +2.6 to +11.4, Z = 0.85)
    add_box(bm_pier, (-8.8, 7.0, 0.80), (4.8, 8.8, 0.16))
    # Finger pier spur jutting out into bay (X = -6.4 to +0.2, Y = +6.8 to +9.6, Z = 0.85)
    add_box(bm_pier, (-3.1, 8.2, 0.80), (6.6, 2.8, 0.16))

    # Pier pilings & cross-stringers
    piling_pts = [
        (-10.5, 3.0), (-10.5, 5.8), (-10.5, 8.6), (-10.5, 11.0),
        (-6.8, 3.0), (-6.8, 5.8), (-6.8, 8.6), (-6.8, 11.0),
        (-4.0, 7.0), (-4.0, 9.4),
        (-1.2, 7.0), (-1.2, 9.4),
        (0.0, 7.0), (0.0, 9.4),
    ]
    for px, py in piling_pts:
        add_cylinder(bm_pier, (px, py, -1.2), (px, py, 0.74), 0.14, 0.13, segments=8)

    # Pier mooring bollards & lantern posts
    for bx, by in [(-6.6, 3.2), (-6.6, 5.4), (-6.6, 10.6), (-3.5, 6.95), (-0.3, 6.95), (-0.3, 9.45)]:
        add_cylinder(bm_pier, (bx, by, 0.86), (bx, by, 1.38), 0.10, 0.09, segments=8)

    for lx, ly, ldir in [(-6.7, 3.8, 1.0), (-1.8, 9.4, -1.0)]:
        add_box(bm_pier, (lx, ly, 2.05), (0.12, 0.12, 2.40))
        add_box(bm_pier, (lx + 0.32 * ldir, ly, 3.15), (0.72, 0.10, 0.10))
        add_box(bm_accent, (lx + 0.56 * ldir, ly, 2.82), (0.24, 0.24, 0.36))

    finish_bmesh(bm_struct, "Bridge_TimberStructure_And_Railings", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_stone, "Bridge_StoneAbutments_And_Pilings", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_pier, "Harbour_Wooden_Pier", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_accent, "Bridge_Pier_Accents", col, parent=root, mat=mats["gold_trim"])

    return root


# ---------------------------------------------------------------------------
# 2. Cliff_Shrine_Building.glb
# ---------------------------------------------------------------------------

def build_cliff_shrine(col, mats):
    """
    Build Cliff Shrine Building matching ref 03 & 06:
    - Stepped stone cliff terrace & 2 flights of stairs + stone lanterns
    - Vermilion Torii / Seal Gate at mid landing
    - Main Shrine Hall with raised engawa veranda, red balustrades, open front doors
    - Interior Stone Seal Altar pedestal
    - Curved Irimoya Pagoda roof with Chigi crossed horns, Katsuogi billets, Kara-hafu porch
    - Small side purification pavilion (Temizuya)
    Local front faces -Y. Origin at bottom center of lower stairs (0,0,0).
    """
    root = make_empty("Cliff_Shrine_Building", col)

    bm_stone = bmesh.new()
    bm_red = bmesh.new()
    bm_wood = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()
    bm_accent = bmesh.new()

    # --- A. Stepped Stone Terrace, Cliffs & Grand Stairs ---
    # Lower stairs: y = -7.6 to -4.0, z = 0.0 to 1.8m
    add_stairs(bm_stone, (0.0, -7.6, 0.0), 4.2, 3.6, 1.8, 10, direction="+Y")
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.35, -5.8, 0.90), (0.50, 3.6, 1.80))
        add_stone_lantern(bm_stone, (side * 2.75, -7.2, 0.0), scale=0.85)

    # Mid landing terrace: y = -4.0 to -1.4, z = 0.0 to 1.8m
    add_box(bm_stone, (0.0, -2.7, 0.90), (6.6, 2.6, 1.80))

    # Upper stairs: y = -1.4 to +2.0, z = 1.8 to 3.6m
    add_stairs(bm_stone, (0.0, -1.4, 1.80), 4.0, 3.4, 1.8, 10, direction="+Y")
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.25, 0.3, 2.70), (0.50, 3.4, 1.80))
        add_stone_lantern(bm_stone, (side * 2.55, 1.7, 3.60), scale=0.88)

    # Main Shrine Stone Terrace Plinth: x in [-7.2, +7.2], y in [+2.0, +11.6], z = 0.0 to 3.6m
    add_box(bm_stone, (0.0, 6.8, 1.80), (14.4, 9.6, 3.60))
    # Stone cliff balustrade fence along front terrace wings & right side
    for sx in (-6.6, -5.2, -3.8, -2.8, 2.8, 3.8, 5.2, 6.6):
        add_box(bm_stone, (sx, 2.20, 4.00), (0.20, 0.20, 0.80))
    add_box(bm_stone, (-4.7, 2.20, 4.28), (4.0, 0.14, 0.12))
    add_box(bm_stone, (4.7, 2.20, 4.28), (4.0, 0.14, 0.12))
    for sy in (3.4, 5.0, 6.6):
        add_box(bm_stone, (6.95, sy, 4.00), (0.20, 0.20, 0.80))
    add_box(bm_stone, (6.95, 4.4, 4.28), (0.14, 4.4, 0.12))

    # --- B. Torii / Seal Gate at Mid Landing (y = -2.65, z = 1.80m) ---
    tz = 1.80
    ty = -2.65
    for side in (-1.0, 1.0):
        # Stone column base (kamebara)
        add_cylinder(bm_stone, (side * 1.90, ty, tz), (side * 1.90, ty, tz + 0.42), 0.28, 0.22, segments=8)
        # Slightly inward-tilted vermilion pillar
        add_cylinder(bm_red, (side * 1.90, ty, tz + 0.40), (side * 1.74, ty, tz + 3.95), 0.19, 0.16, segments=12)

    # Lower nuki tie beam + wedges
    add_box(bm_red, (0.0, ty, tz + 2.98), (4.95, 0.16, 0.22))
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 1.80, ty, tz + 3.12), (0.42, 0.22, 0.10))

    # Central gakuzuka tablet strut
    add_box(bm_red, (0.0, ty, tz + 3.45), (0.36, 0.18, 0.78))
    add_box(bm_accent, (0.0, ty - 0.10, tz + 3.45), (0.32, 0.06, 0.46))

    # Curved upper kasagi lintel + dark roof cap
    n_k = 12
    for i in range(n_k):
        u0 = -1.0 + 2.0 * (i / n_k)
        u1 = -1.0 + 2.0 * ((i + 1) / n_k)
        x0, x1 = u0 * 2.85, u1 * 2.85
        z0 = tz + 3.88 + 0.28 * (u0 * u0)
        z1 = tz + 3.88 + 0.28 * (u1 * u1)
        ang = math.atan2(z1 - z0, x1 - x0)
        seg_l = math.hypot(x1 - x0, z1 - z0) + 0.03
        add_box(bm_red, (0.5 * (x0 + x1), ty, 0.5 * (z0 + z1)), (seg_l, 0.30, 0.22), (0, -ang, 0))
        add_box(bm_roof, (0.5 * (x0 + x1), ty, 0.5 * (z0 + z1) + 0.14), (seg_l + 0.04, 0.38, 0.12), (0, -ang, 0))

    # --- C. Main Shrine Hall (centered at x = 0, y = +6.9, terrace z = 3.60m) ---
    sz = 3.60
    sy = 6.90
    # Raised wooden engawa veranda (9.2m x 7.2m, deck at z = 4.35m)
    add_box(bm_wood, (0.0, sy, sz + 0.68), (9.2, 7.2, 0.16))
    # Under-veranda posts
    for vx in (-4.2, -2.1, 0.0, 2.1, 4.2):
        for vy in (sy - 3.3, sy + 3.3):
            add_box(bm_red, (vx, vy, sz + 0.32), (0.18, 0.18, 0.64))
    # Front wooden entry stairs (width 2.8m, y = 2.45 to 3.30)
    add_stairs(bm_wood, (0.0, 2.40, sz), 2.8, 0.90, 0.72, 4, direction="+Y")
    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 1.48, 2.85, sz + 0.56), (0.14, 1.05, 0.55), (-0.55, 0, 0))

    # Red veranda balustrades (leaving front stair opening [-1.45, +1.45])
    ez = sz + 0.76
    # Front left/right railing segments
    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 3.02, sy - 3.48, ez + 0.52), (3.08, 0.10, 0.09))
        add_box(bm_red, (side * 3.02, sy - 3.48, ez + 0.26), (3.08, 0.07, 0.06))
        for rx in (side * 1.48, side * 2.95, side * 4.48):
            add_box(bm_red, (rx, sy - 3.48, ez + 0.32), (0.13, 0.13, 0.64))
            add_sphere(bm_accent, (rx, sy - 3.48, ez + 0.69), 0.075, subdivisions=1)
        # Side railings
        add_box(bm_red, (side * 4.48, sy, ez + 0.52), (0.10, 6.96, 0.09))
        add_box(bm_red, (side * 4.48, sy, ez + 0.26), (0.07, 6.96, 0.06))
        for ry in (sy - 1.7, sy, sy + 1.7, sy + 3.48):
            add_box(bm_red, (side * 4.48, ry, ez + 0.32), (0.13, 0.13, 0.64))
            add_sphere(bm_accent, (side * 4.48, ry, ez + 0.69), 0.075, subdivisions=1)
    # Back railing
    add_box(bm_red, (0.0, sy + 3.48, ez + 0.52), (9.0, 0.10, 0.09))

    # Shrine Sanctuary Pillars & Walls (width 7.0m, depth 5.4m, height 3.25m)
    # Open front doorway (x in [-1.25, +1.25]) matching ref 03 & 06
    wall_h = 3.25
    wall_z_mid = ez + wall_h * 0.5
    for px in (-3.45, -1.35, 1.35, 3.45):
        for py in (sy - 2.65, sy + 2.65):
            add_cylinder(bm_stone, (px, py, ez), (px, py, ez + 0.18), 0.22, 0.20, segments=8)
            add_cylinder(bm_red, (px, py, ez + 0.18), (px, py, ez + wall_h), 0.17, 0.16, segments=10)
    # Mid side pillars
    for px in (-3.45, 3.45):
        add_cylinder(bm_red, (px, sy, ez + 0.18), (px, sy, ez + wall_h), 0.17, 0.16, segments=10)

    # Front left/right wall wings + upper lintel beam
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 2.40, sy - 2.62, wall_z_mid), (1.95, 0.16, wall_h - 0.2))
        add_box(bm_red, (side * 2.40, sy - 2.60, ez + 1.55), (1.95, 0.22, 0.14))
        # Side walls
        add_box(bm_plaster, (side * 3.42, sy, wall_z_mid), (0.16, 5.10, wall_h - 0.2))
        add_box(bm_red, (side * 3.42, sy, ez + 1.55), (0.22, 5.10, 0.14))
    # Back wall with central open back doorway (ref 06)
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 2.40, sy + 2.62, wall_z_mid), (1.95, 0.16, wall_h - 0.2))
    add_box(bm_red, (0.0, sy - 2.65, ez + wall_h - 0.25), (7.10, 0.26, 0.45))
    add_box(bm_red, (0.0, sy + 2.65, ez + wall_h - 0.25), (7.10, 0.26, 0.45))

    # Open double wooden entrance doors swung outward (ref 06)
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 1.48, sy - 2.15, ez + 1.35), (0.08, 0.95, 2.55))

    # Interior Stone Seal Altar Pedestal (ref 06)
    add_box(bm_stone, (0.0, sy + 0.1, ez + 0.20), (2.2, 2.2, 0.40))
    add_box(bm_stone, (0.0, sy + 0.1, ez + 0.85), (0.95, 0.95, 0.95))
    add_box(bm_accent, (0.0, sy + 0.1, ez + 1.40), (1.25, 1.25, 0.22))

    # --- D. Main Curved Irimoya Pagoda Roof, Chigi Horns & Katsuogi ---
    roof_eaves_z = ez + wall_h + 0.10
    add_curved_roof_shell(
        bm_roof,
        center_xy=(0.0, sy),
        z_eaves=roof_eaves_z,
        width_x=11.6,
        depth_y=9.4,
        ridge_height=3.45,
        ridge_len_x=6.8,
        thickness=0.16,
        nx=16,
        ny=10,
        corner_lift=0.65,
        eave_sag=0.45,
    )
    # Red underside fascia / rafters collar
    add_box(bm_red, (0.0, sy, roof_eaves_z - 0.12), (8.2, 6.2, 0.22))

    # Main ridge beam & upturned onigawara caps
    ridge_z = roof_eaves_z + 3.45 + 0.18
    add_box(bm_roof, (0.0, sy, ridge_z), (7.10, 0.40, 0.34))
    for side in (-1.0, 1.0):
        add_box(bm_accent, (side * 3.55, sy, ridge_z + 0.12), (0.30, 0.48, 0.50), (0, side * 0.22, 0))

    # Signature Chigi Crossed Gable Horns at both ends of ridge (ref 03!)
    for side in (-1.0, 1.0):
        cx = side * 3.05
        for tilt in (-1.0, 1.0):
            add_box(bm_wood, (cx, sy + tilt * 0.42, ridge_z + 0.55), (0.14, 0.16, 1.65), (tilt * 0.52, 0, 0))
            add_box(bm_accent, (cx, sy + tilt * 0.80, ridge_z + 1.22), (0.16, 0.18, 0.22), (tilt * 0.52, 0, 0))

    # Katsuogi horizontal billets along the ridge
    for kx in (-2.0, -1.0, 0.0, 1.0, 2.0):
        add_cylinder(bm_wood, (kx, sy - 0.38, ridge_z + 0.26), (kx, sy + 0.38, ridge_z + 0.26), 0.11, 0.11, segments=8)

    # --- E. Front Curved Kara-hafu Entrance Porch Canopy (ref 03) ---
    porch_y = sy - 3.65
    for side in (-1.0, 1.0):
        add_cylinder(bm_red, (side * 1.45, porch_y - 0.55, ez), (side * 1.45, porch_y - 0.55, ez + 2.85), 0.14, 0.13, segments=10)
    # Undulating kara-hafu arch roof over front steps
    add_curved_roof_shell(
        bm_roof,
        center_xy=(0.0, porch_y),
        z_eaves=ez + 2.75,
        width_x=3.9,
        depth_y=2.3,
        ridge_height=1.15,
        ridge_len_x=0.2,
        thickness=0.12,
        nx=10,
        ny=6,
        corner_lift=0.28,
        eave_sag=0.20,
    )
    add_box(bm_accent, (0.0, porch_y - 0.85, ez + 3.25), (1.4, 0.10, 0.32))
    # Shimenawa sacred rope & front hanging lanterns
    add_cylinder(bm_accent, (-1.2, porch_y - 0.50, ez + 2.42), (1.2, porch_y - 0.50, ez + 2.42), 0.15, 0.15, segments=8)
    for side in (-1.0, 1.0):
        add_cylinder(bm_plaster, (side * 1.15, porch_y - 0.45, ez + 1.95), (side * 1.15, porch_y - 0.45, ez + 2.35), 0.16, 0.16, segments=10)

    # --- F. Side Purification Pavilion (Temizuya, right terrace ref 03) ---
    tx_p, ty_p = 5.15, 4.35
    for dx in (-0.95, 0.95):
        for dy in (-0.75, 0.75):
            add_cylinder(bm_wood, (tx_p + dx, ty_p + dy, sz), (tx_p + dx, ty_p + dy, sz + 2.25), 0.09, 0.09, segments=8)
    add_box(bm_stone, (tx_p, ty_p, sz + 0.42), (1.15, 0.75, 0.65))
    add_curved_roof_shell(
        bm_roof,
        center_xy=(tx_p, ty_p),
        z_eaves=sz + 2.20,
        width_x=2.8,
        depth_y=2.3,
        ridge_height=0.90,
        ridge_len_x=0.8,
        thickness=0.10,
        nx=8,
        ny=6,
        corner_lift=0.24,
        eave_sag=0.15,
    )

    finish_bmesh(bm_stone, "Shrine_Cliff_Terrace_Stairs", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_red, "Shrine_Torii_And_Colonnade", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_wood, "Shrine_Timber_Deck_And_Detail", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_plaster, "Shrine_Walls_And_Lanterns", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_roof, "Shrine_Curved_Pagoda_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_accent, "Shrine_Seal_Altar_And_Trim", col, parent=root, mat=mats["gold_trim"])

    return root


# ---------------------------------------------------------------------------
# 3. Village_House_Modular.glb
# ---------------------------------------------------------------------------

def build_village_house(col, mats):
    """
    Build modular 2-story Japanese Harbour House matching ref 01 & 14:
    - Stone plinth + step
    - Ground floor timber frame, sliding lattice doors, round side window
    - Lower hisashi lean-to eaves + curved entry canopy hood
    - Second floor with front wooden balcony + fanlight gable truss
    - Concave curved gable-front tile roof with ridge & onigawara caps
    Local front faces -Y. Origin at ground center (0,0,0).
    """
    root = make_empty("Village_House_Modular", col)

    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_wood_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()

    # 1. Stone Plinth (8.0m x 7.2m x 0.45m)
    add_box(bm_stone, (0.0, 0.0, 0.225), (8.0, 7.2, 0.45))
    add_box(bm_stone, (-0.8, -3.75, 0.14), (2.4, 0.55, 0.28))

    # 2. Ground Floor (z = 0.45 to 3.15m, 7.4m x 6.4m)
    gz = 0.45
    gh = 2.70
    add_box(bm_plaster, (0.0, 0.0, gz + gh * 0.5), (7.2, 6.2, gh))
    # Corner & bay timber posts
    for px in (-3.65, -1.25, 1.25, 3.65):
        for py in (-3.15, 3.15):
            add_box(bm_wood_dark, (px, py, gz + gh * 0.5), (0.18, 0.18, gh))
    for py in (-1.05, 1.05):
        for px in (-3.65, 3.65):
            add_box(bm_wood_dark, (px, py, gz + gh * 0.5), (0.18, 0.18, gh))

    # Horizontal sill, mid & lintel beams on all 4 facades (360-deg detail)
    for py in (-3.15, 3.15):
        add_box(bm_wood_dark, (0.0, py, gz + 2.58), (7.5, 0.22, 0.18))
        add_box(bm_wood_dark, (0.0, py, gz + 1.05), (7.4, 0.18, 0.10))
    for px in (-3.65, 3.65):
        add_box(bm_wood_dark, (px, 0.0, gz + 2.58), (0.22, 6.5, 0.18))
        add_box(bm_wood_dark, (px, 0.0, gz + 1.05), (0.18, 6.4, 0.10))
        # Side wall lattice windows (matching ref 01 side facades)
        for wy in (-2.05, 0.0, 2.05):
            add_box(bm_wood, (px + (0.06 if px > 0 else -0.06), wy, gz + 1.78), (0.08, 1.35, 1.15))
            for bar in (-0.40, 0.0, 0.40):
                add_box(bm_wood_dark, (px + (0.09 if px > 0 else -0.09), wy + bar, gz + 1.78), (0.04, 0.04, 1.08))
    # Back wall shutter panels
    add_box(bm_wood, (0.0, 3.14, gz + 1.78), (2.2, 0.10, 1.15))

    # Front sliding lattice door panels + circular marumado window accent (ref 01)
    add_box(bm_wood, (-1.20, -3.14, gz + 1.15), (2.35, 0.10, 2.25))
    for gx in (-1.95, -1.45, -0.95, -0.45):
        add_box(bm_wood_dark, (gx, -3.19, gz + 1.15), (0.04, 0.04, 2.15))
    # Circular window frame on right ground bay
    add_cylinder(bm_wood_dark, (2.35, -3.12, gz + 1.50), (2.35, -3.22, gz + 1.50), 0.52, 0.52, segments=14)
    add_cylinder(bm_plaster, (2.35, -3.14, gz + 1.50), (2.35, -3.23, gz + 1.50), 0.42, 0.42, segments=14)

    # 3. Lower Hisashi Lean-to Eaves Roof across front + Curved Entry Awning
    # Sloped lean-to across front (y = -3.15 to -4.35, z = 2.65 to 3.25)
    add_box(bm_roof, (0.0, -3.72, gz + 2.55), (8.2, 1.45, 0.14), (0.34, 0, 0))
    # Front entry arched hood over door (ref 01 right house)
    add_curved_roof_shell(
        bm_roof,
        center_xy=(-1.20, -4.05),
        z_eaves=gz + 2.35,
        width_x=2.6,
        depth_y=1.4,
        ridge_height=0.65,
        ridge_len_x=0.2,
        thickness=0.10,
        nx=8,
        ny=5,
        corner_lift=0.18,
        eave_sag=0.12,
    )
    # Hanging paper lantern on ground shopfront
    add_cylinder(bm_plaster, (0.25, -3.95, gz + 1.85), (0.25, -3.95, gz + 2.25), 0.15, 0.15, segments=10)

    # 4. Upper Floor & Front Balcony (z = 3.15 to 5.55m, 6.2m x 6.0m)
    uz = gz + gh
    uh = 2.35
    add_box(bm_plaster, (0.0, 0.1, uz + uh * 0.5), (6.1, 5.8, uh))
    for px in (-3.05, -1.0, 1.0, 3.05):
        for py in (-2.85, 2.95):
            add_box(bm_wood_dark, (px, py, uz + uh * 0.5), (0.16, 0.16, uh))

    # Projecting front wooden balcony (ref 01 left house: y = -2.85 to -3.85)
    add_box(bm_wood, (0.0, -3.35, uz + 0.08), (6.3, 1.05, 0.14))
    for bx in (-3.05, -1.52, 0.0, 1.52, 3.05):
        add_box(bm_wood_dark, (bx, -3.82, uz + 0.52), (0.10, 0.10, 0.86))
    add_box(bm_wood_dark, (0.0, -3.82, uz + 0.90), (6.2, 0.10, 0.08))
    add_box(bm_wood_dark, (0.0, -3.82, uz + 0.50), (6.2, 0.07, 0.06))
    # Upper sliding shutters
    add_box(bm_wood, (0.0, -2.84, uz + 1.05), (2.4, 0.08, 1.95))

    # 5. Main Gable-Front Curved Tile Roof (ridge runs along Y! Front gable faces -Y)
    # Use curved_roof_shell rotated 90 deg around Z or build parametric Y-ridge roof!
    roof_z = uz + uh - 0.10
    # Build Y-oriented curved gable roof cleanly with bmesh
    nx_r, ny_r = 12, 10
    rw, rd = 8.4, 7.8
    rh = 2.65
    top_g, bot_g = [], []
    for i in range(nx_r + 1):
        u = -1.0 + 2.0 * (i / nx_r)  # across X (slope direction!)
        t_row, b_row = [], []
        for j in range(ny_r + 1):
            v = -1.0 + 2.0 * (j / ny_r)  # along Y (ridge direction)
            px = u * rw * 0.5
            py = v * rd * 0.5
            t = abs(u)
            pz = roof_z + rh * ((1.0 - t) ** 1.38) + 0.34 * (abs(u) ** 2.5) * (0.4 + 0.6 * abs(v) ** 2)
            t_row.append(bm_roof.verts.new((px, py, pz + 0.08)))
            b_row.append(bm_roof.verts.new((px, py, pz - 0.08)))
        top_g.append(t_row)
        bot_g.append(b_row)

    for i in range(nx_r):
        for j in range(ny_r):
            bm_roof.faces.new([top_g[i][j], top_g[i + 1][j], top_g[i + 1][j + 1], top_g[i][j + 1]])
            bm_roof.faces.new([bot_g[i][j], bot_g[i][j + 1], bot_g[i + 1][j + 1], bot_g[i + 1][j]])
    for i in range(nx_r):
        bm_roof.faces.new([top_g[i][0], bot_g[i][0], bot_g[i + 1][0], top_g[i + 1][0]])
        bm_roof.faces.new([top_g[i + 1][ny_r], bot_g[i + 1][ny_r], bot_g[i][ny_r], top_g[i][ny_r]])
    for j in range(ny_r):
        bm_roof.faces.new([top_g[0][j + 1], bot_g[0][j + 1], bot_g[0][j], top_g[0][j]])
        bm_roof.faces.new([top_g[nx_r][j], bot_g[nx_r][j], bot_g[nx_r][j + 1], top_g[nx_r][j + 1]])

    # Subtle tile ridge ribs along slope (low-poly silhouette detail)
    for rx in (-3.2, -2.0, -1.0, 1.0, 2.0, 3.2):
        u = rx / (rw * 0.5)
        tz_r = roof_z + rh * ((1.0 - abs(u)) ** 1.38)
        # Just edge rib markers at eaves
        add_box(bm_roof, (rx, -rd * 0.5 + 0.18, tz_r + 0.14), (0.12, 0.38, 0.10))

    # Gable walls (front & back triangular fill + decorative fanlight truss ref 01)
    for gy in (-2.85, 2.95):
        # Triangular infill via stacked stepped beam + polygon
        v1 = bm_plaster.verts.new((-3.05, gy, roof_z))
        v2 = bm_plaster.verts.new((3.05, gy, roof_z))
        v3 = bm_plaster.verts.new((0.0, gy, roof_z + rh - 0.15))
        bm_plaster.faces.new([v1, v2, v3] if gy < 0 else [v2, v1, v3])
        # Timber gable collar beam & arched fanlight ring
        add_box(bm_wood_dark, (0.0, gy + (0.05 if gy < 0 else -0.05), roof_z + 0.10), (6.2, 0.18, 0.18))
        add_box(bm_wood_dark, (0.0, gy + (0.05 if gy < 0 else -0.05), roof_z + 0.95), (3.4, 0.16, 0.14))
        add_box(bm_wood_dark, (0.0, gy + (0.05 if gy < 0 else -0.05), roof_z + 1.55), (0.18, 0.20, 1.35))

    # Main ridge beam & upturned onigawara horns at front/back gable peaks
    ridge_top_z = roof_z + rh + 0.16
    add_box(bm_roof, (0.0, 0.0, ridge_top_z), (0.34, rd + 0.25, 0.28))
    for end_y in (-rd * 0.5 - 0.05, rd * 0.5 + 0.05):
        add_box(bm_roof, (0.0, end_y, ridge_top_z + 0.16), (0.42, 0.36, 0.44), (-0.25 if end_y < 0 else 0.25, 0, 0))

    finish_bmesh(bm_stone, "House_Stone_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_plaster, "House_Walls_And_Gable", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_wood, "House_Doors_And_BalconyDeck", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_wood_dark, "House_Timber_Framing", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_roof, "House_Curved_Tile_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)

    return root


# ---------------------------------------------------------------------------
# 4. Sakura_Tree_Stylized.glb
# ---------------------------------------------------------------------------

def add_tapered_branch(bm, points, radii, segments=7):
    """Extrude a smooth curved branch tube along 3D polyline points."""
    rings = []
    n = len(points)
    prev_up = Vector((0, 0, 1))
    for i, (pt, rad) in enumerate(zip(points, radii)):
        p = Vector(pt)
        if i == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif i == n - 1:
            tangent = (p - Vector(points[i - 1])).normalized()
        else:
            tangent = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()

        # Frame basis perpendicular to tangent
        if abs(tangent.dot(prev_up)) > 0.94:
            ref = Vector((1, 0, 0))
        else:
            ref = prev_up
        side = tangent.cross(ref).normalized()
        up = side.cross(tangent).normalized()
        prev_up = up

        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * (s / segments)
            offset = (side * math.cos(ang) + up * math.sin(ang)) * rad
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new([r0[s], r0[sn], r1[sn], r1[s]])

    # Cap ends
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def build_sakura_tree(col, mats, seed=42):
    """
    Build Genshin / WuWa stylized Sakura tree:
    - Sweeping gnarled trunk with exposed roots and asymmetric arching boughs
    - Layered cloud-puff blossom canopy clusters (mobile-friendly low-poly)
    """
    rng = random.Random(seed)
    root = make_empty("Sakura_Tree_Stylized", col)

    bm_bark = bmesh.new()
    bm_blossom = bmesh.new()

    # Main sweeping trunk
    trunk_pts = [
        (0.0, 0.0, -0.10),
        (0.10, -0.05, 0.90),
        (0.45, 0.12, 2.00),
        (0.82, 0.25, 3.10),
        (0.95, 0.20, 4.10),
    ]
    trunk_r = [0.46, 0.34, 0.28, 0.22, 0.15]
    add_tapered_branch(bm_bark, trunk_pts, trunk_r, segments=8)

    # Exposed surface roots flaring at base
    for ang_deg in (20, 115, 210, 305):
        a = math.radians(ang_deg)
        r_pts = [
            (0.15 * math.cos(a), 0.15 * math.sin(a), 0.55),
            (0.55 * math.cos(a), 0.55 * math.sin(a), 0.14),
            (0.95 * math.cos(a), 0.95 * math.sin(a), -0.06),
        ]
        add_tapered_branch(bm_bark, r_pts, [0.16, 0.11, 0.05], segments=6)

    # Asymmetric sweeping boughs
    boughs = [
        ([(0.45, 0.12, 2.05), (-0.45, -0.55, 2.85), (-1.65, -1.25, 3.55), (-2.65, -1.65, 4.10)], [0.18, 0.14, 0.09, 0.05]),
        ([(0.75, 0.22, 2.85), (1.75, -0.45, 3.65), (2.75, -0.95, 4.30), (3.45, -1.15, 4.75)], [0.16, 0.12, 0.08, 0.04]),
        ([(0.82, 0.25, 3.15), (0.55, 1.35, 4.05), (0.35, 2.35, 4.80), (0.20, 3.05, 5.25)], [0.15, 0.11, 0.07, 0.04]),
        ([(0.95, 0.20, 4.05), (1.35, 0.95, 5.15), (1.75, 1.45, 5.95)], [0.14, 0.09, 0.04]),
        ([(0.95, 0.20, 4.05), (-0.15, 0.45, 5.10), (-0.95, 0.65, 6.05)], [0.13, 0.09, 0.04]),
    ]
    for pts, rads in boughs:
        add_tapered_branch(bm_bark, pts, rads, segments=6)

    # Stylized fluffy cloud-cluster canopy puffs (overlapping flattened domes)
    cloud_clusters = [
        # (center_xyz, radius, scale_xyz)
        ((-2.40, -1.55, 4.45), 1.45, (1.25, 1.15, 0.68)),
        ((-1.55, -0.85, 4.85), 1.25, (1.20, 1.10, 0.65)),
        ((-3.05, -1.90, 4.05), 1.05, (1.20, 1.10, 0.62)),
        ((3.10, -1.05, 5.05), 1.50, (1.28, 1.18, 0.68)),
        ((2.15, -0.55, 5.35), 1.30, (1.20, 1.10, 0.66)),
        ((3.85, -1.30, 4.65), 1.05, (1.18, 1.12, 0.62)),
        ((0.25, 2.70, 5.55), 1.50, (1.25, 1.20, 0.68)),
        ((0.55, 1.80, 5.85), 1.25, (1.20, 1.15, 0.65)),
        ((1.65, 1.25, 6.35), 1.45, (1.25, 1.18, 0.68)),
        ((-0.75, 0.55, 6.45), 1.55, (1.28, 1.22, 0.70)),
        ((0.50, 0.10, 6.95), 1.55, (1.30, 1.22, 0.72)),
        ((1.15, -0.95, 5.85), 1.15, (1.18, 1.12, 0.66)),
        ((-0.95, -0.35, 5.65), 1.15, (1.18, 1.12, 0.66)),
    ]
    for c_pos, c_rad, c_scale in cloud_clusters:
        # Build deformed puff mesh in temporary bmesh and merge into bm_blossom
        bm_tmp = bmesh.new()
        add_sphere(bm_tmp, (0, 0, 0), c_rad, subdivisions=2, scale=c_scale)
        for v in bm_tmp.verts:
            # Gentle organic billowing offset
            n = 0.08 * math.sin(v.co.x * 2.7 + rng.uniform(0, 0.4)) * math.cos(v.co.y * 2.5)
            v.co += v.co.normalized() * n
            v.co += Vector(c_pos)
        bm_tmp.verts.ensure_lookup_table()
        vert_map = {}
        for v in bm_tmp.verts:
            vert_map[v.index] = bm_blossom.verts.new(v.co)
        for f in bm_tmp.faces:
            bm_blossom.faces.new([vert_map[v.index] for v in f.verts])
        bm_tmp.free()

    finish_bmesh(bm_bark, "Sakura_Trunk_Branches", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_blossom, "Sakura_Blossom_Canopy", col, parent=root, mat=mats["blossom"], smooth=True)

    return root


# ---------------------------------------------------------------------------
# Export & Diorama Staging + 4-Angle Render
# ---------------------------------------------------------------------------

def gather_hierarchy(root_obj):
    objs = [root_obj]
    for child in root_obj.children_recursive:
        objs.append(child)
    return objs


def count_tris(root_obj):
    tris = 0
    verts = 0
    for obj in gather_hierarchy(root_obj):
        if obj.type == "MESH":
            mesh = obj.data
            verts += len(mesh.vertices)
            for poly in mesh.polygons:
                tris += max(1, len(poly.vertices) - 2)
    return verts, tris


def export_asset_glb(root_obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in gather_hierarchy(root_obj):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root_obj

    orig_loc = root_obj.location.copy()
    orig_rot = root_obj.rotation_euler.copy()
    root_obj.location = (0, 0, 0)
    root_obj.rotation_euler = (0, 0, 0)

    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="PLACEHOLDER",
    )

    root_obj.location = orig_loc
    root_obj.rotation_euler = orig_rot
    verts, tris = count_tris(root_obj)
    print(f"[EXPORT] {os.path.basename(filepath)} -> verts={verts}, tris={tris}")


def instance_asset(src_root, name_prefix, col, location=(0, 0, 0), rot_z_deg=0.0, scale=1.0):
    inst_root = make_empty(name_prefix, col, location=location)
    inst_root.rotation_euler = (0, 0, math.radians(rot_z_deg))
    inst_root.scale = (scale, scale, scale)
    for child in src_root.children:
        dup = child.copy()
        dup.name = f"{name_prefix}_{child.name}"
        dup.parent = inst_root
        col.objects.link(dup)
    return inst_root


def build_showcase_environment(col, mats):
    """Minimal water & quay/cliff terrain massing blocks so asset heights & stairs make sense."""
    bm_water = bmesh.new()
    add_box(bm_water, (0.0, 0.0, -0.05), (72.0, 54.0, 0.10))
    finish_bmesh(bm_water, "Ref_WaterPlane", col, mat=mats["water"])

    bm_terrain = bmesh.new()
    # West village harbour ground pad (X = -29 to -11.4, Z = 1.15m)
    add_box(bm_terrain, (-21.0, 0.5, 0.55), (19.0, 32.0, 1.20))
    # East island cliff rock mass supporting bridge landing (Z=1.55) & shrine stairs
    add_box(bm_terrain, (20.2, 4.2, 0.72), (22.0, 26.0, 1.66))
    # Upper cliff rock terrace behind shrine
    add_box(bm_terrain, (23.0, 10.5, 2.50), (14.0, 13.0, 5.20))
    finish_bmesh(bm_terrain, "Ref_GroundAndCliffBase", col, mat=mats["terrain"])


def setup_lighting(col):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("BlockoutWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.80, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    # Crisp directional sun light
    sun_data = bpy.data.lights.new(name="KeySun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(2.5)
    sun_obj = bpy.data.objects.new(name="KeySun", object_data=sun_data)
    sun_obj.rotation_euler = (math.radians(48), math.radians(14), math.radians(-38))
    col.objects.link(sun_obj)


def create_aimed_camera(name, col, location, target, ortho=False, ortho_scale=35.0, lens=35.0):
    cam_data = bpy.data.cameras.new(name)
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    cam_data.clip_end = 300.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    direction = Vector(target) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam_obj)
    return cam_obj


def render_four_angles(cam_specs):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    os.makedirs(RENDER_OUT_DIR, exist_ok=True)
    panel_paths = []
    for label, cam_obj, out_path in cam_specs:
        scene.camera = cam_obj
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        panel_paths.append((label, out_path))
        print(f"[RENDER] {label} -> {out_path}")

    # Composite 2x2 grid with labels into renders/zone01_geo_check.png via ffmpeg
    cmd = [
        "ffmpeg", "-y",
        "-i", panel_paths[0][1],
        "-i", panel_paths[1][1],
        "-i", panel_paths[2][1],
        "-i", panel_paths[3][1],
        "-filter_complex",
        (
            "[0:v]drawtext=text='1. FRONT ELEVATION':x=18:y=16:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=6[v0];"
            "[1:v]drawtext=text='2. SIDE ELEVATION':x=18:y=16:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=6[v1];"
            "[2:v]drawtext=text='3. ISOMETRIC OVERVIEW':x=18:y=16:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=6[v2];"
            "[3:v]drawtext=text='4. PLAYER EYE-LEVEL':x=18:y=16:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=6[v3];"
            "[v0][v1]hstack=inputs=2[top];"
            "[v2][v3]hstack=inputs=2[bot];"
            "[top][bot]vstack=inputs=2[out]"
        ),
        "-map", "[out]",
        FINAL_RENDER_PATH,
    ]
    subprocess.run(cmd, check=True)
    print(f"[COMPOSITE] Saved 4-angle check render to {FINAL_RENDER_PATH}")


def main():
    clear_scene()
    mats = create_materials()

    # Build each modular asset in its own isolated collection
    col_bridge = get_or_create_collection("Asset_Harbour_Pier_And_ArchBridge")
    col_shrine = get_or_create_collection("Asset_Cliff_Shrine_Building")
    col_house = get_or_create_collection("Asset_Village_House_Modular")
    col_sakura = get_or_create_collection("Asset_Sakura_Tree_Stylized")

    bridge_root = build_harbour_pier_and_bridge(col_bridge, mats)
    shrine_root = build_cliff_shrine(col_shrine, mats)
    house_root = build_village_house(col_house, mats)
    sakura_root = build_sakura_tree(col_sakura, mats)

    # Export clean modular GLBs (local pivot at 0,0,0)
    export_asset_glb(bridge_root, os.path.join(GLB_OUT_DIR, "Harbour_Pier_And_ArchBridge.glb"))
    export_asset_glb(shrine_root, os.path.join(GLB_OUT_DIR, "Cliff_Shrine_Building.glb"))
    export_asset_glb(house_root, os.path.join(GLB_OUT_DIR, "Village_House_Modular.glb"))
    export_asset_glb(sakura_root, os.path.join(GLB_OUT_DIR, "Sakura_Tree_Stylized.glb"))

    # Hide individual source collections from render; stage cohesive Zone 1 showcase
    for col in (col_bridge, col_shrine, col_house, col_sakura):
        col.hide_render = True

    col_stage = get_or_create_collection("Zone01_Geo_Showcase")
    build_showcase_environment(col_stage, mats)
    setup_lighting(col_stage)

    # Stage all 4 assets together at proper Zone 1 proportions
    instance_asset(bridge_root, "Show_BridgePier", col_stage, location=(0.0, 0.0, 0.0), rot_z_deg=0.0)
    # Two Village Houses flanking West harbour street (facing +X toward bridge & bay)
    instance_asset(house_root, "Show_House_South", col_stage, location=(-19.2, -5.8, 1.15), rot_z_deg=90.0)
    instance_asset(house_root, "Show_House_North", col_stage, location=(-19.2, +5.8, 1.15), rot_z_deg=90.0)
    # Cliff Shrine on East rocky island overlooking bridge landing
    instance_asset(shrine_root, "Show_CliffShrine", col_stage, location=(15.5, 4.8, 1.55), rot_z_deg=-42.0)
    # Stylized Sakura trees framing village, pier, and shrine
    instance_asset(sakura_root, "Show_Sakura_01", col_stage, location=(-15.5, -10.8, 1.15), rot_z_deg=15.0, scale=1.0)
    instance_asset(sakura_root, "Show_Sakura_02", col_stage, location=(-13.8, +12.6, 1.15), rot_z_deg=110.0, scale=0.95)
    instance_asset(sakura_root, "Show_Sakura_03", col_stage, location=(12.4, +8.2, 1.55), rot_z_deg=-40.0, scale=0.90)
    instance_asset(sakura_root, "Show_Sakura_04", col_stage, location=(23.8, +11.2, 5.10), rot_z_deg=65.0, scale=1.08)

    # Setup 4 inspection cameras: Front, Side, Isometric Overview, Player Eye-Level
    cam_front = create_aimed_camera(
        "Cam_Front", col_stage,
        location=(0.0, -48.0, 7.5),
        target=(0.0, 2.0, 6.0),
        ortho=True, ortho_scale=52.0,
    )
    cam_side = create_aimed_camera(
        "Cam_Side", col_stage,
        location=(-50.0, 2.0, 11.5),
        target=(0.0, 2.0, 7.0),
        ortho=True, ortho_scale=43.0,
    )
    cam_iso = create_aimed_camera(
        "Cam_Isometric", col_stage,
        location=(-29.0, -39.0, 30.0),
        target=(-0.5, 2.5, 4.8),
        ortho=False, lens=29.0,
    )
    cam_eye = create_aimed_camera(
        "Cam_PlayerEye", col_stage,
        location=(-15.6, -0.6, 2.85),
        target=(3.0, 1.8, 4.4),
        ortho=False, lens=26.0,
    )

    tmp_dir = "/tmp/zone01_renders"
    os.makedirs(tmp_dir, exist_ok=True)
    render_four_angles([
        ("Front", cam_front, os.path.join(tmp_dir, "cam_01_front.png")),
        ("Side", cam_side, os.path.join(tmp_dir, "cam_02_side.png")),
        ("Isometric", cam_iso, os.path.join(tmp_dir, "cam_03_iso.png")),
        ("PlayerEye", cam_eye, os.path.join(tmp_dir, "cam_04_eye.png")),
    ])


if __name__ == "__main__":
    main()
