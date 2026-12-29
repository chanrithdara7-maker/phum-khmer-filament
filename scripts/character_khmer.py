#!/usr/bin/env python3
"""
Procedural 3D Stylized Khmer Villager Character (អ្នកភូមិខ្មែរ) & Pier Generator.
100% pure Python + NumPy + Pillow code (zero AI image generation models).

Exports:
  - make_character_textures(tileable_fbm, height_to_normal, pack_mr, png_bytes)
  - build_khmer_character_and_pier(NodeBuilder, light_list)
      -> returns (pier_node, char_root_node, rig_metadata)
"""

import math
import numpy as np
from PIL import Image, ImageDraw


# ---------------------------------------------------------------------------
# Procedural Character PBR Textures
# ---------------------------------------------------------------------------

def make_character_textures(tileable_fbm, height_to_normal, pack_mr, png_bytes):
    """Synthesize PBR texture sets for the stylized 3D Khmer villager."""
    textures = {}

    # 1. Warm sun-kissed Cambodian skin (256x256)
    sz = 256
    yy, xx = np.meshgrid(
        np.linspace(0, 1, sz, endpoint=False, dtype=np.float32),
        np.linspace(0, 1, sz, endpoint=False, dtype=np.float32),
        indexing="ij",
    )
    n_sk = tileable_fbm(sz, 3, 8, seed=201)
    n_pore = tileable_fbm(sz, 2, 32, seed=202)
    h_sk = np.clip(n_sk * 0.65 + n_pore * 0.35, 0.0, 1.0)
    base_sk = np.stack([
        0.81 + 0.05 * (h_sk - 0.5),
        0.56 + 0.04 * (h_sk - 0.5),
        0.40 + 0.03 * (h_sk - 0.5),
    ], axis=-1)
    textures["char_skin"] = {
        "color": png_bytes(np.clip(base_sk * 255.0, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_sk, 0.35)),
        "mr": png_bytes(pack_mr(np.full((sz, sz), 0.50, dtype=np.float32))),
    }

    # 2. Expressive animated-film polar eye texture (256x256)
    # UV (0.5, 0.5) is the center of the pupil facing +Z on the forward hemisphere.
    dx = xx - 0.5
    dy = yy - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Warm ivory sclera with subtle edge shading
    sclera_shade = np.clip(1.0 - (r / 0.52) ** 2 * 0.14, 0.84, 1.0)
    eye = np.stack([
        0.98 * sclera_shade,
        0.97 * sclera_shade,
        0.95 * sclera_shade,
    ], axis=-1)

    # Chestnut-amber radial iris fibers (r = 0.135 .. 0.295)
    fibers = 0.5 + 0.5 * np.sin(ang * 26.0 + np.sin(r * 65.0) * 1.4)
    iris_grad = np.clip((r - 0.130) / 0.165, 0.0, 1.0)
    iris_col = np.stack([
        0.34 + 0.24 * (1.0 - iris_grad) + 0.10 * fibers,
        0.18 + 0.14 * (1.0 - iris_grad) + 0.06 * fibers,
        0.08 + 0.06 * (1.0 - iris_grad) + 0.02 * fibers,
    ], axis=-1)
    iris_mask = (r >= 0.130) & (r <= 0.295)
    eye = np.where(iris_mask[..., None], iris_col, eye)

    # Dark limbal ring (r = 0.268 .. 0.312)
    limbal_mask = (r >= 0.268) & (r <= 0.312)
    eye = np.where(limbal_mask[..., None], np.array([0.04, 0.025, 0.02], dtype=np.float32), eye)

    # Deep black pupil (r < 0.145)
    pupil_mask = r < 0.145
    eye = np.where(pupil_mask[..., None], np.array([0.018, 0.016, 0.02], dtype=np.float32), eye)

    # Two crisp animated-film white specular catchlights
    eye_img = Image.fromarray(np.clip(eye * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(eye_img)
    dr.ellipse([int(sz * 0.35), int(sz * 0.31), int(sz * 0.455), int(sz * 0.415)], fill=(255, 255, 255))
    dr.ellipse([int(sz * 0.565), int(sz * 0.565), int(sz * 0.62), int(sz * 0.62)], fill=(246, 248, 255))
    flat_n = np.full((sz, sz, 3), [128, 128, 255], dtype=np.uint8)
    textures["char_eye"] = {
        "color": png_bytes(np.array(eye_img, dtype=np.uint8)),
        "normal": png_bytes(flat_n),
        "mr": png_bytes(pack_mr(np.full((sz, sz), 0.16, dtype=np.float32))),
    }

    # 3. Espresso-black stylized hair with warm sheen strands (256x256)
    n_hr = tileable_fbm(sz, 3, 6, seed=211)
    strands = 0.5 + 0.5 * np.sin((xx * 58.0 + n_hr * 2.4) * 2.0 * math.pi)
    h_hr = np.clip(strands * 0.78 + n_hr * 0.22, 0.0, 1.0)
    base_hr = np.stack([
        0.075 + 0.055 * h_hr,
        0.054 + 0.042 * h_hr,
        0.044 + 0.032 * h_hr,
    ], axis=-1)
    textures["char_hair"] = {
        "color": png_bytes(np.clip(base_hr * 255.0, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_hr, 1.8)),
        "mr": png_bytes(pack_mr(0.32 + 0.14 * (1.0 - strands))),
    }

    # 4. Breathable cream-oatmeal Cambodian linen shirt (256x256)
    n_ln = tileable_fbm(sz, 3, 6, seed=221)
    wx = 0.5 + 0.5 * np.sin(xx * 90.0 * 2.0 * math.pi)
    wy = 0.5 + 0.5 * np.sin(yy * 90.0 * 2.0 * math.pi)
    weave = (wx + wy) * 0.5
    h_ln = np.clip(weave * 0.65 + n_ln * 0.35, 0.0, 1.0)
    base_ln = np.stack([
        0.86 + 0.07 * (h_ln - 0.5),
        0.80 + 0.07 * (h_ln - 0.5),
        0.71 + 0.06 * (h_ln - 0.5),
    ], axis=-1)
    textures["char_linen"] = {
        "color": png_bytes(np.clip(base_ln * 255.0, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_ln, 1.8)),
        "mr": png_bytes(pack_mr(0.78 + 0.10 * (1.0 - weave))),
    }

    # 5. Authentic Red, Cream & Gold Checkered Khmer Krama (512x512)
    ksz = 512
    ky, kx = np.meshgrid(
        np.linspace(0, 1, ksz, endpoint=False, dtype=np.float32),
        np.linspace(0, 1, ksz, endpoint=False, dtype=np.float32),
        indexing="ij",
    )
    cells = 12.0
    cx = (kx * cells) % 1.0
    cy = (ky * cells) % 1.0
    warp_red = cx < 0.52
    weft_red = cy < 0.52
    # Thin woven gold accent pinstripes inside the cream/red checks
    gold_x = (cx > 0.72) & (cx < 0.78)
    gold_y = (cy > 0.72) & (cy < 0.78)

    c_maroon = np.array([0.54, 0.12, 0.13], dtype=np.float32)
    c_crimson = np.array([0.78, 0.19, 0.18], dtype=np.float32)
    c_cream = np.array([0.94, 0.87, 0.74], dtype=np.float32)
    c_gold = np.array([0.88, 0.69, 0.31], dtype=np.float32)

    # Traditional twill alternation at intersections
    twill = ((np.floor(kx * ksz * 0.5) + np.floor(ky * ksz * 0.5)) % 2) == 0
    krama = np.where((warp_red & weft_red)[..., None], c_maroon,
            np.where((warp_red | weft_red)[..., None],
                     np.where(twill[..., None], c_crimson, c_cream * 0.90),
                     c_cream))
    krama = np.where((gold_x | gold_y)[..., None], krama * 0.35 + c_gold * 0.65, krama)

    # Crisp twill-weave normal map
    kwx = 0.5 + 0.5 * np.sin(kx * 180.0 * 2.0 * math.pi)
    kwy = 0.5 + 0.5 * np.sin(ky * 180.0 * 2.0 * math.pi)
    h_kr = np.where(twill, kwx, kwy)
    n_kr = tileable_fbm(ksz, 2, 16, seed=231)
    h_kr = np.clip(h_kr * 0.80 + n_kr * 0.20, 0.0, 1.0)
    krama *= (0.92 + 0.16 * h_kr[..., None])
    textures["char_krama"] = {
        "color": png_bytes(np.clip(krama * 255.0, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_kr, 2.4)),
        "mr": png_bytes(pack_mr(0.74 + 0.12 * (1.0 - h_kr))),
    }

    # 6. Hand-dyed Rich Indigo Khmer Sampot (256x256)
    n_sp = tileable_fbm(sz, 3, 8, seed=241)
    swx = 0.5 + 0.5 * np.sin(xx * 96.0 * 2.0 * math.pi)
    swy = 0.5 + 0.5 * np.sin(yy * 72.0 * 2.0 * math.pi)
    ikat = 0.5 + 0.5 * np.sin((yy * 28.0 + n_sp * 2.2) * 2.0 * math.pi)
    h_sp = np.clip(swx * 0.35 + swy * 0.40 + n_sp * 0.25, 0.0, 1.0)
    base_sp = np.stack([
        0.18 + 0.05 * ikat + 0.025 * (h_sp - 0.5),
        0.25 + 0.06 * ikat + 0.025 * (h_sp - 0.5),
        0.44 + 0.09 * ikat + 0.035 * (h_sp - 0.5),
    ], axis=-1)
    textures["char_sampot"] = {
        "color": png_bytes(np.clip(base_sp * 255.0, 0, 255).astype(np.uint8)),
        "normal": png_bytes(height_to_normal(h_sp, 2.0)),
        "mr": png_bytes(pack_mr(0.72 + 0.12 * (1.0 - h_sp))),
    }

    return textures


# ---------------------------------------------------------------------------
# Smooth Vertex-Normal Organic Geometry Helpers
# ---------------------------------------------------------------------------

def _v_add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def _v_sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _v_mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def _v_dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(v):
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def quat_from_axis_angle(axis, angle):
    ax, ay, az = _v_norm(axis)
    s = math.sin(angle * 0.5)
    return [round(ax * s, 6), round(ay * s, 6), round(az * s, 6), round(math.cos(angle * 0.5), 6)]


def loft_rings(mp, rings, u_wrap=1.0, v_wrap=1.0, cap_start=False, cap_end=False):
    """Loft a list of K closed rings (each M 3D points) with smooth averaged outward normals."""
    k_cnt = len(rings)
    if k_cnt < 2:
        return
    m_cnt = len(rings[0])
    # Compute smooth ring vertex normals
    v_nors = [[(0.0, 0.0, 0.0) for _ in range(m_cnt)] for _ in range(k_cnt)]
    for k in range(k_cnt - 1):
        r0, r1 = rings[k], rings[k + 1]
        for j in range(m_cnt):
            j1 = (j + 1) % m_cnt
            p00, p01 = r0[j], r0[j1]
            p10, p11 = r1[j], r1[j1]
            fn = _v_cross(_v_sub(p01, p00), _v_sub(p10, p00))
            if _v_dot(fn, fn) > 1e-14:
                v_nors[k][j] = _v_add(v_nors[k][j], fn)
                v_nors[k][j1] = _v_add(v_nors[k][j1], fn)
                v_nors[k + 1][j] = _v_add(v_nors[k + 1][j], fn)
                v_nors[k + 1][j1] = _v_add(v_nors[k + 1][j1], fn)

    # Check outward orientation against ring centroids
    align_sum = 0.0
    for k in range(k_cnt):
        cx = sum(p[0] for p in rings[k]) / m_cnt
        cy = sum(p[1] for p in rings[k]) / m_cnt
        cz = sum(p[2] for p in rings[k]) / m_cnt
        for j in range(m_cnt):
            align_sum += _v_dot(v_nors[k][j], _v_sub(rings[k][j], (cx, cy, cz)))
    flip = align_sum < 0.0

    # Emit vertex grid with duplicated seam column (m_cnt + 1) for clean UV wrapping
    base = len(mp.pos)
    stride = m_cnt + 1
    for k in range(k_cnt):
        v_coord = (k / (k_cnt - 1)) * v_wrap
        for j in range(stride):
            jj = j % m_cnt
            n = _v_norm(v_nors[k][jj])
            if flip:
                n = (-n[0], -n[1], -n[2])
            mp.pos.append(rings[k][jj])
            mp.nor.append(n)
            mp.uv.append(((j / m_cnt) * u_wrap, v_coord))

    for k in range(k_cnt - 1):
        for j in range(m_cnt):
            a = base + k * stride + j
            b = a + 1
            c = a + stride
            d = c + 1
            if not flip:
                mp.idx.extend([a, b, c, b, d, c])
            else:
                mp.idx.extend([a, c, b, b, c, d])

    if cap_start:
        c0 = (
            sum(p[0] for p in rings[0]) / m_cnt,
            sum(p[1] for p in rings[0]) / m_cnt,
            sum(p[2] for p in rings[0]) / m_cnt,
        )
        t_dir = _v_norm(_v_sub(c0, (
            sum(p[0] for p in rings[1]) / m_cnt,
            sum(p[1] for p in rings[1]) / m_cnt,
            sum(p[2] for p in rings[1]) / m_cnt,
        )))
        for j in range(m_cnt):
            j1 = (j + 1) % m_cnt
            if not flip:
                mp.add_tri(c0, rings[0][j1], rings[0][j], (0.5, 0.5), (1, 0), (0, 1), normal=t_dir)
            else:
                mp.add_tri(c0, rings[0][j], rings[0][j1], (0.5, 0.5), (0, 1), (1, 0), normal=t_dir)

    if cap_end:
        ce = (
            sum(p[0] for p in rings[-1]) / m_cnt,
            sum(p[1] for p in rings[-1]) / m_cnt,
            sum(p[2] for p in rings[-1]) / m_cnt,
        )
        t_dir = _v_norm(_v_sub(ce, (
            sum(p[0] for p in rings[-2]) / m_cnt,
            sum(p[1] for p in rings[-2]) / m_cnt,
            sum(p[2] for p in rings[-2]) / m_cnt,
        )))
        for j in range(m_cnt):
            j1 = (j + 1) % m_cnt
            if not flip:
                mp.add_tri(ce, rings[-1][j], rings[-1][j1], (0.5, 0.5), (0, 1), (1, 0), normal=t_dir)
            else:
                mp.add_tri(ce, rings[-1][j1], rings[-1][j], (0.5, 0.5), (1, 0), (0, 1), normal=t_dir)


def sweep_tube(mp, spine, radii, segs=16, z_scale=1.0, cap_start=True, cap_end=True, uv_scale=(1.0, 1.0)):
    """Parallel-transport smooth tube along 3D spine points with scalar or (rx, rz) radii."""
    n = len(spine)
    if n < 2:
        return
    tangents = []
    for i in range(n):
        if i == 0:
            t = _v_sub(spine[1], spine[0])
        elif i == n - 1:
            t = _v_sub(spine[-1], spine[-2])
        else:
            t = _v_sub(spine[i + 1], spine[i - 1])
        tangents.append(_v_norm(t))

    # Pick initial orthogonal frame
    up_ref = (0.0, 0.0, 1.0) if abs(tangents[0][2]) < 0.85 else (1.0, 0.0, 0.0)
    b1 = _v_norm(_v_cross(tangents[0], up_ref))
    b2 = _v_norm(_v_cross(tangents[0], b1))

    rings = []
    for i in range(n):
        if i > 0:
            t = tangents[i]
            proj = _v_dot(b1, t)
            b1_c = _v_sub(b1, _v_mul(t, proj))
            if _v_dot(b1_c, b1_c) > 1e-8:
                b1 = _v_norm(b1_c)
            b2 = _v_norm(_v_cross(t, b1))
        rad = radii[i]
        if isinstance(rad, (tuple, list)):
            rx, rz = float(rad[0]), float(rad[1])
        else:
            rx, rz = float(rad), float(rad) * z_scale
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            pt = _v_add(spine[i], _v_add(_v_mul(b1, rx * ca), _v_mul(b2, rz * sa)))
            ring.append(pt)
        rings.append(ring)

    loft_rings(mp, rings, u_wrap=uv_scale[0], v_wrap=uv_scale[1], cap_start=cap_start, cap_end=cap_end)


def uv_ellipsoid(mp, center, radii, seg_u=24, seg_v=16, rot_x=0.0, rot_y_ang=0.0, rot_z=0.0, forward_uv=False):
    """Smooth analytical ellipsoid. When forward_uv=True, maps UV (0.5, 0.5) to local +Z."""
    rx, ry, rz = radii
    cx, cy, cz = center
    c_x, s_x = math.cos(rot_x), math.sin(rot_x)
    c_y, s_y = math.cos(rot_y_ang), math.sin(rot_y_ang)
    c_z, s_z = math.cos(rot_z), math.sin(rot_z)

    def xform_vec(vx, vy, vz):
        if rot_z != 0.0:
            vx, vy = vx * c_z - vy * s_z, vx * s_z + vy * c_z
        if rot_x != 0.0:
            vy, vz = vy * c_x - vz * s_x, vy * s_x + vz * c_x
        if rot_y_ang != 0.0:
            vx, vz = vx * c_y + vz * s_y, -vx * s_y + vz * c_y
        return (vx, vy, vz)

    base = len(mp.pos)
    stride = seg_u + 1
    for iv in range(seg_v + 1):
        v = iv / seg_v
        phi = v * math.pi
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(stride):
            u = iu / seg_u
            theta = u * 2.0 * math.pi
            st, ct = math.sin(theta), math.cos(theta)
            lx = sp * ct
            ly = cp
            lz = sp * st
            px, py, pz = xform_vec(lx * rx, ly * ry, lz * rz)
            nx, ny, nz = _v_norm(xform_vec(lx / max(rx, 1e-5), ly / max(ry, 1e-5), lz / max(rz, 1e-5)))
            mp.pos.append((cx + px, cy + py, cz + pz))
            mp.nor.append((nx, ny, nz))
            if forward_uv:
                if lz >= 0.0:
                    mp.uv.append((0.5 + 0.45 * lx, 0.5 - 0.45 * ly))
                else:
                    mp.uv.append((0.02, 0.02))
            else:
                mp.uv.append((u, v))

    for iv in range(seg_v):
        for iu in range(seg_u):
            a = base + iv * stride + iu
            b = a + 1
            c = a + stride
            d = c + 1
            mp.idx.extend([a, b, c, b, d, c])


def build_sculpted_head(mp_skin, mp_eye, mp_hair, mp_lip, mp_teeth):
    """Stylized animated-film Cambodian villager head with expressive eyes, smile & layered hair."""
    # Neck (warm natural animated-film proportions flaring smoothly into Mandarin collar)
    sweep_tube(mp_skin, [(0.0, -0.03, -0.005), (0.0, 0.035, 0.0), (0.0, 0.095, 0.004)],
               [0.068, 0.056, 0.053], segs=18, cap_start=True, cap_end=False)

    # Parametric sculpted cranium & face
    cx, cy, cz = 0.0, 0.215, 0.008
    seg_u, seg_v = 36, 28
    base = len(mp_skin.pos)
    stride = seg_u + 1
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        phi = v * math.pi
        sp, cp = math.sin(phi), math.cos(phi)
        row = []
        for iu in range(stride):
            u = iu / seg_u
            theta = u * 2.0 * math.pi
            # theta=0 -> +Z face forward
            dx = sp * math.sin(theta)
            dy = cp
            dz = sp * math.cos(theta)

            rx = 0.104
            ry = 0.120
            rz = 0.108
            # Taper softly at lower jaw & cheeks for friendly animated-film silhouette
            if dy < 0.0:
                jaw = abs(dy)
                rx *= (1.0 - 0.24 * jaw ** 1.25)
                if dz > 0.0:
                    rz *= (1.0 - 0.06 * jaw ** 1.6)
            px = dx * rx
            py = dy * ry
            pz = dz * rz

            # Gentle cheek fullness
            if dz > 0.2:
                cheek_l = math.exp(-((dx - 0.56) ** 2 / 0.11 + (dy + 0.18) ** 2 / 0.10))
                cheek_r = math.exp(-((dx + 0.56) ** 2 / 0.11 + (dy + 0.18) ** 2 / 0.10))
                pz += 0.011 * (cheek_l + cheek_r)
                # Subtle eye socket recess so large glossy eyes sit naturally
                sock_l = math.exp(-((dx - 0.36) ** 2 / 0.06 + (dy - 0.05) ** 2 / 0.05))
                sock_r = math.exp(-((dx + 0.36) ** 2 / 0.06 + (dy - 0.05) ** 2 / 0.05))
                pz -= 0.012 * (sock_l + sock_r)
                # Friendly rounded chin projection
                chin = math.exp(-(dx ** 2 / 0.14 + (dy + 0.72) ** 2 / 0.08))
                pz += 0.012 * chin

            row.append((cx + px, cy + py, cz + pz))
        grid.append(row)

    # Compute smooth normals on parametric head
    nors = [[(0.0, 0.0, 0.0) for _ in range(stride)] for _ in range(seg_v + 1)]
    for iv in range(seg_v):
        for iu in range(seg_u):
            p00, p01 = grid[iv][iu], grid[iv][iu + 1]
            p10 = grid[iv + 1][iu]
            fn = _v_cross(_v_sub(p10, p00), _v_sub(p01, p00))
            nors[iv][iu] = _v_add(nors[iv][iu], fn)
            nors[iv][iu + 1] = _v_add(nors[iv][iu + 1], fn)
            nors[iv + 1][iu] = _v_add(nors[iv + 1][iu], fn)
            nors[iv + 1][iu + 1] = _v_add(nors[iv + 1][iu + 1], fn)

    for iv in range(seg_v + 1):
        for iu in range(stride):
            mp_skin.pos.append(grid[iv][iu])
            mp_skin.nor.append(_v_norm(nors[iv][iu % seg_u]))
            mp_skin.uv.append((iu / seg_u, iv / seg_v))
    for iv in range(seg_v):
        for iu in range(seg_u):
            a = base + iv * stride + iu
            b = a + 1
            c = a + stride
            d = c + 1
            mp_skin.idx.extend([a, c, b, b, c, d])

    # Sculpted nose bridge & rounded tip
    sweep_tube(mp_skin, [
        (0.0, 0.236, 0.104),
        (0.0, 0.212, 0.118),
        (0.0, 0.190, 0.130),
        (0.0, 0.180, 0.123),
    ], [0.011, 0.012, 0.016, 0.011], segs=12, z_scale=0.88)
    for sx in (-1, 1):
        uv_ellipsoid(mp_skin, (sx * 0.013, 0.186, 0.116), (0.011, 0.009, 0.010), seg_u=12, seg_v=8)

    # Sculpted ears
    for sx in (-1, 1):
        uv_ellipsoid(mp_skin, (sx * 0.102, 0.205, -0.008), (0.017, 0.032, 0.022),
                     seg_u=14, seg_v=10, rot_y_ang=sx * 0.25, rot_z=sx * 0.12)

    # Expressive forward-UV 3D eyeballs, curved upper lash lines & arched eyebrows
    for sx in (-1, 1):
        ex, ey, ez = sx * 0.041, 0.222, 0.096
        uv_ellipsoid(mp_eye, (ex, ey, ez), (0.026, 0.028, 0.020), seg_u=22, seg_v=16, forward_uv=True)
        # Upper lash / eyelid curve
        lash = [
            (ex - sx * 0.027, ey + 0.010, ez + 0.010),
            (ex - sx * 0.010, ey + 0.025, ez + 0.018),
            (ex + sx * 0.010, ey + 0.026, ez + 0.018),
            (ex + sx * 0.027, ey + 0.012, ez + 0.010),
        ]
        sweep_tube(mp_hair, lash, [0.0042, 0.0065, 0.0065, 0.0048], segs=8)
        # Arched warm welcoming eyebrow
        brow = [
            (ex - sx * 0.022, ey + 0.044, ez + 0.013),
            (ex - sx * 0.004, ey + 0.054, ez + 0.017),
            (ex + sx * 0.016, ey + 0.052, ez + 0.015),
            (ex + sx * 0.030, ey + 0.042, ez + 0.007),
        ]
        sweep_tube(mp_hair, brow, [0.0065, 0.0085, 0.0075, 0.0045], segs=8)

    # Warm joyful smile: sculpted upper & lower lips + curved white upper teeth band
    upper_lip = [
        (-0.036, 0.157, 0.094),
        (-0.019, 0.152, 0.107),
        (0.000, 0.153, 0.111),
        (0.019, 0.152, 0.107),
        (0.036, 0.157, 0.094),
    ]
    lower_lip = [
        (-0.035, 0.155, 0.093),
        (-0.018, 0.140, 0.105),
        (0.000, 0.136, 0.109),
        (0.018, 0.140, 0.105),
        (0.035, 0.155, 0.093),
    ]
    teeth_arc = [
        (-0.028, 0.151, 0.097),
        (-0.014, 0.146, 0.105),
        (0.000, 0.146, 0.108),
        (0.014, 0.146, 0.105),
        (0.028, 0.151, 0.097),
    ]
    sweep_tube(mp_teeth, teeth_arc, [0.0045, 0.0065, 0.007, 0.0065, 0.0045], segs=8)
    sweep_tube(mp_lip, upper_lip, [0.004, 0.0055, 0.006, 0.0055, 0.004], segs=8)
    sweep_tube(mp_lip, lower_lip, [0.004, 0.0065, 0.0075, 0.0065, 0.004], segs=8)

    # Layered stylized dark hair cap (covers top, back & upper sides snugly)
    uv_ellipsoid(mp_hair, (0.0, 0.236, -0.008), (0.112, 0.116, 0.116), seg_u=28, seg_v=20)
    uv_ellipsoid(mp_hair, (0.0, 0.205, -0.036), (0.104, 0.099, 0.094), seg_u=24, seg_v=16)

    # 22 sculpted curved tapered hair locks (side-parted hairline, crown tufts, sideburns)
    locks = [
        # Front swept fringe (side-parted warmly to character's left)
        ([(-0.04, 0.34, 0.05), (-0.01, 0.33, 0.095), (0.03, 0.30, 0.112), (0.06, 0.28, 0.102)], [0.032, 0.028, 0.019, 0.005]),
        ([(-0.02, 0.35, 0.04), (0.02, 0.34, 0.092), (0.06, 0.31, 0.105), (0.09, 0.28, 0.088)], [0.030, 0.025, 0.017, 0.005]),
        ([(0.01, 0.35, 0.03), (0.05, 0.34, 0.080), (0.09, 0.30, 0.088), (0.11, 0.26, 0.065)], [0.028, 0.024, 0.016, 0.005]),
        ([(-0.06, 0.33, 0.04), (-0.08, 0.31, 0.082), (-0.09, 0.28, 0.096)], [0.028, 0.022, 0.006]),
        ([(-0.07, 0.32, 0.02), (-0.10, 0.29, 0.058), (-0.105, 0.25, 0.068)], [0.026, 0.020, 0.005]),
        # Playful lifted crown tufts
        ([(0.00, 0.33, -0.02), (0.01, 0.37, 0.02), (0.04, 0.365, 0.07)], [0.032, 0.024, 0.006]),
        ([(-0.04, 0.33, -0.01), (-0.03, 0.375, 0.03), (0.00, 0.37, 0.08)], [0.030, 0.022, 0.006]),
        ([(0.04, 0.33, -0.02), (0.06, 0.365, 0.02), (0.08, 0.35, 0.06)], [0.028, 0.020, 0.005]),
        ([(-0.05, 0.32, -0.06), (-0.04, 0.36, -0.02), (0.00, 0.365, 0.02)], [0.030, 0.024, 0.008]),
        ([(0.05, 0.32, -0.06), (0.04, 0.36, -0.02), (0.01, 0.365, 0.02)], [0.030, 0.024, 0.008]),
        # Sideburns & temple locks
        ([(-0.095, 0.28, 0.03), (-0.106, 0.23, 0.035), (-0.104, 0.19, 0.028)], [0.020, 0.014, 0.004]),
        ([(0.095, 0.28, 0.03), (0.106, 0.23, 0.035), (0.104, 0.19, 0.028)], [0.020, 0.014, 0.004]),
        ([(-0.10, 0.27, -0.01), (-0.108, 0.22, -0.015), (-0.10, 0.17, -0.018)], [0.022, 0.015, 0.005]),
        ([(0.10, 0.27, -0.01), (0.108, 0.22, -0.015), (0.10, 0.17, -0.018)], [0.022, 0.015, 0.005]),
        # Back nape locks
        ([(-0.06, 0.24, -0.09), (-0.06, 0.18, -0.095), (-0.05, 0.13, -0.080)], [0.026, 0.020, 0.007]),
        ([(-0.02, 0.24, -0.10), (-0.02, 0.17, -0.102), (-0.01, 0.12, -0.084)], [0.028, 0.022, 0.007]),
        ([(0.02, 0.24, -0.10), (0.02, 0.17, -0.102), (0.01, 0.12, -0.084)], [0.028, 0.022, 0.007]),
        ([(0.06, 0.24, -0.09), (0.06, 0.18, -0.095), (0.05, 0.13, -0.080)], [0.026, 0.020, 0.007]),
        ([(-0.08, 0.28, -0.06), (-0.09, 0.22, -0.075), (-0.08, 0.16, -0.065)], [0.025, 0.018, 0.006]),
        ([(0.08, 0.28, -0.06), (0.09, 0.22, -0.075), (0.08, 0.16, -0.065)], [0.025, 0.018, 0.006]),
        ([(-0.03, 0.31, -0.09), (-0.02, 0.27, -0.115), (0.00, 0.22, -0.115)], [0.028, 0.024, 0.010]),
        ([(0.03, 0.31, -0.09), (0.02, 0.27, -0.115), (0.00, 0.22, -0.115)], [0.028, 0.024, 0.010]),
    ]
    for sp, rads in locks:
        sweep_tube(mp_hair, sp, rads, segs=10, z_scale=0.68, cap_start=True, cap_end=True)


def build_krama_tail(mp_krama, x_off, z_off, top_y, bot_y, width=0.125, thick=0.022, wave_phase=0.0):
    """Draped 3D ribbon tail of the Khmer checkered krama with 9 bottom fringe tassels."""
    rows = 10
    rings = []
    for k in range(rows):
        t = k / (rows - 1)
        y = top_y + (bot_y - top_y) * t
        x = x_off + 0.016 * math.sin(t * math.pi * 1.4 + wave_phase)
        z = z_off + 0.018 * math.cos(t * math.pi * 0.85) + 0.012 * t
        w = width * (0.94 + 0.12 * t)
        hw, ht = w * 0.5, thick * 0.5
        # Soft rounded-rectangle cross-section
        pts = [
            (x - hw, y, z),
            (x - hw * 0.55, y, z + ht),
            (x + hw * 0.55, y, z + ht),
            (x + hw, y, z),
            (x + hw * 0.55, y, z - ht),
            (x - hw * 0.55, y, z - ht),
        ]
        rings.append(pts)
    loft_rings(mp_krama, rings, u_wrap=0.45, v_wrap=1.1, cap_start=True, cap_end=True)

    # 9 sculpted fringe tassels along bottom edge
    end_x = x_off + 0.016 * math.sin(math.pi * 1.4 + wave_phase)
    end_z = z_off + 0.018 * math.cos(math.pi * 0.85) + 0.012
    end_w = width * 1.06
    for i in range(9):
        u = -0.46 + (i / 8.0) * 0.92
        tx = end_x + u * end_w
        tz = end_z + 0.004 * math.sin(i * 1.7)
        sweep_tube(mp_krama, [(tx, bot_y + 0.004, tz), (tx + u * 0.008, bot_y - 0.044, tz + 0.005)],
                   [0.0042, 0.0022], segs=6)


def build_khmer_character_and_pier(NodeBuilder, light_list):
    """Build unobstructed boat-landing pier and articulated 3D Khmer villager."""
    # ------------------------------------------------------------------
    # 1. Unobstructed Boat-Landing Pier (ស្ពានឈើមាត់ស្រះ)
    # ------------------------------------------------------------------
    pier = NodeBuilder("Character_Pier", origin=(0.0, 0.0, 0.0), yaw=0.0)
    px, deck_y = -2.20, 0.90
    pw = 1.68
    z_start, z_end = 1.85, 5.55

    # Individual weathered boardwalk planks with 2cm gaps
    plank_step = 0.24
    z = z_start
    while z <= z_end:
        pier.box("dark_wood", px, deck_y - 0.035, z, pw, 0.07, 0.215, uv_tile=0.55)
        z += plank_step

    # Longitudinal stringers beneath deck
    for sx in (px - 0.68, px + 0.68):
        pier.box("dark_wood", sx, deck_y - 0.13, (z_start + z_end) * 0.5, 0.14, 0.12, (z_end - z_start) + 0.25)

    # Submerged hardwood support piles
    for pz in (2.2, 3.3, 4.4, 5.35):
        for sx in (px - 0.68, px + 0.68):
            pier.cylinder("dark_wood", sx, -1.05, deck_y - 0.08, pz, 0.10, 0.095, segs=8)

    # Low 0.46m timber mooring bollards wrapped with hemp rope loops (never hides character!)
    for pz in (3.1, 4.35, 5.42):
        for sx in (px - 0.72, px + 0.72):
            pier.cylinder("dark_wood", sx, deck_y, deck_y + 0.46, pz, 0.075, 0.070, segs=8)
            pier.cylinder("bamboo", sx, deck_y + 0.30, deck_y + 0.36, pz, 0.084, 0.084, segs=10)
    # Loose low sagging rope along both pier sides
    mp_rope = pier.part("bamboo")
    for sx in (px - 0.72, px + 0.72):
        for z0, z1 in [(3.1, 4.35), (4.35, 5.42)]:
            rope_pts = []
            for s in range(7):
                t = s / 6.0
                rope_pts.append((sx, deck_y + 0.33 - 0.10 * math.sin(t * math.pi), z0 + (z1 - z0) * t))
            sweep_tube(mp_rope, rope_pts, [0.018] * 7, segs=6)

    # Three wide steps stepping down to the north village bank
    for k in range(3):
        t = (k + 1) / 3.0
        pier.box("dark_wood", px, deck_y * (1.0 - t) + 0.02, z_start - k * 0.36 - 0.25, 1.48, 0.07, 0.30)

    # ------------------------------------------------------------------
    # 2. Articulated Hierarchical 3D Khmer Villager (អ្នកភូមិខ្មែរ)
    # ------------------------------------------------------------------
    char_world_pos = [px, deck_y, 4.95]
    char_yaw = -0.22
    char_root_quat = quat_from_axis_angle((0, 1, 0), char_yaw)

    # LowerBody: Sandals, ankles, draped pleated deep-indigo Sampot, knotted sash
    lower = NodeBuilder("Char_LowerBody", translation=[0.0, 0.0, 0.0], local_space=True)
    mp_skin_l = lower.part("char_skin")
    mp_wood_l = lower.part("dark_wood")
    mp_sampot = lower.part("char_sampot")

    for sx in (-1, 1):
        fx = sx * 0.105
        # Sandal sole & straps
        lower.box("dark_wood", fx, 0.016, 0.04, 0.095, 0.032, 0.235)
        uv_ellipsoid(mp_skin_l, (fx, 0.048, 0.055), (0.044, 0.028, 0.102), seg_u=14, seg_v=10)
        sweep_tube(mp_wood_l, [
            (fx - 0.046, 0.032, 0.06),
            (fx, 0.076, 0.05),
            (fx + 0.046, 0.032, 0.06),
        ], [0.012, 0.014, 0.012], segs=6)
        # Bare sun-kissed ankles/shins
        sweep_tube(mp_skin_l, [(fx, 0.04, -0.005), (fx, 0.22, 0.0)], [0.042, 0.050], segs=14)

    # Sculpted draped deep-indigo Sampot (sarong/chong-kben style)
    sampot_rings = []
    profiles = [
        (0.19, 0.205, 0.128, 0.055),
        (0.28, 0.212, 0.132, 0.050),
        (0.40, 0.216, 0.138, 0.045),
        (0.54, 0.208, 0.142, 0.042),
        (0.68, 0.198, 0.140, 0.038),
        (0.80, 0.184, 0.134, 0.032),
        (0.88, 0.172, 0.126, 0.025),
        (0.93, 0.176, 0.130, 0.022),
        (0.955, 0.160, 0.118, 0.018),
    ]
    m_seg = 28
    for py, rx, rz, pleat in profiles:
        ring = []
        for j in range(m_seg):
            a = (j / m_seg) * 2.0 * math.pi
            mod = 1.0 + pleat * math.cos(a * 7.0)
            ring.append((math.sin(a) * rx * mod, py, math.cos(a) * rz * mod))
        sampot_rings.append(ring)
    loft_rings(mp_sampot, sampot_rings, u_wrap=1.5, v_wrap=1.2, cap_start=True, cap_end=True)

    # Front center draped fold panel
    fold_rings = []
    for py, w, zf in [(0.21, 0.12, 0.138), (0.50, 0.115, 0.150), (0.86, 0.110, 0.140)]:
        fold_rings.append([
            (-w * 0.5, py, zf - 0.022),
            (0.0, py, zf + 0.016),
            (w * 0.5, py, zf - 0.022),
            (0.0, py, zf - 0.032),
        ])
    loft_rings(mp_sampot, fold_rings, u_wrap=0.4, v_wrap=1.0, cap_start=True, cap_end=True)

    # Rolled waist sash band & knotted front tie with two short cloth ends
    sash_pts = []
    for j in range(25):
        a = (j / 24.0) * 2.0 * math.pi
        sash_pts.append((math.sin(a) * 0.168, 0.905, math.cos(a) * 0.126))
    sweep_tube(mp_sampot, sash_pts, [0.032] * 25, segs=10, cap_start=False, cap_end=False)
    uv_ellipsoid(mp_sampot, (0.0, 0.90, 0.148), (0.056, 0.042, 0.038), seg_u=14, seg_v=10)
    build_krama_tail(mp_sampot, -0.028, 0.152, 0.89, 0.69, width=0.068, thick=0.016, wave_phase=0.4)
    build_krama_tail(mp_sampot, 0.030, 0.148, 0.89, 0.72, width=0.062, thick=0.015, wave_phase=1.8)

    # Head (child of Torso)
    head = NodeBuilder("Char_Head", translation=[0.0, 0.420, 0.0], local_space=True)
    build_sculpted_head(
        head.part("char_skin"),
        head.part("char_eye"),
        head.part("char_hair"),
        head.part("char_lip"),
        head.part("char_teeth"),
    )

    # Woven 3D Bamboo Lantern (child of Right Arm, pivot at hand grip)
    lantern = NodeBuilder("Char_Lantern", translation=[-0.015, -0.265, 0.285], local_space=True)
    mp_lbam = lantern.part("bamboo")
    mp_lwood = lantern.part("dark_wood")
    mp_lglow = lantern.part("lantern_glow")

    # Curved rattan bail handle
    handle_pts = []
    for s in range(13):
        a = (s / 12.0) * math.pi
        handle_pts.append((math.cos(a) * 0.068, -0.095 + math.sin(a) * 0.105, 0.0))
    sweep_tube(mp_lbam, handle_pts, [0.0085] * 13, segs=8)

    # Turned dark hardwood cap & bottom base
    lantern.cylinder("dark_wood", 0.0, -0.125, -0.092, 0.0, 0.082, 0.060, segs=12)
    lantern.cylinder("dark_wood", 0.0, -0.388, -0.352, 0.0, 0.078, 0.086, segs=12)
    # Warm glowing inner core
    lantern.cylinder("lantern_glow", 0.0, -0.352, -0.125, 0.0, 0.074, 0.074, segs=14)
    uv_ellipsoid(mp_lglow, (0.0, -0.238, 0.0), (0.084, 0.102, 0.084), seg_u=16, seg_v=10)

    # 16 Helical split-bamboo diamond lattice ribs (8 CW + 8 CCW)
    for direction in (-1, 1):
        for r_idx in range(8):
            ang0 = (r_idx / 8.0) * 2.0 * math.pi
            rib_pts = []
            for s in range(9):
                t = s / 8.0
                y = -0.122 - t * 0.232
                bulge = 0.078 + 0.036 * math.sin(t * math.pi)
                ang = ang0 + direction * t * 1.15
                rib_pts.append((math.cos(ang) * bulge, y, math.sin(ang) * bulge))
            sweep_tube(mp_lbam, rib_pts, [0.006] * 9, segs=6)
    # Three horizontal woven bamboo hoop rings
    for t in (0.16, 0.50, 0.84):
        y = -0.122 - t * 0.232
        bulge = 0.080 + 0.036 * math.sin(t * math.pi)
        ring_pts = [(math.cos(j / 18 * 2 * math.pi) * bulge, y, math.sin(j / 18 * 2 * math.pi) * bulge) for j in range(19)]
        sweep_tube(mp_lbam, ring_pts, [0.0065] * 19, segs=6, cap_start=False, cap_end=False)

    # Right Arm (character's right side -X, holds the lantern)
    arm_r = NodeBuilder("Char_Arm_R", translation=[-0.205, 0.405, 0.0], children=[lantern], local_space=True)
    mp_rl = arm_r.part("char_linen")
    mp_rs = arm_r.part("char_skin")
    # Smooth rounded shoulder cap blending sleeve into torso
    uv_ellipsoid(mp_rl, (0.022, -0.022, 0.0), (0.078, 0.074, 0.080), seg_u=16, seg_v=12)
    # Cream linen sleeve + rolled cuff
    sweep_tube(mp_rl, [(0.028, -0.012, 0.0), (-0.032, -0.11, 0.02), (-0.040, -0.205, 0.068), (-0.032, -0.238, 0.132)],
               [0.068, 0.062, 0.056, 0.052], segs=14)
    cuff_r = [(-0.032 + math.cos(j / 14 * 2 * math.pi) * 0.055,
               -0.238 + math.sin(j / 14 * 2 * math.pi) * 0.055,
               0.132) for j in range(15)]
    sweep_tube(mp_rl, cuff_r, [0.015] * 15, segs=8, cap_start=False, cap_end=False)
    # Bare forearm
    sweep_tube(mp_rs, [(-0.032, -0.232, 0.125), (-0.020, -0.248, 0.195), (-0.015, -0.258, 0.255)],
               [0.041, 0.036, 0.031], segs=12)
    # Clean 5-fingered right hand gripping handle at (-0.015, -0.260, 0.285)
    uv_ellipsoid(mp_rs, (-0.015, -0.256, 0.280), (0.036, 0.022, 0.032), seg_u=14, seg_v=10)
    for fi, fx_off in enumerate((-0.026, -0.009, 0.008, 0.023)):
        flen = 0.042 if fi in (1, 2) else 0.035
        sweep_tube(mp_rs, [
            (-0.015 + fx_off, -0.248, 0.295),
            (-0.015 + fx_off, -0.252, 0.295 + flen * 0.65),
            (-0.015 + fx_off, -0.275, 0.295 + flen * 0.45),
            (-0.015 + fx_off, -0.282, 0.280),
        ], [0.0095, 0.0085, 0.0075, 0.0062], segs=7)
    # Thumb wrapping opposite side
    sweep_tube(mp_rs, [
        (0.018, -0.256, 0.268),
        (0.028, -0.264, 0.288),
        (0.012, -0.274, 0.296),
    ], [0.011, 0.0095, 0.0078], segs=7)

    # Left Arm (character's left side +X, open welcoming gesture)
    arm_l = NodeBuilder("Char_Arm_L", translation=[0.205, 0.405, 0.0], local_space=True)
    mp_ll = arm_l.part("char_linen")
    mp_ls = arm_l.part("char_skin")
    # Smooth rounded shoulder cap blending sleeve into torso
    uv_ellipsoid(mp_ll, (-0.022, -0.022, 0.0), (0.078, 0.074, 0.080), seg_u=16, seg_v=12)
    sweep_tube(mp_ll, [(-0.028, -0.012, 0.0), (0.045, -0.105, 0.02), (0.088, -0.195, 0.068), (0.125, -0.228, 0.130)],
               [0.068, 0.062, 0.056, 0.052], segs=14)
    cuff_l = [(0.125 + math.cos(j / 14 * 2 * math.pi) * 0.054,
               -0.228 + math.sin(j / 14 * 2 * math.pi) * 0.054,
               0.130) for j in range(15)]
    sweep_tube(mp_ll, cuff_l, [0.015] * 15, segs=8, cap_start=False, cap_end=False)
    sweep_tube(mp_ls, [(0.120, -0.222, 0.124), (0.155, -0.240, 0.185), (0.192, -0.250, 0.238)],
               [0.041, 0.036, 0.031], segs=12)
    # Clean 5-fingered open welcoming palm
    uv_ellipsoid(mp_ls, (0.214, -0.252, 0.268), (0.034, 0.018, 0.036), seg_u=14, seg_v=10, rot_y_ang=0.45, rot_z=0.35)
    finger_specs = [
        ((-0.020, 0.002, 0.028), (-0.042, 0.006, 0.072), 0.0085),
        ((-0.006, 0.002, 0.032), (-0.012, 0.008, 0.082), 0.0090),
        ((0.009, 0.001, 0.031), (0.018, 0.006, 0.078), 0.0085),
        ((0.022, 0.000, 0.026), (0.042, 0.003, 0.064), 0.0075),
    ]
    for f0, f1, fr in finger_specs:
        sweep_tube(mp_ls, [
            (0.214 + f0[0], -0.252 + f0[1], 0.268 + f0[2]),
            (0.214 + (f0[0] + f1[0]) * 0.55, -0.252 + (f0[1] + f1[1]) * 0.55, 0.268 + (f0[2] + f1[2]) * 0.55),
            (0.214 + f1[0], -0.252 + f1[1], 0.268 + f1[2]),
        ], [fr, fr * 0.88, fr * 0.68], segs=7)
    # Opposing open thumb
    sweep_tube(mp_ls, [
        (0.188, -0.246, 0.254),
        (0.166, -0.236, 0.270),
        (0.155, -0.228, 0.292),
    ], [0.011, 0.0095, 0.0075], segs=7)

    # Torso: Cream linen shirt + Mandarin collar + placket + 3 buttons + 3D Checkered Khmer Krama
    torso = NodeBuilder("Char_Torso", translation=[0.0, 0.90, 0.0], children=[head, arm_r, arm_l], local_space=True)
    mp_shirt = torso.part("char_linen")
    mp_krama = torso.part("char_krama")

    shirt_profiles = [
        (-0.02, 0.155, 0.118),
        (0.06, 0.160, 0.122),
        (0.18, 0.178, 0.132),
        (0.30, 0.196, 0.138),
        (0.39, 0.205, 0.130),
        (0.45, 0.145, 0.102),
        (0.48, 0.074, 0.074),
    ]
    t_rings = []
    for py, rx, rz in shirt_profiles:
        ring = []
        for j in range(28):
            a = (j / 28.0) * 2.0 * math.pi
            ring.append((math.sin(a) * rx, py, math.cos(a) * rz))
        t_rings.append(ring)
    loft_rings(mp_shirt, t_rings, u_wrap=1.4, v_wrap=1.2, cap_start=True, cap_end=True)

    # Mandarin collar band & button placket + 3 tiny wooden buttons
    collar_pts = [(math.sin(j / 20 * 2 * math.pi) * 0.072, 0.468, math.cos(j / 20 * 2 * math.pi) * 0.072) for j in range(21)]
    sweep_tube(mp_shirt, collar_pts, [0.018] * 21, segs=8, cap_start=False, cap_end=False)
    torso.box("char_linen", 0.0, 0.34, 0.139, 0.036, 0.24, 0.016)
    for by in (0.39, 0.33, 0.27):
        torso.cylinder("dark_wood", 0.0, by - 0.005, by + 0.005, 0.149, 0.0085, 0.0085, segs=8)

    # Cozy thick 3D checkered Khmer Krama scarf wrapped around neck/shoulders
    scarf_pts = []
    scarf_rads = []
    for j in range(25):
        a = (j / 24.0) * 2.0 * math.pi
        # cos(a) > 0 is front (+Z) where krama dips slightly warmly over chest
        front_dip = max(0.0, math.cos(a))
        sx = math.sin(a) * (0.140 + 0.012 * front_dip)
        sy = 0.432 - 0.072 * (front_dip ** 1.4) + 0.010 * math.sin(a * 3.0)
        sz = math.cos(a) * (0.122 + 0.036 * front_dip)
        scarf_pts.append((sx, sy, sz))
        scarf_rads.append((0.046 + 0.010 * front_dip, 0.035))
    sweep_tube(mp_krama, scarf_pts, scarf_rads, segs=12, cap_start=False, cap_end=False, uv_scale=(2.6, 0.55))

    # Two draped checkered krama tails with 3D fringe tassels over chest
    build_krama_tail(mp_krama, 0.082, 0.156, 0.40, 0.05, width=0.124, thick=0.022, wave_phase=0.2)
    build_krama_tail(mp_krama, 0.126, 0.122, 0.39, 0.09, width=0.106, thick=0.020, wave_phase=1.6)

    char_root = NodeBuilder(
        "Char_Root",
        translation=char_world_pos,
        rotation=char_root_quat,
        children=[lower, torso],
        local_space=True,
    )

    # Initial world-space lantern glow position for Filament POINT light
    l_local = (
        -0.205 + (-0.015),
        0.90 + 0.405 + (-0.265) - 0.238,
        0.0 + 0.285,
    )
    cs, sn = math.cos(char_yaw), math.sin(char_yaw)
    l_world = [
        round(char_world_pos[0] + l_local[0] * cs + l_local[2] * sn, 3),
        round(char_world_pos[1] + l_local[1], 3),
        round(char_world_pos[2] - l_local[0] * sn + l_local[2] * cs, 3),
    ]
    light_list.append({"label": "Character Bamboo Lantern", "position": l_world, "isCharLantern": True})

    rig_meta = {
        "nodes": {
            "Char_Root": {"translation": char_world_pos, "rotation": char_root_quat},
            "Char_Torso": {"translation": [0.0, 0.90, 0.0], "rotation": [0, 0, 0, 1]},
            "Char_Head": {"translation": [0.0, 0.420, 0.0], "rotation": [0, 0, 0, 1]},
            "Char_Arm_R": {"translation": [-0.205, 0.405, 0.0], "rotation": [0, 0, 0, 1]},
            "Char_Lantern": {"translation": [-0.015, -0.265, 0.285], "rotation": [0, 0, 0, 1]},
            "Char_Arm_L": {"translation": [0.205, 0.405, 0.0], "rotation": [0, 0, 0, 1]},
        },
        "lanternLocalCenter": [0.0, -0.238, 0.0],
        "lanternLightIndex": len(light_list) - 1,
    }
    return pier, char_root, rig_meta
