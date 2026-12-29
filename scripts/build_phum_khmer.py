#!/usr/bin/env python3
"""
Generate a real-photo-grounded 3D Traditional Cambodian Village (ភូមិខ្មែរ)
as a self-contained binary glTF 2.0 file (assets/phum_khmer.glb) with embedded
procedural PBR textures (baseColor, normal, metallicRoughness) and accompanying
assets/village_metadata.json for Google Filament WebGL2/WASM.

Architectural proportions and materials are derived directly from the downloaded
Wikimedia Commons reference photos in assets/references/:
  - ref_waterside_village.jpg  (Cambodian Cultural Village waterside compound)
  - ref_village_settlement.jpg (Cambo_161.jpg classic two-tiered Pteas Khmer)
  - ref_rural_stilt_house.jpg  (Cambo_167.jpg humble thatched rural house)
  - ref_angkor_khmer_house.jpg (Sunburst gable, curved finials, sugar palms)
  - ref_roof_types.jpg         (Bayon bas-relief Khmer roof typology)
"""

import io
import json
import math
import os
import struct
import sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_khmer import make_character_textures, build_khmer_character_and_pier

OUT_DIR = "/home/antigravity/phum-khmer-filament/assets"
GLB_PATH = os.path.join(OUT_DIR, "phum_khmer.glb")
META_PATH = os.path.join(OUT_DIR, "village_metadata.json")
os.makedirs(OUT_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Procedural Tileable Noise & PBR Texture Helpers
# ---------------------------------------------------------------------------

def tileable_fbm(size, octaves=4, base_freq=4, seed=42):
    """Fast tileable periodic fBM using bilinear-interpolated grid noise."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    total = 0.0
    yy = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)
    xx = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)
    gx, gy = np.meshgrid(xx, yy)
    for o in range(octaves):
        freq = base_freq * (2 ** o)
        if freq >= size:
            break
        grid = rng.random((freq, freq), dtype=np.float32)
        fx = gx * freq
        fy = gy * freq
        ix = np.floor(fx).astype(np.int32) % freq
        iy = np.floor(fy).astype(np.int32) % freq
        ix1 = (ix + 1) % freq
        iy1 = (iy + 1) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        n00 = grid[iy, ix]
        n10 = grid[iy, ix1]
        n01 = grid[iy1, ix]
        n11 = grid[iy1, ix1]
        nx0 = n00 * (1.0 - tx) + n10 * tx
        nx1 = n01 * (1.0 - tx) + n11 * tx
        acc += (nx0 * (1.0 - ty) + nx1 * ty) * amp
        total += amp
        amp *= 0.5
    return acc / max(total, 1e-6)


def height_to_normal(h, strength=2.5):
    """Convert periodic heightmap [0..1] to OpenGL tangent-space normal RGB uint8."""
    dx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    dy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx = -dx * strength
    ny = dy * strength  # Flip Y for glTF/OpenGL normal convention
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv_len * 0.5 + 0.5),
        (ny * inv_len * 0.5 + 0.5),
        (nz * inv_len * 0.5 + 0.5),
    ], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def pack_mr(roughness, metallic=None):
    """glTF metallicRoughness texture: G=roughness, B=metallic."""
    r = np.zeros_like(roughness)
    g = np.clip(roughness * 255.0, 0, 255).astype(np.uint8)
    if metallic is None:
        b = np.zeros_like(g)
    else:
        b = np.clip(metallic * 255.0, 0, 255).astype(np.uint8)
    return np.stack([r.astype(np.uint8), g, b], axis=-1)


def png_bytes(arr, mode="RGB"):
    img = Image.fromarray(arr, mode=mode)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def make_all_textures():
    """Synthesize high-craft PBR texture sets grounded in the reference photos."""
    sz = 256
    yy, xx = np.meshgrid(
        np.linspace(0, 1, sz, endpoint=False, dtype=np.float32),
        np.linspace(0, 1, sz, endpoint=False, dtype=np.float32),
        indexing="ij",
    )
    textures = {}

    # 1. Dark Aged Khmer Hardwood (stilts, beams, railings, pier, roof bargeboards)
    n1 = tileable_fbm(sz, 4, 4, seed=11)
    n2 = tileable_fbm(sz, 3, 16, seed=12)
    grain = 0.5 + 0.5 * np.sin((xx * 26.0 + n1 * 4.2) * 2.0 * math.pi)
    grain = grain * 0.65 + n2 * 0.35
    h = np.clip(grain * 0.8 + n1 * 0.2, 0, 1)
    base = np.stack([
        0.16 + 0.14 * h,
        0.10 + 0.09 * h,
        0.065 + 0.055 * h,
    ], axis=-1)
    textures["dark_wood"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h, 2.2)),
        "mr": png_bytes(pack_mr(0.56 + 0.22 * (1.0 - h))),
    }

    # 2. Horizontal Clapboard Timber Walls (Cambo_161.jpg weathered warm grey-brown planks)
    n_plank = tileable_fbm(sz, 4, 4, seed=21)
    boards = 12.0
    by = (yy * boards) % 1.0
    bid = np.floor(yy * boards)
    board_var = (np.sin(bid * 17.3 + 1.1) * 0.5 + 0.5) * 0.16
    lap_shadow = np.clip(by * 5.0, 0.25, 1.0)
    wood_streak = 0.5 + 0.5 * np.sin((yy * 48.0 + n_plank * 3.0) * 2.0 * math.pi)
    h_w = np.clip(by * 0.72 + wood_streak * 0.18 + n_plank * 0.1, 0, 1)
    base = np.stack([
        (0.32 + board_var + 0.10 * wood_streak) * lap_shadow,
        (0.25 + board_var * 0.85 + 0.08 * wood_streak) * lap_shadow,
        (0.19 + board_var * 0.72 + 0.06 * wood_streak) * lap_shadow,
    ], axis=-1)
    textures["clapboard"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_w, 3.8)),
        "mr": png_bytes(pack_mr(0.72 + 0.16 * (1.0 - wood_streak))),
    }

    # 3. Vertical Weathered Rural Boards (Cambo_167.jpg silvered driftwood & honey timber)
    n_vb = tileable_fbm(sz, 4, 4, seed=26)
    vboards = 14.0
    vx = (xx * vboards) % 1.0
    vbid = np.floor(xx * vboards)
    vvar = (np.sin(vbid * 23.7 + 0.5) * 0.5 + 0.5)
    seam = np.where((vx < 0.06) | (vx > 0.94), 0.38, 1.0)
    vgrain = 0.5 + 0.5 * np.sin((xx * 56.0 + n_vb * 2.2) * 2.0 * math.pi)
    h_vb = np.clip(seam * 0.65 + vgrain * 0.20 + n_vb * 0.15, 0, 1)
    base = np.stack([
        (0.30 + 0.20 * vvar + 0.05 * vgrain) * seam,
        (0.27 + 0.16 * vvar + 0.05 * vgrain) * seam,
        (0.22 + 0.12 * vvar + 0.04 * vgrain) * seam,
    ], axis=-1)
    textures["vert_wood"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_vb, 3.4)),
        "mr": png_bytes(pack_mr(0.78 + 0.14 * (1.0 - vgrain))),
    }

    # 4. Warm Sun-Baked Terracotta Fish-Scale Roof Tiles (ref_waterside_village + Cambo_161)
    n_t = tileable_fbm(sz, 4, 8, seed=31)
    cols = 14.0
    rows = 12.0
    ry_idx = np.floor(yy * rows)
    tx = (xx * cols + (ry_idx % 2) * 0.5) % 1.0
    ty = (yy * rows) % 1.0
    tid_x = np.floor(xx * cols + (ry_idx % 2) * 0.5)
    tile_hash = np.sin(tid_x * 12.9898 + ry_idx * 78.233) * 43758.5453
    tile_var = tile_hash - np.floor(tile_hash)
    # Scallop arch shape
    dx_c = (tx - 0.5) * 2.0
    arch = np.sqrt(np.clip(1.0 - dx_c * dx_c * 0.72, 0.0, 1.0))
    step = np.clip(ty * 1.15, 0.0, 1.0)
    grout = np.where((tx < 0.05) | (tx > 0.95), 0.52, 1.0)
    edge_dark = np.clip((1.0 - ty) * 6.5, 0.42, 1.0)
    h_tile = np.clip((0.35 + 0.45 * arch + 0.2 * (1.0 - step)) * grout, 0, 1)
    moss = np.clip((n_t - 0.56) * 2.8, 0.0, 1.0) * 0.35
    r_c = (0.58 + 0.26 * tile_var) * edge_dark * grout * (1.0 - moss) + 0.22 * moss
    g_c = (0.24 + 0.14 * tile_var) * edge_dark * grout * (1.0 - moss) + 0.19 * moss
    b_c = (0.10 + 0.06 * tile_var) * edge_dark * grout * (1.0 - moss) + 0.09 * moss
    # Sun-baked golden patches as seen in ref_waterside_village.jpg
    bright = np.where(tile_var > 0.72, 1.18, 1.0)
    base = np.stack([r_c * bright, g_c * bright, b_c * bright], axis=-1)
    textures["terracotta"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_tile, 4.5)),
        "mr": png_bytes(pack_mr(0.58 + 0.26 * n_t)),
    }

    # 5. Woven Sugar-Palm Thatch (ដំបូលស្បូវ - Cambo_167.jpg golden-grey fibrous layers)
    n_th = tileable_fbm(sz, 4, 8, seed=41)
    straw = 0.5 + 0.5 * np.sin((xx * 95.0 + n_th * 5.0) * 2.0 * math.pi)
    layer_y = (yy * 9.0) % 1.0
    layer_sh = np.clip(layer_y * 3.8, 0.35, 1.0)
    h_th = np.clip(straw * 0.55 + (1.0 - layer_y) * 0.3 + n_th * 0.15, 0, 1)
    base = np.stack([
        (0.42 + 0.18 * straw + 0.08 * n_th) * layer_sh,
        (0.35 + 0.14 * straw + 0.07 * n_th) * layer_sh,
        (0.24 + 0.09 * straw + 0.05 * n_th) * layer_sh,
    ], axis=-1)
    textures["thatch"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_th, 4.2)),
        "mr": png_bytes(pack_mr(0.86 + 0.12 * n_th)),
    }

    # 6. Woven Split Bamboo Wall (ជញ្ជាំងឫស្សីត្បាញ)
    n_bm = tileable_fbm(sz, 3, 8, seed=51)
    wx = xx * 16.0
    wy = yy * 16.0
    cell = (np.floor(wx) + np.floor(wy)) % 2
    strip_h = 0.5 + 0.5 * np.sin((wy % 1.0) * math.pi)
    strip_v = 0.5 + 0.5 * np.sin((wx % 1.0) * math.pi)
    h_bm = np.where(cell == 0, strip_h, strip_v)
    shade = 0.65 + 0.35 * h_bm
    base = np.stack([
        (0.56 + 0.08 * n_bm) * shade,
        (0.45 + 0.07 * n_bm) * shade,
        (0.28 + 0.05 * n_bm) * shade,
    ], axis=-1)
    textures["bamboo"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_bm, 3.6)),
        "mr": png_bytes(pack_mr(0.68 + 0.18 * (1.0 - h_bm))),
    }

    # 7. Painted Traditional Khmer Gable Pediment (Cambo_161.jpg turquoise/gold/lotus sunburst)
    img = Image.new("RGB", (sz, sz), (62, 50, 42))
    dr = ImageDraw.Draw(img)
    # Radiating sunburst from center-bottom (matches Angkor house & Cambo_161)
    cx, cy = sz // 2, int(sz * 0.72)
    for k in range(28):
        ang0 = math.pi + (k / 28.0) * math.pi
        ang1 = math.pi + ((k + 0.5) / 28.0) * math.pi
        r = sz * 0.95
        p1 = (cx + math.cos(ang0) * r, cy + math.sin(ang0) * r)
        p2 = (cx + math.cos(ang1) * r, cy + math.sin(ang1) * r)
        col = (212, 162, 62) if k % 2 == 0 else (76, 152, 148)
        dr.polygon([(cx, cy), p1, p2], fill=col)
    # Layered lotus petals at base
    for r_l, col in [(62, (218, 128, 134)), (46, (68, 158, 144)), (30, (238, 192, 68)), (16, (250, 224, 128))]:
        dr.ellipse([cx - r_l, cy - r_l, cx + r_l, cy + r_l], fill=col, outline=(72, 48, 28), width=2)
    ped_arr = np.array(img, dtype=np.uint8)
    ped_h = np.mean(ped_arr.astype(np.float32) / 255.0, axis=-1)
    textures["pediment"] = {
        "color": png_bytes(ped_arr),
        "normal": png_bytes(height_to_normal(ped_h, 2.8)),
        "mr": png_bytes(pack_mr(0.46 + 0.16 * (1.0 - ped_h), np.where(ped_arr[:, :, 0] > 195, 0.35, 0.0))),
    }

    # 8. Cambodian Laterite Earth & Village Footpath (ផ្លូវដីក្រហម)
    n_e = tileable_fbm(sz, 5, 4, seed=61)
    n_p = tileable_fbm(sz, 3, 24, seed=62)
    h_e = np.clip(n_e * 0.72 + n_p * 0.28, 0, 1)
    base = np.stack([
        0.48 + 0.18 * h_e,
        0.34 + 0.12 * h_e,
        0.22 + 0.08 * h_e,
    ], axis=-1)
    textures["laterite"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_e, 2.8)),
        "mr": png_bytes(pack_mr(0.84 + 0.12 * (1.0 - h_e))),
    }

    # 9. Tropical Grass & Monsoon Paddy Turf
    n_g = tileable_fbm(sz, 5, 6, seed=71)
    n_g2 = tileable_fbm(sz, 3, 32, seed=72)
    h_g = np.clip(n_g * 0.65 + n_g2 * 0.35, 0, 1)
    base = np.stack([
        0.16 + 0.14 * h_g,
        0.28 + 0.20 * h_g,
        0.09 + 0.07 * h_g,
    ], axis=-1)
    textures["grass"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_g, 2.6)),
        "mr": png_bytes(pack_mr(0.86 + 0.10 * (1.0 - h_g))),
    }

    # 10. Ringed Sugar Palm Bark (ដើមត្នោត)
    n_pb = tileable_fbm(sz, 4, 6, seed=81)
    rings = 0.5 + 0.5 * np.sin((yy * 28.0 + n_pb * 1.6) * 2.0 * math.pi)
    h_pb = np.clip(rings * 0.7 + n_pb * 0.3, 0, 1)
    base = np.stack([
        0.24 + 0.16 * h_pb,
        0.20 + 0.13 * h_pb,
        0.16 + 0.10 * h_pb,
    ], axis=-1)
    textures["palm_bark"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_pb, 4.0)),
        "mr": png_bytes(pack_mr(0.82 + 0.12 * (1.0 - rings))),
    }

    # 11. Tileable Lotus Pond Water Ripple (calm glassy olive-jade pond matching ref_waterside_village.jpg)
    n_wt1 = tileable_fbm(sz, 3, 2, seed=91)
    n_wt2 = tileable_fbm(sz, 2, 5, seed=92)
    h_wt = np.clip(0.5 + 0.16 * (n_wt1 - 0.5) + 0.08 * (n_wt2 - 0.5), 0.0, 1.0)
    base = np.stack([
        0.16 + 0.06 * h_wt,
        0.26 + 0.08 * h_wt,
        0.17 + 0.05 * h_wt,
    ], axis=-1)
    textures["water_ripple"] = {
        "color": png_bytes(np.clip(base * 255, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_wt, 0.55)),
        "mr": png_bytes(pack_mr(np.full((sz, sz), 0.07, dtype=np.float32), np.full((sz, sz), 0.12, dtype=np.float32))),
    }

    # 12. Procedural stylized 3D Khmer villager textures (skin, eye, hair, linen, krama, sampot)
    textures.update(make_character_textures(tileable_fbm, height_to_normal, pack_mr, png_bytes))

    return textures


# ---------------------------------------------------------------------------
# Lightweight Multi-Material Indexed Mesh Builder
# ---------------------------------------------------------------------------

class MeshPart:
    def __init__(self, material_name):
        self.material_name = material_name
        self.pos = []
        self.nor = []
        self.uv = []
        self.idx = []

    def add_tri(self, p0, p1, p2, uv0=(0, 0), uv1=(1, 0), uv2=(0, 1), normal=None):
        if normal is None:
            e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            nx = e1[1] * e2[2] - e1[2] * e2[1]
            ny = e1[2] * e2[0] - e1[0] * e2[2]
            nz = e1[0] * e2[1] - e1[1] * e2[0]
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            if ln < 1e-7:
                return
            normal = (nx / ln, ny / ln, nz / ln)
        base = len(self.pos)
        self.pos.extend([p0, p1, p2])
        self.nor.extend([normal, normal, normal])
        self.uv.extend([uv0, uv1, uv2])
        self.idx.extend([base, base + 1, base + 2])

    def add_quad(self, p0, p1, p2, p3, u_scale=1.0, v_scale=1.0, u0=0.0, v0=0.0, normal=None):
        """CCW quad p0-p1-p2-p3."""
        if normal is None:
            e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            nx = e1[1] * e2[2] - e1[2] * e2[1]
            ny = e1[2] * e2[0] - e1[0] * e2[2]
            nz = e1[0] * e2[1] - e1[1] * e2[0]
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            if ln < 1e-7:
                return
            normal = (nx / ln, ny / ln, nz / ln)
        base = len(self.pos)
        self.pos.extend([p0, p1, p2, p3])
        self.nor.extend([normal, normal, normal, normal])
        self.uv.extend([
            (u0, v0),
            (u0 + u_scale, v0),
            (u0 + u_scale, v0 + v_scale),
            (u0, v0 + v_scale),
        ])
        self.idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])


def rot_y(pt, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return (pt[0] * c + pt[2] * s, pt[1], -pt[0] * s + pt[2] * c)


def xform(pt, origin=(0, 0, 0), yaw=0.0):
    rx, ry, rz = rot_y(pt, yaw)
    return (rx + origin[0], ry + origin[1], rz + origin[2])


class NodeBuilder:
    def __init__(self, name, origin=(0, 0, 0), yaw=0.0, translation=None, rotation=None, children=None, local_space=False):
        self.name = name
        self.origin = origin
        self.yaw = yaw
        self.translation = list(translation) if translation is not None else None
        self.rotation = list(rotation) if rotation is not None else None
        self.children = list(children) if children is not None else []
        self.local_space = local_space
        self.parts = {}

    def part(self, mat):
        if mat not in self.parts:
            self.parts[mat] = MeshPart(mat)
        return self.parts[mat]

    def xf(self, p):
        if self.local_space:
            return p
        return xform(p, self.origin, self.yaw)

    def box(self, mat, cx, cy, cz, sx, sy, sz, uv_tile=1.0, rot_z=0.0, rot_x=0.0):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
        ]
        cz_, sz_ = math.cos(rot_z), math.sin(rot_z)
        cx_, sx_ = math.cos(rot_x), math.sin(rot_x)
        world_c = []
        for x, y, z in corners:
            if rot_z != 0.0:
                x, y = x * cz_ - y * sz_, x * sz_ + y * cz_
            if rot_x != 0.0:
                y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
            world_c.append(self.xf((x + cx, y + cy, z + cz)))
        mp = self.part(mat)
        # CCW outward faces
        faces = [
            (4, 5, 6, 7, sx * uv_tile, sy * uv_tile),  # +Z
            (1, 0, 3, 2, sx * uv_tile, sy * uv_tile),  # -Z
            (5, 1, 2, 6, sz * uv_tile, sy * uv_tile),  # +X
            (0, 4, 7, 3, sz * uv_tile, sy * uv_tile),  # -X
            (7, 6, 2, 3, sx * uv_tile, sz * uv_tile),  # +Y
            (0, 1, 5, 4, sx * uv_tile, sz * uv_tile),  # -Y
        ]
        for a, b, c, d, us, vs in faces:
            mp.add_quad(world_c[a], world_c[b], world_c[c], world_c[d], us, vs)

    def cylinder(self, mat, x, y0, y1, z, r_bot, r_top=None, segs=10, uv_v=1.0, tilt=(0, 0)):
        if r_top is None:
            r_top = r_bot
        mp = self.part(mat)
        for i in range(segs):
            a0 = (i / segs) * 2.0 * math.pi
            a1 = ((i + 1) / segs) * 2.0 * math.pi
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            p0 = self.xf((x + r_bot * c0, y0, z + r_bot * s0))
            p1 = self.xf((x + r_bot * c1, y0, z + r_bot * s1))
            p2 = self.xf((x + tilt[0] + r_top * c1, y1, z + tilt[1] + r_top * s1))
            p3 = self.xf((x + tilt[0] + r_top * c0, y1, z + tilt[1] + r_top * s0))
            mp.add_quad(p0, p3, p2, p1, 1.0 / segs * 2.0, uv_v, u0=(i / segs) * 2.0, v0=0.0)
        # Top cap
        ct = self.xf((x + tilt[0], y1, z + tilt[1]))
        for i in range(segs):
            a0 = (i / segs) * 2.0 * math.pi
            a1 = ((i + 1) / segs) * 2.0 * math.pi
            p0 = self.xf((x + tilt[0] + r_top * math.cos(a0), y1, z + tilt[1] + r_top * math.sin(a0)))
            p1 = self.xf((x + tilt[0] + r_top * math.cos(a1), y1, z + tilt[1] + r_top * math.sin(a1)))
            mp.add_tri(ct, p1, p0, (0.5, 0.5), (1, 0), (0, 1))

    def lathe(self, mat, cx, cy, cz, profile, segs=14):
        """Revolve (radius, y) profile around vertical axis."""
        mp = self.part(mat)
        n_rings = len(profile)
        for j in range(n_rings - 1):
            r0, y0 = profile[j]
            r1, y1 = profile[j + 1]
            v0 = j / max(1, n_rings - 1)
            v1 = (j + 1) / max(1, n_rings - 1)
            for i in range(segs):
                a0 = (i / segs) * 2.0 * math.pi
                a1 = ((i + 1) / segs) * 2.0 * math.pi
                p0 = self.xf((cx + r0 * math.cos(a0), cy + y0, cz + r0 * math.sin(a0)))
                p1 = self.xf((cx + r0 * math.cos(a1), cy + y0, cz + r0 * math.sin(a1)))
                p2 = self.xf((cx + r1 * math.cos(a1), cy + y1, cz + r1 * math.sin(a1)))
                p3 = self.xf((cx + r1 * math.cos(a0), cy + y1, cz + r1 * math.sin(a0)))
                mp.add_quad(p0, p3, p2, p1, 1.0 / segs, v1 - v0, u0=i / segs, v0=v0)

    def quad_local(self, mat, p0, p1, p2, p3, u_scale=1.0, v_scale=1.0):
        self.part(mat).add_quad(self.xf(p0), self.xf(p1), self.xf(p2), self.xf(p3), u_scale, v_scale)

    def tri_local(self, mat, p0, p1, p2, uv0=(0, 0), uv1=(1, 0), uv2=(0.5, 1)):
        self.part(mat).add_tri(self.xf(p0), self.xf(p1), self.xf(p2), uv0, uv1, uv2)

    def beam_between(self, mat, a, b, thickness=0.10):
        """Axis-approximate rectangular timber beam from point a to b."""
        dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln < 1e-4:
            return
        ux, uy, uz = dx / ln, dy / ln, dz / ln
        # Pick orthogonal basis
        ref = (0, 1, 0) if abs(uy) < 0.9 else (1, 0, 0)
        rx = uy * ref[2] - uz * ref[1]
        ry = uz * ref[0] - ux * ref[2]
        rz = ux * ref[1] - uy * ref[0]
        rl = math.sqrt(rx * rx + ry * ry + rz * rz)
        rx, ry, rz = rx / rl * thickness * 0.5, ry / rl * thickness * 0.5, rz / rl * thickness * 0.5
        qx = (uy * rz - uz * ry)
        qy = (uz * rx - ux * rz)
        qz = (ux * ry - uy * rx)
        pts_a = [
            (a[0] - rx - qx, a[1] - ry - qy, a[2] - rz - qz),
            (a[0] + rx - qx, a[1] + ry - qy, a[2] + rz - qz),
            (a[0] + rx + qx, a[1] + ry + qy, a[2] + rz + qz),
            (a[0] - rx + qx, a[1] - ry + qy, a[2] - rz + qz),
        ]
        pts_b = [
            (b[0] - rx - qx, b[1] - ry - qy, b[2] - rz - qz),
            (b[0] + rx - qx, b[1] + ry - qy, b[2] + rz - qz),
            (b[0] + rx + qx, b[1] + ry + qy, b[2] + rz + qz),
            (b[0] - rx + qx, b[1] - ry + qy, b[2] - rz + qz),
        ]
        for i in range(4):
            j = (i + 1) % 4
            self.quad_local(mat, pts_a[i], pts_a[j], pts_b[j], pts_b[i], thickness, ln * 0.5)
        self.quad_local(mat, pts_a[3], pts_a[2], pts_a[1], pts_a[0], thickness, thickness)
        self.quad_local(mat, pts_b[0], pts_b[1], pts_b[2], pts_b[3], thickness, thickness)


# ---------------------------------------------------------------------------
# Architectural Khmer Helpers (Derived from Reference Photos)
# ---------------------------------------------------------------------------

def add_lantern(nb, lx, ly, lz, light_list, label):
    """Add physical Khmer hanging wooden/brass lantern & record world light coords."""
    nb.beam_between("dark_wood", (lx, ly + 0.36, lz), (lx, ly + 0.14, lz), 0.03)
    nb.cylinder("dark_wood", lx, ly + 0.10, ly + 0.15, lz, 0.15, 0.05, segs=8)
    nb.cylinder("lantern_glow", lx, ly - 0.10, ly + 0.10, lz, 0.095, 0.095, segs=10)
    nb.cylinder("dark_wood", lx, ly - 0.14, ly - 0.10, lz, 0.12, 0.09, segs=8)
    wx, wy, wz = nb.xf((lx, ly, lz))
    light_list.append({"label": label, "position": [round(wx, 3), round(wy, 3), round(wz, 3)]})


def add_water_jar(nb, x, y, z, scale=1.0):
    """Glossy glazed brown stoneware rainwater jar (ពាងទឹក)."""
    prof = [
        (0.18 * scale, 0.0),
        (0.32 * scale, 0.24 * scale),
        (0.35 * scale, 0.48 * scale),
        (0.28 * scale, 0.68 * scale),
        (0.21 * scale, 0.78 * scale),
        (0.24 * scale, 0.84 * scale),
        (0.19 * scale, 0.84 * scale),
        (0.17 * scale, 0.74 * scale),
    ]
    nb.lathe("glazed_jar", x, y, z, prof, segs=14)
    # Dark water surface inside jar mouth
    nb.cylinder("dark_water", x, y + 0.74 * scale, y + 0.75 * scale, z, 0.18 * scale, 0.18 * scale, segs=12)


def add_khmer_gable_roof(nb, cx, cz, half_w, half_d, eave_y, peak_y, mat="terracotta",
                         overhang_x=0.65, overhang_z=0.72, barge_mat="dark_wood",
                         finials=True, painted_pediment=False, ridge_poles=False):
    """Authentic steep Khmer gable roof (ដំបូលហោជាង) with upturned finials."""
    rx = half_w + overhang_x
    rz = half_d + overhang_z
    # Curved slight Khmer slope using 3 segments per side for elegance
    steps = 3
    for side in (-1, 1):
        for s in range(steps):
            t0 = s / steps
            t1 = (s + 1) / steps
            # Concave sweeping Khmer pitch
            x0 = side * (t0 * rx)
            x1 = side * (t1 * rx)
            y0 = peak_y - (peak_y - eave_y) * (t0 ** 0.82)
            y1 = peak_y - (peak_y - eave_y) * (t1 ** 0.82)
            thick = 0.09
            if side == 1:
                nb.quad_local(mat, (x0, y0, -rz), (x0, y0, rz), (x1, y1, rz), (x1, y1, -rz), rz * 0.65, (t1 - t0) * 1.4)
                nb.quad_local(barge_mat, (x1, y1 - thick, -rz), (x1, y1 - thick, rz), (x0, y0 - thick, rz), (x0, y0 - thick, -rz), 1.0, 1.0)
            else:
                nb.quad_local(mat, (x1, y1, -rz), (x1, y1, rz), (x0, y0, rz), (x0, y0, -rz), rz * 0.65, (t1 - t0) * 1.4)
                nb.quad_local(barge_mat, (x0, y0 - thick, -rz), (x0, y0 - thick, rz), (x1, y1 - thick, rz), (x1, y1 - thick, -rz), 1.0, 1.0)

    # Ridge cap beam
    nb.box(barge_mat, cx, peak_y + 0.06, cz, 0.22, 0.16, rz * 2.08)

    # Triangular Gable Pediments (ហោជាង) front & back
    ped_mat = "pediment" if painted_pediment else "clapboard"
    for end_s in (-1, 1):
        gz = cz + end_s * (half_d + 0.06)
        if end_s == 1:
            nb.tri_local(ped_mat, (-half_w, eave_y + 0.04, gz), (half_w, eave_y + 0.04, gz), (0.0, peak_y - 0.05, gz),
                         (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))
        else:
            nb.tri_local(ped_mat, (half_w, eave_y + 0.04, gz), (-half_w, eave_y + 0.04, gz), (0.0, peak_y - 0.05, gz),
                         (0.0, 0.0), (1.0, 0.0), (0.5, 1.0))

        # Carved bargeboards (ជើងក្លោង) framing the outer gable overhang
        bz = cz + end_s * (rz + 0.02)
        nb.beam_between(barge_mat, (-rx, eave_y - 0.02, bz), (0.0, peak_y + 0.12, bz), 0.14)
        nb.beam_between(barge_mat, (rx, eave_y - 0.02, bz), (0.0, peak_y + 0.12, bz), 0.14)

        if finials:
            # Upturned gable apex finial (ជហ្វា) matching ref_waterside_village & ref_angkor
            nb.beam_between(barge_mat, (0.0, peak_y + 0.05, bz), (0.0, peak_y + 0.56, bz + end_s * 0.14), 0.09)
            nb.beam_between("gold_trim", (0.0, peak_y + 0.35, bz + end_s * 0.08), (0.0, peak_y + 0.62, bz + end_s * 0.18), 0.06)
            # Upturned corner horn tips (កន្ទុយហង្ស / កន្ទុយមាន់)
            for side in (-1, 1):
                nb.beam_between(barge_mat, (side * rx, eave_y, bz),
                                (side * (rx + 0.34), eave_y + 0.42, bz + end_s * 0.04), 0.10)

    # Authentic crossed ridge-weight bamboo poles from Cambo_167.jpg!
    if ridge_poles:
        for zoff in (-rz * 0.72, -rz * 0.24, rz * 0.24, rz * 0.72):
            nb.beam_between("bamboo", (-0.52, peak_y - 0.26, cz + zoff), (0.14, peak_y + 0.36, cz + zoff), 0.07)
            nb.beam_between("bamboo", (0.52, peak_y - 0.26, cz + zoff), (-0.14, peak_y + 0.36, cz + zoff), 0.07)


def add_hipped_skirt_roof(nb, half_w, half_d, inner_w, inner_d, eave_y, top_y, mat="terracotta", barge_mat="dark_wood"):
    """4-sided hipped lower roof (ដំបូលប៉ិត / សំយាប) as in Cambo_161.jpg."""
    # Front (+Z) & Back (-Z) slopes
    nb.quad_local(mat, (-half_w, eave_y, half_d), (half_w, eave_y, half_d),
                  (inner_w, top_y, inner_d), (-inner_w, top_y, inner_d), half_w * 0.9, 1.3)
    nb.quad_local(mat, (half_w, eave_y, -half_d), (-half_w, eave_y, -half_d),
                  (-inner_w, top_y, -inner_d), (inner_w, top_y, -inner_d), half_w * 0.9, 1.3)
    # Right (+X) & Left (-X) slopes
    nb.quad_local(mat, (half_w, eave_y, half_d), (half_w, eave_y, -half_d),
                  (inner_w, top_y, -inner_d), (inner_w, top_y, inner_d), half_d * 0.9, 1.3)
    nb.quad_local(mat, (-half_w, eave_y, -half_d), (-half_w, eave_y, half_d),
                  (-inner_w, top_y, inner_d), (-inner_w, top_y, -inner_d), half_d * 0.9, 1.3)
    # Dark underside soffit
    nb.quad_local(barge_mat, (half_w, eave_y - 0.08, half_d), (-half_w, eave_y - 0.08, half_d),
                  (-inner_w, top_y - 0.08, inner_d), (inner_w, top_y - 0.08, inner_d), 1, 1)
    nb.quad_local(barge_mat, (-half_w, eave_y - 0.08, -half_d), (half_w, eave_y - 0.08, -half_d),
                  (inner_w, top_y - 0.08, -inner_d), (-inner_w, top_y - 0.08, -inner_d), 1, 1)
    nb.quad_local(barge_mat, (half_w, eave_y - 0.08, -half_d), (half_w, eave_y - 0.08, half_d),
                  (inner_w, top_y - 0.08, inner_d), (inner_w, top_y - 0.08, -inner_d), 1, 1)
    nb.quad_local(barge_mat, (-half_w, eave_y - 0.08, half_d), (-half_w, eave_y - 0.08, -half_d),
                  (-inner_w, top_y - 0.08, -inner_d), (-inner_w, top_y - 0.08, inner_d), 1, 1)
    # Hip ridge beams & exposed rafter tails (ចុងផាល from Cambo_161.jpg)
    for sx in (-1, 1):
        for sz in (-1, 1):
            nb.beam_between(barge_mat, (sx * half_w, eave_y + 0.02, sz * half_d),
                            (sx * inner_w, top_y + 0.04, sz * inner_d), 0.14)
            # Corner ceramic finial
            nb.cylinder("gold_trim", sx * (half_w - 0.12), eave_y + 0.05, eave_y + 0.28, sz * (half_d - 0.12), 0.07, 0.02, segs=6)
    for tx in np.linspace(-half_w + 0.5, half_w - 0.5, 9):
        nb.box(barge_mat, float(tx), eave_y - 0.08, half_d - 0.12, 0.08, 0.09, 0.36)
        nb.box(barge_mat, float(tx), eave_y - 0.08, -half_d + 0.12, 0.08, 0.09, 0.36)
    for tz in np.linspace(-half_d + 0.5, half_d - 0.5, 9):
        nb.box(barge_mat, half_w - 0.12, eave_y - 0.08, float(tz), 0.36, 0.09, 0.08)
        nb.box(barge_mat, -half_w + 0.12, eave_y - 0.08, float(tz), 0.36, 0.09, 0.08)


def add_railing(nb, a, b, height=0.82, post_step=0.42):
    """Vertical-baluster timber railing matching Cambo_161.jpg & ref_waterside_village.jpg."""
    dx, dz = b[0] - a[0], b[2] - a[2]
    ln = math.sqrt(dx * dx + dz * dz)
    nb.beam_between("dark_wood", (a[0], a[1] + height, a[2]), (b[0], b[1] + height, b[2]), 0.09)
    nb.beam_between("dark_wood", (a[0], a[1] + 0.14, a[2]), (b[0], b[1] + 0.14, b[2]), 0.06)
    nb.box("dark_wood", a[0], a[1] + height * 0.52, a[2], 0.13, height + 0.06, 0.13)
    nb.box("dark_wood", b[0], b[1] + height * 0.52, b[2], 0.13, height + 0.06, 0.13)
    n = max(2, int(ln / post_step))
    for i in range(1, n):
        t = i / n
        px = a[0] + dx * t
        pz = a[2] + dz * t
        nb.box("dark_wood", px, a[1] + height * 0.48, pz, 0.048, height * 0.72, 0.048)


def add_staircase(nb, start_x, start_y, start_z, end_x, end_y, end_z, width=1.15, steps=9):
    """Odd-numbered traditional Khmer wooden staircase (ជណ្ដើរ ៩ កាំ / ៧ កាំ)."""
    dx, dy, dz = end_x - start_x, end_y - start_y, end_z - start_z
    horiz = math.sqrt(dx * dx + dz * dz)
    perp_x = -dz / max(horiz, 1e-4) * (width * 0.5)
    perp_z = dx / max(horiz, 1e-4) * (width * 0.5)
    # Stringers
    for s in (-1, 1):
        nb.beam_between("dark_wood",
                        (start_x + s * perp_x, start_y, start_z + s * perp_z),
                        (end_x + s * perp_x, end_y, end_z + s * perp_z), 0.11)
        # Handrail
        nb.beam_between("dark_wood",
                        (start_x + s * perp_x, start_y + 0.84, start_z + s * perp_z),
                        (end_x + s * perp_x, end_y + 0.84, end_z + s * perp_z), 0.075)
        # Rail posts
        nb.box("dark_wood", start_x + s * perp_x, start_y + 0.45, start_z + s * perp_z, 0.09, 0.90, 0.09)
        nb.box("dark_wood", end_x + s * perp_x, end_y + 0.45, end_z + s * perp_z, 0.09, 0.90, 0.09)
    # Treads
    yaw_tread = math.atan2(dx, dz)
    for k in range(steps):
        t = (k + 0.5) / steps
        tx = start_x + dx * t
        ty = start_y + dy * t
        tz = start_z + dz * t
        nb.box("clapboard", tx, ty, tz, width, 0.06, 0.24, uv_tile=0.8)


# ---------------------------------------------------------------------------
# Village Buildings & Landmarks
# ---------------------------------------------------------------------------

def build_pteas_khmer(light_list):
    """Hero traditional double-tiered Khmer stilt house (ផ្ទះខ្មែរ) matching Cambo_161 & Angkor ref."""
    nb = NodeBuilder("Pteas_Khmer", origin=(-6.8, 0.0, -3.2), yaw=0.22)
    floor_y = 2.25
    w, d = 7.4, 5.6
    ver_d = 1.65

    # Ground concrete/laterite pad under the house (matches Cambo_161.jpg)
    nb.box("laterite", 0.0, 0.04, 0.5, w + 1.4, 0.10, d + ver_d + 1.2, uv_tile=0.35)

    # 3x4 grid of sturdy dark hardwood stilts (សសរ) on stone footing pads (ជើងតាង)
    xs = [-3.3, -1.1, 1.1, 3.3]
    zs = [-2.5, -0.3, 1.9, 3.6]
    for sx in xs:
        for sz in zs:
            nb.box("stone", sx, 0.14, sz, 0.42, 0.24, 0.42)
            nb.cylinder("dark_wood", sx, 0.24, floor_y, sz, 0.155, 0.14, segs=10)

    # Floor framing beams & wide timber deck including full-width front veranda (រានហាល)
    for sx in xs:
        nb.box("dark_wood", sx, floor_y - 0.12, 0.55, 0.18, 0.22, 6.8)
    for sz in zs:
        nb.box("dark_wood", 0.0, floor_y - 0.04, sz, 7.2, 0.16, 0.18)
    nb.box("dark_wood", 0.0, floor_y + 0.06, 0.55, w + 0.35, 0.12, d + ver_d + 0.35, uv_tile=0.4)

    # Upper wooden house cabin (horizontal clapboard walls from Cambo_161.jpg)
    wall_h = 2.85
    cab_cz = -0.35
    cab_d = 4.9
    nb.box("clapboard", 0.0, floor_y + 0.12 + wall_h * 0.5, cab_cz, w - 0.35, wall_h, cab_d, uv_tile=0.32)

    # Corner & front veranda timber posts
    for sx in [-3.48, -1.1, 1.1, 3.48]:
        nb.box("dark_wood", sx, floor_y + 0.12 + wall_h * 0.5, cab_cz + cab_d * 0.5 + 0.04, 0.16, wall_h, 0.16)
    for sx in [-3.55, -1.1, 1.1, 3.55]:
        nb.box("dark_wood", sx, floor_y + 0.12 + wall_h * 0.5, 3.62, 0.15, wall_h, 0.15)

    # Paneled double entry door (right front, matching Cambo_161.jpg)
    door_z = cab_cz + cab_d * 0.5 + 0.06
    nb.box("dark_wood", 1.75, floor_y + 1.18, door_z, 1.38, 2.08, 0.14)
    nb.box("door_dark", 1.75, floor_y + 1.16, door_z + 0.04, 1.10, 1.88, 0.08)
    # Recessed paneled double shuttered window (left front, matching Cambo_161.jpg)
    nb.box("dark_wood", -1.65, floor_y + 1.48, door_z, 1.68, 1.48, 0.14)
    nb.box("door_dark", -1.65, floor_y + 1.48, door_z + 0.04, 1.36, 1.24, 0.08)
    # Side windows with angled propped wooden shutters
    for side in (-1, 1):
        wx = side * ((w - 0.35) * 0.5 + 0.04)
        nb.box("dark_wood", wx, floor_y + 1.48, cab_cz - 0.4, 0.14, 1.28, 1.36)
        nb.box("door_dark", wx + side * 0.03, floor_y + 1.48, cab_cz - 0.4, 0.08, 1.06, 1.08)
        nb.box("clapboard", wx + side * 0.36, floor_y + 1.98, cab_cz - 0.4, 0.72, 0.06, 1.18, rot_z=side * 0.52)

    # Veranda railing (រានហាល) across front and sides leaving right landing for staircase
    add_railing(nb, (-3.6, floor_y + 0.12, 3.62), (2.25, floor_y + 0.12, 3.62))
    add_railing(nb, (-3.6, floor_y + 0.12, 2.1), (-3.6, floor_y + 0.12, 3.62))
    add_railing(nb, (3.6, floor_y + 0.12, 2.1), (3.6, floor_y + 0.12, 3.62))

    # Side-front 9-step wooden staircase + landing (matches Cambo_161.jpg right stair)
    nb.box("dark_wood", 3.65, floor_y + 0.06, 3.62, 1.6, 0.12, 1.6)
    nb.cylinder("dark_wood", 4.3, 0.0, floor_y, 4.3, 0.11, 0.10, segs=8)
    nb.cylinder("dark_wood", 4.3, 0.0, floor_y, 2.95, 0.11, 0.10, segs=8)
    add_staircase(nb, 2.95, floor_y + 0.08, 3.85, 2.95, 0.04, 6.25, width=1.18, steps=9)

    # Lower 4-sided hipped terracotta tile skirt roof (ដំបូលក្រោម)
    skirt_eave = floor_y + wall_h + 0.04
    skirt_top = skirt_eave + 1.68
    add_hipped_skirt_roof(nb, half_w=4.55, half_d=4.45, inner_w=2.15, inner_d=2.25,
                          eave_y=skirt_eave, top_y=skirt_top, mat="terracotta")

    # Upper steep Khmer gabled roof with painted lotus/sunburst pediment (ហោជាង)
    add_khmer_gable_roof(nb, cx=0.0, cz=-0.1, half_w=2.25, half_d=2.35,
                         eave_y=skirt_top - 0.15, peak_y=skirt_top + 2.85,
                         mat="terracotta", overhang_x=0.58, overhang_z=0.68,
                         finials=True, painted_pediment=True)

    # Attached lower bamboo-walled thatched kitchen wing (ផ្ទះបាយ) on left side (from Cambo_161.jpg)
    kx = -5.15
    k_floor = 1.65
    for sx in (-6.3, -4.0):
        for sz in (-2.0, 0.6):
            nb.cylinder("dark_wood", sx, 0.0, k_floor, sz, 0.11, 0.10, segs=8)
    nb.box("dark_wood", kx, k_floor + 0.05, -0.7, 2.8, 0.10, 3.1)
    nb.box("bamboo", kx, k_floor + 1.15, -0.7, 2.6, 2.15, 2.8, uv_tile=0.65)
    # Sloping palm-thatch lean-to kitchen roof
    nb.quad_local("thatch", (-6.85, k_floor + 1.98, -2.4), (-6.85, k_floor + 1.98, 1.0),
                  (-3.6, k_floor + 2.75, 1.0), (-3.6, k_floor + 2.75, -2.4), 1.6, 1.5)
    nb.quad_local("dark_wood", (-3.6, k_floor + 2.68, -2.4), (-3.6, k_floor + 2.68, 1.0),
                  (-6.85, k_floor + 1.91, 1.0), (-6.85, k_floor + 1.91, -2.4), 1.0, 1.0)

    # Shaded Under-House Living Space (ក្រោមផ្ទះ):
    # Wooden sitting platform (គ្រែឈើ) with woven mat
    nb.box("dark_wood", -1.45, 0.52, 0.9, 2.2, 0.10, 1.55)
    for lx in (-2.42, -0.48):
        for lz in (0.25, 1.55):
            nb.box("dark_wood", lx, 0.26, lz, 0.10, 0.48, 0.10)
    nb.box("bamboo", -1.45, 0.59, 0.9, 2.02, 0.03, 1.38, uv_tile=0.9)

    # Hanging woven hammock (អង្រឹង) slung between two front stilts
    n_h = 10
    p0 = (-1.1, 1.32, 3.6)
    p1 = (1.1, 1.32, 3.6)
    for i in range(n_h):
        t0, t1 = i / n_h, (i + 1) / n_h
        x0 = p0[0] + (p1[0] - p0[0]) * t0
        x1 = p0[0] + (p1[0] - p0[0]) * t1
        sag0 = 0.55 * math.sin(t0 * math.pi)
        sag1 = 0.55 * math.sin(t1 * math.pi)
        w0 = 0.08 + 0.34 * math.sin(t0 * math.pi)
        w1 = 0.08 + 0.34 * math.sin(t1 * math.pi)
        nb.quad_local("hammock", (x0, 1.32 - sag0, 3.6 - w0), (x1, 1.32 - sag1, 3.6 - w1),
                      (x1, 1.32 - sag1, 3.6 + w1), (x0, 1.32 - sag0, 3.6 + w0), 0.3, 0.4)

    # Glazed stoneware water jars (ពាងទឹក) beside the stairs and kitchen
    add_water_jar(nb, 4.15, 0.0, 5.2, scale=1.05)
    add_water_jar(nb, 4.95, 0.0, 4.65, scale=0.82)
    add_water_jar(nb, -5.85, 0.0, 1.45, scale=0.95)

    # Two glowing hanging lanterns (under-croft + front veranda)
    add_lantern(nb, 0.0, floor_y - 0.52, 1.65, light_list, "Pteas Khmer under-house")
    add_lantern(nb, 0.45, floor_y + 2.38, 3.15, light_list, "Pteas Khmer veranda")
    return nb


def build_pteas_rong_dorl(light_list):
    """Authentic humble rural Khmer house (ផ្ទះរោងដោល) matching Cambo_167.jpg."""
    nb = NodeBuilder("Pteas_Rong_Dorl", origin=(8.8, 0.0, -7.8), yaw=-0.42)
    floor_y = 1.92
    w, d = 5.4, 4.2

    # Slender round hardwood stilts (3x3 grid)
    for sx in (-2.4, 0.0, 2.4):
        for sz in (-1.85, 0.0, 1.85):
            nb.cylinder("dark_wood", sx, 0.0, floor_y, sz, 0.11, 0.095, segs=8)
    nb.box("dark_wood", 0.0, floor_y + 0.05, 0.0, w + 0.25, 0.12, d + 0.3)

    # Vertical weathered timber walls (Cambo_167.jpg)
    wall_h = 2.35
    nb.box("vert_wood", 0.0, floor_y + 0.11 + wall_h * 0.5, 0.0, w, wall_h, d, uv_tile=0.38)
    # Recessed open doorway & shuttered window
    nb.box("door_dark", 0.55, floor_y + 1.05, d * 0.5 + 0.04, 1.18, 1.85, 0.08)
    nb.box("dark_wood", -1.45, floor_y + 1.25, d * 0.5 + 0.04, 0.78, 0.92, 0.10)
    nb.box("door_dark", -1.45, floor_y + 1.25, d * 0.5 + 0.07, 0.56, 0.76, 0.06)

    # Attached rear/side lean-to kitchen wing
    nb.cylinder("dark_wood", 3.85, 0.0, 1.45, -1.5, 0.09, 0.085, segs=8)
    nb.cylinder("dark_wood", 3.85, 0.0, 1.45, 1.2, 0.09, 0.085, segs=8)
    nb.box("bamboo", 3.35, 2.25, -0.15, 1.35, 1.55, 2.9, uv_tile=0.7)
    nb.quad_local("thatch", (2.6, 3.32, -1.8), (2.6, 3.32, 1.55),
                  (4.35, 2.65, 1.55), (4.35, 2.65, -1.8), 1.4, 1.2)

    # Central 7-step wooden ladder stair leading directly up to the open door (Cambo_167.jpg)
    add_staircase(nb, 0.55, floor_y + 0.08, d * 0.5 + 0.05, 0.55, 0.02, d * 0.5 + 1.95, width=1.12, steps=7)

    # Thick sugar-palm thatch gable roof WITH crossed ridge-weight bamboo poles (Cambo_167.jpg)
    add_khmer_gable_roof(nb, cx=0.0, cz=0.0, half_w=w * 0.5, half_d=d * 0.5,
                         eave_y=floor_y + wall_h + 0.05, peak_y=floor_y + wall_h + 2.55,
                         mat="thatch", overhang_x=0.68, overhang_z=0.65,
                         barge_mat="dark_wood", finials=False, painted_pediment=False, ridge_poles=True)

    # Water jar & bench underneath
    add_water_jar(nb, -1.85, 0.0, 2.55, scale=0.88)
    nb.box("dark_wood", -0.8, 0.48, 0.2, 1.65, 0.09, 0.72)
    add_lantern(nb, 0.55, floor_y - 0.38, 1.75, light_list, "Rong Dorl porch")
    return nb


def build_pteas_pet_waterside(light_list):
    """Waterside hipped-roof Khmer stilt house (ផ្ទះប៉ិតមាត់ទឹក) matching ref_waterside_village.jpg."""
    nb = NodeBuilder("Pteas_Pet", origin=(10.2, 0.0, 3.8), yaw=-1.35)
    floor_y = 1.95
    w, d = 5.6, 4.6

    # Front stilts descend directly into the lotus pond bed (-0.85m)!
    for sx in (-2.5, 0.0, 2.5):
        for sz in (-2.1, 0.0, 2.1, 3.4):
            nb.cylinder("dark_wood", sx, -0.9, floor_y, sz, 0.145, 0.13, segs=10)
    nb.box("dark_wood", 0.0, floor_y + 0.06, 0.65, w + 0.35, 0.14, d + 2.5, uv_tile=0.4)

    # Dark teak horizontal plank cabin (matches ref_waterside_village left house)
    wall_h = 2.65
    nb.box("clapboard", 0.0, floor_y + 0.13 + wall_h * 0.5, -0.15, w - 0.3, wall_h, d - 0.3, uv_tile=0.36)
    nb.box("dark_wood", 0.0, floor_y + 1.15, 2.02, 1.25, 1.95, 0.12)
    nb.box("door_dark", 0.0, floor_y + 1.15, 2.06, 0.96, 1.75, 0.08)

    # Balcony railings overlooking the lotus pond
    add_railing(nb, (-2.85, floor_y + 0.13, 3.9), (2.85, floor_y + 0.13, 3.9))
    add_railing(nb, (-2.85, floor_y + 0.13, 2.0), (-2.85, floor_y + 0.13, 3.9))
    add_railing(nb, (2.85, floor_y + 0.13, 2.0), (2.85, floor_y + 0.13, 3.9))

    # Hipped terracotta roof + steep upper Khmer gable finial crown
    add_hipped_skirt_roof(nb, half_w=3.75, half_d=4.45, inner_w=1.8, inner_d=2.25,
                          eave_y=floor_y + wall_h + 0.08, top_y=floor_y + wall_h + 1.65, mat="terracotta")
    add_khmer_gable_roof(nb, cx=0.0, cz=-0.1, half_w=1.85, half_d=2.3,
                         eave_y=floor_y + wall_h + 1.50, peak_y=floor_y + wall_h + 3.65,
                         mat="terracotta", overhang_x=0.42, overhang_z=0.52,
                         finials=True, painted_pediment=True)

    add_lantern(nb, 0.0, floor_y + 2.25, 3.15, light_list, "Pteas Pet waterside balcony")
    return nb


def build_sala_samnak_and_pier(light_list):
    """Open-air waterside Khmer rest pavilion (សាលាសំណាក់) & timber boardwalk pier (ស្ពានឈើ)."""
    nb = NodeBuilder("Sala_Samnak", origin=(1.8, 0.0, 5.8), yaw=0.14)
    deck_y = 0.88

    # Pavilion platform over the lotus pond supported on submerged dark timber stilts
    pw, pd = 4.6, 4.6
    for sx in (-2.05, 0.0, 2.05):
        for sz in (-2.05, 0.0, 2.05):
            nb.cylinder("dark_wood", sx, -0.95, deck_y, sz, 0.135, 0.12, segs=10)
    nb.box("dark_wood", 0.0, deck_y + 0.05, 0.0, pw, 0.12, pd, uv_tile=0.45)

    # Corner & mid pavilion pillars supporting roof
    col_h = 2.65
    for sx in (-2.05, 2.05):
        for sz in (-2.05, 2.05):
            nb.cylinder("dark_wood", sx, deck_y + 0.10, deck_y + col_h, sz, 0.13, 0.115, segs=10)
    # Perimeter timber seating benches & backrests (matching ref_waterside_village center sala)
    for sz in (-1.95, 1.95):
        add_railing(nb, (-2.05, deck_y + 0.11, sz), (2.05, deck_y + 0.11, sz), height=0.72)
    nb.box("dark_wood", 0.0, deck_y + 0.42, 1.55, 3.5, 0.08, 0.46)
    nb.box("dark_wood", 0.0, deck_y + 0.42, -1.55, 3.5, 0.08, 0.46)

    # Graceful hipped terracotta pavilion roof + small Khmer gable lantern crown
    add_hipped_skirt_roof(nb, half_w=3.25, half_d=3.25, inner_w=1.45, inner_d=1.45,
                          eave_y=deck_y + col_h - 0.1, top_y=deck_y + col_h + 1.48, mat="terracotta")
    add_khmer_gable_roof(nb, cx=0.0, cz=0.0, half_w=1.48, half_d=1.48,
                         eave_y=deck_y + col_h + 1.38, peak_y=deck_y + col_h + 3.05,
                         mat="terracotta", overhang_x=0.32, overhang_z=0.38,
                         finials=True, painted_pediment=False)

    # Timber plank boardwalk bridge connecting bank (-Z) to Sala and extending toward Pteas Pet (+X)
    # Bridge segment 1: north bank to Sala
    nb.box("dark_wood", -0.2, deck_y - 0.02, -4.3, 1.65, 0.10, 4.2, uv_tile=0.55)
    for sz in (-2.9, -4.3, -5.7):
        for sx in (-0.88, 0.48):
            nb.cylinder("dark_wood", sx, -0.85, deck_y - 0.04, sz, 0.10, 0.095, segs=8)
    add_railing(nb, (-0.96, deck_y + 0.03, -2.3), (-0.96, deck_y + 0.03, -6.2), height=0.80)
    add_railing(nb, (0.56, deck_y + 0.03, -2.3), (0.56, deck_y + 0.03, -6.2), height=0.80)
    # Steps down onto laterite bank
    add_staircase(nb, -0.2, deck_y + 0.02, -6.35, -0.2, 0.02, -7.8, width=1.45, steps=5)

    # Bridge segment 2: Sala eastward to Pteas Pet balcony (matching ref_waterside_village boardwalk!)
    nb.box("dark_wood", 4.4, deck_y + 0.12, -0.35, 4.6, 0.10, 1.65, uv_tile=0.55)
    for sx in (3.1, 4.9, 6.4):
        for sz in (-1.05, 0.35):
            nb.cylinder("dark_wood", sx, -0.9, deck_y + 0.10, sz, 0.10, 0.095, segs=8)
    add_railing(nb, (2.25, deck_y + 0.17, 0.42), (6.5, deck_y + 0.17, 0.42), height=0.80)
    add_railing(nb, (2.25, deck_y + 0.17, -1.12), (6.5, deck_y + 0.17, -1.12), height=0.80)

    add_lantern(nb, 0.0, deck_y + 2.38, 0.0, light_list, "Sala Samnak pavilion")
    return nb


def build_rice_granary():
    """Elevated woven bamboo rice granary (ជង្រុកស្រូវ) with rat-guard discs."""
    nb = NodeBuilder("Jongruk_Srov", origin=(0.5, 0.0, -9.8), yaw=0.06)
    floor_y = 1.68
    for sx in (-1.25, 1.25):
        for sz in (-1.05, 1.05):
            nb.cylinder("dark_wood", sx, 0.0, floor_y, sz, 0.105, 0.095, segs=8)
            # Traditional wooden rat-guard collar disc
            nb.cylinder("dark_wood", sx, 1.15, 1.22, sz, 0.28, 0.28, segs=12)
    nb.box("dark_wood", 0.0, floor_y + 0.05, 0.0, 2.95, 0.10, 2.55)
    nb.box("bamboo", 0.0, floor_y + 0.96, 0.0, 2.65, 1.75, 2.25, uv_tile=0.75)
    nb.box("dark_wood", 0.0, floor_y + 0.92, 1.16, 0.85, 1.15, 0.10)
    add_khmer_gable_roof(nb, cx=0.0, cz=0.0, half_w=1.42, half_d=1.25,
                         eave_y=floor_y + 1.82, peak_y=floor_y + 3.45,
                         mat="thatch", overhang_x=0.52, overhang_z=0.48,
                         barge_mat="dark_wood", finials=False, ridge_poles=True)
    return nb


def build_oxcart():
    """Traditional Khmer wooden oxcart (រទេះគោ) with spoked wheels & upturned prow."""
    nb = NodeBuilder("Rotes_Ko", origin=(-1.2, 0.0, -4.6), yaw=0.58)
    wheel_r = 0.72
    axle_y = wheel_r
    # Two large 12-spoke wooden wheels
    for sx in (-0.88, 0.88):
        segs = 18
        for i in range(segs):
            a0 = (i / segs) * 2.0 * math.pi
            a1 = ((i + 1) / segs) * 2.0 * math.pi
            p0 = (sx, axle_y + wheel_r * math.sin(a0), wheel_r * math.cos(a0))
            p1 = (sx, axle_y + wheel_r * math.sin(a1), wheel_r * math.cos(a1))
            nb.beam_between("dark_wood", p0, p1, 0.10)
        for sp in range(12):
            ang = (sp / 12.0) * 2.0 * math.pi
            nb.beam_between("clapboard", (sx, axle_y, 0.0),
                            (sx, axle_y + (wheel_r - 0.04) * math.sin(ang), (wheel_r - 0.04) * math.cos(ang)), 0.045)
        nb.cylinder("dark_wood", sx - 0.09, axle_y, axle_y + 0.02, 0.0, 0.14, 0.14, segs=10)
        nb.box("dark_wood", sx, axle_y, 0.0, 0.24, 0.22, 0.22)
    # Axle & wooden slatted cart bed
    nb.box("dark_wood", 0.0, axle_y, 0.0, 2.05, 0.14, 0.16)
    nb.box("clapboard", 0.0, axle_y + 0.14, 0.0, 1.38, 0.09, 2.55, uv_tile=0.5)
    # Side guard rails
    for sx in (-0.68, 0.68):
        nb.beam_between("dark_wood", (sx, axle_y + 0.66, -1.2), (sx, axle_y + 0.66, 1.2), 0.07)
        for sz in (-1.1, -0.55, 0.0, 0.55, 1.1):
            nb.box("dark_wood", sx, axle_y + 0.40, sz, 0.06, 0.52, 0.06)
    # Long draft shafts + iconic curved upturned Khmer prow (ក្បាលរទេះ)
    for sx in (-0.42, 0.42):
        nb.beam_between("dark_wood", (sx, axle_y + 0.14, 1.1), (sx * 0.42, axle_y + 0.36, 3.35), 0.09)
    nb.beam_between("gold_trim", (0.0, axle_y + 0.35, 3.25), (0.0, axle_y + 1.08, 3.72), 0.07)
    nb.box("dark_wood", 0.0, axle_y + 0.28, 2.95, 1.25, 0.08, 0.09)
    return nb


def build_spirit_house_and_fence(light_list):
    """Spirit shrine (រានទេវតា) & split-bamboo village fence (របងឫស្សី)."""
    nb = NodeBuilder("Rean_Tevoda", origin=(-1.4, 0.0, 0.3), yaw=0.25)
    # Miniature Khmer gilded spirit shrine
    nb.box("stone", 0.0, 0.10, 0.0, 0.52, 0.20, 0.52)
    nb.box("dark_wood", 0.0, 0.90, 0.0, 0.18, 1.42, 0.18)
    nb.box("gold_trim", 0.0, 1.62, 0.0, 0.85, 0.09, 0.72)
    nb.box("dark_wood", 0.0, 1.98, 0.0, 0.62, 0.62, 0.52)
    add_khmer_gable_roof(nb, cx=0.0, cz=0.0, half_w=0.40, half_d=0.35,
                         eave_y=2.28, peak_y=2.92, mat="terracotta",
                         overhang_x=0.16, overhang_z=0.18, barge_mat="gold_trim",
                         finials=True, painted_pediment=True)
    add_lantern(nb, 0.0, 1.95, 0.50, light_list, "Spirit shrine offering light")

    # Split-bamboo fence running alongside the curving village lane
    fence_pts = [(-13.5, -1.8), (-10.8, 0.6), (-8.2, 2.0), (-5.2, 2.3), (-3.8, 2.1)]
    for i in range(len(fence_pts) - 1):
        x0, z0 = fence_pts[i]
        x1, z1 = fence_pts[i + 1]
        # Transform back into local node frame? Simpler: place via separate world helper
        nb.beam_between("bamboo", (x0 - nb.origin[0], 0.82, z0 - nb.origin[2]),
                        (x1 - nb.origin[0], 0.82, z1 - nb.origin[2]), 0.06)
        nb.beam_between("bamboo", (x0 - nb.origin[0], 0.42, z0 - nb.origin[2]),
                        (x1 - nb.origin[0], 0.42, z1 - nb.origin[2]), 0.06)
        ln = math.hypot(x1 - x0, z1 - z0)
        n_p = max(2, int(ln / 0.45))
        for k in range(n_p + 1):
            t = k / n_p
            px = x0 + (x1 - x0) * t - nb.origin[0]
            pz = z0 + (z1 - z0) * t - nb.origin[2]
            nb.box("bamboo", px, 0.55, pz, 0.065, 1.12, 0.065)
    return nb


def build_lotus_pond_details():
    """Lotus pads (ស្លឹកឈូក), pink lotus blossoms (ផ្កាឈូក), bank rocks & wooden sampan (ទូកឈើ)."""
    nb = NodeBuilder("Srah_Chhouk", origin=(0, 0, 0), yaw=0.0)
    water_y = -0.18
    rng = np.random.default_rng(108)

    # Lotus pad & flower clusters across the pond
    clusters = [
        (-2.8, 6.2, 1.4, 9), (-1.2, 8.8, 1.5, 11), (5.2, 8.4, 1.8, 12),
        (6.4, 3.8, 1.1, 7), (-3.8, 8.5, 1.2, 8), (2.2, 10.6, 1.6, 10),
    ]
    for cx, cz, rad, count in clusters:
        for _ in range(count):
            a = float(rng.random() * 2.0 * math.pi)
            d = float(rng.random() * rad)
            lx, lz = cx + math.cos(a) * d, cz + math.sin(a) * d
            pr = float(0.24 + rng.random() * 0.22)
            nb.cylinder("lotus_pad", lx, water_y + 0.015, water_y + 0.032, lz, pr, pr, segs=10)
            if rng.random() < 0.36:
                # Blooming pink-white 3D lotus flower
                fh = float(0.18 + rng.random() * 0.20)
                nb.cylinder("lotus_pad", lx, water_y, water_y + fh, lz, 0.018, 0.015, segs=5)
                for p in range(6):
                    pa = (p / 6.0) * 2.0 * math.pi + a
                    ox = lx + math.cos(pa) * 0.09
                    oz = lz + math.sin(pa) * 0.09
                    nb.tri_local("lotus_flower", (lx, water_y + fh, lz),
                                 (ox + math.sin(pa) * 0.055, water_y + fh + 0.14, oz - math.cos(pa) * 0.055),
                                 (ox - math.sin(pa) * 0.055, water_y + fh + 0.14, oz + math.cos(pa) * 0.055))

    # Bank stones ringing the pond edge
    for k in range(28):
        ang = (k / 28.0) * 2.0 * math.pi
        rx = 2.2 + math.cos(ang) * (9.2 + float(rng.random() - 0.5) * 1.4)
        rz = 5.6 + math.sin(ang) * (6.2 + float(rng.random() - 0.5) * 1.2)
        sr = float(0.28 + rng.random() * 0.34)
        nb.box("stone", rx, water_y + 0.08, rz, sr * 1.4, sr * 0.65, sr * 1.1, uv_tile=1.0, rot_z=0.1)

    return nb


def build_sampan():
    """Moored Khmer wooden sampan rowboat (ទូកឈើ) gently bobbing near the Sala pier."""
    nb = NodeBuilder("Sampan_Boat", origin=(0.2, -0.14, 9.2), yaw=0.45)
    length = 3.8
    segs = 10
    for i in range(segs):
        t0 = -1.0 + 2.0 * (i / segs)
        t1 = -1.0 + 2.0 * ((i + 1) / segs)
        z0, z1 = t0 * (length * 0.5), t1 * (length * 0.5)
        w0 = 0.56 * max(0.08, math.cos(t0 * math.pi * 0.48))
        w1 = 0.56 * max(0.08, math.cos(t1 * math.pi * 0.48))
        lift0 = 0.24 * (t0 * t0)
        lift1 = 0.24 * (t1 * t1)
        # Bottom plank
        nb.quad_local("dark_wood", (-w0 * 0.68, -0.05 + lift0, z0), (w0 * 0.68, -0.05 + lift0, z0),
                      (w1 * 0.68, -0.05 + lift1, z1), (-w1 * 0.68, -0.05 + lift1, z1), 0.5, 0.5)
        # Sides
        nb.quad_local("clapboard", (w0 * 0.68, -0.05 + lift0, z0), (w0, 0.28 + lift0, z0),
                      (w1, 0.28 + lift1, z1), (w1 * 0.68, -0.05 + lift1, z1), 0.5, 0.5)
        nb.quad_local("clapboard", (-w0, 0.28 + lift0, z0), (-w0 * 0.68, -0.05 + lift0, z0),
                      (-w1 * 0.68, -0.05 + lift1, z1), (-w1, 0.28 + lift1, z1), 0.5, 0.5)
    # Cross benches & paddle
    nb.box("dark_wood", 0.0, 0.22, -0.35, 0.92, 0.05, 0.28)
    nb.box("dark_wood", 0.0, 0.22, 0.65, 0.85, 0.05, 0.28)
    nb.beam_between("clapboard", (-0.18, 0.28, -0.8), (0.32, 0.32, 0.85), 0.05)
    nb.box("clapboard", 0.36, 0.33, 1.05, 0.18, 0.03, 0.48)
    return nb


def add_sugar_palm(nb, x, z, height=10.5, lean=(0.6, 0.3), seed=1):
    """Authentic tall Cambodian Sugar Palm (ដើមត្នោត / Borassus flabellifer)."""
    rng = np.random.default_rng(seed)
    segs = 8
    px, py, pz = x, -0.05, z
    for s in range(segs):
        t0, t1 = s / segs, (s + 1) / segs
        nx = x + lean[0] * (t1 ** 1.65)
        nz = z + lean[1] * (t1 ** 1.65)
        ny = -0.05 + height * t1
        r0 = 0.28 * (1.0 - 0.52 * t0) + (0.09 if s == 0 else 0.0)
        r1 = 0.28 * (1.0 - 0.52 * t1)
        nb.cylinder("palm_bark", px, py, ny, pz, r0, r1, segs=8, uv_v=1.8, tilt=(nx - px, nz - pz))
        px, py, pz = nx, ny, nz

    # Dark palm fruit clusters (ផ្លែត្នោត) hanging under the crown
    for k in range(3):
        fa = (k / 3.0) * 2.0 * math.pi + float(rng.random())
        nb.cylinder("door_dark", px + math.cos(fa) * 0.26, py - 0.48, py - 0.12, pz + math.sin(fa) * 0.26,
                    0.18, 0.14, segs=7)

    # Dense radial crown of 20 arched fan-shaped sugar palm fronds (ស្លឹកត្នោត)
    n_fronds = 20
    for f in range(n_fronds):
        layer = f % 3
        ang = (f / n_fronds) * 2.0 * math.pi + float(rng.random() * 0.18)
        pitch = 0.58 if layer == 0 else (0.14 if layer == 1 else -0.32)
        flen = float(2.05 + rng.random() * 0.72)
        dx, dz = math.cos(ang), math.sin(ang)
        sx, sz = -dz, dx
        mid = (px + dx * flen * 0.52, py + math.sin(pitch) * flen * 0.65 + 0.18, pz + dz * flen * 0.52)
        tip = (px + dx * flen, py + math.sin(pitch) * flen - 0.58, pz + dz * flen)
        # Stalk
        nb.beam_between("palm_bark", (px, py, pz), mid, 0.065)
        # Wide fan blade made of 3 radiating leaf triangles
        for wing in (-1.0, 0.0, 1.0):
            wx0 = mid[0] + sx * (wing * 0.48)
            wz0 = mid[2] + sz * (wing * 0.48)
            wx1 = tip[0] + sx * (wing * 0.68)
            wz1 = tip[2] + sz * (wing * 0.68)
            ty = tip[1] - abs(wing) * 0.22
            nb.quad_local("palm_leaf",
                          mid,
                          (wx0, mid[1] + 0.06, wz0),
                          (wx1, ty, wz1),
                          tip,
                          0.6, 0.8)


def add_banana_tree(nb, x, z, scale=1.0, seed=1):
    """Broad-leafed tropical Cambodian banana tree (ដើមចេក)."""
    rng = np.random.default_rng(seed)
    h = 2.6 * scale
    nb.cylinder("banana_leaf", x, 0.0, h, z, 0.14 * scale, 0.09 * scale, segs=7)
    for k in range(7):
        ang = (k / 7.0) * 2.0 * math.pi + float(rng.random() * 0.25)
        dx, dz = math.cos(ang), math.sin(ang)
        sx, sz = -dz, dx
        l = float((1.65 + rng.random() * 0.55) * scale)
        p0 = (x, h - 0.1, z)
        p1 = (x + dx * l * 0.55 + sx * 0.28 * scale, h + 0.48 * scale, z + dz * l * 0.55 + sz * 0.28 * scale)
        p2 = (x + dx * l, h - 0.18 * scale, z + dz * l)
        p3 = (x + dx * l * 0.55 - sx * 0.28 * scale, h + 0.48 * scale, z + dz * l * 0.55 - sz * 0.28 * scale)
        nb.quad_local("banana_leaf", p0, p1, p2, p3, 1.0, 1.0)


def add_tropical_tree(nb, x, z, scale=1.0, seed=1):
    """Broad-canopy village mango/tamarind shade tree (ដើមស្វាយ / ដើមអំពិល)."""
    rng = np.random.default_rng(seed)
    h = 3.2 * scale
    nb.cylinder("dark_wood", x, 0.0, h, z, 0.34 * scale, 0.20 * scale, segs=8)
    for k in range(6):
        ang = (k / 6.0) * 2.0 * math.pi + float(rng.random() * 0.4)
        rad = float((1.2 + rng.random() * 0.8) * scale)
        bx = x + math.cos(ang) * rad * 0.72
        bz = z + math.sin(ang) * rad * 0.72
        by = h + float((0.8 + rng.random() * 1.4) * scale)
        nb.lathe("tree_foliage", bx, by - rad * 0.65, bz,
                 [(0.1 * rad, 0.0), (0.95 * rad, 0.4 * rad), (1.05 * rad, 0.78 * rad),
                  (0.65 * rad, 1.15 * rad), (0.05 * rad, 1.32 * rad)], segs=8)
    # Central crown
    cr = 2.05 * scale
    nb.lathe("tree_foliage", x, h + 0.4 * scale, z,
             [(0.1 * cr, 0.0), (0.95 * cr, 0.45 * cr), (1.0 * cr, 0.88 * cr),
              (0.65 * cr, 1.25 * cr), (0.05 * cr, 1.45 * cr)], segs=9)


def build_landscape_and_vegetation():
    """Contoured village earth, lotus pond basin, red-laterite lane, rice paddies & sugar palms."""
    nb = NodeBuilder("Deum_Tnaot", origin=(0, 0, 0), yaw=0.0)

    # Terrain mesh grid (48x48 covering 64m x 64m) with sculpted lotus pond basin & rice paddies
    grid = 52
    half = 32.0
    xs = np.linspace(-half, half, grid)
    zs = np.linspace(-half, half, grid)

    def ground_h(x, z):
        # Lotus pond centered at (2.2, 5.6) with elliptical basin
        dp = math.sqrt(((x - 2.2) / 9.2) ** 2 + ((z - 5.6) / 6.2) ** 2)
        if dp < 1.15:
            t = max(0.0, min(1.0, (dp - 0.55) / 0.60))
            smooth = t * t * (3.0 - 2.0 * t)
            return -1.05 * (1.0 - smooth)
        # Gentle distant rice paddy terraces on north/west
        if z < -13.5 or x < -14.5:
            return -0.22 + 0.08 * math.sin(x * 0.25) * math.cos(z * 0.25)
        return 0.0 + 0.04 * math.sin(x * 0.18 + z * 0.14)

    for j in range(grid - 1):
        for i in range(grid - 1):
            x0, x1 = float(xs[i]), float(xs[i + 1])
            z0, z1 = float(zs[j]), float(zs[j + 1])
            xm, zm = (x0 + x1) * 0.5, (z0 + z1) * 0.5
            p0 = (x0, ground_h(x0, z0), z0)
            p1 = (x0, ground_h(x0, z1), z1)
            p2 = (x1, ground_h(x1, z1), z1)
            p3 = (x1, ground_h(x1, z0), z0)

            # Classify surface: pond basin mud, village laterite path, rice paddy green, or turf
            dp = math.sqrt(((xm - 2.2) / 9.4) ** 2 + ((zm - 5.6) / 6.4) ** 2)
            lane_d = abs(zm - (-2.6 + 1.8 * math.sin(xm * 0.14)))
            courtyard = math.hypot(xm + 1.5, zm + 3.2) < 6.8
            if dp < 1.02:
                mat = "pond_bed"
            elif (lane_d < 1.95 and xm > -18.0 and xm < 16.0 and zm < 1.8) or courtyard:
                mat = "laterite"
            elif zm < -13.5 or xm < -14.8:
                mat = "paddy_green"
            else:
                mat = "grass"
            nb.quad_local(mat, p0, p1, p2, p3, 0.25, 0.25)

    # Raised earthen rice paddy bunds (ភ្លឺស្រែ) framing the emerald rice fields
    for bz in (-13.6, -20.8, -27.5):
        nb.box("laterite", -4.0, -0.05, bz, 48.0, 0.34, 0.72, uv_tile=0.25)
    for bx in (-15.0, -23.0, 4.0, 14.0):
        nb.box("laterite", bx, -0.05, -22.5, 0.72, 0.34, 18.0, uv_tile=0.25)

    # 18 Iconic Cambodian Sugar Palms (ដើមត្នោត) framing the village silhouette
    palms = [
        (-13.8, -6.5, 11.4, (0.9, 0.4), 1),
        (-11.2, -12.6, 12.6, (-0.7, 0.6), 2),
        (-6.2, -14.8, 10.8, (0.8, -0.5), 3),
        (1.8, -15.4, 13.0, (-0.8, 0.3), 4),
        (6.4, -14.2, 11.0, (0.6, 0.7), 5),
        (13.6, -11.5, 12.2, (-1.0, 0.5), 6),
        (15.2, -4.2, 9.8, (0.7, -0.4), 7),
        (15.8, 6.2, 10.6, (-0.9, -0.4), 8),
        (13.2, 11.2, 9.2, (-0.8, 0.4), 9),
        (-10.8, 9.2, 10.2, (0.9, -0.6), 10),
        (-15.5, 2.8, 11.5, (0.5, 0.6), 11),
        (-18.2, -11.0, 12.8, (0.4, 0.5), 12),
        (-14.2, -18.5, 11.6, (-0.6, -0.3), 13),
        (-2.2, -21.2, 13.4, (0.7, 0.4), 14),
        (10.5, -20.4, 12.0, (-0.8, 0.4), 15),
        (18.5, -15.8, 11.2, (-0.5, -0.5), 16),
        (-7.6, 12.6, 9.6, (0.7, -0.5), 17),
        (13.8, 12.4, 9.2, (-0.6, -0.4), 18),
    ]
    for px, pz, h, lean, sd in palms:
        add_sugar_palm(nb, px, pz, height=h, lean=lean, seed=sd)

    # Lush Banana Trees (ដើមចេក) near kitchens & pond edge
    bananas = [
        (-12.4, -2.5, 1.05, 1), (-11.6, -0.8, 0.85, 2), (-10.2, -6.4, 1.1, 3),
        (12.8, -5.4, 1.0, 4), (11.6, -2.2, 0.9, 5), (12.8, 0.6, 0.95, 6),
        (-4.8, 8.4, 0.92, 7), (-5.8, 7.2, 0.82, 8), (11.2, 8.4, 1.05, 9),
    ]
    for bx, bz, sc, sd in bananas:
        add_banana_tree(nb, bx, bz, scale=sc, seed=sd)

    # Shade trees (matching dense tropical foliage behind the buildings in ref_waterside_village & Cambo_161)
    trees = [
        (-13.8, -10.2, 1.15, 21), (-3.8, -11.4, 1.02, 22),
        (14.8, -7.8, 1.10, 23), (15.5, 1.8, 0.95, 24),
        (-12.8, 4.4, 0.92, 25), (4.8, -12.6, 1.08, 26),
    ]
    for tx, tz, sc, sd in trees:
        add_tropical_tree(nb, tx, tz, scale=sc, seed=sd)

    return nb


def build_pond_water():
    """Subdivided horizontal lotus-pond water mesh (embedded in GLB as Pond_Water)."""
    nb = NodeBuilder("Pond_Water", origin=(0, 0, 0), yaw=0.0)
    cx, cy, cz = 2.2, -0.18, 5.6
    hx, hz = 10.4, 7.2
    seg_x, seg_z = 24, 18
    mp = nb.part("pond_water")
    for j in range(seg_z):
        t0z, t1z = j / seg_z, (j + 1) / seg_z
        z0 = cz + (t0z * 2.0 - 1.0) * hz
        z1 = cz + (t1z * 2.0 - 1.0) * hz
        for i in range(seg_x):
            t0x, t1x = i / seg_x, (i + 1) / seg_x
            x0 = cx + (t0x * 2.0 - 1.0) * hx
            x1 = cx + (t1x * 2.0 - 1.0) * hx
            p0 = (x0, cy, z0)
            p1 = (x0, cy, z1)
            p2 = (x1, cy, z1)
            p3 = (x1, cy, z0)
            mp.add_quad(p0, p1, p2, p3, 2.0 / seg_x, 1.5 / seg_z,
                        u0=t0x * 2.0, v0=t0z * 1.5, normal=(0.0, 1.0, 0.0))
    return nb


# ---------------------------------------------------------------------------
# Self-Contained Binary glTF 2.0 Exporter
# ---------------------------------------------------------------------------

def export_glb(nodes, textures, out_path):
    """Pack geometry + embedded PNG PBR textures into one self-contained .glb file."""
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    images = []
    gltf_textures = []
    tex_index_map = {}

    def align4():
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)

    def add_bytes(data, target=None):
        align4()
        offset = len(bin_buf)
        bin_buf.extend(data)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        return idx

    def embed_png(key, png_data):
        bv_idx = add_bytes(png_data)
        img_idx = len(images)
        images.append({"bufferView": bv_idx, "mimeType": "image/png", "name": key})
        tex_idx = len(gltf_textures)
        gltf_textures.append({"sampler": 0, "source": img_idx})
        tex_index_map[key] = tex_idx
        return tex_idx

    # Embed all synthesized texture sets
    for tname, maps in textures.items():
        embed_png(f"{tname}_color", maps["color"])
        embed_png(f"{tname}_normal", maps["normal"])
        embed_png(f"{tname}_mr", maps["mr"])

    # Material definitions using embedded PBR textures + grounded solid PBR values
    def tex_mat(name, key, rough=1.0, metal=0.0, double_sided=False, normal_scale=1.0):
        return {
            "name": name,
            "doubleSided": double_sided,
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": tex_index_map[f"{key}_color"]},
                "metallicRoughnessTexture": {"index": tex_index_map[f"{key}_mr"]},
                "metallicFactor": metal,
                "roughnessFactor": rough,
            },
            "normalTexture": {"index": tex_index_map[f"{key}_normal"], "scale": normal_scale},
        }

    def solid_mat(name, rgba, rough=0.7, metal=0.0, double_sided=False, emissive=None):
        m = {
            "name": name,
            "doubleSided": double_sided,
            "pbrMetallicRoughness": {
                "baseColorFactor": list(rgba),
                "metallicFactor": metal,
                "roughnessFactor": rough,
            },
        }
        if emissive is not None:
            m["emissiveFactor"] = list(emissive)
        return m

    pond_water_mat = {
        "name": "pond_water",
        "alphaMode": "BLEND",
        "doubleSided": True,
        "pbrMetallicRoughness": {
            "baseColorFactor": [0.92, 0.96, 0.94, 0.86],
            "baseColorTexture": {"index": tex_index_map["water_ripple_color"]},
            "metallicRoughnessTexture": {"index": tex_index_map["water_ripple_mr"]},
            "metallicFactor": 0.12,
            "roughnessFactor": 0.95,
        },
        "normalTexture": {"index": tex_index_map["water_ripple_normal"], "scale": 0.28},
    }

    mat_defs = [
        tex_mat("dark_wood", "dark_wood", 1.0, 0.0, False, 1.0),
        tex_mat("clapboard", "clapboard", 1.0, 0.0, True, 1.1),
        tex_mat("vert_wood", "vert_wood", 1.0, 0.0, True, 1.1),
        tex_mat("terracotta", "terracotta", 1.0, 0.0, True, 1.25),
        tex_mat("thatch", "thatch", 1.0, 0.0, True, 1.2),
        tex_mat("bamboo", "bamboo", 1.0, 0.0, True, 1.1),
        tex_mat("pediment", "pediment", 1.0, 0.15, True, 0.9),
        tex_mat("laterite", "laterite", 1.0, 0.0, False, 1.0),
        tex_mat("grass", "grass", 1.0, 0.0, False, 0.9),
        tex_mat("palm_bark", "palm_bark", 1.0, 0.0, False, 1.25),
        pond_water_mat,
        tex_mat("char_skin", "char_skin", 1.0, 0.0, True, 0.4),
        tex_mat("char_eye", "char_eye", 1.0, 0.0, True, 0.1),
        tex_mat("char_hair", "char_hair", 1.0, 0.0, True, 0.9),
        tex_mat("char_linen", "char_linen", 1.0, 0.0, True, 0.9),
        tex_mat("char_krama", "char_krama", 1.0, 0.0, True, 1.1),
        tex_mat("char_sampot", "char_sampot", 1.0, 0.0, True, 0.95),
        solid_mat("char_lip", (0.62, 0.31, 0.27, 1.0), rough=0.42, double_sided=True),
        solid_mat("char_teeth", (0.95, 0.93, 0.88, 1.0), rough=0.25, double_sided=True),
        solid_mat("door_dark", (0.10, 0.065, 0.045, 1.0), rough=0.72),
        solid_mat("stone", (0.48, 0.46, 0.42, 1.0), rough=0.88),
        solid_mat("gold_trim", (0.85, 0.64, 0.22, 1.0), rough=0.34, metal=0.78),
        solid_mat("glazed_jar", (0.24, 0.12, 0.06, 1.0), rough=0.20, metal=0.05),
        solid_mat("dark_water", (0.04, 0.08, 0.07, 1.0), rough=0.05, metal=0.05),
        solid_mat("hammock", (0.64, 0.22, 0.16, 1.0), rough=0.88, double_sided=True),
        solid_mat("lantern_glow", (1.0, 0.82, 0.38, 1.0), rough=0.22, emissive=(1.0, 0.72, 0.28)),
        solid_mat("pond_bed", (0.16, 0.17, 0.11, 1.0), rough=0.95),
        solid_mat("paddy_green", (0.24, 0.44, 0.12, 1.0), rough=0.82),
        solid_mat("palm_leaf", (0.15, 0.34, 0.10, 1.0), rough=0.62, double_sided=True),
        solid_mat("banana_leaf", (0.20, 0.43, 0.11, 1.0), rough=0.44, double_sided=True),
        solid_mat("tree_foliage", (0.12, 0.28, 0.08, 1.0), rough=0.76, double_sided=True),
        solid_mat("lotus_pad", (0.16, 0.36, 0.13, 1.0), rough=0.42, double_sided=True),
        solid_mat("lotus_flower", (0.94, 0.56, 0.68, 1.0), rough=0.46, double_sided=True),
    ]
    mat_idx = {m["name"]: i for i, m in enumerate(mat_defs)}

    meshes = []
    gltf_nodes = []
    root_node_indices = []
    total_tris = [0]

    def emit_node(nb):
        primitives = []
        for mat_name, mp in nb.parts.items():
            if not mp.idx:
                continue
            pos_arr = np.array(mp.pos, dtype=np.float32)
            nor_arr = np.array(mp.nor, dtype=np.float32)
            n_len = np.linalg.norm(nor_arr, axis=1, keepdims=True)
            nor_arr = nor_arr / np.maximum(n_len, 1e-8)

            # Guaranteed-finite orthonormal VEC4 TANGENT (prevents NaN tangents in gltfio)
            ref = np.where(np.abs(nor_arr[:, 1:2]) > 0.9,
                           np.array([[0.0, 0.0, 1.0]], dtype=np.float32),
                           np.array([[0.0, 1.0, 0.0]], dtype=np.float32))
            t_vec = np.cross(ref, nor_arr)
            t_len = np.linalg.norm(t_vec, axis=1, keepdims=True)
            t_vec = t_vec / np.maximum(t_len, 1e-8)
            tan_arr = np.concatenate([t_vec, np.ones((len(nor_arr), 1), dtype=np.float32)], axis=1).astype(np.float32)

            uv_arr = np.array(mp.uv, dtype=np.float32)
            assert np.isfinite(pos_arr).all(), f"Non-finite pos in {nb.name}/{mat_name}"
            assert np.isfinite(nor_arr).all(), f"Non-finite nor in {nb.name}/{mat_name}"
            assert np.isfinite(tan_arr).all(), f"Non-finite tan in {nb.name}/{mat_name}"

            if len(pos_arr) < 65535:
                idx_arr = np.array(mp.idx, dtype=np.uint16)
                idx_comp_type = 5123
            else:
                idx_arr = np.array(mp.idx, dtype=np.uint32)
                idx_comp_type = 5125
            total_tris[0] += len(idx_arr) // 3

            p_bv = add_bytes(pos_arr.tobytes(), 34962)
            n_bv = add_bytes(nor_arr.tobytes(), 34962)
            t_bv = add_bytes(tan_arr.tobytes(), 34962)
            u_bv = add_bytes(uv_arr.tobytes(), 34962)
            i_bv = add_bytes(idx_arr.tobytes(), 34963)

            p_acc = len(accessors)
            accessors.append({
                "bufferView": p_bv, "componentType": 5126, "count": len(pos_arr), "type": "VEC3",
                "min": pos_arr.min(axis=0).tolist(), "max": pos_arr.max(axis=0).tolist(),
            })
            n_acc = len(accessors)
            accessors.append({"bufferView": n_bv, "componentType": 5126, "count": len(nor_arr), "type": "VEC3"})
            t_acc = len(accessors)
            accessors.append({"bufferView": t_bv, "componentType": 5126, "count": len(tan_arr), "type": "VEC4"})
            u_acc = len(accessors)
            accessors.append({"bufferView": u_bv, "componentType": 5126, "count": len(uv_arr), "type": "VEC2"})
            i_acc = len(accessors)
            accessors.append({"bufferView": i_bv, "componentType": idx_comp_type, "count": len(idx_arr), "type": "SCALAR"})

            primitives.append({
                "attributes": {"POSITION": p_acc, "NORMAL": n_acc, "TANGENT": t_acc, "TEXCOORD_0": u_acc},
                "indices": i_acc,
                "material": mat_idx[mat_name],
            })

        node_obj = {"name": nb.name}
        if nb.translation is not None:
            node_obj["translation"] = [float(x) for x in nb.translation]
        if nb.rotation is not None:
            node_obj["rotation"] = [float(x) for x in nb.rotation]
        if primitives:
            m_idx = len(meshes)
            meshes.append({"name": nb.name, "primitives": primitives})
            node_obj["mesh"] = m_idx
        child_indices = [emit_node(ch) for ch in nb.children]
        if child_indices:
            node_obj["children"] = child_indices
        if "mesh" not in node_obj and "children" not in node_obj:
            return None
        n_idx = len(gltf_nodes)
        gltf_nodes.append(node_obj)
        return n_idx

    for nb in nodes:
        r_idx = emit_node(nb)
        if r_idx is not None:
            root_node_indices.append(r_idx)

    gltf = {
        "asset": {"version": "2.0", "generator": "build_phum_khmer.py (Google Filament demo)"},
        "scene": 0,
        "scenes": [{"name": "PhumKhmer", "nodes": root_node_indices}],
        "nodes": gltf_nodes,
        "meshes": meshes,
        "materials": mat_defs,
        "textures": gltf_textures,
        "images": images,
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }

    align4()
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)

    print(f"Wrote {out_path}: {total_len / (1024 * 1024):.2f} MB, {len(gltf_nodes)} nodes ({len(root_node_indices)} roots), {total_tris[0]:,} triangles")


def main():
    print("Synthesizing PBR textures...")
    textures = make_all_textures()
    lantern_lights = []

    print("Building real-photo-grounded Khmer village landmarks + procedural 3D character...")
    pier_node, char_root_node, rig_meta = build_khmer_character_and_pier(NodeBuilder, lantern_lights)
    nodes = [
        build_pteas_khmer(lantern_lights),
        build_pteas_rong_dorl(lantern_lights),
        build_pteas_pet_waterside(lantern_lights),
        build_sala_samnak_and_pier(lantern_lights),
        pier_node,
        char_root_node,
        build_rice_granary(),
        build_oxcart(),
        build_spirit_house_and_fence(lantern_lights),
        build_lotus_pond_details(),
        build_pond_water(),
        build_sampan(),
        build_landscape_and_vegetation(),
    ]

    export_glb(nodes, textures, GLB_PATH)

    metadata = {
        "title": "ភូមិខ្មែរ (Phum Khmer)",
        "lanternLights": lantern_lights,
        "characterRig": rig_meta,
        "waterPlane": {"center": [2.2, -0.18, 5.6], "halfSize": [10.4, 7.2]},
        "ytPresets": {
            "post_1x1": {
                "labelKm": "1:1 Post",
                "width": 1080,
                "height": 1080,
                "target": [-2.20, 2.03, 4.95],
                "yaw": 0.16,
                "pitch": 0.04,
                "distance": 2.48,
            },
            "thumb_16x9": {
                "labelKm": "16:9 Thumb",
                "width": 1920,
                "height": 1080,
                "target": [-2.95, 2.02, 4.35],
                "yaw": -0.22,
                "pitch": 0.05,
                "distance": 3.55,
            },
            "shorts_9x16": {
                "labelKm": "9:16 Shorts",
                "width": 1080,
                "height": 1920,
                "target": [-2.20, 1.94, 4.95],
                "yaw": 0.14,
                "pitch": 0.05,
                "distance": 3.25,
            },
        },
        "viewpoints": [
            {
                "id": "overview",
                "labelKm": "ទិដ្ឋភាពរួម",
                "labelEn": "Overview",
                "target": [0.8, 2.2, 0.2],
                "yaw": 0.42,
                "pitch": 0.34,
                "distance": 26.5,
            },
            {
                "id": "khmer_character",
                "labelKm": "អ្នកភូមិខ្មែរ",
                "labelEn": "Khmer Villager",
                "target": [-2.20, 2.03, 4.95],
                "yaw": 0.16,
                "pitch": 0.04,
                "distance": 2.55,
            },
            {
                "id": "pteas_khmer",
                "labelKm": "ផ្ទះខ្មែរ",
                "labelEn": "Pteas Khmer",
                "target": [-6.4, 2.8, -2.5],
                "yaw": 0.48,
                "pitch": 0.19,
                "distance": 13.8,
            },
            {
                "id": "waterside",
                "labelKm": "ស្រះឈូក និងសាលា",
                "labelEn": "Lotus Pond & Sala",
                "target": [4.4, 1.9, 4.6],
                "yaw": -0.58,
                "pitch": 0.17,
                "distance": 14.5,
            },
            {
                "id": "rong_dorl",
                "labelKm": "រោងដោល និងរទេះគោ",
                "labelEn": "Rong Dorl & Oxcart",
                "target": [5.8, 2.1, -6.5],
                "yaw": -0.45,
                "pitch": 0.20,
                "distance": 14.0,
            },
            {
                "id": "palms",
                "labelKm": "ដើមត្នោត និងវាលស្រែ",
                "labelEn": "Sugar Palms",
                "target": [-1.5, 4.5, -8.5],
                "yaw": 0.18,
                "pitch": 0.16,
                "distance": 24.0,
            },
        ],
        "landmarks": {
            "Char_": {
                "titleKm": "អ្នកភូមិខ្មែរ (3D)",
                "titleEn": "Procedural 3D Khmer Villager",
                "summary": "Sculpted 100% in Python & NumPy code with smooth vertex normals, procedural woven red-and-gold Khmer krama scarf (ក្រមា), cream linen shirt, deep indigo sampot (សំពត់), expressive 3D eyes and layered hair, articulated arms, and a 16-rib woven bamboo lantern (ចង្កៀងឫស្សី).",
                "viewpointId": "khmer_character",
                "reference": "ref_waterside_village.jpg",
            },
            "Character_Pier": {
                "titleKm": "ស្ពានឈើមាត់ស្រះ",
                "titleEn": "Wooden Boat-Landing Pier",
                "summary": "Plank boardwalk extending from the courtyard bank over the lotus pond with low hemp-rope mooring bollards so the Khmer villager, sampot, and glowing bamboo lantern stay clearly framed.",
                "viewpointId": "khmer_character",
                "reference": "ref_waterside_village.jpg",
            },
            "Pteas_Khmer": {
                "titleKm": "ផ្ទះខ្មែរពីរជាន់",
                "titleEn": "Double-Tiered Khmer Stilt House",
                "summary": "Elevated on 12 thick hardwood stilts (សសរ) with horizontal clapboard walls, a full-width veranda (រានហាល), a 9-step side wooden staircase, clay water jars (ពាងទឹក), a painted lotus-sunburst gable pediment (ហោជាង), an attached thatched kitchen wing, and a hammock under the shaded floor.",
                "viewpointId": "pteas_khmer",
                "reference": "ref_village_settlement.jpg",
            },
            "Pteas_Rong_Dorl": {
                "titleKm": "ផ្ទះរោងដោល",
                "titleEn": "Rural Rong Dorl House",
                "summary": "Inspired by Cambo_167.jpg: vertical weathered timber walls, a thick palm-thatch gable roof (ដំបូលស្បូវ) weighted down with crossed bamboo ridge poles, a 7-step front wooden ladder stair, and an attached lower kitchen lean-to.",
                "viewpointId": "rong_dorl",
                "reference": "ref_rural_stilt_house.jpg",
            },
            "Pteas_Pet": {
                "titleKm": "ផ្ទះប៉ិតមាត់ទឹក",
                "titleEn": "Waterside Hipped-Roof House",
                "summary": "Built along and over the lotus pond with front stilts resting in the water bed, matching Cambodian Cultural Village photography. Features a 4-sloped terracotta hip roof crowned by a gilded Khmer gable.",
                "viewpointId": "waterside",
                "reference": "ref_waterside_village.jpg",
            },
            "Sala_Samnak": {
                "titleKm": "សាលាសំណាក់ និងស្ពានឈើ",
                "titleEn": "Waterside Pavilion & Pier",
                "summary": "An open-air rest pavilion connected to both the village bank and Pteas Pet via a dark timber plank boardwalk with vertical-baluster railings, reflecting warm terracotta tiles directly onto the lotus pond.",
                "viewpointId": "waterside",
                "reference": "ref_waterside_village.jpg",
            },
            "Jongruk_Srov": {
                "titleKm": "ជង្រុកស្រូវ",
                "titleEn": "Elevated Rice Granary",
                "summary": "High-stilted woven split-bamboo grain storehouse fitted with circular wooden rat-guard collars on every stilt and topped by a thick palm-thatch roof with crossed ridge poles.",
                "viewpointId": "rong_dorl",
                "reference": "ref_rural_stilt_house.jpg",
            },
            "Rotes_Ko": {
                "titleKm": "រទេះគោបុរាណ",
                "titleEn": "Traditional Khmer Oxcart",
                "summary": "Handcrafted hardwood village cart with twin 12-spoked wheels, slatted wooden bed, and the iconic curved upturned prow (ក្បាលរទេះ) parked beside the red-ochre laterite lane.",
                "viewpointId": "overview",
                "reference": "ref_rural_stilt_house.jpg",
            },
            "Srah_Chhouk": {
                "titleKm": "ស្រះឈូក និងទូកឈើ",
                "titleEn": "Lotus Pond & Sampan",
                "summary": "Contoured pond shaded by floating lotus pads (ស្លឹកឈូក), pink lotus blossoms (ផ្កាឈូក), bank stones, and a normal-mapped PBR water surface reflecting sky, roofs, and village lanterns.",
                "viewpointId": "waterside",
                "reference": "ref_waterside_village.jpg",
            },
            "Pond_Water": {
                "titleKm": "ស្រះឈូក និងទូកឈើ",
                "titleEn": "Lotus Pond & Sampan",
                "summary": "Contoured pond shaded by floating lotus pads (ស្លឹកឈូក), pink lotus blossoms (ផ្កាឈូក), bank stones, and a normal-mapped PBR water surface reflecting sky, roofs, and village lanterns.",
                "viewpointId": "waterside",
                "reference": "ref_waterside_village.jpg",
            },
            "Sampan_Boat": {
                "titleKm": "ទូកឈើខ្មែរ",
                "titleEn": "Wooden Sampan Rowboat",
                "summary": "A gently rocking Khmer plank rowboat moored beside the Sala boardwalk with cross benches and wooden paddle.",
                "viewpointId": "waterside",
                "reference": "ref_waterside_village.jpg",
            },
            "Rean_Tevoda": {
                "titleKm": "រានទេវតា និងរបងឫស្សី",
                "titleEn": "Spirit House & Bamboo Fence",
                "summary": "Miniature gilded Khmer gabled spirit shrine mounted on a timber pillar near the home entrance, alongside a traditional split-bamboo fence edging the courtyard.",
                "viewpointId": "pteas_khmer",
                "reference": "ref_angkor_khmer_house.jpg",
            },
            "Deum_Tnaot": {
                "titleKm": "ដើមត្នោត និងវាលស្រែ",
                "titleEn": "Sugar Palms & Rice Paddies",
                "summary": "Eighteen tall ringed Cambodian sugar palms (Borassus flabellifer) with fruit clusters and arched fan fronds framing the red-laterite lane and emerald monsoon paddy terraces.",
                "viewpointId": "palms",
                "reference": "ref_angkor_khmer_house.jpg",
            },
        },
        "references": [
            {
                "id": "ref_waterside_village.jpg",
                "file": "assets/references/ref_waterside_village.jpg",
                "titleKm": "ភូមិមាត់ទឹក (សៀមរាប)",
                "titleEn": "Waterside Khmer Village Compound",
                "source": "Wikimedia Commons · Cambodian Cultural Village",
                "notes": "Basis for the lotus pond layout, interconnected boardwalk pier, dark teak stilts in water, open Sala pavilion, and bright orange-terracotta tile reflections.",
                "viewpointId": "waterside",
            },
            {
                "id": "ref_village_settlement.jpg",
                "file": "assets/references/ref_village_settlement.jpg",
                "titleKm": "ផ្ទះខ្មែរពីរជាន់ (Cambo_161)",
                "titleEn": "Classic Double-Tiered Pteas Khmer",
                "source": "Wikimedia Commons · Cambo_161.jpg",
                "notes": "Basis for the hero house: thick round stilts, horizontal clapboard walls, full-width front veranda, 9-step side staircase, bamboo kitchen wing, hipped lower tiles, and turquoise-gold lotus gable pediment.",
                "viewpointId": "pteas_khmer",
            },
            {
                "id": "ref_rural_stilt_house.jpg",
                "file": "assets/references/ref_rural_stilt_house.jpg",
                "titleKm": "ផ្ទះខ្មែរជនបទ (Cambo_167)",
                "titleEn": "Rural Thatched Stilt House",
                "source": "Wikimedia Commons · Cambo_167.jpg",
                "notes": "Basis for Pteas Rong Dorl: vertical weathered wood planks, palm-thatch gable roof with crossed bamboo ridge-weight poles, central front stair ladder, and sandy courtyard.",
                "viewpointId": "rong_dorl",
            },
            {
                "id": "ref_angkor_khmer_house.jpg",
                "file": "assets/references/ref_angkor_khmer_house.jpg",
                "titleKm": "ផ្ទះខ្មែរក្បែរអង្គរវត្ត",
                "titleEn": "Khmer Gable & Sugar Palm near Angkor",
                "source": "Wikimedia Commons · Angkor Historic Photo",
                "notes": "Basis for the sunburst gable motif, dramatic upturned curved bargeboard finials, and tall cylindrical sugar palm silhouettes.",
                "viewpointId": "palms",
            },
            {
                "id": "ref_roof_types.jpg",
                "file": "assets/references/ref_roof_types.jpg",
                "titleKm": "ចម្លាក់ដំបូលបាយ័ន",
                "titleEn": "12th-Century Bayon Bas-Relief Roofs",
                "source": "Wikimedia Commons · Bayon Temple Relief",
                "notes": "Historical basis for scalloped overlapping tile courses and upturned Khmer roof eaves finials preserved across modern villages.",
                "viewpointId": "overview",
            },
        ],
    }

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    print(f"Wrote {META_PATH} with {len(lantern_lights)} lantern light positions.")


if __name__ == "__main__":
    main()
