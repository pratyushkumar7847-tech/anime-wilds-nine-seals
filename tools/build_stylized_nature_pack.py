"""
Convert Quaternius Stylized Nature MegaKit assets into lean, mobile-ready GLBs
(<=512px textures, decimated trees split into Bark/Canopy for MultiMesh batching)
and generate matching faceted stylized cliff walls, flat-top plateau monoliths,
rock arches, coastal slabs, and low-poly distant mountain GLBs in:
  godot_project/assets/stylized_nature/

Usage:
  blender --background --python tools/build_stylized_nature_pack.py
"""

import math
import os
import random
import shutil
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler, noise

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUAT_GLTF_DIR = "/tmp/stylized_packs/quaternius/extracted/glTF"
QUAT_TEX_DIR = "/tmp/stylized_packs/quaternius/extracted/Textures"
OUT_DIR = os.path.join(ROOT_DIR, "godot_project", "assets", "stylized_nature")


def _clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _resize_and_tint_image(src_path, dst_name, max_dim=512, tint_rgb=None, sakura_recolor=False):
    """Load an image, optionally resize to <= max_dim, tint/recolor, and pack it."""
    img = bpy.data.images.load(src_path, check_existing=False)
    img.name = dst_name
    w, h = img.size
    if w > max_dim or h > max_dim:
        scale = max_dim / float(max(w, h))
        img.scale(max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    if tint_rgb is not None or sakura_recolor:
        px = list(img.pixels)
        if sakura_recolor:
            for i in range(0, len(px), 4):
                r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
                luma = max(0.0, min(1.0, 0.299 * r + 0.587 * g + 0.114 * b))
                # Map brightness to bright rose-pink shadow -> luminous pastel sakura pink highlight
                t = max(0.0, min(1.0, luma * 1.25))
                px[i] = 0.88 * (1.0 - t) + 1.00 * t
                px[i + 1] = 0.58 * (1.0 - t) + 0.84 * t
                px[i + 2] = 0.74 * (1.0 - t) + 0.92 * t
                px[i + 3] = a
        elif tint_rgb is not None:
            tr, tg, tb = tint_rgb
            for i in range(0, len(px), 4):
                px[i] = min(1.0, px[i] * tr)
                px[i + 1] = min(1.0, px[i + 1] * tg)
                px[i + 2] = min(1.0, px[i + 2] * tb)
        img.pixels = px
    img.pack()
    return img


def _make_stylized_mat(name, img=None, base_col=(0.55, 0.60, 0.65, 1.0), rough=0.88, alpha_clip=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.0
    if img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_clip and "Alpha" in bsdf.inputs:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
            if hasattr(mat, "alpha_threshold"):
                mat.alpha_threshold = 0.42
    else:
        bsdf.inputs["Base Color"].default_value = base_col
    return mat


def _export_selected_glb(filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )


def _decimate_obj(obj, target_tris, min_ratio=0.12):
    tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if tris <= target_tris or tris == 0:
        return
    ratio = max(min_ratio, min(0.95, float(target_tris) / float(tris)))
    mod = obj.modifiers.new("Dec", "DECIMATE")
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _apply_clean_transform(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def convert_quaternius_rocks():
    """Convert Quaternius Rock_Medium_1..3 & RockPath_Round_Wide into lean stylized rock GLBs."""
    rock_specs = [
        ("Rock_Medium_1.gltf", "quaternius_rock_01.glb", 350),
        ("Rock_Medium_2.gltf", "quaternius_rock_02.glb", 260),
        ("Rock_Medium_3.gltf", "quaternius_rock_03.glb", 420),
        ("RockPath_Round_Wide.gltf", "quaternius_slab_01.glb", 180),
    ]
    for src_name, dst_name, max_tris in rock_specs:
        _clear_scene()
        bpy.ops.import_scene.gltf(filepath=os.path.join(QUAT_GLTF_DIR, src_name))
        objs = [o for o in bpy.data.objects if o.type == "MESH"]
        for o in objs:
            _apply_clean_transform(o)
            _decimate_obj(o, max_tris)
            # Ground rock cleanly so min_z = 0, centered in XY
            pts = [Vector(v.co) for v in o.data.vertices]
            cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
            cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
            min_z = min(p.z for p in pts)
            for v in o.data.vertices:
                v.co.x -= cx
                v.co.y -= cy
                v.co.z -= min_z
            o.data.update()
            # Clean lightweight cool slate stylized rock material (no 2K textures)
            o.data.materials.clear()
            o.data.materials.append(_make_stylized_mat("Stylized_Rock_Slate", base_col=(0.46, 0.52, 0.57, 1.0), rough=0.90))
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        out_p = os.path.join(OUT_DIR, dst_name)
        _export_selected_glb(out_p)
        tris = sum(max(1, len(p.vertices) - 2) for o in objs for p in o.data.polygons)
        print(f"[PACK ROCK] {dst_name}: tris={tris}, size={os.path.getsize(out_p)//1024}KB")


def convert_quaternius_trees():
    """
    Convert Quaternius trees into lean mobile GLBs (split into _Bark and _Canopy single-surface meshes,
    normalized to ~6.5m-7.5m height with trunk base at (0,0,0), <=512px textures).
    """
    tree_specs = [
        # (src_gltf, dst_glb, kind, target_height, bark_tris, leaf_tris, leaf_tex, bark_tex)
        ("CommonTree_1.gltf", "quaternius_tree_green_01.glb", "green", 6.8, 2400, 950, "Leaves_NormalTree_C.png", "Bark_NormalTree.png"),
        ("CommonTree_3.gltf", "quaternius_tree_green_02.glb", "green", 7.2, 1400, 900, "Leaves_NormalTree_C.png", "Bark_NormalTree.png"),
        ("Pine_1.gltf", "quaternius_pine_01.glb", "pine", 7.4, 1800, 680, "Leaf_Pine_C.png", "Bark_NormalTree.png"),
        ("Pine_2.gltf", "quaternius_pine_02.glb", "pine", 7.6, 1700, 680, "Leaf_Pine_C.png", "Bark_NormalTree.png"),
        ("CommonTree_2.gltf", "quaternius_sakura_01.glb", "sakura", 6.8, 2400, 950, "Leaves_NormalTree_C.png", "Bark_NormalTree.png"),
        ("CommonTree_4.gltf", "quaternius_sakura_02.glb", "sakura", 6.4, 1900, 900, "Leaves_NormalTree_C.png", "Bark_NormalTree.png"),
        ("TwistedTree_1.gltf", "quaternius_sakura_03.glb", "sakura", 7.4, 3200, 1100, "Leaves_TwistedTree_C.png", "Bark_TwistedTree.png"),
    ]

    for src_name, dst_name, kind, target_h, bark_tris, leaf_tris, leaf_tex_fn, bark_tex_fn in tree_specs:
        _clear_scene()
        bpy.ops.import_scene.gltf(filepath=os.path.join(QUAT_GLTF_DIR, src_name))
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        assert len(meshes) == 1
        src_obj = meshes[0]
        _apply_clean_transform(src_obj)

        # Normalize trunk base to (0,0,0) and scale to target_h
        pts = [Vector(v.co) for v in src_obj.data.vertices]
        min_z = min(p.z for p in pts)
        max_z = max(p.z for p in pts)
        cur_h = max(0.1, max_z - min_z)
        sc = target_h / cur_h
        # Find base XY center from lowest 8% of vertices (trunk base!)
        base_thresh = min_z + cur_h * 0.08
        base_pts = [p for p in pts if p.z <= base_thresh]
        bx = sum(p.x for p in base_pts) / max(1, len(base_pts))
        by = sum(p.y for p in base_pts) / max(1, len(base_pts))
        for v in src_obj.data.vertices:
            v.co.x = (v.co.x - bx) * sc
            v.co.y = (v.co.y - by) * sc
            v.co.z = (v.co.z - min_z) * sc
        src_obj.data.update()

        # Split by material into separate Bark and Canopy objects for MultiMesh batching
        bpy.context.view_layer.objects.active = src_obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")

        parts = [o for o in bpy.data.objects if o.type == "MESH"]
        bark_img = _resize_and_tint_image(os.path.join(QUAT_TEX_DIR, bark_tex_fn), f"Bark_{kind}", max_dim=256, tint_rgb=(0.72, 0.62, 0.54))
        bark_mat = _make_stylized_mat(f"Mat_Bark_{kind}", img=bark_img, rough=0.90)
        leaf_img = _resize_and_tint_image(
            os.path.join(QUAT_TEX_DIR, leaf_tex_fn),
            f"Leaf_{kind}",
            max_dim=512,
            sakura_recolor=(kind == "sakura"),
        )
        leaf_mat = _make_stylized_mat(f"Mat_Leaf_{kind}", img=leaf_img, rough=0.82, alpha_clip=True)

        base_stem = os.path.splitext(dst_name)[0]
        total_tris = 0
        for p in parts:
            mname = p.data.materials[0].name.lower() if p.data.materials else ""
            if "bark" in mname:
                p.name = f"{base_stem}_Bark"
                _decimate_obj(p, bark_tris, min_ratio=0.42)
                bm_b = bmesh.new()
                bm_b.from_mesh(p.data)
                bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
                bm_b.to_mesh(p.data)
                bm_b.free()
                p.data.materials.clear()
                p.data.materials.append(bark_mat)
            else:
                suffix = "Needles" if kind == "pine" else "Canopy"
                p.name = f"{base_stem}_{suffix}"
                _decimate_obj(p, leaf_tris)
                p.data.materials.clear()
                p.data.materials.append(leaf_mat)
            total_tris += sum(max(1, len(poly.vertices) - 2) for poly in p.data.polygons)

        bpy.ops.object.select_all(action="DESELECT")
        for p in parts:
            p.select_set(True)
        out_p = os.path.join(OUT_DIR, dst_name)
        _export_selected_glb(out_p)
        print(f"[PACK TREE] {dst_name}: tris={total_tris}, size={os.path.getsize(out_p)//1024}KB")


def convert_quaternius_bushes_grass():
    """Convert Quaternius Bush_Common, Bush_Common_Flowers, and Grass_Common_Tall."""
    specs = [
        ("Bush_Common.gltf", "quaternius_bush_01.glb", 380, "Leaves_NormalTree_C.png", True),
        ("Grass_Common_Tall.gltf", "quaternius_grass_01.glb", 180, "Grass.png", False),
    ]
    for src_name, dst_name, max_tris, tex_fn, alpha_clip in specs:
        _clear_scene()
        bpy.ops.import_scene.gltf(filepath=os.path.join(QUAT_GLTF_DIR, src_name))
        objs = [o for o in bpy.data.objects if o.type == "MESH"]
        img = _resize_and_tint_image(os.path.join(QUAT_TEX_DIR, tex_fn), dst_name, max_dim=256)
        mat = _make_stylized_mat(f"Mat_{dst_name}", img=img, rough=0.84, alpha_clip=alpha_clip)
        for o in objs:
            _apply_clean_transform(o)
            _decimate_obj(o, max_tris)
            pts = [Vector(v.co) for v in o.data.vertices]
            min_z = min(p.z for p in pts)
            for v in o.data.vertices:
                v.co.z -= min_z
            o.data.update()
            o.data.materials.clear()
            o.data.materials.append(mat)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        out_p = os.path.join(OUT_DIR, dst_name)
        _export_selected_glb(out_p)
        tris = sum(max(1, len(p.vertices) - 2) for o in objs for p in o.data.polygons)
        print(f"[PACK FOLIAGE] {dst_name}: tris={tris}, size={os.path.getsize(out_p)//1024}KB")


def _build_faceted_cliff_mesh(
    name, nx, ny, nz, width, depth, height,
    top_scale=0.68, step_layers=3, seed=101, flat_top=True,
    ledge_bulge=0.14, slant_y=0.0
):
    """
    Create a crisp stylized faceted Wuthering Waves / Ghibli cliff monolith or wall
    with clean sedimentary horizontal ledges and a flat grassy top plateau (Z=height).
    Origin at bottom center (0, 0, 0).
    """
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    # Instead of sphere, build a clean multi-ring extruded column for crisp flat top & vertical facets!
    bm.free()

    bm = bmesh.new()
    segs = max(9, min(12, nx))
    rings = []
    for iz in range(nz + 1):
        tz = iz / float(nz)
        z = tz * height
        # Stepped sedimentary horizontal ledges along the cliff height
        step_k = tz * step_layers
        step_f = step_k - math.floor(step_k)
        step_ledge = (0.5 - step_f) * 0.10
        taper = 1.0 - (1.0 - top_scale) * (tz ** 1.05) + step_ledge * (1.0 - tz * 0.5)
        if flat_top and iz >= nz - 1:
            taper = top_scale
        ring = []
        for ia in range(segs):
            ang = (2.0 * math.pi * ia) / segs
            ca, sa = math.cos(ang), math.sin(ang)
            # Blocky chiseled rock planes (low-freq angular facets)
            n_val = noise.noise(Vector((ca * 1.3 + seed * 0.37, sa * 1.3, tz * 1.9 + seed * 0.19)))
            ledge_n = noise.noise(Vector((ca * 0.9 + seed * 0.11, sa * 0.9, tz * 3.8)))
            radial_j = 1.0 + n_val * 0.28 + ledge_n * ledge_bulge
            if flat_top and iz == nz:
                radial_j = 1.0 + n_val * 0.16
            rx = (width * 0.5) * taper * radial_j
            ry = (depth * 0.5) * taper * radial_j
            vx = ca * rx
            vy = sa * ry + slant_y * tz * depth
            vz = height if (flat_top and iz == nz) else z
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)

    for iz in range(nz):
        r0, r1 = rings[iz], rings[iz + 1]
        for ia in range(segs):
            ib = (ia + 1) % segs
            bm.faces.new([r0[ia], r0[ib], r1[ib], r1[ia]])

    # Cap bottom & flat top cleanly
    c_bot = bm.verts.new((0.0, 0.0, 0.0))
    c_top = bm.verts.new((0.0, slant_y * depth, height))
    for ia in range(segs):
        ib = (ia + 1) % segs
        bm.faces.new([rings[0][ib], rings[0][ia], c_bot])
        bm.faces.new([rings[-1][ia], rings[-1][ib], c_top])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    # Flat-shaded facets give crisp stylized anime rock planes (Wuthering Waves / Ghibli look!)
    for p in mesh.polygons:
        p.use_smooth = False
    return mesh


def _build_stylized_arch_mesh(name, span_x=16.0, depth_y=9.0, height_z=14.0, seed=404):
    """Build a stylized faceted rock arch for the Sea Cave headland (zero gaps, crisp silhouette)."""
    bm = bmesh.new()
    segs_u = 14
    segs_v = 8
    rings = []
    for iu in range(segs_u + 1):
        u = iu / float(segs_u)  # 0 (left base) -> 0.5 (crown) -> 1.0 (right base)
        ang = u * math.pi
        cx = -math.cos(ang) * (span_x * 0.5)
        cz = math.sin(ang) * (height_z - 2.6)
        thick_r = 3.2 - 0.8 * math.sin(ang)
        thick_y = depth_y * 0.5 * (1.0 - 0.22 * math.sin(ang))
        # Tangent direction in XZ
        tx = math.sin(ang)
        tz = math.cos(ang)
        nx_dir, nz_dir = -tz, tx
        ring = []
        for iv in range(segs_v):
            phi = (2.0 * math.pi * iv) / segs_v
            cphi, sphi = math.cos(phi), math.sin(phi)
            n_val = noise.noise(Vector((u * 3.5 + seed * 0.2, cphi * 1.2, sphi * 1.2)))
            rr = 1.0 + n_val * 0.24
            vx = cx + nx_dir * (cphi * thick_r * rr)
            vy = sphi * thick_y * rr
            vz = cz + nz_dir * (cphi * thick_r * rr)
            # Flatten top crest slightly for natural shelf
            if u > 0.25 and u < 0.75 and vz > height_z:
                vz = height_z + (vz - height_z) * 0.2
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)

    for iu in range(segs_u):
        r0, r1 = rings[iu], rings[iu + 1]
        for iv in range(segs_v):
            jv = (iv + 1) % segs_v
            bm.faces.new([r0[iv], r0[jv], r1[jv], r1[iv]])
    for r_end, rev in [(rings[0], True), (rings[-1], False)]:
        pts = list(reversed(r_end)) if rev else list(r_end)
        bm.faces.new(pts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = False
    return mesh


def _build_stylized_distant_mountain(name, width=100.0, depth=60.0, height=55.0, seed=707):
    """Build an ultra-low-poly (~120 tris) crisp stylized mountain silhouette for distant horizon."""
    bm = bmesh.new()
    segs = 10
    nz = 4
    rings = []
    for iz in range(nz + 1):
        tz = iz / float(nz)
        z = tz * height
        taper = max(0.14, 1.0 - tz * 0.86)
        ring = []
        for ia in range(segs):
            ang = (2.0 * math.pi * ia) / segs
            ca, sa = math.cos(ang), math.sin(ang)
            n_val = noise.noise(Vector((ca * 1.5 + seed * 0.3, sa * 1.5, tz * 2.0)))
            rj = 1.0 + n_val * 0.28
            ring.append(bm.verts.new((ca * width * 0.5 * taper * rj, sa * depth * 0.5 * taper * rj, z)))
        rings.append(ring)
    for iz in range(nz):
        for ia in range(segs):
            ib = (ia + 1) % segs
            bm.faces.new([rings[iz][ia], rings[iz][ib], rings[iz + 1][ib], rings[iz + 1][ia]])
    c_top = bm.verts.new((0.0, 0.0, height * 1.04))
    for ia in range(segs):
        ib = (ia + 1) % segs
        bm.faces.new([rings[-1][ia], rings[-1][ib], c_top])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = False
    return mesh


def build_stylized_cliff_modules():
    """Export lean faceted cliff walls, monoliths, terraces, rock arches, slabs & distant peaks."""
    specs = [
        ("stylized_cliff_wall_01.glb", lambda: _build_faceted_cliff_mesh("CliffWall01", 14, 14, 6, 18.0, 10.0, 18.0, top_scale=0.76, step_layers=3, seed=101)),
        ("stylized_cliff_wall_02.glb", lambda: _build_faceted_cliff_mesh("CliffWall02", 14, 14, 6, 16.0, 11.0, 22.0, top_scale=0.70, step_layers=4, seed=202)),
        ("stylized_cliff_monolith_01.glb", lambda: _build_faceted_cliff_mesh("CliffMonolith01", 12, 12, 7, 16.0, 14.0, 28.0, top_scale=0.60, step_layers=4, seed=303)),
        ("stylized_cliff_terrace_01.glb", lambda: _build_faceted_cliff_mesh("CliffTerrace01", 14, 14, 4, 20.0, 14.0, 10.0, top_scale=0.84, step_layers=2, seed=404)),
        ("stylized_coastal_slab_01.glb", lambda: _build_faceted_cliff_mesh("CoastalSlab01", 12, 12, 3, 8.0, 6.0, 3.2, top_scale=0.78, step_layers=1, seed=505)),
        ("stylized_rock_arch_01.glb", lambda: _build_stylized_arch_mesh("RockArch01", span_x=18.0, depth_y=9.5, height_z=14.0, seed=606)),
        ("stylized_distant_peak_01.glb", lambda: _build_stylized_distant_mountain("DistantPeak01", width=110.0, depth=65.0, height=58.0, seed=707)),
        ("stylized_distant_ridge_01.glb", lambda: _build_stylized_distant_mountain("DistantRidge01", width=140.0, depth=55.0, height=40.0, seed=808)),
    ]
    for fname, builder in specs:
        _clear_scene()
        mesh = builder()
        mat = _make_stylized_mat("Stylized_Cliff_Slate", base_col=(0.46, 0.52, 0.57, 1.0), rough=0.90)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(os.path.splitext(fname)[0], mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        out_p = os.path.join(OUT_DIR, fname)
        _export_selected_glb(out_p)
        tris = sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
        print(f"[PACK CLIFF] {fname}: tris={tris}, size={os.path.getsize(out_p)//1024}KB")


def main():
    if os.path.exists(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR, exist_ok=True)
    convert_quaternius_rocks()
    convert_quaternius_trees()
    convert_quaternius_bushes_grass()
    build_stylized_cliff_modules()
    print("[DONE] Stylized nature pack built in", OUT_DIR)


if __name__ == "__main__":
    main()
