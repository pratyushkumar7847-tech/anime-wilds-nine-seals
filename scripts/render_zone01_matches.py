"""
Render 1-to-1 camera-matched Blender Cycles screenshots (previews/match_01.png .. match_15.png)
against refs/zone01/01..15 for visual verification & iterative refinement.

Usage:
  blender --background --python scripts/render_zone01_matches.py -- --refs 6,7,8,9,10 --fast
  blender --background --python scripts/render_zone01_matches.py -- --all
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import gen_zone01_textures as texgen
from zone01_arch_lib import (
    load_painterly_materials, add_box, add_cylinder, add_stone_lantern,
    add_wooden_market_stall, add_ceramic_jar, add_sphere, finish_bmesh,
    build_torii_gate, build_arch_bridge_and_piers, build_cliff_shrine_complex,
    build_sect_mansion_compound, build_village_house, build_tea_house_tavern,
    build_blacksmith_and_stalls, build_wooden_boat, build_sakura_tree, build_coastal_pine,
)
from zone01_interiors_lib import (
    build_cliff_shrine_interior, build_sect_council_hall,
    build_sect_private_study, build_tavern_interior,
    build_indoor_dojo, build_warrior_dormitory, build_hero_home_interior,
)
import build_zone01_full as full_builder

PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
TEX_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "textures", "zone01")
PH_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "textures", "polyhaven")
PREVIEW_DIR = os.path.join(PROJECT_ROOT, "previews")


def set_world_sky(mode="day"):
    scene = bpy.context.scene
    world = bpy.data.worlds.get("MatchWorld") or bpy.data.worlds.new("MatchWorld")
    scene.world = world
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    hdr_name = "kloppenheim_02_puresky_1k.hdr" if mode == "night" else "kloofendal_48d_partly_cloudy_puresky_2k.jpg"
    hdr_path = os.path.join(PH_DIR, hdr_name)
    if os.path.exists(hdr_path):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(hdr_path, check_existing=True)
        bg.inputs["Strength"].default_value = 0.45 if mode == "night" else 0.98
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.04, 0.08, 0.16, 1.0) if mode == "night" else (0.35, 0.65, 0.92, 1.0)
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_obj = bpy.data.objects.get("Sun_GoldenDay")
    if sun_obj and sun_obj.type == "LIGHT":
        if mode == "night":
            sun_obj.data.energy = 0.75
            sun_obj.data.color = (0.50, 0.68, 1.0)
        else:
            sun_obj.data.energy = 3.6
            sun_obj.data.color = (1.0, 0.96, 0.88)

    # Toggle moon & warm night village/shrine point lights for Ref 15
    col_night = bpy.data.collections.get("Night_Accents")
    if col_night:
        col_night.hide_render = (mode != "night")


def build_scene_for_matches():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not os.path.exists(os.path.join(TEX_DIR, "tex_wood_warm.png")):
        texgen.generate_all_textures(TEX_DIR)
    mats = load_painterly_materials(TEX_DIR)

    col_world = bpy.data.collections.new("Zone01_Full_Exterior")
    bpy.context.scene.collection.children.link(col_world)

    import random
    full_builder.build_280m_terrain_and_water(col_world, mats)
    full_builder.build_grand_terrain_stairs(col_world, mats)
    build_arch_bridge_and_piers(col_world, mats, location=(0.0, 0.0, 0.0), rot_z_deg=0.0)

    bm_spier = bmesh.new()
    add_box(bm_spier, (-13.5, -24.0, 1.05), (9.0, 3.6, 0.22))
    for px in (-17.0, -13.5, -9.8):
        for py in (-25.5, -22.5):
            add_cylinder(bm_spier, (px, py, -2.5), (px, py, 1.5), 0.14, 0.13, 8)
    finish_bmesh(bm_spier, "South_Boat_Pier", col_world, mat=mats["wood"])

    for idx, (bx, by, brot, furled) in enumerate([
        (-2.5, 19.2, 18.0, True), (-4.0, 9.8, -12.0, True), (-8.5, -18.5, 32.0, True), (52.0, -44.0, -55.0, False)
    ]):
        build_wooden_boat(col_world, mats, f"Harbour_Boat_{idx+1:02d}", (bx, by, 0.05), brot, furled=furled)

    shrine_z = full_builder.terrain_height(28.0, 8.0)
    build_cliff_shrine_complex(col_world, mats, location=(28.0, 8.0, shrine_z), rot_z_deg=-48.0)
    build_sect_mansion_compound(col_world, mats, location=(-86.0, 8.0, 9.50), rot_z_deg=90.0)
    build_tea_house_tavern(col_world, mats, location=(-25.5, 16.5, full_builder.terrain_height(-25.5, 16.5)), rot_z_deg=90.0)
    build_blacksmith_and_stalls(col_world, mats, location=(-40.5, -20.0, full_builder.terrain_height(-40.5, -20.0)), rot_z_deg=-90.0)

    house_placements = [
        (-25.5, -9.5, 90.0, 1.0, 0),
        (-25.5, -24.5, 85.0, 0.96, 1),
        (-38.0, 25.0, 0.0, 1.0, 0),
        (-49.5, 19.5, 0.0, 1.05, 1),
        (-58.5, 22.0, 90.0, 0.95, 2),
        (-41.5, -32.5, -90.0, 1.0, 0),
        (-55.5, -18.0, 90.0, 1.0, 1),
        (-56.0, -32.0, 90.0, 0.95, 0),
        (-41.0, -47.0, -90.0, 1.02, 1),
        (-56.0, -46.0, 90.0, 0.98, 2),
        (-41.5, -61.0, -82.0, 1.0, 0),
        (-56.0, -60.0, 85.0, 1.0, 1),
        (20.5, 66.0, 15.0, 0.92, 2),
        (33.5, 72.0, -18.0, 0.90, 1),
        (-41.5, 8.5, 0.0, 1.0, 0),
        (-41.5, -8.2, 180.0, 1.0, 1),
    ]
    for idx, (hx, hy, hrot, hsc, hvar) in enumerate(house_placements):
        hz = full_builder.terrain_height(hx, hy)
        pkey = "Hero_Home_Interior" if idx == 0 else ("Warrior_Dormitory" if idx == 3 else None)
        build_village_house(
            col_world, mats, f"Village_House_{idx+1:02d}",
            (hx, hy, hz), hrot, hsc, hvar,
            has_door_alcove=True,
            portal_door_key=pkey,
        )

    bm_st_wood, bm_st_dark, bm_st_glow, bm_st_green, bm_st_stone = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    sz_st = 2.50
    for ry, segs in [(3.85, [(-46.5, -44.2), (-41.2, -36.5)]), (-3.85, [(-46.5, -41.8), (-38.8, -36.5)])]:
        for x0, x1 in segs:
            add_box(bm_st_dark, (0.5 * (x0 + x1), ry, sz_st + 0.85), (x1 - x0, 0.10, 0.10))
            add_box(bm_st_dark, (0.5 * (x0 + x1), ry, sz_st + 0.45), (x1 - x0, 0.08, 0.08))
            n_p = max(2, int((x1 - x0) / 1.6))
            for k in range(n_p + 1):
                px = x0 + (x1 - x0) * (k / n_p)
                add_box(bm_st_dark, (px, ry, sz_st + 0.48), (0.12, 0.12, 0.96))
    for sy_side in (-1.0, 1.0):
        add_stone_lantern(bm_st_stone, bm_st_glow, (-36.8, sy_side * 2.85, sz_st), scale=0.92)
        add_stone_lantern(bm_st_stone, bm_st_glow, (-47.2, sy_side * 2.85, sz_st), scale=0.92)
    add_wooden_market_stall(bm_st_wood, bm_st_dark, bm_st_glow, bm_st_green, (-37.2, 5.2, sz_st), rot_z_deg=0.0)
    add_ceramic_jar(bm_st_dark, (-39.4, 5.1, sz_st), scale=0.95)
    add_ceramic_jar(bm_st_dark, (-38.8, 5.4, sz_st), scale=0.80)
    finish_bmesh(bm_st_wood, "Street_Stall_Wood", col_world, mat=mats["wood"])
    finish_bmesh(bm_st_dark, "Street_Railings_And_Jars", col_world, mat=mats["wood_dark"])
    finish_bmesh(bm_st_glow, "Street_Prop_Lanterns", col_world, mat=mats["lantern_glow"])
    finish_bmesh(bm_st_green, "Street_Produce_Foliage", col_world, mat=mats["pine"])
    finish_bmesh(bm_st_stone, "Street_Stone_Lanterns", col_world, mat=mats["stone"])

    bm_t_red, bm_t_roof, bm_t_st, bm_t_gd, bm_t_rn = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    bm_t_rope, bm_t_shide, bm_t_glow = bmesh.new(), bmesh.new(), bmesh.new()
    for tx, ty, trot in [(-34.0, 0.0, 90.0), (-48.5, -26.0, 0.0), (22.0, 56.0, 0.0)]:
        build_torii_gate(
            bm_t_red, bm_t_roof, bm_t_st, bm_t_gd, bm_t_rn,
            (tx, ty, full_builder.terrain_height(tx, ty)), 4.6, 4.6, trot,
            bm_rope=bm_t_rope, bm_shide=bm_t_shide, bm_glow=bm_t_glow
        )
    finish_bmesh(bm_t_red, "Street_Torii_Red", col_world, mat=mats["shrine_red"])
    finish_bmesh(bm_t_roof, "Street_Torii_Cap", col_world, mat=mats["roof"])
    finish_bmesh(bm_t_st, "Street_Torii_Base", col_world, mat=mats["stone"])
    finish_bmesh(bm_t_gd, "Street_Torii_Gold", col_world, mat=mats["gold"])
    finish_bmesh(bm_t_rn, "Street_Torii_Runes", col_world, mat=mats["seal_rune"])
    finish_bmesh(bm_t_rope, "Street_Torii_Shimenawa", col_world, mat=mats["shimenawa"])
    finish_bmesh(bm_t_shide, "Street_Torii_Shide", col_world, mat=mats["shide_white"])
    finish_bmesh(bm_t_glow, "Street_Torii_Lanterns", col_world, mat=mats["lantern_glow"])

    sakura_spots = [
        (-22.0, -17.0, 1.05), (-31.5, 29.0, 1.1), (-33.5, 7.0, 0.95), (-34.0, -7.5, 1.0), (-40.5, -22.5, 0.95),
        (-35.5, -38.0, 1.15), (-55.0, -39.0, 1.05), (-54.0, -53.0, 1.0), (-62.0, -14.0, 1.1), (-68.0, 26.0, 1.15),
        (-76.0, -13.0, 1.1), (-96.0, -13.0, 1.2), (-98.0, 28.0, 1.15), (-72.0, 32.0, 1.05), (-108.0, 12.0, 1.2),
        (17.5, 16.0, 0.98), (38.0, 22.0, 1.15), (42.0, -4.0, 1.05), (22.0, -12.0, 0.95), (48.0, 14.0, 1.1),
        (-12.0, 48.0, 1.1), (-46.0, 52.0, 1.15), (15.0, 62.0, 1.1), (40.0, 64.0, 1.05), (28.0, 79.0, 1.2),
        (-65.0, 58.0, 1.15), (-85.0, 65.0, 1.25), (62.0, -74.0, 1.1), (82.0, -62.0, 1.15), (-65.0, -68.0, 1.1),
    ]
    rng = random.Random(2026)
    for idx, (sx, sy, ssc) in enumerate(sakura_spots):
        sz = full_builder.terrain_height(sx, sy)
        build_sakura_tree(col_world, mats, f"Sakura_Tree_{idx+1:02d}", (sx, sy, sz), rng.uniform(0, 360), ssc, seed=100 + idx)

    pine_spots = [
        (46, 28, 1.2), (52, 2, 1.1), (18, 26, 1.0), (-58, 46, 1.3), (-16, 62, 1.25),
        (-42, 74, 1.3), (-10, 92, 1.4), (16, 98, 1.35), (46, 86, 1.25), (72, -88, 1.3),
        (92, -76, 1.35), (56, -92, 1.2), (-108, -22, 1.3), (-115, 34, 1.4), (-74, -46, 1.2),
    ]
    for idx, (px, py, psc) in enumerate(pine_spots):
        pz = full_builder.terrain_height(px, py)
        build_coastal_pine(col_world, mats, f"Coastal_Pine_{idx+1:02d}", (px, py, pz), rng.uniform(0, 360), psc)

    # Night Accents (Moon sphere + warm orange lights for Ref 15)
    col_night = bpy.data.collections.new("Night_Accents")
    bpy.context.scene.collection.children.link(col_night)
    bm_moon = bmesh.new()
    add_sphere(bm_moon, (45.0, 115.0, 54.0), 4.2, subdivisions=2)
    finish_bmesh(bm_moon, "Full_Moon", col_night, mat=mats["lantern_glow"])
    for lname, lpos, energy in [
        ("NightLight_Shrine", (28.0, 8.0, 10.5), 950.0),
        ("NightLight_Mansion", (-82.0, 8.0, 14.5), 1100.0),
        ("NightLight_Village", (-42.0, 0.0, 7.5), 850.0),
        ("NightLight_Tavern", (-24.0, 16.5, 6.0), 750.0),
    ]:
        ldata = bpy.data.lights.new(lname, type="POINT")
        ldata.energy = energy
        ldata.color = (1.0, 0.65, 0.28)
        ldata.shadow_soft_size = 1.5
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = Vector(lpos)
        col_night.objects.link(lobj)
    col_night.hide_render = True

    # Build Interior Rooms positioned cleanly with scenic harbour vistas outside open shoji bays!
    col_ints = {}
    def add_int_stage(ref_num, builder_fn, loc, rot_z_deg):
        c = bpy.data.collections.new(f"Stage_Int_{ref_num:02d}")
        bpy.context.scene.collection.children.link(c)
        root = builder_fn(c, mats)
        root.location = Vector(loc)
        root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
        # Warm interior point light so Cycles shows cozy lantern-lit interior
        ldata = bpy.data.lights.new(f"IntLight_{ref_num:02d}", type="POINT")
        ldata.energy = 680.0
        ldata.color = (1.0, 0.88, 0.68)
        ldata.shadow_soft_size = 1.4
        lobj = bpy.data.objects.new(f"IntLight_{ref_num:02d}", ldata)
        lobj.parent = root
        lobj.location = Vector((0.0, 0.0, 3.6))
        c.objects.link(lobj)
        c.hide_render = True
        col_ints[ref_num] = (c, root)

    add_int_stage(6, build_cliff_shrine_interior, (6.0, -32.0, 12.0), -10.0)
    add_int_stage(8, build_sect_council_hall, (-42.0, -14.0, 16.5), -20.0)
    add_int_stage(9, build_sect_private_study, (-46.0, -8.0, 16.5), -30.0)
    add_int_stage(10, build_tavern_interior, (-30.0, -12.0, 15.0), -30.0)
    add_int_stage(11, build_hero_home_interior, (-28.0, -24.0, 13.5), -40.0)
    add_int_stage(12, build_warrior_dormitory, (-38.0, -8.0, 15.5), -45.0)

    col_cam = bpy.data.collections.new("Match_Cameras")
    bpy.context.scene.collection.children.link(col_cam)
    full_builder.setup_sunlit_sky_and_lighting(col_cam)
    return col_cam, col_ints


def local_to_world(root_obj, pt):
    mat = root_obj.matrix_world
    # Matrix world isn't updated until depsgraph or explicit TRS
    from mathutils import Matrix
    m = Matrix.Translation(root_obj.location) @ root_obj.rotation_euler.to_matrix().to_4x4()
    return m @ Vector(pt)


# Exterior camera definitions
MATCH_CAMERAS = {
    1: ("day", (-51.0, 0.0, 6.8), (-16.0, 0.2, 4.8), 20.0),
    2: ("day", (-22.0, -10.5, 8.4), (3.0, 10.0, 2.6), 21.0),
    3: ("day", (14.5, -10.5, 5.2), (28.5, 8.5, 8.2), 22.0),
    4: ("day", (-25.0, 26.0, 9.5), (-4.0, 62.0, 12.5), 21.0),
    5: ("day", (42.0, -76.0, 38.0), (-24.0, 14.0, 7.5), 24.0),
    7: ("day", (-56.0, -18.0, 21.5), (-86.0, 10.0, 12.5), 22.0),
    13: ("day", (55.0, -24.0, 4.2), (58.5, -55.0, 3.8), 20.0),
    14: ("day", (-47.5, -24.5, 4.2), (-38.0, -10.0, 3.8), 22.0),
    15: ("night", (-64.0, -42.0, 24.0), (-6.0, 14.0, 8.0), 22.0),
}

# Interior local camera definitions (camera pos, look target, lens)
INTERIOR_CAMERAS = {
    6: ((-5.2, -5.0, 2.0), (1.8, 2.5, 1.5), 22.0),
    8: ((-6.4, -5.8, 2.4), (2.2, 3.2, 2.0), 21.0),
    9: ((-4.6, -4.2, 1.8), (2.0, 1.5, 1.4), 22.0),
    10: ((-1.0, -5.8, 2.2), (0.8, 2.5, 1.8), 19.0),
    11: ((-2.0, -4.0, 1.5), (1.2, 3.0, 1.3), 21.0),
    12: ((3.2, -5.8, 1.8), (0.4, 3.8, 1.5), 18.0),
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    fast = "--fast" in argv
    if "--all" in argv:
        refs = list(range(1, 16))
    elif "--refs" in argv:
        idx = argv.index("--refs")
        refs = [int(x) for x in argv[idx + 1].split(",") if x.strip()]
    else:
        refs = [1]

    col_cam, col_ints = build_scene_for_matches()
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 960 if fast else 1280
    scene.render.resolution_y = 540 if fast else 720
    scene.cycles.samples = 8 if fast else 10

    for r in refs:
        for k, (c, _) in col_ints.items():
            c.hide_render = (k != r)

        if r in MATCH_CAMERAS:
            mode, loc, tgt, lens = MATCH_CAMERAS[r]
            set_world_sky(mode)
            cam = full_builder.create_camera(f"Cam_Match_{r:02d}", col_cam, loc=loc, target=tgt, lens=lens)
        elif r in INTERIOR_CAMERAS:
            set_world_sky("day")
            _, root_obj = col_ints[r]
            l_loc, l_tgt, lens = INTERIOR_CAMERAS[r]
            w_loc = local_to_world(root_obj, l_loc)
            w_tgt = local_to_world(root_obj, l_tgt)
            cam = full_builder.create_camera(f"Cam_Match_{r:02d}", col_cam, loc=w_loc, target=w_tgt, lens=lens)
        else:
            print(f"[SKIP] Ref {r} undefined")
            continue

        scene.camera = cam
        out_p = os.path.join(PREVIEW_DIR, f"match_{r:02d}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[MATCH {r:02d}] Saved {out_p}")


if __name__ == "__main__":
    main()
