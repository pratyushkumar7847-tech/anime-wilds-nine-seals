import bpy, bmesh
from mathutils import Vector
from collections import deque

IN_GLB = "godot_project/assets/characters/hero_sakura_player.glb"
OUT_GLB = "godot_project/assets/characters/hero_sakura_player.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=IN_GLB)
bpy.context.view_layer.update()

mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
for obj in mesh_objs:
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

    # Auto-detect UP axis (tallest axis) and bounds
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
    mid_fb = 0.5 * (mins[fb_ax] + maxs[fb_ax])

    # Auto-detect BACK direction along fb_ax in upper-mid height (55%..80% of H)
    fbs_mid = [w[fb_ax] - mid_fb for w in wverts if 0.55 <= (w[up_ax] - min_u) / h <= 0.80]
    if not fbs_mid:
        fbs_mid = [w[fb_ax] - mid_fb for w in wverts]
    back_sign = 1.0 if abs(max(fbs_mid)) >= abs(min(fbs_mid)) else -1.0
    print(f"[INFO] {obj.name}: verts={len(wverts)}, H={h:.3f}, up={up_ax}, fb={fb_ax}, back_sign={back_sign}")

    def is_back_hair_pos(wco):
        hn = (wco[up_ax] - min_u) / h
        bn = ((wco[fb_ax] - mid_fb) * back_sign) / h
        xn = abs(wco[lr_ax] - mid_lr) / h
        # Hanging long back hair / braid / ponytail below nape (44%..82.5% H)
        if 0.44 <= hn <= 0.825 and bn > 0.058 and xn < 0.185:
            return True
        # Upper back-hair cape / bun bulge behind head (82.5%..94% H)
        if 0.825 < hn <= 0.94 and bn > 0.072 and xn < 0.125:
            return True
        return False

    del_faces = [f for f in bm.faces if is_back_hair_pos(mw @ f.calc_center_median())]
    print(f"[INFO] Deleting {len(del_faces)} back-hair faces...")
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Remove tiny detached floating hair strands left behind the back
    visited = set()
    loose_faces = []
    for f in bm.faces:
        if f.index in visited:
            continue
        comp = []
        q = deque([f])
        visited.add(f.index)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        q.append(nf)
        if len(comp) < 80:
            avg = sum((mw @ cf.calc_center_median() for cf in comp), Vector()) / len(comp)
            hn = (avg[up_ax] - min_u) / h
            bn = ((avg[fb_ax] - mid_fb) * back_sign) / h
            if hn > 0.44 and bn > 0.040:
                loose_faces.extend(comp)
    if loose_faces:
        print(f"[INFO] Deleting {len(loose_faces)} loose hair strand faces...")
        bmesh.ops.delete(bm, geom=loose_faces, context='FACES')

    # Cleanly tuck nape cut-edge inward + slim over-wide upper chest/shoulders by 7%
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        w = mw @ v.co
        hn = (w[up_ax] - min_u) / h
        bn = ((w[fb_ax] - mid_fb) * back_sign) / h
        xn = abs(w[lr_ax] - mid_lr) / h
        changed = False
        if 0.78 <= hn <= 0.88 and bn > 0.048 and xn < 0.105:
            t = min(1.0, (bn - 0.048) / 0.045)
            w[fb_ax] -= back_sign * (0.011 * h * t)
            changed = True
        if 0.62 <= hn <= 0.80 and 0.065 < xn < 0.175 and bn < 0.060:
            w[lr_ax] = mid_lr + (w[lr_ax] - mid_lr) * 0.93
            changed = True
        if changed:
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
print("[CLEAN HERO v30] Back hair removed & chest/shoulders balanced:", OUT_GLB)
