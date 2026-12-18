"""
High-detail modular interior room builders for Zone 1 (Sakura Harbour),
matching refs 06, 08, 09, 10, 11, 12 + Indoor Dojo + 3-in-1 Mansion connections.
Each interior has floor Z=0.0 and exit doorway at local -Y (or connecting wing doors).
"""

import math
import bmesh
from zone01_arch_lib import (
    make_empty, finish_bmesh, add_box, add_cylinder, add_sphere, add_stairs,
    add_curved_roof_shell, add_shimenawa_rope, add_detailed_hanging_lantern, add_ceramic_jar,
    scale_bmesh_plan, VILLAGE_HOUSE_PLAN_SCALE,
)


def _add_tatami_grid(bm_tatami, bm_wood, cx, cy, z, nx, ny, tile_w=1.8, tile_d=0.95, add_subfloor=True):
    total_w = nx * tile_w
    total_d = ny * tile_d
    if add_subfloor:
        add_box(bm_wood, (cx, cy, z - 0.12), (total_w + 1.4, total_d + 1.4, 0.24))
    sx = cx - total_w * 0.5 + tile_w * 0.5
    sy = cy - total_d * 0.5 + tile_d * 0.5
    for ix in range(nx):
        for iy in range(ny):
            add_box(bm_tatami, (sx + ix * tile_w, sy + iy * tile_d, z + 0.02), (tile_w - 0.012, tile_d - 0.012, 0.04))


def _add_floor_lantern(bm_dark, bm_glow, pos, h=0.72):
    x, y, z = pos
    add_box(bm_dark, (x, y, z + 0.04), (0.34, 0.34, 0.08))
    add_box(bm_glow, (x, y, z + h * 0.52), (0.24, 0.24, h * 0.72))
    for sx in (-0.13, 0.13):
        for sy in (-0.13, 0.13):
            add_box(bm_dark, (x + sx, y + sy, z + h * 0.5), (0.035, 0.035, h))
    add_box(bm_dark, (x, y, z + h), (0.32, 0.32, 0.05))


def _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_rail, wall_axis, wall_coord, span_center, bay_w, h, open_w, out_sign=1.0):
    """Build an open sliding shoji vista bay with upper transom grid + exterior veranda deck & railing."""
    # Top header beam + lattice transom above doorway
    trans_h = h - 2.85
    if wall_axis == "X":
        # Wall runs along Y at X = wall_coord
        add_box(bm_dark, (wall_coord, span_center, 2.88), (0.18, bay_w, 0.14))
        if trans_h > 0.25:
            add_box(bm_shoji, (wall_coord, span_center, 2.95 + trans_h * 0.5), (0.06, bay_w - 0.2, trans_h - 0.1))
            for ty in (-bay_w * 0.32, 0.0, bay_w * 0.32):
                add_box(bm_dark, (wall_coord, span_center + ty, 2.95 + trans_h * 0.5), (0.09, 0.06, trans_h))
        # Slid-open side shoji leaf panels flanking the clear opening
        leaf_w = max(0.85, (bay_w - open_w) * 0.5)
        for s in (-1.0, 1.0):
            ly = span_center + s * (open_w * 0.5 + leaf_w * 0.5)
            add_box(bm_shoji, (wall_coord, ly, 1.42), (0.06, leaf_w, 2.76))
            add_box(bm_dark, (wall_coord, ly - s * leaf_w * 0.46, 1.42), (0.10, 0.08, 2.82))
            add_box(bm_dark, (wall_coord, ly + s * leaf_w * 0.46, 1.42), (0.10, 0.08, 2.82))
            add_box(bm_dark, (wall_coord, ly, 0.28), (0.09, leaf_w, 0.52))
        # Exterior veranda deck + enclosed side & front railings
        vx = wall_coord + out_sign * 1.15
        add_box(bm_dark, (vx, span_center, -0.06), (2.4, bay_w + 2.0, 0.16))
        rx = wall_coord + out_sign * 2.25
        add_box(bm_rail, (rx, span_center, 0.88), (0.12, bay_w + 1.8, 0.10))
        add_box(bm_rail, (rx, span_center, 0.46), (0.09, bay_w + 1.8, 0.08))
        for k in range(5):
            py = span_center - bay_w * 0.5 + bay_w * (k / 4.0)
            add_box(bm_rail, (rx, py, 0.46), (0.12, 0.12, 0.92))
        for end_s in (-1.0, 1.0):
            ey = span_center + end_s * (bay_w * 0.5 + 0.85)
            add_box(bm_rail, (wall_coord + out_sign * 1.15, ey, 0.88), (2.3, 0.12, 0.10))
            add_box(bm_rail, (wall_coord + out_sign * 1.15, ey, 0.46), (2.3, 0.12, 0.88))
    else:
        # Wall runs along X at Y = wall_coord
        add_box(bm_dark, (span_center, wall_coord, 2.88), (bay_w, 0.18, 0.14))
        if trans_h > 0.25:
            add_box(bm_shoji, (span_center, wall_coord, 2.95 + trans_h * 0.5), (bay_w - 0.2, 0.06, trans_h - 0.1))
            for tx in (-bay_w * 0.32, 0.0, bay_w * 0.32):
                add_box(bm_dark, (span_center + tx, wall_coord, 2.95 + trans_h * 0.5), (0.06, 0.09, trans_h))
        leaf_w = max(0.85, (bay_w - open_w) * 0.5)
        for s in (-1.0, 1.0):
            lx = span_center + s * (open_w * 0.5 + leaf_w * 0.5)
            add_box(bm_shoji, (lx, wall_coord, 1.42), (leaf_w, 0.06, 2.76))
            add_box(bm_dark, (lx - s * leaf_w * 0.46, wall_coord, 1.42), (0.08, 0.10, 2.82))
            add_box(bm_dark, (lx + s * leaf_w * 0.46, wall_coord, 1.42), (0.08, 0.10, 2.82))
            add_box(bm_dark, (lx, wall_coord, 0.28), (leaf_w, 0.09, 0.52))
        vy = wall_coord + out_sign * 1.15
        add_box(bm_dark, (span_center, vy, -0.06), (bay_w + 2.0, 2.4, 0.16))
        ry = wall_coord + out_sign * 2.25
        add_box(bm_rail, (span_center, ry, 0.88), (bay_w + 1.8, 0.12, 0.10))
        add_box(bm_rail, (span_center, ry, 0.46), (bay_w + 1.8, 0.09, 0.08))
        for k in range(5):
            px = span_center - bay_w * 0.5 + bay_w * (k / 4.0)
            add_box(bm_rail, (px, ry, 0.46), (0.12, 0.12, 0.92))
        for end_s in (-1.0, 1.0):
            ex = span_center + end_s * (bay_w * 0.5 + 0.85)
            add_box(bm_rail, (ex, wall_coord + out_sign * 1.15, 0.88), (0.12, 2.3, 0.10))
            add_box(bm_rail, (ex, wall_coord + out_sign * 1.15, 0.46), (0.12, 2.3, 0.88))


def _add_interior_shell(
    bm_wood, bm_dark, bm_plaster, bm_glow, w, d, h,
    pillar_mat_bm=None, door_w=2.6,
    open_back=False, open_right=False, open_left=False
):
    """Build standard Japanese interior perimeter walls, rafters, and doorways (supports open vista walls)."""
    p_bm = pillar_mat_bm if pillar_mat_bm is not None else bm_dark
    hw, hd = w * 0.5, d * 0.5
    wall_h = h + 0.30

    # Perimeter posts
    for px in (-hw, -hw * 0.35, hw * 0.35, hw):
        for py in (-hd, hd):
            add_cylinder(p_bm, (px, py, 0), (px, py, wall_h), 0.18, 0.16, 10)
    for py in (-hd * 0.35, hd * 0.35):
        for px in (-hw, hw):
            add_cylinder(p_bm, (px, py, 0), (px, py, wall_h), 0.18, 0.16, 10)

    # Back (+Y), Left (-X), Right (+X) walls (closed unless open_* requested; reach ceiling cleanly)
    if not open_back:
        add_box(bm_plaster, (0, hd, wall_h * 0.5), (w + 0.2, 0.18, wall_h))
    else:
        add_box(p_bm, (0, hd, h - 0.10), (w + 0.2, 0.24, 0.48))
    if not open_left:
        add_box(bm_plaster, (-hw, 0, wall_h * 0.5), (0.18, d + 0.2, wall_h))
    else:
        add_box(p_bm, (-hw, 0, h - 0.10), (0.24, d + 0.2, 0.48))
    if not open_right:
        add_box(bm_plaster, (hw, 0, wall_h * 0.5), (0.18, d + 0.2, wall_h))
    else:
        add_box(p_bm, (hw, 0, h - 0.10), (0.24, d + 0.2, 0.48))

    # Front (-Y) wall with center exit doorway
    wing_w = (w - door_w) * 0.5
    for side in (-1.0, 1.0):
        add_box(bm_plaster, (side * (door_w * 0.5 + wing_w * 0.5), -hd, wall_h * 0.5), (wing_w, 0.18, wall_h))
        add_box(bm_wood, (side * (door_w * 0.5 + 0.45), -hd + 0.14, 1.4), (0.9, 0.08, 2.8))
    add_box(bm_plaster, (0, -hd, 2.8 + (wall_h - 2.8) * 0.5), (door_w, 0.18, wall_h - 2.8))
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
            add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, h - 1.35), radius=0.19, height=0.46)


# ---------------------------------------------------------------------------
# 1. Cliff_Shrine_Interior.glb (ref 06)
# ---------------------------------------------------------------------------

def build_cliff_shrine_interior(col, mats):
    root = make_empty("Cliff_Shrine_Interior", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_tatami = bmesh.new()
    bm_stone = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_glow = bmesh.new()
    bm_rope = bmesh.new()
    bm_shide = bmesh.new()

    # Hardwood floor + crisp perimeter tatami layout (ref 06)
    add_box(bm_wood, (0, 0, -0.14), (16.4, 14.4, 0.28))
    for tx, ty in [(-4.2, -3.5), (4.2, -3.5), (-4.2, 3.8), (4.2, 3.8), (0.0, -4.6), (0.0, 4.6)]:
        add_box(bm_tatami, (tx, ty, 0.02), (3.4, 1.7, 0.04))

    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=15.0, d=13.0, h=5.0, pillar_mat_bm=bm_red, door_w=2.8,
        open_back=True, open_right=True
    )

    # Open Shoji Vista Doors on Back (+Y) and Right (+X) looking onto red veranda balcony (ref 06!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "Y", 6.5, 0.0, 14.4, 5.0, open_w=4.4, out_sign=1.0)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "X", 7.5, -1.8, 5.8, 5.0, open_w=3.4, out_sign=1.0)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "X", 7.5, +3.6, 5.0, 5.0, open_w=2.8, out_sign=1.0)
    # Close corner wall seams on open back & right walls
    add_box(bm_plaster, (7.5, -5.6, 2.65), (0.18, 1.8, 5.3))
    add_box(bm_plaster, (7.5, 6.3, 2.65), (0.18, 0.6, 5.3))

    # Shimenawa ropes + shide streamers over open sanctuary bays & left wall
    add_shimenawa_rope(bm_rope, bm_shide, (-2.6, 6.25, 3.35), (2.6, 6.25, 3.35), sag=0.22, max_r=0.14)
    add_shimenawa_rope(bm_rope, bm_shide, (7.25, -4.2, 3.35), (7.25, 0.6, 3.35), sag=0.22, max_r=0.14)
    add_shimenawa_rope(bm_rope, bm_shide, (-7.25, -2.5, 3.35), (-7.25, 2.5, 3.35), sag=0.22, max_r=0.14)

    # Raised Altar & Glowing Nine-Seals Pedestal + smooth RampCol
    bm_ramp_shrine = bmesh.new()
    add_box(bm_stone, (0, 0.6, 0.22), (4.6, 4.6, 0.44))
    add_box(bm_stone, (0, 0.6, 0.58), (3.4, 3.4, 0.32))
    add_stairs(bm_stone, (0, -2.5, 0.0), 2.2, 0.85, 0.68, 3, direction="+Y", bm_ramp=bm_ramp_shrine)
    add_box(bm_stone, (0, 0.6, 1.25), (1.35, 1.35, 1.15))
    add_box(bm_rune, (0, 0.6, 1.30), (1.42, 1.42, 0.62))
    add_box(bm_stone, (0, 0.6, 2.02), (1.75, 1.75, 0.34))
    add_box(bm_rune, (0, 0.6, 2.26), (0.85, 0.85, 0.16))
    # Offering chest & bronze incense censers
    add_box(bm_wood, (0, -1.7, 0.35), (1.15, 0.72, 0.68))
    add_box(bm_gold, (0, -2.07, 0.35), (0.34, 0.04, 0.34))
    for bx in (-1.25, 1.25):
        add_cylinder(bm_gold, (bx, -0.5, 0.75), (bx, -0.5, 1.18), 0.22, 0.28, 10)

    # Left wall folding screen, altar shelf & large bronze censer (ref 06)
    add_box(bm_wood, (-6.8, 0.5, 0.55), (0.9, 5.2, 1.1))
    add_box(bm_gold, (-5.6, 4.6, 1.25), (2.2, 0.12, 2.2), (0, 0, 0.28))
    add_cylinder(bm_gold, (-6.0, 2.2, 0.0), (-6.0, 2.2, 0.78), 0.32, 0.38, 12)

    finish_bmesh(bm_wood, "ShrineInt_FloorWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "ShrineInt_CedarVeranda", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "ShrineInt_CrimsonPillars", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "ShrineInt_Walls", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "ShrineInt_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tatami, "ShrineInt_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_stone, "ShrineInt_AltarStone", col, parent=root, mat=mats["stone"])
    finish_bmesh(bm_gold, "ShrineInt_GoldBrass", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_rune, "ShrineInt_SealRunes", col, parent=root, mat=mats["seal_rune"], planar_fit=True)
    finish_bmesh(bm_glow, "ShrineInt_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_rope, "ShrineInt_Shimenawa", col, parent=root, mat=mats["shimenawa"])
    finish_bmesh(bm_shide, "ShrineInt_Shide", col, parent=root, mat=mats["shide_white"])
    finish_bmesh(bm_ramp_shrine, "ShrineInt_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


# ---------------------------------------------------------------------------
# 2. Sect_Council_Hall.glb (ref 08 + 3-in-1 Mansion Hub with Upstairs & Wing Doors)
# ---------------------------------------------------------------------------

def build_sect_council_hall(col, mats):
    root = make_empty("Sect_Council_Hall", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_red = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()
    bm_roof = bmesh.new()
    bm_ramp = bmesh.new()

    # Full-coverage hardwood subfloor extending past all perimeter walls (w=18, d=15)
    add_box(bm_wood, (0, 0, -0.14), (19.0, 16.0, 0.28))
    _add_tatami_grid(bm_tatami, bm_wood, 0, 0, 0.0, 8, 12, 1.85, 1.05, add_subfloor=False)
    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=18.0, d=15.0, h=7.4, pillar_mat_bm=bm_red, door_w=3.0,
        open_right=True, open_left=True
    )

    # Open Shoji Veranda Bays on Right (+X) and Left (-X) flanking the wing connection doors (ref 08!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "X", 9.0, -3.8, 5.6, 7.4, open_w=3.4, out_sign=1.0)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "X", 9.0, +3.8, 5.6, 7.4, open_w=3.4, out_sign=1.0)
    # West wall: open vista bay at front (-Y) and solid wall + interior DoorPortal recess at Y=0 for Dojo wing
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_red, "X", -9.0, -3.8, 5.6, 7.4, open_w=3.2, out_sign=-1.0)
    add_box(bm_plaster, (-9.0, 4.4, 3.85), (0.18, 6.4, 7.7))
    add_box(bm_plaster, (-9.0, 0.0, 5.2), (0.18, 2.8, 5.0))
    add_box(bm_plaster, (9.0, 0.0, 5.2), (0.18, 2.8, 5.0))
    # Close corner wall seams at Y=+-7.05
    for sx in (-9.0, 9.0):
        add_box(bm_plaster, (sx, -7.05, 3.85), (0.18, 1.1, 7.7))
    add_box(bm_plaster, (9.0, 7.05, 3.85), (0.18, 1.1, 7.7))

    # Raised Sect Leader Throne Dais at back (+Y = +5.2) + smooth RampCol
    add_box(bm_wood, (0, 5.2, 0.35), (10.5, 4.0, 0.70))
    add_stairs(bm_wood, (0, 2.3, 0.0), 4.2, 0.95, 0.70, 3, direction="+Y", bm_ramp=bm_ramp)
    # Carved Throne Chair + Side Tables + Banners + Screens + Braziers + Floor Lanterns (ref 08)
    add_box(bm_dark, (0, 5.5, 1.10), (1.3, 1.1, 0.8))
    add_box(bm_dark, (0, 6.0, 1.95), (1.3, 0.2, 1.7))
    add_box(bm_gold, (0, 5.95, 2.55), (0.9, 0.14, 0.5))
    add_curved_roof_shell(bm_roof, (0, 5.8), 3.6, 5.4, 2.0, 1.0, 0.4, 0.12, 10, 5, 0.25, 0.15)
    add_box(bm_red, (0, 6.7, 2.6), (2.2, 0.08, 2.8))
    add_box(bm_gold, (0, 6.64, 2.6), (1.4, 0.06, 2.0))
    for side in (-1.0, 1.0):
        add_box(bm_red, (side * 2.1, 6.7, 2.7), (0.8, 0.06, 2.0))
        add_box(bm_gold, (side * 5.2, 6.1, 1.55), (2.4, 0.10, 1.85), (0, 0, side * 0.22))
        add_cylinder(bm_gold, (side * 2.8, 3.6, 0.7), (side * 2.8, 3.6, 1.45), 0.35, 0.40, 10)
        _add_floor_lantern(bm_dark, bm_glow, (side * 6.4, 2.2, 0.0), h=1.05)
        _add_floor_lantern(bm_dark, bm_glow, (side * 3.8, 5.2, 0.70), h=1.10)

    # Walkable Upstairs Mezzanine Gallery & Stairs at Z=4.85m (clear stair opening at X in [-7.8, -5.8]!)
    add_stairs(bm_wood, (-6.8, 0.8, 0.0), 2.0, 4.1, 4.85, 14, direction="+Y", bm_ramp=bm_ramp)
    add_box(bm_wood, (0.0, 6.15, 4.78), (17.8, 2.7, 0.22))
    # Mezzanine front railings with clear opening at stair top (X in [-7.8, -5.8])
    add_box(bm_red, (1.5, 4.86, 5.62), (14.6, 0.12, 0.10))
    add_box(bm_red, (-8.35, 4.86, 5.62), (1.1, 0.12, 0.10))
    for rx in (-8.8, -7.8, -5.8, -3.0, 0.0, 3.0, 6.0, 8.8):
        add_box(bm_red, (rx, 4.86, 5.22), (0.12, 0.12, 0.85))
    add_box(bm_dark, (4.6, 6.4, 5.30), (2.2, 1.0, 0.85))  # Upstairs archive chest/table

    # Long Strategy War Table + Scroll Map + Brush Rack + Zabuton Cushions (ref 08)
    add_box(bm_dark, (0, -0.8, 0.45), (2.1, 5.4, 0.14))
    for tx in (-0.85, 0.85):
        for ty in (-3.1, -0.8, 1.5):
            add_box(bm_dark, (tx, ty, 0.22), (0.16, 0.16, 0.44))
    add_box(bm_plaster, (0, -0.8, 0.54), (1.35, 3.2, 0.04))
    add_box(bm_dark, (0.65, -2.6, 0.76), (0.10, 0.55, 0.48))  # Brush stand
    for side in (-1.0, 1.0):
        for cy in (-2.5, -1.3, -0.1, 1.1):
            add_box(bm_tatami, (side * 1.65, cy, 0.09), (0.78, 0.78, 0.12))

    finish_bmesh(bm_wood, "Council_FloorWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Council_DarkWood", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "Council_Crimson", col, parent=root, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "Council_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Council_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tatami, "Council_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_gold, "Council_Gold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "Council_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_roof, "Council_Canopy", col, parent=root, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_ramp, "Council_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


# ---------------------------------------------------------------------------
# 3. Sect_Private_Study.glb (ref 09)
# ---------------------------------------------------------------------------

def build_sect_private_study(col, mats):
    root = make_empty("Sect_Private_Study", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    add_box(bm_wood, (0, 0, -0.14), (14.2, 12.2, 0.28))
    _add_tatami_grid(bm_tatami, bm_wood, 1.4, -1.6, 0.0, 2, 4, 1.8, 0.95, add_subfloor=False)
    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=13.0, d=11.0, h=4.6, pillar_mat_bm=bm_dark, door_w=2.6,
        open_right=True
    )

    # Wide Open Shoji Terrace Balcony Door on Right (+X = +6.5) overlooking bay & bridge (ref 09!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "X", 6.5, -0.5, 8.2, 4.6, open_w=4.4, out_sign=1.0)
    # Close corner wall segments on right (+X) wall & side shoji window
    add_box(bm_plaster, (6.5, -5.05, 2.45), (0.18, 1.0, 4.9))
    add_box(bm_plaster, (6.5, 4.55, 2.45), (0.18, 2.0, 4.9))
    add_box(bm_shoji, (6.45, 4.3, 2.0), (0.08, 1.4, 1.8))

    # Back Wall Bookshelves, Scrolls, & Katana Weapon Rack (ref 09)
    for bx in (-4.2, 4.2):
        add_box(bm_dark, (bx, 4.9, 1.55), (2.2, 0.75, 3.1))
        for sz in (0.7, 1.4, 2.1):
            add_box(bm_wood, (bx, 4.82, sz), (1.9, 0.65, 0.08))
            add_box(bm_gold, (bx - 0.4, 4.75, sz + 0.16), (0.45, 0.22, 0.28))
    add_box(bm_dark, (0, 4.8, 0.55), (4.6, 0.9, 1.1))
    # Hanging calligraphy scrolls flanking sword rack
    for sx in (-1.75, 1.75):
        add_box(bm_plaster, (sx, 5.26, 2.35), (0.68, 0.04, 1.45))
        add_box(bm_dark, (sx, 5.24, 1.60), (0.76, 0.06, 0.06))
    for sz in (1.78, 2.25, 2.72):
        add_box(bm_gold, (0, 5.24, sz), (1.95, 0.06, 0.055))
        add_box(bm_dark, (0.75, 5.22, sz), (0.42, 0.08, 0.07))

    # Map Strategy Desk & Tea Table + Floor Lantern (ref 09)
    add_box(bm_dark, (-1.6, 2.0, 0.85), (3.4, 1.5, 0.14))
    add_box(bm_plaster, (-1.6, 2.0, 0.94), (2.4, 1.05, 0.04))
    for lx in (-3.1, -0.1):
        for ly in (1.4, 2.6):
            add_box(bm_dark, (lx, ly, 0.42), (0.14, 0.14, 0.84))

    add_box(bm_dark, (1.4, -1.6, 0.45), (1.8, 1.2, 0.10))
    add_cylinder(bm_plaster, (1.2, -1.6, 0.50), (1.2, -1.6, 0.76), 0.15, 0.11, 10)
    add_cylinder(bm_gold, (1.7, -1.6, 0.50), (1.7, -1.6, 0.72), 0.12, 0.14, 10)
    for cz in (-2.5, -0.7):
        add_box(bm_tatami, (1.4, cz, 0.08), (0.72, 0.72, 0.10))
    _add_floor_lantern(bm_dark, bm_glow, (5.4, 2.8, 0.0), h=0.78)

    finish_bmesh(bm_wood, "Study_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Study_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Study_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Study_Shoji", col, parent=root, mat=mats["shoji"])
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
    bm_shoji = bmesh.new()
    bm_glow = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()
    bm_gold = bmesh.new()
    bm_ramp = bmesh.new()

    add_box(bm_wood, (0, 0, -0.14), (17.6, 14.6, 0.28))
    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=16.4, d=13.4, h=5.8, pillar_mat_bm=bm_dark, door_w=3.2,
        open_back=True, open_right=True
    )

    # Wide Open Shoji Vista Doorways on Back (+Y = +6.7) and Right (+X = +8.2) looking out at Street & Bridge (ref 10!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "Y", 6.7, 2.2, 8.2, 5.8, open_w=4.2, out_sign=1.0)
    add_box(bm_plaster, (-5.0, 6.7, 3.05), (6.4, 0.18, 6.1))
    add_box(bm_plaster, (7.25, 6.7, 3.05), (2.0, 0.18, 6.1))
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "X", 8.2, -0.5, 9.6, 5.8, open_w=5.2, out_sign=1.0)
    add_box(bm_plaster, (8.2, -6.0, 3.05), (0.18, 1.5, 6.1))
    add_box(bm_plaster, (8.2, 5.5, 3.05), (0.18, 2.5, 6.1))

    # Bar Counter along Left (-X) + Back Shelving + Ceramic Jars + Noren Curtains (ref 10!)
    add_box(bm_dark, (-4.4, 0.2, 0.58), (1.1, 8.2, 1.16))
    add_box(bm_wood, (-4.4, 0.2, 1.20), (1.3, 8.4, 0.10))
    add_box(bm_dark, (-7.2, 0.2, 1.85), (0.9, 8.2, 3.7))
    for sy in (-2.6, -1.2, 0.2, 1.6, 3.0):
        add_cylinder(bm_wood, (-3.3, sy, 0), (-3.3, sy, 0.72), 0.16, 0.24, 8)
        add_ceramic_jar(bm_dark, (-6.8, sy, 1.45), scale=0.65)
    for idx, ny in enumerate((-2.4, 0.2, 2.8)):
        bm_t = bm_blue if idx == 0 else (bm_red if idx == 1 else bm_gold)
        add_box(bm_t, (-4.4, ny, 3.15), (0.08, 2.3, 1.15))

    # Walkable Mezzanine Loft Gallery + Stairs with clear stairwell cutout (X in [-7.7, -5.9], Y in [1.4, 5.4])
    add_stairs(bm_wood, (-6.8, 1.4, 0.0), 1.8, 4.0, 3.80, 12, direction="+Y", bm_ramp=bm_ramp)
    add_box(bm_wood, (-4.7, 0.0, 3.80), (2.4, 13.2, 0.22))
    add_box(bm_wood, (-7.0, -2.6, 3.80), (2.3, 8.0, 0.22))
    add_box(bm_wood, (-7.0, 6.0, 3.80), (2.3, 1.2, 0.22))
    add_box(bm_dark, (-3.55, 0.0, 4.65), (0.14, 13.2, 0.12))
    for py in (-5.5, -2.5, 0.5, 3.5, 6.0):
        add_box(bm_dark, (-3.55, py, 4.25), (0.12, 0.12, 0.85))
    # Stairwell guard rails
    add_box(bm_dark, (-5.9, 3.4, 4.65), (0.12, 4.0, 0.12))
    add_box(bm_dark, (-7.0, 1.4, 4.65), (2.2, 0.12, 0.12))
    add_box(bm_dark, (0.0, 6.65, 4.65), (12.0, 0.14, 0.12))

    # Dining Tables & Benches + Glowing Table Lamps + Wall Kamidana Shrine (ref 10)
    for tx, ty in [(1.0, -2.2), (1.0, 2.2), (5.0, -2.2), (5.0, 2.2)]:
        add_box(bm_dark, (tx, ty, 0.76), (2.2, 1.25, 0.12))
        add_box(bm_glow, (tx, ty, 0.98), (0.28, 0.28, 0.34))
        add_cylinder(bm_plaster, (tx - 0.55, ty, 0.82), (tx - 0.55, ty, 1.04), 0.16, 0.16, 8)
        for bside in (-1.0, 1.0):
            add_box(bm_wood, (tx, ty + bside * 0.95, 0.45), (2.0, 0.45, 0.08))
    add_box(bm_dark, (8.05, 4.8, 2.45), (0.45, 1.1, 1.1))
    add_box(bm_gold, (7.90, 4.8, 2.45), (0.18, 0.55, 0.65))

    finish_bmesh(bm_wood, "TavernInt_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "TavernInt_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "TavernInt_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "TavernInt_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_glow, "TavernInt_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    finish_bmesh(bm_blue, "TavernInt_NorenBlue", col, parent=root, mat=mats["noren_blue"])
    finish_bmesh(bm_red, "TavernInt_NorenRed", col, parent=root, mat=mats["noren_red"])
    finish_bmesh(bm_gold, "TavernInt_NorenGold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_ramp, "TavernInt_RampCol", col, parent=root, mat=mats["ramp_col"], hide_render=True)
    return root


# ---------------------------------------------------------------------------
# 5. Indoor_Dojo.glb (Connected West Wing of 3-in-1 Mansion)
# ---------------------------------------------------------------------------

def build_indoor_dojo(col, mats):
    root = make_empty("Indoor_Dojo", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_tatami = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    add_box(bm_wood, (0, 0, -0.14), (17.0, 15.0, 0.28))
    _add_tatami_grid(bm_tatami, bm_wood, 0, -0.4, 0.0, 7, 10, 1.8, 1.0, add_subfloor=False)
    _add_interior_shell(bm_wood, bm_dark, bm_plaster, bm_glow, w=16.0, d=14.0, h=4.8, pillar_mat_bm=bm_dark, door_w=2.8)

    add_box(bm_wood, (0, 5.6, 0.25), (8.0, 2.4, 0.50))
    add_box(bm_dark, (0, 6.2, 1.85), (2.4, 0.85, 2.2))
    add_box(bm_gold, (0, 5.75, 2.2), (1.3, 0.10, 1.5))

    for side in (-1.0, 1.0):
        add_box(bm_dark, (side * 7.4, 0.0, 1.05), (0.55, 6.4, 2.1))
        for wy in (-2.4, -1.2, 0.0, 1.2, 2.4):
            add_cylinder(bm_wood, (side * 7.2, wy, 0.2), (side * 7.0, wy, 2.4), 0.04, 0.03, 6)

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
# 6. Warrior_Dormitory.glb (ref 12: Village Inn Sleeping Rooms + Hallway)
# ---------------------------------------------------------------------------

def build_warrior_dormitory(col, mats):
    root = make_empty("Warrior_Dormitory", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_tatami = bmesh.new()
    bm_futon = bmesh.new()
    bm_glow = bmesh.new()

    # Main hardwood floor across full inn + 2 Tatami sleeping rooms on West (-X) matching ref 12!
    add_box(bm_wood, (0.0, 0.0, -0.14), (16.0, 14.0, 0.28))
    _add_tatami_grid(bm_tatami, bm_wood, -3.2, 0, 0.0, 4, 11, 1.8, 1.05, add_subfloor=False)
    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=15.0, d=13.0, h=4.2, pillar_mat_bm=bm_dark, door_w=2.6,
        open_right=True
    )

    # Open Shoji Veranda Balcony along Right (+X = +7.5) corridor looking out at waterfall & town (ref 12!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "X", 7.5, -2.8, 5.8, 4.2, open_w=3.6, out_sign=1.0)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "X", 7.5, +3.2, 5.8, 4.2, open_w=3.6, out_sign=1.0)
    add_box(bm_plaster, (7.5, -6.1, 2.25), (0.18, 0.9, 4.5))
    add_box(bm_plaster, (7.5, 0.2, 2.25), (0.18, 0.5, 4.5))
    add_box(bm_plaster, (7.5, 6.3, 2.25), (0.18, 0.6, 4.5))

    # Partition wall dividing the 2 sleeping rooms + open shoji entry doorways + hallway floor lanterns
    add_box(bm_plaster, (-3.2, 0.0, 2.0), (7.6, 0.14, 4.0))
    for sy in (-5.7, -0.7, 0.7, 5.7):
        add_box(bm_shoji, (0.4, sy, 1.35), (0.08, 1.4, 2.7))
    for fy in (-2.0, 2.0):
        _add_floor_lantern(bm_dark, bm_glow, (0.9, fy, 0.0), h=0.72)

    # Futon bedding sets (ref 12) + low tea tables + hanging scroll + folding screen
    for fy in (-4.4, -2.2, 2.2, 4.4):
        add_box(bm_plaster, (-4.5, fy, 0.12), (2.2, 1.25, 0.16))
        add_box(bm_futon, (-4.3, fy, 0.24), (1.75, 1.20, 0.14))
        add_box(bm_plaster, (-5.4, fy, 0.26), (0.45, 0.75, 0.12))
    for dy in (-3.2, 3.2):
        add_box(bm_dark, (-1.8, dy, 0.42), (1.0, 1.8, 0.10))
        add_box(bm_glow, (-1.8, dy + 0.5, 0.65), (0.28, 0.28, 0.34))
        add_box(bm_plaster, (-7.35, dy, 1.95), (0.05, 0.9, 1.4))

    finish_bmesh(bm_wood, "Dorm_HallWood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "Dorm_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "Dorm_Walls_Mattress", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "Dorm_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tatami, "Dorm_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_futon, "Dorm_IndigoFutons", col, parent=root, mat=mats["futon_blue"])
    finish_bmesh(bm_glow, "Dorm_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root


# ---------------------------------------------------------------------------
# 7. Hero_Home_Interior.glb (ref 11: Hero Home Bedroom)
# ---------------------------------------------------------------------------

def build_hero_home_interior(col, mats):
    root = make_empty("Hero_Home_Interior", col)
    bm_wood = bmesh.new()
    bm_dark = bmesh.new()
    bm_plaster = bmesh.new()
    bm_shoji = bmesh.new()
    bm_tatami = bmesh.new()
    bm_futon = bmesh.new()
    bm_gold = bmesh.new()
    bm_glow = bmesh.new()

    add_box(bm_wood, (0, 0, -0.14), (12.0, 10.5, 0.28))
    _add_tatami_grid(bm_tatami, bm_wood, 0, 0, 0.0, 5, 8, 1.8, 1.0, add_subfloor=False)
    _add_interior_shell(
        bm_wood, bm_dark, bm_plaster, bm_glow,
        w=11.0, d=9.5, h=4.0, pillar_mat_bm=bm_dark, door_w=2.4,
        open_back=True
    )

    # Wide Open Shoji Balcony at Back (+Y = +4.75) overlooking Harbour & Bridge (ref 11!)
    _add_open_shoji_vista_bay(bm_dark, bm_shoji, bm_dark, "Y", 4.75, 0.0, 10.4, 4.0, open_w=4.6, out_sign=1.0)
    for sx in (-5.35, 5.35):
        add_box(bm_plaster, (sx, 4.75, 2.15), (0.4, 0.18, 4.3))
    # Left wall shoji window
    add_box(bm_shoji, (-5.45, 0.5, 1.85), (0.08, 2.4, 1.75))

    # Stacked Folded Futon + Pillow + Shelves + Backpack on Left (-X) (ref 11)
    add_box(bm_plaster, (-3.6, 0.4, 0.16), (2.2, 1.5, 0.24))
    add_box(bm_futon, (-3.6, 0.4, 0.36), (2.0, 1.35, 0.18))
    add_box(bm_plaster, (-4.1, 0.4, 0.50), (0.55, 0.85, 0.14))
    add_box(bm_wood, (-4.8, 3.2, 1.65), (0.55, 1.3, 0.08))
    add_box(bm_wood, (-4.8, 3.2, 2.35), (0.55, 1.3, 0.08))
    add_box(bm_dark, (-4.6, 2.8, 0.38), (0.55, 0.65, 0.72))  # Travel pack

    # Low Study Desk + Books + Scrolls + Lantern + Wall Katana on Right (+X) (ref 11)
    add_box(bm_dark, (2.2, 0.2, 0.48), (1.3, 2.2, 0.10))
    for dx in (1.65, 2.75):
        for dy in (-0.75, 1.15):
            add_box(bm_dark, (dx, dy, 0.24), (0.10, 0.10, 0.46))
    add_box(bm_plaster, (2.2, 0.1, 0.56), (0.55, 0.75, 0.05))  # Open book & papers
    _add_floor_lantern(bm_dark, bm_glow, (2.3, 1.05, 0.53), h=0.45)
    # Wall-mounted katana on right wall
    add_box(bm_gold, (5.38, 1.2, 1.65), (0.06, 1.25, 0.05))
    add_box(bm_dark, (5.32, 1.2, 1.50), (0.14, 0.65, 0.35))

    finish_bmesh(bm_wood, "HeroHome_Wood", col, parent=root, mat=mats["wood"])
    finish_bmesh(bm_dark, "HeroHome_Cedar", col, parent=root, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "HeroHome_Plaster", col, parent=root, mat=mats["plaster"])
    finish_bmesh(bm_shoji, "HeroHome_Shoji", col, parent=root, mat=mats["shoji"])
    finish_bmesh(bm_tatami, "HeroHome_Tatami", col, parent=root, mat=mats["tatami"])
    finish_bmesh(bm_futon, "HeroHome_Futon", col, parent=root, mat=mats["futon_blue"])
    finish_bmesh(bm_gold, "HeroHome_Gold", col, parent=root, mat=mats["gold"])
    finish_bmesh(bm_glow, "HeroHome_Lanterns", col, parent=root, mat=mats["lantern_glow"])
    return root


# ---------------------------------------------------------------------------
# LIVE SEAMLESS IN-WORLD INTERIORS (aligned directly inside exterior shells)
# ---------------------------------------------------------------------------

def _add_chabudai_tea_set(bm_dark, bm_plaster, bm_futon, cx, cy, z):
    """Low round wooden Chabudai tea table + teapot + 4 cups + 4 zabuton floor cushions (refs 1F)."""
    add_cylinder(bm_dark, (cx, cy, z + 0.32), (cx, cy, z + 0.38), 0.56, 0.58, 14)
    for ang_deg in (45, 135, 225, 315):
        a = math.radians(ang_deg)
        add_box(bm_dark, (cx + 0.40 * math.cos(a), cy + 0.40 * math.sin(a), z + 0.16), (0.08, 0.08, 0.32))
    add_cylinder(bm_plaster, (cx, cy, z + 0.38), (cx, cy, z + 0.54), 0.11, 0.09, 10)  # Teapot
    for ang_deg in (20, 110, 200, 290):
        a = math.radians(ang_deg)
        add_cylinder(bm_plaster, (cx + 0.24 * math.cos(a), cy + 0.24 * math.sin(a), z + 0.38),
                     (cx + 0.24 * math.cos(a), cy + 0.24 * math.sin(a), z + 0.45), 0.045, 0.052, 8)
    for zdx, zdy in [(-0.88, 0.0), (0.88, 0.0), (0.0, -0.88), (0.0, 0.88)]:
        add_box(bm_futon, (cx + zdx, cy + zdy, z + 0.07), (0.58, 0.58, 0.10))


def _add_oshiire_closet(bm_dark, bm_wood, bm_plaster, cx, cy, z, w=1.9, d=0.65, h=2.15, use_wood_panels=True):
    """Japanese Oshiire sliding closet with upper compartment & lower drawers."""
    add_box(bm_dark, (cx, cy, z + h * 0.5), (w, d, h))
    panel_bm = bm_wood if use_wood_panels else bm_plaster
    for side in (-1.0, 1.0):
        px = cx + side * (w * 0.24)
        py = cy - d * 0.5 - 0.015
        add_box(panel_bm, (px, py, z + h * 0.38), (w * 0.46, 0.04, h * 0.72))
        add_box(panel_bm, (px, py, z + h * 0.87), (w * 0.46, 0.04, h * 0.20))
        add_box(bm_dark, (px - side * w * 0.16, py - 0.02, z + h * 0.38), (0.05, 0.03, 0.09))


def _add_study_desk_set(bm_dark, bm_plaster, bm_gold, bm_futon, bm_glow, bm_blossom, cx, cy, z):
    """Low Japanese study desk with wooden lantern, inkstone, open scroll, books, bonsai & cushion (2F ref)."""
    add_box(bm_dark, (cx, cy, z + 0.36), (1.35, 0.75, 0.08))
    for dx in (-0.58, 0.58):
        for dy in (-0.28, 0.28):
            add_box(bm_dark, (cx + dx, cy + dy, z + 0.18), (0.08, 0.08, 0.36))
    _add_floor_lantern(bm_dark, bm_glow, (cx - 0.48, cy + 0.05, z + 0.40), h=0.38)
    add_box(bm_plaster, (cx + 0.02, cy - 0.04, z + 0.415), (0.44, 0.28, 0.03))  # Open calligraphy scroll
    add_box(bm_dark, (cx - 0.24, cy - 0.12, z + 0.415), (0.10, 0.14, 0.03))     # Inkstone
    add_box(bm_gold, (cx + 0.38, cy + 0.12, z + 0.46), (0.24, 0.18, 0.12))      # Stacked books
    add_cylinder(bm_dark, (cx + 0.48, cy - 0.14, z + 0.40), (cx + 0.48, cy - 0.14, z + 0.49), 0.08, 0.10, 8)
    add_sphere(bm_blossom, (cx + 0.48, cy - 0.14, z + 0.58), 0.11, subdivisions=1, scale=(1.2, 1.0, 0.8))
    add_box(bm_futon, (cx, cy - 0.72, z + 0.07), (0.58, 0.58, 0.10))


def _add_futon_bed(bm_plaster, bm_futon, cx, cy, z, rot_90=False):
    """Cream mattress + indigo patterned quilt + bolster pillow (1F/2F refs)."""
    if not rot_90:
        add_box(bm_plaster, (cx, cy, z + 0.10), (1.85, 1.25, 0.14))
        add_box(bm_futon, (cx + 0.12, cy, z + 0.21), (1.42, 1.20, 0.12))
        add_box(bm_plaster, (cx - 0.68, cy, z + 0.23), (0.38, 0.68, 0.11))
    else:
        add_box(bm_plaster, (cx, cy, z + 0.10), (1.25, 1.85, 0.14))
        add_box(bm_futon, (cx, cy - 0.12, z + 0.21), (1.20, 1.42, 0.12))
        add_box(bm_plaster, (cx, cy + 0.68, z + 0.23), (0.68, 0.38, 0.11))


def build_live_interior_village_1f_house(col, mats, parent, gz=0.50):
    """
    Single-floor village house interior matching /sdcard/Pictures/1797557473784.png:
    NO staircase, exposed rafters above, tatami floor, chabudai tea table + cushions,
    neat futon corner, tokonoma scroll + bonsai, shelf unit, oshiire sliding closet, warm lanterns.
    """
    bm_wood, bm_dark, bm_plaster = bmesh.new(), bmesh.new(), bmesh.new()
    bm_tatami, bm_futon, bm_gold, bm_glow = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    bm_blossom = bmesh.new()

    # Full tatami mat floor (leaves (0,0) solid tatami at gz+0.04)
    _add_tatami_grid(bm_tatami, bm_wood, 0.0, 0.0, gz, 4, 6, 1.72, 0.96, add_subfloor=False)

    # Chabudai tea table + teapot + cups + 4 zabuton cushions in center-front (offset from (0,0))
    _add_chabudai_tea_set(bm_dark, bm_plaster, bm_futon, -0.85, -0.35, gz)

    # Back-left Tokonoma alcove (clear of rear window X[-2.75..-0.85]): raised dais + scroll + bonsai + vase
    add_box(bm_dark, (-3.15, 2.55, gz + 0.08), (0.90, 0.72, 0.16))
    add_box(bm_plaster, (-3.56, 2.45, gz + 1.48), (0.04, 0.66, 1.25))
    add_box(bm_dark, (-3.54, 2.45, gz + 0.84), (0.05, 0.74, 0.05))
    add_cylinder(bm_dark, (-3.15, 2.38, gz + 0.16), (-3.15, 2.38, gz + 0.30), 0.12, 0.14, 8)
    add_sphere(bm_blossom, (-3.15, 2.38, gz + 0.48), 0.20, subdivisions=1, scale=(1.2, 1.1, 0.85))
    add_ceramic_jar(bm_dark, (-3.15, 2.78, gz + 0.16), scale=0.45)

    # Back-center dark cedar shelf unit against solid rear wall (X[-0.65..+3.20]) with books, scrolls & pottery
    add_box(bm_dark, (0.15, 2.68, gz + 1.15), (1.35, 0.52, 2.30))
    for sz in (0.65, 1.25, 1.85):
        add_box(bm_wood, (0.15, 2.62, gz + sz), (1.22, 0.44, 0.06))
        add_box(bm_gold, (-0.10, 2.58, gz + sz + 0.14), (0.36, 0.22, 0.20))

    # Back-right Oshiire sliding closet against solid rear wall + neat futon corner + baskets
    _add_oshiire_closet(bm_dark, bm_wood, bm_plaster, 2.15, 2.66, gz, w=2.15, d=0.62, h=2.25, use_wood_panels=False)
    _add_futon_bed(bm_plaster, bm_futon, 1.95, 0.90, gz, rot_90=False)
    add_cylinder(bm_wood, (2.95, 2.00, gz), (2.95, 2.00, gz + 0.38), 0.24, 0.28, 8)

    # Warm floor lantern & 4 hanging paper lanterns suspended from cedar tie beams
    _add_floor_lantern(bm_dark, bm_glow, (-3.08, -1.65, gz), h=0.65)
    for lx, ly in [(-1.6, -1.1), (1.6, -1.1), (-1.6, 1.1), (1.6, 1.1)]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, gz + 2.40), radius=0.17, height=0.40)

    for bm in (bm_wood, bm_dark, bm_plaster, bm_tatami, bm_futon, bm_gold, bm_glow, bm_blossom):
        scale_bmesh_plan(bm, VILLAGE_HOUSE_PLAN_SCALE)

    finish_bmesh(bm_wood, "LiveHouse1F_Wood", col, parent=parent, mat=mats["wood"])
    finish_bmesh(bm_dark, "LiveHouse1F_Cedar", col, parent=parent, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "LiveHouse1F_Plaster", col, parent=parent, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "LiveHouse1F_Tatami", col, parent=parent, mat=mats["tatami"])
    finish_bmesh(bm_futon, "LiveHouse1F_Futon", col, parent=parent, mat=mats["futon_blue"])
    finish_bmesh(bm_gold, "LiveHouse1F_Gold", col, parent=parent, mat=mats["gold"])
    finish_bmesh(bm_glow, "LiveHouse1F_Lanterns", col, parent=parent, mat=mats["lantern_glow"])
    finish_bmesh(bm_blossom, "LiveHouse1F_Bonsai", col, parent=parent, mat=mats["blossom"])


def build_live_interior_village_2f_house(col, mats, parent, gz=0.50, uz=3.45):
    """
    Two-floor village house interior matching:
      1F (/sdcard/Pictures/1797557478137.png): coffered ceiling, chabudai + cushions, tansu chest, lanterns
      2F (/sdcard/Pictures/1797557482420.png): tatami bedroom, indigo futon, low study desk + lantern, oshiire closet
    Stairwell cutout X[+1.40..+3.10], Y[-2.20..+1.80] kept 100% clear on both floors!
    """
    bm_wood, bm_dark, bm_plaster = bmesh.new(), bmesh.new(), bmesh.new()
    bm_tatami, bm_futon, bm_gold, bm_glow = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    bm_blossom = bmesh.new()

    # --- 1F (gz = 0.50) ---
    # Tatami mats across 1F (left & center clear of stairs on right X[+1.45..+3.05])
    _add_tatami_grid(bm_tatami, bm_wood, -1.05, 0.0, gz, 3, 6, 1.65, 0.96, add_subfloor=False)
    # Coffered dark cedar ceiling beams under 2F floor (strictly left of stairwell X <= +1.35, staggered Z for 0 Z-fight)
    for by in (-2.0, 0.0, 2.0):
        add_box(bm_dark, (-1.08, by, uz - 0.20), (4.90, 0.16, 0.14))
    for bx in (-2.6, -0.8, 1.0):
        add_box(bm_dark, (bx, 0.0, uz - 0.17), (0.14, 6.00, 0.10))

    # Chabudai tea table + 4 cushions + teapot/cups
    _add_chabudai_tea_set(bm_dark, bm_plaster, bm_futon, -1.00, -0.25, gz)
    # Tansu chest against solid back wall (X[+0.15]) + ceramic jars + flanking floor lanterns
    add_box(bm_dark, (0.15, 2.65, gz + 0.52), (1.35, 0.55, 1.04))
    add_box(bm_gold, (0.15, 2.36, gz + 0.52), (0.45, 0.04, 0.45))
    add_ceramic_jar(bm_dark, (-0.05, 2.65, gz + 1.04), scale=0.45)
    _add_floor_lantern(bm_dark, bm_glow, (-0.75, 2.62, gz), h=0.62)
    _add_floor_lantern(bm_dark, bm_glow, (1.05, 2.62, gz), h=0.62)
    _add_floor_lantern(bm_dark, bm_glow, (-3.10, -2.42, gz), h=0.62)
    for lx, ly in [(-1.45, -1.25), (0.35, 1.25)]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, gz + 2.22), radius=0.17, height=0.38)

    # --- 2F Bedroom (uz = 3.65, matching 1797557482420.png) ---
    # Tatami mats on West/Center 2F + generous North top landing (X[+1.40..+3.10], Y[+1.80..+3.10])
    _add_tatami_grid(bm_tatami, bm_wood, -0.80, 0.10, uz, 2, 5, 2.05, 1.02, add_subfloor=False)
    add_box(bm_tatami, (2.25, 2.42, uz + 0.02), (1.55, 1.10, 0.04))

    # Cream-and-indigo futon bed on West side + low study desk with lantern/scroll/books/bonsai in front-left
    _add_futon_bed(bm_plaster, bm_futon, -2.02, 0.35, uz, rot_90=False)
    _add_study_desk_set(bm_dark, bm_plaster, bm_gold, bm_futon, bm_glow, bm_blossom, -1.65, -1.65, uz)

    # Oshiire sliding wooden closet in back-left corner + stacked wooden storage boxes
    _add_oshiire_closet(bm_dark, bm_wood, bm_plaster, -1.85, 2.55, uz, w=2.00, d=0.65, h=2.15, use_wood_panels=True)
    add_box(bm_wood, (-0.35, 2.55, uz + 0.22), (0.52, 0.48, 0.44))
    add_box(bm_wood, (-0.35, 2.55, uz + 0.56), (0.42, 0.38, 0.26))
    for lx, ly in [(-1.35, 0.25), (0.45, 1.55)]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, uz + 2.25), radius=0.16, height=0.38)

    for bm in (bm_wood, bm_dark, bm_plaster, bm_tatami, bm_futon, bm_gold, bm_glow, bm_blossom):
        scale_bmesh_plan(bm, VILLAGE_HOUSE_PLAN_SCALE)

    finish_bmesh(bm_wood, "LiveHouse2F_Wood", col, parent=parent, mat=mats["wood"])
    finish_bmesh(bm_dark, "LiveHouse2F_Cedar", col, parent=parent, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "LiveHouse2F_Plaster", col, parent=parent, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "LiveHouse2F_Tatami", col, parent=parent, mat=mats["tatami"])
    finish_bmesh(bm_futon, "LiveHouse2F_Futon", col, parent=parent, mat=mats["futon_blue"])
    finish_bmesh(bm_gold, "LiveHouse2F_Gold", col, parent=parent, mat=mats["gold"])
    finish_bmesh(bm_glow, "LiveHouse2F_Lanterns", col, parent=parent, mat=mats["lantern_glow"])
    finish_bmesh(bm_blossom, "LiveHouse2F_Bonsai", col, parent=parent, mat=mats["blossom"])


def build_live_interior_hero_home(col, mats, parent, gz=0.50):
    """Hero Home uses the connected 2-story village house interior (1F tea room + 2F bedroom)."""
    build_live_interior_village_2f_house(col, mats, parent, gz=gz, uz=gz + 2.95)


def build_live_interior_dormitory(col, mats, parent, gz=0.50):
    """Warrior Dormitory uses the connected 2-story village house interior (1F tea room + 2F bedroom)."""
    build_live_interior_village_2f_house(col, mats, parent, gz=gz, uz=gz + 2.95)


def build_live_interior_tavern(col, mats, parent, gz=0.60, uz=4.95):
    """Reference-accurate Tea House & Tavern (ref 10) on 1F + furnished 2F bedroom (1797557482420.png)."""
    bm_wood, bm_dark, bm_plaster = bmesh.new(), bmesh.new(), bmesh.new()
    bm_tatami, bm_futon, bm_blossom = bmesh.new(), bmesh.new(), bmesh.new()
    bm_glow, bm_blue, bm_red, bm_gold = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    # 1F Left Bar Counter, 4 round stools, back shelving, jars & 3 Noren curtains (clear of Flight 1 & 2 stairs!)
    add_box(bm_dark, (-3.85, -1.05, gz + 0.54), (0.95, 5.4, 1.12))
    add_box(bm_wood, (-3.85, -1.05, gz + 1.16), (1.15, 5.6, 0.10))
    add_box(bm_dark, (-5.90, -1.05, gz + 1.22), (0.75, 5.4, 2.40))
    for sy in (-2.95, -1.75, -0.55, 0.65):
        add_cylinder(bm_wood, (-2.80, sy, gz - 0.01), (-2.80, sy, gz + 0.68), 0.15, 0.22, 8)
        add_ceramic_jar(bm_dark, (-5.60, sy, gz + 1.35), scale=0.60)
    for idx, ny in enumerate((-2.95, -1.75)):
        bm_t = bm_blue if idx == 0 else bm_red
        add_box(bm_t, (-3.85, ny, gz + 2.55), (0.08, 1.15, 0.88))

    # 3 Wooden Dining Tables & Benches + Glowing Table Lamps + Teapots (ref 10)
    for tx, ty in [(0.75, -2.05), (4.15, -2.05), (2.65, 1.85)]:
        add_box(bm_dark, (tx, ty, gz + 0.74), (2.05, 1.18, 0.12))
        add_box(bm_glow, (tx, ty, gz + 0.965), (0.26, 0.26, 0.32))
        add_cylinder(bm_plaster, (tx - 0.50, ty, gz + 0.805), (tx - 0.50, ty, gz + 1.005), 0.15, 0.15, 8)
        for bside in (-1.0, 1.0):
            add_box(bm_wood, (tx, ty + bside * 0.88, gz + 0.44), (1.85, 0.42, 0.08))

    # Back-right Kamidana wall shrine + hanging lanterns on 1F
    add_box(bm_dark, (5.2, 4.35, gz + 2.20), (1.10, 0.38, 1.00))
    add_box(bm_gold, (5.2, 4.08, gz + 2.20), (0.55, 0.12, 0.62))
    add_box(bm_dark, (5.2, 4.25, gz + 0.54), (1.10, 0.35, 1.12))
    for lx, ly in [(-1.8, -2.1), (1.8, -1.8), (3.8, 1.8), (-1.5, 2.2)]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, gz + 3.45), radius=0.18, height=0.42)

    # --- 2F Furnished Upper Floor (uz = 4.95, matching 1797557482420.png) ---
    # Tatami mats across 2F main room (X[-3.4..+5.2], Y[-3.4..+3.8]), keeping stairwell X[-5.75..-3.95], Y[-0.70..+4.15] clear!
    _add_tatami_grid(bm_tatami, bm_wood, 0.90, 0.20, uz, 4, 7, 2.05, 1.00, add_subfloor=False)
    _add_futon_bed(bm_plaster, bm_futon, 3.65, 1.45, uz, rot_90=False)
    _add_study_desk_set(bm_dark, bm_plaster, bm_gold, bm_futon, bm_glow, bm_blossom, 3.15, -1.85, uz)
    _add_oshiire_closet(bm_dark, bm_wood, bm_plaster, 4.25, 3.82, uz, w=2.30, d=0.72, h=2.25, use_wood_panels=True)
    add_box(bm_wood, (2.45, 3.80, uz + 0.24), (0.60, 0.52, 0.48))
    add_box(bm_wood, (2.45, 3.80, uz + 0.62), (0.46, 0.42, 0.28))
    _add_chabudai_tea_set(bm_dark, bm_plaster, bm_futon, -1.35, -1.35, uz)
    for lx, ly in [(-1.35, -1.35), (2.55, -1.45), (2.55, 1.55)]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, uz + 2.25), radius=0.17, height=0.40)

    finish_bmesh(bm_wood, "LiveTavern_Wood", col, parent=parent, mat=mats["wood"])
    finish_bmesh(bm_dark, "LiveTavern_Cedar", col, parent=parent, mat=mats["wood_dark"])
    finish_bmesh(bm_plaster, "LiveTavern_Plaster", col, parent=parent, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "LiveTavern_Tatami", col, parent=parent, mat=mats["tatami"])
    finish_bmesh(bm_futon, "LiveTavern_Futons", col, parent=parent, mat=mats["futon_blue"])
    finish_bmesh(bm_blossom, "LiveTavern_Bonsai", col, parent=parent, mat=mats["blossom"])
    finish_bmesh(bm_glow, "LiveTavern_Lanterns", col, parent=parent, mat=mats["lantern_glow"])
    finish_bmesh(bm_blue, "LiveTavern_NorenBlue", col, parent=parent, mat=mats["noren_blue"])
    finish_bmesh(bm_red, "LiveTavern_NorenRed", col, parent=parent, mat=mats["noren_red"])
    finish_bmesh(bm_gold, "LiveTavern_Gold", col, parent=parent, mat=mats["gold"])


def build_live_interior_cliff_shrine(col, mats, parent, sy=7.30, ez=5.65):
    """Reference-accurate Cliff Shrine Interior (ref 06) aligned inside Cliff_Shrine_Building."""
    bm_wood, bm_dark, bm_tatami = bmesh.new(), bmesh.new(), bmesh.new()
    bm_stone, bm_gold, bm_rune, bm_glow = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    bm_rope, bm_shide = bmesh.new(), bmesh.new()

    # Perimeter tatami runner mats around central wooden aisle (ref 06)
    for tx in (-2.45, 2.45):
        add_box(bm_tatami, (tx, sy, ez + 0.02), (1.75, 4.6, 0.04))
    add_box(bm_tatami, (0.0, sy + 2.25, ez + 0.02), (3.1, 0.95, 0.04))

    # Central Nine-Seals Altar Pedestal + glowing cyan/gold rune block + front offering chest + censers
    ay = sy + 0.65
    add_box(bm_stone, (0.0, ay, ez + 0.16), (2.7, 2.4, 0.32))
    add_box(bm_stone, (0.0, ay, ez + 0.85), (1.15, 1.15, 1.05))
    add_box(bm_rune, (0.0, ay, ez + 0.90), (1.22, 1.22, 0.52))
    add_box(bm_stone, (0.0, ay, ez + 1.52), (1.45, 1.45, 0.28))
    add_box(bm_rune, (0.0, ay, ez + 1.72), (0.72, 0.72, 0.14))
    add_box(bm_wood, (0.0, sy - 1.25, ez + 0.32), (1.05, 0.62, 0.62))
    add_box(bm_gold, (0.0, sy - 1.57, ez + 0.32), (0.30, 0.04, 0.30))
    for bx in (-1.30, 1.30):
        add_cylinder(bm_gold, (bx, sy - 0.15, ez + 0.32), (bx, sy - 0.15, ez + 0.75), 0.20, 0.25, 10)

    # Left wall folding screen, side altar shelf & bronze censer; Right wall scroll table (ref 06)
    add_box(bm_gold, (-3.15, sy + 1.75, ez + 1.05), (1.6, 0.10, 1.85), (0, 0, 0.32))
    add_box(bm_wood, (-3.40, sy - 0.75, ez + 0.45), (0.65, 2.4, 0.90))
    add_cylinder(bm_gold, (-2.65, sy + 0.65, ez), (-2.65, sy + 0.65, ez + 0.65), 0.26, 0.32, 10)
    add_box(bm_wood, (3.35, sy - 1.25, ez + 0.42), (0.65, 1.6, 0.84))

    add_shimenawa_rope(bm_rope, bm_shide, (-1.8, sy + 2.55, ez + 2.75), (1.8, sy + 2.55, ez + 2.75), sag=0.18, max_r=0.12)
    add_shimenawa_rope(bm_rope, bm_shide, (3.45, sy - 1.6, ez + 2.75), (3.45, sy + 1.6, ez + 2.75), sag=0.18, max_r=0.12)
    for lx in (-1.8, 1.8):
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, sy - 0.7, ez + 2.65), radius=0.16, height=0.38)

    finish_bmesh(bm_wood, "LiveShrine_Wood", col, parent=parent, mat=mats["wood"])
    finish_bmesh(bm_dark, "LiveShrine_Dark", col, parent=parent, mat=mats["wood_dark"])
    finish_bmesh(bm_tatami, "LiveShrine_Tatami", col, parent=parent, mat=mats["tatami"])
    finish_bmesh(bm_stone, "LiveShrine_Stone", col, parent=parent, mat=mats["stone"])
    finish_bmesh(bm_gold, "LiveShrine_Gold", col, parent=parent, mat=mats["gold"])
    finish_bmesh(bm_rune, "LiveShrine_Runes", col, parent=parent, mat=mats["seal_rune"], planar_fit=True)
    finish_bmesh(bm_glow, "LiveShrine_Lanterns", col, parent=parent, mat=mats["lantern_glow"])
    finish_bmesh(bm_rope, "LiveShrine_Shimenawa", col, parent=parent, mat=mats["shimenawa"])
    finish_bmesh(bm_shide, "LiveShrine_Shide", col, parent=parent, mat=mats["shide_white"])


def build_live_interior_mansion_and_dojo(
    col, mats, parent, mx=1.5, my=6.5, gz=3.10, dx=-11.5, dy=9.0, dz=2.60, u2z=8.90
):
    """Reference-accurate Council Hall (ref 08) + Private Study Alcove (ref 09) + Connected Dojo Wing + 2F Royal Quarters."""
    bm_wood, bm_dark, bm_red = bmesh.new(), bmesh.new(), bmesh.new()
    bm_plaster, bm_tatami, bm_gold, bm_glow = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    bm_futon, bm_blossom = bmesh.new(), bmesh.new()
    bm_roof, bm_ramp = bmesh.new(), bmesh.new()

    # 1. Main Council Hall (X[mx-8..mx+8], Y[my-5.6..my+5.6], Z=gz)
    _add_tatami_grid(bm_tatami, bm_wood, mx - 0.5, my - 0.4, gz, 5, 8, 1.85, 1.05, add_subfloor=False)
    # Sect Leader Throne Dais at Back (my + 3.9) with balustrade, throne, side tables, banners, screens & censers (ref 08)
    add_box(bm_wood, (mx, my + 3.9, gz + 0.25), (8.0, 2.9, 0.50))
    add_stairs(bm_wood, (mx, my + 1.80, gz), 3.6, 0.70, 0.50, 2, direction="+Y", bm_ramp=bm_ramp, ramp_flush=True)
    for side in (-1.0, 1.0):
        add_box(bm_red, (mx + side * 2.9, my + 2.48, gz + 0.92), (2.2, 0.12, 0.10))
        add_box(bm_red, (mx + side * 2.9, my + 2.48, gz + 0.70), (0.12, 0.12, 0.45))
        add_box(bm_dark, (mx + side * 1.15, my + 4.15, gz + 0.85), (0.75, 0.65, 0.68))  # Side tables
        add_box(bm_red, (mx + side * 1.8, my + 5.35, gz + 2.2), (0.70, 0.06, 1.85))     # Flanking banners
        add_box(bm_gold, (mx + side * 4.4, my + 4.6, gz + 1.35), (2.0, 0.10, 1.65), (0, 0, side * 0.20))
        add_cylinder(bm_gold, (mx + side * 2.2, my + 2.8, gz + 0.5), (mx + side * 2.2, my + 2.8, gz + 1.15), 0.30, 0.34, 10)
        _add_floor_lantern(bm_dark, bm_glow, (mx + side * 4.8, my + 1.5, gz), h=0.92)
        _add_floor_lantern(bm_dark, bm_glow, (mx + side * 4.6, my - 3.6, gz), h=0.92)
    add_box(bm_dark, (mx, my + 4.15, gz + 0.85), (1.2, 1.0, 0.7))
    add_box(bm_dark, (mx, my + 4.60, gz + 1.65), (1.2, 0.18, 1.5))
    add_box(bm_gold, (mx, my + 4.55, gz + 2.20), (0.85, 0.12, 0.45))
    add_curved_roof_shell(bm_roof, (mx, my + 4.35), gz + 3.10, 4.6, 1.8, 0.85, 0.3, 0.10, 8, 5, 0.20, 0.12)
    add_box(bm_red, (mx, my + 5.35, gz + 2.1), (2.0, 0.08, 2.4))
    add_box(bm_gold, (mx, my + 5.30, gz + 2.1), (1.2, 0.06, 1.7))

    # Central War Strategy Table + Scroll Map + Brush Rack + 8 Zabuton Cushions (ref 08)
    add_box(bm_dark, (mx - 0.6, my - 1.2, gz + 0.44), (1.9, 4.2, 0.13))
    for tx in (mx - 1.3, mx + 0.1):
        for ty in (my - 2.9, my - 1.2, my + 0.5):
            add_box(bm_dark, (tx, ty, gz + 0.21), (0.14, 0.14, 0.42))
    add_box(bm_plaster, (mx - 0.6, my - 1.2, gz + 0.52), (1.2, 2.6, 0.04))
    add_box(bm_dark, (mx - 0.1, my - 2.6, gz + 0.72), (0.10, 0.50, 0.44))  # Brush rack
    for side in (-1.0, 1.0):
        for cy in (my - 2.6, my - 1.6, my - 0.6, my + 0.4):
            add_box(bm_tatami, (mx - 0.6 + side * 1.45, cy, gz + 0.08), (0.72, 0.72, 0.10))

    # East Private Study Alcove (ref 09: Bookshelves, Credenza, 3-tier Katana Rack, Scrolls, Desk & Tea Table)
    add_box(bm_dark, (mx + 6.4, my + 4.8, gz + 1.45), (2.4, 0.70, 2.9))
    add_box(bm_dark, (mx + 6.4, my + 2.2, gz + 0.45), (1.1, 2.8, 0.90))
    for sz in (1.25, 1.65, 2.05):
        add_box(bm_gold, (mx + 6.85, my + 2.2, gz + sz), (0.06, 1.55, 0.05))
    for sy in (my + 1.0, my + 3.4):
        add_box(bm_plaster, (mx + 6.88, sy, gz + 1.75), (0.04, 0.55, 1.15))
    add_box(bm_dark, (mx + 4.9, my + 1.6, gz + 0.72), (1.35, 2.4, 0.12))
    add_box(bm_plaster, (mx + 4.9, my + 1.6, gz + 0.80), (0.95, 1.7, 0.04))
    add_box(bm_dark, (mx + 5.2, my - 1.8, gz + 0.36), (1.35, 1.0, 0.09))
    add_box(bm_plaster, (mx + 5.2, my - 1.8, gz + 0.48), (0.24, 0.24, 0.18))
    _add_floor_lantern(bm_dark, bm_glow, (mx + 6.6, my - 3.6, gz), h=0.78)

    # Crimson interior colonnade pilasters & ceiling trim beams (kept clear of East windows, West Dojo passage & 2F stairwell!)
    for py in (-5.58, -2.10, 0.15, 3.25, 5.58):
        add_box(bm_red, (mx - 7.98, my + py, gz + 2.02), (0.22, 0.22, 3.96))
    for py in (-5.58, -0.05, 5.58):
        add_box(bm_red, (mx + 7.98, my + py, gz + 2.02), (0.22, 0.22, 3.96))
    add_box(bm_red, (mx + 4.8, my, gz + 3.90), (0.20, 11.2, 0.24))
    for by in (-3.6, 4.2):
        add_box(bm_red, (mx, my + by, gz + 3.90), (15.8, 0.20, 0.24))
    add_box(bm_red, (5.6, 6.9, gz + 3.90), (8.0, 0.20, 0.24))

    # 2. Connected West Dojo Wing (X[dx-3.7..dx+3.7], Y[dy-5.8..dy+5.8], Z=dz) (Dojo Props Sheet)
    _add_tatami_grid(bm_tatami, bm_wood, dx, dy - 0.3, dz, 3, 8, 1.8, 1.0, add_subfloor=False)
    add_box(bm_wood, (dx, dy + 4.5, dz + 0.22), (5.2, 1.9, 0.44))
    add_box(bm_dark, (dx, dy + 4.9, dz + 1.55), (1.8, 0.70, 1.9))
    add_box(bm_gold, (dx, dy + 4.52, dz + 1.85), (1.0, 0.08, 1.2))
    # Ornate weapon racks along West wall & solid North-East wall segment (East passage Y[6.8..9.6] kept 100% open!)
    add_box(bm_dark, (dx - 3.35, dy, dz + 0.95), (0.45, 4.6, 1.9))
    for wy in (-1.6, -0.5, 0.6, 1.7):
        add_cylinder(bm_wood, (dx - 3.35, dy + wy, dz + 0.2), (dx - 3.35, dy + wy, dz + 2.1), 0.04, 0.03, 6)
    add_box(bm_dark, (dx + 3.35, dy + 3.1, dz + 0.95), (0.45, 3.2, 1.9))
    for wy in (2.0, 2.75, 3.5, 4.25):
        add_cylinder(bm_wood, (dx + 3.35, dy + wy, dz + 0.2), (dx + 3.35, dy + wy, dz + 2.1), 0.04, 0.03, 6)
    # 2 Wing-Chun wooden training dummies + 2 straw archery targets on tripod stands
    for tx in (dx - 1.9, dx + 1.9):
        add_cylinder(bm_wood, (tx, dy + 2.2, dz), (tx, dy + 2.2, dz + 1.75), 0.17, 0.15, 8)
        add_box(bm_dark, (tx, dy + 2.2, dz + 1.25), (0.85, 0.12, 0.12))
        add_cylinder(bm_plaster, (tx, dy - 2.3, dz + 1.25), (tx, dy - 2.05, dz + 1.25), 0.52, 0.52, 10)
        add_box(bm_dark, (tx, dy - 2.2, dz + 0.62), (0.14, 0.45, 1.25))

    # 3. 2F Royal Council Quarters (u2z=8.90, East Lounge X[+2.0..+7.6] & South Walkway Y[+2.5..+4.0])
    _add_tatami_grid(bm_tatami, bm_wood, 4.85, 6.50, u2z, 3, 7, 1.80, 1.00, add_subfloor=False)
    add_box(bm_tatami, (-1.6, 3.2, u2z + 0.02), (5.4, 1.45, 0.04))
    _add_futon_bed(bm_plaster, bm_futon, 5.65, 8.35, u2z, rot_90=False)
    add_box(bm_gold, (6.95, 8.35, u2z + 0.90), (0.10, 2.4, 1.80), (0.0, 0.0, 0.14))
    _add_study_desk_set(bm_dark, bm_plaster, bm_gold, bm_futon, bm_glow, bm_blossom, 4.75, 5.15, u2z)
    _add_oshiire_closet(bm_dark, bm_wood, bm_plaster, 2.65, 10.25, u2z, w=2.40, d=0.72, h=2.30, use_wood_panels=True)
    _add_chabudai_tea_set(bm_dark, bm_plaster, bm_futon, 3.10, 7.60, u2z)

    for lx, ly, lz in [
        (mx + 3.2, my - 1.5, gz + 3.0), (mx + 2.4, my + 2.8, gz + 3.0),
        (dx, dy, dz + 2.85),
        (3.6, 5.2, u2z + 2.45), (5.4, 8.2, u2z + 2.45), (-2.0, 3.2, u2z + 2.45),
    ]:
        add_detailed_hanging_lantern(bm_dark, bm_glow, (lx, ly, lz), radius=0.18, height=0.42)

    finish_bmesh(bm_wood, "LiveMansion_Wood", col, parent=parent, mat=mats["wood"])
    finish_bmesh(bm_dark, "LiveMansion_Cedar", col, parent=parent, mat=mats["wood_dark"])
    finish_bmesh(bm_red, "LiveMansion_Crimson", col, parent=parent, mat=mats["shrine_red"])
    finish_bmesh(bm_plaster, "LiveMansion_Plaster", col, parent=parent, mat=mats["plaster"])
    finish_bmesh(bm_tatami, "LiveMansion_Tatami", col, parent=parent, mat=mats["tatami"])
    finish_bmesh(bm_futon, "LiveMansion_Futon", col, parent=parent, mat=mats["futon_blue"])
    finish_bmesh(bm_blossom, "LiveMansion_Bonsai", col, parent=parent, mat=mats["blossom"])
    finish_bmesh(bm_gold, "LiveMansion_Gold", col, parent=parent, mat=mats["gold"])
    finish_bmesh(bm_glow, "LiveMansion_Lanterns", col, parent=parent, mat=mats["lantern_glow"])
    finish_bmesh(bm_roof, "LiveMansion_Canopy", col, parent=parent, mat=mats["roof"], smooth=True, edge_split_deg=35)
    finish_bmesh(bm_ramp, "LiveMansion_RampCol", col, parent=parent, mat=mats["ramp_col"], hide_render=True)
