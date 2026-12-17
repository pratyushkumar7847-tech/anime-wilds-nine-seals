"""
Reusable UV-mapped, painterly-textured 3D architectural & prop builders
for Zone 1 (Sakura Harbour) in Blender 5.0 -> Godot 4 Mobile Renderer.
Upgraded to closely match refs/zone01/*.png (Genshin / Wuthering Waves anime style)
with smooth invisible RampCol stair/threshold colliders and recessed doorway alcoves.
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
        "wood": ("tex_wood_warm.png", 0.78, 0.0, None, 0.0),
        "wood_dark": ("tex_wood_dark.png", 0.80, 0.0, None, 0.0),
        "shrine_red": ("tex_shrine_crimson.png", 0.54, 0.05, None, 0.0),
        "roof": ("tex_roof_slate.png", 0.68, 0.10, None, 0.0),
        "plaster": ("tex_plaster_cream.png", 0.88, 0.0, None, 0.0),
        "shoji": ("tex_shoji_paper.png", 0.84, 0.0, (0.98, 0.91, 0.76, 1.0), 0.10),
        "stone": ("tex_cobblestone.png", 0.86, 0.0, None, 0.0),
        "cliff": ("tex_cliff_rock.png", 0.90, 0.0, None, 0.0),
        "grass": ("tex_grass_meadow.png", 0.92, 0.0, None, 0.0),
        "sand": ("tex_sand_shore.png", 0.90, 0.0, None, 0.0),
        "distant_ridge": ("tex_distant_ridge.png", 0.94, 0.0, None, 0.18),
        "distant_mountain": ("tex_distant_mountain.png", 0.96, 0.0, None, 0.30),
        "blossom": ("tex_sakura_petal.png", 0.78, 0.0, (0.98, 0.62, 0.78, 1.0), 0.14),
        "gold": ("tex_gold_trim.png", 0.32, 0.78, None, 0.0),
        "tatami": ("tex_tatami.png", 0.86, 0.0, None, 0.0),
        "seal_rune": ("tex_seal_rune.png", 0.35, 0.15, (0.25, 0.92, 1.0, 1.0), 2.5),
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
        elif key in ("distant_ridge", "distant_mountain"):
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = em_str
        elif key == "cliff":
            nrm_path = os.path.join(tex_dir, "tex_cliff_rock_normal.png")
            if os.path.exists(nrm_path):
                nrm_img = bpy.data.images.load(nrm_path, check_existing=True)
                nrm_img.colorspace_settings.name = "Non-Color"
                nrm_tex = nt.nodes.new("ShaderNodeTexImage")
                nrm_tex.image = nrm_img
                nrm_tex.location = (-360, -60)
                nrm_node = nt.nodes.new("ShaderNodeNormalMap")
                nrm_node.inputs["Strength"].default_value = 0.45
                nrm_node.location = (-120, -60)
                nt.links.new(nrm_tex.outputs["Color"], nrm_node.inputs["Color"])
                nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
        elif em_col is not None and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Emission Strength"].default_value = em_str
        mats[key] = mat

    extras = {
        "pine": ((0.14, 0.38, 0.20, 1.0), 0.86, 0.0, (0.03, 0.08, 0.03, 1.0), 0.03),
        "bark": ((0.14, 0.09, 0.07, 1.0), 0.92, 0.0, None, 0.0),
        "blossom_deep": ((0.82, 0.34, 0.54, 1.0), 0.84, 0.0, (0.78, 0.32, 0.52, 1.0), 0.08),
        "lantern_glow": ((1.0, 0.88, 0.56, 1.0), 0.45, 0.0, (1.0, 0.80, 0.42, 1.0), 2.4),
        "sail_cloth": ((0.94, 0.90, 0.80, 1.0), 0.86, 0.0, None, 0.0),
        "noren_blue": ((0.19, 0.26, 0.52, 1.0), 0.84, 0.0, None, 0.0),
        "noren_red": ((0.62, 0.17, 0.19, 1.0), 0.84, 0.0, None, 0.0),
        "shimenawa": ((0.76, 0.63, 0.36, 1.0), 0.88, 0.0, None, 0.0),
        "shide_white": ((0.96, 0.95, 0.91, 1.0), 0.78, 0.0, (0.95, 0.94, 0.90, 1.0), 0.08),
        "interior_dark": ((0.05, 0.04, 0.04, 1.0), 0.95, 0.0, None, 0.0),
        "water_ref": ((0.08, 0.62, 0.72, 1.0), 0.10, 0.0, (0.05, 0.28, 0.34, 1.0), 0.16),
        "waterfall_ref": ((0.38, 0.82, 0.96, 1.0), 0.22, 0.0, (0.42, 0.86, 0.98, 1.0), 0.48),
        "waterfall_foam": ((0.90, 0.97, 1.0, 1.0), 0.55, 0.0, (0.86, 0.96, 1.0, 1.0), 0.45),
        "futon_blue": ((0.22, 0.30, 0.50, 1.0), 0.86, 0.0, None, 0.0),
        "iron_metal": ((0.24, 0.25, 0.28, 1.0), 0.35, 0.85, None, 0.0),
        "ramp_col": ((0.20, 0.90, 0.40, 1.0), 0.90, 0.0, None, 0.0),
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
        if key == "water_ref":
            ph_dir = os.path.join(os.path.dirname(tex_dir), "polyhaven")
            nor_p = os.path.join(ph_dir, "water_ripple_nor_1k.jpg")
            disp_p = os.path.join(ph_dir, "water_caustic_disp_1k.jpg")
            if os.path.exists(nor_p):
                nt = mat.node_tree
                coord = nt.nodes.new("ShaderNodeTexCoord")
                mapping = nt.nodes.new("ShaderNodeMapping")
                mapping.inputs["Scale"].default_value = (12.0, 12.0, 1.0)
                nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])

                nor_img = bpy.data.images.load(nor_p, check_existing=True)
                nor_img.colorspace_settings.name = "Non-Color"
                nor_tex = nt.nodes.new("ShaderNodeTexImage")
                nor_tex.image = nor_img
                nt.links.new(mapping.outputs["Vector"], nor_tex.inputs["Vector"])

                nrm_map = nt.nodes.new("ShaderNodeNormalMap")
                nrm_map.inputs["Strength"].default_value = 0.35
                nt.links.new(nor_tex.outputs["Color"], nrm_map.inputs["Color"])
                nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

                if os.path.exists(disp_p):
                    disp_img = bpy.data.images.load(disp_p, check_existing=True)
                    disp_tex = nt.nodes.new("ShaderNodeTexImage")
                    disp_tex.image = disp_img
                    nt.links.new(mapping.outputs["Vector"], disp_tex.inputs["Vector"])
                    mix = nt.nodes.new("ShaderNodeMix")
                    mix.data_type = "RGBA"
                    mix.inputs["Factor"].default_value = 0.22
                    mix.inputs["A"].default_value = (0.08, 0.56, 0.68, 1.0)
                    mix.inputs["B"].default_value = (0.34, 0.88, 0.90, 1.0)
                    nt.links.new(disp_tex.outputs["Color"], mix.inputs["Factor"])
                    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
                if "Alpha" in bsdf.inputs:
                    bsdf.inputs["Alpha"].default_value = 0.80
        mats[key] = mat

    return mats


def apply_triplanar_uv(bm, uv_scale=0.35, planar_fit=False):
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
    edge_split_deg=None, uv_scale=0.32, planar_fit=False, hide_render=False, skip_uv=False
):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not skip_uv:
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
    if hide_render:
        obj.hide_render = True
    return obj


# ---------------------------------------------------------------------------
# Low-Level BMesh Geometry Primitives & Smooth Stair Ramp Collider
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


def _make_rock_contour(sides, seed, aspect_xy=(1.0, 1.0), crevice_count=2, jaggedness=1.0):
    """Generate an angular faceted sandstone slab contour with sharp vertical rock fractures."""
    rng = random.Random(seed)
    crevice_indices = set()
    if crevice_count > 0 and sides >= 5:
        c0 = rng.randrange(sides)
        crevice_indices.add(c0)
        for ci in range(1, crevice_count):
            crevice_indices.add((c0 + max(2, (sides * ci) // crevice_count)) % sides)
    pts = []
    for k in range(sides):
        # Uneven angular spacing creates bold planar cliff slabs instead of uniform octagons
        ang = (2.0 * math.pi * k) / sides + rng.uniform(-0.20, 0.20) * jaggedness
        blocky = (
            0.94
            + 0.20 * math.cos(ang * 2.0 + seed * 0.71) * jaggedness
            + 0.12 * math.sin(ang * 3.0 - seed * 1.13) * jaggedness
            + rng.uniform(-0.08, 0.08) * jaggedness
        )
        if k in crevice_indices:
            blocky *= (0.60 if jaggedness >= 0.8 else 0.74)
        pts.append((math.cos(ang) * aspect_xy[0], math.sin(ang) * aspect_xy[1], blocky))
    return pts


def _build_sandstone_block(bm_rock, bm_grass, center, scale_xyz, seed=1, rot_z_deg=0.0,
                           sides=7, strata_steps=2, aspect_xy=(1.18, 0.88), add_grass_cap=True,
                           rot_tilt_deg=(0.0, 0.0)):
    """
    Build a crisp, angular stepped sandstone cliff block with sheer planar faces,
    sharp horizontal sedimentary ledge setbacks/lips, vertical fractures, and an overhanging grass cap.
    Local Z spans [-0.5*sz, +0.5*sz].
    """
    sx, sy, sz = scale_xyz
    rot_m = (
        Matrix.Rotation(math.radians(rot_z_deg), 3, "Z")
        @ Euler((math.radians(rot_tilt_deg[0]), math.radians(rot_tilt_deg[1]), 0.0), "XYZ").to_matrix()
    )
    cvec = Vector(center)
    rng = random.Random(seed)
    contour = _make_rock_contour(sides, seed, aspect_xy=aspect_xy, crevice_count=2 if sides <= 7 else 3)

    # Crisp stepped horizontal strata profile (sheer angled faces + crisp horizontal ledge setbacks)
    if strata_steps <= 1:
        rings = [(-0.56, 1.08), (-0.08, 1.01), (0.00, 0.94), (0.42, 0.89), (0.50, 0.80)]
    elif strata_steps == 2:
        rings = [
            (-0.58, 1.10),
            (-0.07, 1.03),  # Lower sheer cliff wall
            (-0.01, 0.90),  # Crisp horizontal strata ledge setback
            (0.05, 0.93),   # Slight upper sandstone overhang lip
            (0.42, 0.85),   # Upper sheer cliff wall
            (0.50, 0.77),   # Top rim bevel
        ]
    else:
        rings = [
            (-0.58, 1.12),
            (-0.24, 1.05),
            (-0.18, 0.94),  # Ledge 1 setback
            (-0.12, 0.97),  # Ledge 1 lip
            (0.14, 0.90),
            (0.20, 0.81),   # Ledge 2 setback
            (0.25, 0.83),   # Ledge 2 lip
            (0.44, 0.78),
            (0.50, 0.71),
        ]

    # Subtle per-ring shear tilt & vertex strata variation so cliff walls feel chiseled
    ring_verts = []
    shear_slope_x = rng.uniform(-0.05, 0.05) * sx
    shear_slope_y = rng.uniform(-0.05, 0.05) * sy
    for r_idx, (z_norm, r_sc) in enumerate(rings):
        rv = []
        shear_x = (0.5 - z_norm) * shear_slope_x
        shear_y = (0.5 - z_norm) * shear_slope_y
        for k, (ca, sa, blocky) in enumerate(contour):
            jit = 1.0 + (0.05 * math.sin(k * 2.3 + r_idx * 1.9 + seed) if r_idx > 0 else 0.0)
            z_jit = (0.025 * math.cos(k * 1.7 + seed * 0.5) * sz) if (0 < r_idx < len(rings) - 1) else 0.0
            r_tot = r_sc * blocky * jit
            lp = Vector((ca * sx * r_tot + shear_x, sa * sy * r_tot + shear_y, z_norm * sz + z_jit))
            rv.append(bm_rock.verts.new(cvec + (rot_m @ lp)))
        ring_verts.append(rv)

    for r_i in range(len(ring_verts) - 1):
        r0 = ring_verts[r_i]
        r1 = ring_verts[r_i + 1]
        for k in range(sides):
            kn = (k + 1) % sides
            bm_rock.faces.new([r0[k], r0[kn], r1[kn], r1[k]])

    bot_c = bm_rock.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, rings[0][0] * sz))))
    top_c = bm_rock.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, rings[-1][0] * sz))))
    r_bot = ring_verts[0]
    r_top = ring_verts[-1]
    for k in range(sides):
        kn = (k + 1) % sides
        bm_rock.faces.new([bot_c, r_bot[kn], r_bot[k]])
        bm_rock.faces.new([top_c, r_top[k], r_top[kn]])

    # Lush overhanging emerald meadow grass cap draping cleanly over the top cliff rim
    if add_grass_cap and bm_grass is not None:
        top_z = rings[-1][0] * sz
        top_r = rings[-1][1]
        cap_thick = min(0.54, max(0.26, sz * 0.075))
        cap_rings = [
            (top_z - cap_thick * 0.35, top_r * 0.96),
            (top_z + cap_thick * 0.16, top_r * 1.10),  # Crisp overhanging turf lip
            (top_z + cap_thick * 0.68, top_r * 1.02),
            (top_z + cap_thick * 1.05, top_r * 0.80),
        ]
        g_verts = []
        for g_idx, (gz, gr) in enumerate(cap_rings):
            gv = []
            for k, (ca, sa, blocky) in enumerate(contour):
                # Scalloped turf overhang waves draping down slightly over rock crevices (refs 03, 04, 13)
                drape = (-0.26 * cap_thick * max(0.0, math.sin(k * 2.5 + seed * 1.1))) if g_idx == 1 else 0.0
                lip_wave = (math.cos(k * 1.9 + seed * 0.7) * 0.10 * cap_thick) if g_idx in (1, 2) else 0.0
                lp = Vector((ca * sx * gr * blocky, sa * sy * gr * blocky, gz + drape + lip_wave))
                gv.append(bm_grass.verts.new(cvec + (rot_m @ lp)))
            g_verts.append(gv)
        for g_i in range(len(g_verts) - 1):
            g0, g1 = g_verts[g_i], g_verts[g_i + 1]
            for k in range(sides):
                kn = (k + 1) % sides
                bm_grass.faces.new([g0[k], g0[kn], g1[kn], g1[k]])
        gb_c = bm_grass.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, cap_rings[0][0]))))
        gt_c = bm_grass.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, cap_rings[-1][0] + cap_thick * 0.12))))
        for k in range(sides):
            kn = (k + 1) % sides
            bm_grass.faces.new([gb_c, g_verts[0][kn], g_verts[0][k]])
            bm_grass.faces.new([gt_c, g_verts[-1][k], g_verts[-1][kn]])


def _build_beveled_rock_tier(bm, center, scale_xyz, seed=1, rot_z_deg=0.0, sides=7, flat_cap=False):
    """Build a crisp angular sandstone rock mass (helper for standalone rocks & arches)."""
    _build_sandstone_block(
        bm, None, center, scale_xyz, seed=seed, rot_z_deg=rot_z_deg,
        sides=sides, strata_steps=1 if flat_cap else 2, aspect_xy=(1.12, 0.92), add_grass_cap=False
    )


def add_faceted_rock(bm, center, scale_xyz=(2.0, 2.0, 1.5), seed=1, rot_z_deg=0.0, rot_tilt_deg=(0.0, 0.0)):
    """Crisp angular sandstone boulder / outcrop."""
    _build_sandstone_block(
        bm, None, center, scale_xyz, seed=seed, rot_z_deg=rot_z_deg,
        sides=6, strata_steps=1, aspect_xy=(1.22, 0.86), add_grass_cap=False,
        rot_tilt_deg=rot_tilt_deg,
    )


def add_mossy_boulder_cluster(bm_rock, bm_grass, center, base_scale=(2.2, 1.8, 1.4),
                              count=3, seed=1, has_moss=True, rot_z_deg=0.0):
    """
    Build an organic cluster of 1 primary angular sandstone boulder + companion smaller rocks
    tucked around it, optionally crowned with an emerald moss cap (refs 02, 03, 04, 05, 13, 15).
    """
    cx, cy, cz = center
    sx, sy, sz = base_scale
    rng = random.Random(seed)
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 3, "Z")

    # Anchor boulder
    _build_sandstone_block(
        bm_rock, bm_grass if has_moss else None,
        Vector((cx, cy, cz + sz * 0.10)),
        (sx, sy, sz),
        seed=seed * 19 + 1, rot_z_deg=rot_z_deg,
        sides=6, strata_steps=1, aspect_xy=(1.24, 0.84),
        add_grass_cap=has_moss,
        rot_tilt_deg=(rng.uniform(-7.0, 7.0), rng.uniform(-7.0, 7.0)),
    )

    # Companion smaller boulders & pebbles tucked tightly around base
    for i in range(max(0, count - 1)):
        ang = math.radians(rot_z_deg + 75.0 + i * (250.0 / max(1, count - 1)) + rng.uniform(-25.0, 25.0))
        dist_f = rng.uniform(0.75, 1.05)
        sub_sc = rng.uniform(0.42, 0.68)
        off = rot_m @ Vector((math.cos(ang) * sx * dist_f, math.sin(ang) * sy * dist_f, -sz * rng.uniform(0.12, 0.28)))
        sub_moss = has_moss and (i == 0 and sub_sc >= 0.56)
        _build_sandstone_block(
            bm_rock, bm_grass if sub_moss else None,
            Vector((cx, cy, cz)) + off,
            (sx * sub_sc, sy * sub_sc * rng.uniform(0.85, 1.15), sz * sub_sc * rng.uniform(0.75, 1.05)),
            seed=seed * 31 + i * 7 + 3, rot_z_deg=rot_z_deg + rng.uniform(-65.0, 65.0),
            sides=5 if sub_sc < 0.52 else 6, strata_steps=1,
            aspect_xy=(1.18, 0.86), add_grass_cap=sub_moss,
            rot_tilt_deg=(rng.uniform(-12.0, 12.0), rng.uniform(-12.0, 12.0)),
        )


def _make_monolithic_contour(sides, seed, aspect_xy=(1.0, 1.0), fissure_count=3):
    """Generate an asymmetrical faceted cliff contour with deep vertical/angled rock fissures and broad ribs."""
    rng = random.Random(seed)
    fissure_indices = set()
    if fissure_count > 0 and sides >= 6:
        c0 = rng.randrange(sides)
        for ci in range(fissure_count):
            fissure_indices.add((c0 + (sides * ci) // fissure_count) % sides)
    pts = []
    for k in range(sides):
        ang = (2.0 * math.pi * k) / sides + rng.uniform(-0.18, 0.18)
        broad_rib = (
            0.96
            + 0.18 * math.cos(ang * 2.0 + seed * 0.67)
            + 0.11 * math.sin(ang * 3.0 - seed * 1.09)
            + rng.uniform(-0.06, 0.06)
        )
        if k in fissure_indices:
            broad_rib *= 0.64
        elif ((k - 1) % sides) in fissure_indices or ((k + 1) % sides) in fissure_indices:
            broad_rib *= 1.07
        pts.append((ang, aspect_xy[0], aspect_xy[1], broad_rib))
    return pts


def _build_monolithic_cliff_slab(
    bm_rock, bm_grass, base_center, scale_xyz, seed=1, rot_z_deg=0.0,
    sides=10, aspect_xy=(1.15, 0.88), taper_top=0.66, fissure_count=3,
    twist_rad=0.14, top_slope=(0.0, 0.0), ridge_crest=0.08,
    add_grass_cap=False, grass_thick=0.85,
):
    """
    Build a tall, cohesive monolithic cliff wall or tapered mountain rib with persistent
    vertical/angled rock fissures, sloped organic silhouette (no cake-tier steps or boxy
    flat cube crowns), and thick lush grass cap ONLY when placed as a major plateau.
    base_center is the bottom anchor (bx, by, bz); Z spans [bz - 0.08*sz, bz + sz].
    """
    sx, sy, sz = scale_xyz
    cvec = Vector(base_center)
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 3, "Z")
    rng = random.Random(seed)
    contour = _make_monolithic_contour(sides, seed, aspect_xy=aspect_xy, fissure_count=fissure_count)

    # Continuous tapering rock wall profile (broad foothill skirt -> sheer fluted cliff -> tapered shoulder)
    rings = [
        (-0.08, 1.14),
        (0.08, 1.00),
        (0.36, 0.91),
        (0.68, 0.80),
        (0.91, taper_top * 1.05),
        (1.00, taper_top),
    ]

    ring_verts = []
    shear_x = rng.uniform(-0.06, 0.06) * sx
    shear_y = rng.uniform(-0.06, 0.06) * sy
    slope_x, slope_y = top_slope
    crest_ang = rng.uniform(0.0, math.pi)
    crest_cx, crest_cy = math.cos(crest_ang), math.sin(crest_ang)

    for r_idx, (z_norm, r_sc) in enumerate(rings):
        rv = []
        ang_drift = z_norm * twist_rad
        for k, (base_ang, ax, ay, rib_r) in enumerate(contour):
            ang = base_ang + ang_drift
            ca, sa = math.cos(ang), math.sin(ang)
            jit = 1.0 + (0.035 * math.sin(k * 2.1 + r_idx * 1.3 + seed) if r_idx > 0 else 0.0)
            r_tot = r_sc * rib_r * jit
            lx = ca * sx * 0.5 * ax * r_tot + (1.0 - max(0.0, z_norm)) * shear_x
            ly = sa * sy * 0.5 * ay * r_tot + (1.0 - max(0.0, z_norm)) * shear_y
            lz = z_norm * sz
            if r_idx >= len(rings) - 2:
                top_w = 1.0 if r_idx == len(rings) - 1 else 0.55
                if add_grass_cap:
                    # Gentle natural plateau roll (no steep ridge spikes under grass)
                    lz += (0.025 * math.sin(k * 1.6 + seed) * sz) * top_w
                else:
                    # Sloped, chiseled organic rock ridge crest (no flat horizontal cube lids!)
                    nx_u = ca * ax
                    ny_u = sa * ay
                    ridge_proj = abs(nx_u * crest_cx + ny_u * crest_cy)
                    lz += (slope_x * nx_u + slope_y * ny_u + ridge_crest * (0.4 - ridge_proj)) * sz * top_w
            rv.append(bm_rock.verts.new(cvec + (rot_m @ Vector((lx, ly, lz)))))
        ring_verts.append(rv)

    for r_i in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[r_i], ring_verts[r_i + 1]
        for k in range(sides):
            kn = (k + 1) % sides
            bm_rock.faces.new([r0[k], r0[kn], r1[kn], r1[k]])

    bot_c = bm_rock.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, rings[0][0] * sz))))
    top_peak_z = sz * (1.01 if add_grass_cap else (1.0 + ridge_crest * 0.65))
    top_c = bm_rock.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, top_peak_z))))
    for k in range(sides):
        kn = (k + 1) % sides
        bm_rock.faces.new([bot_c, ring_verts[0][kn], ring_verts[0][k]])
        bm_rock.faces.new([top_c, ring_verts[-1][k], ring_verts[-1][kn]])

    # Thick lush overhanging emerald grass plateau cap (ONLY on major wide plateaus)
    if add_grass_cap and bm_grass is not None:
        top_z = sz
        top_r = taper_top
        cap_t = max(0.58, min(1.25, grass_thick))
        cap_rings = [
            (top_z - cap_t * 0.35, top_r * 0.94),
            (top_z + cap_t * 0.14, top_r * 1.07),
            (top_z + cap_t * 0.62, top_r * 0.96),
            (top_z + cap_t * 0.98, top_r * 0.68),
        ]
        g_verts = []
        ang_drift = twist_rad
        for g_idx, (gz, gr) in enumerate(cap_rings):
            gv = []
            for k, (base_ang, ax, ay, rib_r) in enumerate(contour):
                ang = base_ang + ang_drift
                ca, sa = math.cos(ang), math.sin(ang)
                drape = (-0.28 * cap_t * max(0.0, math.sin(k * 2.3 + seed))) if g_idx == 1 else 0.0
                roll = 0.025 * math.sin(k * 1.6 + seed) * sz
                lx = ca * sx * 0.5 * ax * gr * rib_r
                ly = sa * sy * 0.5 * ay * gr * rib_r
                gv.append(bm_grass.verts.new(cvec + (rot_m @ Vector((lx, ly, gz + drape + roll)))))
            g_verts.append(gv)
        for g_i in range(len(g_verts) - 1):
            g0, g1 = g_verts[g_i], g_verts[g_i + 1]
            for k in range(sides):
                kn = (k + 1) % sides
                bm_grass.faces.new([g0[k], g0[kn], g1[kn], g1[k]])
        gb_c = bm_grass.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, cap_rings[0][0]))))
        gt_c = bm_grass.verts.new(cvec + (rot_m @ Vector((0.0, 0.0, cap_rings[-1][0] + cap_t * 0.18))))
        for k in range(sides):
            kn = (k + 1) % sides
            bm_grass.faces.new([gb_c, g_verts[0][kn], g_verts[0][k]])
            bm_grass.faces.new([gt_c, g_verts[-1][k], g_verts[-1][kn]])


def add_layered_cliff_formation(bm_rock, bm_grass, base_center, size_xyz, tiers=4, seed=1, rot_z_deg=0.0):
    """
    Build a tall, cohesive monolithic anime cliff wall / mountain peak with bold
    vertical/angled rock fissures and buttresses, sloped organic silhouette (no stacked
    cake-blocks or boxy floating crowns), and thick lush grass caps ONLY on major wide plateaus.
    """
    bx, by, bz = base_center
    sx, sy, sz = size_xyz
    rng = random.Random(seed)
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 3, "Z")
    # Convert legacy diameter-like size_xyz into clean monolith span matching safe clearance bounds
    span_x = sx * 1.12
    span_y = sy * 1.06

    if tiers <= 3:
        # Coastal headland / shrine cliff wall: single cohesive fissured wall + 1 wide top grass plateau
        _build_monolithic_cliff_slab(
            bm_rock, bm_grass,
            Vector((bx, by, bz)),
            (span_x, span_y, sz),
            seed=seed * 17 + 1, rot_z_deg=rot_z_deg,
            sides=10, aspect_xy=(1.18, 0.86), taper_top=0.84,
            fissure_count=3, twist_rad=rng.uniform(-0.12, 0.12),
            add_grass_cap=True, grass_thick=min(1.05, max(0.60, sz * 0.08)),
        )
        # 2 tall flanking vertical rock buttresses (NO grass stripe on buttresses!)
        for b_i, side_s in enumerate((-1.0, 1.0)):
            b_off = rot_m @ Vector((side_s * sx * 0.22, rng.uniform(-0.12, 0.12) * sy, 0.0))
            _build_monolithic_cliff_slab(
                bm_rock, None,
                Vector((bx, by, bz)) + b_off,
                (span_x * 0.54, span_y * 0.52, sz * rng.uniform(0.84, 0.95)),
                seed=seed * 31 + b_i * 7, rot_z_deg=rot_z_deg + side_s * rng.uniform(14.0, 28.0),
                sides=8, aspect_xy=(1.12, 0.88), taper_top=0.68,
                fissure_count=2, twist_rad=rng.uniform(-0.14, 0.14),
                top_slope=(side_s * 0.08, rng.uniform(-0.06, 0.06)), ridge_crest=0.06,
                add_grass_cap=False,
            )
        return

    # Tall mountain massif / waterfall cliff wall (tiers >= 4):
    # 1. Broad, tall monolithic cliff core rising continuously from base to summit (no cake tiers!)
    is_tall_peak = (tiers >= 5)
    _build_monolithic_cliff_slab(
        bm_rock, bm_grass,
        Vector((bx, by, bz)),
        (span_x * 0.98, span_y * 0.94, sz),
        seed=seed * 19 + 1, rot_z_deg=rot_z_deg,
        sides=12, aspect_xy=(1.16, 0.86),
        taper_top=0.68 if is_tall_peak else 0.76,
        fissure_count=4, twist_rad=rng.uniform(-0.14, 0.14),
        top_slope=(rng.uniform(-0.09, 0.09), rng.uniform(-0.09, 0.09)),
        ridge_crest=0.06 if is_tall_peak else 0.04,
        add_grass_cap=(tiers == 4), grass_thick=1.10,
    )

    # 2. ONE wide grassy terrace wing on one flank (major flat shelf, never a stripe on every tier)
    sh_side = -1.0 if (seed % 2 == 0) else 1.0
    sh_off = rot_m @ Vector((sh_side * sx * 0.24, -sy * 0.08, 0.0))
    sh_h = sz * rng.uniform(0.46, 0.56)
    _build_monolithic_cliff_slab(
        bm_rock, bm_grass,
        Vector((bx, by, bz)) + sh_off,
        (span_x * 0.64, span_y * 0.60, sh_h),
        seed=seed * 37 + 9, rot_z_deg=rot_z_deg + sh_side * rng.uniform(14.0, 26.0),
        sides=9, aspect_xy=(1.18, 0.88), taper_top=0.84,
        fissure_count=3, twist_rad=rng.uniform(-0.10, 0.10),
        add_grass_cap=True, grass_thick=1.05,
    )

    # 3. Tall interlocking vertical/angled rock buttress ribs framing deep vertical fissures (NO grass caps)
    n_but = 3 if tiers == 4 else 4
    for b_i in range(n_but):
        ang = math.radians(rot_z_deg + 35.0 + b_i * (360.0 / n_but) + rng.uniform(-18.0, 18.0))
        b_h = sz * rng.uniform(0.76, 0.93)
        b_pos = Vector((
            bx + math.cos(ang) * sx * rng.uniform(0.20, 0.28),
            by + math.sin(ang) * sy * rng.uniform(0.20, 0.28),
            bz,
        ))
        _build_monolithic_cliff_slab(
            bm_rock, None, b_pos,
            (span_x * rng.uniform(0.48, 0.58), span_y * rng.uniform(0.46, 0.56), b_h),
            seed=seed * 83 + b_i * 11, rot_z_deg=math.degrees(ang) + rng.uniform(-18.0, 18.0),
            sides=8, aspect_xy=(1.14, 0.86), taper_top=0.62,
            fissure_count=2, twist_rad=rng.uniform(-0.15, 0.15),
            top_slope=(math.cos(ang) * -0.10, math.sin(ang) * -0.10),
            ridge_crest=0.07, add_grass_cap=False,
        )


def add_distant_cliffed_island(bm_rock, bm_grass, bm_sand, center, footprint_xy, cliff_h, peak_h, seed=1, rot_z_deg=0.0):
    """
    Build a broad, sloped, jagged-ridge coastal sea island (matching refs 03 & 05)
    with sweeping concave ridge slopes, multi-peak volcanic silhouette, and lush grassy foothills
    — no stepped pyramid boxes.
    """
    cx, cy, cz = center
    fx, fy = footprint_xy
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 3, "Z")
    hx, hy = fx * 0.58, fy * 0.55
    eff_peak = min(max(peak_h - cz, cliff_h + 6.0), cliff_h + 0.38 * min(fx, fy))
    eff_shelf = cliff_h * 0.62

    n_ang = 32
    n_rad = 10

    def eval_island_pt(r, theta):
        # Elongated asymmetrical coastline with broad coastal headland spit along +X
        r_coast = (
            1.0
            + 0.30 * math.cos(theta - 0.20)
            + 0.16 * math.cos(2.0 * theta + seed * 0.41)
            + 0.08 * math.sin(3.0 * theta - seed * 0.73)
        )
        lx = math.cos(theta) * hx * r * r_coast
        ly = math.sin(theta) * hy * r * r_coast

        # Broad rolling coastal island meadow & headland shelf tapering cleanly into sea
        shelf = eff_shelf * max(0.0, 1.0 - (r ** 2.6))
        bluff = cliff_h * 0.28 * max(0.0, -lx / max(1.0, hx)) * max(0.0, 1.0 - r * r)

        # Broad, sloped jagged-ridge mountain peak (softened summit crest, not a pointy needle)
        dx1 = (lx + 0.14 * fx) / max(1.0, fx * 0.38)
        dy1 = (ly - 0.04 * fy) / max(1.0, fy * 0.32)
        d1 = math.sqrt(dx1 * dx1 + dy1 * dy1 + 0.10) - math.sqrt(0.10)
        rib1 = 1.0 + 0.18 * math.cos(theta * 5.0 + seed * 0.9) * min(1.0, d1 * 1.6) + 0.10 * math.sin(theta * 7.0 - seed * 1.3)
        pk1 = max(0.0, eff_peak - eff_shelf * 0.42) * math.exp(-((d1 * 1.20) ** 1.42)) * rib1

        # Secondary jagged shoulder ridge along island spine
        dx2 = (lx - 0.18 * fx) / max(1.0, fx * 0.26)
        dy2 = (ly + 0.03 * fy) / max(1.0, fy * 0.22)
        d2 = math.sqrt(dx2 * dx2 + dy2 * dy2 + 0.08) - math.sqrt(0.08)
        rib2 = 1.0 + 0.14 * math.sin(theta * 4.0 + seed * 0.6) * min(1.0, d2 * 1.6)
        pk2 = max(0.0, eff_peak - eff_shelf * 0.42) * 0.58 * math.exp(-((d2 * 1.30) ** 1.45)) * rib2

        # Craggy ridge spine modulation
        ridge_jag = 1.5 * math.sin(lx * 0.12 + seed * 0.8) * math.exp(-min(d1, d2) * 0.85)
        edge_drop = -3.4 * max(0.0, (r - 0.88) / 0.12)
        lz = cz + max(-0.2, shelf + bluff + max(pk1, pk2) + ridge_jag) + edge_drop
        if r >= 0.999:
            lz = cz - 0.2
        return Vector((cx, cy, 0.0)) + (rot_m @ Vector((lx, ly, lz)))

    # Precompute world-space points for radial grid
    apex_pt = eval_island_pt(0.0, 0.0)
    rings_pts = []
    for r_i in range(1, n_rad + 1):
        r = r_i / float(n_rad)
        row = []
        for a_i in range(n_ang):
            theta = (2.0 * math.pi * a_i) / n_ang
            row.append(eval_island_pt(r, theta))
        rings_pts.append(row)

    def emit_face(pts):
        # Compute face normal & centroid to route cleanly into rock / grass / sand bmesh
        e1 = pts[1] - pts[0]
        e2 = pts[2] - pts[0]
        nrm = e1.cross(e2)
        nlen = nrm.length
        nz = (nrm.z / nlen) if nlen > 1e-6 else 1.0
        z_avg = sum(p.z for p in pts) / len(pts)

        if z_avg < 1.15 and bm_sand is not None:
            target_bm = bm_sand
        elif nz < 0.62 or (z_avg > cliff_h * 0.85 + 5.0 and nz < 0.86):
            target_bm = bm_rock
        else:
            target_bm = bm_grass
        vs = [target_bm.verts.new(p) for p in pts]
        target_bm.faces.new(vs)

    # Inner fan around apex
    first_ring = rings_pts[0]
    for a_i in range(n_ang):
        a_n = (a_i + 1) % n_ang
        emit_face([apex_pt, first_ring[a_i], first_ring[a_n]])

    # Radial quads outward to shoreline
    for r_i in range(len(rings_pts) - 1):
        r0 = rings_pts[r_i]
        r1 = rings_pts[r_i + 1]
        for a_i in range(n_ang):
            a_n = (a_i + 1) % n_ang
            emit_face([r0[a_i], r1[a_i], r1[a_n], r0[a_n]])


def _catmull_rom_pt(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def add_layered_mountain_range(bm, ridge_pts, width_base, base_z=-4.0, peak_max_ref=75.0, seed=1, closed=False):
    """
    Build a continuous sweeping anime coastal/horizon mountain ridge along ridge_pts=[(x,y,h),...]
    using Catmull-Rom spline ridgelines, concave volcanic-style sweeping slopes, smooth sea-level
    foothill tapers (or closed=True seamless 360-deg loop), and height-mapped UVs.
    """
    if len(ridge_pts) < 2:
        return
    uv_layer = bm.loops.layers.uv.verify()

    if closed:
        raw_pts = [Vector((px, py, pz)) for px, py, pz in ridge_pts]
        dense = []
        n_raw = len(raw_pts)
        for idx in range(n_raw):
            p0 = raw_pts[(idx - 1) % n_raw]
            p1 = raw_pts[idx]
            p2 = raw_pts[(idx + 1) % n_raw]
            p3 = raw_pts[(idx + 2) % n_raw]
            steps = 4
            for s in range(steps):
                t = s / float(steps)
                pt = _catmull_rom_pt(p0, p1, p2, p3, t)
                if s > 0:
                    saddle_dip = 1.0 - 0.12 * math.sin(t * math.pi)
                    pt.z = base_z + max(0.2, (pt.z - base_z) * saddle_dip)
                dense.append((pt.x, pt.y, pt.z))
    else:
        p_start = Vector((ridge_pts[0][0], ridge_pts[0][1], 0.0))
        p_next = Vector((ridge_pts[1][0], ridge_pts[1][1], 0.0))
        d_start = (p_start - p_next).normalized()
        p_end = Vector((ridge_pts[-1][0], ridge_pts[-1][1], 0.0))
        p_prev = Vector((ridge_pts[-2][0], ridge_pts[-2][1], 0.0))
        d_end = (p_end - p_prev).normalized()

        raw_pts = [
            Vector((p_start.x + d_start.x * width_base * 1.35, p_start.y + d_start.y * width_base * 1.35, base_z)),
            Vector((p_start.x + d_start.x * width_base * 0.65, p_start.y + d_start.y * width_base * 0.65, ridge_pts[0][2] * 0.30)),
            *[Vector((px, py, pz)) for px, py, pz in ridge_pts],
            Vector((p_end.x + d_end.x * width_base * 0.65, p_end.y + d_end.y * width_base * 0.65, ridge_pts[-1][2] * 0.30)),
            Vector((p_end.x + d_end.x * width_base * 1.35, p_end.y + d_end.y * width_base * 1.35, base_z)),
        ]
        dense = []
        n_raw = len(raw_pts)
        for idx in range(n_raw - 1):
            p0 = raw_pts[max(0, idx - 1)]
            p1 = raw_pts[idx]
            p2 = raw_pts[idx + 1]
            p3 = raw_pts[min(n_raw - 1, idx + 2)]
            steps = 4
            for s in range(steps):
                t = s / float(steps)
                pt = _catmull_rom_pt(p0, p1, p2, p3, t)
                if 1 <= idx <= n_raw - 3 and s > 0:
                    saddle_dip = 1.0 - 0.14 * math.sin(t * math.pi)
                    pt.z = base_z + max(0.2, (pt.z - base_z) * saddle_dip)
                dense.append((pt.x, pt.y, pt.z))
        dense.append((raw_pts[-1].x, raw_pts[-1].y, raw_pts[-1].z))

    sections = []
    n_pts = len(dense)
    for i, (px, py, pz) in enumerate(dense):
        if closed:
            p_prev_i = dense[(i - 1) % n_pts]
            p_next_i = dense[(i + 1) % n_pts]
            tang = Vector((p_next_i[0] - p_prev_i[0], p_next_i[1] - p_prev_i[1], 0.0)).normalized()
            taper = 1.0
        else:
            if i == 0:
                tang = Vector((dense[1][0] - px, dense[1][1] - py, 0.0)).normalized()
            elif i == n_pts - 1:
                tang = Vector((px - dense[-2][0], py - dense[-2][1], 0.0)).normalized()
            else:
                tang = Vector((dense[i + 1][0] - dense[i - 1][0], dense[i + 1][1] - dense[i - 1][1], 0.0)).normalized()
            end_t = min(i / 6.0, (n_pts - 1 - i) / 6.0, 1.0)
            taper = 0.04 + 0.96 * (end_t * end_t * (3.0 - 2.0 * end_t))
        perp = Vector((-tang.y, tang.x, 0.0))

        w_l = width_base * (0.94 + 0.14 * math.sin(i * 0.7 + seed)) * taper
        w_r = width_base * (0.94 + 0.14 * math.cos(i * 0.6 - seed)) * taper
        h_eff = max(base_z + 0.3, pz)
        dh = h_eff - base_z

        pts_sec = [
            Vector((px, py, base_z)) - perp * w_l,
            Vector((px, py, base_z + dh * 0.10)) - perp * (w_l * 0.76),
            Vector((px, py, base_z + dh * 0.28)) - perp * (w_l * 0.50),
            Vector((px, py, base_z + dh * 0.60)) - perp * (w_l * 0.24),
            Vector((px, py, h_eff)),
            Vector((px, py, base_z + dh * 0.60)) + perp * (w_r * 0.24),
            Vector((px, py, base_z + dh * 0.28)) + perp * (w_r * 0.50),
            Vector((px, py, base_z + dh * 0.10)) + perp * (w_r * 0.76),
            Vector((px, py, base_z)) + perp * w_r,
        ]
        verts_sec = [bm.verts.new(pt) for pt in pts_sec]
        sections.append(verts_sec)

    def set_uv(face):
        for loop in face.loops:
            co = loop.vert.co
            u_val = (co.x + co.y) * 0.0035
            v_val = max(0.02, min(0.98, (co.z - (-1.0)) / max(10.0, peak_max_ref)))
            loop[uv_layer].uv = (u_val, v_val)

    span_count = len(sections) if closed else len(sections) - 1
    for s_i in range(span_count):
        v0 = sections[s_i]
        v1 = sections[(s_i + 1) % len(sections)]
        for k in range(8):
            f = bm.faces.new([v0[k], v1[k], v1[k + 1], v0[k + 1]])
            set_uv(f)


def add_waterfall_cascade(bm, top_center, bot_center, width_top, width_bot, lip_out=2.2, segs_u=12, segs_v=14):
    """
    Build a curved S-profile waterfall ribbon with dedicated [0..1] UVs
    (u across width, v=0 at top crest -> v=1 at plunge base) for animated foam shaders.
    """
    uv_layer = bm.loops.layers.uv.verify()
    p0 = Vector(top_center)
    p1 = Vector(bot_center)
    horiz = Vector((p1.x - p0.x, p1.y - p0.y, 0.0))
    if horiz.length < 1e-4:
        fwd = Vector((0.0, -1.0, 0.0))
    else:
        fwd = horiz.normalized()
    right = Vector((fwd.y, -fwd.x, 0.0)).normalized()

    grid = []
    for iv in range(segs_v + 1):
        v = iv / segs_v
        # Smooth parabolic water arc at crest (curving outward before plunging down)
        arc = math.sin(v * math.pi) * lip_out * (1.0 - 0.35 * v)
        z = p0.z + (p1.z - p0.z) * (v ** 1.35)
        xy = Vector((p0.x, p0.y, 0.0)).lerp(Vector((p1.x, p1.y, 0.0)), v) + fwd * arc
        w = width_top + (width_bot - width_top) * v
        row = []
        for iu in range(segs_u + 1):
            u = iu / segs_u
            lateral = (u - 0.5) * w
            # Subtle vertical fluted ripple across the curtain
            ripple = math.sin(u * math.pi * 4.0) * 0.22 * math.sin(v * math.pi)
            pt = Vector((xy.x, xy.y, z)) + right * lateral + fwd * ripple
            row.append((bm.verts.new(pt), u, v))
        grid.append(row)

    for iv in range(segs_v):
        for iu in range(segs_u):
            v00, u00, w00 = grid[iv][iu]
            v10, u10, w10 = grid[iv][iu + 1]
            v11, u11, w11 = grid[iv + 1][iu + 1]
            v01, u01, w01 = grid[iv + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            uvs = [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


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


def add_ramp_wedge(bm, start_center, width, run_len, total_rise, direction="+Y", lead_in=0.35):
    """
    Build a smooth invisible wedge ramp covering a staircase from ground (with lead_in)
    to top landing so Godot CharacterBody3D glides effortlessly without snagging on steps.
    """
    sx, sy, sz = start_center
    hw = width * 0.5
    # Slight upward lift above step noses (+0.04m) so capsule contacts smooth slope, not step riser
    z0 = sz - 0.05
    z1 = sz + total_rise + 0.04

    if direction == "+Y":
        d = Vector((0.0, 1.0, 0.0))
        side = Vector((1.0, 0.0, 0.0))
    elif direction == "-Y":
        d = Vector((0.0, -1.0, 0.0))
        side = Vector((1.0, 0.0, 0.0))
    elif direction == "+X":
        d = Vector((1.0, 0.0, 0.0))
        side = Vector((0.0, 1.0, 0.0))
    else:
        d = Vector((-1.0, 0.0, 0.0))
        side = Vector((0.0, 1.0, 0.0))

    p_start = Vector((sx, sy, z0)) - d * lead_in
    p_end_bot = Vector((sx, sy, z0)) + d * (run_len + 0.15)
    p_end_top = Vector((sx, sy, z1)) + d * (run_len + 0.15)
    p_start_top = Vector((sx, sy, sz + 0.02)) - d * lead_in

    v00 = bm.verts.new(p_start - side * hw)
    v01 = bm.verts.new(p_start + side * hw)
    v10 = bm.verts.new(p_end_bot - side * hw)
    v11 = bm.verts.new(p_end_bot + side * hw)
    v20 = bm.verts.new(p_end_top - side * hw)
    v21 = bm.verts.new(p_end_top + side * hw)
    v30 = bm.verts.new(p_start_top - side * hw)
    v31 = bm.verts.new(p_start_top + side * hw)

    # Top sloped surface + sides + bottom + ends
    bm.faces.new([v30, v31, v21, v20])
    bm.faces.new([v00, v10, v11, v01])
    bm.faces.new([v00, v30, v20, v10])
    bm.faces.new([v01, v11, v21, v31])
    bm.faces.new([v00, v01, v31, v30])
    bm.faces.new([v10, v20, v21, v11])


def add_stairs(bm, start_center, width, run_len, total_rise, num_steps, direction="+Y", bm_ramp=None):
    step_d = run_len / num_steps
    step_h = total_rise / num_steps
    sx, sy, sz = start_center
    for i in range(num_steps):
        h = (i + 1) * step_h
        if direction == "+Y":
            cx, cy, size = sx, sy + (i + 0.5) * step_d, (width, step_d + 0.02, h)
        elif direction == "-Y":
            cx, cy, size = sx, sy - (i + 0.5) * step_d, (width, step_d + 0.02, h)
        elif direction == "+X":
            cx, cy, size = sx + (i + 0.5) * step_d, sy, (step_d + 0.02, width, h)
        else:
            cx, cy, size = sx - (i + 0.5) * step_d, sy, (step_d + 0.02, width, h)
        add_box(bm, (cx, cy, sz + h * 0.5), size)
    if bm_ramp is not None:
        add_ramp_wedge(bm_ramp, start_center, width + 0.16, run_len, total_rise, direction=direction)


def add_curved_roof_shell(
    bm, center_xy, z_eaves, width_x, depth_y, ridge_height, ridge_len_x,
    thickness=0.16, nx=16, ny=10, corner_lift=0.55, eave_sag=0.35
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
        slope = (1.0 - t) ** 1.48
        z = z_eaves + ridge_height * slope - eave_sag * math.sin(t * math.pi) * 0.35
        z += corner_lift * (abs(u) ** 2.2) * (abs(v) ** 2.2) + (max(abs(u), abs(v)) ** 3.0) * 0.18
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
    add_box(bm_stone, (x, y, z + 0.10 * s), (0.64 * s, 0.64 * s, 0.20 * s))
    add_cylinder(bm_stone, (x, y, z + 0.20 * s), (x, y, z + 0.96 * s), 0.15 * s, 0.11 * s, segments=6)
    add_box(bm_stone, (x, y, z + 1.04 * s), (0.50 * s, 0.50 * s, 0.16 * s))
    add_box(bm_glow, (x, y, z + 1.28 * s), (0.30 * s, 0.30 * s, 0.32 * s))
    add_cylinder(bm_stone, (x, y, z + 1.44 * s), (x, y, z + 1.75 * s), 0.50 * s, 0.10 * s, segments=6)
    add_sphere(bm_stone, (x, y, z + 1.81 * s), 0.09 * s, subdivisions=1)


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


def add_shimenawa_rope(bm_rope, bm_shide, p0, p1, sag=0.22, max_r=0.14):
    """Braided sacred shimenawa rope + white zig-zag shide streamers (refs 01, 03, 07)."""
    v0, v1 = Vector(p0), Vector(p1)
    pts, rads = [], []
    steps = 8
    for i in range(steps + 1):
        t = i / steps
        p = v0.lerp(v1, t)
        p.z -= sag * math.sin(t * math.pi)
        pts.append(p)
        rads.append(max_r * (0.38 + 0.62 * math.sin(t * math.pi)))
    add_tapered_branch(bm_rope, pts, rads, segments=7)

    # White zig-zag shide paper streamers
    for t in (0.24, 0.42, 0.58, 0.76):
        sp = v0.lerp(v1, t)
        sp.z -= sag * math.sin(t * math.pi) + 0.08
        add_box(bm_shide, (sp.x, sp.y, sp.z - 0.10), (0.14, 0.04, 0.22), (0, 0, 0.22))
        add_box(bm_shide, (sp.x + 0.04, sp.y, sp.z - 0.28), (0.12, 0.04, 0.20), (0, 0, -0.24))


def add_detailed_hanging_lantern(bm_dark, bm_glow, pos, radius=0.17, height=0.42):
    """Japanese chochin paper lantern with dark cedar top/bottom rims and cord."""
    x, y, z = pos
    add_cylinder(bm_dark, (x, y, z + height), (x, y, z + height + 0.22), 0.025, 0.025, 6)
    add_cylinder(bm_dark, (x, y, z + height - 0.05), (x, y, z + height + 0.02), radius * 0.88, radius * 0.72, 10)
    add_cylinder(bm_glow, (x, y, z + 0.05), (x, y, z + height - 0.05), radius, radius, 10)
    add_cylinder(bm_dark, (x, y, z), (x, y, z + 0.06), radius * 0.72, radius * 0.88, 10)


def add_ceramic_jar(bm_pottery, pos, scale=1.0):
    """Glazed ceramic sake/pickle jar (refs 01, 13, 14)."""
    x, y, z = pos
    s = scale
    add_cylinder(bm_pottery, (x, y, z), (x, y, z + 0.30 * s), 0.19 * s, 0.27 * s, 10)
    add_cylinder(bm_pottery, (x, y, z + 0.30 * s), (x, y, z + 0.54 * s), 0.27 * s, 0.16 * s, 10)
    add_cylinder(bm_pottery, (x, y, z + 0.54 * s), (x, y, z + 0.64 * s), 0.14 * s, 0.17 * s, 10)


def add_wooden_market_stall(bm_wood, bm_dark, bm_glow, bm_green, pos, rot_z_deg=0.0):
    """Covered wooden market street stall with produce display & lantern (refs 01 & 14)."""
    cx, cy, cz = pos
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
    eul = (0.0, 0.0, math.radians(rot_z_deg))

    def xf(lx, ly, lz):
        v = rot_m @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    # Counter base & corner posts
    add_box(bm_wood, xf(0.0, 0.0, 0.45), (2.2, 1.15, 0.90), eul)
    for dx in (-1.02, 1.02):
        for dy in (-0.50, 0.50):
            add_box(bm_dark, xf(dx, dy, 1.18), (0.09, 0.09, 2.36), eul)
    # Sloped wooden shingle canopy
    m_roof = rot_m.to_3x3() @ Euler((0.24, 0.0, 0.0), "XYZ").to_matrix()
    add_box(bm_wood, xf(0.0, 0.0, 2.35), (2.55, 1.65, 0.10), m_roof.to_euler())
    # Produce trays & lantern
    for tx in (-0.62, 0.0, 0.62):
        add_box(bm_green, xf(tx, -0.1, 0.98), (0.48, 0.44, 0.16), eul)
    add_detailed_hanging_lantern(bm_dark, bm_glow, xf(0.95, -0.62, 1.75), radius=0.14, height=0.34)


def add_physical_door_assembly(
    bm_frame, bm_panel, bm_gold, center, width=2.2, height=2.3,
    facing="-Y", style="shoji", add_jambs=True
):
    """
    Build real 3D physical double Japanese door leaves (sliding shoji lattice or
    hinged paneled wood) + optional carved jambs, lintel, sill, and brass pulls.
    facing: '-Y', '+Y', '-X', '+X' in parent's local coordinates.
    """
    cx, cy, cz = center
    rot_map = {"-Y": 0.0, "+X": 90.0, "+Y": 180.0, "-X": -90.0}
    rot_deg = rot_map.get(facing, 0.0)
    rot_m = Matrix.Rotation(math.radians(rot_deg), 4, "Z")

    def xf(lx, ly, lz):
        v = rot_m @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    eul = (0.0, 0.0, math.radians(rot_deg))
    hw = width * 0.5
    post_w = 0.14
    leaf_w = (width - post_w * 0.6) * 0.5

    if add_jambs:
        for side in (-1.0, 1.0):
            add_box(bm_frame, xf(side * hw, 0.0, height * 0.5), (post_w, 0.22, height + 0.10), eul)
        add_box(bm_frame, xf(0.0, 0.0, height + 0.06), (width + post_w * 2.0, 0.26, 0.18), eul)
        add_box(bm_frame, xf(0.0, 0.0, 0.02), (width, 0.22, 0.04), eul)

    for idx, side in enumerate((-1.0, 1.0)):
        lx_c = side * (leaf_w * 0.5)
        ly_off = 0.025 if (style == "shoji" and idx == 0) else (-0.025 if style == "shoji" else 0.0)
        # Main backing panel (rice paper or warm cedar planks)
        add_box(bm_panel, xf(lx_c, ly_off, height * 0.5), (leaf_w - 0.02, 0.05, height - 0.08), eul)
        # Perimeter stiles & rails
        for sx in (-leaf_w * 0.46, leaf_w * 0.46):
            add_box(bm_frame, xf(lx_c + sx, ly_off, height * 0.5), (0.075, 0.075, height - 0.04), eul)
        add_box(bm_frame, xf(lx_c, ly_off, height - 0.06), (leaf_w, 0.075, 0.08), eul)
        # Lower wood kickboard panel
        add_box(bm_frame, xf(lx_c, ly_off, 0.30), (leaf_w - 0.02, 0.08, 0.54), eul)
        if style == "shoji":
            # Crisp 3D kumiko lattice mullions
            for mx in (-leaf_w * 0.16, leaf_w * 0.16):
                add_box(bm_frame, xf(lx_c + mx, ly_off, height * 0.56), (0.035, 0.065, height * 0.72), eul)
            for mz in (0.95, 1.38, 1.80):
                if mz < height - 0.16:
                    add_box(bm_frame, xf(lx_c, ly_off, mz), (leaf_w - 0.08, 0.065, 0.035), eul)
        else:
            # Heavy paneled cedar mid-rails & brass studs
            add_box(bm_frame, xf(lx_c, ly_off, height * 0.52), (leaf_w - 0.06, 0.085, 0.11), eul)
            for sx in (-leaf_w * 0.25, leaf_w * 0.25):
                add_box(bm_gold, xf(lx_c + sx, ly_off - 0.05, height * 0.76), (0.07, 0.04, 0.07), eul)
        # Brass door pull handle near inner meeting stile
        inner_x = lx_c - side * (leaf_w * 0.34)
        add_box(bm_gold, xf(inner_x, ly_off, 1.05), (0.08, 0.11, 0.18), eul)


def add_arched_gable_fanlight(bm_frame, bm_shoji, gy, z_base, radius=1.25, facing_sign=-1.0):
    """Build semicircular arched Koshi lattice fanlight window in a Y-facing gable (ref 01)."""
    y_off = gy + facing_sign * 0.05
    n_seg = 10
    # Semicircular glowing shoji backing
    v_ctr = bm_shoji.verts.new((0.0, y_off, z_base))
    arc_verts = []
    for i in range(n_seg + 1):
        ang = math.pi * (i / n_seg)
        vx = radius * math.cos(ang)
        vz = z_base + radius * math.sin(ang) * 0.85
        arc_verts.append(bm_shoji.verts.new((vx, y_off, vz)))
    for i in range(n_seg):
        bm_shoji.faces.new([v_ctr, arc_verts[i], arc_verts[i + 1]] if facing_sign < 0 else [v_ctr, arc_verts[i + 1], arc_verts[i]])

    # Curved dark cedar arch rim & vertical/radial ribs
    y_rib = gy + facing_sign * 0.08
    for i in range(n_seg):
        a0 = math.pi * (i / n_seg)
        a1 = math.pi * ((i + 1) / n_seg)
        x0, z0 = radius * math.cos(a0), z_base + radius * math.sin(a0) * 0.85
        x1, z1 = radius * math.cos(a1), z_base + radius * math.sin(a1) * 0.85
        ang = math.atan2(z1 - z0, x1 - x0)
        seg_l = math.hypot(x1 - x0, z1 - z0) + 0.03
        add_box(bm_frame, (0.5 * (x0 + x1), y_rib, 0.5 * (z0 + z1)), (seg_l, 0.10, 0.09), (0.0, -ang, 0.0))
    for rx in (-radius * 0.55, 0.0, radius * 0.55):
        rh = radius * 0.85 * math.sqrt(max(0.05, 1.0 - (rx / radius) ** 2))
        add_box(bm_frame, (rx, y_rib, z_base + rh * 0.5), (0.06, 0.09, rh))
    add_box(bm_frame, (0.0, y_rib, z_base + radius * 0.36), (radius * 1.65, 0.09, 0.06))


# ---------------------------------------------------------------------------
# Reusable Exterior Structure Builders
# ---------------------------------------------------------------------------

def build_torii_gate(
    bm_red, bm_roof, bm_stone, bm_gold, bm_rune, center,
    width=4.4, height=4.6, rot_z=0.0, bm_rope=None, bm_shide=None, bm_glow=None
):
    """Build detailed Torii / Seal Gate matching refs 01 & 03."""
    cx, cy, cz = center
    rot = Matrix.Rotation(math.radians(rot_z), 4, "Z")

    def xf(pt):
        return Vector((cx, cy, cz)) + (rot @ Vector(pt))

    hw = width * 0.5
    for side in (-1.0, 1.0):
        # Dark stone base collar (kamebara) + tapering crimson pillar
        add_cylinder(bm_stone, xf((side * hw, 0, -0.15)), xf((side * hw, 0, 0.58)), 0.34, 0.26, segments=10)
        add_cylinder(bm_red, xf((side * hw, 0, 0.52)), xf((side * hw * 0.91, 0, height)), 0.22, 0.17, segments=12)

    # Lower nuki beam + wedges (kusabi)
    add_box(bm_red, xf((0, 0, height * 0.76)), (width * 1.34, 0.18, 0.26), (0, 0, math.radians(rot_z)))
    for side in (-1.0, 1.0):
        add_box(bm_roof, xf((side * hw * 0.93, 0, height * 0.80)), (0.34, 0.24, 0.12), (0, 0, math.radians(rot_z)))
    # Center strut (gakuzuka) + Seal plaque
    add_box(bm_gold, xf((0, 0, height * 0.88)), (0.48, 0.22, 0.88), (0, 0, math.radians(rot_z)))
    add_box(bm_rune, xf((0, -0.12, height * 0.88)), (0.38, 0.04, 0.58), (0, 0, math.radians(rot_z)))

    # Curved upper kasagi lintel + dark slate roof cap
    n_k = 12
    for i in range(n_k):
        u0 = -1.0 + 2.0 * (i / n_k)
        u1 = -1.0 + 2.0 * ((i + 1) / n_k)
        x0, x1 = u0 * (width * 0.78), u1 * (width * 0.78)
        z0 = height - 0.08 + 0.38 * (u0 * u0)
        z1 = height - 0.08 + 0.38 * (u1 * u1)
        ang = math.atan2(z1 - z0, x1 - x0)
        seg_l = math.hypot(x1 - x0, z1 - z0) + 0.04
        mid = xf((0.5 * (x0 + x1), 0, 0.5 * (z0 + z1)))
        m_comb = rot.to_3x3() @ Euler((0, -ang, 0), "XYZ").to_matrix()
        add_box(bm_red, mid, (seg_l, 0.36, 0.26), m_comb.to_euler())
        add_box(bm_roof, mid + Vector((0, 0, 0.17)), (seg_l + 0.05, 0.46, 0.14), m_comb.to_euler())

    if bm_rope is not None and bm_shide is not None:
        add_shimenawa_rope(
            bm_rope, bm_shide,
            xf((-hw * 0.90, -0.22, height * 0.74)),
            xf((+hw * 0.90, -0.22, height * 0.74)),
            sag=0.28, max_r=0.14
        )
    if bm_glow is not None:
        for lx in (-hw * 0.68, -hw * 0.24, +hw * 0.24, +hw * 0.68):
            add_cylinder(bm_glow, xf((lx, -0.18, height * 0.52)), xf((lx, -0.18, height * 0.65)), 0.13, 0.13, 8)
            add_cylinder(bm_roof, xf((lx, -0.18, height * 0.65)), xf((lx, -0.18, height * 0.68)), 0.14, 0.11, 8)


def build_arch_bridge_and_piers(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Build 28m Curved Wooden Harbour Arch Bridge + Waterfront Quay & Piers (ref 02 & 13)."""
    root = make_empty("Harbour_Pier_And_ArchBridge", col, location=location, rot_z_deg=rot_z_deg)
    span_half = 14.0

    def bz(x):
        t = max(-1.0, min(1.0, x / span_half))
        return 1.95 + 2.85 * (1.0 - t * t)

    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_stone = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()
    bm_ramp = bmesh.new()

    n_seg = 36
    half_w = 2.30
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

    # Smooth walkable deck ramp over the entire arched bridge span
    for i in range(n_seg):
        x0, x1 = xs[i], xs[i + 1]
        z0, z1 = bz(x0) + 0.03, bz(x1) + 0.03
        v0 = bm_ramp.verts.new((x0, -half_w + 0.15, z0))
        v1 = bm_ramp.verts.new((x1, -half_w + 0.15, z1))
        v2 = bm_ramp.verts.new((x1, +half_w - 0.15, z1))
        v3 = bm_ramp.verts.new((x0, +half_w - 0.15, z0))
        bm_ramp.faces.new([v0, v1, v2, v3])

    for side in (-1.0, 1.0):
        yc = side * 2.15
        add_extruded_rect_strip(bm_wood, [(x, yc, bz(x) + 0.12) for x in xs], 0.24, 0.20)

    # Under-arch ribs & strainer arches
    for yr in (-1.98, -0.82, 0.82, 1.98):
        add_extruded_rect_strip(bm_dark, [(x, yr, bz(x) - 0.42) for x in xs], 0.26, 0.34)

    def sub_arch(x0, x1, zb, zp, steps=14):
        sxs = [x0 + (x1 - x0) * (i / steps) for i in range(steps + 1)]
        for yr in (-1.96, 1.96):
            pts = []
            for x in sxs:
                u = (x - 0.5 * (x0 + x1)) / (0.5 * (x1 - x0))
                pts.append((x, yr, zb + (zp - zb) * (1.0 - u * u)))
            add_extruded_rect_strip(bm_dark, pts, 0.22, 0.28)

    sub_arch(-6.2, 6.2, 1.85, 3.95, 14)
    sub_arch(-13.6, -6.2, 1.15, 2.55, 8)
    sub_arch(6.2, 13.6, 1.15, 2.55, 8)

    # Stone & timber bridge piers in water
    for px in (-6.2, 6.2):
        zt = bz(px) - 0.22
        for py in (-1.96, 1.96):
            add_box(bm_dark, (px, py, 0.5 * (0.85 + zt)), (0.40, 0.40, zt - 0.85))
            add_cylinder(bm_stone, (px, py, -3.2), (px, py, 0.90), 0.56, 0.36, segments=8)
            add_box(bm_stone, (px, py, 0.90), (0.80, 0.80, 0.20))
        add_box(bm_dark, (px, 0.0, 1.15), (0.28, 4.10, 0.28))
        add_box(bm_dark, (px, 0.0, 2.80), (0.28, 4.10, 0.28))

    # Railings & giboshi brass finials
    post_xs = [-span_half + 2.0 * span_half * (i / 14) for i in range(15)]
    for side in (-1.0, 1.0):
        ry = side * 2.15
        for px in post_xs:
            pz = bz(px)
            add_box(bm_dark, (px, ry, pz + 0.56), (0.16, 0.16, 1.12))
            add_box(bm_dark, (px, ry, pz + 1.12), (0.22, 0.22, 0.07))
            add_sphere(bm_gold, (px, ry, pz + 1.24), 0.09, subdivisions=1, scale=(1, 1, 1.25))
        add_extruded_rect_strip(bm_dark, [(x, ry, bz(x) + 0.98) for x in xs], 0.14, 0.12)
        add_extruded_rect_strip(bm_dark, [(x, ry, bz(x) + 0.52) for x in xs], 0.10, 0.09)
        for bi in range(1, n_seg * 2):
            bx = -span_half + 2.0 * span_half * (bi / (n_seg * 2))
            if min(abs(bx - px) for px in post_xs) > 0.28:
                add_box(bm_dark, (bx, ry, bz(bx) + 0.52), (0.06, 0.06, 0.88))

    # Ornate gold spandrel emblems
    for bx in (-6.2, 0.0, 6.2):
        for side in (-1.0, 1.0):
            add_box(bm_gold, (bx, side * 2.12, bz(bx) - 0.36), (0.76, 0.10, 0.54), (0, 0.785, 0))

    # West Stone Abutment + Smooth Approach Stairs (Z=1.65 -> 1.95)
    add_box(bm_stone, (-15.8, 0.0, 0.20), (4.2, 5.2, 3.60))
    add_stairs(bm_stone, (-17.8, 0.0, 1.60), 4.2, 3.8, 0.38, 4, direction="+X", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (-15.8, side * 2.28, 1.95), (3.6, 0.42, 0.90), (0, -0.10, 0))
    # East Stone Abutment + Smooth Approach Ramp to Cliff Shrine Island (Z=2.15 -> 1.95)
    add_box(bm_stone, (15.4, 0.0, 0.40), (3.4, 5.2, 3.30))
    add_ramp_wedge(bm_ramp, (17.2, 0.0, 2.15), 4.2, 3.2, -0.18, direction="-X", lead_in=0.45)

    # Harbour Wooden Boardwalk & Pier Spurs (West shore, stairs down from Z=1.65 quay to Z=1.10 pier)
    add_box(bm_stone, (-16.2, 11.5, 0.15), (4.2, 18.4, 2.90))
    add_stairs(bm_stone, (-16.2, 7.2, 1.10), 3.6, 2.2, 0.56, 5, direction="-X", bm_ramp=bm_ramp)
    add_stairs(bm_stone, (-16.2, 15.8, 1.10), 3.6, 2.2, 0.56, 5, direction="-X", bm_ramp=bm_ramp)
    add_box(bm_wood, (-11.6, 11.5, 1.10), (5.4, 17.8, 0.22))
    add_box(bm_wood, (-5.2, 13.8, 1.10), (7.6, 3.4, 0.22))
    add_box(bm_wood, (-5.6, 6.2, 1.10), (6.4, 3.0, 0.22))

    # Pier pilings, rope bollards, crates & barrels (ref 13)
    for px, py in [
        (-13.8, 3.6), (-13.8, 8.2), (-13.8, 12.8), (-13.8, 17.4),
        (-9.4, 3.6), (-9.4, 8.2), (-9.4, 12.8), (-9.4, 17.4),
        (-5.6, 12.4), (-5.6, 15.2), (-2.0, 12.4), (-2.0, 15.2),
        (-6.0, 4.9), (-6.0, 7.5), (-2.8, 4.9), (-2.8, 7.5),
    ]:
        add_cylinder(bm_dark, (px, py, -2.5), (px, py, 1.02), 0.16, 0.15, segments=8)
        add_cylinder(bm_wood, (px, py, 1.15), (px, py, 1.72), 0.12, 0.11, segments=8)

    # Crates & Barrels on Pier
    for cx, cy in [(-10.2, 16.5), (-10.9, 17.2), (-9.8, 5.2)]:
        add_box(bm_wood, (cx, cy, 1.48), (0.72, 0.72, 0.56))
    for bx, by in [(-10.5, 4.4), (-11.2, 4.6)]:
        add_cylinder(bm_dark, (bx, by, 1.21), (bx, by, 1.92), 0.28, 0.26, 10)

    for lx, ly, ld in [(-9.3, 4.4, 1.0), (-2.2, 15.2, -1.0), (-2.8, 4.9, -1.0)]:
        add_box(bm_dark, (lx, ly, 2.45), (0.14, 0.14, 2.65))
        add_box(bm_dark, (lx + 0.35 * ld, ly, 3.70), (0.78, 0.11, 0.11))
        add_box(bm_glow, (lx + 0.62 * ld, ly, 3.30), (0.28, 0.28, 0.42))

    finish_bmesh(bm_wood, "Bridge_And_Pier_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Bridge_Timber_Structure", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_stone, "Bridge_Stone_Abutments", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_gold, "Bridge_Gold_Finials", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Pier_Lantern_Glow", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_ramp, "Bridge_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


def build_cliff_shrine_complex(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Build Grand Cliff Shrine Complex (ref 03) with shimenawa, recessed open doorway & RampCol."""
    root = make_empty("Cliff_Shrine_Building", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_red = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_roof = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_glow = bmesh.new()
    bm_rope = bmesh.new()
    bm_shide = bmesh.new()
    bm_idark = bmesh.new()
    bm_ramp = bmesh.new()

    # Double flights of grand stone stairs (0 -> 2.4m -> 4.8m) + smooth RampCols
    add_stairs(bm_stone, (0.0, -10.5, 0.0), 4.8, 4.6, 2.4, 12, direction="+Y", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.65, -8.2, 1.20), (0.58, 4.6, 2.40))
        add_stone_lantern(bm_stone, bm_glow, (side * 3.1, -10.0, 0.0), scale=0.95)

    add_box(bm_stone, (0.0, -4.4, 1.20), (7.6, 3.2, 2.40))
    add_stairs(bm_stone, (0.0, -2.8, 2.40), 4.4, 4.4, 2.4, 12, direction="+Y", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.45, -0.6, 3.60), (0.58, 4.4, 2.40))
        add_stone_lantern(bm_stone, bm_glow, (side * 2.85, 1.3, 4.80), scale=0.95)

    # Main Cliff Shrine Terrace (16.4m x 11m, top at Z=4.8m) + carved stone parapet
    add_box(bm_stone, (0.0, 7.1, 2.40), (16.4, 11.0, 4.80))
    for sx in (-7.4, -5.8, -4.2, -3.0, 3.0, 4.2, 5.8, 7.4):
        add_box(bm_stone, (sx, 1.85, 5.25), (0.24, 0.24, 0.90))
    add_box(bm_stone, (-5.2, 1.85, 5.55), (4.6, 0.16, 0.14))
    add_box(bm_stone, (5.2, 1.85, 5.55), (4.6, 0.16, 0.14))

    # Torii Seal Gate on mid landing (y=-4.3, z=2.40) with shimenawa rope
    build_torii_gate(
        bm_red, bm_roof, bm_stone, bm_gold, bm_rune,
        (0.0, -4.3, 2.40), width=4.4, height=4.4, rot_z=0.0,
        bm_rope=bm_rope, bm_shide=bm_shide, bm_glow=bm_glow
    )

    # Raised Sanctuary Veranda (Z = 4.8 -> 5.65m) + smooth RampCol on veranda stairs
    sz, sy = 4.80, 7.30
    ez = sz + 0.85
    add_box(bm_wood, (0.0, sy, sz + 0.78), (10.6, 8.2, 0.16))
    for vx in (-4.8, -2.4, 0.0, 2.4, 4.8):
        for vy in (sy - 3.7, sy + 3.7):
            add_box(bm_red, (vx, vy, sz + 0.36), (0.20, 0.20, 0.72))
    add_stairs(bm_wood, (0.0, 2.25, sz), 3.2, 1.25, 0.85, 4, direction="+Y", bm_ramp=bm_ramp)

    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 3.40, sy - 3.92, ez + 0.56), (3.5, 0.12, 0.10))
        add_box(bm_red, (side * 5.10, sy, ez + 0.56), (0.12, 7.86, 0.10))
        for rx in (side * 1.72, side * 3.40, side * 5.10):
            add_box(bm_red, (rx, sy - 3.92, ez + 0.34), (0.14, 0.14, 0.68))
            add_sphere(bm_gold, (rx, sy - 3.92, ez + 0.73), 0.08, subdivisions=1)

    # Crimson Colonnade + Shoji side windows + Open Front Doorway Alcove (2.6m wide!)
    wh = 3.65
    for px in (-3.9, -1.35, 1.35, 3.9):
        for py in (sy - 2.95, sy + 2.95):
            add_cylinder(bm_stone, (px, py, ez), (px, py, ez + 0.22), 0.25, 0.22, segments=8)
            add_cylinder(bm_red, (px, py, ez + 0.22), (px, py, ez + wh), 0.20, 0.17, segments=10)
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 2.62, sy - 2.92, ez + wh * 0.5), (2.28, 0.20, wh - 0.15))
        add_box(bm_shoji, (side * 2.62, sy - 2.96, ez + 1.55), (1.35, 0.22, 1.45))
        add_box(bm_plaster, (side * 3.88, sy, ez + wh * 0.5), (0.20, 5.70, wh - 0.15))
        add_box(bm_shoji, (side * 3.90, sy, ez + 1.65), (0.22, 3.40, 1.55))
        add_box(bm_plaster, (side * 2.62, sy + 2.92, ez + wh * 0.5), (2.28, 0.20, wh - 0.15))
    # Transom header above open doorway + dark recessed vestibule inside + physical double doors
    add_box(bm_plaster, (0.0, sy - 2.92, ez + wh - 0.45), (2.70, 0.20, 0.90))
    add_box(bm_red, (0.0, sy - 2.95, ez + wh - 0.26), (8.2, 0.28, 0.50))
    add_box(bm_idark, (0.0, sy - 1.50, ez + 1.45), (2.55, 0.20, 2.75))
    for side in (-1.0, 1.0):
        add_box(bm_idark, (side * 1.25, sy - 2.22, ez + 1.45), (0.16, 1.40, 2.75))
    bm_pdoor_f = bmesh.new()
    bm_pdoor_p = bmesh.new()
    bm_pdoor_g = bmesh.new()
    add_physical_door_assembly(bm_pdoor_f, bm_pdoor_p, bm_pdoor_g, (0.0, sy - 2.92, ez), 2.55, 2.75, facing="-Y", style="shoji", add_jambs=True)
    finish_bmesh(bm_pdoor_f, "PortalDoor_Cliff_Shrine_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_pdoor_p, "PortalDoor_Cliff_Shrine_Panel", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_pdoor_g, "PortalDoor_Cliff_Shrine_Gold", col, parent=root, mat=mats["gold"])

    # Curved Irimoya Pagoda Roof + Upturned Onigawara + Chigi Horns + Katsuogi + Kara-hafu Porch
    rez = ez + wh + 0.12
    add_curved_roof_shell(bm_roof, (0.0, sy), rez, 13.0, 10.6, 3.9, 7.6, 0.18, 16, 10, 0.78, 0.48)
    add_box(bm_red, (0.0, sy, rez - 0.12), (9.0, 6.8, 0.24))
    rz = rez + 3.9 + 0.18
    add_box(bm_roof, (0.0, sy, rz), (8.0, 0.46, 0.38))
    for side in (-1.0, 1.0):
        add_box(bm_gold, (side * 4.0, sy, rz + 0.22), (0.38, 0.54, 0.64), (0, side * 0.24, 0))
        cx = side * 3.35
        for tilt in (-1.0, 1.0):
            add_box(bm_wood, (cx, sy + tilt * 0.46, rz + 0.64), (0.16, 0.18, 1.85), (tilt * 0.52, 0, 0))
            add_box(bm_gold, (cx, sy + tilt * 0.90, rz + 1.38), (0.18, 0.20, 0.26), (tilt * 0.52, 0, 0))
    for kx in (-2.2, -1.1, 0.0, 1.1, 2.2):
        add_cylinder(bm_gold, (kx, sy - 0.42, rz + 0.30), (kx, sy + 0.42, rz + 0.30), 0.13, 0.13, segments=8)

    # Kara-hafu porch + shimenawa rope + shide + hanging lanterns (ref 03!)
    py = sy - 4.05
    for side in (-1.0, 1.0):
        add_cylinder(bm_red, (side * 1.55, py - 0.55, ez), (side * 1.55, py - 0.55, ez + 3.1), 0.15, 0.14, segments=8)
        add_cylinder(bm_glow, (side * 1.25, py - 0.48, ez + 2.10), (side * 1.25, py - 0.48, ez + 2.58), 0.18, 0.18, segments=8)
    add_curved_roof_shell(bm_roof, (0.0, py), ez + 3.0, 4.5, 2.6, 1.35, 0.2, 0.12, 10, 6, 0.36, 0.22)
    add_box(bm_gold, (0.0, py - 0.98, ez + 3.58), (1.6, 0.12, 0.38))
    add_shimenawa_rope(bm_rope, bm_shide, (-1.45, py - 0.58, ez + 2.85), (1.45, py - 0.58, ez + 2.85), sag=0.22, max_r=0.14)

    # Side Purification Pavilion (Temizuya)
    tx, ty = 5.8, 4.6
    for dx in (-1.05, 1.05):
        for dy in (-0.85, 0.85):
            add_cylinder(bm_wood, (tx + dx, ty + dy, sz), (tx + dx, ty + dy, sz + 2.4), 0.10, 0.10, segments=6)
    add_box(bm_stone, (tx, ty, sz + 0.45), (1.25, 0.80, 0.70))
    add_curved_roof_shell(bm_roof, (tx, ty), sz + 2.35, 3.2, 2.6, 1.0, 0.9, 0.10, 8, 6, 0.28, 0.16)

    finish_bmesh(bm_stone, "Shrine_Cliff_Stairs", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_red, "Shrine_Torii_Colonnade", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_wood, "Shrine_Wood_Deck", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Shrine_Dark_Trim", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Shrine_Plaster_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Shrine_Shoji_Windows", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_roof, "Shrine_Pagoda_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_gold, "Shrine_Gold_Trim", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_rune, "Shrine_Seal_Runes", col, parent=root, mat=mats["seal_rune"])
    finish_bmesh(bm_glow, "Shrine_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_rope, "Shrine_Shimenawa", col, parent=root, mat=mats["shimenawa"])
    finish_bmesh(bm_shide, "Shrine_Shide", col, parent=root, mat=mats["shide_white"])
    finish_bmesh(bm_idark, "Shrine_Door_Recess", col, parent=root, mat=mats["interior_dark"])
    finish_bmesh(bm_ramp, "Shrine_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


def build_sect_mansion_compound(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """
    Build the grand Sect Leader Mansion + Gatehouse + Courtyard Wall + Koi Pond +
    Barracks/Dojo Wing matching ref 07_Sect_Leader_Mansion_Exterior.png.
    Front faces -Y in local space. Includes RampCol + 3 recessed openable doorways.
    """
    root = make_empty("Sect_Leader_Mansion_Compound", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_roof = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()
    bm_water = bmesh.new()
    bm_rope = bmesh.new()
    bm_shide = bmesh.new()
    bm_idark = bmesh.new()
    bm_ramp = bmesh.new()

    # Raised Courtyard Plinth (34m wide x 32m deep, top at Z=2.0m) + Front Entry Stairs + RampCol
    add_box(bm_stone, (0.0, 2.0, 1.0), (34.0, 32.0, 2.0))
    add_stairs(bm_stone, (0.0, -18.0, 0.0), 6.2, 4.0, 2.0, 8, direction="+Y", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_stone_lantern(bm_stone, bm_glow, (side * 3.6, -17.4, 0.0), scale=1.0)

    # Perimeter Courtyard Wall + Stone Base + Tiled Coping
    cz = 2.0
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 9.8, -13.6, cz + 0.35), (13.8, 0.68, 0.70))
        add_box(bm_plaster, (side * 9.8, -13.6, cz + 1.35), (13.6, 0.48, 1.6))
        add_box(bm_roof, (side * 9.8, -13.6, cz + 2.28), (14.0, 0.82, 0.26))
        add_box(bm_plaster, (side * 16.6, 2.0, cz + 1.15), (0.48, 31.2, 2.3))
        add_box(bm_roof, (side * 16.6, 2.0, cz + 2.42), (0.82, 31.6, 0.26))
    add_box(bm_plaster, (0.0, 17.6, cz + 1.15), (33.6, 0.48, 2.3))
    add_box(bm_roof, (0.0, 17.6, cz + 2.42), (34.0, 0.82, 0.26))

    # Ornate Arched Stone Compound Gatehouse (Y = -13.6) with twin wing roofs & vertical banners (ref 07!)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (side * 2.5, -13.6, cz + 2.1), (1.3, 1.2, 4.2))
        add_curved_roof_shell(bm_roof, (side * 3.1, -13.6), cz + 3.7, 2.8, 2.4, 0.85, 0.8, 0.12, 8, 5, 0.22, 0.12)
        add_box(bm_dark, (side * 4.4, -14.2, cz + 1.4), (0.10, 0.10, 2.8))
        add_box(bm_red, (side * 4.4, -14.28, cz + 1.8), (0.52, 0.04, 1.35))
        add_box(bm_gold, (side * 4.4, -14.31, cz + 1.8), (0.30, 0.03, 0.75))
    add_box(bm_stone, (0.0, -13.6, cz + 3.85), (6.2, 1.25, 1.1))
    add_curved_roof_shell(bm_roof, (0.0, -13.6), cz + 4.40, 7.6, 3.2, 1.65, 4.4, 0.16, 12, 6, 0.44, 0.22)

    # Koi Garden Pond & Rock Rim & Mini Arched Garden Bridge & Lily Pads/Koi (ref 07)
    add_box(bm_water, (-6.8, -6.2, cz + 0.05), (9.2, 6.4, 0.12))
    add_box(bm_stone, (-6.8, -9.4, cz + 0.14), (9.6, 0.35, 0.28))
    add_box(bm_stone, (-6.8, -3.0, cz + 0.14), (9.6, 0.35, 0.28))
    add_curved_roof_shell(bm_wood, (-6.8, -6.2), cz + 0.40, 1.8, 6.8, 0.75, 0.4, 0.14, 6, 8, 0.0, 0.0)
    for rx, ry, rs in [(-10.8, -8.8, (1.1, 0.9, 0.8)), (-3.2, -3.8, (1.0, 0.8, 0.7)), (-10.5, -3.6, (1.2, 1.0, 0.9))]:
        add_faceted_rock(bm_stone, (rx, ry, cz + 0.25), rs, seed=int(abs(rx * 10)))
    for kx, ky in [(-5.4, -5.8), (-8.2, -7.2), (-4.6, -7.6)]:
        add_box(bm_red, (kx, ky, cz + 0.12), (0.38, 0.14, 0.05), (0, 0, kx * 0.4))
    for lx, ly in [(-5.0, -4.5), (-8.6, -5.0), (-7.8, -8.0), (-4.2, -6.4)]:
        add_cylinder(bm_gold, (lx, ly, cz + 0.10), (lx, ly, cz + 0.13), 0.36, 0.36, 8)

    # --- Main 2-Story Sect Leader Mansion Hall (centered at X=1.5, Y=+6.5) ---
    mx, my, mz = 1.5, 6.5, cz
    add_box(bm_stone, (mx, my, mz + 0.55), (18.4, 13.6, 1.10))
    add_stairs(bm_stone, (mx, my - 8.9, mz), 5.0, 2.2, 1.10, 5, direction="+Y", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_stone_lantern(bm_stone, bm_glow, (mx + side * 3.1, my - 8.5, mz), scale=0.95)

    # Ground Story (16.6m x 11.8m, height 4.2m) with Openable Front Council Door + East Study Door!
    gz = mz + 1.10
    # Front wall split left/right leaving 2.8m doorway open at (mx, my - 5.8)
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (mx + side * 4.8, my - 5.8, gz + 2.1), (6.8, 0.22, 4.2))
        add_box(bm_shoji, (mx + side * 4.8, my - 5.83, gz + 1.8), (3.8, 0.24, 2.1))
    add_box(bm_plaster, (mx, my - 5.8, gz + 3.55), (3.0, 0.22, 1.3))
    add_box(bm_idark, (mx, my - 4.4, gz + 1.45), (2.7, 0.20, 2.9))

    # Back (+Y), West (-X), and East (+X) walls — East wall is now a closed shoji wing facade (accessed internally!)
    add_box(bm_plaster, (mx, my + 5.8, gz + 2.1), (16.4, 0.22, 4.2))
    add_box(bm_plaster, (mx - 8.2, my, gz + 2.1), (0.22, 11.6, 4.2))
    add_box(bm_plaster, (mx + 8.2, my, gz + 2.1), (0.22, 11.6, 4.2))
    for side in (-1.0, 1.0):
        add_box(bm_shoji, (mx + 8.23, my + side * 3.1, gz + 1.8), (0.24, 3.4, 2.0))

    for px in (-8.2, -4.1, -1.4, 1.4, 4.1, 8.2):
        for py in (-5.8, 5.8):
            add_box(bm_dark, (mx + px, my + py, gz + 2.1), (0.28, 0.28, 4.2))
    # Red ground veranda railing
    add_box(bm_wood, (mx, my, gz + 0.12), (18.4, 13.6, 0.18))
    for side in (-1.0, 1.0):
        add_box(bm_red, (mx + side * 5.8, my - 6.72, gz + 0.75), (6.4, 0.14, 0.12))
    # East veranda step + RampCol
    add_stairs(bm_wood, (mx + 10.1, my, mz), 3.0, 1.1, 1.10, 4, direction="-X", bm_ramp=bm_ramp)

    for side in (-1.0, 1.0):
        add_cylinder(bm_glow, (mx + side * 2.1, my - 6.5, gz + 2.8), (mx + side * 2.1, my - 6.5, gz + 3.4), 0.22, 0.22, 8)

    # Lower Tier Curved Roof (21.8m x 16.0m) + Front Kara-hafu + Shimenawa
    r1z = gz + 4.15
    add_curved_roof_shell(bm_roof, (mx, my), r1z, 21.8, 16.0, 2.9, 13.0, 0.18, 16, 10, 0.82, 0.45)
    add_curved_roof_shell(bm_roof, (mx, my - 7.3), gz + 3.6, 6.4, 3.5, 1.95, 0.3, 0.14, 10, 6, 0.40, 0.22)
    add_box(bm_gold, (mx, my - 8.7, gz + 4.45), (2.3, 0.16, 0.50))
    add_shimenawa_rope(bm_rope, bm_shide, (mx - 1.8, my - 6.6, gz + 3.25), (mx + 1.8, my - 6.6, gz + 3.25), sag=0.22, max_r=0.14)

    # Upper Story (13.4m x 8.8m, red balcony + shoji windows + upper Irimoya roof)
    u2z = r1z + 1.65
    add_box(bm_plaster, (mx, my, u2z + 1.7), (13.2, 8.6, 3.4))
    add_box(bm_shoji, (mx, my - 4.32, u2z + 1.7), (9.6, 0.16, 2.0))
    add_box(bm_red, (mx, my - 4.85, u2z + 0.55), (14.4, 0.14, 0.12))
    for bx in (-6.8, -3.4, 0.0, 3.4, 6.8):
        add_box(bm_red, (mx + bx, my - 4.85, u2z + 0.35), (0.14, 0.14, 0.70))
    for px in (-6.6, -2.2, 2.2, 6.6):
        add_box(bm_dark, (mx + px, my - 4.3, u2z + 1.7), (0.24, 0.24, 3.4))

    r2z = u2z + 3.45
    add_curved_roof_shell(bm_roof, (mx, my), r2z, 17.8, 12.4, 4.3, 10.6, 0.18, 16, 10, 0.90, 0.50)
    ridge_top = r2z + 4.3 + 0.22
    add_box(bm_roof, (mx, my, ridge_top), (11.0, 0.50, 0.42))
    for side in (-1.0, 1.0):
        add_box(bm_gold, (mx + side * 5.3, my, ridge_top + 0.58), (0.48, 0.36, 1.32), (0, side * 0.26, 0))

    # --- Connected West Wing (Barracks / Dojo Hall + Covered Connecting Gallery, accessed internally!) ---
    dx, dy = -11.5, 9.0
    add_box(bm_stone, (dx, dy, cz + 0.30), (8.6, 13.0, 0.60))
    # Covered connecting gallery linking West wing (dx+3.9) to Main Hall (mx-8.2)
    add_box(bm_plaster, (-7.1, 8.2, cz + 2.2), (1.8, 4.2, 3.2))
    add_box(bm_roof, (-7.1, 8.2, cz + 3.9), (2.4, 4.8, 0.28))
    # Solid perimeter walls with shoji lattice windows (NO exterior entrance door!)
    add_box(bm_plaster, (dx - 3.9, dy, cz + 2.30), (0.22, 12.0, 3.40))
    add_box(bm_plaster, (dx, dy + 6.0, cz + 2.30), (7.8, 0.22, 3.40))
    add_box(bm_plaster, (dx, dy - 6.0, cz + 2.30), (7.8, 0.22, 3.40))
    add_box(bm_plaster, (dx + 3.9, dy, cz + 2.30), (0.22, 12.0, 3.40))
    for side in (-1.0, 1.0):
        add_box(bm_shoji, (dx + 3.93, dy + side * 3.2, cz + 2.10), (0.24, 3.4, 2.10))
    for py in (-5.8, -1.3, 1.3, 5.8):
        add_box(bm_dark, (dx + 3.9, dy + py, cz + 2.30), (0.22, 0.22, 3.40))
    add_curved_roof_shell(bm_roof, (dx, dy), cz + 4.0, 10.6, 14.6, 2.9, 1.0, 0.16, 12, 10, 0.56, 0.30)

    finish_bmesh(bm_stone, "Mansion_Stone_Plinth_Gate", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Mansion_Wood_Decks", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Mansion_Dark_Timber", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "Mansion_Crimson_Balconies", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "Mansion_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Mansion_Shoji_Windows", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_roof, "Mansion_Curved_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_gold, "Mansion_Gold_Finials", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Mansion_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_water, "Mansion_KoiPond", col, parent=root, mat=mats["water_ref"])
    finish_bmesh(bm_rope, "Mansion_Shimenawa", col, parent=root, mat=mats["shimenawa"])
    finish_bmesh(bm_shide, "Mansion_Shide", col, parent=root, mat=mats["shide_white"])
    finish_bmesh(bm_idark, "Mansion_Door_Recesses", col, parent=root, mat=mats["interior_dark"])
    finish_bmesh(bm_ramp, "Mansion_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)

    # ONLY ONE main exterior front entrance door on the 3-in-1 Mansion Complex (Sect_Council_Hall)
    bm_df, bm_dp, bm_dg = bmesh.new(), bmesh.new(), bmesh.new()
    add_physical_door_assembly(bm_df, bm_dp, bm_dg, (mx, my - 5.8, gz), 2.65, 2.85, facing="-Y", style="wood", add_jambs=True)
    finish_bmesh(bm_df, "PortalDoor_Sect_Council_Hall_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_dp, "PortalDoor_Sect_Council_Hall_Panel", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dg, "PortalDoor_Sect_Council_Hall_Gold", col, parent=root, mat=mats["gold"])
    return root


def build_village_house(
    col, mats, name="Village_House", location=(0, 0, 0), rot_z_deg=0.0,
    scale=1.0, variant=0, has_door_alcove=False, portal_door_key=None
):
    """
    Rich Japanese Harbour Town House matching ref 01 & 14:
    warm wood siding, shoji lattice panels, real 3D physical sliding wooden/shoji doors,
    semicircular arched gable koshi fan, upturned ridge end-caps, round marumado window,
    side crates/barrels/planters, front stone steps + RampCol.
    """
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()
    bm_gold = bmesh.new()
    bm_green = bmesh.new()
    bm_idark = bmesh.new()
    bm_ramp = bmesh.new()

    # Stone foundation plinth (extends -0.3m below 0 so never floats on subtle edges)
    add_box(bm_stone, (0, 0, 0.10), (8.2, 7.2, 0.80))
    add_stairs(bm_stone, (-1.2, -4.35, 0.0), 2.5, 0.90, 0.50, 3, direction="+Y", bm_ramp=bm_ramp)

    gz, gh = 0.50, 2.75
    # Always build a real recessed front doorway alcove at (-1.2, -3.10) with dark backing + 3D doors!
    add_box(bm_wood, (0, 0.25, gz + gh * 0.5), (7.4, 5.7, gh))
    add_box(bm_wood, (-3.0, -3.10, gz + gh * 0.5), (1.4, 0.22, gh))
    add_box(bm_wood, (1.85, -3.10, gz + gh * 0.5), (3.7, 0.22, gh))
    add_box(bm_wood, (-1.2, -3.10, gz + 2.48), (2.2, 0.22, 0.54))
    add_box(bm_idark, (-1.2, -2.35, gz + 1.15), (2.1, 0.20, 2.25))

    if portal_door_key:
        bm_pf, bm_pp, bm_pg = bmesh.new(), bmesh.new(), bmesh.new()
        add_physical_door_assembly(bm_pf, bm_pp, bm_pg, (-1.2, -3.10, gz), 2.10, 2.25, facing="-Y", style="shoji", add_jambs=True)
        finish_bmesh(bm_pf, f"PortalDoor_{portal_door_key}_Frame", col, parent=root, mat=mats["wood_dark"])
        finish_bmesh(bm_pp, f"PortalDoor_{portal_door_key}_Panel", col, parent=root, mat=mats["shoji"])
        finish_bmesh(bm_pg, f"PortalDoor_{portal_door_key}_Gold", col, parent=root, mat=mats["gold"])
    else:
        add_physical_door_assembly(bm_dark, bm_shoji, bm_gold, (-1.2, -3.10, gz), 2.10, 2.25, facing="-Y", style="shoji", add_jambs=True)

    # Shoji lattice front & side windows with dark cedar mullions
    add_box(bm_shoji, (1.8, -3.12, gz + 1.38), (2.0, 0.10, 1.42))
    for wx in (1.15, 1.80, 2.45):
        add_box(bm_dark, (wx, -3.17, gz + 1.38), (0.045, 0.05, 1.42))
    add_box(bm_dark, (1.8, -3.17, gz + 1.38), (2.02, 0.05, 0.045))
    for px in (-3.65, -2.30, -0.10, 1.25, 3.65):
        for py in (-3.12, 3.12):
            add_box(bm_dark, (px, py, gz + gh * 0.5), (0.18, 0.18, gh))
    for py in (-3.12, 3.12):
        add_box(bm_dark, (0, py, gz + 2.60), (7.5, 0.22, 0.18))
        add_box(bm_dark, (0, py, gz + 1.05), (7.4, 0.18, 0.10))
    for px in (-3.65, 3.65):
        add_box(bm_dark, (px, 0, gz + 2.60), (0.22, 6.4, 0.18))
        add_box(bm_dark, (px, 0, gz + 1.05), (0.18, 6.3, 0.10))
        for wy in (-1.8, 0.0, 1.8):
            add_box(bm_shoji, (px + (0.06 if px > 0 else -0.06), wy, gz + 1.8), (0.10, 1.25, 1.20))

    # Decorative round marumado window with shoji backing & cross mullions (ref 01)
    add_cylinder(bm_dark, (2.4, -3.12, gz + 1.55), (2.4, -3.22, gz + 1.55), 0.50, 0.50, 14)
    add_cylinder(bm_shoji, (2.4, -3.14, gz + 1.55), (2.4, -3.23, gz + 1.55), 0.41, 0.41, 14)
    add_box(bm_dark, (2.4, -3.23, gz + 1.55), (0.80, 0.04, 0.05))
    add_box(bm_dark, (2.4, -3.23, gz + 1.55), (0.05, 0.04, 0.80))

    # Lower hisashi eaves + curved entry canopy hood + hanging lantern + timber signboard
    add_box(bm_roof, (0.0, -3.75, gz + 2.55), (8.4, 1.50, 0.15), (0.34, 0, 0))
    if variant != 2:
        add_curved_roof_shell(bm_roof, (-1.2, -4.08), gz + 2.40, 2.8, 1.50, 0.70, 0.2, 0.10, 8, 5, 0.24, 0.12)
        # Support brackets under porch canopy
        for bx in (-2.35, -0.05):
            add_box(bm_dark, (bx, -3.95, gz + 1.32), (0.13, 0.13, 2.22))
    add_detailed_hanging_lantern(bm_dark, bm_glow, (0.45, -3.95, gz + 1.88), radius=0.16, height=0.40)
    add_box(bm_wood, (0.72, -3.22, gz + 1.68), (0.34, 0.06, 0.72))

    # Barrels, ceramic jars, crates, & wooden flower planter box beside front entrance (ref 01!)
    for bx, by, bh in [(3.05, -3.65, 0.78), (2.42, -3.90, 0.64)]:
        add_cylinder(bm_wood, (bx, by, gz), (bx, by, gz + bh), 0.24, 0.22, 10)
        add_cylinder(bm_dark, (bx, by, gz + bh * 0.28), (bx, by, gz + bh * 0.34), 0.25, 0.25, 10)
        add_cylinder(bm_dark, (bx, by, gz + bh * 0.72), (bx, by, gz + bh * 0.78), 0.24, 0.24, 10)
    add_ceramic_jar(bm_dark, (-2.60, -3.65, gz), scale=0.85)
    add_box(bm_wood, (-3.25, -3.65, gz + 0.28), (0.62, 0.56, 0.56))
    add_box(bm_wood, (1.55, -3.72, gz + 0.18), (0.85, 0.42, 0.34))
    add_box(bm_green, (1.55, -3.72, gz + 0.40), (0.74, 0.32, 0.18))

    # Upper story (variant 0/1: 2-story timber + shoji + balcony; variant 2: low workshop cottage)
    uz = gz + gh
    if variant != 2:
        uh = 2.45
        add_box(bm_wood, (0.0, 0.1, uz + uh * 0.5), (6.2, 5.8, uh))
        add_box(bm_plaster, (0.0, 0.1, uz + uh * 0.72), (6.24, 5.84, uh * 0.45))
        for px in (-3.05, -1.0, 1.0, 3.05):
            for py in (-2.85, 2.95):
                add_box(bm_dark, (px, py, uz + uh * 0.5), (0.16, 0.16, uh))
        if variant == 0:
            add_box(bm_wood, (0.0, -3.35, uz + 0.08), (6.4, 1.10, 0.14))
            for bx in (-3.05, -2.28, -1.52, -0.76, 0.0, 0.76, 1.52, 2.28, 3.05):
                add_box(bm_dark, (bx, -3.84, uz + 0.52), (0.08, 0.08, 0.88))
            add_box(bm_dark, (0.0, -3.84, uz + 0.92), (6.3, 0.10, 0.09))
            add_box(bm_dark, (0.0, -3.84, uz + 0.50), (6.3, 0.07, 0.06))
        add_box(bm_shoji, (0.0, -2.84, uz + 1.08), (2.6, 0.10, 1.90))
        for ux in (-0.86, 0.0, 0.86):
            add_box(bm_dark, (ux, -2.89, uz + 1.08), (0.05, 0.05, 1.90))
        roof_z = uz + uh - 0.10
        rw, rd, rh = 8.8, 8.0, 2.75
    else:
        roof_z = uz - 0.10
        rw, rd, rh = 9.0, 7.8, 2.55

    # Y-ridge gable curved slate tile roof + upturned onigawara ridge ends (ref 01!)
    nx_r, ny_r = 10, 8
    tg, bg = [], []
    for i in range(nx_r + 1):
        u = -1.0 + 2.0 * (i / nx_r)
        tr, br = [], []
        for j in range(ny_r + 1):
            v = -1.0 + 2.0 * (j / ny_r)
            px, py = u * rw * 0.5, v * rd * 0.5
            pz = roof_z + rh * ((1.0 - abs(u)) ** 1.40) + 0.36 * (abs(u) ** 2.5) * (0.4 + 0.6 * abs(v) ** 2)
            tr.append(bm_roof.verts.new((px, py, pz + 0.08)))
            br.append(bm_roof.verts.new((px, py, pz - 0.08)))
        tg.append(tr)
        bg.append(br)
    for i in range(nx_r):
        for j in range(ny_r):
            bm_roof.faces.new([tg[i][j], tg[i + 1][j], tg[i + 1][j + 1], tg[i][j + 1]])
            bm_roof.faces.new([bg[i][j], bg[i][j + 1], bg[i + 1][j + 1], bg[i + 1][j]])
    add_box(bm_roof, (0.0, 0.0, roof_z + rh + 0.16), (0.36, rd + 0.35, 0.28))
    for end_y in (-rd * 0.5 - 0.12, rd * 0.5 + 0.12):
        add_box(bm_roof, (0.0, end_y, roof_z + rh + 0.34), (0.40, 0.44, 0.42), (0.28 if end_y > 0 else -0.28, 0, 0))

    # Gable triangle with dark wood truss + arched Koshi fan lattice window (ref 01!)
    for gy in (-2.85, 2.95) if variant != 2 else (-3.05, 3.05):
        gw = 3.05 if variant != 2 else 3.65
        v1 = bm_plaster.verts.new((-gw, gy, roof_z))
        v2 = bm_plaster.verts.new((gw, gy, roof_z))
        v3 = bm_plaster.verts.new((0.0, gy, roof_z + rh - 0.15))
        bm_plaster.faces.new([v1, v2, v3] if gy < 0 else [v2, v1, v3])
        fsign = -1.0 if gy < 0 else 1.0
        add_arched_gable_fanlight(bm_dark, bm_shoji, gy, roof_z + 0.22, radius=1.22, facing_sign=fsign)
        add_box(bm_dark, (0.0, gy + fsign * 0.09, roof_z + 0.15), (gw * 1.9, 0.12, 0.14))

    finish_bmesh(bm_stone, f"{name}_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, f"{name}_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, f"{name}_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, f"{name}_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, f"{name}_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_roof, f"{name}_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, f"{name}_Lantern", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_gold, f"{name}_Brass", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_green, f"{name}_Planter", col, parent=root, mat=mats["pine"])
    finish_bmesh(bm_idark, f"{name}_DoorRecess", col, parent=root, mat=mats["interior_dark"])
    finish_bmesh(bm_ramp, f"{name}_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


def build_tea_house_tavern(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Distinct larger 2-story Tea House & Tavern (ref 10) with openable doorway alcove & RampCol."""
    root = make_empty("Town_Tea_House_Tavern", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()
    bm_idark = bmesh.new()
    bm_ramp = bmesh.new()

    add_box(bm_stone, (0, 0, 0.25), (14.4, 10.4, 0.70))
    add_stairs(bm_stone, (0.0, -6.1, 0.0), 3.6, 1.0, 0.60, 3, direction="+Y", bm_ramp=bm_ramp)
    gz = 0.60
    # Back & side walls + front wall leaving 2.8m doorway open at (0, -4.6)
    add_box(bm_wood, (0, 4.6, gz + 1.8), (13.2, 0.22, 3.6))
    for sx in (-6.6, 6.6):
        add_box(bm_wood, (sx, 0, gz + 1.8), (0.22, 9.2, 3.6))
        add_box(bm_shoji, (sx + (0.04 if sx > 0 else -0.04), 0, gz + 1.8), (0.24, 5.2, 2.0))
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 4.0, -4.6, gz + 1.8), (5.2, 0.22, 3.6))
        add_box(bm_shoji, (side * 4.0, -4.64, gz + 1.65), (3.0, 0.24, 2.2))
    add_box(bm_plaster, (0, -4.6, gz + 3.15), (3.0, 0.22, 0.90))
    add_box(bm_idark, (0, -3.5, gz + 1.35), (2.7, 0.20, 2.7))

    for px in (-6.6, -1.45, 1.45, 6.6):
        for py in (-4.6, 4.6):
            add_box(bm_dark, (px, py, gz + 1.8), (0.24, 0.24, 3.6))

    # Colorful noren banners + lantern row + outdoor tea benches (ref 10!)
    for i, nx in enumerate((-2.8, -0.95, 0.95, 2.8)):
        bm_t = bm_blue if i % 2 == 0 else bm_red
        add_box(bm_t, (nx, -4.92, gz + 2.65), (1.45, 0.06, 0.85))
    for lx in (-4.6, -2.3, 0.0, 2.3, 4.6):
        add_cylinder(bm_glow, (lx, -5.25, gz + 2.2), (lx, -5.25, gz + 2.68), 0.20, 0.20, 8)
    for bx in (-4.8, 4.8):
        add_box(bm_wood, (bx, -5.7, gz + 0.42), (2.0, 0.65, 0.10))
        add_box(bm_dark, (bx, -5.7, gz + 0.20), (1.7, 0.50, 0.40))

    # Lower front eaves awning
    add_curved_roof_shell(bm_roof, (0.0, -5.1), gz + 3.25, 14.8, 2.4, 0.72, 12.6, 0.14, 12, 5, 0.26, 0.12)
    # Upper floor + gallery balcony + shoji windows
    uz = gz + 3.6
    add_box(bm_plaster, (0.0, 0.2, uz + 1.45), (11.6, 8.2, 2.9))
    add_box(bm_shoji, (0.0, -3.92, uz + 1.45), (8.6, 0.14, 1.9))
    add_box(bm_wood, (0.0, -4.3, uz + 0.10), (12.0, 1.15, 0.16))
    add_box(bm_dark, (0.0, -4.82, uz + 0.90), (11.8, 0.10, 0.10))
    for bx in (-5.8, -2.9, 0.0, 2.9, 5.8):
        add_box(bm_dark, (bx, -4.82, uz + 0.50), (0.12, 0.12, 0.85))

    # Main curved irimoya roof + ridge end caps
    add_curved_roof_shell(bm_roof, (0.0, 0.0), uz + 2.95, 16.2, 12.0, 3.7, 10.0, 0.18, 16, 10, 0.72, 0.44)
    add_box(bm_roof, (0.0, 0.0, uz + 6.70), (10.2, 0.42, 0.34))

    finish_bmesh(bm_stone, "Tavern_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Tavern_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Tavern_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Tavern_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Tavern_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_roof, "Tavern_Roofs", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, "Tavern_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_blue, "Tavern_Noren_Blue", col, parent=root, mat=mats["noren_blue"])
    finish_bmesh(bm_red, "Tavern_Noren_Red", col, parent=root, mat=mats["noren_red"])
    finish_bmesh(bm_idark, "Tavern_DoorRecess", col, parent=root, mat=mats["interior_dark"])
    finish_bmesh(bm_ramp, "Tavern_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)

    bm_tf, bm_tp, bm_tg = bmesh.new(), bmesh.new(), bmesh.new()
    add_physical_door_assembly(bm_tf, bm_tp, bm_tg, (0.0, -4.6, gz), 2.65, 2.65, facing="-Y", style="shoji", add_jambs=True)
    finish_bmesh(bm_tf, "PortalDoor_Tavern_Interior_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_tp, "PortalDoor_Tavern_Interior_Panel", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tg, "PortalDoor_Tavern_Interior_Gold", col, parent=root, mat=mats["gold"])
    return root


def build_blacksmith_and_stalls(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Open-front Blacksmith Forge (ref 14) + Weapon Rack + Market Stalls & RampCol."""
    root = make_empty("Village_Blacksmith_Shop", col, location=location, rot_z_deg=rot_z_deg)
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_roof = bmesh.new()
    bm_glow = bmesh.new()
    bm_red = bmesh.new()
    bm_blue = bmesh.new()
    bm_gold = bmesh.new()
    bm_iron = bmesh.new()
    bm_ramp = bmesh.new()

    add_box(bm_stone, (0, 0, 0.15), (8.4, 6.2, 0.50))
    add_stairs(bm_stone, (0.0, -3.7, 0.0), 4.2, 0.8, 0.40, 2, direction="+Y", bm_ramp=bm_ramp)
    gz = 0.40
    for px in (-3.8, 0.0, 3.8):
        for py in (-2.7, 2.7):
            add_box(bm_dark, (px, py, gz + 1.55), (0.24, 0.24, 3.10))
    add_box(bm_dark, (0, -2.7, gz + 3.05), (8.0, 0.24, 0.24))
    add_curved_roof_shell(bm_roof, (0, 0), gz + 3.15, 9.8, 7.8, 2.5, 5.8, 0.14, 12, 8, 0.48, 0.24)
    add_box(bm_gold, (0, -3.7, gz + 3.65), (1.4, 0.12, 0.34))

    # Brick Hearth & Glowing Forge Fire + Chimney + Anvil + Weapon Rack (ref 14!)
    add_box(bm_stone, (-2.1, 1.3, gz + 1.15), (2.3, 1.9, 2.30))
    add_box(bm_stone, (-2.1, 1.6, gz + 3.20), (1.1, 1.1, 2.20))
    add_box(bm_glow, (-2.1, 0.40, gz + 0.85), (1.2, 0.45, 0.70))
    add_cylinder(bm_wood, (-0.3, -0.5, gz), (-0.3, -0.5, gz + 0.65), 0.34, 0.32, 8)
    add_box(bm_iron, (-0.3, -0.5, gz + 0.82), (0.78, 0.34, 0.34))
    # Quench trough + weapon rack
    add_box(bm_stone, (1.2, -1.6, gz + 0.22), (1.1, 0.55, 0.44))
    add_box(bm_wood, (2.6, -2.2, gz + 0.55), (1.6, 0.35, 1.1))
    for wx in (2.1, 2.5, 2.9):
        add_cylinder(bm_iron, (wx, -2.2, gz + 0.2), (wx, -2.2, gz + 1.65), 0.04, 0.02, 6)

    # Two colorful Market Stalls in front/side
    for idx, (sx, sy) in enumerate([(5.6, -1.2), (-5.8, -1.2)]):
        add_box(bm_wood, (sx, sy, gz + 0.45), (2.6, 1.3, 0.90))
        for dx in (-1.2, 1.2):
            for dy in (-0.55, 0.55):
                add_box(bm_dark, (sx + dx, sy + dy, gz + 1.25), (0.09, 0.09, 2.50))
        bm_awn = bm_red if idx == 0 else bm_blue
        add_box(bm_awn, (sx, sy - 0.1, gz + 2.45), (2.9, 1.9, 0.10), (0.28, 0, 0))
    for cx, cy in [(3.1, -2.65), (3.8, -2.65), (-3.7, -2.65)]:
        add_box(bm_wood, (cx, cy, gz + 0.35), (0.68, 0.68, 0.70))

    finish_bmesh(bm_stone, "Smithy_Stone", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, "Smithy_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Smithy_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_roof, "Smithy_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, "Smithy_ForgeGlow", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_red, "Smithy_AwningRed", col, parent=root, mat=mats["noren_red"])
    finish_bmesh(bm_blue, "Smithy_AwningBlue", col, parent=root, mat=mats["noren_blue"])
    finish_bmesh(bm_gold, "Smithy_Gold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_iron, "Smithy_Iron", col, parent=root, mat=mats["iron_metal"])
    finish_bmesh(bm_ramp, "Smithy_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


def build_wooden_boat(col, mats, name="Harbour_Boat", location=(0, 0, 0), rot_z_deg=0.0, furled=False):
    """Anime-style wooden harbour sailboat / sampan (ref 02 & 13) with furled or billowing sail."""
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    bm_hull = bmesh.new()
    bm_dark = bmesh.new()
    bm_sail = bmesh.new()

    stations = [(-3.8, 0.15, 0.88, 0.45), (-2.2, 0.98, 0.56, 0.0), (0.0, 1.28, 0.48, -0.15), (2.2, 0.92, 0.58, 0.0), (4.0, 0.10, 0.98, 0.55)]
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
        bm_hull.faces.new([r0[1], r1[1], r1[2], r0[2]])

    for bx in (-1.6, 0.0, 1.6):
        add_box(bm_dark, (bx, 0.0, 0.58), (0.45, 1.6, 0.08))
    add_cylinder(bm_dark, (-0.2, 0.0, 0.35), (-0.2, 0.0, 5.1 if not furled else 4.2), 0.10, 0.07, 8)
    if furled:
        # Moored sampan: furled cloth roll slung along upper horizontal yardarm + bamboo cargo canopy (ref 02 & 13)
        add_cylinder(bm_dark, (-0.2, -1.7, 3.85), (-0.2, 1.7, 3.85), 0.055, 0.055, 6)
        add_cylinder(bm_sail, (-0.10, -1.5, 3.72), (-0.10, 1.5, 3.72), 0.20, 0.18, 8)
        add_cylinder(bm_sail, (-0.9, 0.0, 0.72), (0.8, 0.0, 0.72), 0.72, 0.72, 10)
    else:
        add_cylinder(bm_dark, (-0.2, -1.7, 4.6), (-0.2, 1.7, 4.6), 0.06, 0.06, 6)
        add_cylinder(bm_dark, (-0.2, -1.5, 1.6), (-0.2, 1.5, 1.6), 0.05, 0.05, 6)
        # Curved bamboo-battened anime sampan sail + furled top roll (ref 13!)
        add_cylinder(bm_sail, (-0.12, -1.5, 4.45), (-0.12, 1.5, 4.45), 0.22, 0.22, 8)
        nx_s, nz_s = 6, 8
        sg = []
        for iz in range(nz_s + 1):
            tz = iz / nz_s
            z = 1.65 + tz * 2.75
            row = []
            for iy in range(nx_s + 1):
                ty = -1.0 + 2.0 * (iy / nx_s)
                y = ty * 1.42
                billow = 0.36 * math.sin(tz * math.pi) * (1.0 - 0.4 * ty * ty)
                row.append(bm_sail.verts.new((0.02 + billow, y, z)))
            sg.append(row)
        for iz in range(nz_s):
            for iy in range(nx_s):
                bm_sail.faces.new([sg[iz][iy], sg[iz][iy + 1], sg[iz + 1][iy + 1], sg[iz + 1][iy]])
        for batten_z in (2.25, 2.95, 3.65):
            add_cylinder(bm_dark, (0.28, -1.42, batten_z), (0.28, 1.42, batten_z), 0.035, 0.035, 6)
    # Steering oar
    add_cylinder(bm_dark, (-3.5, 0.3, 0.7), (-5.2, 0.5, -0.4), 0.04, 0.03, 6)

    finish_bmesh(bm_hull, f"{name}_Hull", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, f"{name}_Mast", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_sail, f"{name}_Sail", col, parent=root, mat=mats["sail_cloth"])
    return root


def build_sakura_tree(col, mats, name="Sakura_Tree", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0, seed=42):
    """
    Layered fluffy anime Sakura Tree with darker twisted gnarled trunk,
    visible forked boughs, and multi-cluster scalloped blossom cloud shelves.
    """
    rng = random.Random(seed)
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_bark = bmesh.new()
    bm_blossom = bmesh.new()
    bm_deep = bmesh.new()

    # Darker twisted gnarled main trunk with subtle helical sway
    tw = rng.uniform(-0.18, 0.18)
    trunk_pts = [
        (0.0, 0.0, -0.30),
        (0.18 + tw, -0.14, 0.85),
        (0.55 - tw * 0.6, 0.22 + tw, 1.95),
        (0.38 + tw, 0.46, 2.95),
        (0.72, 0.24 - tw, 3.95),
    ]
    add_tapered_branch(bm_bark, trunk_pts, [0.46, 0.33, 0.26, 0.20, 0.13], 7)

    # Flared gnarled root buttresses
    for ang_deg in (18, 108, 198, 292):
        a = math.radians(ang_deg + rng.uniform(-12, 12))
        add_tapered_branch(
            bm_bark,
            [(0.16 * math.cos(a), 0.16 * math.sin(a), 0.55), (0.68 * math.cos(a), 0.68 * math.sin(a), 0.06), (1.08 * math.cos(a), 1.08 * math.sin(a), -0.24)],
            [0.16, 0.10, 0.04], 5
        )

    # Crooked spreading main boughs & secondary twigs reaching into blossom shelves
    boughs = [
        ([trunk_pts[2], (-0.45, -0.65, 2.85), (-1.75, -1.25, 3.65), (-2.65, -1.65, 4.25)], [0.17, 0.13, 0.08, 0.04]),
        ([trunk_pts[2], (1.55, -0.55, 3.10), (2.75, -1.10, 4.05), (3.45, -0.75, 4.70)], [0.16, 0.11, 0.07, 0.04]),
        ([trunk_pts[3], (0.55, 1.45, 3.95), (0.20, 2.55, 4.85), (-0.35, 3.05, 5.45)], [0.15, 0.10, 0.06, 0.03]),
        ([trunk_pts[4], (1.35, 1.05, 5.10), (1.85, 1.45, 5.95)], [0.12, 0.07, 0.03]),
        ([trunk_pts[4], (-0.25, 0.55, 5.05), (-1.15, 0.70, 6.00)], [0.12, 0.07, 0.03]),
        ([trunk_pts[3], (-1.15, 1.10, 3.95), (-2.15, 1.40, 4.75)], [0.13, 0.08, 0.04]),
    ]
    for pts, rads in boughs:
        add_tapered_branch(bm_bark, pts, rads, 5)

    # Multi-cluster fluffy blossom tufts: core shelves + clustered satellite puffs (NO smooth spheres!)
    canopy_shelves = [
        # (center, base_radius, n_subpuffs, z_squash)
        ((-2.55, -1.55, 4.55), 1.05, 4, 0.62),
        ((-1.45, -0.85, 5.10), 0.95, 3, 0.60),
        ((3.25, -0.95, 5.05), 1.10, 4, 0.62),
        ((2.15, -0.45, 5.55), 0.95, 3, 0.60),
        ((0.15, 2.85, 5.65), 1.05, 4, 0.62),
        ((-2.05, 1.35, 5.05), 0.95, 3, 0.60),
        ((1.75, 1.35, 6.40), 1.05, 3, 0.64),
        ((-0.95, 0.65, 6.45), 1.10, 4, 0.64),
        ((0.45, 0.25, 7.05), 1.15, 4, 0.66),
        ((0.85, -1.15, 5.85), 0.90, 3, 0.58),
    ]

    def add_fluffy_tuft(target_bm, pos, rad, squash, subdiv, tuft_seed):
        bm_tmp = bmesh.new()
        add_sphere(bm_tmp, (0, 0, 0), rad, subdivisions=subdiv, scale=(1.15, 1.08, squash))
        for v in bm_tmp.verts:
            d = v.co.normalized()
            ang = math.atan2(d.y, d.x)
            # Scalloped multi-lobe blossom cloud silhouette instead of smooth ball
            lobe = (
                0.18 * math.sin(ang * 4.0 + tuft_seed * 0.7) * math.cos(d.z * 3.1)
                + 0.14 * math.cos(ang * 3.0 - tuft_seed * 1.1)
                + 0.08 * math.sin((d.x + d.y) * 4.2 + tuft_seed)
            )
            v.co += d * (rad * lobe) + Vector(pos)
        bm_tmp.verts.ensure_lookup_table()
        vm = {v.index: target_bm.verts.new(v.co) for v in bm_tmp.verts}
        for f in bm_tmp.faces:
            target_bm.faces.new([vm[v.index] for v in f.verts])
        bm_tmp.free()

    for s_idx, (c_pos, c_rad, n_sub, z_sq) in enumerate(canopy_shelves):
        cx, cy, cz = c_pos
        # Main upper sunlit blossom lobe
        add_fluffy_tuft(bm_blossom, (cx, cy, cz + 0.12), c_rad, z_sq, 2, seed + s_idx * 13)
        # Shaded lower/inner blossom belly for anime two-tone depth
        add_fluffy_tuft(bm_deep, (cx * 0.94, cy * 0.94, cz - 0.34), c_rad * 0.88, z_sq * 0.88, 1, seed + s_idx * 19)
        # Satellite airy blossom tufts breaking up the silhouette into fluffy clouds
        for k in range(n_sub):
            a = (2.0 * math.pi * k) / n_sub + rng.uniform(-0.4, 0.4)
            dist = c_rad * rng.uniform(0.62, 0.88)
            px = cx + math.cos(a) * dist
            py = cy + math.sin(a) * dist
            pz = cz + rng.uniform(-0.18, 0.32)
            pr = c_rad * rng.uniform(0.52, 0.74)
            add_fluffy_tuft(bm_blossom, (px, py, pz), pr, z_sq * 1.05, 1, seed + s_idx * 31 + k * 7)

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_blossom, f"{name}_Canopy", col, parent=root, mat=mats["blossom"], smooth=True)
    finish_bmesh(bm_deep, f"{name}_CanopyShade", col, parent=root, mat=mats["blossom_deep"], smooth=True)
    return root


def build_coastal_pine(col, mats, name="Coastal_Pine", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0):
    """Windswept Japanese Coastal Pine (refs 03 & 05) with layered flat needle pads."""
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    bm_bark = bmesh.new()
    bm_pine = bmesh.new()

    add_tapered_branch(bm_bark, [(0, 0, -0.25), (0.35, 0.12, 1.8), (-0.25, 0.25, 3.8), (0.25, 0.0, 5.7)], [0.38, 0.26, 0.18, 0.10], 6)
    add_tapered_branch(bm_bark, [(0.1, 0.1, 2.7), (2.4, 0.7, 3.5)], [0.14, 0.06], 5)
    add_tapered_branch(bm_bark, [(-0.1, 0.2, 3.6), (-2.3, -0.6, 4.5)], [0.13, 0.05], 5)
    add_tapered_branch(bm_bark, [(0.0, 0.1, 4.6), (0.8, -1.6, 5.1)], [0.11, 0.05], 5)

    for pos, rad, sc in [
        ((2.5, 0.8, 3.8), 1.45, (1.5, 1.35, 0.42)),
        ((1.8, 0.4, 4.2), 1.10, (1.4, 1.25, 0.38)),
        ((-2.4, -0.6, 4.8), 1.45, (1.5, 1.35, 0.42)),
        ((-1.7, -0.2, 5.2), 1.10, (1.4, 1.25, 0.38)),
        ((0.9, -1.7, 5.3), 1.25, (1.4, 1.25, 0.40)),
        ((0.2, 0.1, 6.1), 1.85, (1.5, 1.35, 0.46)),
        ((0.5, 0.3, 6.6), 1.30, (1.4, 1.30, 0.42)),
    ]:
        add_sphere(bm_pine, pos, rad, subdivisions=2, scale=sc)

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_pine, f"{name}_Needles", col, parent=root, mat=mats["pine"], smooth=True)
    return root
