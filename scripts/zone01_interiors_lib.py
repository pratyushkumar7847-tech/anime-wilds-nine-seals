"""
High-detail modular interior room builders for Zone 1 (Sakura Harbour),
matching refs 06, 08, 09, 10, 11, 12 + Indoor Dojo.
Each interior has floor Z=0.0 and exit doorway at local -Y.
"""

import math
import bmesh
from zone01_arch_lib import (
    make_empty, finish_bmesh, add_box, add_cylinder, add_sphere, add_stairs, add_curved_roof_shell
)


def _add_tatami_grid(bm_tatami, bm_wood, cx, cy, z, nx, ny, tile_w=1.8, tile_d=0.95):
    total_w = nx * tile_w
    total_d = ny * tile_d
    add_box(bm_wood, (cx, cy, z - 0.12), (total_w + 1.2, total_d + 1.2, 0.24))
    sx = cx - total_w * 0.5 + tile_w * 0.5
    sy = cy - total_d * 0.5 + tile_d * 0.5
    for ix in range(nx):
        for iy in range(ny):
            add_box(bm_tatami, (sx + ix * tile_w, sy + iy * tile_d, z + 0.02), (tile_w - 0.03, tile_d - 0.03, 0.04))


def _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w, d, h, pillar_mat_bm=None, door_w=2.6):
    """Build standard Japanese interior perimeter walls, rafters, shoji transom, and exit doorway at -Y."""
    p_bm = pillar_mat_bm if pillar_mat_bm is not None else bm_dark
    hw, hd = w * 0.5, d * 0.5

    # Perimeter posts
    for px in (-hw, -hw * 0.35, hw * 0.35, hw):
        for py in (-hd, hd):
            add_cylinder(p_bm, (px, py, 0), (px, py, h), 0.18, 0.16, 10)
    for py in (-hd * 0.35, hd * 0.35):
        for px in (-hw, hw):
            add_cylinder(p_bm, (px, py, 0), (px, py, h), 0.18, 0.16, 10)

    # Side & Back Walls (+Y, -X, +X)
    add_box(bm_plaster, (0, hd, h * 0.5), (w, 0.18, h))
    add_box(bm_plaster, (-hw, 0, h * 0.5), (0.18, d, h))
    add_box(bm_plaster, (hw, 0, h * 0.5), (0.18, d, h))

    # Front (-Y) wall with center exit doorway
    wing_w = (w - door_w) * 0.5
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * (door_w * 0.5 + wing_w * 0.5), -hd, h * 0.5), (wing_w, 0.18, h))
        add_box(bm_wood, (side * (door_w * 0.5 + 0.45), -hd + 0.14, 1.4), (0.9, 0.08, 2.8))
    add_box(bm_plaster, (0, -hd, h - 0.65), (door_w, 0.18, 1.3))
    add_box(p_bm, (0, -hd, 2.95), (w, 0.24, 0.24))

    # Exposed timber ceiling beams & rafters
    for by in (-hd * 0.6, 0.0, hd * 0.6):
        add_box(p_bm, (0, by, h - 0.18), (w + 0.2, 0.24, 0.34))
    for rx in (-hw * 0.65, -hw * 0.22, hw * 0.22, hw * 0.65):
        add_box(bm_dark, (rx, 0, h + 0.08), (0.18, d + 0.2, 0.22))
    add_box(bm_wood, (0, 0, h + 0.25), (w + 0.4, d + 0.4, 0.16))

    # Hanging box lanterns
    for lx in (-hw * 0.45, hw * 0.45):
        for ly in (-hd * 0.35, hd * 0.35):
            add_cylinder(bm_dark, (lx, ly, h - 0.95), (lx, ly, h), 0.03, 0.03, 6)
            add_box(bm_glow, (lx, ly, h - 1.22), (0.38, 0.38, 0.52))


# ---------------------------------------------------------------------------
# 1. Cliff_Shrine_Interior.glb (ref 06)
# ---------------------------------------------------------------------------

def build_cliff_shrine_interior(col, mats):
    root = make_empty("Cliff_Shrine_Interior", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_stone = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_glow = bmesh.new()

    _add_tatami_grid(bm_tatami, bm_wood, 0, 0, 0.0, 6, 10, 1.8, 1.0)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=15.0, d=13.0, h=5.0, pillar_mat_bm=bm_red, door_w=2.8)

    # Shimenawa ropes over front & side bays
    for y_rope in (-6.25, 6.25):
        add_cylinder(bm_gold, (-2.6, y_rope, 3.35), (2.6, y_rope, 3.35), 0.16, 0.16, 8)

    # Raised Altar & Sect Council Dais use smooth RampCol wedges so player never snags
    bm_ramp_shrine = bmesh.new()
    add_box(bm_stone, (0, 0.6, 0.22), (4.6, 4.6, 0.44))
    add_box(bm_stone, (0, 0.6, 0.58), (3.4, 3.4, 0.32))
    add_stairs(bm_stone, (0, -2.5, 0.0), 2.2, 0.85, 0.68, 3, direction="+Y", bm_ramp=bm_ramp_shrine)
    # Pedestal & Glowing Seal Core
    add_box(bm_stone, (0, 0.6, 1.25), (1.35, 1.35, 1.15))
    add_box(bm_rune, (0, 0.6, 1.30), (1.42, 1.42, 0.62))
    add_box(bm_stone, (0, 0.6, 2.02), (1.75, 1.75, 0.34))
    add_box(bm_rune, (0, 0.6, 2.26), (0.85, 0.85, 0.16))
    # Offering chest & bronze incense censers
    add_box(bm_wood, (0, -1.6, 0.35), (1.15, 0.72, 0.68))
    for bx in (-1.25, 1.25):
        add_cylinder(bm_gold, (bx, -0.5, 0.75), (bx, -0.5, 1.18), 0.22, 0.28, 10)

    # Side folding screens & altar shelves
    for side in (-1.0, 1.0):
        add_box(bm_wood, (side * 6.8, 1.5, 0.55), (0.9, 5.2, 1.1))
        add_box(bm_gold, (side * 5.2, 4.5, 1.25), (1.8, 0.12, 2.2), (0, 0, side * 0.25))

    finish_bmesh(bm_wood, "ShrineInt_FloorWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "ShrineInt_Rafters", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "ShrineInt_CrimsonPillars", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "ShrineInt_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "ShrineInt_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_stone, "ShrineInt_AltarStone", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_gold, "ShrineInt_GoldBrass", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_rune, "ShrineInt_SealRunes", col, parent=root, mat=mats["seal_rune"])
    finish_bmesh(bm_glow, "ShrineInt_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_ramp_shrine, "ShrineInt_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


# ---------------------------------------------------------------------------
# 2. Sect_Council_Hall.glb (ref 08)
# ---------------------------------------------------------------------------

def build_sect_council_hall(col, mats):
    root = make_empty("Sect_Council_Hall", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()
    bm_roof = bmesh.new()

    _add_tatami_grid(bm_tatami, bm_wood, 0, 0, 0.0, 8, 12, 1.85, 1.05)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=18.0, d=15.0, h=5.4, pillar_mat_bm=bm_red, door_w=3.0)

    # Raised Sect Leader Throne Dais at back (+Y = +5.2) + smooth RampCol
    bm_ramp_council = bmesh.new()
    add_box(bm_wood, (0, 5.2, 0.35), (10.5, 4.0, 0.70))
    add_stairs(bm_wood, (0, 2.3, 0.0), 4.2, 0.95, 0.70, 3, direction="+Y", bm_ramp=bm_ramp_council)
    # Carved Throne Chair + Side Tables
    add_box(bm_dark, (0, 5.5, 1.10), (1.3, 1.1, 0.8))
    add_box(bm_dark, (0, 6.0, 1.95), (1.3, 0.2, 1.7))
    add_box(bm_gold, (0, 5.95, 2.55), (0.9, 0.14, 0.5))
    # Throne canopy (kara-hafu interior arch) & hanging crimson banners
    add_curved_roof_shell(bm_roof, (0, 5.8), 3.6, 5.4, 2.0, 1.0, 0.4, 0.12, 10, 5, 0.25, 0.15)
    add_box(bm_red, (0, 6.7, 2.6), (2.2, 0.08, 2.8))
    add_box(bm_gold, (0, 6.64, 2.6), (1.4, 0.06, 2.0))
    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 2.1, 6.7, 2.7), (0.8, 0.06, 2.0))
        add_cylinder(bm_gold, (side * 2.8, 3.6, 0.7), (side * 2.8, 3.6, 1.45), 0.35, 0.40, 10)

    # Long Strategy War Table + Scroll Map + Zabuton Cushions
    add_box(bm_dark, (0, -0.8, 0.45), (2.1, 5.4, 0.14))
    for tx in (-0.85, 0.85):
        for ty in (-3.1, -0.8, 1.5):
            add_box(bm_dark, (tx, ty, 0.22), (0.16, 0.16, 0.44))
    add_box(bm_plaster, (0, -0.8, 0.54), (1.35, 3.2, 0.04))
    for side in (-1.0, 1.0):
        for cy in (-2.5, -1.3, -0.1, 1.1):
            add_box(bm_tatami, (side * 1.65, cy, 0.09), (0.78, 0.78, 0.12))

    finish_bmesh(bm_wood, "Council_FloorWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Council_DarkWood", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "Council_Crimson", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "Council_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "Council_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_gold, "Council_Gold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Council_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_roof, "Council_Canopy", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_ramp_council, "Council_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


# ---------------------------------------------------------------------------
# 3. Sect_Private_Study.glb (ref 09)
# ---------------------------------------------------------------------------

def build_sect_private_study(col, mats):
    root = make_empty("Sect_Private_Study", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    _add_tatami_grid(bm_tatami, bm_wood, 1.2, -1.2, 0.0, 3, 4, 1.8, 0.95)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=13.0, d=11.0, h=4.4, pillar_mat_bm=bm_dark, door_w=2.6)

    # Back Wall Bookshelves & Katana Weapon Rack (ref 09)
    for bx in (-4.2, 4.2):
        add_box(bm_dark, (bx, 4.9, 1.55), (2.2, 0.75, 3.1))
        for sz in (0.7, 1.4, 2.1):
            add_box(bm_wood, (bx, 4.82, sz), (1.9, 0.65, 0.08))
    add_box(bm_dark, (0, 4.8, 0.55), (4.6, 0.9, 1.1))
    # Wall sword rack + 3 katanas
    for sz in (1.75, 2.25, 2.75):
        add_box(bm_gold, (0, 5.28, sz), (2.2, 0.08, 0.08))

    # Map Strategy Desk & Tea Table
    add_box(bm_dark, (-1.8, 2.0, 0.85), (3.4, 1.5, 0.14))
    add_box(bm_plaster, (-1.8, 2.0, 0.94), (2.4, 1.05, 0.04))
    for lx in (-3.3, -0.3):
        for ly in (1.4, 2.6):
            add_box(bm_dark, (lx, ly, 0.42), (0.14, 0.14, 0.84))

    add_box(bm_dark, (1.4, -1.2, 0.45), (1.8, 1.2, 0.10))
    add_cylinder(bm_plaster, (1.2, -1.2, 0.50), (1.2, -1.2, 0.78), 0.16, 0.12, 10)
    add_cylinder(bm_gold, (1.7, -1.2, 0.50), (1.7, -1.2, 0.72), 0.13, 0.15, 10)

    finish_bmesh(bm_wood, "Study_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Study_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Study_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "Study_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_gold, "Study_Gold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Study_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root


# ---------------------------------------------------------------------------
# 4. Tavern_Interior.glb (ref 10)
# ---------------------------------------------------------------------------

def build_tavern_interior(col, mats):
    root = make_empty("Tavern_Interior", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_glow = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()
    bm_gold = bmesh.new()

    # Large plank floor
    add_box(bm_wood, (0, 0, -0.12), (17.0, 14.0, 0.24))
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=16.4, d=13.4, h=5.6, pillar_mat_bm=bm_dark, door_w=3.2)

    # Bar Counter along Left (-X = -5.0) + Back Shelving + Noren Curtains (ref 10!)
    add_box(bm_dark, (-4.4, 0.5, 0.58), (1.1, 8.2, 1.16))
    add_box(bm_wood, (-4.4, 0.5, 1.20), (1.3, 8.4, 0.10))
    add_box(bm_dark, (-7.2, 0.5, 1.85), (0.9, 8.2, 3.7))
    # Bar stools
    for sy in (-2.5, -1.0, 0.5, 2.0, 3.5):
        add_cylinder(bm_wood, (-3.3, sy, 0), (-3.3, sy, 0.72), 0.16, 0.24, 8)
    # Colorful noren curtains above counter
    for idx, ny in enumerate((-2.2, 0.5, 3.2)):
        bm_t = bm_blue if idx == 0 else (bm_red if idx == 1 else bm_gold)
        add_box(bm_t, (-4.4, ny, 3.1), (0.08, 2.4, 1.15))

    # Mezzanine Loft Gallery above counter (X = -8.0 to -3.6, Z = 3.8)
    add_box(bm_wood, (-5.8, 0.5, 3.8), (4.6, 13.0, 0.22))
    add_box(bm_dark, (-3.55, 0.5, 4.55), (0.14, 13.0, 0.12))
    for py in (-5.5, -2.5, 0.5, 3.5, 6.0):
        add_box(bm_dark, (-3.55, py, 4.2), (0.12, 0.12, 0.8))

    # Dining Tables & Benches + Glowing Table Lamps
    for tx, ty in [(1.2, -1.8), (1.2, 2.4), (5.0, -1.8), (5.0, 2.4)]:
        add_box(bm_dark, (tx, ty, 0.76), (2.2, 1.25, 0.12))
        add_box(bm_glow, (tx, ty, 0.98), (0.28, 0.28, 0.34))
        for bside in (-1.0, 1.0):
            add_box(bm_wood, (tx, ty + bside * 0.95, 0.45), (2.0, 0.45, 0.08))

    finish_bmesh(bm_wood, "TavernInt_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "TavernInt_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "TavernInt_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_glow, "TavernInt_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_blue, "TavernInt_NorenBlue", col, parent=root, mat=mats["noren_blue"])
    finish_bmesh(bm_red, "TavernInt_NorenRed", col, parent=root, mat=mats["noren_red"])
    finish_bmesh(bm_gold, "TavernInt_NorenGold", col, parent=root, mat=mats["gold"])
    return root


# ---------------------------------------------------------------------------
# 5. Indoor_Dojo.glb
# ---------------------------------------------------------------------------

def build_indoor_dojo(col, mats):
    root = make_empty("Indoor_Dojo", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    _add_tatami_grid(bm_tatami, bm_wood, 0, -0.4, 0.0, 7, 10, 1.8, 1.0)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=16.0, d=14.0, h=4.8, pillar_mat_bm=bm_dark, door_w=2.8)

    # Raised Sensei / Kamidana Shrine Alcove at North wall (+Y = +5.6)
    add_box(bm_wood, (0, 5.6, 0.25), (8.0, 2.4, 0.50))
    add_box(bm_dark, (0, 6.2, 1.85), (2.4, 0.85, 2.2))
    add_box(bm_gold, (0, 5.75, 2.2), (1.3, 0.10, 1.5))

    # Weapon Racks along West & East walls (spears & bokken training swords)
    for side in (-1.0, 1.0):
        add_box(bm_dark, (side * 7.4, 0.0, 1.05), (0.55, 6.4, 2.1))
        for wy in (-2.4, -1.2, 0.0, 1.2, 2.4):
            add_cylinder(bm_wood, (side * 7.2, wy, 0.2), (side * 7.0, wy, 2.4), 0.04, 0.03, 6)

    # Wooden sparring dummies
    for dx in (-4.5, 4.5):
        add_cylinder(bm_wood, (dx, 3.0, 0.0), (dx, 3.0, 1.85), 0.20, 0.18, 8)
        add_box(bm_dark, (dx, 3.0, 1.35), (1.1, 0.14, 0.14))

    finish_bmesh(bm_wood, "Dojo_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Dojo_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Dojo_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "Dojo_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_gold, "Dojo_KamidanaGold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Dojo_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root


# ---------------------------------------------------------------------------
# 6. Warrior_Dormitory.glb (refs 11 & 12)
# ---------------------------------------------------------------------------

def build_warrior_dormitory(col, mats):
    root = make_empty("Warrior_Dormitory", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_futon = bmesh.new()
    bm_glow = bmesh.new()

    # Main hallway on East (+X) + 2 Tatami sleeping rooms on West (-X) matching ref 12 + 11
    add_box(bm_wood, (3.2, 0, -0.12), (6.4, 13.0, 0.24))
    _add_tatami_grid(bm_tatami, bm_wood, -3.2, 0, 0.0, 4, 11, 1.8, 1.05)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=15.0, d=13.0, h=4.2, pillar_mat_bm=bm_dark, door_w=2.6)

    # Partition screen dividing hallway & sleeping rooms + 2 rooms
    add_box(bm_plaster, (-3.2, 0.0, 2.0), (7.6, 0.14, 4.0))
    for sy in (-4.8, -1.6, 1.6, 4.8):
        add_box(bm_wood, (0.4, sy, 1.35), (0.08, 1.4, 2.7))

    # Futon bedding sets (ref 11 & 12) + low writing desks + lanterns
    for fy in (-4.2, -2.0, 2.2, 4.4):
        add_box(bm_plaster, (-4.5, fy, 0.12), (2.2, 1.25, 0.16))
        add_box(bm_futon, (-4.3, fy, 0.24), (1.75, 1.20, 0.14))
        add_box(bm_plaster, (-5.4, fy, 0.26), (0.45, 0.75, 0.12))
    for dy in (-3.2, 3.2):
        add_box(bm_dark, (-1.8, dy, 0.42), (1.0, 1.8, 0.10))
        add_box(bm_glow, (-1.8, dy + 0.5, 0.65), (0.28, 0.28, 0.34))

    finish_bmesh(bm_wood, "Dorm_HallWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Dorm_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Dorm_Walls_Mattress", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "Dorm_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_futon, "Dorm_IndigoFutons", col, parent=root, mat=mats["futon_blue"])
    finish_bmesh(bm_glow, "Dorm_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root
