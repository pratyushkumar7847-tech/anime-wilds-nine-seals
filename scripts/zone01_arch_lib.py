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


# v25: slightly larger village-house interiors (spacious 1F/2F for 1.98 m hero + camera)
VILLAGE_HOUSE_PLAN_SCALE = 1.16   # +16% wider & deeper plan footprint
VILLAGE_HOUSE_1F_HEIGHT = 3.15    # was 2.95 m
VILLAGE_HOUSE_2F_HEIGHT = 2.65    # was 2.55 m


def scale_bmesh_plan(bm, scale=VILLAGE_HOUSE_PLAN_SCALE):
    """Scale a village-house bmesh in plan (X/Y) about its origin, keeping all heights unchanged."""
    if abs(scale - 1.0) > 1e-6:
        bmesh.ops.scale(bm, vec=(scale, scale, 1.0), verts=bm.verts)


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


def _mix_rgba_node(nt, blend_type="MIX"):
    """Create a Blender 4/5 ShaderNodeMix(RGBA) and return (node, fac_in, a_in, b_in, out_rgba)."""
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend_type
    return m, m.inputs[0], m.inputs[6], m.inputs[7], m.outputs[2]


def load_painterly_materials(tex_dir):
    """Create Blender PBR materials backed by our procedural painterly PNG textures."""
    specs = {
        "wood": ("tex_wood_warm.png", 0.78, 0.0, None, 0.0),
        "wood_dark": ("tex_wood_dark.png", 0.80, 0.0, None, 0.0),
        "shrine_red": ("tex_shrine_crimson.png", 0.54, 0.05, None, 0.0),
        "roof": ("tex_roof_slate.png", 0.68, 0.10, None, 0.0),
        "plaster": ("tex_plaster_cream.png", 0.94, 0.0, None, 0.0),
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
            # World-aligned rock + automatic upward-facing slope grass for Blender Cycles previews
            nt.nodes.remove(tex_node)
            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            tex_coord.location = (-860, 180)
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            geom.location = (-860, -160)

            rock_img = bpy.data.images.load(tex_path, check_existing=True)
            rock_tex = nt.nodes.new("ShaderNodeTexImage")
            rock_tex.image = rock_img
            rock_tex.projection = "BOX"
            rock_tex.projection_blend = 0.22
            rock_tex.location = (-520, 260)
            map_r = nt.nodes.new("ShaderNodeMapping")
            map_r.inputs["Scale"].default_value = (0.085, 0.085, 0.085)
            map_r.location = (-700, 260)
            nt.links.new(tex_coord.outputs["Object"], map_r.inputs["Vector"])
            nt.links.new(map_r.outputs["Vector"], rock_tex.inputs["Vector"])

            # Cool Wuthering Waves anime slate-grey tint over rock texture (#4D5D6B -> #B4BEC6)
            tint_mix, tint_fac, tint_a, tint_b, tint_out = _mix_rgba_node(nt, "MULTIPLY")
            tint_fac.default_value = 0.25
            tint_b.default_value = (0.90, 0.95, 1.0, 1.0)
            tint_mix.location = (-300, 260)
            nt.links.new(rock_tex.outputs["Color"], tint_a)

            grass_p = os.path.join(tex_dir, "tex_grass_meadow.png")
            grass_img = bpy.data.images.load(grass_p, check_existing=True)
            grass_tex = nt.nodes.new("ShaderNodeTexImage")
            grass_tex.image = grass_img
            grass_tex.projection = "BOX"
            grass_tex.projection_blend = 0.25
            grass_tex.location = (-520, 20)
            map_g = nt.nodes.new("ShaderNodeMapping")
            map_g.inputs["Scale"].default_value = (0.14, 0.14, 0.14)
            map_g.location = (-700, 20)
            nt.links.new(tex_coord.outputs["Object"], map_g.inputs["Vector"])
            nt.links.new(map_g.outputs["Vector"], grass_tex.inputs["Vector"])

            sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep_n.location = (-660, -160)
            nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
            sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep_p.location = (-660, -280)
            nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

            slope_ramp = nt.nodes.new("ShaderNodeMapRange")
            slope_ramp.inputs["From Min"].default_value = 0.66
            slope_ramp.inputs["From Max"].default_value = 0.84
            slope_ramp.clamp = True
            slope_ramp.location = (-460, -160)
            nt.links.new(sep_n.outputs["Z"], slope_ramp.inputs["Value"])

            height_ramp = nt.nodes.new("ShaderNodeMapRange")
            height_ramp.inputs["From Min"].default_value = 1.15
            height_ramp.inputs["From Max"].default_value = 2.25
            height_ramp.clamp = True
            height_ramp.location = (-460, -320)
            nt.links.new(sep_p.outputs["Z"], height_ramp.inputs["Value"])

            mask_mul = nt.nodes.new("ShaderNodeMath")
            mask_mul.operation = "MULTIPLY"
            mask_mul.location = (-260, -200)
            nt.links.new(slope_ramp.outputs["Result"], mask_mul.inputs[0])
            nt.links.new(height_ramp.outputs["Result"], mask_mul.inputs[1])

            final_mix, fm_fac, fm_a, fm_b, fm_out = _mix_rgba_node(nt, "MIX")
            final_mix.location = (-120, 200)
            nt.links.new(mask_mul.outputs["Value"], fm_fac)
            nt.links.new(tint_out, fm_a)
            nt.links.new(grass_tex.outputs["Color"], fm_b)
            nt.links.new(fm_out, bsdf.inputs["Base Color"])

            nrm_path = os.path.join(tex_dir, "tex_cliff_rock_normal.png")
            if os.path.exists(nrm_path):
                nrm_img = bpy.data.images.load(nrm_path, check_existing=True)
                nrm_img.colorspace_settings.name = "Non-Color"
                nrm_tex = nt.nodes.new("ShaderNodeTexImage")
                nrm_tex.image = nrm_img
                nrm_tex.projection = "BOX"
                nrm_tex.projection_blend = 0.2
                nrm_tex.location = (-360, -60)
                nt.links.new(map_r.outputs["Vector"], nrm_tex.inputs["Vector"])
                nrm_node = nt.nodes.new("ShaderNodeNormalMap")
                nrm_node.inputs["Strength"].default_value = 0.35
                nrm_node.location = (-120, -60)
                nt.links.new(nrm_tex.outputs["Color"], nrm_node.inputs["Color"])
                nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
        elif em_col is not None and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = em_col
            bsdf.inputs["Emission Strength"].default_value = em_str
        mats[key] = mat

    # Dedicated vertex-colored two-tone anime foliage materials for Green & Sakura trees
    for fkey, tex_name, rough_v, em_str_v in [
        ("foliage_green", "tex_green_foliage.png", 0.84, 0.04),
        ("foliage_sakura", "tex_sakura_petal.png", 0.78, 0.10),
    ]:
        fmat_name = f"Mat_Z01_{fkey}"
        if fmat_name in bpy.data.materials:
            mats[fkey] = bpy.data.materials[fmat_name]
        else:
            fmat = bpy.data.materials.new(name=fmat_name)
            if hasattr(fmat, "use_nodes") and not fmat.use_nodes:
                fmat.use_nodes = True
            nt = fmat.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            bsdf.inputs["Roughness"].default_value = rough_v
            bsdf.inputs["Metallic"].default_value = 0.0

            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "Col"
            vcol.location = (-520, 260)

            tex_p = os.path.join(tex_dir, tex_name)
            if os.path.exists(tex_p):
                img = bpy.data.images.load(tex_p, check_existing=True)
                tex_n = nt.nodes.new("ShaderNodeTexImage")
                tex_n.image = img
                tex_n.location = (-520, 0)
                mix, m_fac, m_a, m_b, m_out = _mix_rgba_node(nt, "MULTIPLY")
                m_fac.default_value = 0.30
                mix.location = (-260, 180)
                nt.links.new(vcol.outputs["Color"], m_a)
                nt.links.new(tex_n.outputs["Color"], m_b)
                nt.links.new(m_out, bsdf.inputs["Base Color"])
                nt.links.new(m_out, bsdf.inputs["Emission Color"])
            else:
                nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
                nt.links.new(vcol.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = em_str_v
            mats[fkey] = fmat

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
                    mix, m_fac, m_a, m_b, m_out = _mix_rgba_node(nt, "MIX")
                    m_fac.default_value = 0.22
                    m_a.default_value = (0.08, 0.56, 0.68, 1.0)
                    m_b.default_value = (0.34, 0.88, 0.90, 1.0)
                    nt.links.new(disp_tex.outputs["Color"], m_fac)
                    nt.links.new(m_out, bsdf.inputs["Base Color"])
                if "Alpha" in bsdf.inputs:
                    bsdf.inputs["Alpha"].default_value = 0.80
        elif key == "waterfall_ref":
            streak_p = os.path.join(tex_dir, "tex_waterfall_streaks.png")
            if os.path.exists(streak_p):
                nt = mat.node_tree
                coord = nt.nodes.new("ShaderNodeTexCoord")
                mapping = nt.nodes.new("ShaderNodeMapping")
                mapping.inputs["Scale"].default_value = (1.6, 1.2, 1.0)
                nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])
                st_tex = nt.nodes.new("ShaderNodeTexImage")
                st_tex.image = bpy.data.images.load(streak_p, check_existing=True)
                nt.links.new(mapping.outputs["Vector"], st_tex.inputs["Vector"])
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(st_tex.outputs["Color"], sep.inputs["Color"])
                mix, m_fac, m_a, m_b, m_out = _mix_rgba_node(nt, "MIX")
                m_a.default_value = (0.14, 0.72, 0.90, 1.0)
                m_b.default_value = (0.95, 0.99, 1.0, 1.0)
                nt.links.new(sep.outputs["Red"], m_fac)
                nt.links.new(m_out, bsdf.inputs["Base Color"])
                nt.links.new(m_out, bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 0.36
                if "Alpha" in bsdf.inputs:
                    bsdf.inputs["Alpha"].default_value = 0.92
        elif key == "waterfall_foam":
            ph_dir = os.path.join(os.path.dirname(tex_dir), "polyhaven")
            op_p = os.path.join(ph_dir, "waterfall_foam_opacity_1k.jpg")
            if os.path.exists(op_p):
                nt = mat.node_tree
                coord = nt.nodes.new("ShaderNodeTexCoord")
                sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
                nt.links.new(coord.outputs["UV"], sep_uv.inputs["Vector"])
                mapping = nt.nodes.new("ShaderNodeMapping")
                mapping.inputs["Scale"].default_value = (4.0, 1.4, 1.0)
                nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])
                op_tex = nt.nodes.new("ShaderNodeTexImage")
                op_tex.image = bpy.data.images.load(op_p, check_existing=True)
                nt.links.new(mapping.outputs["Vector"], op_tex.inputs["Vector"])
                # Radial fade out from UV.y = 0 -> 1
                fade = nt.nodes.new("ShaderNodeMapRange")
                fade.inputs["From Min"].default_value = 0.35
                fade.inputs["From Max"].default_value = 1.0
                fade.inputs["To Min"].default_value = 0.85
                fade.inputs["To Max"].default_value = 0.0
                fade.clamp = True
                nt.links.new(sep_uv.outputs["Y"], fade.inputs["Value"])
                mul_a = nt.nodes.new("ShaderNodeMath")
                mul_a.operation = "MULTIPLY"
                nt.links.new(op_tex.outputs["Color"], mul_a.inputs[0])
                nt.links.new(fade.outputs["Result"], mul_a.inputs[1])
                if "Alpha" in bsdf.inputs:
                    nt.links.new(mul_a.outputs["Value"], bsdf.inputs["Alpha"])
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


# ---------------------------------------------------------------------------
# Stylized Nature Pack Kitbash Library (Quaternius + Stylized Cliffs)
# ---------------------------------------------------------------------------

_ROCK_MESH_CACHE = {}
_TREE_ARCHETYPE_CACHE = {}
_HOUSE_ARCHETYPE_CACHE = {}


def load_stylized_nature_library(assets_dir, cliff_mat=None, distant_mat=None):
    """
    Import all lean mobile-ready stylized GLB assets from godot_project/assets/stylized_nature/
    into reusable Blender Mesh datablocks (instanced via shared mesh buffers for Android).
    """
    lib = {}
    _ROCK_MESH_CACHE.clear()
    _TREE_ARCHETYPE_CACHE.clear()
    _HOUSE_ARCHETYPE_CACHE.clear()

    single_assets = {
        "cliff_wall_01": ("stylized_cliff_wall_01.glb", cliff_mat),
        "cliff_wall_02": ("stylized_cliff_wall_02.glb", cliff_mat),
        "cliff_monolith_01": ("stylized_cliff_monolith_01.glb", cliff_mat),
        "cliff_terrace_01": ("stylized_cliff_terrace_01.glb", cliff_mat),
        "coastal_slab_01": ("stylized_coastal_slab_01.glb", cliff_mat),
        "rock_arch_01": ("stylized_rock_arch_01.glb", cliff_mat),
        "distant_peak_01": ("stylized_distant_peak_01.glb", distant_mat),
        "distant_ridge_01": ("stylized_distant_ridge_01.glb", distant_mat),
        "q_rock_01": ("quaternius_rock_01.glb", cliff_mat),
        "q_rock_02": ("quaternius_rock_02.glb", cliff_mat),
        "q_rock_03": ("quaternius_rock_03.glb", cliff_mat),
        "q_slab_01": ("quaternius_slab_01.glb", cliff_mat),
        "q_bush_01": ("quaternius_bush_01.glb", None),
        "q_grass_01": ("quaternius_grass_01.glb", None),
    }

    for key, (fname, mat_override) in single_assets.items():
        fpath = os.path.join(assets_dir, fname)
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"Missing stylized asset GLB: {fpath}")
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=fpath)
        imported = [o for o in bpy.data.objects if o not in before]
        mesh_objs = sorted([o for o in imported if o.type == "MESH"], key=lambda o: o.name)
        o = mesh_objs[0]
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        mesh = o.data
        mesh.name = f"Stylized_{key}"
        if mat_override is not None:
            mesh.materials.clear()
            mesh.materials.append(mat_override)
        pts = [Vector(c) for c in o.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        lib[key] = {
            "mesh": mesh,
            "min": mn,
            "max": mx,
            "size": mx - mn,
        }
        _ROCK_MESH_CACHE[key] = mesh
        for obj in imported:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Multi-part stylized trees (Bark + Canopy/Needles)
    tree_assets = {
        "green_0": "quaternius_tree_green_01.glb",
        "green_1": "quaternius_tree_green_02.glb",
        "pine_0": "quaternius_pine_01.glb",
        "pine_1": "quaternius_pine_02.glb",
        "sakura_0": "quaternius_sakura_01.glb",
        "sakura_1": "quaternius_sakura_02.glb",
        "sakura_2": "quaternius_sakura_03.glb",
    }
    for key, fname in tree_assets.items():
        fpath = os.path.join(assets_dir, fname)
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"Missing stylized tree GLB: {fpath}")
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=fpath)
        imported = [o for o in bpy.data.objects if o not in before]
        mesh_objs = sorted([o for o in imported if o.type == "MESH"], key=lambda o: o.name)
        parts = []
        for o in mesh_objs:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            suffix = "Bark" if "bark" in o.name.lower() else ("Needles" if "needles" in o.name.lower() else "Canopy")
            mesh = o.data
            mesh.name = f"StylizedTree_{key}_{suffix}"
            parts.append((suffix, mesh))
        _TREE_ARCHETYPE_CACHE[key] = parts
        for obj in imported:
            bpy.data.objects.remove(obj, do_unlink=True)

    return lib


def _sculpt_stylized_rock_mesh(mesh, is_cliff=False):
    """Weld split GLB vertices so smooth shading actually eliminates flat faceted triangles!"""
    if mesh.get("_v42_welded_sculpt", False):
        return
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # CRITICAL FIX: imported .glb rocks have split per-triangle vertices -> weld them first!
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.002)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=0.22)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if is_cliff:
        for v in bm.verts:
            co = v.co
            wave = math.sin(co.x * 1.1 + co.y * 0.85) * 0.16
            strata_step = math.floor((co.z + wave) * 3.0) / 3.0
            ledge = ((co.z + wave) - strata_step) * 0.045
            crack = math.sin(co.x * 2.5 - co.y * 2.0 + co.z * 0.5) * 0.010
            n = v.normal if v.normal.length > 0.001 else Vector((0.0, 0.0, 1.0))
            v.co.x += n.x * (ledge + crack)
            v.co.y += n.y * (ledge + crack)
    if mesh.vertices:
        mn_x = min(vv.co.x for vv in mesh.vertices); mx_x = max(vv.co.x for vv in mesh.vertices)
        mn_y = min(vv.co.y for vv in mesh.vertices); mx_y = max(vv.co.y for vv in mesh.vertices)
        mn_z = min(vv.co.z for vv in mesh.vertices); mx_z = max(vv.co.z for vv in mesh.vertices)
        for v in bm.verts:
            v.co.x = max(mn_x, min(mx_x, v.co.x))
            v.co.y = max(mn_y, min(mx_y, v.co.y))
            v.co.z = max(mn_z, min(mx_z, v.co.z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        ax, ay, az = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for loop in f.loops:
            p = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (p.x * 0.25, p.y * 0.25)
            elif ax >= ay:
                loop[uv_layer].uv = (p.y * 0.25, p.z * 0.25)
            else:
                loop[uv_layer].uv = (p.x * 0.25, p.z * 0.25)
    bm.to_mesh(mesh)
    bm.free()
    # Clear stale split-normal custom data so Godot imports our welded smooth normals!
    try:
        mesh.normals_split_custom_set([])
    except Exception:
        pass
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh["_v42_welded_sculpt"] = True


def place_stylized_asset(
    col, asset_lib, asset_key, name, location,
    target_size=None, scale_xyz=None, rot_euler_deg=(0.0, 0.0, 0.0),
    mat=None, parent=None,
):
    """
    Place an instanced stylized rock/cliff/mountain/foliage asset into the scene.
    Either pass target_size=(sx, sy, sz) in world meters OR scale_xyz=(kx, ky, kz).
    Returns (obj, world_aabb_min, world_aabb_max).
    """
    entry = asset_lib[asset_key]
    mesh = entry["mesh"]
    ak_l = str(asset_key).lower()
    if any(k in ak_l for k in ("cliff", "rock", "boulder", "slab", "distant", "arch", "monolith", "terrace")):
        _sculpt_stylized_rock_mesh(mesh, is_cliff=("cliff" in ak_l or "distant" in ak_l or "monolith" in ak_l or "terrace" in ak_l))
    if mat is not None:
        if len(mesh.materials) == 0 or mesh.materials[0] != mat:
            mat_tag = f"{mesh.name}__{mat.name}"
            if mat_tag in _ROCK_MESH_CACHE:
                mesh = _ROCK_MESH_CACHE[mat_tag]
            else:
                mesh = mesh.copy()
                mesh.name = mat_tag
                mesh.materials.clear()
                mesh.materials.append(mat)
                _ROCK_MESH_CACHE[mat_tag] = mesh

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = tuple(math.radians(a) for a in rot_euler_deg)
    if target_size is not None:
        nat = entry["size"]
        obj.scale = Vector((
            target_size[0] / max(0.01, nat.x),
            target_size[1] / max(0.01, nat.y),
            target_size[2] / max(0.01, nat.z),
        ))
    elif scale_xyz is not None:
        obj.scale = Vector(scale_xyz)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    bpy.context.view_layer.update()
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    wmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    wmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return obj, wmin, wmax


def stamp_downloaded_rock_into_bmesh(bm, asset_key, center, target_size, rot_z_deg=0.0):
    """Stamp a stylized boulder mesh into an existing bmesh (e.g. Mansion koi pond)."""
    mesh = _ROCK_MESH_CACHE.get(asset_key) or _ROCK_MESH_CACHE.get("q_rock_01")
    if mesh is None:
        add_box(bm, center, target_size, (0.0, 0.0, math.radians(rot_z_deg)))
        return
    tmp = bmesh.new()
    tmp.from_mesh(mesh)
    xs = [v.co.x for v in tmp.verts]
    ys = [v.co.y for v in tmp.verts]
    zs = [v.co.z for v in tmp.verts]
    sx = target_size[0] / max(0.01, max(xs) - min(xs))
    sy = target_size[1] / max(0.01, max(ys) - min(ys))
    sz = target_size[2] / max(0.01, max(zs) - min(zs))
    xform = (
        Matrix.Translation(center)
        @ Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    bmesh.ops.transform(tmp, matrix=xform, verts=tmp.verts)
    vert_map = {}
    for v in tmp.verts:
        vert_map[v] = bm.verts.new(v.co)
    for f in tmp.faces:
        try:
            bm.faces.new([vert_map[v] for v in f.verts])
        except ValueError:
            pass
    tmp.free()


def add_anime_waterfall_cascade(
    bm, top_center, bot_center, width_top, width_bot,
    lip_out=2.4, segs_u=16, segs_v=18, stream_ripples=4.0,
):
    """
    Build a sculpted S-curve anime waterfall cascade curtain with normalized [0..1] UVs
    (u across width, v=0 at top crest -> v=1 at plunge base) and layered fluted ribbons.
    """
    uv_layer = bm.loops.layers.uv.verify()
    p0 = Vector(top_center)
    p1 = Vector(bot_center)
    horiz = Vector((p1.x - p0.x, p1.y - p0.y, 0.0))
    fwd = Vector((0.0, -1.0, 0.0)) if horiz.length < 1e-4 else horiz.normalized()
    right = Vector((fwd.y, -fwd.x, 0.0)).normalized()

    grid = []
    for iv in range(segs_v + 1):
        v = iv / segs_v
        arc = math.sin(v * math.pi) * lip_out * (1.0 - 0.30 * v)
        z = p0.z + (p1.z - p0.z) * (v ** 1.42)
        xy = Vector((p0.x, p0.y, 0.0)).lerp(Vector((p1.x, p1.y, 0.0)), v) + fwd * arc
        flare = 1.0 + 0.14 * (v ** 2.2)
        w = (width_top + (width_bot - width_top) * v) * flare
        row = []
        for iu in range(segs_u + 1):
            u = iu / segs_u
            lateral = (u - 0.5) * w
            flute = (
                math.sin(u * math.pi * stream_ripples) * 0.28
                + math.cos(u * math.pi * (stream_ripples * 2.0)) * 0.10
            ) * math.sin(v * math.pi)
            pt = Vector((xy.x, xy.y, z)) + right * lateral + fwd * flute
            row.append((bm.verts.new(pt), u, v))
        grid.append(row)

    for iv in range(segs_v):
        for iu in range(segs_u):
            v00, u00, w00 = grid[iv][iu]
            v10, u10, w10 = grid[iv][iu + 1]
            v11, u11, w11 = grid[iv + 1][iu + 1]
            v01, u01, w01 = grid[iv + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            for loop, uv in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
                loop[uv_layer].uv = uv


def add_plunge_foam_ring(bm, center, radius_x, radius_y, segs_u=28, segs_r=5):
    """
    Build a flat radial plunge-pool foam apron with [0..1] UVs (u=angle, v=0 inner -> v=1 outer edge)
    so the waterfall foam shader creates churning concentric white foam rings on the water surface.
    """
    uv_layer = bm.loops.layers.uv.verify()
    cx, cy, cz = center
    rings = []
    for ir in range(segs_r + 1):
        vr = ir / segs_r
        r_frac = 0.08 + 0.92 * vr
        row = []
        for iu in range(segs_u + 1):
            u = iu / segs_u
            ang = u * math.pi * 2.0
            wobble = 1.0 + 0.08 * math.sin(ang * 5.0) * vr
            px = cx + math.cos(ang) * radius_x * r_frac * wobble
            py = cy + math.sin(ang) * radius_y * r_frac * wobble
            row.append((bm.verts.new((px, py, cz + (1.0 - vr) * 0.14)), u, vr))
        rings.append(row)

    for ir in range(segs_r):
        for iu in range(segs_u):
            v00, u00, w00 = rings[ir][iu]
            v10, u10, w10 = rings[ir][iu + 1]
            v11, u11, w11 = rings[ir + 1][iu + 1]
            v01, u01, w01 = rings[ir + 1][iu]
            f = bm.faces.new([v00, v10, v11, v01])
            for loop, uv in zip(f.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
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


def add_ramp_wedge(bm, start_center, width, run_len, total_rise, direction="+Y", lead_in=0.35, flush=False):
    """
    Build a smooth invisible wedge ramp covering a staircase from ground (with lead_in)
    to top landing so Godot CharacterBody3D glides effortlessly without snagging on steps.
    flush=True snaps the wedge strictly to the stair footprint and both floor planes
    (no lead-in, no top overshoot, no lift) so stair meshes and RampCol stay aligned.
    """
    sx, sy, sz = start_center
    hw = width * 0.5
    # Slight upward lift above step noses (+0.04m) so capsule contacts smooth slope, not step riser
    z0 = sz - 0.05
    if flush:
        # Ride flush over every step nose with a short lead-in so capsule glides up with ZERO jumping
        lead_in = min(0.28, run_len * 0.25)
        start_top_z = sz + 0.01
        z1 = sz + total_rise + 0.02
        end_overshoot = -lead_in
    else:
        z1 = sz + total_rise + 0.04
        start_top_z = sz + 0.02
        end_overshoot = 0.15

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

    p_start = Vector((sx, sy, start_top_z - 0.16)) - d * lead_in
    p_end_bot = Vector((sx, sy, z1 - 0.16)) + d * (run_len + end_overshoot)
    p_end_top = Vector((sx, sy, z1)) + d * (run_len + end_overshoot)
    p_start_top = Vector((sx, sy, start_top_z)) - d * lead_in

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




def add_connected_railing(bm, p0, p1, rail_h=0.88, num_posts=4, r=0.055):
    v0 = Vector(p0)
    v1 = Vector(p1)
    top0 = v0 + Vector((0.0, 0.0, rail_h))
    top1 = v1 + Vector((0.0, 0.0, rail_h))
    mid0 = v0 + Vector((0.0, 0.0, rail_h * 0.50))
    mid1 = v1 + Vector((0.0, 0.0, rail_h * 0.50))
    add_cylinder(bm, top0, top1, r, r, 8)
    add_cylinder(bm, mid0, mid1, r * 0.72, r * 0.72, 8)
    steps = max(2, num_posts)
    for i in range(steps):
        t = i / float(steps - 1)
        b = v0.lerp(v1, t)
        add_cylinder(bm, b - Vector((0.0, 0.0, 0.04)), b + Vector((0.0, 0.0, rail_h + 0.03)), r * 0.88, r * 0.88, 8)

def add_stairs(bm, start_center, width, run_len, total_rise, num_steps, direction="+Y", bm_ramp=None, ramp_flush=False, open_riser=False):
    step_d = run_len / num_steps
    step_h = total_rise / num_steps
    sx, sy, sz = start_center
    for i in range(num_steps):
        top_z = sz + (i + 1) * step_h
        h = min((i + 1) * step_h, step_h + 0.16) if open_riser else (i + 1) * step_h
        cz = (top_z - h * 0.5) if open_riser else (sz + h * 0.5)
        ext = 0.0 if (ramp_flush and i == num_steps - 1) else 0.03
        if direction == "+Y":
            cx, cy, size = sx, sy + (i + 0.5) * step_d, (width, step_d + ext, h)
        elif direction == "-Y":
            cx, cy, size = sx, sy - (i + 0.5) * step_d, (width, step_d + ext, h)
        elif direction == "+X":
            cx, cy, size = sx + (i + 0.5) * step_d, sy, (step_d + ext, width, h)
        else:
            cx, cy, size = sx - (i + 0.5) * step_d, sy, (step_d + ext, width, h)
        add_box(bm, (cx, cy, cz), size)
    if bm_ramp is not None:
        if ramp_flush:
            add_ramp_wedge(bm_ramp, start_center, width, run_len, total_rise, direction=direction, flush=True)
        else:
            add_ramp_wedge(bm_ramp, start_center, width + 0.16, run_len, total_rise, direction=direction)


def add_curved_roof_shell(
    bm, center_xy, z_eaves, width_x, depth_y, ridge_height, ridge_len_x,
    thickness=0.16, nx=16, ny=10, corner_lift=0.55, eave_sag=0.35,
    cutout_rect=None, bm_underside=None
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
    under_g = [] if bm_underside is not None else None
    coords_g = []
    for i in range(nx + 1):
        u = -1.0 + 2.0 * (i / nx)
        tr, br, ur, cr = [], [], [], []
        for j in range(ny + 1):
            v = -1.0 + 2.0 * (j / ny)
            px, py, pz = eval_z(u, v)
            tr.append(bm.verts.new((px, py, pz + thickness * 0.5)))
            br.append(bm.verts.new((px, py, pz - thickness * 0.5)))
            if under_g is not None:
                ur.append(bm_underside.verts.new((px, py, pz - thickness * 0.5 - 0.025)))
            cr.append((px, py))
        top_g.append(tr)
        bot_g.append(br)
        if under_g is not None:
            under_g.append(ur)
        coords_g.append(cr)

    for i in range(nx):
        for j in range(ny):
            if cutout_rect is not None:
                qx = 0.25 * (coords_g[i][j][0] + coords_g[i + 1][j][0] + coords_g[i + 1][j + 1][0] + coords_g[i][j + 1][0])
                qy = 0.25 * (coords_g[i][j][1] + coords_g[i + 1][j][1] + coords_g[i + 1][j + 1][1] + coords_g[i][j + 1][1])
                if cutout_rect[0] < qx < cutout_rect[1] and cutout_rect[2] < qy < cutout_rect[3]:
                    continue
            bm.faces.new([top_g[i][j], top_g[i + 1][j], top_g[i + 1][j + 1], top_g[i][j + 1]])
            bm.faces.new([bot_g[i][j], bot_g[i][j + 1], bot_g[i + 1][j + 1], bot_g[i + 1][j]])
            if under_g is not None:
                bm_underside.faces.new([under_g[i][j], under_g[i][j + 1], under_g[i + 1][j + 1], under_g[i + 1][j]])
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
    facing="-Y", style="shoji", add_jambs=True, open_ratio=0.0
):
    """
    Build real 3D physical double Japanese door leaves (sliding shoji lattice or
    hinged paneled wood) + optional carved jambs, lintel, sill, and brass pulls.
    facing: '-Y', '+Y', '-X', '+X' in parent's local coordinates.
    open_ratio: 0.0 (closed) .. 1.0 (wide open, leaves slid/swung clear of doorway).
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
        add_box(bm_frame, xf(0.0, 0.0, 0.015), (width, 0.22, 0.03), eul)

    for idx, side in enumerate((-1.0, 1.0)):
        if style == "wood" and open_ratio > 0.01:
            # Swing hinged wood doors inward (+Y in local frame) around outer jamb pivots
            hinge_x = side * (hw - post_w * 0.45)
            swing_rad = -side * math.radians(85.0 * min(1.0, open_ratio))
            eul_leaf = (0.0, 0.0, math.radians(rot_deg) + swing_rad)
            rot_leaf = Matrix.Rotation(math.radians(rot_deg) + swing_rad, 4, "Z")

            def xfl(lx, ly, lz):
                v = Matrix.Rotation(math.radians(rot_deg), 4, "Z") @ Vector((hinge_x, 0.0, 0.0))
                v2 = rot_leaf @ Vector((lx - hinge_x, ly, lz))
                return (cx + v.x + v2.x, cy + v.y + v2.y, cz + v.z + v2.z)

            lx_c = side * (leaf_w * 0.5)
            lx_off = -side * (leaf_w * 0.5)
            add_box(bm_panel, xfl(hinge_x + lx_off, 0.0, height * 0.5), (leaf_w - 0.02, 0.05, height - 0.08), eul_leaf)
            for sx in (-leaf_w * 0.46, leaf_w * 0.46):
                add_box(bm_frame, xfl(hinge_x + lx_off + sx, 0.0, height * 0.5), (0.075, 0.075, height - 0.04), eul_leaf)
            add_box(bm_frame, xfl(hinge_x + lx_off, 0.0, height - 0.06), (leaf_w, 0.075, 0.08), eul_leaf)
            add_box(bm_frame, xfl(hinge_x + lx_off, 0.0, 0.30), (leaf_w - 0.02, 0.08, 0.54), eul_leaf)
            add_box(bm_frame, xfl(hinge_x + lx_off, 0.0, height * 0.52), (leaf_w - 0.06, 0.085, 0.11), eul_leaf)
            inner_x = hinge_x + lx_off - side * (leaf_w * 0.34)
            add_box(bm_gold, xfl(inner_x, 0.0, 1.05), (0.08, 0.11, 0.18), eul_leaf)
            continue

        slide = side * (leaf_w * open_ratio) if style == "shoji" else 0.0
        lx_c = side * (leaf_w * 0.5) + slide
        ly_off = 0.03 if (style == "shoji" and idx == 0) else (-0.03 if style == "shoji" else 0.0)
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
    add_box(bm_wood, (0.0, sy, sz + 0.76), (10.6, 8.2, 0.18))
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

    # Crimson Colonnade + Open Shoji Lattice Side/Back Windows + Real Walk-In Front Doorway (2.6m wide!)
    wh = 3.65
    for px in (-3.9, -1.35, 1.35, 3.9):
        for py in (sy - 2.95, sy + 2.95):
            add_cylinder(bm_stone, (px, py, ez), (px, py, ez + 0.22), 0.25, 0.22, segments=8)
            add_cylinder(bm_red, (px, py, ez + 0.22), (px, py, ez + wh), 0.20, 0.17, segments=10)
    # Interior ceiling slab (floor uses shared veranda wood deck cleanly with zero coplanar overlap)
    add_box(bm_wood, (0.0, sy, ez + wh - 0.06), (7.7, 5.8, 0.12))
    for side in (-1.0, 1.0):
        # Front wall flanking doorway, with openable window cutout (X[1.95..3.30], Z[ez+0.82..ez+2.28])
        add_box(bm_plaster, (side * 1.65, sy - 2.92, ez + wh * 0.5), (0.60, 0.20, wh - 0.15))
        add_box(bm_plaster, (side * 3.55, sy - 2.92, ez + wh * 0.5), (0.60, 0.20, wh - 0.15))
        add_box(bm_plaster, (side * 2.62, sy - 2.92, ez + 0.41), (1.35, 0.20, 0.82))
        add_box(bm_plaster, (side * 2.62, sy - 2.92, ez + 2.96), (1.35, 0.20, 1.38))
        # Side walls with openable window cutouts (Y[sy-1.70..sy+1.70], Z[ez+0.88..ez+2.42])
        add_box(bm_plaster, (side * 3.88, sy - 2.30, ez + wh * 0.5), (0.20, 1.20, wh - 0.15))
        add_box(bm_plaster, (side * 3.88, sy + 2.30, ez + wh * 0.5), (0.20, 1.20, wh - 0.15))
        add_box(bm_plaster, (side * 3.88, sy, ez + 0.44), (0.20, 3.40, 0.88))
        add_box(bm_plaster, (side * 3.88, sy, ez + 3.04), (0.20, 3.40, 1.22))
        # Back wall with openable central vista window cutout
        add_box(bm_plaster, (side * 2.75, sy + 2.92, ez + wh * 0.5), (2.25, 0.20, wh - 0.15))
    add_box(bm_plaster, (0.0, sy + 2.92, ez + 0.44), (3.25, 0.20, 0.88))
    add_box(bm_plaster, (0.0, sy + 2.92, ez + 3.04), (3.25, 0.20, 1.22))
    # Transom header above open doorway + physical double doors (NO dark backing slab!)
    add_box(bm_plaster, (0.0, sy - 2.92, ez + wh - 0.45), (2.70, 0.20, 0.90))
    add_box(bm_red, (0.0, sy - 2.95, ez + wh - 0.26), (8.2, 0.28, 0.50))
    bm_pdoor_f = bmesh.new()
    bm_pdoor_p = bmesh.new()
    bm_pdoor_g = bmesh.new()
    add_physical_door_assembly(bm_pdoor_f, bm_pdoor_p, bm_pdoor_g, (0.0, sy - 2.92, ez), 2.55, 2.75, facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92)
    finish_bmesh(bm_pdoor_f, "PortalDoor_Cliff_Shrine_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_pdoor_p, "PortalDoor_Cliff_Shrine_Panel", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_pdoor_g, "PortalDoor_Cliff_Shrine_Gold", col, parent=root, mat=mats["gold"])
    interior_root = make_empty("Interior_Cliff_Shrine", col, location=(0, 0, 0))
    interior_root.parent = root
    from zone01_interiors_lib import build_live_interior_cliff_shrine
    build_live_interior_cliff_shrine(col, mats, interior_root, sy=sy, ez=ez)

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
        stamp_downloaded_rock_into_bmesh(bm_stone, "boulder_lod", (rx, ry, cz - 0.04), rs, rot_z_deg=rx * 18.0)
    for kx, ky in [(-5.4, -5.8), (-8.2, -7.2), (-4.6, -7.6)]:
        add_box(bm_red, (kx, ky, cz + 0.12), (0.38, 0.14, 0.05), (0, 0, kx * 0.4))
    for lx, ly in [(-5.0, -4.5), (-8.6, -5.0), (-7.8, -8.0), (-4.2, -6.4)]:
        add_cylinder(bm_gold, (lx, ly, cz + 0.10), (lx, ly, cz + 0.13), 0.36, 0.36, 8)

    # --- Main 2-Story Sect Leader Mansion Hall (centered at X=1.5, Y=+6.5) ---
    mx, my, mz = 1.5, 6.5, cz
    # Stone plinth split cleanly around West Dojo connecting gallery (X[-7.7..-6.7], Y[6.7..9.7])
    add_box(bm_stone, (2.0, my, mz + 0.50), (17.4, 13.6, 1.00))
    add_box(bm_stone, (-7.2, 3.2, mz + 0.50), (1.0, 7.0, 1.00))
    add_box(bm_stone, (-7.2, 11.5, mz + 0.50), (1.0, 3.6, 1.00))
    add_stairs(bm_stone, (mx, my - 8.9, mz), 5.0, 2.2, 1.10, 5, direction="+Y", bm_ramp=bm_ramp, ramp_flush=True)
    for side in (-1.0, 1.0):
        add_stone_lantern(bm_stone, bm_glow, (mx + side * 3.1, my - 8.5, mz), scale=0.95)

    # Ground Story (16.6m x 11.8m, height 4.2m) with Open Walk-In Council Door, 2F Stairwell & Connected Dojo Gallery!
    gz = mz + 1.10
    # 1F ceiling slab (Z=7.20) solid across hall, split ONLY around Royal Lift shaft X[5.55..7.65], Y[2.30..4.20]
    add_box(bm_wood, (-0.575, my, gz + 4.10), (12.25, 11.6, 0.14))
    add_box(bm_wood, (6.60, 1.50, gz + 4.10), (2.10, 1.60, 0.14))
    add_box(bm_wood, (6.60, 8.25, gz + 4.10), (2.10, 8.10, 0.14))
    add_box(bm_wood, (8.675, my, gz + 4.10), (2.05, 11.6, 0.14))
    # Front wall split left/right leaving 2.8m doorway open at (mx, my - 5.8) + openable window cutouts
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (mx + side * 2.15, my - 5.8, gz + 2.1), (1.50, 0.22, 4.2))
        add_box(bm_plaster, (mx + side * 7.45, my - 5.8, gz + 2.1), (1.50, 0.22, 4.2))
        add_box(bm_plaster, (mx + side * 4.8, my - 5.8, gz + 0.38), (3.8, 0.22, 0.76))
        add_box(bm_plaster, (mx + side * 4.8, my - 5.8, gz + 3.52), (3.8, 0.22, 1.36))
    add_box(bm_plaster, (mx, my - 5.8, gz + 3.55), (2.78, 0.22, 1.3))

    # Back (+Y), West (-X) with Dojo passage opening at Y[6.8..9.6], and East (+X) with openable windows
    add_box(bm_plaster, (mx, my + 5.8, gz + 2.1), (16.4, 0.22, 4.2))
    # West wall (mx - 8.2 = -6.7) leaving opening at Y in [6.8, 9.6]
    add_box(bm_plaster, (mx - 8.2, 3.75, gz + 2.1), (0.22, 6.1, 4.2))
    add_box(bm_plaster, (mx - 8.2, 10.95, gz + 2.1), (0.22, 2.7, 4.2))
    add_box(bm_plaster, (mx - 8.2, 8.2, gz + 3.55), (0.22, 2.8, 1.3))
    # East wall (mx + 8.2 = 9.7) with two openable window bays
    add_box(bm_plaster, (mx + 8.2, my, gz + 2.1), (0.22, 2.8, 4.2))
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (mx + 8.2, my + side * 5.3, gz + 2.1), (0.22, 1.0, 4.2))
        add_box(bm_plaster, (mx + 8.2, my + side * 3.1, gz + 0.40), (0.22, 3.4, 0.80))
        add_box(bm_plaster, (mx + 8.2, my + side * 3.1, gz + 3.50), (0.22, 3.4, 1.40))

    # Timber framing posts cleanly outside front window cutouts and doorway
    for px in (-8.2, -6.70, -2.90, -1.40, 1.40, 2.90, 6.70, 8.2):
        add_box(bm_dark, (mx + px, my - 5.8, gz + 2.1), (0.26, 0.28, 4.2))
    for px in (-8.2, -4.1, -1.4, 1.4, 4.1, 8.2):
        add_box(bm_dark, (mx + px, my + 5.8, gz + 2.1), (0.26, 0.28, 4.2))
    # Ground veranda wood deck flush at Z = gz (top=3.10), carved around Dojo connecting gallery Y[6.7..9.7]
    add_box(bm_wood, (2.0, my, gz - 0.05), (17.4, 13.6, 0.10))
    add_box(bm_wood, (-7.2, 3.2, gz - 0.05), (1.0, 7.0, 0.10))
    add_box(bm_wood, (-7.2, 11.5, gz - 0.05), (1.0, 3.6, 0.10))
    for side in (-1.0, 1.0):
        add_box(bm_red, (mx + side * 5.8, my - 6.72, gz + 0.76), (6.4, 0.14, 0.11))
        add_box(bm_red, (mx + side * 5.8, my - 6.72, gz + 0.40), (6.4, 0.10, 0.08))
        for bx in (2.65, 4.05, 5.45, 6.85, 8.15, 9.05):
            add_box(bm_red, (mx + side * bx, my - 6.72, gz + 0.40), (0.13, 0.13, 0.76))
        # Front Kara-hafu porch columns flanking grand entrance stairs (ref 07)
        add_box(bm_stone, (mx + side * 2.25, my - 6.72, gz + 0.12), (0.38, 0.38, 0.24))
        add_box(bm_red, (mx + side * 2.25, my - 6.72, gz + 1.92), (0.26, 0.26, 3.40))
    # East side veranda railing (continuous)
    add_box(bm_red, (mx + 9.10, my - 0.4, gz + 0.76), (0.14, 12.6, 0.11))
    add_box(bm_red, (mx + 9.10, my - 0.4, gz + 0.40), (0.10, 12.6, 0.08))
    for by in (-5.0, -3.2, -1.4, 0.4, 2.2, 4.0, 5.8):
        add_box(bm_red, (mx + 9.10, my + by, gz + 0.40), (0.13, 0.13, 0.76))
    # West side veranda railing split cleanly around Dojo passage Y[6.55..9.85] (ZERO blocking bars!)
    add_box(bm_red, (-7.60, 3.175, gz + 0.76), (0.14, 6.75, 0.11))
    add_box(bm_red, (-7.60, 3.175, gz + 0.40), (0.10, 6.75, 0.08))
    for y_post in (1.5, 3.3, 5.1, 6.50):
        add_box(bm_red, (-7.60, y_post, gz + 0.40), (0.13, 0.13, 0.76))
    add_box(bm_red, (-7.60, 11.125, gz + 0.76), (0.14, 2.55, 0.11))
    add_box(bm_red, (-7.60, 11.125, gz + 0.40), (0.10, 2.55, 0.08))
    for y_post in (9.90, 11.1, 12.3):
        add_box(bm_red, (-7.60, y_post, gz + 0.40), (0.13, 0.13, 0.76))
    # East veranda step + RampCol
    add_stairs(bm_wood, (mx + 10.1, my, mz), 3.0, 1.1, 1.10, 4, direction="-X", bm_ramp=bm_ramp, ramp_flush=True)

    for side in (-1.0, 1.0):
        add_cylinder(bm_glow, (mx + side * 1.95, my - 6.55, gz + 2.65), (mx + side * 1.95, my - 6.55, gz + 3.25), 0.22, 0.22, 8)

    # Lower Tier Curved Roof (21.8m x 16.0m, cutout inside upper story [-5.0..+8.0] x [2.3..10.7]) + Front Kara-hafu + Shimenawa
    r1z = gz + 4.15
    add_curved_roof_shell(
        bm_roof, (mx, my), r1z + 0.22, 21.8, 16.0, 2.9, 13.0, 0.18, 16, 10, 0.82, 0.18,
        cutout_rect=(-7.1, 9.8, 0.5, 12.5),
    )
    # Seal 1.65m transition skirt between 1F ceiling (gz+4.10) and 2F floor (u2z=8.90)
    for sx_s in (-5.10, 8.10):
        add_box(bm_plaster, (sx_s, my, gz + 4.98), (0.22, 8.80, 1.85))
    for sy_s in (2.20, 10.80):
        add_box(bm_plaster, (1.50, sy_s, gz + 4.98), (13.40, 0.22, 1.85))
    add_curved_roof_shell(bm_roof, (mx, my - 7.75), gz + 3.6, 6.4, 3.1, 1.95, 0.3, 0.14, 10, 6, 0.40, 0.22)
    add_box(bm_gold, (mx, my - 8.7, gz + 4.45), (2.3, 0.16, 0.50))
    add_shimenawa_rope(bm_rope, bm_shide, (mx - 1.95, my - 6.65, gz + 3.22), (mx + 1.95, my - 6.65, gz + 3.22), sag=0.22, max_r=0.14)

    # --- Indoor staircase removed: 1F <-> 2F served by Royal Palace Lift (X[5.55..7.65], Y[2.30..4.20]) ---
    u2z = r1z + 1.65  # 8.90

    # --- Hollow Walkable Upper Story (2F at u2z=8.90, X[-5.1..+8.1], Y[2.2..10.8], H=3.30) ---
    # 2F floor slabs flush at Z = u2z (8.90), solid everywhere except Royal Lift shaft X[5.55..7.65], Y[2.30..4.20]
    add_box(bm_wood, (0.225, my, u2z - 0.07), (10.65, 8.6, 0.14))
    add_box(bm_wood, (6.60, 7.50, u2z - 0.07), (2.10, 6.60, 0.14))
    add_box(bm_wood, (7.875, my, u2z - 0.07), (0.45, 8.6, 0.14))
    # 2F balcony decks flush at u2z
    add_box(bm_wood, (mx, my - 4.65, u2z - 0.07), (14.4, 0.80, 0.14))
    add_box(bm_wood, (mx - 6.90, my - 0.35, u2z - 0.07), (0.60, 9.3, 0.14))
    add_box(bm_wood, (mx + 6.90, my - 0.35, u2z - 0.07), (0.60, 9.3, 0.14))

    # Hollow 2F Perimeter Walls (reach cleanly to ceiling u2z+3.60; zero sky gaps!)
    uh2 = 3.55
    add_box(bm_wood, (mx, my, u2z + 3.50), (13.3, 8.7, 0.14))  # Solid 2F wood ceiling slab below curved roof
    add_box(bm_plaster, (mx, my + 4.30, u2z + uh2 * 0.5), (13.2, 0.20, uh2))
    for sx in (mx - 6.60, mx + 6.60):
        add_box(bm_plaster, (sx, my - 2.90, u2z + uh2 * 0.5), (0.20, 2.8, uh2))
        add_box(bm_plaster, (sx, my + 2.90, u2z + uh2 * 0.5), (0.20, 2.8, uh2))
        add_box(bm_plaster, (sx, my, u2z + 0.45), (0.20, 3.0, 0.90))
        add_box(bm_plaster, (sx, my, u2z + 2.925), (0.20, 3.0, 1.25))
        add_box(bm_shoji, (sx, my - 1.25, u2z + 1.55), (0.06, 0.65, 1.50))
        add_box(bm_shoji, (sx, my + 1.25, u2z + 1.55), (0.06, 0.65, 1.50))
    # 2F Front wall (Y = my - 4.30 = 2.20): center wide-open balcony doorway X[0.1..2.9] + flanking open shoji windows
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (mx + side * 2.05, my - 4.30, u2z + uh2 * 0.5), (1.30, 0.20, uh2))
        add_box(bm_plaster, (mx + side * 6.00, my - 4.30, u2z + uh2 * 0.5), (1.20, 0.20, uh2))
        add_box(bm_plaster, (mx + side * 4.05, my - 4.30, u2z + 0.42), (2.70, 0.20, 0.84))
        add_box(bm_plaster, (mx + side * 4.05, my - 4.30, u2z + 2.945), (2.70, 0.20, 1.21))
        add_box(bm_shoji, (mx + side * 4.05, my - 4.32, u2z + 1.60), (2.70, 0.08, 1.60))
    add_box(bm_plaster, (mx, my - 4.30, u2z + 2.975), (2.80, 0.20, 1.15))
    # Wide-open sliding shoji leaves flanking the 2F balcony doorway
    add_physical_door_assembly(bm_dark, bm_shoji, bm_gold, (mx, my - 4.30, u2z), 2.70, 2.35, facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92)

    # Full crimson upper balcony front + side railings with crisp balusters (ref 07)
    add_box(bm_red, (mx, my - 4.95, u2z + 0.78), (14.4, 0.14, 0.11))
    add_box(bm_red, (mx, my - 4.95, u2z + 0.42), (14.4, 0.10, 0.08))
    for bx in (-7.10, -5.68, -4.26, -2.84, -1.42, 0.0, 1.42, 2.84, 4.26, 5.68, 7.10):
        add_box(bm_red, (mx + bx, my - 4.95, u2z + 0.44), (0.13, 0.13, 0.72))
    for side in (-1.0, 1.0):
        add_box(bm_red, (mx + side * 7.12, my - 0.35, u2z + 0.78), (0.14, 9.2, 0.11))
        add_box(bm_red, (mx + side * 7.12, my - 0.35, u2z + 0.42), (0.10, 9.2, 0.08))
        for by in (-3.6, -2.1, -0.6, 0.9, 2.4, 3.9):
            add_box(bm_red, (mx + side * 7.12, my + by, u2z + 0.44), (0.13, 0.13, 0.72))
    for px in (-6.6, -2.7, -1.4, 1.4, 2.7, 6.6):
        add_box(bm_dark, (mx + px, my - 4.3, u2z + 1.65), (0.24, 0.24, 3.3))

    r2z = u2z + 3.45
    add_curved_roof_shell(
        bm_roof, (mx, my), r2z, 17.8, 12.4, 4.3, 10.6, 0.18, 16, 10, 0.90, 0.50,
        bm_underside=bm_wood,
    )
    # Exposed dark cedar ceiling beams & rafters inside 2F
    for bx in (-4.2, -1.4, 1.4, 4.2):
        add_box(bm_dark, (mx + bx, my, u2z + 3.25), (0.20, 8.6, 0.24))
    for by in (-2.4, 0.0, 2.4):
        add_box(bm_dark, (mx, my + by, u2z + 3.10), (13.2, 0.20, 0.26))
    ridge_top = r2z + 4.3 + 0.22
    add_box(bm_roof, (mx, my, ridge_top), (11.0, 0.50, 0.42))
    for side in (-1.0, 1.0):
        add_box(bm_gold, (mx + side * 5.3, my, ridge_top + 0.58), (0.48, 0.36, 1.32), (0, side * 0.26, 0))

    # --- Connected West Wing (Barracks / Dojo Hall + Open Covered Connecting Gallery, seamless walk-in!) ---
    dx, dy = -11.5, 9.0
    dz = cz + 0.60
    add_box(bm_stone, (dx, dy, cz + 0.26), (8.6, 13.0, 0.52))
    add_box(bm_wood, (dx, dy, dz - 0.04), (7.7, 11.8, 0.08))
    add_box(bm_wood, (dx, dy, cz + 4.45), (7.7, 11.8, 0.12))
    # Hollow covered connecting gallery linking West wing (dx+3.9=-7.6) to Main Hall (mx-8.2=-6.7)
    add_box(bm_stone, (-7.15, 8.2, cz + 0.26), (1.4, 3.4, 0.52))
    add_box(bm_wood, (-7.15, 8.2, dz - 0.04), (1.4, 3.2, 0.08))
    add_stairs(bm_wood, (-7.6, 8.2, dz), 2.4, 0.9, gz - dz, 2, direction="+X", bm_ramp=bm_ramp, ramp_flush=True)
    for gy in (6.7, 9.7):
        add_box(bm_plaster, (-7.15, gy, cz + 2.45), (1.4, 0.22, 4.3))
    add_box(bm_plaster, (-7.15, 8.2, cz + 4.05), (1.4, 3.2, 0.70))
    add_box(bm_roof, (-7.18, 8.2, cz + 4.55), (0.92, 4.4, 0.28))
    # Perimeter walls with open passage to Council Hall (Y[6.8..9.6]) + openable west window bays
    # West wall (dx - 3.9) with 2 openable window cutouts at dy +- 2.4
    add_box(bm_plaster, (dx - 3.9, dy - 4.9, cz + 2.55), (0.22, 2.2, 3.90))
    add_box(bm_plaster, (dx - 3.9, dy, cz + 2.55), (0.22, 2.0, 3.90))
    add_box(bm_plaster, (dx - 3.9, dy + 4.9, cz + 2.55), (0.22, 2.2, 3.90))
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (dx - 3.9, dy + side * 2.4, cz + 0.96), (0.22, 2.8, 0.72))
        add_box(bm_plaster, (dx - 3.9, dy + side * 2.4, cz + 3.77), (0.22, 2.8, 1.46))
    add_box(bm_plaster, (dx, dy + 6.0, cz + 2.55), (7.8, 0.22, 3.90))
    add_box(bm_plaster, (dx, dy - 6.0, cz + 2.55), (7.8, 0.22, 3.90))
    # Dojo East wall (X = -7.6) leaving unobstructed passage at Y in [6.8, 9.6] (2.60m clear headroom!)
    add_box(bm_plaster, (dx + 3.9, 4.9, cz + 2.55), (0.22, 3.8, 3.90))
    add_box(bm_plaster, (dx + 3.9, 12.3, cz + 2.55), (0.22, 5.4, 3.90))
    add_box(bm_plaster, (dx + 3.9, 8.2, cz + 4.05), (0.22, 2.8, 0.70))
    for py in (-5.8, -2.25, 0.65, 5.8):
        add_box(bm_dark, (dx + 3.9, dy + py, cz + 2.55), (0.24, 0.24, 3.90))
    add_curved_roof_shell(bm_roof, (dx - 0.45, dy), cz + 4.50, 9.2, 14.6, 2.9, 1.0, 0.16, 12, 10, 0.56, 0.30)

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
    finish_bmesh(bm_ramp, "Mansion_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)

    # ONLY ONE main exterior front entrance door on the 3-in-1 Mansion Complex (Sect_Council_Hall)
    bm_df, bm_dp, bm_dg = bmesh.new(), bmesh.new(), bmesh.new()
    add_physical_door_assembly(bm_df, bm_dp, bm_dg, (mx, my - 5.8, gz), 2.65, 2.85, facing="-Y", style="wood", add_jambs=True, open_ratio=0.92)
    finish_bmesh(bm_df, "PortalDoor_Sect_Council_Hall_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_dp, "PortalDoor_Sect_Council_Hall_Panel", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dg, "PortalDoor_Sect_Council_Hall_Gold", col, parent=root, mat=mats["gold"])
    interior_root = make_empty("Interior_Sect_Council_Hall", col, location=(0, 0, 0))
    interior_root.parent = root
    from zone01_interiors_lib import build_live_interior_mansion_and_dojo
    build_live_interior_mansion_and_dojo(col, mats, interior_root, mx=mx, my=my, gz=gz, dx=dx, dy=dy, dz=dz, u2z=u2z)
    return root


def build_village_house(
    col, mats, name="Village_House", location=(0, 0, 0), rot_z_deg=0.0,
    scale=1.0, variant=0, has_door_alcove=False, portal_door_key=None, interior_id=None
):
    """
    Rich Japanese Harbour Town House matching ref 01 & 14 + interior refs:
    EVERY house is open & enterable with wide-open sliding shoji doorway,
    zero blocking bars, 1F cozy room with exposed cedar rafters (variant 2)
    or connected 1F + walkable stairs + 2F bedroom (variants 0/1).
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
    bm_ramp = bmesh.new()

    door_key = portal_door_key if portal_door_key else name
    int_key = interior_id if interior_id else (
        "Hero_Home" if door_key == "Hero_Home_Interior" else door_key
    )

    # Stone foundation plinth (top at 0.45m, cleanly below gz=0.50m wood floor) + front stone stairs
    add_box(bm_stone, (0, 0, 0.05), (8.2, 7.2, 0.80))
    add_stairs(bm_stone, (-1.2, -4.35, 0.0), 2.5, 1.25, 0.50, 4, direction="+Y", bm_ramp=bm_ramp)

    gz, gh = 0.50, VILLAGE_HOUSE_1F_HEIGHT
    uz = gz + gh  # 3.65

    # Ground wood floor flush at Z = gz (0.50)
    add_box(bm_wood, (0.0, 0.0, gz - 0.04), (7.3, 6.2, 0.08))

    # Front wall (-3.10): doorway [-2.25..-0.15] & compact front window [1.10..2.50] (1.40 x 1.05m)
    add_box(bm_wood, (-2.95, -3.10, gz + 0.40), (1.40, 0.22, 0.80))
    add_box(bm_plaster, (-2.95, -3.10, gz + 0.80 + (gh - 0.80) * 0.5), (1.40, 0.22, gh - 0.80))
    add_box(bm_plaster, (-1.20, -3.10, gz + 2.825), (2.10, 0.22, 0.65))
    add_box(bm_wood, (0.475, -3.10, gz + 0.40), (1.25, 0.22, 0.80))
    add_box(bm_plaster, (0.475, -3.10, gz + 0.80 + (gh - 0.80) * 0.5), (1.25, 0.22, gh - 0.80))
    add_box(bm_wood, (1.80, -3.10, gz + 0.475), (1.40, 0.22, 0.95))
    add_box(bm_plaster, (1.80, -3.10, gz + 2.575), (1.40, 0.22, 1.15))
    add_box(bm_wood, (3.075, -3.10, gz + 0.40), (1.15, 0.22, 0.80))
    add_box(bm_plaster, (3.075, -3.10, gz + 0.80 + (gh - 0.80) * 0.5), (1.15, 0.22, gh - 0.80))
    # Back wall (+3.10): compact rear window [-2.50..-1.10] (1.40 x 1.05m) & solid wall [-1.10..+3.65]
    add_box(bm_wood, (-3.075, 3.10, gz + 0.40), (1.15, 0.22, 0.80))
    add_box(bm_plaster, (-3.075, 3.10, gz + 0.80 + (gh - 0.80) * 0.5), (1.15, 0.22, gh - 0.80))
    add_box(bm_wood, (-1.80, 3.10, gz + 0.475), (1.40, 0.22, 0.95))
    add_box(bm_plaster, (-1.80, 3.10, gz + 2.575), (1.40, 0.22, 1.15))
    add_box(bm_wood, (1.275, 3.10, gz + 0.40), (4.75, 0.22, 0.80))
    add_box(bm_plaster, (1.275, 3.10, gz + 0.80 + (gh - 0.80) * 0.5), (4.75, 0.22, gh - 0.80))
    # West wall (-3.65): compact side window [-0.85..+0.85] (1.70 x 1.05m)
    add_box(bm_wood, (-3.65, -1.975, gz + 0.40), (0.22, 2.25, 0.80))
    add_box(bm_plaster, (-3.65, -1.975, gz + 0.80 + (gh - 0.80) * 0.5), (0.22, 2.25, gh - 0.80))
    add_box(bm_wood, (-3.65, 1.975, gz + 0.40), (0.22, 2.25, 0.80))
    add_box(bm_plaster, (-3.65, 1.975, gz + 0.80 + (gh - 0.80) * 0.5), (0.22, 2.25, gh - 0.80))
    add_box(bm_wood, (-3.65, 0.0, gz + 0.475), (0.22, 1.70, 0.95))
    add_box(bm_plaster, (-3.65, 0.0, gz + 2.575), (0.22, 1.70, 1.15))
    # East wall (+3.65): 100% SOLID wall behind staircase (no blocked window!)
    add_box(bm_wood, (3.65, 0.0, gz + 0.40), (0.22, 6.20, 0.80))
    add_box(bm_plaster, (3.65, 0.0, gz + 0.80 + (gh - 0.80) * 0.5), (0.22, 6.20, gh - 0.80))

    # Wide-open sliding shoji doorway (leaves slid 92% open to sides in Blender; Godot replaces with DoorPortal)
    bm_pf, bm_pp, bm_pg = bmesh.new(), bmesh.new(), bmesh.new()
    add_physical_door_assembly(
        bm_pf, bm_pp, bm_pg, (-1.2, -3.10, gz), 2.10, 2.50,
        facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92
    )
    for bm in (bm_pf, bm_pp, bm_pg):
        scale_bmesh_plan(bm)
    finish_bmesh(bm_pf, f"PortalDoor_{door_key}_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_pp, f"PortalDoor_{door_key}_Panel", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_pg, f"PortalDoor_{door_key}_Gold", col, parent=root, mat=mats["gold"])

    # Timber framing posts & sill/lintel beams (kept clear of doorway [-2.25..-0.15] & openable windows!)
    for px in (-3.65, -2.34, -0.06, 0.76, 2.84, 3.65):
        add_box(bm_dark, (px, -3.12, gz + gh * 0.5), (0.18, 0.24, gh))
    for px in (-3.65, -2.84, -0.76, 1.40, 3.65):
        add_box(bm_dark, (px, 3.12, gz + gh * 0.5), (0.18, 0.24, gh))
    for py in (-3.12, 3.12):
        add_box(bm_dark, (0, py, gz + gh - 0.15), (7.5, 0.24, 0.18))
    # Front horizontal mid-rail ONLY on solid wall segments (never blocking doorway or front window)
    for rx, rw in [(-2.95, 1.38), (0.35, 0.80), (3.20, 0.90)]:
        add_box(bm_dark, (rx, -3.12, gz + 0.82), (rw, 0.24, 0.10))
    # Rear horizontal mid-rail ONLY on solid wall segments (never crossing rear window [-2.75..-0.85])
    for rx, rw in [(-3.20, 0.88), (1.40, 4.48)]:
        add_box(bm_dark, (rx, 3.12, gz + 0.82), (rw, 0.24, 0.10))
    for px in (-3.65, 3.65):
        add_box(bm_dark, (px, 0, gz + gh - 0.15), (0.24, 6.4, 0.18))
        if px > 0:
            add_box(bm_dark, (px, 0.0, gz + 0.82), (0.24, 6.20, 0.10))
        else:
            for ry, rd in [(-1.975, 2.23), (1.975, 2.23)]:
                add_box(bm_dark, (px, ry, gz + 0.82), (0.24, rd, 0.10))

    # Lower hisashi eaves + curved entry canopy hood + hanging lantern + timber signboard
    add_box(bm_roof, (0.0, -3.75, gz + 2.75), (8.4, 1.50, 0.15), (0.34, 0, 0))
    if variant != 2:
        add_curved_roof_shell(bm_roof, (-1.2, -4.08), gz + 2.65, 2.8, 1.50, 0.70, 0.2, 0.10, 8, 5, 0.24, 0.12)
        for bx in (-2.35, -0.05):
            add_box(bm_dark, (bx, -3.95, gz + 1.42), (0.13, 0.13, 2.45))
    add_detailed_hanging_lantern(bm_dark, bm_glow, (0.45, -3.95, gz + 2.02), radius=0.16, height=0.40)
    add_box(bm_wood, (0.72, -3.22, gz + 1.72), (0.34, 0.06, 0.72))

    # Barrels, ceramic jars, crates, & wooden flower planter box beside front entrance (ref 01!)
    for bx, by, bh in [(3.05, -3.65, 0.78), (2.42, -3.90, 0.64)]:
        add_cylinder(bm_wood, (bx, by, gz), (bx, by, gz + bh), 0.24, 0.22, 10)
        add_cylinder(bm_dark, (bx, by, gz + bh * 0.28), (bx, by, gz + bh * 0.34), 0.25, 0.25, 10)
        add_cylinder(bm_dark, (bx, by, gz + bh * 0.72), (bx, by, gz + bh * 0.78), 0.24, 0.24, 10)
    add_ceramic_jar(bm_dark, (-2.60, -3.65, gz), scale=0.85)
    add_box(bm_wood, (-3.25, -3.65, gz + 0.28), (0.62, 0.56, 0.56))
    add_box(bm_wood, (1.55, -3.72, gz + 0.18), (0.85, 0.42, 0.34))
    add_box(bm_green, (1.55, -3.72, gz + 0.40), (0.74, 0.32, 0.18))

    # Upper story (variant 0/1: connected 2F with stairwell & hollow bedroom; variant 2: 1F open rafters)
    if variant != 2:
        uh = VILLAGE_HOUSE_2F_HEIGHT
        # Stairwell footprint (authored pre-plan-scale): wider opening + deep top landing.
        # Stair starts flush at gz and ends exactly at stairwell north edge Y=1.80 (top flush at uz).
        st_x, st_w = 2.72, 1.60
        st_y0, st_run = -2.10, 3.90
        st_y1 = st_y0 + st_run  # 1.80
        open_x0, open_x1 = 1.85, 3.55
        open_y0, open_y1 = -2.20, st_y1

        # 1F ceiling / 2F floor slab flush to East wall (zero narrow side gap)
        add_box(bm_wood, (-0.90, 0.0, uz - 0.07), (5.50, 6.20, 0.14))
        add_box(bm_wood, (3.60, 0.0, uz - 0.07), (0.12, 6.20, 0.14))
        add_box(bm_wood, (2.70, -2.65, uz - 0.07), (1.70, 0.90, 0.14))
        add_box(bm_wood, (2.70, 2.45, uz - 0.07), (1.70, 1.30, 0.14))

        # Walkable wooden staircase flush along East wall + RampCol + handrail
        add_stairs(bm_wood, (st_x, st_y0, gz), st_w, st_run, gh, 12, direction="+Y", bm_ramp=bm_ramp, ramp_flush=True)
        rail_len = math.hypot(st_run, gh)
        rail_ang = math.atan2(gh, st_run)
        add_box(bm_dark, (1.92, st_y0, gz + 0.46), (0.11, 0.11, 0.92))
        add_box(bm_dark, (1.92, 0.5 * (st_y0 + st_y1), gz + gh * 0.5 + 0.88), (0.09, rail_len, 0.09), (rail_ang, 0.0, 0.0))
        for sy_p, sz_p in [
            (st_y0 + st_run * 0.33, gz + gh * 0.33),
            (st_y0 + st_run * 0.66, gz + gh * 0.66),
            (st_y1 - 0.05, uz),
        ]:
            add_box(bm_dark, (1.92, sy_p, sz_p + 0.44), (0.09, 0.09, 0.88))

        # 2F stairwell guard railings on open drop edges ONLY (North landing Y>=+1.80 left 100% OPEN!)
        add_box(bm_dark, (open_x0, 0.5 * (open_y0 + open_y1), uz + 0.84), (0.10, open_y1 - open_y0, 0.09))
        add_box(bm_dark, (0.5 * (open_x0 + open_x1), open_y0, uz + 0.84), (open_x1 - open_x0, 0.10, 0.09))
        for rx, ry in [
            (open_x0, open_y0), (open_x0, -1.10), (open_x0, 0.0), (open_x0, 1.10), (open_x0, open_y1 - 0.05),
            (0.5 * (open_x0 + open_x1), open_y0), (open_x1 - 0.05, open_y0),
        ]:
            add_box(bm_dark, (rx, ry, uz + 0.42), (0.09, 0.09, 0.84))

        # Hollow 2F walls (X[-3.10..+3.10], Y[-2.80..+3.00], height uh)
        # Back (+Y = +3.00) & Side walls (X[-3.10..+3.55] flush with stairs)
        add_box(bm_wood, (0.225, 3.00, uz + 0.42), (6.65, 0.18, 0.84))
        add_box(bm_plaster, (0.225, 3.00, uz + 0.84 + (uh - 0.84) * 0.5), (6.65, 0.18, uh - 0.84))
        # East wall (+3.55) flush over stairwell edge
        add_box(bm_wood, (3.55, 0.10, uz + 0.42), (0.18, 5.80, 0.84))
        add_box(bm_plaster, (3.55, 0.10, uz + 0.84 + (uh - 0.84) * 0.5), (0.18, 5.80, uh - 0.84))
        # West wall (-3.10) with wide-open shoji window bay Y[-1.0..+1.2], Z[uz+0.68..uz+2.05]
        add_box(bm_wood, (-3.10, -1.90, uz + 0.42), (0.18, 1.80, 0.84))
        add_box(bm_plaster, (-3.10, -1.90, uz + 0.84 + (uh - 0.84) * 0.5), (0.18, 1.80, uh - 0.84))
        add_box(bm_wood, (-3.10, 2.10, uz + 0.42), (0.18, 1.80, 0.84))
        add_box(bm_plaster, (-3.10, 2.10, uz + 0.84 + (uh - 0.84) * 0.5), (0.18, 1.80, uh - 0.84))
        add_box(bm_wood, (-3.10, 0.10, uz + 0.34), (0.18, 2.20, 0.68))
        add_box(bm_plaster, (-3.10, 0.10, uz + 2.35), (0.18, 2.20, 0.60))
        add_box(bm_dark, (-3.10, 0.10, uz + 0.68), (0.22, 2.28, 0.08))
        add_box(bm_dark, (-3.10, 0.10, uz + 2.05), (0.22, 2.28, 0.08))
        for sy_w in (-0.85, 1.05):
            add_box(bm_shoji, (-3.10, sy_w, uz + 1.36), (0.06, 0.65, 1.34))
            add_box(bm_dark, (-3.10, sy_w, uz + 1.36), (0.08, 0.05, 1.34))

        # 2F Front wall (Y = -2.80): open sliding shoji doorway to balcony (variant 0) or wide open shoji window (variant 1)
        add_box(bm_wood, (-2.15, -2.80, uz + 0.42), (1.90, 0.18, 0.84))
        add_box(bm_plaster, (-2.15, -2.80, uz + 0.84 + (uh - 0.84) * 0.5), (1.90, 0.18, uh - 0.84))
        add_box(bm_wood, (2.375, -2.80, uz + 0.42), (2.35, 0.18, 0.84))
        add_box(bm_plaster, (2.375, -2.80, uz + 0.84 + (uh - 0.84) * 0.5), (2.35, 0.18, uh - 0.84))
        if variant == 0:
            # Balcony deck flush at uz + perimeter railing + wide-open sliding shoji doorway (no blocking bars!)
            add_box(bm_wood, (0.0, -3.35, uz - 0.06), (6.4, 1.10, 0.12))
            for bx in (-3.05, -2.28, -1.52, -0.76, 0.0, 0.76, 1.52, 2.28, 3.05):
                add_box(bm_dark, (bx, -3.84, uz + 0.46), (0.08, 0.08, 0.92))
            add_box(bm_dark, (0.0, -3.84, uz + 0.90), (6.3, 0.10, 0.09))
            add_box(bm_dark, (0.0, -3.84, uz + 0.46), (6.3, 0.07, 0.06))
            add_box(bm_plaster, (0.0, -2.80, uz + 2.35), (2.40, 0.18, 0.60))
            add_physical_door_assembly(
                bm_dark, bm_shoji, bm_gold, (0.0, -2.80, uz), 2.30, 2.05,
                facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92
            )
        else:
            # Wide-open sliding shoji window overlooking village/sea (matching 1797557482420.png)
            add_box(bm_wood, (0.0, -2.80, uz + 0.34), (2.40, 0.18, 0.68))
            add_box(bm_plaster, (0.0, -2.80, uz + 2.35), (2.40, 0.18, 0.60))
            add_box(bm_dark, (0.0, -2.80, uz + 0.68), (2.50, 0.22, 0.08))
            add_box(bm_dark, (0.0, -2.80, uz + 2.05), (2.50, 0.22, 0.08))
            for sx_w in (-0.98, 0.98):
                add_box(bm_shoji, (sx_w, -2.80, uz + 1.36), (0.58, 0.06, 1.32))
                add_box(bm_dark, (sx_w, -2.80, uz + 1.36), (0.05, 0.08, 1.34))

        for px in (-3.05, -1.20, 1.20, 3.05):
            for py in (-2.80, 3.00):
                add_box(bm_dark, (px, py, uz + uh * 0.5), (0.16, 0.16, uh))
        roof_z = uz + uh - 0.10
        rw, rd, rh = 8.8, 8.0, 2.75
        beam_z = roof_z - 0.04
        beam_w = 6.10
    else:
        # Single-story house: NO ceiling slab, exposed cedar roof rafters directly above 1F (1797557473784.png)!
        roof_z = uz - 0.10
        rw, rd, rh = 9.0, 7.8, 2.65
        beam_z = roof_z - 0.04
        beam_w = 7.20

    # Exposed dark cedar tie-beams, king posts, and ridge beam under the gable roof
    for by in (-2.0, 0.0, 2.0):
        add_box(bm_dark, (0.0, by, beam_z), (beam_w, 0.16, 0.20))
        add_box(bm_dark, (0.0, by, beam_z + rh * 0.48), (0.16, 0.16, rh * 0.92))
    add_box(bm_dark, (0.0, 0.0, roof_z + rh - 0.16), (0.18, rd * 0.80, 0.22))

    # Y-ridge gable curved slate tile roof (exterior) + warm cedar plank underside (interior) + upturned onigawara ridge ends
    nx_r, ny_r = 10, 8
    tg, bg, ug = [], [], []
    for i in range(nx_r + 1):
        u = -1.0 + 2.0 * (i / nx_r)
        tr, br, ur = [], [], []
        for j in range(ny_r + 1):
            v = -1.0 + 2.0 * (j / ny_r)
            px, py = u * rw * 0.5, v * rd * 0.5
            pz = roof_z + rh * ((1.0 - abs(u)) ** 1.40) + 0.36 * (abs(u) ** 2.5) * (0.4 + 0.6 * abs(v) ** 2)
            tr.append(bm_roof.verts.new((px, py, pz + 0.08)))
            br.append(bm_roof.verts.new((px, py, pz - 0.08)))
            ur.append(bm_wood.verts.new((px, py, pz - 0.105)))
        tg.append(tr)
        bg.append(br)
        ug.append(ur)
    for i in range(nx_r):
        for j in range(ny_r):
            bm_roof.faces.new([tg[i][j], tg[i + 1][j], tg[i + 1][j + 1], tg[i][j + 1]])
            bm_roof.faces.new([bg[i][j], bg[i][j + 1], bg[i + 1][j + 1], bg[i + 1][j]])
            bm_wood.faces.new([ug[i][j], ug[i][j + 1], ug[i + 1][j + 1], ug[i + 1][j]])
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

    # v25: widen/deepen entire village house plan by 16% (shell, doors, windows, stairs & RampCol in sync)
    for bm in (
        bm_stone, bm_wood, bm_dark, bm_plaster, bm_shoji, bm_roof,
        bm_glow, bm_gold, bm_green, bm_ramp,
    ):
        scale_bmesh_plan(bm)

    finish_bmesh(bm_stone, f"{name}_Plinth", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_wood, f"{name}_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, f"{name}_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, f"{name}_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, f"{name}_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_roof, f"{name}_Roof", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_glow, f"{name}_Lantern", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_gold, f"{name}_Brass", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_green, f"{name}_Planter", col, parent=root, mat=mats["pine"])
    finish_bmesh(bm_ramp, f"{name}_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)

    interior_root = make_empty(f"Interior_{int_key}", col, location=(0, 0, 0))
    interior_root.parent = root
    if variant == 2:
        from zone01_interiors_lib import build_live_interior_village_1f_house
        build_live_interior_village_1f_house(col, mats, interior_root, gz=gz)
    else:
        from zone01_interiors_lib import build_live_interior_village_2f_house
        build_live_interior_village_2f_house(col, mats, interior_root, gz=gz, uz=uz)
    return root


def build_tea_house_tavern(col, mats, location=(0, 0, 0), rot_z_deg=0.0):
    """Distinct larger 2-story Tea House & Tavern (ref 10) with walkable 2F staircase & furnished 2F room."""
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
    bm_ramp = bmesh.new()

    # Plinth top at 0.51m (cleanly below gz=0.60m wood floor [0.52..0.60] -> zero floor Z-fighting)
    add_box(bm_stone, (0, 0, 0.15), (14.4, 10.4, 0.72))
    add_stairs(bm_stone, (0.0, -6.1, 0.0), 3.6, 1.0, 0.60, 3, direction="+Y", bm_ramp=bm_ramp, ramp_flush=True)
    gz = 0.60
    gh_tav = 4.35
    uz = gz + gh_tav  # 4.95

    # 1F floor [0.52..0.60] & 1F ceiling / 2F floor [4.83..4.95] with stairwell cutout X[-5.75..-3.95], Y[-0.70..+4.15]
    add_box(bm_wood, (0.0, 0.0, gz - 0.04), (13.1, 9.1, 0.08))
    add_box(bm_wood, (-6.15, 0.0, uz - 0.06), (0.80, 9.10, 0.12))
    add_box(bm_wood, (-4.85, -2.625, uz - 0.06), (1.80, 3.85, 0.12))
    add_box(bm_wood, (-4.85, 4.35, uz - 0.06), (1.80, 0.40, 0.12))
    add_box(bm_wood, (1.30, 0.0, uz - 0.06), (10.50, 9.10, 0.12))

    # Walkable 2-flight Staircase from 1F (gz=0.60) to 2F (uz=4.95) + flush RampCols
    # Flight 1 ends at X=-4.30 where the mid-landing begins (zero overlap/lip), Flight 2 starts flush on landing.
    add_stairs(bm_wood, (-1.2, 3.35, gz), 1.50, 3.10, 2.25, 10, direction="-X", bm_ramp=bm_ramp, ramp_flush=True, open_riser=True)
    # Mid-landing extended flush to 1F West wall (X=-6.49) to close side gap completely
    add_box(bm_wood, (-5.3825, 3.25, gz + 2.15), (2.215, 1.85, 0.20))
    add_box(bm_ramp, (-5.3825, 3.25, gz + 2.21), (2.16, 1.80, 0.08))
    for px, py in [(-6.40, 2.40), (-4.32, 2.40), (-6.40, 4.10), (-4.32, 4.10)]:
        add_box(bm_dark, (px, py, gz + 1.07), (0.14, 0.14, 2.14))
    add_stairs(bm_wood, (-5.0, 2.35, gz + 2.25), 1.50, 3.05, 2.10, 10, direction="-Y", bm_ramp=bm_ramp, ramp_flush=True, open_riser=True)
    for sy_st in (2.64, 4.06):
        add_box(bm_dark, (-2.75, sy_st, gz + 0.98), (3.85, 0.12, 0.22), (0.0, 0.628, 0.0))
    for sx_st in (-5.70, -4.30):
        add_box(bm_dark, (sx_st, 0.825, gz + 3.18), (0.12, 3.72, 0.22), (-0.603, 0.0, 0.0))
    add_connected_railing(bm_dark, (-1.22, 2.58, gz), (-4.22, 2.58, gz + 2.25), 0.88, 4)
    add_connected_railing(bm_dark, (-4.22, 2.35, gz + 2.25), (-4.22, -0.70, uz), 0.88, 4)
    add_connected_railing(bm_dark, (-5.72, 2.35, gz + 2.25), (-5.72, -0.70, uz), 0.88, 4)
    add_connected_railing(bm_dark, (-6.42, 2.35, gz + 2.25), (-5.72, 2.35, gz + 2.25), 0.88, 2)

    # Back (+Y) wall with wide openable rear vista bay [-2.6..+2.6] (wood wainscot + cream plaster upper wall)
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 4.54, 4.6, gz + 0.60), (3.88, 0.22, 1.20))
        add_box(bm_plaster, (side * 4.54, 4.6, gz + 1.20 + (gh_tav - 1.20) * 0.5), (3.88, 0.22, gh_tav - 1.20))
    add_box(bm_wood, (0.0, 4.6, gz + 0.42), (5.2, 0.22, 0.84))
    add_box(bm_plaster, (0.0, 4.6, gz + 2.84 + (gh_tav - 2.84) * 0.5), (5.2, 0.22, gh_tav - 2.84))
    # Left (-6.6) & Right (+6.6) walls with openable side window bays [-2.6..+2.6]
    for sx in (-6.6, 6.6):
        for sy_end in (-3.54, 3.54):
            add_box(bm_wood, (sx, sy_end, gz + 0.60), (0.22, 1.88, 1.20))
            add_box(bm_plaster, (sx, sy_end, gz + 1.20 + (gh_tav - 1.20) * 0.5), (0.22, 1.88, gh_tav - 1.20))
        add_box(bm_wood, (sx, 0.0, gz + 0.42), (0.22, 5.2, 0.84))
        add_box(bm_plaster, (sx, 0.0, gz + 2.84 + (gh_tav - 2.84) * 0.5), (0.22, 5.2, gh_tav - 2.84))
    # Front wall (-4.6) leaving 2.8m doorway open at (0, -4.6) + openable front windows (non-overlapping segments)
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 1.95, -4.6, gz + 0.60), (1.10, 0.22, 1.20))
        add_box(bm_plaster, (side * 1.95, -4.6, gz + 1.20 + (gh_tav - 1.20) * 0.5), (1.10, 0.22, gh_tav - 1.20))
        add_box(bm_wood, (side * 5.99, -4.6, gz + 0.60), (0.98, 0.22, 1.20))
        add_box(bm_plaster, (side * 5.99, -4.6, gz + 1.20 + (gh_tav - 1.20) * 0.5), (0.98, 0.22, gh_tav - 1.20))
        add_box(bm_wood, (side * 4.0, -4.6, gz + 0.36), (3.0, 0.22, 0.72))
        add_box(bm_plaster, (side * 4.0, -4.6, gz + 2.76 + (gh_tav - 2.76) * 0.5), (3.0, 0.22, gh_tav - 2.76))
    add_box(bm_plaster, (0, -4.6, gz + 2.70 + (gh_tav - 2.70) * 0.5), (2.78, 0.22, gh_tav - 2.70))

    # Proud timber posts (0.28 thick > 0.22 wall, 0.26 wide clear of 6.48/2.60 edges)
    for px in (-6.62, -1.45, 1.45, 6.62):
        add_box(bm_dark, (px, -4.6, gz + gh_tav * 0.5), (0.24, 0.28, gh_tav + 0.02))
    for px in (-6.62, -2.74, 2.74, 6.62):
        add_box(bm_dark, (px, 4.6, gz + gh_tav * 0.5), (0.24, 0.28, gh_tav + 0.02))

    # Colorful noren banners + lantern row + outdoor tea benches (ref 10!)
    for i, nx in enumerate((-2.8, -0.95, 0.95, 2.8)):
        bm_t = bm_blue if i % 2 == 0 else bm_red
        add_box(bm_t, (nx, -4.92, gz + 2.95), (1.45, 0.06, 0.85))
    for lx in (-4.6, -2.3, 0.0, 2.3, 4.6):
        add_cylinder(bm_glow, (lx, -5.25, gz + 2.45), (lx, -5.25, gz + 2.93), 0.20, 0.20, 8)
    for bx in (-4.8, 4.8):
        add_box(bm_wood, (bx, -5.7, gz + 0.42), (2.0, 0.65, 0.10))
        add_box(bm_dark, (bx, -5.7, gz + 0.20), (1.7, 0.50, 0.40))

    # Lower front eaves awning
    add_curved_roof_shell(bm_roof, (0.0, -5.50), gz + 3.65, 14.8, 1.6, 0.72, 12.6, 0.14, 12, 5, 0.26, 0.12)

    # --- Hollow Walkable Upper Story (2F at uz=4.95, X[-5.8..+5.8], Y[-3.9..+4.3], H=3.20 + wood ceiling slab!) ---
    uh_tav = 3.20
    add_box(bm_wood, (0.0, 0.20, uz + 3.12), (11.7, 8.3, 0.14))  # Solid 2F wood ceiling slab below curved roof
    # 2F stairwell guard railing along open East edge X=-3.95 (Y[-0.70..+4.15]); South landing Y=-0.70 is 100% OPEN!
    add_box(bm_dark, (-3.95, 1.725, uz + 0.84), (0.11, 4.85, 0.10))
    for ry in (-0.70, 0.50, 1.70, 2.90, 4.10):
        add_box(bm_dark, (-3.95, ry, uz + 0.42), (0.10, 0.10, 0.84))

    # Hollow 2F walls (Back +4.3, Left -5.8, Right +5.8 with open shoji window, Front -3.9 with balcony doorway & windows)
    add_box(bm_wood, (0.0, 4.30, uz + 0.45), (11.6, 0.20, 0.90))
    add_box(bm_plaster, (0.0, 4.30, uz + 0.90 + (uh_tav - 0.90) * 0.5), (11.6, 0.20, uh_tav - 0.90))
    add_box(bm_wood, (-5.80, 0.20, uz + 0.45), (0.20, 8.2, 0.90))
    add_box(bm_plaster, (-5.80, 0.20, uz + 0.90 + (uh_tav - 0.90) * 0.5), (0.20, 8.2, uh_tav - 0.90))
    # East 2F wall (+5.80) with wide openable shoji window bay Y[-1.4..+1.8]
    add_box(bm_plaster, (5.80, -2.65, uz + uh_tav * 0.5), (0.20, 2.5, uh_tav))
    add_box(bm_plaster, (5.80, 3.05, uz + uh_tav * 0.5), (0.20, 2.5, uh_tav))
    add_box(bm_wood, (5.80, 0.20, uz + 0.36), (0.20, 3.2, 0.72))
    add_box(bm_plaster, (5.80, 0.20, uz + 2.65), (0.20, 3.2, 1.10))
    for sy_w in (-1.05, 1.45):
        add_box(bm_shoji, (5.80, sy_w, uz + 1.41), (0.06, 0.68, 1.38))
    # Front 2F wall (-3.90): wide-open sliding shoji doorway onto balcony X[-1.3..+1.3] + flanking shoji windows
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * 1.70, -3.90, uz + uh_tav * 0.5), (0.80, 0.20, uh_tav))
        add_box(bm_plaster, (side * 5.25, -3.90, uz + uh_tav * 0.5), (1.10, 0.20, uh_tav))
        add_box(bm_wood, (side * 3.40, -3.90, uz + 0.38), (2.60, 0.20, 0.76))
        add_box(bm_plaster, (side * 3.40, -3.90, uz + 2.67), (2.60, 0.20, 1.06))
        add_box(bm_shoji, (side * 3.40, -3.92, uz + 1.45), (2.60, 0.08, 1.40))
    add_box(bm_plaster, (0.0, -3.90, uz + 2.70), (2.60, 0.20, 1.00))
    bm_g_tmp = bmesh.new()
    add_physical_door_assembly(bm_dark, bm_shoji, bm_g_tmp, (0.0, -3.90, uz), 2.50, 2.20, facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92)
    bm_g_tmp.free()
    # 2F front balcony deck & railings
    add_box(bm_wood, (0.0, -4.35, uz - 0.05), (12.0, 1.00, 0.12))
    add_box(bm_dark, (0.0, -4.82, uz + 0.90), (11.8, 0.10, 0.10))
    for bx in (-5.8, -2.9, 0.0, 2.9, 5.8):
        add_box(bm_dark, (bx, -4.82, uz + 0.48), (0.12, 0.12, 0.85))
    # Exposed cedar ceiling beams inside 2F (cleanly below ceiling slab uz+3.05)
    for bx in (-3.2, 0.0, 3.2):
        add_box(bm_dark, (bx, 0.20, uz + 2.98), (0.18, 8.2, 0.18))
    for by in (-2.0, 0.2, 2.4):
        add_box(bm_dark, (0.0, by, uz + 2.84), (11.6, 0.18, 0.18))

    # Main curved irimoya roof + cedar underside planking + ridge end caps
    add_curved_roof_shell(
        bm_roof, (0.0, 0.0), uz + 2.95, 16.2, 12.0, 3.7, 10.0, 0.18, 16, 10, 0.72, 0.44,
        bm_underside=bm_wood,
    )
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
    finish_bmesh(bm_ramp, "Tavern_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)

    bm_tf, bm_tp, bm_tg = bmesh.new(), bmesh.new(), bmesh.new()
    add_physical_door_assembly(bm_tf, bm_tp, bm_tg, (0.0, -4.6, gz), 2.65, 2.65, facing="-Y", style="shoji", add_jambs=True, open_ratio=0.92)
    finish_bmesh(bm_tf, "PortalDoor_Tavern_Interior_Frame", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_tp, "PortalDoor_Tavern_Interior_Panel", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tg, "PortalDoor_Tavern_Interior_Gold", col, parent=root, mat=mats["gold"])
    interior_root = make_empty("Interior_Tavern", col, location=(0, 0, 0))
    interior_root.parent = root
    from zone01_interiors_lib import build_live_interior_tavern
    build_live_interior_tavern(col, mats, interior_root, gz=gz, uz=uz)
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


def _add_ruffled_foliage_puff(
    bm, uv_layer, col_layer, pos, radius, scale_xyz, subdiv, puff_seed,
    z_min_c, z_max_c, col_shade, col_hi, sun_dir, soft_cloud=False,
):
    """
    Create an organic ruffled anime foliage puff (never a smooth sphere or flat pancake)
    and paint smooth two-tone sunlit-to-shaded vertex colors onto loops.
    """
    bm_tmp = bmesh.new()
    add_sphere(bm_tmp, (0.0, 0.0, 0.0), radius, subdivisions=subdiv, scale=scale_xyz)
    pvec = Vector(pos)
    c_span = max(0.5, z_max_c - z_min_c)
    amp = (0.09, 0.065, 0.045) if soft_cloud else (0.14, 0.10, 0.07)
    for v in bm_tmp.verts:
        d = v.co.normalized()
        ang = math.atan2(d.y, d.x)
        lobe = (
            amp[0] * math.sin(ang * 3.0 + puff_seed * 0.71) * math.cos(d.z * 2.4)
            + amp[1] * math.cos(ang * 2.0 - puff_seed * 1.13)
            + amp[2] * math.sin((d.x + d.y) * 3.8 + puff_seed)
        )
        v.co += d * (radius * lobe) + pvec

    bm_tmp.verts.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm_tmp, faces=bm_tmp.faces)
    vm = {v.index: bm.verts.new(v.co) for v in bm_tmp.verts}
    for f in bm_tmp.faces:
        new_f = bm.faces.new([vm[v.index] for v in f.verts])
        for loop, src_v in zip(new_f.loops, f.verts):
            nrm = src_v.normal
            dot_sun = max(0.0, min(1.0, nrm.dot(sun_dir) * 0.5 + 0.5))
            z_norm = max(0.0, min(1.0, (src_v.co.z - z_min_c) / c_span))
            t = max(0.0, min(1.0, dot_sun * 0.58 + z_norm * 0.42))
            t = t * t * (3.0 - 2.0 * t)
            c = col_shade.lerp(col_hi, t)
            loop[col_layer] = (c.x, c.y, c.z, 1.0)
            loop[uv_layer].uv = (src_v.co.x * 0.28, src_v.co.y * 0.28 + src_v.co.z * 0.18)
    bm_tmp.free()


def build_sakura_tree(col, mats, name="Sakura_Tree", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0, seed=42):
    """
    Lush, full, soft Wuthering Waves-style Sakura Tree:
      - Varied natural gnarled dark-brown trunks & spreading forked boughs
      - Full, rounder, softer multi-cluster blossom clouds (#F8C4DA sunlit -> #C678A2 shaded)
    """
    rng = random.Random(seed)
    arch = seed % 4
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    h_var = rng.uniform(0.92, 1.12)
    w_var = rng.uniform(0.92, 1.12)
    root.scale = (scale * w_var, scale * w_var, scale * h_var)

    bm_bark = bmesh.new()
    bm_blossom = bmesh.new()
    uv_layer = bm_blossom.loops.layers.uv.verify()
    col_layer = bm_blossom.loops.layers.color.new("Col")

    # Archetype-driven gnarled main trunk & spreading boughs
    lean_x = [0.40, 0.82, 0.22, -0.32][arch] + rng.uniform(-0.18, 0.18)
    lean_y = [0.22, -0.30, 0.36, 0.24][arch] + rng.uniform(-0.18, 0.18)
    top_h = [4.0, 3.8, 4.4, 3.6][arch] + rng.uniform(-0.20, 0.24)

    trunk_pts = [
        (0.0, 0.0, -0.30),
        (lean_x * 0.35, lean_y * 0.25, 0.90),
        (lean_x * 0.72, lean_y * 0.65, top_h * 0.48),
        (lean_x * 0.88 + rng.uniform(-0.16, 0.16), lean_y * 0.92, top_h * 0.76),
        (lean_x * 1.02, lean_y * 0.80, top_h),
    ]
    add_tapered_branch(bm_bark, trunk_pts, [0.44, 0.32, 0.25, 0.18, 0.12], 7)

    # Flared gnarled root buttresses
    for ang_deg in (22, 112, 204, 294):
        a = math.radians(ang_deg + rng.uniform(-16, 16))
        add_tapered_branch(
            bm_bark,
            [(0.15 * math.cos(a), 0.15 * math.sin(a), 0.55), (0.65 * math.cos(a), 0.65 * math.sin(a), 0.05), (1.02 * math.cos(a), 1.02 * math.sin(a), -0.24)],
            [0.15, 0.09, 0.04], 5,
        )

    # 6 spreading gnarled boughs + lush full overlapping blossom cloud clusters
    n_boughs = 6
    shelves = []
    base_ang = rng.uniform(0.0, math.pi * 2.0)
    for b_i in range(n_boughs):
        ang = base_ang + (2.0 * math.pi * b_i) / n_boughs + rng.uniform(-0.24, 0.24)
        ca, sa = math.cos(ang), math.sin(ang)
        fork_idx = 2 if b_i % 2 == 0 else 3
        p0 = trunk_pts[fork_idx]
        reach = rng.uniform(1.85, 2.55)
        z_lift = rng.uniform(1.0, 1.75) + (0.45 if fork_idx == 3 else 0.0)
        p_mid = (
            p0[0] + ca * reach * 0.55 + rng.uniform(-0.18, 0.18),
            p0[1] + sa * reach * 0.55 + rng.uniform(-0.18, 0.18),
            p0[2] + z_lift * 0.55,
        )
        p_tip = (p0[0] + ca * reach, p0[1] + sa * reach, p0[2] + z_lift)
        add_tapered_branch(bm_bark, [p0, p_mid, p_tip], [0.15, 0.09, 0.04], 5)
        shelves.append(((p_tip[0], p_tip[1], p_tip[2] + 0.20), rng.uniform(1.32, 1.58), 4, rng.uniform(0.78, 0.90)))

    # Full inner heart cloud + lofty rounded crown apex
    shelves.append(((trunk_pts[-1][0], trunk_pts[-1][1], top_h + 0.75), rng.uniform(1.45, 1.70), 4, 0.86))
    crown_pos = (trunk_pts[-1][0] + rng.uniform(-0.20, 0.20), trunk_pts[-1][1] + rng.uniform(-0.20, 0.20), top_h + 1.80)
    add_tapered_branch(bm_bark, [trunk_pts[-1], (crown_pos[0], crown_pos[1], crown_pos[2] - 0.35)], [0.11, 0.04], 5)
    shelves.append((crown_pos, rng.uniform(1.58, 1.86), 5, 0.86))

    z_min_c = min(s[0][2] - s[1] * s[3] for s in shelves)
    z_max_c = max(s[0][2] + s[1] * s[3] for s in shelves)
    # Soft pastel pink #F8C4DA sunlit top + cool rose-lavender #C678A2 shaded underside
    col_hi = Vector((0.973, 0.769, 0.855))
    col_shade = Vector((0.776, 0.471, 0.635))
    sun_dir = Vector((0.41, 0.49, 0.77)).normalized()

    for s_idx, (c_pos, c_rad, n_sub, z_sq) in enumerate(shelves):
        cx, cy, cz = c_pos
        _add_ruffled_foliage_puff(
            bm_blossom, uv_layer, col_layer,
            (cx, cy, cz), c_rad, (1.12, 1.08, z_sq),
            2, seed + s_idx * 13, z_min_c, z_max_c, col_shade, col_hi, sun_dir, soft_cloud=True,
        )
        for k in range(n_sub):
            a = (2.0 * math.pi * k) / n_sub + rng.uniform(-0.35, 0.35)
            dist = c_rad * rng.uniform(0.42, 0.66)
            _add_ruffled_foliage_puff(
                bm_blossom, uv_layer, col_layer,
                (cx + math.cos(a) * dist, cy + math.sin(a) * dist, cz + rng.uniform(-0.20, 0.32)),
                c_rad * rng.uniform(0.64, 0.82), (1.10, 1.06, z_sq * 1.04),
                2, seed + s_idx * 31 + k * 7, z_min_c, z_max_c, col_shade, col_hi, sun_dir, soft_cloud=True,
            )

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_blossom, f"{name}_Canopy", col, parent=root, mat=mats["foliage_sakura"], smooth=True, skip_uv=True)
    return root


def build_coastal_pine(col, mats, name="Coastal_Pine", location=(0, 0, 0), rot_z_deg=0.0, scale=1.0, seed=77):
    """
    Lush, full, multi-layered green anime tree (replaces flat pancake discs!):
      - Natural branching dark-brown trunk & spreading limbs
      - Multi-layered ruffled leafy bush/crown clusters
      - Smooth two-tone shading: warm yellow-green (#7FB842) tops -> cool forest-teal (#2D5E38) undersides
    """
    rng = random.Random(seed)
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    h_var = rng.uniform(0.92, 1.16)
    w_var = rng.uniform(0.92, 1.14)
    root.scale = (scale * w_var, scale * w_var, scale * h_var)

    bm_bark = bmesh.new()
    bm_leaf = bmesh.new()
    uv_layer = bm_leaf.loops.layers.uv.verify()
    col_layer = bm_leaf.loops.layers.color.new("Col")

    sway_x = rng.uniform(-0.38, 0.38)
    sway_y = rng.uniform(-0.38, 0.38)
    trunk_h = rng.uniform(4.8, 5.8)
    trunk_pts = [
        (0.0, 0.0, -0.25),
        (sway_x * 0.4, sway_y * 0.3, trunk_h * 0.28),
        (sway_x * 0.8, sway_y * 0.7, trunk_h * 0.62),
        (sway_x * 0.5, sway_y * 0.5, trunk_h),
    ]
    add_tapered_branch(bm_bark, trunk_pts, [0.40, 0.28, 0.19, 0.10], 6)

    # Flared dark-brown roots
    for r_ang in (30, 150, 270):
        a = math.radians(r_ang + rng.uniform(-20, 20))
        add_tapered_branch(
            bm_bark,
            [(0.12 * math.cos(a), 0.12 * math.sin(a), 0.45), (0.78 * math.cos(a), 0.78 * math.sin(a), -0.22)],
            [0.14, 0.04], 5,
        )

    # 4 spreading limbs + upper crown hub supporting full plump leafy crown clusters
    crown_hubs = []
    base_ang = rng.uniform(0.0, math.pi * 2.0)
    for b_i in range(4):
        ang = base_ang + (2.0 * math.pi * b_i) / 4.0 + rng.uniform(-0.32, 0.32)
        p0 = trunk_pts[1 if b_i < 2 else 2]
        reach = rng.uniform(1.65, 2.35)
        p_tip = (
            p0[0] + math.cos(ang) * reach,
            p0[1] + math.sin(ang) * reach,
            p0[2] + rng.uniform(1.0, 1.75),
        )
        add_tapered_branch(bm_bark, [p0, p_tip], [0.14, 0.05], 5)
        crown_hubs.append(((p_tip[0], p_tip[1], p_tip[2] + 0.35), rng.uniform(1.15, 1.42), rng.uniform(0.80, 0.94)))

    # Tall lush central upper crown
    crown_hubs.append(((trunk_pts[-1][0], trunk_pts[-1][1], trunk_h + 0.85), rng.uniform(1.55, 1.85), 0.88))

    z_min_c = min(c[0][2] - c[1] * c[2] for c in crown_hubs)
    z_max_c = max(c[0][2] + c[1] * c[2] for c in crown_hubs)
    # Warm sunlit yellow-green (#7FB842) -> rich cool forest-teal (#2D5E38)
    col_hi = Vector((0.498, 0.722, 0.259))
    col_shade = Vector((0.176, 0.369, 0.220))
    sun_dir = Vector((0.41, 0.49, 0.77)).normalized()

    for h_idx, (c_pos, c_rad, z_sq) in enumerate(crown_hubs):
        cx, cy, cz = c_pos
        _add_ruffled_foliage_puff(
            bm_leaf, uv_layer, col_layer,
            (cx, cy, cz), c_rad, (1.12, 1.06, z_sq),
            2 if h_idx == len(crown_hubs) - 1 else 1,
            seed + h_idx * 17, z_min_c, z_max_c, col_shade, col_hi, sun_dir,
        )
        # 3-4 plump overlapping bush/leaf puffs per hub for rich multi-layered volume (never flat discs!)
        n_sat = 4 if h_idx == len(crown_hubs) - 1 else 3
        for k in range(n_sat):
            a = (2.0 * math.pi * k) / n_sat + rng.uniform(-0.35, 0.35)
            dist = c_rad * rng.uniform(0.54, 0.78)
            _add_ruffled_foliage_puff(
                bm_leaf, uv_layer, col_layer,
                (cx + math.cos(a) * dist, cy + math.sin(a) * dist, cz + rng.uniform(-0.28, 0.42)),
                c_rad * rng.uniform(0.56, 0.76), (1.08, 1.04, rng.uniform(0.78, 0.94)),
                1, seed + h_idx * 29 + k * 7, z_min_c, z_max_c, col_shade, col_hi, sun_dir,
            )

    finish_bmesh(bm_bark, f"{name}_Bark", col, parent=root, mat=mats["bark"], smooth=True)
    finish_bmesh(bm_leaf, f"{name}_Needles", col, parent=root, mat=mats["foliage_green"], smooth=True, skip_uv=True)
    return root


def build_shared_tree_instance(col, stylized_lib, kind, name, location, rot_z_deg=0.0, scale=1.0, arch_idx=0):
    """
    Create an instanced Quaternius stylized tree sharing cached archetype Meshes
    (separate Bark + Canopy/Needles) so GLB stays lean and Godot batches via MultiMeshInstance3D.
    """
    if kind == "sakura":
        key = f"sakura_{arch_idx % 3}"
    elif kind == "pine":
        key = f"pine_{arch_idx % 2}"
    else:
        key = f"green_{arch_idx % 2}"

    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    for suffix, mesh in _TREE_ARCHETYPE_CACHE[key]:
        obj = bpy.data.objects.new(f"{name}_{suffix}", mesh)
        col.objects.link(obj)
        obj.parent = root
    return root


def build_shared_bush_instance(col, stylized_lib, name, location, rot_z_deg=0.0, scale=1.0):
    """Place an instanced Quaternius stylized bush."""
    obj, _, _ = place_stylized_asset(
        col, stylized_lib, "q_bush_01", name, location,
        scale_xyz=(scale, scale, scale), rot_euler_deg=(0.0, 0.0, rot_z_deg),
    )
    return obj


def build_shared_village_house_instance(
    col, mats, name, location, rot_z_deg=0.0, scale=1.0, variant=0, interior_id=None
):
    """
    Create an instanced OPEN & ENTERABLE Village House sharing cached archetype Meshes
    by variant (0/1/2) for both the hollow shell and its culled Interior_* subtree,
    so GLB stays compact and Godot batches exterior shells into MultiMeshInstance3Ds.
    """
    int_key = interior_id if interior_id else name
    if variant not in _HOUSE_ARCHETYPE_CACHE:
        tmp_name = f"_ArchHouse_v{variant}"
        tmp_root = build_village_house(
            col, mats, tmp_name, (0.0, 0.0, 0.0), 0.0, 1.0, variant,
            has_door_alcove=True, portal_door_key=tmp_name, interior_id=tmp_name,
        )
        shell_parts = []
        portal_parts = []
        interior_parts = []
        for ch in list(tmp_root.children):
            if ch.name.startswith("Interior_"):
                for ich in list(ch.children):
                    interior_parts.append((ich.name, ich.data, ich.hide_render))
                    bpy.data.objects.remove(ich, do_unlink=True)
                bpy.data.objects.remove(ch, do_unlink=True)
            elif ch.name.startswith(f"PortalDoor_{tmp_name}_"):
                psuf = ch.name[len(f"PortalDoor_{tmp_name}_"):]
                portal_parts.append((psuf, ch.data, ch.hide_render))
                bpy.data.objects.remove(ch, do_unlink=True)
            else:
                suffix = ch.name[len(tmp_name) + 1:]
                shell_parts.append((suffix, ch.data, ch.hide_render))
                bpy.data.objects.remove(ch, do_unlink=True)
        bpy.data.objects.remove(tmp_root, do_unlink=True)
        _HOUSE_ARCHETYPE_CACHE[variant] = (shell_parts, portal_parts, interior_parts)

    shell_parts, portal_parts, interior_parts = _HOUSE_ARCHETYPE_CACHE[variant]
    root = make_empty(name, col, location=location, rot_z_deg=rot_z_deg)
    root.scale = (scale, scale, scale)
    for suffix, mesh, hide_r in shell_parts:
        obj = bpy.data.objects.new(f"{name}_{suffix}", mesh)
        col.objects.link(obj)
        obj.parent = root
        obj.hide_render = hide_r
    for psuf, mesh, hide_r in portal_parts:
        obj = bpy.data.objects.new(f"PortalDoor_{int_key}_{psuf}", mesh)
        col.objects.link(obj)
        obj.parent = root
        obj.hide_render = hide_r
    interior_root = make_empty(f"Interior_{int_key}", col, location=(0, 0, 0))
    interior_root.parent = root
    for iname, mesh, hide_r in interior_parts:
        obj = bpy.data.objects.new(f"{int_key}_{iname}", mesh)
        col.objects.link(obj)
        obj.parent = interior_root
        obj.hide_render = hide_r
    return root
