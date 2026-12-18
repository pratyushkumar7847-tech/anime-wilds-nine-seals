import bpy, bmesh
from mathutils import Vector
from collections import deque

IN_GLB = "godot_project/assets/characters/hero_slot03.glb"
OUT_GLB = "godot_project/assets/characters/hero_slot03.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=IN_GLB)
bpy.context.view_layer.update()

for obj in [o for o in bpy.context.scene.objects if o.type == 'MESH']:
    bpy.context.view_layer.objects.active = obj
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    if len(bm.verts) < 100:
        bm.free()
        continue

    mw = obj.matrix_world
    mwi = mw.inverted()
    wverts = [mw @ v.co for v in bm.verts]
    mins = [min(w[i] for w in wverts) for i in range(3)]
    maxs = [max(w[i] for w in wverts) for i in range(3)]
    spans = [maxs[i] - mins[i] for i in range(3)]
    up_ax = spans.index(max(spans))
    h = spans[up_ax]
    min_u = mins[up_ax]
    rem = [i for i in range(3) if i != up_ax]
    lr_ax = 0 if 0 in rem else rem[0]
    fb_ax = [i for i in rem if i != lr_ax][0]
    mid_lr = 0.5 * (mins[lr_ax] + maxs[lr_ax])
    # Head center along fb_ax from lower-torso (which has no ponytail)
    torso_fb = [w[fb_ax] for w in wverts if 0.50 <= (w[up_ax] - min_u) / h <= 0.72]
    center_fb = 0.5 * (min(torso_fb) + max(torso_fb))
    head_fbs = [w[fb_ax] - center_fb for w in wverts if (w[up_ax] - min_u) / h >= 0.82]
    back_sign = 1.0 if abs(max(head_fbs)) >= abs(min(head_fbs)) else -1.0

    # Delete ONLY the protruding ponytail behind the head (hn >= 0.815, bn > 0.064)
    del_faces = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        hn = (c[up_ax] - min_u) / h
        bn = ((c[fb_ax] - center_fb) * back_sign) / h
        if hn >= 0.815 and bn > 0.064:
            del_faces.append(f)
    print(f"[REN v31] Deleting {len(del_faces)} ponytail faces...")
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Remove any tiny loose ponytail fragments
    visited, loose = set(), []
    for f in bm.faces:
        if f.index in visited:
            continue
        comp, q = [], deque([f])
        visited.add(f.index)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
        if len(comp) < 60:
            avg = sum((mw @ cf.calc_center_median() for cf in comp), Vector()) / len(comp)
            if (avg[up_ax] - min_u) / h >= 0.80 and ((avg[fb_ax] - center_fb) * back_sign) / h > 0.050:
                loose.extend(comp)
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='FACES')

    # Smoothly round off the back-of-head edge so zero seam shows
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        w = mw @ v.co
        hn = (w[up_ax] - min_u) / h
        bn = ((w[fb_ax] - center_fb) * back_sign) / h
        if hn >= 0.82 and bn > 0.056:
            w[fb_ax] = center_fb + back_sign * (0.056 * h)
            v.co = mwi @ w

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001 * h)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.vertex_groups:
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)

bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    export_format='GLB',
    export_animations=True,
    export_skins=True,
    export_all_influences=False,
    export_materials='EXPORT',
    export_yup=True,
)
print("[REN v31 DONE] Ponytail completely removed!")
