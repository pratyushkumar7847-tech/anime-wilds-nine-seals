"""
Build the FULL 280m x 280m Zone 1 (Sakura Harbour) painterly 3D open-world map
plus 6 separate high-detail interior rooms for Godot 4 Mobile Renderer (60 FPS).

Outputs:
  - godot_project/assets/textures/zone01/*.png
  - godot_project/assets/zone01/Zone01_Terrain_And_Props.glb
  - godot_project/assets/zone01/interiors/Cliff_Shrine_Interior.glb
  - godot_project/assets/zone01/interiors/Sect_Council_Hall.glb
  - godot_project/assets/zone01/interiors/Sect_Private_Study.glb
  - godot_project/assets/zone01/interiors/Tavern_Interior.glb
  - godot_project/assets/zone01/interiors/Indoor_Dojo.glb
  - godot_project/assets/zone01/interiors/Warrior_Dormitory.glb
  - renders/zone01_full_map_check.png

Usage:
  blender --background --python scripts/build_zone01_full.py
"""

import math
import os
import random
import subprocess
import sys
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import gen_zone01_textures as texgen
from zone01_arch_lib import (
    make_empty, load_painterly_materials, finish_bmesh,
    load_stylized_nature_library, place_stylized_asset,
    add_anime_waterfall_cascade, add_plunge_foam_ring,
    add_box, add_cylinder, add_sphere, add_stairs, add_ramp_wedge, add_stone_lantern,
    add_wooden_market_stall, add_ceramic_jar,
    build_torii_gate, build_arch_bridge_and_piers, build_cliff_shrine_complex,
    build_sect_mansion_compound, build_village_house, build_shared_village_house_instance,
    build_tea_house_tavern, build_blacksmith_and_stalls, build_wooden_boat,
    build_shared_tree_instance, build_shared_bush_instance, VILLAGE_HOUSE_PLAN_SCALE,
)
from zone01_interiors_lib import (
    build_cliff_shrine_interior, build_sect_council_hall,
    build_sect_private_study, build_tavern_interior,
    build_indoor_dojo, build_warrior_dormitory, build_hero_home_interior,
)


PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
TEX_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "textures", "zone01")
GLB_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "zone01")
INT_DIR = os.path.join(GLB_DIR, "interiors")
RENDER_DIR = os.path.join(PROJECT_ROOT, "renders")
PREVIEW_DIR = os.path.join(PROJECT_ROOT, "previews")
STYLIZED_DIR = os.path.join(PROJECT_ROOT, "godot_project", "assets", "stylized_nature")
BUILDING_DATA_GD = os.path.join(PROJECT_ROOT, "godot_project", "scripts", "zone01_building_data.gd")
FINAL_RENDER = os.path.join(RENDER_DIR, "zone01_full_map_check.png")
SEAM_RENDER = os.path.join(RENDER_DIR, "zone01_seam_closeup_check.png")


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(1e-5, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def box_mask(x, y, x0, x1, y0, y1, feather=8.0):
    mx = smoothstep(x0 - feather, x0, x) * (1.0 - smoothstep(x1, x1 + feather, x))
    my = smoothstep(y0 - feather, y0, y) * (1.0 - smoothstep(y1, y1 + feather, y))
    return mx * my


def _terrace_steps(val, step_h=7.5, sharpness=0.42):
    """Create natural stepped sedimentary rock ledges with grassy flat shelves."""
    k = val / step_h
    i = math.floor(k)
    f = k - i
    s = smoothstep(0.5 - sharpness, 0.5 + sharpness, f)
    return (i + s) * step_h


def terrain_height(x, y):
    """
    Analytical 280m x 280m Zone 1 heightfield (X, Y in [-140, +140]).
    Z=0.0 is sea level. Stepped coastal cliffs, terraced hills & flat village plateaus.
    """
    # Organic coastline domain warp so islands & shores look naturally sculpted
    wx = x + math.sin(y * 0.075) * 5.8 + math.cos(y * 0.16) * 2.4
    wy = y + math.cos(x * 0.070) * 5.5 + math.sin(x * 0.15) * 2.2

    n1 = math.sin(x * 0.045) * math.cos(y * 0.045) * 1.15
    n2 = math.sin(x * 0.11 + 1.2) * math.sin(y * 0.09 - 0.7) * 0.50

    z = -3.4 + 0.3 * n1

    # 1. West Village & Harbour Mainland
    west_land = (1.0 - smoothstep(-23.0, -14.0, wx)) * smoothstep(-125.0, -102.0, wy)
    # Keep harbour quay seawall straight & solid up to X=-15.5 along Y in [-36, +36]
    quay_shore = (1.0 - smoothstep(-16.2, -13.6, x)) * smoothstep(-40.0, -34.0, y) * (1.0 - smoothstep(34.0, 40.0, y))
    west_land = max(west_land, quay_shore)

    z_west = 1.65 + smoothstep(-30.0, -68.0, x) * 2.8 + smoothstep(-15.0, -85.0, y) * 2.0 + n1 * 0.40
    # Flat Waterfront Quay terrace (Z=1.65m) for pier abutments, Tea House & waterfront houses
    quay_m = box_mask(x, y, -32.5, -14.5, -35.0, 35.0, feather=2.2)
    z_west = z_west * (1.0 - quay_m) + 1.65 * quay_m
    # Expanded Flat Town plateau (Z=2.50m) for wide-spaced village houses, Blacksmith & main streets
    town_m = box_mask(x, y, -69.0, -33.5, -86.0, 36.0, feather=4.0)
    z_west = z_west * (1.0 - town_m) + 2.50 * town_m

    # Flat Sect Leader Mansion plateau (Z=9.50m)
    mansion_m = box_mask(x, y, -112.0, -68.0, -10.5, 27.5, feather=4.2)
    z_west = z_west * (1.0 - mansion_m) + 9.50 * mansion_m

    rim_w = 1.0 - smoothstep(-132.0, -108.0, x)
    z_west += rim_w * (16.0 + smoothstep(-108.0, -138.0, x) * 11.5 + n1 * 2.4 + n2 * 1.3)

    z = max(z, -3.4 * (1.0 - west_land) + z_west * west_land)

    # 2. North & North-West Towering Coastal Waterfall Cliffs (+25m to +40m, smooth organic slopes)
    cliff_n = smoothstep(42.0, 62.0, wy) * (1.0 - smoothstep(42.0, 88.0, wx))
    raw_n = 10.5 + smoothstep(50.0, 86.0, y) * 17.5 + smoothstep(90.0, 128.0, y) * 10.5 + n1 * 1.8 + n2 * 1.0
    z_cliff_n = raw_n
    gorge_dist = abs(x + 28.0)
    gorge_m = 1.0 - smoothstep(8.5, 20.5, gorge_dist)
    if gorge_m > 0.01 and y > 36.0:
        wf_profile = 25.0 * smoothstep(78.0, 89.0, y) + 11.6 * (smoothstep(46.0, 55.0, y) - smoothstep(78.0, 89.0, y))
        z_cliff_n = z_cliff_n * (1.0 - gorge_m) + (wf_profile - 0.8) * gorge_m
    z = max(z, z_cliff_n * cliff_n - 3.4 * (1.0 - cliff_n))

    # Flat North-East Waterfall Overlook Terrace (Z=10.50m) for overlook cottages & Torii
    overlook_m = box_mask(x, y, 13.0, 44.0, 53.0, 83.0, feather=2.4)
    z = z * (1.0 - overlook_m) + 10.50 * overlook_m
    # NE Coastal Promontory Shelf (broad sloped headland jutting into bay at Z~8.5..12.5m, ref 04 & 05)
    ne_headland = box_mask(wx, wy, 42.0, 86.0, 34.0, 76.0, feather=3.5)
    z_ne_head = 8.5 + smoothstep(50.0, 84.0, y) * 4.8 + n1 * 0.9 + n2 * 0.4
    z = max(z, z_ne_head * ne_headland - 3.4 * (1.0 - ne_headland))
    # Iconic NE spire rock peak terrain base (smooth broad ridge supporting monolithic spire, ref 04 & 05)
    peak_m = box_mask(wx, wy, -10.0, 16.0, 84.0, 118.0, feather=9.0)
    z_peak = 24.5 + smoothstep(84.0, 118.0, wy) * 9.5 + n1 * 2.0 + n2 * 0.9
    z = max(z, z_peak * peak_m - 3.4 * (1.0 - peak_m))

    # 3. East Cliff Shrine Island Promontory + Land Causeway to Overlook Stairs (Y=20..39)
    island_m = box_mask(wx, wy, 17.0, 58.0, -19.0, 34.0, feather=5.0)
    shrine_shore = box_mask(x, y, 14.5, 38.0, -10.0, 24.0, feather=3.0)
    overlook_approach = box_mask(x, y, 17.0, 27.0, 18.0, 39.5, feather=3.0)
    island_m = max(island_m, shrine_shore, overlook_approach)
    z_isl = 2.15 + smoothstep(38.0, 56.0, x) * 2.4 + smoothstep(24.0, 38.0, y) * 1.2 + n1 * 0.25
    land_m = max(box_mask(x, y, 14.0, 38.0, -10.0, 24.0, feather=3.5), overlook_approach)
    z_isl = z_isl * (1.0 - land_m) + 2.15 * land_m
    z = max(z, z_isl * island_m - 3.4 * (1.0 - island_m))

    # Keep Overlook Stairway corridor strictly below stair slope so terrain never pokes through steps
    stair_corr = box_mask(x, y, 19.2, 24.8, 38.0, 54.0, feather=1.8)
    if stair_corr > 0.01:
        t_st = max(0.0, min(1.0, (y - 38.0) / 16.0))
        stair_cap = 2.15 + (10.50 - 2.15) * t_st - 0.35
        z = min(z, z * (1.0 - stair_corr) + stair_cap * stair_corr)

    # 4. South-East Sea Cave Coastal Headland (tightened apron so cliff rocks cover entire shore)
    se_cliff = box_mask(wx, wy, 52.0, 118.0, -122.0, -52.0, feather=5.5)
    z_se = 15.0 + smoothstep(50.0, 110.0, wx) * 5.5 + n1 * 2.0 + n2 * 1.0
    cave_ch = box_mask(x, y, 50.0, 68.0, -68.0, -36.0, feather=3.5)
    z_se = z_se * (1.0 - cave_ch) - 2.0 * cave_ch
    z = max(z, z_se * se_cliff - 3.4 * (1.0 - se_cliff))

    # Ensure Central Harbour Channel stays open water
    chan_m = box_mask(x, y, -13.5, 13.5, -45.0, 44.0, feather=3.0)
    z = z * (1.0 - chan_m) + (-2.8) * chan_m

    return z


def is_cobblestone_road(x, y):
    """Return True where cobblestone village streets / quay walkways run (connected to every entrance)."""
    # Harbour quay promenade (connects Tavern, Hero Home, House 02, Arch Bridge, Piers)
    if -31.5 <= x <= -15.5 and -34.0 <= y <= 34.0:
        return True
    # Main east-west street from bridge to mansion grand stairway
    if -56.0 <= x <= -15.5 and -5.5 <= y <= 5.5:
        return True
    # Wide North Plaza connecting Main Street -> Dormitory, House 03 & Grand Stairs
    if -62.0 <= x <= -34.0 and 0.0 <= y <= 26.0:
        return True
    # Wide South Village Street (connecting Blacksmith & Houses 05..12, 15)
    if -58.5 <= x <= -41.5 and -85.0 <= y <= 26.0:
        return True
    # Cross walkways connecting Harbour Quay to Main Street & South Street
    if -42.5 <= x <= -28.0 and -28.0 <= y <= -20.0:
        return True
    # East Harbour Bridge -> Cliff Shrine & North-East Overlook Stairs Approach
    if 14.5 <= x <= 21.0 and -3.0 <= y <= 3.5:
        return True
    if 15.0 <= x <= 19.0 and 3.5 <= y <= 26.0:
        return True
    if 18.0 <= x <= 25.0 and 24.0 <= y <= 39.0:
        return True
    # North-East Overlook Cottage Plaza
    if 16.0 <= x <= 38.0 and 54.0 <= y <= 67.0:
        return True
    return False


def build_280m_terrain_and_water(col, mats):
    """Generate the 280m x 280m multi-material terrain mesh + layered cliffs + foaming waterfall."""
    N = 224
    half = 140.0
    step = (2.0 * half) / N

    bm = bmesh.new()
    grid = []
    for i in range(N + 1):
        row = []
        x = -half + i * step
        for j in range(N + 1):
            y = -half + j * step
            z = terrain_height(x, y)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    # Material slots: 0=grass, 1=cliff, 2=sand, 3=stone(cobble)
    face_grid = [[None] * N for _ in range(N)]
    steep_grid = [[False] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            v00, v10 = grid[i][j], grid[i + 1][j]
            v11, v01 = grid[i + 1][j + 1], grid[i][j + 1]
            f = bm.faces.new([v00, v10, v11, v01])
            f.normal_update()
            face_grid[i][j] = f
            cx = (v00.co.x + v11.co.x) * 0.5
            cy = (v00.co.y + v11.co.y) * 0.5
            cz = (v00.co.z + v10.co.z + v11.co.z + v01.co.z) * 0.25
            nz = f.normal.z
            if is_cobblestone_road(cx, cy) and cz > 0.9:
                f.material_index = 3
            elif cz < 0.75:
                f.material_index = 2
            elif nz < 0.76 or (cz > 3.5 and nz < 0.83) or (cz > 14.0 and nz < 0.88):
                f.material_index = 1
                steep_grid[i][j] = True
            else:
                f.material_index = 0

    # Eliminate sawtooth green triangles along steep diagonal cliff rims (3-pass neighbor cleanup)
    for _pass in range(3):
        to_cliff = []
        for i in range(1, N - 1):
            for j in range(1, N - 1):
                f = face_grid[i][j]
                if f.material_index == 0:
                    n_steep = (
                        steep_grid[i - 1][j] + steep_grid[i + 1][j]
                        + steep_grid[i][j - 1] + steep_grid[i][j + 1]
                    )
                    if (f.normal.z < 0.90 and n_steep >= 2) or n_steep >= 3:
                        to_cliff.append((i, j))
        for i, j in to_cliff:
            face_grid[i][j].material_index = 1
            steep_grid[i][j] = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if f.material_index != 1 or az >= 0.72:
                loop[uv_layer].uv = (co.x * 0.14, co.y * 0.14)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * 0.065, co.z * 0.065)
            else:
                loop[uv_layer].uv = (co.x * 0.065, co.z * 0.065)

    mesh = bpy.data.meshes.new("Zone01_Terrain_280m")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj_terrain = bpy.data.objects.new("Zone01_Terrain_280m", mesh)
    col.objects.link(obj_terrain)
    obj_terrain.data.materials.append(mats["grass"])
    obj_terrain.data.materials.append(mats["cliff"])
    obj_terrain.data.materials.append(mats["sand"])
    obj_terrain.data.materials.append(mats["stone"])

    # Load clean Stylized Nature Pack library (Quaternius + Stylized Cliff/Plateau Modules)
    stylized_lib = load_stylized_nature_library(
        STYLIZED_DIR,
        cliff_mat=mats["cliff"],
        distant_mat=mats["distant_mountain"],
    )

    # 1. Sea Cave Headland & Stylized Open Arch (X=59, Y=-55, ref 13)
    seacave_specs = [
        ("rock_arch_01", (59.0, -56.5, -1.2), (22.0, 14.0, 15.8), (0.0, 0.0, 4.0)),
        ("cliff_wall_01", (50.0, -54.0, -1.2), (10.0, 12.0, 14.5), (0.0, 0.0, 78.0)),
        ("cliff_wall_01", (68.0, -54.0, -1.2), (10.0, 12.0, 14.5), (0.0, 0.0, -78.0)),
        ("cliff_terrace_01", (59.0, -68.5, -1.0), (22.0, 13.0, 16.5), (0.0, 0.0, 0.0)),
    ]
    cliff_groups = []
    for sc_idx, (akey, aloc, asz, arot) in enumerate(seacave_specs):
        cobj, wmin, wmax = place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_SeaCave_CliffArch_{sc_idx+1:02d}",
            aloc, target_size=asz, rot_euler_deg=arot, mat=mats["cliff"],
        )
        cliff_groups.append((f"SeaCave_{sc_idx+1:02d}_{akey}", wmin, wmax, cobj))

    # Glowing Sea Cave Crystals inside cave mouth (ref 13)
    bm_crys = bmesh.new()
    for cx, cy, cz, h in [(54.5, -56.0, 0.8, 2.2), (63.2, -57.5, 0.9, 2.5), (59.0, -62.0, 1.2, 3.0)]:
        add_cylinder(bm_crys, (cx, cy, cz), (cx, cy, cz + h), 0.55, 0.08, segments=5)
    finish_bmesh(bm_crys, "Zone01_SeaCave_Runes", col, mat=mats["seal_rune"])

    # Expanded Ocean Surface (16x16 inner harbour + 1060m horizon skirt) + Upper Plunge Pools
    bm_water = bmesh.new()
    wn = 16
    whalf = 140.0
    wstep = (2.0 * whalf) / wn
    wgrid = []
    for wi in range(wn + 1):
        wrow = []
        wx = -whalf + wi * wstep
        for wj in range(wn + 1):
            wy = -whalf + wj * wstep
            wrow.append(bm_water.verts.new((wx, wy, 0.0)))
        wgrid.append(wrow)
    for wi in range(wn):
        for wj in range(wn):
            bm_water.faces.new([wgrid[wi][wj], wgrid[wi + 1][wj], wgrid[wi + 1][wj + 1], wgrid[wi][wj + 1]])

    for ox0, ox1, oy0, oy1 in [
        (140.0, 680.0, -680.0, 680.0),
        (-680.0, -140.0, -680.0, 680.0),
        (-140.0, 140.0, 140.0, 680.0),
        (-140.0, 140.0, -680.0, -140.0),
    ]:
        ov0 = bm_water.verts.new((ox0, oy0, 0.0))
        ov1 = bm_water.verts.new((ox1, oy0, 0.0))
        ov2 = bm_water.verts.new((ox1, oy1, 0.0))
        ov3 = bm_water.verts.new((ox0, oy1, 0.0))
        bm_water.faces.new([ov0, ov1, ov2, ov3])

    # Mid waterfall basin at Z=11.35m & upper river gorge at Z=24.75m (tucked cleanly inside gorge cliffs)
    add_box(bm_water, (-28.0, 64.5, 11.35), (20.0, 21.0, 0.5))
    add_box(bm_water, (-28.0, 99.0, 24.75), (15.0, 26.0, 0.5))
    finish_bmesh(bm_water, "Zone01_Water_Ref", col, mat=mats["water_ref"], uv_scale=0.06)

    # 2. True Two-Tier Cascading Anime Waterfall (ref 04) + Churning Plunge Foam Rings
    bm_wf = bmesh.new()
    add_anime_waterfall_cascade(bm_wf, (-31.6, 86.2, 25.05), (-31.8, 74.5, 11.25), 6.2, 7.6, lip_out=1.6, segs_u=16, segs_v=18, stream_ripples=4.0)
    add_anime_waterfall_cascade(bm_wf, (-24.4, 86.2, 25.05), (-24.2, 74.5, 11.25), 6.2, 7.6, lip_out=1.6, segs_u=16, segs_v=18, stream_ripples=4.0)
    add_anime_waterfall_cascade(bm_wf, (-32.4, 54.0, 11.50), (-32.6, 46.2, -0.15), 7.2, 8.6, lip_out=1.25, segs_u=16, segs_v=16, stream_ripples=5.0)
    add_anime_waterfall_cascade(bm_wf, (-23.6, 54.0, 11.50), (-23.4, 46.2, -0.15), 7.2, 8.6, lip_out=1.25, segs_u=16, segs_v=16, stream_ripples=5.0)
    finish_bmesh(bm_wf, "Zone01_Waterfall_Ref", col, mat=mats["waterfall_ref"], smooth=True, skip_uv=True)

    bm_foam = bmesh.new()
    add_plunge_foam_ring(bm_foam, (-31.8, 74.2, 11.48), 5.6, 4.0)
    add_plunge_foam_ring(bm_foam, (-24.2, 74.2, 11.48), 5.6, 4.0)
    add_plunge_foam_ring(bm_foam, (-28.0, 73.6, 11.44), 9.6, 5.2)
    add_plunge_foam_ring(bm_foam, (-32.6, 45.8, 0.14), 6.4, 4.4)
    add_plunge_foam_ring(bm_foam, (-23.4, 45.8, 0.14), 6.4, 4.4)
    add_plunge_foam_ring(bm_foam, (-28.0, 45.2, 0.10), 11.0, 5.8)
    finish_bmesh(bm_foam, "Zone01_Waterfall_Foam", col, mat=mats["waterfall_foam"], smooth=True, skip_uv=True)

    # 3. Stylized Faceted Cliffs, Flat-Top Plateau Monoliths & Coastal Slabs
    near_cliff_specs = [
        # --- NW Towering Cliff Amphitheater (Left of Waterfall, flat grassy plateau tops!) ---
        ("cliff_terrace_01", (-53.0, 58.0, 1.5), (26.0, 16.0, 25.5), (0.0, 0.0, 12.0)),
        ("cliff_monolith_01", (-58.0, 80.0, 3.5), (24.0, 20.0, 35.0), (0.0, 0.0, -10.0)),
        ("cliff_terrace_01", (-75.0, 72.0, 5.0), (26.0, 18.0, 29.0), (0.0, 0.0, 22.0)),
        ("cliff_wall_02", (-87.0, 53.0, 4.0), (26.0, 18.0, 27.0), (0.0, 0.0, 34.0)),
        ("cliff_wall_01", (-41.5, 81.5, 10.5), (12.0, 11.0, 23.0), (0.0, 0.0, 18.0)),
        ("cliff_wall_01", (-14.5, 81.5, 10.5), (12.0, 11.0, 23.0), (0.0, 0.0, -18.0)),
        ("cliff_wall_02", (-41.0, 52.5, -0.5), (12.5, 10.0, 13.8), (0.0, 0.0, 12.0)),
        ("cliff_wall_02", (-14.8, 52.5, -0.5), (12.5, 10.0, 13.8), (0.0, 0.0, -14.0)),
        ("cliff_wall_01", (-6.2, 67.5, 1.5), (12.0, 10.0, 16.5), (0.0, 0.0, 24.0)),
        ("cliff_wall_02", (-2.0, 79.0, 4.0), (14.0, 12.0, 20.5), (0.0, 0.0, -20.0)),
        # --- Waterfall Gorge Crest, Mid-Tier Divider & Framing Pillars ---
        ("q_rock_03", (-28.0, 84.5, 20.2), (5.0, 5.2, 6.2), (0.0, 0.0, 8.0)),
        ("q_rock_01", (-28.0, 53.0, 3.8), (5.4, 4.8, 7.0), (0.0, 0.0, -10.0)),
        ("cliff_wall_01", (-37.5, 83.5, 10.5), (6.4, 6.0, 18.5), (0.0, 0.0, 24.0)),
        ("cliff_wall_01", (-18.5, 83.5, 10.5), (6.4, 6.0, 18.5), (0.0, 0.0, -22.0)),
        ("cliff_wall_02", (-37.2, 51.5, -0.6), (6.2, 6.0, 13.6), (0.0, 0.0, 28.0)),
        ("cliff_wall_02", (-18.8, 51.5, -0.6), (6.2, 6.0, 13.6), (0.0, 0.0, -26.0)),
        # --- Iconic NE Towering Mountain Spire Behind Waterfall (flat grassy top for trees!) ---
        ("cliff_monolith_01", (0.0, 101.0, 9.5), (28.0, 24.0, 38.0), (0.0, 0.0, 14.0)),
        ("cliff_terrace_01", (-11.5, 93.0, 9.5), (20.0, 14.0, 25.0), (0.0, 0.0, -18.0)),
        ("cliff_terrace_01", (12.5, 92.0, 8.5), (20.0, 14.0, 23.0), (0.0, 0.0, 26.0)),
        ("cliff_monolith_01", (4.0, 117.0, 13.0), (30.0, 24.0, 34.0), (0.0, 0.0, -10.0)),
        # --- NE Overlook Cliffs & Bay-Facing Stratified Cliff Wall ---
        ("cliff_wall_01", (-4.5, 48.0, -0.8), (18.0, 9.5, 12.2), (0.0, 0.0, 4.0)),
        ("cliff_wall_01", (8.5, 45.5, -0.8), (16.5, 9.0, 11.6), (0.0, 0.0, 10.0)),
        ("cliff_terrace_01", (-6.0, 62.0, 7.5), (16.0, 10.0, 11.5), (0.0, 0.0, 16.0)),
        ("cliff_terrace_01", (3.5, 62.0, 6.2), (14.5, 9.5, 11.2), (0.0, 0.0, -18.0)),
        ("cliff_wall_02", (-6.0, 56.0, 1.5), (14.5, 10.5, 13.5), (0.0, 0.0, -12.0)),
        ("cliff_wall_02", (4.5, 56.0, 0.4), (11.5, 9.0, 12.2), (0.0, 0.0, 18.0)),
        ("cliff_wall_01", (36.5, 44.5, -0.8), (14.5, 8.5, 11.2), (0.0, 0.0, -14.0)),
        ("cliff_terrace_01", (57.0, 45.5, -1.2), (24.0, 12.0, 12.5), (0.0, 0.0, -16.0)),
        ("cliff_terrace_01", (57.0, 59.0, -0.8), (22.0, 13.0, 13.8), (0.0, 0.0, -28.0)),
        ("cliff_monolith_01", (58.0, 85.0, 2.5), (22.0, 17.0, 22.0), (0.0, 0.0, -22.0)),
        ("cliff_wall_02", (76.0, 68.0, 0.0), (22.0, 13.0, 15.0), (0.0, 0.0, -56.0)),
        # --- East Cliff Shrine Island Sheer Sea Cliffs (clear of Shrine X[19..38], Y[-2..18]) ---
        ("coastal_slab_01", (24.5, -16.5, -1.6), (13.0, 6.5, 7.6), (0.0, 0.0, 8.0)),
        ("coastal_slab_01", (40.0, -17.2, -1.6), (15.0, 7.0, 8.4), (0.0, 0.0, -14.0)),
        ("cliff_wall_01", (52.5, -13.5, -1.6), (10.5, 7.8, 9.6), (0.0, 0.0, 38.0)),
        ("cliff_terrace_01", (56.5, 6.5, -1.6), (18.5, 9.5, 11.0), (0.0, 0.0, 92.0)),
        ("coastal_slab_01", (51.5, 29.0, -1.6), (15.5, 7.8, 9.4), (0.0, 0.0, 68.0)),
        # --- West Mansion Cliff Amphitheater & SW Rim ---
        ("cliff_monolith_01", (-124.0, 8.0, 5.5), (26.0, 19.0, 28.0), (0.0, 0.0, 90.0)),
        ("cliff_terrace_01", (-124.0, -14.0, 5.5), (24.0, 18.0, 25.0), (0.0, 0.0, 76.0)),
        ("cliff_terrace_01", (-124.0, 32.0, 5.5), (24.0, 18.0, 27.0), (0.0, 0.0, 104.0)),
        ("cliff_wall_02", (-108.0, -34.0, 3.5), (24.0, 13.5, 22.0), (0.0, 0.0, 56.0)),
        ("cliff_wall_02", (-106.0, 52.0, 5.5), (24.0, 14.0, 26.0), (0.0, 0.0, 124.0)),
        ("cliff_wall_01", (-94.0, -53.0, 1.5), (22.0, 16.0, 20.0), (0.0, 0.0, 48.0)),
        ("cliff_terrace_01", (-88.0, -90.0, 0.5), (22.0, 13.0, 15.0), (0.0, 0.0, 152.0)),
        ("coastal_slab_01", (-68.0, -104.0, 0.0), (24.0, 12.5, 11.5), (0.0, 0.0, 166.0)),
        ("coastal_slab_01", (-48.0, -106.0, -0.4), (20.0, 10.5, 9.2), (0.0, 0.0, -170.0)),
        # --- SE Sea Cave Headland NW/West Faces & Backing Cliffs ---
        ("cliff_wall_01", (47.5, -51.5, -1.2), (14.0, 10.0, 12.8), (0.0, 0.0, -48.0)),
        ("cliff_terrace_01", (76.0, -49.5, -1.2), (22.0, 12.0, 15.0), (0.0, 0.0, -35.0)),
        ("cliff_wall_02", (46.0, -64.0, -1.2), (16.0, 9.5, 13.5), (0.0, 0.0, -92.0)),
        ("cliff_wall_02", (46.0, -82.0, -1.2), (20.0, 10.5, 16.0), (0.0, 0.0, -96.0)),
        ("cliff_monolith_01", (79.0, -64.0, -0.5), (22.0, 18.0, 21.0), (0.0, 0.0, -68.0)),
        ("cliff_monolith_01", (82.0, -90.0, 1.5), (24.0, 20.0, 24.0), (0.0, 0.0, -44.0)),
        ("cliff_terrace_01", (56.0, -92.0, -0.5), (24.0, 14.0, 17.5), (0.0, 0.0, 168.0)),
    ]
    for c_idx, (akey, aloc, asz, arot) in enumerate(near_cliff_specs):
        cobj, wmin, wmax = place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_Cliff_Massif_{c_idx+1:02d}",
            aloc, target_size=asz, rot_euler_deg=arot, mat=mats["cliff"],
        )
        cliff_groups.append((f"CliffMassif_{c_idx+1:02d}_{akey}", wmin, wmax, cobj))

    # 4. Stylized Coastal Surf, Plunge-Pool & Shoreline Boulders (Quaternius stylized rocks)
    boulder_specs = [
        ("q_rock_01", (11.5, -10.5, -0.35), (3.6, 4.4, 2.3), (4.0, -3.0, 24.0)),
        ("q_rock_02", (17.0, -16.0, -0.30), (3.8, 3.6, 2.5), (-5.0, 4.0, -18.0)),
        ("q_rock_03", (26.5, -20.5, -0.35), (4.2, 4.6, 2.5), (3.0, 2.0, 35.0)),
        ("q_slab_01", (33.5, -21.5, -0.35), (3.4, 4.0, 2.1), (-4.0, 5.0, 10.0)),
        ("q_rock_01", (41.0, -22.0, -0.35), (3.8, 3.8, 2.2), (2.0, -6.0, -32.0)),
        ("q_rock_02", (50.5, -19.0, -0.35), (3.6, 4.6, 2.3), (-3.0, 3.0, 14.0)),
        ("q_rock_03", (60.0, -4.5, -0.35), (3.4, 4.2, 2.0), (5.0, -4.0, 52.0)),
        ("q_rock_01", (60.5, 15.0, -0.35), (3.2, 4.0, 1.9), (-4.0, 2.0, -25.0)),
        ("q_rock_02", (54.5, 24.5, -0.30), (3.0, 3.0, 1.8), (3.0, -3.0, 18.0)),
        ("q_slab_01", (5.0, -8.5, -0.65), (2.4, 3.0, 1.3), (6.0, -4.0, 12.0)),
        ("q_slab_01", (-6.0, -7.5, -0.65), (2.2, 2.8, 1.2), (-5.0, 4.0, -40.0)),
        ("q_rock_02", (10.5, 13.5, -0.45), (2.6, 3.4, 1.4), (4.0, 3.0, 28.0)),
        ("q_slab_01", (7.5, 23.5, -0.55), (2.4, 3.0, 1.2), (-4.0, -3.0, -15.0)),
        ("q_rock_03", (10.5, 31.0, -0.25), (2.8, 3.4, 1.6), (2.0, 4.0, 44.0)),
        ("q_rock_01", (-15.0, 39.5, -0.20), (3.6, 4.4, 2.1), (-3.0, 4.0, -22.0)),
        ("q_rock_02", (-37.5, 40.5, -0.15), (3.6, 3.5, 2.2), (4.0, -3.0, 16.0)),
        ("q_rock_03", (-4.5, 40.2, -0.20), (3.4, 4.0, 1.8), (-4.0, 2.0, -35.0)),
        ("q_rock_01", (-16.0, 37.5, 0.35), (3.0, 3.0, 1.7), (2.0, -2.0, 8.0)),
        ("q_rock_02", (-16.0, -38.0, 0.35), (3.2, 3.6, 1.9), (-3.0, 3.0, -18.0)),
        ("q_rock_03", (-35.5, 65.5, 11.0), (3.2, 3.0, 1.9), (4.0, -4.0, 28.0)),
        ("q_rock_01", (-20.5, 66.0, 11.0), (3.2, 3.6, 1.8), (-4.0, 3.0, -26.0)),
        ("q_slab_01", (-22.5, 41.2, -0.25), (2.6, 3.2, 1.4), (5.0, -3.0, 14.0)),
        ("q_slab_01", (-33.8, 41.5, -0.25), (2.6, 3.2, 1.4), (-5.0, 3.0, -18.0)),
        ("q_rock_02", (35.5, 37.5, -0.25), (3.0, 3.8, 1.7), (3.0, -4.0, 20.0)),
        ("q_rock_01", (47.5, 36.0, -0.35), (3.4, 4.2, 1.9), (-4.0, 3.0, -28.0)),
        ("q_rock_03", (66.0, 34.5, -0.35), (3.6, 4.4, 2.0), (4.0, 2.0, 14.0)),
        ("q_rock_02", (82.0, 40.0, -0.45), (3.8, 3.6, 2.2), (-5.0, -3.0, -42.0)),
        ("q_rock_01", (46.0, -45.5, -0.20), (3.2, 3.2, 1.9), (3.0, -3.0, 32.0)),
        ("q_rock_03", (48.5, -55.0, -0.30), (2.8, 3.4, 1.7), (-4.0, 2.0, -14.0)),
        ("q_rock_01", (69.0, -45.5, -0.25), (3.4, 4.2, 2.0), (4.0, 3.0, -26.0)),
        ("q_rock_02", (72.0, -56.5, -0.15), (3.2, 4.0, 1.9), (-3.0, -4.0, 45.0)),
        ("q_rock_03", (-74.0, -90.0, 1.7), (3.4, 4.0, 1.8), (2.0, -3.0, 18.0)),
        ("q_rock_01", (-62.5, -94.5, 1.5), (3.0, 3.0, 1.6), (-3.0, 2.0, -24.0)),
        ("q_rock_02", (-46.0, -96.0, 1.3), (3.2, 3.6, 1.6), (3.0, 3.0, 36.0)),
        ("q_slab_01", (-26.0, -73.0, 1.4), (2.8, 3.4, 1.5), (-2.0, -4.0, -12.0)),
        ("q_rock_01", (-75.5, -42.0, 3.2), (3.2, 3.0, 1.8), (4.0, -2.0, 22.0)),
        ("q_rock_02", (-75.5, 38.0, 3.6), (3.4, 4.2, 1.9), (-3.0, 4.0, -30.0)),
        ("q_rock_03", (10.5, 65.5, 8.1), (2.8, 3.6, 1.6), (2.0, -3.0, 15.0)),
        ("q_rock_01", (43.5, 61.5, 8.0), (3.0, 3.0, 1.7), (-3.0, 2.0, -20.0)),
    ]
    for b_idx, (akey, aloc, asz, arot) in enumerate(boulder_specs):
        bx, by, bz = aloc
        try:
            gz_here = terrain_height(bx, by)
            bz_fixed = min(bz, gz_here - asz[2] * 0.22)
        except Exception:
            bz_fixed = bz - 0.45
        bobj, wmin, wmax = place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_Small_Boulder_{b_idx+1:02d}",
            (bx, by, bz_fixed), target_size=asz, rot_euler_deg=arot, mat=mats["cliff"],
        )
        cliff_groups.append((f"Boulder_{b_idx+1:02d}_{akey}", wmin, wmax, bobj))

    build_distant_horizon(col, mats, stylized_lib)
    return obj_terrain, cliff_groups, stylized_lib


def build_distant_horizon(col, mats, stylized_lib):
    """
    Build 360-degree stylized distant mountain silhouettes & cliffed sea islands
    using ultra-low-poly stylized peaks/ridges seated underwater.
    """
    island_specs = [
        ("distant_ridge_01", (190.0, 130.0, -5.5), (118.0, 68.0, 28.0), (0.0, 0.0, 32.0)),
        ("distant_peak_01", (184.0, 136.0, -4.5), (62.0, 44.0, 42.0), (0.0, 0.0, -135.0)),
        ("distant_ridge_01", (252.0, 42.0, -5.5), (100.0, 58.0, 24.0), (0.0, 0.0, -18.0)),
        ("distant_peak_01", (248.0, 46.0, -4.5), (52.0, 38.0, 34.0), (0.0, 0.0, -100.0)),
        ("distant_ridge_01", (228.0, -38.0, -5.5), (106.0, 62.0, 26.0), (0.0, 0.0, 28.0)),
        ("distant_peak_01", (224.0, -34.0, -4.5), (54.0, 40.0, 36.0), (0.0, 0.0, -78.0)),
        ("distant_ridge_01", (188.0, -142.0, -5.5), (96.0, 58.0, 24.0), (0.0, 0.0, 118.0)),
        ("distant_peak_01", (42.0, -222.0, -5.0), (82.0, 56.0, 34.0), (0.0, 0.0, 168.0)),
        ("distant_ridge_01", (-125.0, -208.0, -5.5), (98.0, 60.0, 24.0), (0.0, 0.0, 145.0)),
        ("distant_peak_01", (98.0, 162.0, -5.0), (66.0, 48.0, 34.0), (0.0, 0.0, -32.0)),
        ("distant_peak_01", (-102.0, 164.0, -5.0), (72.0, 52.0, 38.0), (0.0, 0.0, 32.0)),
    ]
    for idx, (akey, aloc, asz, arot) in enumerate(island_specs):
        place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_Distant_Island_{idx+1:02d}",
            aloc, target_size=asz, rot_euler_deg=arot, mat=mats["distant_ridge"],
        )

    coastal_ring = [
        (355.0, 35.0, 40.0, 155.0), (330.0, 165.0, 46.0, 165.0), (255.0, 275.0, 42.0, 155.0),
        (130.0, 340.0, 48.0, 165.0), (-20.0, 350.0, 52.0, 170.0), (-165.0, 315.0, 44.0, 160.0),
        (-285.0, 220.0, 42.0, 155.0), (-345.0, 80.0, 48.0, 165.0), (-340.0, -80.0, 44.0, 160.0),
        (-270.0, -225.0, 40.0, 155.0), (-145.0, -325.0, 38.0, 150.0), (15.0, -350.0, 42.0, 155.0),
        (175.0, -310.0, 38.0, 150.0), (305.0, -195.0, 42.0, 155.0), (360.0, -70.0, 40.0, 155.0),
    ]
    for idx, (mx, my, mh, mw) in enumerate(coastal_ring):
        yaw = math.degrees(math.atan2(-mx, my))
        akey = "distant_ridge_01" if idx % 2 == 0 else "distant_peak_01"
        place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_Distant_Coastal_{idx+1:02d}",
            (mx, my, -9.0), target_size=(mw, mw * 0.56, mh), rot_euler_deg=(0.0, 0.0, yaw),
            mat=mats["distant_ridge"],
        )

    far_ring = [
        (510.0, 60.0, 52.0, 195.0), (460.0, 235.0, 58.0, 205.0), (350.0, 380.0, 54.0, 200.0),
        (195.0, 475.0, 62.0, 210.0), (15.0, 515.0, 66.0, 215.0), (-165.0, 490.0, 56.0, 205.0),
        (-330.0, 400.0, 52.0, 195.0), (-455.0, 255.0, 60.0, 210.0), (-515.0, 85.0, 58.0, 205.0),
        (-510.0, -100.0, 50.0, 195.0), (-435.0, -275.0, 54.0, 200.0), (-290.0, -420.0, 48.0, 190.0),
        (-110.0, -500.0, 50.0, 195.0), (80.0, -505.0, 54.0, 200.0), (255.0, -440.0, 48.0, 190.0),
        (415.0, -320.0, 52.0, 195.0), (505.0, -150.0, 50.0, 190.0),
    ]
    for idx, (mx, my, mh, mw) in enumerate(far_ring):
        yaw = math.degrees(math.atan2(-mx, my))
        akey = "distant_ridge_01" if idx % 2 == 0 else "distant_peak_01"
        place_stylized_asset(
            col, stylized_lib, akey, f"Zone01_Distant_Horizon_{idx+1:02d}",
            (mx, my, -13.0), target_size=(mw, mw * 0.62, mh), rot_euler_deg=(0.0, 0.0, yaw),
            mat=mats["distant_mountain"],
        )

def build_grand_terrain_stairs(col, mats):
    """Connect town streets -> Sect Mansion plateau (Z=9.5m), Overlook & South Pier with smooth RampCols."""
    bm_stone = bmesh.new()
    bm_wood = bmesh.new()
    bm_glow = bmesh.new()
    bm_ramp = bmesh.new()

    # Grand Stairway from Town Plaza (X=-53, Y=8, Z=2.50m) up to Sect Mansion Gate (X=-68, Y=8, Z=9.50m)
    add_stairs(bm_stone, (-53.0, 8.0, 2.50), 6.4, 15.0, 7.00, 20, direction="-X", bm_ramp=bm_ramp)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (-60.5, 8.0 + side * 3.55, 6.0), (15.6, 0.65, 3.4), (0, 0.435, 0))
        # Stone retaining terrace walls flanking the grand stairway (ref 07)
        add_box(bm_stone, (-65.5, 8.0 + side * 12.5, 6.0), (5.5, 16.0, 7.2))
        add_stone_lantern(bm_stone, bm_glow, (-52.2, 8.0 + side * 3.8, 2.50), scale=1.0)
        add_stone_lantern(bm_stone, bm_glow, (-67.8, 8.0 + side * 3.8, 9.50), scale=1.0)

    # Stone Stairway up to North-East Waterfall Overlook (X=22, Y=38..54, Z=2.15 -> 10.50m)
    ov_z0 = terrain_height(22.0, 38.0)
    add_stairs(bm_stone, (22.0, 38.0, ov_z0), 4.4, 16.0, 10.50 - ov_z0, 20, direction="+Y", bm_ramp=bm_ramp)
    # Continuous sloped masonry foundation strictly UNDERNEATH the Overlook steps down to Z=-1.5m
    ov_hw = 2.20
    f_pts = [
        (22.0 - ov_hw, 38.0, -1.5), (22.0 + ov_hw, 38.0, -1.5),
        (22.0 + ov_hw, 54.0, -1.5), (22.0 - ov_hw, 54.0, -1.5),
        (22.0 - ov_hw, 38.0, ov_z0 - 0.12), (22.0 + ov_hw, 38.0, ov_z0 - 0.12),
        (22.0 + ov_hw, 54.0, 10.50 - 0.12), (22.0 - ov_hw, 54.0, 10.50 - 0.12),
    ]
    fv = [bm_stone.verts.new(p) for p in f_pts]
    for quad in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm_stone.faces.new([fv[q] for q in quad])
    ov_slope = math.atan2(10.50 - ov_z0, 16.0)
    for side in (-1.0, 1.0):
        add_box(bm_stone, (22.0 + side * 2.45, 46.0, 0.5 * (ov_z0 + 10.50) - 0.8), (0.58, 16.4, 3.2), (ov_slope, 0, 0))
        add_stone_lantern(bm_stone, bm_glow, (22.0 + side * 2.5, 37.8, ov_z0), scale=0.95)
        add_stone_lantern(bm_stone, bm_glow, (22.0 + side * 2.5, 54.4, 10.50), scale=0.95)

    # South Boat Pier approach steps from quay (Z=1.65m) down to pier deck (Z=1.05m) + RampCol
    add_stairs(bm_stone, (-15.0, -24.0, 1.05), 3.4, 2.4, 0.60, 4, direction="-X", bm_ramp=bm_ramp)

    # Wooden railings along Overlook cliff edge & Town quay edge (ref 01 & 04!)
    for rx0, rx1, ry in [(14.5, 19.2, 54.5), (24.8, 39.5, 54.5)]:
        rz = 10.50
        add_box(bm_wood, (0.5 * (rx0 + rx1), ry, rz + 0.85), (rx1 - rx0, 0.10, 0.10))
        add_box(bm_wood, (0.5 * (rx0 + rx1), ry, rz + 0.45), (rx1 - rx0, 0.08, 0.08))
        n_p = max(2, int((rx1 - rx0) / 1.6))
        for k in range(n_p + 1):
            px = rx0 + (rx1 - rx0) * (k / n_p)
            add_box(bm_wood, (px, ry, rz + 0.48), (0.12, 0.12, 0.96))

    for ry0, ry1 in [(-31.0, -5.0), (5.0, 31.0)]:
        rx = -15.6
        rz = 1.65
        if ry0 < 0:
            # South quay railing with gap at South Boat Pier (-26..-22)
            for sa, sb in [(-31.0, -26.2), (-21.8, -5.0)]:
                add_box(bm_wood, (rx, 0.5 * (sa + sb), rz + 0.82), (0.10, sb - sa, 0.10))
                n_p = max(2, int((sb - sa) / 2.2))
                for k in range(n_p + 1):
                    py = sa + (sb - sa) * (k / n_p)
                    add_box(bm_wood, (rx, py, rz + 0.45), (0.12, 0.12, 0.90))

    finish_bmesh(bm_stone, "Zone01_Grand_Stairs", col, mat=mats["stone"])
    finish_bmesh(bm_wood, "Zone01_Terrace_Railings", col, mat=mats["wood_dark"])
    finish_bmesh(bm_glow, "Zone01_Stair_Lanterns", col, mat=mats["lantern_glow"])
    finish_bmesh(bm_ramp, "Zone01_Stairs_RampCol", col, mat=mats["ramp_col"], hide_render=True)


def export_collection_glb(col_name, filepath):
    col = bpy.data.collections[col_name]
    bpy.ops.object.select_all(action="DESELECT")
    tris = 0
    for obj in col.objects:
        obj.select_set(True)
        if obj.type == "MESH":
            for p in obj.data.polygons:
                tris += max(1, len(p.vertices) - 2)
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
    print(f"[EXPORT GLB] {os.path.basename(filepath)} -> objects={len(col.objects)}, tris={tris}")


def export_hierarchy_glb(root_obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    objs = [root_obj] + list(root_obj.children_recursive)
    tris = 0
    for o in objs:
        o.select_set(True)
        if o.type == "MESH":
            for p in o.data.polygons:
                tris += max(1, len(p.vertices) - 2)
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
    print(f"[EXPORT INTERIOR] {os.path.basename(filepath)} -> tris={tris}")


def setup_sunlit_sky_and_lighting(col):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("AnimeSunlitWorld")
    scene.world = world
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky_path = os.path.join(PROJECT_ROOT, "godot_project", "assets", "textures", "polyhaven", "kloofendal_48d_partly_cloudy_puresky_2k.jpg")
    if os.path.exists(sky_path):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(sky_path, check_existing=True)
        bg.inputs["Strength"].default_value = 1.05
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "HOSEK_WILKIE"
        sky.sun_elevation = math.radians(38)
        sky.sun_rotation = math.radians(135)
        sky.turbidity = 2.2
        bg.inputs["Strength"].default_value = 0.85
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new("Sun_GoldenDay", type="SUN")
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.96, 0.88)
    sun_data.angle = math.radians(1.8)
    sun = bpy.data.objects.new("Sun_GoldenDay", sun_data)
    sun.rotation_euler = (math.radians(50), math.radians(18), math.radians(-42))
    col.objects.link(sun)


def create_camera(name, col, loc, target, lens=30.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.type = "PERSP"
    cam_data.lens = lens
    cam_data.clip_end = 1200.0
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam)
    return cam


def render_four_angles(cam_specs, out_path=FINAL_RENDER, labels=None):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"

    tmp_dir = "/tmp/zone01_full_renders"
    os.makedirs(tmp_dir, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)

    if labels is None:
        labels = [
            "1. AERIAL ISOMETRIC (280x280m)",
            "2. HARBOUR EYE-LEVEL",
            "3. VILLAGE STREET EYE-LEVEL",
            "4. UPPER CLIFF SHRINE VIEW",
        ]

    paths = []
    for label, cam, fname in cam_specs:
        out_p = os.path.join(tmp_dir, fname)
        scene.camera = cam
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        paths.append(out_p)
        print(f"[RENDER] {label} -> {out_p}")

    cmd = [
        "ffmpeg", "-y",
        "-i", paths[0], "-i", paths[1], "-i", paths[2], "-i", paths[3],
        "-filter_complex",
        (
            f"[0:v]drawtext=text='{labels[0]}':x=16:y=16:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[v0];"
            f"[1:v]drawtext=text='{labels[1]}':x=16:y=16:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[v1];"
            f"[2:v]drawtext=text='{labels[2]}':x=16:y=16:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[v2];"
            f"[3:v]drawtext=text='{labels[3]}':x=16:y=16:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=6[v3];"
            "[v0][v1]hstack=inputs=2[top];[v2][v3]hstack=inputs=2[bot];[top][bot]vstack=inputs=2[out]"
        ),
        "-map", "[out]",
        out_path,
    ]
    subprocess.run(cmd, check=True)
    print(f"[DONE] Saved 4-angle check to {out_path}")


def _world_aabb(obj):
    """Compute world-space (min_vec, max_vec) of a mesh object using its local bound_box."""
    bpy.context.view_layer.update()
    pts = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def _aabb_overlap_3d(a_min, a_max, b_min, b_max, margin=0.25):
    return (
        a_min.x - margin < b_max.x and a_max.x + margin > b_min.x
        and a_min.y - margin < b_max.y and a_max.y + margin > b_min.y
        and a_min.z - margin < b_max.z and a_max.z + margin > b_min.z
    )


def _raycast_ground_and_cliffs(x, y, terrain_obj, cliff_objs, z_start=120.0):
    """Raycast straight down at (x, y) against terrain and stylized cliffs/rocks."""
    best_z = None
    best_n = Vector((0.0, 0.0, 1.0))
    best_obj = None
    targets = [terrain_obj] + list(cliff_objs)
    for obj in targets:
        if obj is None or obj.type != "MESH":
            continue
        inv = obj.matrix_world.inverted()
        orig = inv @ Vector((x, y, z_start))
        dst = inv @ Vector((x, y, z_start - 1.0))
        ldir = (dst - orig).normalized()
        hit, loc, nrm, _ = obj.ray_cast(orig, ldir)
        if hit:
            wloc = obj.matrix_world @ loc
            wnrm = (obj.matrix_world.to_3x3() @ nrm).normalized()
            if best_z is None or wloc.z > best_z:
                best_z = wloc.z
                best_n = wnrm
                best_obj = obj
    return best_z, best_n, best_obj


def verify_all_clearances(col_world, terrain_obj, cliff_groups):
    """
    Enforce world-space AABB clearances across the entire Zone 01 map:
      1. Zero Building-vs-Building overlaps
      2. Zero Cliff/Rock-vs-Building overlaps
      3. Zero Cliff/Rock-vs-Road/Stair overlaps
      4. Zero Tree-vs-Building/Road/Stair overlaps, ZERO sideways trunk/canopy clipping
         into cliff walls, and ZERO floating bases (plateau-top trees grounded cleanly on
         flat mountain plateaus pass!).
    """
    bpy.context.view_layer.update()
    building_prefixes = (
        "Village_House_", "Town_Tea_House_Tavern", "Village_Blacksmith_Shop",
        "Sect_Leader_Mansion_Compound", "Cliff_Shrine_Building",
        "Street_Torii_", "Street_Stall_", "Harbour_Pier_And_ArchBridge",
    )

    def bldg_root_key(obj):
        p = obj
        while p.parent is not None:
            p = p.parent
        nm = p.name if p != obj else obj.name
        if nm.startswith("Street_Torii_"):
            return "_".join(nm.split("_")[:3])
        if nm.startswith("Street_Stall_"):
            return "Street_Stall"
        return nm

    bldg_boxes = []
    bldg_groups = {}
    tree_roots = {}
    for obj in col_world.objects:
        if obj.type != "MESH":
            continue
        nm = obj.name
        if "rampcol" in nm.lower():
            continue
        if nm.startswith(("Sakura_Tree_", "Green_Tree_", "Coastal_Pine_", "CliffTop_")):
            root_nm = "_".join(nm.split("_")[:-1])
            tree_roots.setdefault(root_nm, []).append(obj)
        elif nm.startswith(building_prefixes) or (obj.parent and obj.parent.name.startswith(building_prefixes)):
            bmin, bmax = _world_aabb(obj)
            bldg_boxes.append((nm, bmin, bmax))
            rkey = bldg_root_key(obj)
            if rkey not in bldg_groups:
                bldg_groups[rkey] = [bmin.copy(), bmax.copy()]
            else:
                gmin, gmax = bldg_groups[rkey]
                gmin.x = min(gmin.x, bmin.x)
                gmin.y = min(gmin.y, bmin.y)
                gmin.z = min(gmin.z, bmin.z)
                gmax.x = max(gmax.x, bmax.x)
                gmax.y = max(gmax.y, bmax.y)
                gmax.z = max(gmax.z, bmax.z)

    errors = []

    # 1. Building-vs-Building & Building-vs-Mansion-Retaining-Wall checks
    bkeys = sorted(bldg_groups.keys())
    for i in range(len(bkeys)):
        for j in range(i + 1, len(bkeys)):
            k1, k2 = bkeys[i], bkeys[j]
            if {k1, k2} == {"Cliff_Shrine_Building", "Harbour_Pier_And_ArchBridge"}:
                continue
            if _aabb_overlap_3d(*bldg_groups[k1], *bldg_groups[k2], margin=0.10):
                errors.append(f"[BLDG OVERLAP] {k1} overlaps {k2}")

    retaining_walls = [
        ("Mansion_RetainingWall_S", Vector((-68.25, -12.5, 2.4)), Vector((-62.75, 3.5, 9.6))),
        ("Mansion_RetainingWall_N", Vector((-68.25, 12.5, 2.4)), Vector((-62.75, 28.5, 9.6))),
        ("Mansion_GrandStair_Corridor", Vector((-68.3, 4.0, 2.3)), Vector((-52.5, 12.0, 11.0))),
        ("Overlook_Stair_Corridor", Vector((19.0, 37.5, 1.5)), Vector((25.0, 55.0, 12.0))),
    ]
    for rname, rmin, rmax in retaining_walls:
        for bk in bkeys:
            if bk == "Sect_Leader_Mansion_Compound" and "Mansion_" in rname:
                continue
            if _aabb_overlap_3d(*bldg_groups[bk], rmin, rmax, margin=0.25):
                errors.append(f"[BLDG-VS-WALL/STAIR] {bk} overlaps {rname}")

    # 2. Cliff/Rock-vs-Building checks
    for cname, cmin, cmax, _cobj in cliff_groups:
        for bk in bkeys:
            if bk.startswith(("Harbour_Pier", "Street_Stall")):
                continue
            if _aabb_overlap_3d(cmin, cmax, *bldg_groups[bk], margin=0.50):
                errors.append(f"[CLIFF-VS-BLDG] {cname} ({cmin.x:.1f}..{cmax.x:.1f}, {cmin.y:.1f}..{cmax.y:.1f}) overlaps {bk}")

    # 3. Cliff/Rock-vs-Road & Stairway checks
    road_corridors = [
        ("Road_Quay", Vector((-31.5, -34.0, 1.0)), Vector((-15.5, 34.0, 5.0))),
        ("Road_MainStreet", Vector((-56.0, -5.5, 1.5)), Vector((-15.5, 5.5, 6.0))),
        ("Road_NorthPlaza", Vector((-62.0, 0.0, 1.5)), Vector((-34.0, 26.0, 6.0))),
        ("Road_SouthStreet", Vector((-58.5, -85.0, 1.5)), Vector((-41.5, 26.0, 6.0))),
        ("Road_OverlookPlaza", Vector((16.0, 54.0, 9.5)), Vector((38.0, 67.0, 14.5))),
        ("Road_ShrineToOverlook", Vector((15.0, 24.0, 1.5)), Vector((25.0, 39.0, 6.0))),
    ] + retaining_walls
    for cname, cmin, cmax, _cobj in cliff_groups:
        for rname, rmin, rmax in road_corridors:
            if _aabb_overlap_3d(cmin, cmax, rmin, rmax, margin=0.25):
                errors.append(f"[CLIFF-VS-ROAD/STAIR] {cname} ({cmin.x:.1f}..{cmax.x:.1f}, {cmin.y:.1f}..{cmax.y:.1f}) blocks {rname}")

    # 4. Tree clearances: allow plateau-grounded trees on flat mountain tops, block side wall clipping & floating!
    cliff_objs = [cobj for _, _, _, cobj in cliff_groups]
    plateau_count = 0
    for root_nm, meshes in sorted(tree_roots.items()):
        is_plateau_tree = root_nm.startswith("CliffTop_")
        bark_m = next((m for m in meshes if m.name.endswith("_Bark")), meshes[0])
        tx = bark_m.parent.location.x if bark_m.parent else bark_m.location.x
        ty = bark_m.parent.location.y if bark_m.parent else bark_m.location.y
        tz = bark_m.parent.location.z if bark_m.parent else bark_m.location.z

        hit_z, hit_n, hit_obj = _raycast_ground_and_cliffs(tx, ty, terrain_obj, cliff_objs, z_start=120.0)
        if hit_z is None:
            errors.append(f"[TREE-FLOATING] {root_nm} ({tx:.1f},{ty:.1f}) has no ground beneath it")
        else:
            if abs(tz - hit_z) > 0.45:
                errors.append(f"[TREE-FLOATING] {root_nm} ({tx:.1f},{ty:.1f}) base_z={tz:.2f} vs ground_z={hit_z:.2f}")
            if hit_n.z < 0.76:
                errors.append(f"[TREE-STEEP-SLOPE] {root_nm} ({tx:.1f},{ty:.1f}) normal_z={hit_n.z:.2f} < 0.76")
            if hit_z < 1.1:
                errors.append(f"[TREE-IN-WATER] {root_nm} ({tx:.1f},{ty:.1f}, z={hit_z:.2f}) in water")

        if is_plateau_tree:
            plateau_count += 1

        for m in meshes:
            tmin, tmax = _world_aabb(m)
            for bname, bmin, bmax in bldg_boxes:
                if _aabb_overlap_3d(tmin, tmax, bmin, bmax, margin=0.35):
                    errors.append(f"[TREE-VS-BLDG] {m.name} overlaps {bname}")
            is_trunk = m.name.endswith("_Bark")
            rock_margin = 0.45 if is_trunk else 0.15
            for cname, cmin, cmax, _cobj in cliff_groups:
                if _aabb_overlap_3d(tmin, tmax, cmin, cmax, margin=rock_margin):
                    if is_plateau_tree and tmin.z >= cmax.z - 0.65:
                        continue
                    errors.append(f"[TREE-VS-ROCK] {m.name} ({tmin.x:.1f}..{tmax.x:.1f}, {tmin.y:.1f}..{tmax.y:.1f}, z={tmin.z:.1f}) clips {cname} (zmax={cmax.z:.1f})")
            if is_trunk:
                for rname, rmin, rmax in road_corridors:
                    if rmin.x - 0.8 <= tx <= rmax.x + 0.8 and rmin.y - 0.8 <= ty <= rmax.y + 0.8 and tmin.z <= rmax.z and tmax.z >= rmin.z:
                        errors.append(f"[TREE-VS-ROAD] {m.name} ({tx:.1f},{ty:.1f}) stands on {rname}")

    if errors:
        for e in errors:
            print(e)
        raise RuntimeError(f"Detected {len(errors)} layout/clearance collisions! Fix coordinates.")
    print(f"[CLEARANCE OK] Verified {len(bkeys)} buildings, {len(cliff_groups)} cliffs/boulders, {len(tree_roots)} trees ({plateau_count} on flat plateaus) -> 0 collisions!")


def _bl_local_to_godot(b_loc, b_rot_z_deg, b_scale, lpos, lrot_deg=0.0):
    """Transform a Blender building-local (x, y, z) point to Godot world Vector3 & Y-rotation."""
    rad = math.radians(b_rot_z_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    sx = lpos[0] * b_scale
    sy = lpos[1] * b_scale
    sz = lpos[2] * b_scale
    wx = b_loc[0] + (sx * ca - sy * sa)
    wy = b_loc[1] + (sx * sa + sy * ca)
    wz = b_loc[2] + sz
    return (wx, wz, -wy), b_rot_z_deg + lrot_deg


def write_building_data_gd(shrine_z, tavern_loc, house_records):
    """Generate godot_project/scripts/zone01_building_data.gd with exact door, window & interior bounds for all 19 buildings."""
    def fmt_v3(v):
        return f"Vector3({v[0]:.3f}, {v[1]:.3f}, {v[2]:.3f})"

    shrine_loc = (28.0, 8.0, shrine_z)
    mansion_loc = (-86.0, 8.0, 9.50)

    defs = [
        {
            "id": "Cliff_Shrine",
            "interior_node": "Interior_Cliff_Shrine",
            "b_loc": shrine_loc, "b_rot": -48.0, "b_sc": 1.0,
            "door": ((0.0, 7.30 - 2.92, 5.65), 0.0, 2.55, 2.75, "shoji"),
            "windows": [
                ((-2.62, 7.30 - 2.92, 5.65 + 0.82), 0.0, 1.35, 1.46, "shoji"),
                ((+2.62, 7.30 - 2.92, 5.65 + 0.82), 0.0, 1.35, 1.46, "shoji"),
                ((-3.88, 7.30, 5.65 + 0.88), -90.0, 3.40, 1.54, "shoji"),
                ((+3.88, 7.30, 5.65 + 0.88), +90.0, 3.40, 1.54, "shoji"),
                ((0.0, 7.30 + 2.92, 5.65 + 0.88), 180.0, 3.25, 1.54, "shoji"),
            ],
            "boxes": [((0.0, 7.30, 5.65 + 1.8), (7.4, 5.5, 3.8))],
        },
        {
            "id": "Sect_Council_Hall",
            "interior_node": "Interior_Sect_Council_Hall",
            "b_loc": mansion_loc, "b_rot": 90.0, "b_sc": 1.0,
            "door": ((1.5, 6.5 - 5.8, 3.10), 0.0, 2.65, 2.85, "wood"),
            "windows": [
                ((1.5 - 4.8, 6.5 - 5.8, 3.10 + 0.76), 0.0, 3.80, 2.08, "shoji"),
                ((1.5 + 4.8, 6.5 - 5.8, 3.10 + 0.76), 0.0, 3.80, 2.08, "shoji"),
                ((1.5 + 8.2, 6.5 - 3.1, 3.10 + 0.80), 90.0, 3.40, 2.00, "shoji"),
                ((1.5 + 8.2, 6.5 + 3.1, 3.10 + 0.80), 90.0, 3.40, 2.00, "shoji"),
                ((-11.5 - 3.9, 9.0 - 2.4, 2.60 + 0.72), -90.0, 2.80, 1.72, "shoji"),
                ((-11.5 - 3.9, 9.0 + 2.4, 2.60 + 0.72), -90.0, 2.80, 1.72, "shoji"),
            ],
            "boxes": [
                ((1.5, 6.3, 3.10 + 4.7), (16.4, 12.2, 9.8)),
                ((-7.15, 8.2, 2.60 + 1.8), (2.2, 3.0, 3.6)),
                ((-11.5, 9.0, 2.60 + 1.8), (7.6, 11.6, 3.8)),
            ],
        },
        {
            "id": "Tavern",
            "interior_node": "Interior_Tavern",
            "b_loc": tavern_loc, "b_rot": 90.0, "b_sc": 1.0,
            "door": ((0.0, -4.6, 0.60), 0.0, 2.65, 2.65, "shoji"),
            "windows": [
                ((-4.0, -4.6, 0.60 + 0.72), 0.0, 3.00, 2.04, "shoji"),
                ((+4.0, -4.6, 0.60 + 0.72), 0.0, 3.00, 2.04, "shoji"),
                ((0.0, +4.6, 0.60 + 0.84), 180.0, 5.20, 2.00, "shoji"),
                ((-6.6, 0.0, 0.60 + 0.84), -90.0, 5.20, 2.00, "shoji"),
                ((+6.6, 0.0, 0.60 + 0.84), +90.0, 5.20, 2.00, "shoji"),
            ],
            "boxes": [((0.0, -0.2, 0.60 + 4.0), (12.8, 9.6, 8.4))],
        },
    ]

    plan_s = VILLAGE_HOUSE_PLAN_SCALE
    for bid, h_loc, h_rot, h_sc, h_var in house_records:
        box_h = 4.8 if h_var == 2 else 6.6
        box_cz = 0.50 + (2.2 if h_var == 2 else 3.1)
        defs.append({
            "id": bid,
            "interior_node": f"Interior_{bid}",
            "b_loc": h_loc, "b_rot": h_rot, "b_sc": h_sc,
            "door": ((-1.2 * plan_s, -3.10 * plan_s, 0.50), 0.0, 2.10 * plan_s * h_sc, 2.50 * h_sc, "shoji"),
            "windows": [
                ((1.80 * plan_s, -3.10 * plan_s, 0.50 + 0.95), 0.0, 1.40 * plan_s * h_sc, 1.05 * h_sc, "shoji"),
                ((-1.80 * plan_s, +3.10 * plan_s, 0.50 + 0.95), 180.0, 1.40 * plan_s * h_sc, 1.05 * h_sc, "shoji"),
                ((-3.65 * plan_s, 0.0, 0.50 + 0.95), -90.0, 1.70 * plan_s * h_sc, 1.05 * h_sc, "shoji"),
            ],
            "boxes": [((0.0, -0.2 * plan_s, box_cz), (7.0 * plan_s * h_sc, 6.4 * plan_s * h_sc, box_h * h_sc))],
        })

    lines = [
        "# Auto-generated by scripts/build_zone01_full.py — exact live interior, door, and window alignment",
        "extends RefCounted",
        "class_name Zone01BuildingData",
        "",
        "const BUILDINGS := [",
    ]
    for b in defs:
        dpos, drot = _bl_local_to_godot(b["b_loc"], b["b_rot"], b["b_sc"], b["door"][0], b["door"][1])
        lines.append("\t{")
        lines.append(f'\t\t"id": "{b["id"]}",')
        lines.append(f'\t\t"interior_node": "{b["interior_node"]}",')
        lines.append(f'\t\t"door": {{"pos": {fmt_v3(dpos)}, "rot_y": {drot:.2f}, "w": {b["door"][2]:.3f}, "h": {b["door"][3]:.3f}, "style": "{b["door"][4]}"}},')
        lines.append('\t\t"windows": [')
        for wpos_l, wrot_l, ww, wh, wst in b["windows"]:
            wpos, wrot = _bl_local_to_godot(b["b_loc"], b["b_rot"], b["b_sc"], wpos_l, wrot_l)
            lines.append(f'\t\t\t{{"pos": {fmt_v3(wpos)}, "rot_y": {wrot:.2f}, "w": {ww:.3f}, "h": {wh:.3f}, "style": "{wst}"}},')
        lines.append('\t\t],')
        lines.append('\t\t"boxes": [')
        for bc_l, bsz_l in b["boxes"]:
            bpos, brot = _bl_local_to_godot(b["b_loc"], b["b_rot"], b["b_sc"], bc_l, 0.0)
            lines.append(f'\t\t\t{{"pos": {fmt_v3(bpos)}, "rot_y": {brot:.2f}, "size": Vector3({bsz_l[0]:.3f}, {bsz_l[2]:.3f}, {bsz_l[1]:.3f})}},')
        lines.append('\t\t],')
        lines.append("\t},")
    lines.append("]")
    with open(BUILDING_DATA_GD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[DATA] Wrote {BUILDING_DATA_GD}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    texgen.generate_all_textures(TEX_DIR)
    mats = load_painterly_materials(TEX_DIR)

    # ------------------------------------------------------------------
    # PART 1: Build FULL 280m x 280m Exterior World
    # ------------------------------------------------------------------
    col_world = bpy.data.collections.new("Zone01_Full_Exterior")
    bpy.context.scene.collection.children.link(col_world)

    obj_terrain, cliff_groups, stylized_lib = build_280m_terrain_and_water(col_world, mats)
    build_grand_terrain_stairs(col_world, mats)

    # Grand Arch Bridge & Waterfront Piers (Z=0 water)
    build_arch_bridge_and_piers(col_world, mats, location=(0.0, 0.0, 0.0), rot_z_deg=0.0)
    # Extra South Boat Pier (ref 13)
    bm_spier = bmesh.new()
    add_box(bm_spier, (-13.5, -24.0, 1.05), (9.0, 3.6, 0.22))
    for px in (-17.0, -13.5, -9.8):
        for py in (-25.5, -22.5):
            add_cylinder(bm_spier, (px, py, -2.5), (px, py, 1.5), 0.14, 0.13, 8)
    finish_bmesh(bm_spier, "South_Boat_Pier", col_world, mat=mats["wood"])

    # Docked Wooden Boats in Harbour & Sea Cave (refs 02 & 13: moored boats furled, open-bay boat unfurled)
    for idx, (bx, by, brot, furled) in enumerate([
        (-2.5, 19.2, 18.0, True), (-4.0, 9.8, -12.0, True), (-8.5, -18.5, 32.0, True), (52.0, -44.0, -55.0, False)
    ]):
        build_wooden_boat(col_world, mats, f"Harbour_Boat_{idx+1:02d}", (bx, by, 0.05), brot, furled=furled)

    # East Cliff Shrine Complex (ref 03)
    shrine_z = terrain_height(28.0, 8.0)
    build_cliff_shrine_complex(col_world, mats, location=(28.0, 8.0, shrine_z), rot_z_deg=-48.0)

    # Mid-West Elevated Sect Leader Mansion Compound (ref 07)
    build_sect_mansion_compound(col_world, mats, location=(-86.0, 8.0, 9.50), rot_z_deg=90.0)

    # Distinct Town Tea House & Tavern (ref 10) on flat waterfront quay (Z=1.65m)
    tavern_loc = (-25.0, 16.5, terrain_height(-25.0, 16.5))
    build_tea_house_tavern(col_world, mats, location=tavern_loc, rot_z_deg=90.0)

    # Distinct Blacksmith Forge & Market Stalls (ref 14) facing -X onto widened South Village Street
    build_blacksmith_and_stalls(col_world, mats, location=(-38.0, -25.5, terrain_height(-38.0, -25.5)), rot_z_deg=-90.0)

    # Modular Village Houses across Waterfront, Main Street (ref 01), North Plaza, South Street & Overlook
    # Generous spacing: >=4m side/back gap, >=9.5m clear front street/plaza, 0 blocked doors!
    # NOTE: Local front is -Y; rot_z=0 faces -Y (South), +90 faces +X (East), -90 faces -X (West), 180 faces +Y (North)
    house_placements = [
        (-25.0, -10.5, 90.0, 1.0, 0),   # 01: Hero Home — Waterfront facing East (+X) toward harbour quay
        (-25.0, -24.5, 85.0, 0.96, 1),  # 02: Waterfront facing East (+X) toward South Boat Pier
        (-38.0, 29.5, 0.0, 1.0, 0),     # 03: North Plaza East facing South (-Y) toward open plaza
        (-51.0, 28.0, 0.0, 1.05, 1),    # 04: Warrior Dormitory facing South (-Y) toward open plaza
        (-61.5, -79.5, 90.0, 0.95, 2),  # 05: South Street West end facing East (+X) onto South Street (relocated cleanly off retaining wall!)
        (-38.5, -41.0, -90.0, 1.0, 0),  # 06: South Street East side facing West (-X) onto 14m wide avenue
        (-61.5, -21.0, 90.0, 1.0, 1),   # 07: South Street West side facing East (+X) onto 14m wide avenue
        (-61.5, -36.0, 90.0, 0.95, 0),  # 08: South Street West side facing East (+X) onto 14m wide avenue
        (-38.5, -54.5, -90.0, 1.02, 1), # 09: South Street East side facing West (-X) onto 14m wide avenue
        (-61.5, -51.0, 90.0, 0.98, 2),  # 10: South Street West side facing East (+X) onto 14m wide avenue
        (-39.0, -68.0, -82.0, 1.0, 0),  # 11: South Street East side facing West (-X) onto 14m wide avenue
        (-61.0, -65.5, 85.0, 1.0, 1),   # 12: South Street West side facing East (+X) onto 14m wide avenue
        # Upper Waterfall Overlook Cottages (ref 04 & 05) facing South (-Y) toward Overlook terrace & bay
        (18.5, 67.5, 12.0, 0.92, 2),    # 13
        (32.5, 72.5, -15.0, 0.90, 1),   # 14
        # Relocated from middle plaza to empty outer South-East terrace pad facing South Street cobblestone
        (-38.5, -80.0, -90.0, 1.0, 0),   # 15: South Street SE outer edge facing West (-X) onto cobblestone street
        (-42.5, -9.5, 180.0, 1.0, 1),   # 16: South side of Main Street with kara-hafu porch
    ]
    house_records = []
    for idx, (hx, hy, hrot, hsc, hvar) in enumerate(house_placements):
        hz = terrain_height(hx, hy)
        bid = "Hero_Home" if idx == 0 else ("Warrior_Dormitory" if idx == 3 else f"Village_House_{idx+1:02d}")
        pkey = "Hero_Home_Interior" if idx == 0 else ("Warrior_Dormitory" if idx == 3 else None)
        if pkey is not None:
            build_village_house(
                col_world, mats, f"Village_House_{idx+1:02d}",
                (hx, hy, hz), hrot, hsc, hvar,
                has_door_alcove=True,
                portal_door_key=pkey,
                interior_id=bid,
            )
        else:
            build_shared_village_house_instance(
                col_world, mats, f"Village_House_{idx+1:02d}",
                (hx, hy, hz), hrot, hsc, hvar,
                interior_id=bid,
            )
        house_records.append((bid, (hx, hy, hz), hrot, hsc, hvar))

    # Print exact Godot world coordinates & emit zone01_building_data.gd for all 19 enterable buildings
    write_building_data_gd(shrine_z, tavern_loc, house_records)

    # Main Street South Terrace Railing (keeping North Plaza completely open in front of Mansion stairs), Stone Lanterns & Stall
    bm_st_wood, bm_st_dark, bm_st_glow, bm_st_green, bm_st_stone = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    sz_st = 2.50
    for ry, segs in [(-4.25, [(-47.5, -43.0), (-39.6, -37.2)])]:
        for x0, x1 in segs:
            add_box(bm_st_dark, (0.5 * (x0 + x1), ry, sz_st + 0.85), (x1 - x0, 0.10, 0.10))
            add_box(bm_st_dark, (0.5 * (x0 + x1), ry, sz_st + 0.45), (x1 - x0, 0.08, 0.08))
            n_p = max(2, int((x1 - x0) / 1.6))
            for k in range(n_p + 1):
                px = x0 + (x1 - x0) * (k / n_p)
                add_box(bm_st_dark, (px, ry, sz_st + 0.48), (0.12, 0.12, 0.96))
    for sy_side in (-1.0, 1.0):
        add_stone_lantern(bm_st_stone, bm_st_glow, (-36.5, sy_side * 3.15, sz_st), scale=0.92)
        add_stone_lantern(bm_st_stone, bm_st_glow, (-48.2, sy_side * 3.15, sz_st), scale=0.92)
    add_wooden_market_stall(bm_st_wood, bm_st_dark, bm_st_glow, bm_st_green, (-35.5, 6.2, sz_st), rot_z_deg=0.0)
    add_ceramic_jar(bm_st_dark, (-37.4, 6.1, sz_st), scale=0.95)
    add_ceramic_jar(bm_st_dark, (-36.8, 6.5, sz_st), scale=0.80)
    finish_bmesh(bm_st_wood, "Street_Stall_Wood", col_world, mat=mats["wood"])
    finish_bmesh(bm_st_dark, "Street_Railings_And_Jars", col_world, mat=mats["wood_dark"])
    finish_bmesh(bm_st_glow, "Street_Prop_Lanterns", col_world, mat=mats["lantern_glow"])
    finish_bmesh(bm_st_green, "Street_Produce_Foliage", col_world, mat=mats["pine"])
    finish_bmesh(bm_st_stone, "Street_Stone_Lanterns", col_world, mat=mats["stone"])

    # Street Torii Gates with shimenawa ropes & glowing lanterns (ref 01 & 04)
    for t_idx, (tx, ty, trot) in enumerate([(-33.5, 0.0, 90.0), (-50.0, -32.0, 0.0), (22.0, 56.0, 0.0)]):
        bm_t_red, bm_t_roof, bm_t_st, bm_t_gd, bm_t_rn = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
        bm_t_rope, bm_t_shide, bm_t_glow = bmesh.new(), bmesh.new(), bmesh.new()
        build_torii_gate(
            bm_t_red, bm_t_roof, bm_t_st, bm_t_gd, bm_t_rn,
            (tx, ty, terrain_height(tx, ty)), 4.6, 4.6, trot,
            bm_rope=bm_t_rope, bm_shide=bm_t_shide, bm_glow=bm_t_glow
        )
        tp = f"Street_Torii_{t_idx+1:02d}"
        finish_bmesh(bm_t_red, f"{tp}_Red", col_world, mat=mats["shrine_red"])
        finish_bmesh(bm_t_roof, f"{tp}_Cap", col_world, mat=mats["roof"])
        finish_bmesh(bm_t_st, f"{tp}_Base", col_world, mat=mats["stone"])
        finish_bmesh(bm_t_gd, f"{tp}_Gold", col_world, mat=mats["gold"])
        finish_bmesh(bm_t_rn, f"{tp}_Runes", col_world, mat=mats["seal_rune"])
        finish_bmesh(bm_t_rope, f"{tp}_Shimenawa", col_world, mat=mats["shimenawa"])
        finish_bmesh(bm_t_shide, f"{tp}_Shide", col_world, mat=mats["shide_white"])
        finish_bmesh(bm_t_glow, f"{tp}_Lanterns", col_world, mat=mats["lantern_glow"])

    # Stylized Quaternius Sakura, Green & Coastal Pine Trees (village + plateau tops grounded by raycast!)
    cliff_objs = [cobj for _, _, _, cobj in cliff_groups]
    rng = random.Random(2026)

    sakura_spots = [
        (-37.0, -93.0, 1.00), (-76.0, -21.0, 1.02), (-26.5, -39.5, 0.96), (-28.0, -48.0, 0.98),
        (-74.0, -28.5, 0.96), (-85.0, -30.0, 1.00), (-97.0, 87.0, 1.02), (-106.0, 87.0, 1.00),
        (-76.0, -18.0, 1.00), (-88.0, -21.0, 1.02), (-109.0, -90.0, 1.02), (-96.0, 96.0, 1.02),
        (-73.0, -51.0, 1.00), (-73.0, -60.0, 1.00), (-28.0, -57.0, 1.00), (-50.0, -89.0, 1.02),
        (32.0, 30.0, 0.96), (38.0, 33.0, 0.96), (77.0, 39.0, 0.96), (80.0, 45.0, 0.95),
        (-82.0, -27.0, 1.00), (-79.0, 90.0, 1.00), (35.0, 87.0, 0.96), (39.5, 59.5, 0.98),
        (-109.0, -84.0, 0.98), (77.0, 48.0, 1.00), (-28.0, -66.0, 1.02), (-82.0, -18.0, 1.02),
        (-25.0, -87.0, 1.02), (86.0, 48.0, 1.02), (-73.0, -69.0, 1.02),
    ]
    for idx, (sx, sy, ssc) in enumerate(sakura_spots):
        hz, _, _ = _raycast_ground_and_cliffs(sx, sy, obj_terrain, cliff_objs)
        sz = (hz if hz is not None else terrain_height(sx, sy)) - 0.06
        build_shared_tree_instance(
            col_world, stylized_lib, "sakura", f"Sakura_Tree_{idx+1:02d}",
            (sx, sy, sz), rng.uniform(0, 360), ssc, arch_idx=idx % 3,
        )

    green_spots = [
        (-70.0, -40.0, 1.04), (-69.0, -56.0, 1.02), (-71.0, -76.0, 1.04),
        (41.0, 57.0, 0.98), (74.0, 44.0, 1.00), (-84.0, 34.0, 1.02),
        (-34.0, -90.0, 1.05), (-66.0, -90.0, 1.00),
    ]
    for idx, (gx, gy, gsc) in enumerate(green_spots):
        hz, _, _ = _raycast_ground_and_cliffs(gx, gy, obj_terrain, cliff_objs)
        gz = (hz if hz is not None else terrain_height(gx, gy)) - 0.06
        build_shared_tree_instance(
            col_world, stylized_lib, "green", f"Green_Tree_{idx+1:02d}",
            (gx, gy, gz), rng.uniform(0, 360), gsc, arch_idx=idx % 2,
        )

    pine_spots = [
        (-28.0, -75.0, 1.10), (-28.0, -84.0, 1.05), (-22.0, -90.0, 1.00), (-88.0, 90.0, 1.12), (-31.0, -96.0, 1.12),
        (-25.0, -99.0, 1.15), (-73.0, -33.0, 1.10), (-100.0, 84.0, 1.12), (-112.0, 87.0, 1.12), (-16.0, -99.0, 1.15),
        (-88.0, -33.0, 1.12), (-109.0, -99.0, 1.15), (-79.0, -33.0, 1.10), (32.0, 90.0, 1.10), (83.0, 42.0, 1.10),
    ]
    for idx, (px, py, psc) in enumerate(pine_spots):
        hz, _, _ = _raycast_ground_and_cliffs(px, py, obj_terrain, cliff_objs)
        pz = (hz if hz is not None else terrain_height(px, py)) - 0.06
        build_shared_tree_instance(
            col_world, stylized_lib, "pine", f"Coastal_Pine_{idx+1:02d}",
            (px, py, pz), rng.uniform(0, 360), psc, arch_idx=idx % 2,
        )

    # Stylized Trees Grounded Cleanly ON TOP of Flat Grassy Mountain Plateaus (exact top-surface raycast!)
    plateau_tree_spots = [
        ("sakura", -53.0, 58.0, 1.35),
        ("green", -50.0, 56.5, 1.28),
        ("pine", -58.0, 80.0, 1.42),
        ("green", -78.0, 70.0, 1.38),
        ("sakura", 0.0, 101.0, 1.48),
        ("pine", 2.5, 100.0, 1.40),
        ("green", -87.0, 53.0, 1.34),
        ("sakura", 82.0, -90.0, 1.36),
        ("green", 57.0, 42.5, 1.28),
        ("pine", 57.0, 59.0, 1.32),
        ("sakura", 58.0, 85.0, 1.40),
        ("pine", -124.0, 8.0, 1.44),
        ("sakura", -124.0, -14.0, 1.35),
        ("green", -124.0, 32.0, 1.35),
        ("pine", 79.0, -64.0, 1.36),
        ("sakura", 56.5, 6.5, 1.22),
    ]
    for idx, (tkind, tx, ty, tsc) in enumerate(plateau_tree_spots):
        hz, hn, _ = _raycast_ground_and_cliffs(tx, ty, obj_terrain, cliff_objs, z_start=120.0)
        if hz is None:
            raise RuntimeError(f"Plateau tree raycast failed at ({tx}, {ty})")
        build_shared_tree_instance(
            col_world, stylized_lib, tkind, f"CliffTop_{tkind.capitalize()}_{idx+1:02d}",
            (tx, ty, hz - 0.06), rng.uniform(0, 360), tsc, arch_idx=idx % 3,
        )

    # Stylized Bushes along flat village lawns & cliff plateau rims (all verified flat & grounded)
    bush_spots = [
        (-36.5, -18.0, 1.1), (-65.5, -18.0, 1.0), (-24.5, -31.5, 1.1), (-72.0, -19.5, 1.2),
        (26.5, 22.0, 1.0), (24.0, 19.0, 1.1), (-53.0, 55.5, 1.1), (0.5, 98.5, 1.2),
        (56.0, 44.0, 1.1), (-86.0, -18.5, 1.15),
    ]
    for idx, (bx, by, bsc) in enumerate(bush_spots):
        sample_zs = []
        for dx, dy in ((0.0, 0.0), (0.6, 0.0), (-0.6, 0.0), (0.0, 0.6), (0.0, -0.6)):
            hz, _, _ = _raycast_ground_and_cliffs(bx + dx, by + dy, obj_terrain, cliff_objs, z_start=120.0)
            sample_zs.append(hz if hz is not None else terrain_height(bx + dx, by + dy))
        bz = min(sample_zs) - 0.10
        build_shared_bush_instance(col_world, stylized_lib, f"Stylized_Bush_{idx+1:02d}", (bx, by, bz), rng.uniform(0, 360), bsc)

    # Verify ZERO building/cliff/road/stair/tree collisions before exporting!
    verify_all_clearances(col_world, obj_terrain, cliff_groups)

    if "--cliff-preview" in sys.argv:
        col_cam = bpy.data.collections.new("Zone01_Cameras")
        bpy.context.scene.collection.children.link(col_cam)
        setup_sunlit_sky_and_lighting(col_cam)
        out_dir = os.environ.get("CLIFF_PREVIEW_DIR", PREVIEW_DIR)
        os.makedirs(out_dir, exist_ok=True)
        cam_wide = create_camera(
            "Cam_CliffWideSeaHorizon", col_cam,
            loc=(-78.0, -74.0, 42.0), target=(26.0, 32.0, 12.0), lens=20.0,
        )
        cam_close = create_camera(
            "Cam_CliffWaterfallShrineClose", col_cam,
            loc=(16.0, -14.0, 10.5), target=(-22.0, 52.0, 13.5), lens=20.0,
        )
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.use_denoising = True
        scene.cycles.transparent_max_bounces = 24
        scene.render.image_settings.file_format = "PNG"
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        scene.cycles.samples = 12
        for cam_obj, out_name in [
            (cam_wide, "cliff_preview_wide.png"),
            (cam_close, "cliff_preview_closeup.png"),
        ]:
            out_p = os.path.join(out_dir, out_name)
            scene.camera = cam_obj
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[CLIFF PREVIEW] Saved {out_p}")
        return

    # Export Full Exterior World GLB (now includes seamless live interiors inside the 5 enterable buildings!)
    export_collection_glb("Zone01_Full_Exterior", os.path.join(GLB_DIR, "Zone01_Terrain_And_Props.glb"))

    if "--export-only" in sys.argv:
        return

    # ------------------------------------------------------------------
    # PART 3: Render 4-Angle Full Map Check
    # ------------------------------------------------------------------
    col_cam = bpy.data.collections.new("Zone01_Cameras")
    bpy.context.scene.collection.children.link(col_cam)
    setup_sunlit_sky_and_lighting(col_cam)

    previews_only = "--previews-only" in sys.argv
    if not previews_only:
        cam_aerial = create_camera("Cam_AerialIso", col_cam, loc=(72.0, -86.0, 74.0), target=(-16.0, 12.0, 6.0), lens=28.0)
        cam_harbour = create_camera("Cam_HarbourEye", col_cam, loc=(-12.0, -30.0, 4.2), target=(8.0, 10.0, 5.5), lens=24.0)
        street_z = terrain_height(-46.0, 0.0) + 2.10
        cam_street = create_camera("Cam_VillageStreet", col_cam, loc=(-46.0, 0.0, street_z), target=(-6.0, 0.0, 3.8), lens=26.0)
        cam_shrine = create_camera("Cam_CliffShrineView", col_cam, loc=(35.0, -12.0, 13.0), target=(-26.0, 18.0, 6.0), lens=24.0)

        render_four_angles([
            ("Aerial", cam_aerial, "01_aerial.png"),
            ("Harbour", cam_harbour, "02_harbour.png"),
            ("Street", cam_street, "03_street.png"),
            ("Shrine", cam_shrine, "04_shrine.png"),
        ], out_path=FINAL_RENDER)

        # Close-up Seam & Entrance Audit Render
        cam_mansion_stairs = create_camera("Cam_MansionStairs", col_cam, loc=(-46.0, 0.5, 5.2), target=(-75.0, 8.0, 10.5), lens=26.0)
        cam_shrine_door = create_camera("Cam_ShrineDoor", col_cam, loc=(17.0, -3.5, 5.5), target=(31.0, 10.5, 7.8), lens=28.0)
        cam_tavern_pier = create_camera("Cam_TavernPier", col_cam, loc=(-8.0, 8.0, 4.2), target=(-24.0, 16.5, 3.2), lens=26.0)
        cam_village_close = create_camera("Cam_VillageClose", col_cam, loc=(-48.5, -4.0, 4.8), target=(-43.5, 16.0, 4.0), lens=26.0)

        render_four_angles([
            ("MansionStairs", cam_mansion_stairs, "05_mansion_stairs.png"),
            ("ShrineDoor", cam_shrine_door, "06_shrine_door.png"),
            ("TavernPier", cam_tavern_pier, "07_tavern_pier.png"),
            ("VillageClose", cam_village_close, "08_village_close.png"),
        ], out_path=SEAM_RENDER, labels=[
            "1. MANSION GRAND STAIRS & GATE",
            "2. CLIFF SHRINE STAIRS & DOOR",
            "3. TAVERN & HARBOUR PIER STEPS",
            "4. VILLAGE HOUSES & SMITHY",
        ])

    # Dedicated Previews in previews/ for visual review (upright houses + doors, street spacing, cliffs/waterfall, Poly Haven sky)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    cam_south_street = create_camera("Cam_SouthStreetDoors", col_cam, loc=(-50.0, -64.0, 5.4), target=(-50.0, -10.0, 4.5), lens=26.0)
    cam_smithy_doors = create_camera("Cam_SmithyAndHouses", col_cam, loc=(-53.0, -28.0, 4.8), target=(-38.0, -18.0, 4.0), lens=24.0)
    cam_sky_water = create_camera("Cam_SkyWaterHarbour", col_cam, loc=(-24.0, 26.0, 9.5), target=(-6.0, 66.0, 12.5), lens=22.0)
    cam_ref05_iso = create_camera("Cam_Ref05Iso", col_cam, loc=(44.0, -78.0, 44.0), target=(-24.0, 12.0, 5.0), lens=26.0)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.cycles.samples = 14
    for cam_obj, out_name in [
        (cam_south_street, "01_houses_and_doors_street.png"),
        (cam_smithy_doors, "02_smithy_and_front_doors.png"),
        (cam_sky_water, "03_polyhaven_sky_and_water.png"),
        (cam_ref05_iso, "04_zone01_isometric_overview.png"),
    ]:
        out_p = os.path.join(PREVIEW_DIR, out_name)
        scene.camera = cam_obj
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"[PREVIEW] Saved {out_p}")


if __name__ == "__main__":
    main()
