"""
Procedural painterly anime texture generator for Zone 1 (Sakura Harbour).
Generates seamless 512x512 hand-painted-style PNGs via NumPy so both Blender Cycles
and Godot 4 Mobile Renderer display rich Genshin / Wuthering Waves stylized surfaces
matching refs/zone01/*.png with minimal memory and crisp detail.
"""

import os
import struct
import zlib
import numpy as np


def _write_png(filepath, rgba_uint8):
    """Write an (H, W, 4) uint8 array as a valid PNG without requiring Pillow."""
    h, w, c = rgba_uint8.shape
    assert c == 4
    raw = b"".join(b"\x00" + rgba_uint8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw, level=6)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(png)


def _tile_noise(size, grid_res, seed):
    """Smooth tileable 2D value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((grid_res, grid_res), dtype=np.float32)
    coords = np.linspace(0, grid_res, size, endpoint=False, dtype=np.float32)
    x0 = np.floor(coords).astype(np.int32) % grid_res
    x1 = (x0 + 1) % grid_res
    fx = coords - np.floor(coords)
    sx = fx * fx * (3.0 - 2.0 * fx)

    ix0, jx0 = np.meshgrid(x0, x0, indexing="ij")
    ix1, jx1 = np.meshgrid(x1, x1, indexing="ij")
    wx = sx[:, None]
    wy = sx[None, :]

    c00 = grid[ix0, jx0]
    c10 = grid[ix1, jx0]
    c01 = grid[ix0, jx1]
    c11 = grid[ix1, jx1]

    nx0 = c00 * (1.0 - wx) + c10 * wx
    nx1 = c01 * (1.0 - wx) + c11 * wx
    return nx0 * (1.0 - wy) + nx1 * wy


def _fbm(size, octaves=(8, 16, 32, 64), weights=(0.5, 0.25, 0.15, 0.10), seed=1):
    acc = np.zeros((size, size), dtype=np.float32)
    for idx, (res, w) in enumerate(zip(octaves, weights)):
        acc += w * _tile_noise(size, res, seed + idx * 31)
    return acc / sum(weights)


def _to_rgba(rgb_float):
    rgb = np.clip(rgb_float * 255.0, 0, 255).astype(np.uint8)
    alpha = np.full((rgb.shape[0], rgb.shape[1], 1), 255, dtype=np.uint8)
    return np.concatenate([rgb, alpha], axis=2)


def generate_all_textures(out_dir):
    """Create all painterly Zone 1 textures and return a dict of name -> filepath."""
    os.makedirs(out_dir, exist_ok=True)
    S = 512
    paths = {}

    def save(name, rgb):
        p = os.path.join(out_dir, f"{name}.png")
        _write_png(p, _to_rgba(rgb))
        paths[name] = p

    u = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, u)

    # 1. Warm Weathered Wood Planks (piers, bridge, house siding, decks - ref 01 & 02)
    grain = _fbm(S, octaves=(6, 24, 64), weights=(0.45, 0.35, 0.20), seed=11)
    streak = _tile_noise(S, 48, seed=17)
    plank_idx = np.floor(vv * 10.0)
    plank_var = ((np.sin(plank_idx * 12.9898) * 43758.5453) % 1.0) * 0.16 - 0.08
    seam_v = np.abs((vv * 10.0) % 1.0 - 0.5)
    seam = np.clip((0.48 - seam_v) * 65.0, 0.0, 1.0)
    base_wood = np.array([0.48, 0.33, 0.20], dtype=np.float32)
    hi_wood = np.array([0.70, 0.52, 0.34], dtype=np.float32)
    t = np.clip(grain * 0.65 + streak * 0.35 + plank_var, 0.0, 1.0)[..., None]
    wood_rgb = base_wood * (1.0 - t) + hi_wood * t
    wood_rgb *= (0.50 + 0.50 * seam[..., None])
    save("tex_wood_warm", wood_rgb)

    # 2. Dark Cedar Framing Wood (espresso warm beams & mullions)
    dark_t = np.clip(_fbm(S, (8, 32, 64), (0.5, 0.3, 0.2), seed=23), 0, 1)[..., None]
    dark_wood = np.array([0.19, 0.12, 0.08]) * (1 - dark_t) + np.array([0.33, 0.22, 0.15]) * dark_t
    save("tex_wood_dark", dark_wood)

    # 3. Crimson Shrine Lacquer (ref 03 vibrant vermilion)
    lac_n = _fbm(S, (8, 16, 32), (0.55, 0.30, 0.15), seed=37)[..., None]
    crimson = np.array([0.66, 0.12, 0.10]) * (1 - lac_n) + np.array([0.88, 0.22, 0.16]) * lac_n
    save("tex_shrine_crimson", crimson)

    # 4. Slate-Indigo Roof Tiles with crisp tile ribs & subtle moss (ref 01 & 07)
    row_t = (vv * 14.0) % 1.0
    col_t = (uu * 18.0) % 1.0
    tile_curve = np.sin(col_t * np.pi) * 0.55 + 0.45
    tile_step = np.clip((0.92 - row_t) * 32.0, 0.0, 1.0)
    moss_n = _fbm(S, (6, 12, 24), (0.5, 0.3, 0.2), seed=43)
    moss_mask = np.clip((moss_n - 0.72) * 2.2, 0.0, 0.24)[..., None]
    roof_base = np.array([0.16, 0.22, 0.34]) + np.array([0.13, 0.18, 0.26]) * tile_curve[..., None]
    roof_rgb = roof_base * (0.64 + 0.36 * tile_step[..., None])
    roof_rgb = roof_rgb * (1.0 - moss_mask) + np.array([0.28, 0.46, 0.28]) * moss_mask
    save("tex_roof_slate", roof_rgb)

    # 5. Warm Plaster & Aged Stucco Cream
    pl_n = _fbm(S, (6, 16, 32), (0.5, 0.3, 0.2), seed=51)[..., None]
    plaster = np.array([0.84, 0.80, 0.72]) * (1 - pl_n) + np.array([0.95, 0.92, 0.86]) * pl_n
    save("tex_plaster_cream", plaster)

    # 6. Shoji Rice-Paper + Cedar Lattice Grid (ref 01, 06, 10, 12)
    gx = np.abs((uu * 6.0) % 1.0 - 0.5)
    gy = np.abs((vv * 8.0) % 1.0 - 0.5)
    grid_mask = ((gx > 0.42) | (gy > 0.41)).astype(np.float32)[..., None]
    paper_n = _fbm(S, (8, 24, 48), (0.5, 0.3, 0.2), seed=59)[..., None]
    paper_col = np.array([0.90, 0.86, 0.76]) + paper_n * np.array([0.09, 0.09, 0.08])
    mullion_col = np.array([0.25, 0.18, 0.13])
    shoji_rgb = paper_col * (1.0 - grid_mask) + mullion_col * grid_mask
    save("tex_shoji_paper", shoji_rgb)

    # 7. Sunlit Flagstone Cobblestone with subtle grass/moss seams (ref 01, 07, 14)
    stone_n = _fbm(S, (8, 16, 32), (0.5, 0.3, 0.2), seed=61)
    warp_u = uu + (stone_n - 0.5) * 0.03
    warp_v = vv + (_tile_noise(S, 12, seed=67) - 0.5) * 0.03
    cx = (warp_u * 6.0) % 1.0 - 0.5
    cy = ((warp_v * 6.0) + 0.5 * (np.floor(warp_u * 6.0) % 2)) % 1.0 - 0.5
    dist_edge = np.maximum(np.abs(cx), np.abs(cy))
    mortar = np.clip((0.45 - dist_edge) * 26.0, 0.0, 1.0)
    stone_var = ((np.sin(np.floor(warp_u * 6.0) * 19.3 + np.floor(warp_v * 6.0) * 41.7) * 913.1) % 1.0) * 0.12 - 0.06
    cob_c = np.array([0.56, 0.56, 0.53]) + (stone_n + stone_var)[..., None] * np.array([0.20, 0.19, 0.17])
    cob_rgb = cob_c * mortar[..., None] + np.array([0.38, 0.44, 0.34]) * (1.0 - mortar[..., None])
    save("tex_cobblestone", cob_rgb)

    # 8. Coastal Cliff Rock Strata (chunky painterly anime sandstone blocks, organic crevices & moss) + Normal Map
    rock_warp = _fbm(S, (4, 8, 16), (0.55, 0.30, 0.15), seed=71)
    rock_warp2 = _fbm(S, (4, 12, 24), (0.50, 0.35, 0.15), seed=171)
    rock_macro = _fbm(S, (4, 8, 16), (0.60, 0.25, 0.15), seed=271)

    # Organic broken horizontal sedimentary beds (varied thick/thin sandstone slabs, NO uniform ruled stripes)
    v_w = vv + (rock_warp - 0.5) * 0.16 + np.sin(uu * np.pi * 2.0 + rock_macro * 2.5) * 0.035
    strata_a = (v_w * 1.0) % 1.0
    strata_b = (v_w * 2.0 + 0.43) % 1.0
    layer_id = np.floor(v_w * 2.0)
    layer_tone = ((np.sin(layer_id * 19.7 + 2.3) * 4375.5) % 1.0) * 0.16 - 0.08

    # Soft shaded undercuts + sunlit upper lip highlights along geological breaks (crisp anime contrast)
    bed_break_a = np.clip((_tile_noise(S, 8, seed=77) - 0.14) * 1.55, 0.18, 1.0)
    bed_break_b = np.clip((_tile_noise(S, 12, seed=177) - 0.20) * 1.55, 0.14, 1.0)
    ledge_a = np.exp(-((strata_a - 0.05) ** 2) / 0.0026) * 0.78 * bed_break_a
    ledge_b = np.exp(-((strata_b - 0.04) ** 2) / 0.0018) * 0.54 * bed_break_b
    lip_hi = np.exp(-((strata_a - 0.12) ** 2) / 0.0036) * 0.28 * bed_break_a
    strata_step = np.clip(strata_a * 0.60 + strata_b * 0.40, 0.0, 1.0)

    # Branching, irregular vertical/diagonal fracture cracks via domain-warped ridge noise (zero grid)
    ridge_a = 1.0 - np.abs(_fbm(S, (6, 12, 24), (0.55, 0.30, 0.15), seed=75) * 2.0 - 1.0)
    ridge_b = 1.0 - np.abs(_fbm(S, (8, 16, 32), (0.50, 0.35, 0.15), seed=175) * 2.0 - 1.0)
    u_frac = (uu * 2.0 + (rock_warp2 - 0.5) * 0.45 + vv * 0.22) % 1.0
    diag_crack = np.exp(-((u_frac - 0.5) ** 2) / 0.0009) * np.clip((_tile_noise(S, 6, seed=275) - 0.32) * 2.4, 0.0, 1.0)
    vert_crack = np.clip(np.maximum(ridge_a ** 12.0, (ridge_b ** 16.0) * 0.80) + diag_crack * 0.62, 0.0, 1.0)

    rock_n = _fbm(S, (6, 16, 36), (0.54, 0.30, 0.16), seed=73)
    rock_fine = _tile_noise(S, 48, seed=79)
    rock_t = np.clip(
        0.26 * strata_step + 0.42 * rock_n + 0.10 * rock_fine + 0.10 * rock_macro + layer_tone + lip_hi + 0.08,
        0.0, 1.0,
    )
    crevice_dark = np.clip((ledge_a + ledge_b) * 0.72 + vert_crack * 0.74, 0.0, 0.86)
    rock_t = np.clip(rock_t * (1.0 - crevice_dark * 0.78), 0.0, 1.0)[..., None]

    # Rich Genshin/Wuthering Waves warm golden-tan sandstone palette with deep cool-umber crevice shadows
    col_shadow = np.array([0.28, 0.22, 0.17], dtype=np.float32)
    col_mid = np.array([0.62, 0.51, 0.38], dtype=np.float32)
    col_hi = np.array([0.88, 0.77, 0.59], dtype=np.float32)
    low_t = np.clip(rock_t * 2.0, 0.0, 1.0)
    hi_t = np.clip((rock_t - 0.5) * 2.0, 0.0, 1.0)
    rock_rgb = np.where(rock_t < 0.5, col_shadow * (1.0 - low_t) + col_mid * low_t, col_mid * (1.0 - hi_t) + col_hi * hi_t)

    # Subtle weathered coastal moss/lichen tint near damp crevices & shaded pockets
    moss_patch = np.clip((_fbm(S, (6, 14, 28), (0.55, 0.30, 0.15), seed=183) - 0.58) * 2.6, 0.0, 1.0)
    moss_tint = (moss_patch * np.clip(0.35 + crevice_dark * 0.85, 0.0, 1.0) * 0.22)[..., None]
    rock_rgb = rock_rgb * (1.0 - moss_tint) + np.array([0.32, 0.41, 0.24], dtype=np.float32) * moss_tint
    save("tex_cliff_rock", rock_rgb)

    # Matching tileable tangent-space normal map for sandstone strata & rock facets
    height_map = (
        0.34 * (1.0 - strata_a)
        + 0.16 * (1.0 - strata_b)
        + 0.34 * rock_n
        + 0.10 * rock_fine
        - 0.36 * (ledge_a + ledge_b)
        - 0.34 * vert_crack
    ).astype(np.float32)
    dh_du = (np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)) * 3.4
    dh_dv = (np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)) * 3.4
    nz = np.ones_like(height_map)
    inv_len = 1.0 / np.sqrt(dh_du * dh_du + dh_dv * dh_dv + nz * nz)
    nrm_rgb = np.stack([
        (-dh_du * inv_len) * 0.5 + 0.5,
        (-dh_dv * inv_len) * 0.5 + 0.5,
        (nz * inv_len) * 0.5 + 0.5,
    ], axis=2)
    save("tex_cliff_rock_normal", nrm_rgb)

    # 8b. Distant Coastal Ridge & Horizon Mountain Atmospheric Gradient Textures (v=0 sea mist -> v=1 crisp hazy crest)
    ridge_n = _fbm(S, (6, 16, 32), (0.5, 0.3, 0.2), seed=131)
    ridge_striation = _fbm(S, (12, 24, 48), (0.55, 0.30, 0.15), seed=231)
    # Note: in PNG axis 0 is top (v=1), bottom is (v=0), so h_v = 1.0 - vv gives 0 at base, 1 at crest
    h_v = 1.0 - vv
    mist_base = np.exp(-((h_v / 0.36) ** 2))[..., None]
    mist_band = (np.exp(-(((h_v - 0.38 + (ridge_n - 0.5) * 0.12) / 0.11) ** 2)) * 0.22)[..., None]
    ridge_col_low = np.array([0.24, 0.44, 0.49], dtype=np.float32)
    ridge_col_hi = np.array([0.34, 0.52, 0.65], dtype=np.float32)
    ridge_mist = np.array([0.64, 0.80, 0.90], dtype=np.float32)
    rt = np.clip(h_v * 0.76 + (ridge_n - 0.5) * 0.16 + (ridge_striation - 0.5) * 0.08, 0.0, 1.0)[..., None]
    ridge_rgb = ridge_col_low * (1.0 - rt) + ridge_col_hi * rt
    ridge_rgb = ridge_rgb * (1.0 - mist_base * 0.78) + ridge_mist * (mist_base * 0.78)
    ridge_rgb = ridge_rgb * (1.0 - mist_band) + np.array([0.70, 0.84, 0.93], dtype=np.float32) * mist_band
    save("tex_distant_ridge", ridge_rgb)

    far_n = _fbm(S, (6, 14, 28), (0.55, 0.30, 0.15), seed=137)
    far_col_low = np.array([0.48, 0.66, 0.81], dtype=np.float32)
    far_col_hi = np.array([0.56, 0.72, 0.87], dtype=np.float32)
    far_mist = np.array([0.72, 0.85, 0.95], dtype=np.float32)
    ft = np.clip(h_v * 0.78 + (far_n - 0.5) * 0.12, 0.0, 1.0)[..., None]
    far_rgb = far_col_low * (1.0 - ft) + far_col_hi * ft
    far_rgb = far_rgb * (1.0 - mist_base * 0.84) + far_mist * (mist_base * 0.84)
    save("tex_distant_mountain", far_rgb)

    # 9. Lush Painterly Emerald-Sage Meadow Grass (balanced sunlit anime green, not neon)
    grass_n = _fbm(S, (6, 16, 40), (0.5, 0.3, 0.2), seed=83)[..., None]
    blade_n = _tile_noise(S, 64, seed=89)[..., None]
    grass_rgb = np.array([0.19, 0.41, 0.18]) * (1 - grass_n) + np.array([0.37, 0.59, 0.25]) * grass_n
    grass_rgb *= (0.93 + 0.10 * blade_n)
    save("tex_grass_meadow", grass_rgb)

    # 10. Golden Coastal Sand (ref 02 & 05)
    sand_n = _fbm(S, (8, 20, 48), (0.5, 0.3, 0.2), seed=97)[..., None]
    sand_rgb = np.array([0.78, 0.70, 0.50]) * (1 - sand_n) + np.array([0.93, 0.85, 0.66]) * sand_n
    save("tex_sand_shore", sand_rgb)

    # 11. Crisp Luminous Pink Sakura Blossom Canopy (rich layered petal depth)
    sak_n = _fbm(S, (8, 24, 48), (0.5, 0.3, 0.2), seed=107)[..., None]
    petal_dapple = _tile_noise(S, 48, seed=109)[..., None]
    sak_t = np.clip(sak_n * 0.55 + petal_dapple * 0.45, 0.0, 1.0)
    sak_rgb = np.array([0.84, 0.36, 0.58]) * (1 - sak_t) + np.array([1.00, 0.79, 0.89]) * sak_t
    save("tex_sakura_petal", sak_rgb)

    # 12. Brushed Antique Gold Trim
    g_n = _fbm(S, (8, 24, 48), (0.5, 0.3, 0.2), seed=113)[..., None]
    gold_rgb = np.array([0.70, 0.52, 0.18]) * (1 - g_n) + np.array([0.96, 0.80, 0.36]) * g_n
    save("tex_gold_trim", gold_rgb)

    # 13. Tatami Mat & Warm Hardwood Interior Floor
    tat_weave = np.sin(uu * 240.0) * 0.03 + _fbm(S, (8, 32, 64), (0.5, 0.3, 0.2), seed=127) * 0.14
    border_u = np.clip((np.abs(uu - 0.5) - 0.45) * 40.0, 0.0, 1.0)
    border_v = np.clip((np.abs(vv - 0.5) - 0.45) * 40.0, 0.0, 1.0)
    border = np.maximum(border_u, border_v)[..., None]
    tat_rgb = np.array([0.73, 0.70, 0.46]) + tat_weave[..., None]
    tat_rgb = tat_rgb * (1.0 - border) + np.array([0.16, 0.22, 0.19]) * border
    save("tex_tatami", tat_rgb)

    # 14. Glowing Cyan & Gold Nine-Seals Rune Texture
    dx = uu - 0.5
    dy = vv - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    ring1 = np.exp(-((r - 0.36) ** 2) / 0.0005)
    ring2 = np.exp(-((r - 0.24) ** 2) / 0.0004)
    spokes = np.exp(-((np.abs(np.sin(ang * 4.5))) ** 2) / 0.015) * (r < 0.38) * (r > 0.12)
    diamond = np.exp(-((np.abs(dx) + np.abs(dy) - 0.28) ** 2) / 0.0004)
    cyan_glow = np.clip(ring1 + spokes * 0.8, 0, 1)[..., None] * np.array([0.25, 0.95, 1.0])
    gold_glow = np.clip(ring2 + diamond, 0, 1)[..., None] * np.array([1.0, 0.85, 0.30])
    rune_rgb = np.array([0.12, 0.15, 0.18]) + cyan_glow + gold_glow
    save("tex_seal_rune", rune_rgb)

    return paths
