"""
Reusable UV-mapped, painterly-textured 3D architectural & prop builders
for Zone 1 (Sakura Harbour) in Blender 5.0 -> Godot 4 Mobile Renderer.
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler


# ---------------------------------------------------------------------------
# Painterly Material & Triplanar UV Helpers
# ---------------------------------------------------------------------------

def make_empty(name, col, location=(0, 0, 0), rot_z_deg=0.0):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.location = location
    empty.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    col.objects.link(empty)
    return empty


def load_painterly_materials(tex_dir):
    """Create Blender PBR materials backed by our procedural painterly PNG textures."""
    specs = {
        "wood": ("tex_wood_warm.png", 0.80, 0.0, None, 0.0),
        "wood_dark": ("tex_wood_dark.png", 0.82, 0.0, None, 0.0),
        "shrine_red": ("tex_shrine_crimson.png", 0.58, 0.05, None, 0.0),
        "roof": ("tex_roof_slate.png", 0.72, 0.08, None, 0.0),
        "plaster": ("tex_plaster_cream.png", 0.90, 0.0, None, 0.0),
        "stone": ("tex_cobblestone.png", 0.88, 0.0, None, 0.0),
        "cliff": ("tex_cliff_rock.png", 0.92, 0.0, None, 0.0),
        "grass": ("tex_grass_meadow.png", 0.94, 0.0, None, 0.0),
        "sand": ("tex_sand_shore.png", 0.92, 0.0, None, 0.0),
        "blossom": ("tex_sakura_petal.png", 0.85, 0.0, (0.98, 0.72, 0.82, 1.0), 0.12),
        "gold": ("tex_gold_trim.png", 0.36, 0.75, None, 0.0),
        "tatami": ("tex_tatami.png", 0.88, 0.0, None, 0.0),
        "seal_rune": ("tex_seal_rune.png", 0.35, 0.15, (0.25, 0.92, 1.0, 1.0), 2.4),
    }

    mats = {}
    for key, (fname, rough, metal, em_col, em_str) in specs.items():
        mat_name = f"Mat_Z01_{key}"
        if mat_name in bpy.data.materials:
            mats[key] = bpy.data.materials[mat_name]
            continue
        mat = bpy.data.materials.new(name=mat_name)
        if hasattr(mat, "use_nodes") and not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex_path = os.path.join(tex_dir, fname)
        img = bpy.data.images.load(tex_path, check_existing=True)
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        tex_node.location = (-360, 240)
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if key == "seal_rune":
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = em_str
        elif em_col is not None and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Emission Strength"].default_value = em_str
        mats[key] = mat

    # Extra solid/accent materials for banners, sails, lanterns, pine foliage, water preview
    extras = {
        "pine": ((0.16, 0.39, 0.23, 1.0), 0.86, 0.0, None, 0.0),
        "bark": ((0.29, 0.20, 0.14, 1.0), 0.92, 0.0, None, 0.0),
        "lantern_glow": ((1.0, 0.85, 0.52, 1.0), 0.5, 0.0, (1.0, 0.78, 0.38, 1.0), 2.2),
        "sail_cloth": ((0.90, 0.86, 0.76, 1.0), 0.88, 0.0, None, 0.0),
        "noren_blue": ((0.18, 0.24, 0.48, 1.0), 0.85, 0.0, None, 0.0),
        "noren_red": ((0.56, 0.16, 0.18, 1.0), 0.85, 0.0, None, 0.0),
        "water_ref": ((0.10, 0.50, 0.62, 1.0), 0.14, 0.0, (0.04, 0.22, 0.28, 1.0), 0.12),
        "waterfall_ref": ((0.30, 0.75, 0.92, 1.0), 0.25, 0.0, (0.24, 0.68, 0.88, 1.0), 0.38),
        "futon_blue": ((0.22, 0.30, 0.50, 1.0), 0.86, 0.0, None, 0.0),
    }
    for key, (rgba, rough, metal, em_col, em_str) in extras.items():
        mat_name = f"Mat_Z01_{key}"
        if mat_name in bpy.data.materials:
            mats[key] = bpy.data.materials[mat_name]
            continue
        mat = bpy.data.materials.new(name=mat_name)
        if hasattr(mat, "use_nodes") and not mat.use_nodes:
            mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if em_col is not None and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Emission Strength"].default_value = em_str
        mats[key] = mat

    return mats


def apply_triplanar_uv(bm, uv_scale=0.35, planar_fit=False):
    """Assign clean box/triplanar or 0..1 planar UVs directly on bmesh face loops."""
    uv_layer = bm.loops.layers.uv.verify()
    if planar_fit:
        xs = [v.co.x for v in bm.verts] or [0.0]
        ys = [v.co.y for v in bm.verts] or [0.0]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        dx = max(0.01, max_x - min_x)
        dy = max(0.01, max_y - min_y)
        for face in bm.faces:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = ((co.x - min_x) / dx, (co.y - min_y) / dy)
        return

    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay and ax >= az:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def finish_bmesh(
    bm, name, col, parent=None, mat=None, smooth=False,
    edge_split_deg=None, uv_scale=0.32, planar_fit=False
):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    apply_triplanar_uv(bm, uv_scale=uv_scale, planar_fit=planar_fit)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if mat is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    if edge_split_deg is not None:
        mod = obj.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
        mod.split_angle = math.radians(edge_split_deg)
        mod.use_edge_angle = True
    return obj


# ---------------------------------------------------------------------------
# Low-Level BMesh Geometry Primitives
# ---------------------------------------------------------------------------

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
    v0, v1 = Vector(p0), Vector(p1)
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


def add_extruded_rect_strip(bm, center_pts, width_y, height_z):
    rings = []
    hy, hz = width_y * 0.5, height_z * 0.5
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
        rings.append([
            bm.verts.new(p + Vector((0, -hy, 0)) - up * hz),
            bm.verts.new(p + Vector((0, +hy, 0)) - up * hz),
            bm.verts.new(p + Vector((0, +hy, 0)) + up * hz),
            bm.verts.new(p + Vector((0, -hy, 0)) + up * hz),
        ])
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def add_stairs(bm, start_center, width, run_len, total_rise, num_steps, direction="+Y"):
    step_d = run_len / num_steps
    step_h = total_rise / num_steps
    sx, sy, sz = start_center
    for i in range(num_steps):
        h = (i + 1) * step_h
        if direction == "+Y":
            cx, cy, size = sx, sy + (i + 0.5) * step_d, (width, step_d + 0.01, h)
        elif direction == "-Y":
            cx, cy, size = sx, sy - (i + 0.5) * step_d, (width, step_d + 0.01, h)
        elif direction == "+X":
            cx, cy, size = sx + (i + 0.5) * step_d, sy, (step_d + 0.01, width, h)
        else:
            cx, cy, size = sx - (i + 0.5) * step_d, sy, (step_d + 0.01, width, h)
        add_box(bm, (cx, cy, sz + h * 0.5), size)


def add_curved_roof_shell(
    bm, center_xy, z_eaves, width_x, depth_y, ridge_height, ridge_len_x,
    thickness=0.15, nx=14, ny=8, corner_lift=0.50, eave_sag=0.35
):
    cx, cy = center_xy
    half_x, half_y = width_x * 0.5, depth_y * 0.5
    half_rx = ridge_len_x * 0.5

    def eval_z(u, v):
        x, y = u * half_x, v * half_y
        dx = max(0.0, abs(x) - half_rx)
        dy = abs(y)
        max_dx = max(0.001, half_x - half_rx)
        tx = dx / max_dx if half_x > half_rx else 0.0
        ty = dy / half_y
        t = min(1.0, math.sqrt(tx * tx * 0.85 + ty * ty) if tx > 0 and ty > 0 else max(tx, ty))
        slope = (1.0 - t) ** 1.45
        z = z_eaves + ridge_height * slope - eave_sag * math.sin(t * math.pi) * 0.35
        z += corner_lift * (abs(u) ** 2.2) * (abs(v) ** 2.2) + (max(abs(u), abs(v)) ** 3.0) * 0.16
        return x + cx, y + cy, z

    top_g, bot_g = [], []
    for i in range(nx + 1):
        u = -1.0 + 2.0 * (i / nx)
        tr, br = [], []
        for j in range(ny + 1):
            v = -1.0 + 2.0 * (j / ny)
            px, py, pz = eval_z(u, v)
            tr.append(bm.verts.new((px, py, pz + thickness * 0.5)))
            br.append(bm.verts.new((px, py, pz - thickness * 0.5)))
        top_g.append(tr)
        bot_g.append(br)

    for i in range(nx):
        for j in range(ny):
            bm.faces.new([top_g[i][j], top_g[i + 1][j], top_g[i + 1][j + 1], top_g[i][j + 1]])
            bm.faces.new([bot_g[i][j], bot_g[i][j + 1], bot_g[i + 1][j + 1], bot_g[i + 1][j]])
    for i in range(nx):
        bm.faces.new([top_g[i][0], bot_g[i][0], bot_g[i + 1][0], top_g[i + 1][0]])
        bm.faces.new([top_g[i + 1][ny], bot_g[i + 1][ny], bot_g[i][ny], top_g[i][ny]])
    for j in range(ny):
        bm.faces.new([top_g[0][j + 1], bot_g[0][j + 1], bot_g[0][j], top_g[0][j]])
        bm.faces.new([top_g[nx][j], bot_g[nx][j], bot_g[nx][j + 1], top_g[nx][j + 1]])


def add_stone_lantern(bm_stone, bm_glow, base_pos, scale=1.0):
    x, y, z = base_pos
    s = scale
    add_box(bm_stone, (x, y, z + 0.10 * s), (0.62 * s, 0.62 * s, 0.20 * s))
    add_cylinder(bm_stone, (x, y, z + 0.20 * s), (x, y, z + 0.95 * s), 0.14 * s, 0.11 * s, segments=6)
    add_box(bm_stone, (x, y, z + 1.03 * s), (0.48 * s, 0.48 * s, 0.16 * s))
    add_box(bm_glow, (x, y, z + 1.28 * s), (0.30 * s, 0.30 * s, 0.30 * s))
    add_cylinder(bm_stone, (x, y, z + 1.44 * s), (x, y, z + 1.72 * s), 0.48 * s, 0.10 * s, segments=6)
    add_sphere(bm_stone, (x, y, z + 1.78 * s), 0.09 * s, subdivisions=1)


def add_tapered_branch(bm, points, radii, segments=7):
    rings = []
    n = len(points)
    prev_up = Vector((0, 0, 1))
    for i, (pt, rad) in enumerate(zip(points, radii)):
        p = Vector(pt)
        if i == 0:
            t = (Vector(points[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(points[i - 1])).normalized()
        else:
            t = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()
        ref = Vector((1, 0, 0)) if abs(t.dot(prev_up)) > 0.94 else prev_up
        side = t.cross(ref).normalized()
        up = side.cross(t).normalized()
        prev_up = up
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * (s / segments)
            ring.append(bm.verts.new(p + (side * math.cos(ang) + up * math.sin(ang)) * rad))
        rings.append(ring)
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new([r0[s], r0[sn], r1[sn], r1[s]])
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


# ---------------------------------------------------------------------------
# Reusable Exterior Structure Builders
# ---------------------------------------------------------------------------

def build_torii_gate(bm_red, bm_roof, bm_stone, bm_gold, bm_rune, center, width=4.2, height=4.4, rot_z=0.0):
    """Build a Torii / Seal Gate rotated around Z at center=(x,y,z)."""
    cx, cy, cz = center
    rot = Matrix.Rotation(math.radians(rot_z), 4, "Z")

    def xf(pt):
        return Vector((cx, cy, cz)) + (rot @ Vector(pt))

    hw = width * 0.5
    for side in (-1.0, 1.0):
        add_cylinder(bm_stone, xf((side * hw, 0, 0)), xf((side * hw, 0, 0.45)), 0.30, 0.24, segments=8)
        add_cylinder(bm_red, xf((side * hw, 0, 0.42)), xf((side * hw * 0.92, 0, height)), 0.21, 0.17, segments=10)

    # Lower nuki beam
    add_box(bm_red, xf((0, 0, height * 0.76)), (width * 1.32, 0.18, 0.24), (0, 0, math.radians(rot_z)))
    # Seal Rune plaque in center
    add_box(bm_gold, xf((0, 0, height * 0.88)), (0.46, 0.20, 0.86), (0, 0, math.radians(rot_z)))
    add_box(bm_rune, xf((0, -0.11, height * 0.88)), (0.38, 0.04, 0.56), (0, 0, math.radians(rot_z)))

    # Curved upper kasagi lintel
    n_k = 10
    for i in range(n_k):
        u0 = -1.0 + 2.0 * (i / n_k)
        u1 = -1.0 + 2.0 * ((i + 1) / n_k)
        x0, x1 = u0 * (width * 0.75), u1 * (width * 0.75)
        z0 = height - 0.08 + 0.32 * (u0 * u0)
        z1 = height - 0.08 + 0.32 * (u1 * u1)
        ang = math.atan2(z1 - z0, x1 - x0)
        seg_l = math.hypot(x1 - x0, z1 - z0) + 0.04
        mid = xf((0.5 * (x0 + x1), 0, 0.5 * (z0 + z1)))
        eul = (Euler((0, -ang, 0), "XYZ").to_matrix() @ Matrix.Rotation(math.radians(rot_z), 3, "Z")).to_euler()
        # Apply Z rotation first via combined matrix:
        m_comb = rot.to_3x3() @ Euler((0, -ang, 0), "XYZ").to_matrix()
        add_box(bm_red, mid, (seg_l, 0.34, 0.24), m_comb.to_euler())
        add_box(bm_roof, mid + Vector((0, 0, 0.15)), (seg_l + 0.04, 0.42, 0.12), m_comb.to_euler())


def build_arch_bridge_and_piers(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Build 28m Curved Wooden Harbour Arch Bridge + Waterfront Quay & Piers (ref 02 & 13)."""
    root = make_empty("Harbour_Pier_And_ArchBridge", col, location=location, rot_z_deg=rot_z_deg)
    span_half = 14.0  # 28m span

    def bz(x):
        t = max(-1.0, min(1.0, x / span_half))
        return 1.95 + 2.85 * (1.0 - t * t)

    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_stone = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    n_seg = 36
    half_w = 2.25
    xs = [-span_half + 2.0 * span_half * (i / n_seg) for i in range(n_seg + 1)]
    tl, tr, bl, br = [], [], [], []
    for x in xs:
        z = bz(x)
        tl.append(bm_wood.verts.new((x, +half_w, z)))
        tr.append(bm_wood.verts.new((x, -half_w, z)))
        bl.append(bm_wood.verts.new((x, +half_w, z - 0.26)))
        br.append(bm_wood.verts.new((x, -half_w, z - 0.26)))
    for i in range(n_seg):
        bm_wood.faces.new([tr[i], tr[i + 1], tl[i + 1], tl[i]])
        bm_wood.faces.new([bl[i], bl[i + 1], br[i + 1], br[i]])
        bm_wood.faces.new([tl[i], tl[i + 1], bl[i + 1], bl[i]])
        bm_wood.faces.new([br[i], br[i + 1], tr[i + 1], tr[i]])
    bm_wood.faces.new([tl[0], bl[0], br[0], tr[0]])
    bm_wood.faces.new([tr[-1], br[-1], bl[-1], tl[-1]])

    for side in (-1.0, 1.0):
        yc = side * 2.12
        add_extruded_rect_strip(bm_wood, [(x, yc, bz(x) + 0.12) for x in xs], 0.24, 0.20)

    # Under-arch ribs & strainer arches
    for yr in (-1.96, -0.82, 0.82, 1.96):
        add_extruded_rect_strip(bm_dark, [(x, yr, bz(x) - 0.42) for x in xs], 0.24, 0.34)

    def sub_arch(x0, x1, zb, zp, steps=14):
        sxs = [x0 + (x1 - x0) * (i / steps) for i in range(steps + 1)]
        for yr in (-1.94, 1.94):
            pts = []
            for x in sxs:
                u = (x - 0.5 * (x0 + x1)) / (0.5 * (x1 - x0))
                pts.append((x, yr, zb + (zp - zb) * (1.0 - u * u)))
            add_extruded_rect_strip(bm_dark, pts, 0.20, 0.26)

    sub_arch(-6.2, 6.2, 1.85, 3.95, 14)
    sub_arch(-13.6, -6.2, 1.15, 2.55, 8)
    sub_arch(6.2, 13.6, 1.15, 2.55, 8)

    # Stone & timber bridge piers in water
    for px in (-6.2, 6.2):
        zt = bz(px) - 0.22
        for py in (-1.94, 1.94):
            add_box(bm_dark, (px, py, 0.5 * (0.85 + zt)), (0.38, 0.38, zt - 0.85))
            add_cylinder(bm_stone, (px, py, -3.2), (px, py, 0.88), 0.52, 0.34, segments=8)
            add_box(bm_stone, (px, py, 0.88), (0.76, 0.76, 0.18))
        add_box(bm_dark, (px, 0.0, 1.15), (0.26, 4.05, 0.28))
        add_box(bm_dark, (px, 0.0, 2.80), (0.26, 4.05, 0.26))

    # Railings & giboshi finials
    post_xs = [-span_half + 2.0 * span_half * (i / 14) for i in range(15)]
    for side in (-1.0, 1.0):
        ry = side * 2.12
        for px in post_xs:
            pz = bz(px)
            add_box(bm_dark, (px, ry, pz + 0.56), (0.15, 0.15, 1.12))
            add_box(bm_dark, (px, ry, pz + 1.12), (0.21, 0.21, 0.07))
            add_sphere(bm_gold, (px, ry, pz + 1.24), 0.09, subdivisions=1, scale=(1, 1, 1.25))
        add_extruded_rect_strip(bm_dark, [(x, ry, bz(x) + 0.98) for x in xs], 0.13, 0.11)
        add_extruded_rect_strip(bm_dark, [(x, ry, bz(x) + 0.52) for x in xs], 0.09, 0.08)
        for bi in range(1, n_seg * 2):
            bx = -span_half + 2.0 * span_half * (bi / (n_seg * 2))
            if min(abs(bx - px) for px in post_xs) > 0.28:
                add_box(bm_dark, (bx, ry, bz(bx) + 0.52), (0.06, 0.06, 0.88))

    for bx in (-6.2, 0.0, 6.2):
        for side in (-1.0, 1.0):
            add_box(bm_gold, (bx, side * 2.09, bz(bx) - 0.36), (0.72, 0.09, 0.50), (0, 0.785, 0))

    # West Stone Abutment + Approach Stairs
    add_box(bm_stone, (-16.0, 0.0, 0.20), (4.2, 5.0, 3.60))
    add_stairs(bm_stone, (-17.4, 0.0, 1.40), 4.0, 3.2, 0.55, 5, direction="+X")
    for side in (-1.0, 1.0):
        add_box(bm_stone, (-15.7, side * 2.22, 1.95), (3.2, 0.40, 1.0), (0, -0.18, 0))
    # East Abutment
    add_box(bm_stone, (15.4, 0.0, 0.40), (3.0, 5.0, 3.30))

    # Harbour Wooden Boardwalk & Pier Spurs (West shore)
    add_box(bm_stone, (-16.2, 11.5, 0.15), (4.0, 18.0, 2.90))
    add_stairs(bm_stone, (-15.8, 7.2, 1.15), 3.4, 1.6, 0.45, 4, direction="+X")
    add_box(bm_wood, (-11.6, 11.5, 1.10), (5.4, 17.5, 0.20))
    add_box(bm_wood, (-5.2, 13.8, 1.10), (7.6, 3.2, 0.20))
    add_box(bm_wood, (-5.6, 6.2, 1.10), (6.4, 2.8, 0.20))

    for px, py in [
        (-13.8, 3.6), (-13.8, 8.2), (-13.8, 12.8), (-13.8, 17.4),
        (-9.4, 3.6), (-9.4, 8.2), (-9.4, 12.8), (-9.4, 17.4),
        (-5.6, 12.6), (-5.6, 15.0), (-2.0, 12.6), (-2.0, 15.0),
        (-6.0, 5.1), (-6.0, 7.3), (-2.8, 5.1), (-2.8, 7.3),
    ]:
        add_cylinder(bm_dark, (px, py, -2.5), (px, py, 1.02), 0.15, 0.14, segments=8)
        add_cylinder(bm_wood, (px, py, 1.15), (px, py, 1.68), 0.11, 0.10, segments=8)

    for lx, ly, ld in [(-9.3, 4.4, 1.0), (-2.2, 15.0, -1.0), (-2.8, 5.1, -1.0)]:
        add_box(bm_dark, (lx, ly, 2.45), (0.13, 0.13, 2.60))
        add_box(bm_dark, (lx + 0.35 * ld, ly, 3.68), (0.76, 0.11, 0.11))
        add_box(bm_glow, (lx + 0.62 * ld, ly, 3.30), (0.28, 0.28, 0.40))

    finish_bmesh(bm_wood, "Bridge_And_Pier_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Bridge_Timber_Structure", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_stone, "Bridge_Stone_Abutments", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_gold, "Bridge_Gold_Finials", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Pier_Lantern_Glow", col, parent=root, mat=mats["lantern_glow"])
    return root


def build_cliff_shrine_complex(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Build Grand Cliff Shrine Complex (ref 03 & 06) with glowing Seal Runes."""
    root = make_empty("Cliff_Shrine_Building", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_red = bmesh.new()
    bm_wood = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_glow = bmesh.new()

    # Double flights of grand stone stairs (0 -> 2.4m -> 4.8m)
    add_stairs(bm_stone, (0.0, -10.5, 0.0), 4.8, 4.6, 2.4, 12, direction="+Y")
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.65, -8.2, 1.20), (0.55, 4.6, 2.40))
        add_stone_lantern(bm_stone, bm_glow, (side * 3.1, -10.0, 0.0), scale=0.95)

    add_box(bm_stone, (0.0, -4.4, 1.20), (7.6, 3.2, 2.40))
    add_stairs(bm_stone, (0.0, -2.8, 2.40), 4.4, 4.4, 2.4, 12, direction="+Y")
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.45, -0.6, 3.60), (0.55, 4.4, 2.40))
        add_stone_lantern(bm_stone, bm_glow, (side * 2.85, 1.3, 4.80), scale=0.95)

    # Main Cliff Shrine Terrace (16m x 11m, top at Z=4.8m)
    add_box(bm_stone, (0.0, 7.1, 2.40), (16.4, 11.0, 4.80))
    for sx in (-7.4, -5.8, -4.2, -3.0, 3.0, 4.2, 5.8, 7.4):
        add_box(bm_stone, (sx, 1.85, 5.25), (0.22, 0.22, 0.90))
    add_box(bm_stone, (-5.2, 1.85, 5.55), (4.6, 0.16, 0.14))
    add_box(bm_stone, (5.2, 1.85, 5.55), (4.6, 0.16, 0.14))

    # Torii Seal Gate on mid landing (y=-4.3, z=2.40)
    build_torii_gate(bm_red, bm_roof, bm_stone, bm_gold, bm_rune, (0.0, -4.3, 2.40), width=4.4, height=4.4, rot_z=0.0)

    # Raised Sanctuary Veranda (Z = 4.8 -> 5.65m)
    sz, sy = 4.80, 7.30
    ez = sz + 0.85
    add_box(bm_wood, (0.0, sy, sz + 0.78), (10.4, 8.0, 0.16))
    for vx in (-4.8, -2.4, 0.0, 2.4, 4.8):
        for vy in (sy - 3.7, sy + 3.7):
            add_box(bm_red, (vx, vy, sz + 0.36), (0.20, 0.20, 0.72))
    add_stairs(bm_wood, (0.0, 2.35, sz), 3.2, 1.05, 0.82, 4, direction="+Y")

    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 3.35, sy - 3.88, ez + 0.56), (3.4, 0.11, 0.10))
        add_box(bm_red, (side * 5.05, sy, ez + 0.56), (0.11, 7.76, 0.10))
        for rx in (side * 1.68, side * 3.35, side * 5.05):
            add_box(bm_red, (rx, sy - 3.88, ez + 0.34), (0.14, 0.14, 0.68))
            add_sphere(bm_gold, (rx, sy - 3.88, ez + 0.73), 0.08, subdivisions=1)

    # Crimson Colonnade & Open Sanctuary Walls
    wh = 3.60
    for px in (-3.9, -1.5, 1.5, 3.9):
        for py in (sy - 2.95, sy + 2.95):
            add_cylinder(bm_stone, (px, py, ez), (px, py, ez + 0.20), 0.24, 0.21, segments=8)
            add_cylinder(bm_red, (px, py, ez + 0.20), (px, py, ez + wh), 0.19, 0.17, segments=10)
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 2.70, sy - 2.92, ez + wh * 0.5), (2.15, 0.18, wh - 0.2))
        add_box(bm_plaster, (side * 3.88, sy, ez + wh * 0.5), (0.18, 5.70, wh - 0.2))
        add_box(bm_plaster, (side * 2.70, sy + 2.92, ez + wh * 0.5), (2.15, 0.18, wh - 0.2))
        add_box(bm_wood, (side * 1.65, sy - 2.35, ez + 1.45), (0.10, 1.05, 2.75))
    add_box(bm_red, (0.0, sy - 2.95, ez + wh - 0.26), (8.1, 0.28, 0.50))

    # Glowing Nine-Seals Altar visible inside front entrance
    add_box(bm_stone, (0.0, sy + 0.1, ez + 0.22), (2.4, 2.4, 0.44))
    add_box(bm_stone, (0.0, sy + 0.1, ez + 0.92), (1.05, 1.05, 1.0))
    add_box(bm_rune, (0.0, sy + 0.1, ez + 1.50), (1.35, 1.35, 0.24))

    # Curved Irimoya Pagoda Roof + Chigi Horns + Katsuogi + Kara-hafu Porch
    rez = ez + wh + 0.12
    add_curved_roof_shell(bm_roof, (0.0, sy), rez, 12.8, 10.4, 3.8, 7.6, 0.18, 16, 10, 0.72, 0.48)
    add_box(bm_red, (0.0, sy, rez - 0.12), (9.0, 6.8, 0.24))
    rz = rez + 3.8 + 0.18
    add_box(bm_roof, (0.0, sy, rz), (7.8, 0.44, 0.36))
    for side in (-1.0, 1.0):
        add_box(bm_gold, (side * 3.9, sy, rz + 0.14), (0.34, 0.52, 0.54), (0, side * 0.22, 0))
        cx = side * 3.35
        for tilt in (-1.0, 1.0):
            add_box(bm_wood, (cx, sy + tilt * 0.46, rz + 0.62), (0.16, 0.18, 1.80), (tilt * 0.52, 0, 0))
            add_box(bm_gold, (cx, sy + tilt * 0.88, rz + 1.34), (0.18, 0.20, 0.24), (tilt * 0.52, 0, 0))
    for kx in (-2.2, -1.1, 0.0, 1.1, 2.2):
        add_cylinder(bm_gold, (kx, sy - 0.42, rz + 0.28), (kx, sy + 0.42, rz + 0.28), 0.12, 0.12, segments=8)

    # Kara-hafu porch + hanging lanterns
    py = sy - 4.05
    for side in (-1.0, 1.0):
        add_cylinder(bm_red, (side * 1.55, py - 0.55, ez), (side * 1.55, py - 0.55, ez + 3.1), 0.15, 0.14, segments=8)
        add_cylinder(bm_glow, (side * 1.25, py - 0.48, ez + 2.15), (side * 1.25, py - 0.48, ez + 2.60), 0.18, 0.18, segments=8)
    add_curved_roof_shell(bm_roof, (0.0, py), ez + 3.0, 4.3, 2.5, 1.25, 0.2, 0.12, 10, 6, 0.32, 0.20)
    add_box(bm_gold, (0.0, py - 0.92, ez + 3.55), (1.5, 0.12, 0.36))

    # Side Purification Pavilion (Temizuya)
    tx, ty = 5.8, 4.6
    for dx in (-1.05, 1.05):
        for dy in (-0.85, 0.85):
            add_cylinder(bm_wood, (tx + dx, ty + dy, sz), (tx + dx, ty + dy, sz + 2.4), 0.10, 0.10, segments=6)
    add_box(bm_stone, (tx, ty, sz + 0.45), (1.25, 0.80, 0.70))
    add_curved_roof_shell(bm_roof, (tx, ty), sz + 2.35, 3.1, 2.5, 0.95, 0.9, 0.10, 8, 6, 0.26, 0.15)

    finish_bmesh(bm_stone, "Shrine_Cliff_Stairs", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_red, "Shrine_Torii_Colonnade", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_wood, "Shrine_Wood_Deck", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_plaster, "Shrine_Plaster_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_roof, "Shrine_Pagoda_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_gold, "Shrine_Gold_Trim", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_rune, "Shrine_Seal_Runes", col, parent=root, mat=mats["seal_rune"])
    finish_bmesh(bm_glow, "Shrine_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root


def build_sect_mansion_compound(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """
    Build the grand Sect Leader Mansion + Gatehouse + Courtyard Wall + Koi Pond +
    Barracks/Dojo Wing matching ref 07_Sect_Leader_Mansion_Exterior.png.
    Front faces -Y in local space.
    """
    root = make_empty("Sect_Leader_Mansion_Compound", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()
    bm_water = bmesh.new()

    # Raised Courtyard Plinth (34m wide x 32m deep, top at Z=2.0m)
    add_box(bm_stone, (0.0, 2.0, 1.0), (34.0, 32.0, 2.0))
    # Grand front entry stairs (-Y side, Y = -18.0 to -14.0, Z = 0 -> 2.0)
    add_stairs(bm_stone, (0.0, -18.0, 0.0), 6.2, 4.0, 2.0, 8, direction="+Y")
    for side in (-1.0, 1.0):
        add_stone_lantern(bm_stone, bm_glow, (side * 3.6, -17.4, 0.0), scale=1.0)

    # Perimeter Courtyard Wall + Tiled Coping (leaving front gate opening)
    cz = 2.0
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 9.8, -13.6, cz + 1.15), (13.6, 0.48, 2.3))
        add_box(bm_roof, (side * 9.8, -13.6, cz + 2.42), (14.0, 0.78, 0.24))
        add_box(bm_plaster, (side * 16.6, 2.0, cz + 1.15), (0.48, 31.2, 2.3))
        add_box(bm_roof, (side * 16.6, 2.0, cz + 2.42), (0.78, 31.6, 0.24))
    add_box(bm_plaster, (0.0, 17.6, cz + 1.15), (33.6, 0.48, 2.3))
    add_box(bm_roof, (0.0, 17.6, cz + 2.42), (34.0, 0.78, 0.24))

    # Arched Stone Compound Gatehouse (Y = -13.6)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.4, -13.6, cz + 2.1), (1.3, 1.2, 4.2))
    add_box(bm_stone, (0.0, -13.6, cz + 3.8), (6.0, 1.25, 1.1))
    add_curved_roof_shell(bm_roof, (0.0, -13.6), cz + 4.35, 7.4, 3.0, 1.5, 4.2, 0.16, 10, 6, 0.38, 0.20)

    # Koi Garden Pond & Mini Arched Garden Bridge (front-left courtyard)
    add_box(bm_water, (-6.8, -6.2, cz + 0.05), (9.2, 6.4, 0.12))
    add_box(bm_stone, (-6.8, -9.4, cz + 0.14), (9.6, 0.35, 0.28))
    add_box(bm_stone, (-6.8, -3.0, cz + 0.14), (9.6, 0.35, 0.28))
    add_curved_roof_shell(bm_wood, (-6.8, -6.2), cz + 0.40, 1.8, 6.8, 0.75, 0.4, 0.14, 6, 8, 0.0, 0.0)

    # --- Main 2-Story Sect Leader Mansion Hall (centered at X=1.5, Y=+6.5) ---
    mx, my, mz = 1.5, 6.5, cz
    add_box(bm_stone, (mx, my, mz + 0.55), (18.4, 13.6, 1.10))
    add_stairs(bm_stone, (mx, my - 8.8, mz), 5.0, 2.0, 1.10, 5, direction="+Y")
    for side in (-1.0, 1.0):
        add_stone_lantern(bm_stone, bm_glow, (mx + side * 3.1, my - 8.5, mz), scale=0.95)

    # Ground Story (16.6m x 11.8m, height 4.2m)
    gz = mz + 1.10
    add_box(bm_plaster, (mx, my, gz + 2.1), (16.4, 11.6, 4.2))
    for px in (-8.2, -4.1, 0.0, 4.1, 8.2):
        for py in (-5.8, 5.8):
            add_box(bm_dark, (mx + px, my + py, gz + 2.1), (0.28, 0.28, 4.2))
    # Red ground veranda railing
    add_box(bm_wood, (mx, my, gz + 0.12), (18.2, 13.4, 0.18))
    for side in (-1.0, 1.0):
        add_box(bm_red, (mx + side * 5.8, my - 6.65, gz + 0.75), (6.2, 0.14, 0.12))
    # Wide open front doors + hanging lanterns
    add_box(bm_dark, (mx, my - 5.82, gz + 1.65), (3.6, 0.16, 3.2))
    for side in (-1.0, 1.0):
        add_cylinder(bm_glow, (mx + side * 2.1, my - 6.5, gz + 2.8), (mx + side * 2.1, my - 6.5, gz + 3.4), 0.22, 0.22, 8)

    # Lower Tier Curved Roof (21.6m x 15.8m)
    r1z = gz + 4.15
    add_curved_roof_shell(bm_roof, (mx, my), r1z, 21.6, 15.8, 2.9, 13.0, 0.18, 16, 10, 0.78, 0.45)

    # Front Kara-hafu Gable Canopy
    add_curved_roof_shell(bm_roof, (mx, my - 7.3), gz + 3.6, 6.2, 3.4, 1.85, 0.3, 0.14, 10, 6, 0.36, 0.22)
    add_box(bm_gold, (mx, my - 8.6, gz + 4.4), (2.2, 0.16, 0.48))

    # Upper Story (13.4m x 8.8m, red balcony + upper curved Irimoya roof)
    u2z = r1z + 1.65
    add_box(bm_plaster, (mx, my, u2z + 1.7), (13.2, 8.6, 3.4))
    add_box(bm_red, (mx, my - 4.85, u2z + 0.55), (14.4, 0.14, 0.12))
    for bx in (-6.8, -3.4, 0.0, 3.4, 6.8):
        add_box(bm_red, (mx + bx, my - 4.85, u2z + 0.35), (0.14, 0.14, 0.70))
    for px in (-6.6, -2.2, 2.2, 6.6):
        add_box(bm_dark, (mx + px, my - 4.3, u2z + 1.7), (0.24, 0.24, 3.4))

    r2z = u2z + 3.45
    add_curved_roof_shell(bm_roof, (mx, my), r2z, 17.6, 12.2, 4.2, 10.6, 0.18, 16, 10, 0.85, 0.48)
    # Ridge + Gold Shachihoko Roof Finials (ref 07!)
    ridge_top = r2z + 4.2 + 0.22
    add_box(bm_roof, (mx, my, ridge_top), (10.8, 0.48, 0.40))
    for side in (-1.0, 1.0):
        add_box(bm_gold, (mx + side * 5.2, my, ridge_top + 0.55), (0.46, 0.36, 1.25), (0, side * 0.24, 0))

    # --- Adjacent Barracks / Dojo Hall Wing on West side of Courtyard ---
    dx, dy = -11.5, 9.0
    add_box(bm_stone, (dx, dy, cz + 0.30), (8.6, 13.0, 0.60))
    add_box(bm_plaster, (dx, dy, cz + 2.30), (7.8, 12.0, 3.40))
    for py in (-5.8, -2.0, 2.0, 5.8):
        add_box(bm_dark, (dx + 3.9, dy + py, cz + 2.30), (0.20, 0.20, 3.40))
    add_curved_roof_shell(bm_roof, (dx, dy), cz + 4.0, 10.4, 14.4, 2.8, 1.0, 0.15, 10, 10, 0.50, 0.30)

    finish_bmesh(bm_stone, "Mansion_Stone_Plinth_Gate", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Mansion_Wood_Decks", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Mansion_Dark_Timber", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "Mansion_Crimson_Balconies", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "Mansion_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_roof, "Mansion_Curved_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_gold, "Mansion_Gold_Finials", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Mansion_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_water, "Mansion_KoiPond", col, parent=root, mat=mats["water_ref"])
    return root


def build_village_house(col, mats, name="Village_House", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0, variant=0):
    """Modular 2-story Japanese Harbour House with painterly materials (ref 01 & 14)."""
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()

    add_box(bm_stone, (0, 0, 0.25), (8.2, 7.2, 0.50))
    add_box(bm_stone, (-0.8, -3.75, 0.15), (2.4, 0.55, 0.30))

    gz, gh = 0.50, 2.75
    add_box(bm_plaster, (0, 0, gz + gh * 0.5), (7.4, 6.2, gh))
    for px in (-3.65, -1.25, 1.25, 3.65):
        for py in (-3.12, 3.12):
            add_box(bm_dark, (px, py, gz + gh * 0.5), (0.18, 0.18, gh))
    for py in (-3.12, 3.12):
        add_box(bm_dark, (0, py, gz + 2.60), (7.5, 0.22, 0.18))
        add_box(bm_dark, (0, py, gz + 1.05), (7.4, 0.18, 0.10))
    for px in (-3.65, 3.65):
        add_box(bm_dark, (px, 0, gz + 2.60), (0.22, 6.4, 0.18))
        add_box(bm_dark, (px, 0, gz + 1.05), (0.18, 6.3, 0.10))
        for wy in (-1.8, 0.0, 1.8):
            add_box(bm_wood, (px + (0.06 if px > 0 else -0.06), wy, gz + 1.8), (0.08, 1.25, 1.15))

    # Front shopfront sliding doors + lantern + lower hisashi eaves
    add_box(bm_wood, (-1.2, -3.12, gz + 1.18), (2.4, 0.10, 2.25))
    add_cylinder(bm_dark, (2.3, -3.10, gz + 1.5), (2.3, -3.22, gz + 1.5), 0.52, 0.52, 12)
    add_box(bm_roof, (0.0, -3.75, gz + 2.55), (8.2, 1.45, 0.14), (0.34, 0, 0))
    add_curved_roof_shell(bm_roof, (-1.2, -4.05), gz + 2.38, 2.6, 1.4, 0.65, 0.2, 0.10, 8, 5, 0.18, 0.12)
    add_cylinder(bm_glow, (0.3, -3.95, gz + 1.88), (0.3, -3.95, gz + 2.28), 0.16, 0.16, 8)

    # Upper story (variant 0/1: 2-story with balcony; variant 2: low workshop cottage)
    uz = gz + gh
    if variant != 2:
        uh = 2.40
        add_box(bm_plaster, (0.0, 0.1, uz + uh * 0.5), (6.2, 5.8, uh))
        for px in (-3.05, -1.0, 1.0, 3.05):
            for py in (-2.85, 2.95):
                add_box(bm_dark, (px, py, uz + uh * 0.5), (0.16, 0.16, uh))
        if variant == 0:
            add_box(bm_wood, (0.0, -3.35, uz + 0.08), (6.3, 1.05, 0.14))
            for bx in (-3.05, -1.5, 0.0, 1.5, 3.05):
                add_box(bm_dark, (bx, -3.82, uz + 0.52), (0.10, 0.10, 0.86))
            add_box(bm_dark, (0.0, -3.82, uz + 0.90), (6.2, 0.10, 0.08))
        add_box(bm_wood, (0.0, -2.84, uz + 1.05), (2.4, 0.08, 1.95))
        roof_z = uz + uh - 0.10
        rw, rd, rh = 8.6, 7.8, 2.7
    else:
        roof_z = uz - 0.10
        rw, rd, rh = 8.8, 7.6, 2.5

    # Y-ridge gable curved tile roof
    nx_r, ny_r = 10, 8
    tg, bg = [], []
    for i in range(nx_r + 1):
        u = -1.0 + 2.0 * (i / nx_r)
        tr, br = [], []
        for j in range(ny_r + 1):
            v = -1.0 + 2.0 * (j / ny_r)
            px, py = u * rw * 0.5, v * rd * 0.5
            pz = roof_z + rh * ((1.0 - abs(u)) ** 1.38) + 0.34 * (abs(u) ** 2.5) * (0.4 + 0.6 * abs(v) ** 2)
            tr.append(bm_roof.verts.new((px, py, pz + 0.08)))
            br.append(bm_roof.verts.new((px, py, pz - 0.08)))
        tg.append(tr)
        bg.append(br)
    for i in range(nx_r):
        for j in range(ny_r):
            bm_roof.faces.new([tg[i][j], tg[i + 1][j], tg[i + 1][j + 1], tg[i][j + 1]])
            bm_roof.faces.new([bg[i][j], bg[i][j + 1], bg[i + 1][j + 1], bg[i + 1][j]])
    add_box(bm_roof, (0.0, 0.0, roof_z + rh + 0.16), (0.34, rd + 0.25, 0.28))

    for gy in (-2.85, 2.95) if variant != 2 else (-3.05, 3.05):
        gw = 3.05 if variant != 2 else 3.65
        v1 = bm_plaster.verts.new((-gw, gy, roof_z))
        v2 = bm_plaster.verts.new((gw, gy, roof_z))
        v3 = bm_plaster.verts.new((0.0, gy, roof_z + rh - 0.15))
        bm_plaster.faces.new([v1, v2, v3] if gy < 0 else [v2, v1, v3])

    finish_bmesh(bm_stone, f"{name}_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, f"{name}_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, f"{name}_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, f"{name}_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_roof, f"{name}_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, f"{name}_Lantern", col, parent=root, mat=mats["lantern_glow"])
    return root


def build_tea_house_tavern(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Distinct larger 2-story Tea House & Tavern building (ref 10) with noren & lanterns."""
    root = make_empty("Town_Tea_House_Tavern", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()

    add_box(bm_stone, (0, 0, 0.30), (14.4, 10.4, 0.60))
    gz = 0.60
    add_box(bm_plaster, (0, 0, gz + 1.8), (13.2, 9.2, 3.6))
    for px in (-6.6, -2.2, 2.2, 6.6):
        for py in (-4.6, 4.6):
            add_box(bm_dark, (px, py, gz + 1.8), (0.24, 0.24, 3.6))
    # Open wide front doors + colorful noren banners + lantern row
    add_box(bm_wood, (0, -4.62, gz + 1.5), (7.6, 0.14, 2.9))
    for i, nx in enumerate((-2.4, -0.8, 0.8, 2.4)):
        bm_t = bm_blue if i % 2 == 0 else bm_red
        add_box(bm_t, (nx, -4.90, gz + 2.55), (1.35, 0.06, 0.85))
    for lx in (-4.6, -2.3, 0.0, 2.3, 4.6):
        add_cylinder(bm_glow, (lx, -5.25, gz + 2.2), (lx, -5.25, gz + 2.65), 0.20, 0.20, 8)
    # Outdoor tea benches
    for bx in (-4.8, 4.8):
        add_box(bm_wood, (bx, -5.7, gz + 0.42), (2.0, 0.65, 0.10))
        add_box(bm_dark, (bx, -5.7, gz + 0.20), (1.7, 0.50, 0.40))

    # Lower front eaves awning
    add_curved_roof_shell(bm_roof, (0.0, -5.1), gz + 3.25, 14.8, 2.4, 0.70, 12.6, 0.14, 12, 5, 0.24, 0.12)
    # Upper floor + gallery balcony
    uz = gz + 3.6
    add_box(bm_plaster, (0.0, 0.2, uz + 1.45), (11.6, 8.2, 2.9))
    add_box(bm_wood, (0.0, -4.3, uz + 0.10), (12.0, 1.15, 0.16))
    add_box(bm_dark, (0.0, -4.82, uz + 0.90), (11.8, 0.10, 0.10))
    for bx in (-5.8, -2.9, 0.0, 2.9, 5.8):
        add_box(bm_dark, (bx, -4.82, uz + 0.50), (0.12, 0.12, 0.85))

    # Main curved irimoya roof
    add_curved_roof_shell(bm_roof, (0.0, 0.0), uz + 2.95, 16.0, 11.8, 3.6, 10.0, 0.18, 16, 10, 0.68, 0.42)

    finish_bmesh(bm_stone, "Tavern_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Tavern_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Tavern_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Tavern_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_roof, "Tavern_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, "Tavern_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_blue, "Tavern_Noren_Blue", col, parent=root, mat=mats["noren_blue"])
    finish_bmesh(bm_red, "Tavern_Noren_Red", col, parent=root, mat=mats["noren_red"])
    return root


def build_blacksmith_and_stalls(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Open-front Blacksmith Forge (ref 14) + Market Stalls & Crates/Barrels."""
    root = make_empty("Village_Blacksmith_Shop", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()
    bm_red = bmesh.new()
    bm_blue = bmesh.new()

    add_box(bm_stone, (0, 0, 0.20), (8.4, 6.2, 0.40))
    gz = 0.40
    for px in (-3.8, 0.0, 3.8):
        for py in (-2.7, 2.7):
            add_box(bm_dark, (px, py, gz + 1.55), (0.22, 0.22, 3.10))
    add_box(bm_dark, (0, -2.7, gz + 3.05), (8.0, 0.22, 0.22))
    add_curved_roof_shell(bm_roof, (0, 0), gz + 3.15, 9.6, 7.6, 2.4, 5.8, 0.14, 12, 8, 0.42, 0.22)

    # Brick Hearth & Glowing Forge Fire + Chimney
    add_box(bm_stone, (-2.1, 1.3, gz + 1.15), (2.2, 1.8, 2.30))
    add_box(bm_stone, (-2.1, 1.6, gz + 3.20), (1.1, 1.1, 2.20))
    add_box(bm_glow, (-2.1, 0.45, gz + 0.85), (1.1, 0.4, 0.65))
    # Anvil & stump
    add_cylinder(bm_wood, (-0.3, -0.5, gz), (-0.3, -0.5, gz + 0.65), 0.34, 0.32, 8)
    add_box(bm_dark, (-0.3, -0.5, gz + 0.82), (0.75, 0.34, 0.34))

    # Two colorful Market Stalls in front/side
    for idx, (sx, sy) in enumerate([(5.6, -1.2), (-5.8, -1.2)]):
        add_box(bm_wood, (sx, sy, gz + 0.45), (2.6, 1.3, 0.90))
        for dx in (-1.2, 1.2):
            for dy in (-0.55, 0.55):
                add_box(bm_dark, (sx + dx, sy + dy, gz + 1.25), (0.09, 0.09, 2.50))
        bm_awn = bm_red if idx == 0 else bm_blue
        add_box(bm_awn, (sx, sy - 0.1, gz + 2.45), (2.9, 1.9, 0.10), (0.28, 0, 0))
    # Crates & barrels
    for cx, cy in [(3.2, -3.1), (4.0, -3.2), (-3.8, -3.2)]:
        add_box(bm_wood, (cx, cy, gz + 0.35), (0.70, 0.70, 0.70))

    finish_bmesh(bm_stone, "Smithy_Stone", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Smithy_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Smithy_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_roof, "Smithy_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, "Smithy_ForgeGlow", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_red, "Smithy_AwningRed", col, parent=root, mat=mats["noren_red"])
    finish_bmesh(bm_blue, "Smithy_AwningBlue", col, parent=root, mat=mats["noren_blue"])
    return root


def build_wooden_boat(col, mats, name="Harbour_Boat", location=(0, 0, 0), rot_z_deg=0.0):
    """Anime-style wooden harbour sailboat / sampan (ref 13)."""
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    bm_hull = bmesh.new()
    bm_dark = bmesh.new()
    bm_sail = bmesh.new()

    # Boat hull along local X in [-3.8, +3.8]
    stations = [(-3.8, 0.15, 0.85, 0.45), (-2.2, 0.95, 0.55, 0.0), (0.0, 1.25, 0.48, -0.15), (2.2, 0.90, 0.58, 0.0), (4.0, 0.10, 0.95, 0.55)]
    rings = []
    for x, hw, z_gun, z_keel in stations:
        rings.append([
            bm_hull.verts.new((x, 0.0, z_keel)),
            bm_hull.verts.new((x, +hw, z_gun)),
            bm_hull.verts.new((x, -hw, z_gun)),
        ])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        bm_hull.faces.new([r0[0], r1[0], r1[1], r0[1]])
        bm_hull.faces.new([r0[2], r1[2], r1[0], r0[0]])
        bm_hull.faces.new([r0[1], r1[1], r1[2], r0[2]])  # deck top

    # Benches, mast & yardarm furled sail
    for bx in (-1.6, 0.0, 1.6):
        add_box(bm_dark, (bx, 0.0, 0.58), (0.45, 1.6, 0.08))
    add_cylinder(bm_dark, (-0.2, 0.0, 0.35), (-0.2, 0.0, 5.2), 0.10, 0.07, 8)
    add_cylinder(bm_dark, (-0.2, -1.6, 4.4), (-0.2, 1.6, 4.4), 0.06, 0.06, 6)
    add_cylinder(bm_sail, (-0.12, -1.4, 4.15), (-0.12, 1.4, 4.15), 0.22, 0.22, 8)

    finish_bmesh(bm_hull, f"{name}_Hull", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, f"{name}_Mast", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_sail, f"{name}_Sail", col, parent=root, mat=mats["sail_cloth"])
    return root


def build_sakura_tree(col, mats, name="Sakura_Tree", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0, seed=42):
    rng = random.Random(seed)
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_bark = bmesh.new()
    bm_blossom = bmesh.new()

    add_tapered_branch(bm_bark, [(0, 0, -0.2), (0.1, -0.05, 0.9), (0.45, 0.12, 2.0), (0.82, 0.25, 3.1), (0.95, 0.2, 4.1)], [0.46, 0.34, 0.28, 0.22, 0.15], 7)
    for ang_deg in (20, 115, 210, 305):
        a = math.radians(ang_deg)
        add_tapered_branch(bm_bark, [(0.15 * math.cos(a), 0.15 * math.sin(a), 0.55), (0.65 * math.cos(a), 0.65 * math.sin(a), 0.08), (1.0 * math.cos(a), 1.0 * math.sin(a), -0.15)], [0.16, 0.11, 0.05], 5)

    boughs = [
        ([(0.45, 0.12, 2.05), (-0.45, -0.55, 2.85), (-2.25, -1.45, 3.95)], [0.18, 0.13, 0.05]),
        ([(0.75, 0.22, 2.85), (1.85, -0.45, 3.70), (3.25, -1.10, 4.65)], [0.16, 0.11, 0.04]),
        ([(0.82, 0.25, 3.15), (0.45, 1.55, 4.20), (0.20, 2.95, 5.15)], [0.15, 0.10, 0.04]),
        ([(0.95, 0.20, 4.05), (1.45, 1.05, 5.30), (1.75, 1.45, 5.95)], [0.13, 0.08, 0.04]),
        ([(0.95, 0.20, 4.05), (-0.25, 0.50, 5.15), (-0.95, 0.65, 6.05)], [0.13, 0.08, 0.04]),
    ]
    for pts, rads in boughs:
        add_tapered_branch(bm_bark, pts, rads, 5)

    clusters = [
        ((-2.35, -1.50, 4.45), 1.45, (1.25, 1.15, 0.68)),
        ((-1.45, -0.80, 4.90), 1.25, (1.20, 1.10, 0.65)),
        ((3.10, -1.05, 5.05), 1.50, (1.28, 1.18, 0.68)),
        ((2.15, -0.55, 5.35), 1.30, (1.20, 1.10, 0.66)),
        ((0.25, 2.70, 5.55), 1.50, (1.25, 1.20, 0.68)),
        ((1.65, 1.25, 6.35), 1.45, (1.25, 1.18, 0.68)),
        ((-0.75, 0.55, 6.45), 1.55, (1.28, 1.22, 0.70)),
        ((0.50, 0.10, 6.95), 1.55, (1.30, 1.22, 0.72)),
        ((1.15, -0.95, 5.85), 1.15, (1.18, 1.12, 0.66)),
        ((-0.95, -0.35, 5.65), 1.15, (1.18, 1.12, 0.66)),
    ]
    for c_pos, c_rad, c_scale in clusters:
        bm_tmp = bmesh.new()
        add_sphere(bm_tmp, (0, 0, 0), c_rad, subdivisions=2, scale=c_scale)
        for v in bm_tmp.verts:
            n = 0.08 * math.sin(v.co.x * 2.7 + rng.uniform(0, 0.4)) * math.cos(v.co.y * 2.5)
            v.co += v.co.normalized() * n + Vector(c_pos)
        bm_tmp.verts.ensure_lookup_table()
        vm = {v.index: bm_blossom.verts.new(v.co) for v in bm_tmp.verts}
        for f in bm_tmp.faces:
            bm_blossom.faces.new([vm[v.index] for v in f.verts])
        bm_tmp.free()

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_blossom, f"{name}_Canopy", col, parent=root, mat=mats["blossom"], smooth=True)
    return root


def build_coastal_pine(col, mats, name="Coastal_Pine", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0):
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_bark = bmesh.new()
    bm_pine = bmesh.new()

    add_tapered_branch(bm_bark, [(0, 0, -0.2), (0.3, 0.1, 1.8), (-0.2, 0.2, 3.8), (0.2, 0.0, 5.6)], [0.35, 0.25, 0.18, 0.10], 6)
    add_tapered_branch(bm_bark, [(0.1, 0.1, 2.8), (2.2, 0.6, 3.6)], [0.14, 0.06], 5)
    add_tapered_branch(bm_bark, [(-0.1, 0.2, 3.7), (-2.1, -0.5, 4.6)], [0.13, 0.05], 5)

    for pos, rad, sc in [
        ((2.3, 0.7, 3.9), 1.4, (1.4, 1.3, 0.48)),
        ((-2.2, -0.5, 4.9), 1.4, (1.4, 1.3, 0.48)),
        ((0.2, 0.1, 6.0), 1.8, (1.4, 1.3, 0.52)),
        ((0.6, -0.9, 5.3), 1.2, (1.3, 1.2, 0.46)),
    ]:
        add_sphere(bm_pine, pos, rad, subdivisions=2, scale=sc)

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_pine, f"{name}_Needles", col, parent=root, mat=mats["pine"], smooth=True)
    return root
