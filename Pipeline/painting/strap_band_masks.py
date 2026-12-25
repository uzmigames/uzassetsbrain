"""Masks and textures of the V strap (tunic standard): band coordinates (width b, length s in metres) taken
from the straight UV bands of strap_band_builder, 3D noise on the positions, colour of the central piece reused from the previous painting.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "painting-strap-band-masks",
  "stages": ["painting"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, scipy, Pillow",
  "inputs": {
    "work": "raster.npz of the new low (garment_blender_io extract + garment_material_masks fields)",
    "piece": "npz from strap_band_builder (pz, side, cols)",
    "old_tex": "painted BaseColor/Metallic/Normal of the previous version (same UV on the central piece)",
    "leather_swatch": "flat leather swatch (Docs/Library/Swatches)"
  },
  "outputs": {"png": "T_leather, T_gem (sRGB 8-bit), M_* (16-bit) and N_base.png (UzPainter normal: old bake on the central piece, flat on the straps)"},
  "effects": {"files": "writes only to --out", "shared_app": false},
  "usage": "python Pipeline/painting/strap_band_masks.py --work W --piece P.npz --old-basecolor B.png --old-metallic M.png --old-normal N.png --leather-swatch L.png --out OUT",
  "archetypes": ["leather-strap-belt"],
  "limits": ["Rivet 13 mm from the setting and stitching at 70% of the half-width: values of band 24", "Leather slightly lighter than ref 24 with the current swatch"]
}
CATALOG_JSON_END
"""
import argparse
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
for k in ("--work", "--piece", "--old-basecolor", "--old-metallic", "--old-normal", "--leather-swatch", "--out"):
    ap.add_argument(k, required=True)
ap.add_argument("--gem-half-width", type=float, default=0.0181)
A = ap.parse_args()
W, OUT = Path(A.work), Path(A.out)
OUT.mkdir(parents=True, exist_ok=True)
SW = Path(A.leather_swatch)
rz = np.load(W / "raster.npz")
tri = rz["tri_id"]
valid = tri >= 0
res = tri.shape[0]
P = rz["P"]
d = np.load(A.piece, allow_pickle=True)
pz = d["pz"][tri.clip(0)]
side = d["side"][tri.clip(0)]
cols = d["cols"]          # rows: side, face(0 front 1 back 2 high 3 low), u0, u1, v0, v1, length_m
rows, cs = np.nonzero(valid)
U = (cs + 0.5) / res
Vv = (rows + 0.5) / res
pzv, sdv, Pv = pz[valid], side[valid], P[valid]
strap = pzv == 0
face = np.full(len(U), -1)
b = np.zeros(len(U))
s = np.zeros(len(U))
for sg, fc, u0, u1, v0, v1, L in cols:
    m = strap & (sdv == sg) & (U >= u0 - 0.002) & (U <= u1 + 0.002)
    face[m] = int(fc)
    b[m] = np.clip(2 * (U[m] - u0) / (u1 - u0) - 1, -1, 1)
    s[m] = (Vv[m] - v0) / (v1 - v0) * L
front = face == 0


def pad(img):
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    return img[tuple(idx)]


def save16(name, vals):
    m = np.zeros((res, res))
    m[valid] = np.clip(vals, 0, 1)
    Image.fromarray((pad(m)[::-1] * 65535 + 0.5).astype(np.uint16)).save(OUT / f"{name}.png")
    print(name, "mean", round(float(m[valid].mean()), 4))


def sst(a, bb, x):
    t = np.clip((x - a) / (bb - a), 0, 1)
    return t * t * (3 - 2 * t)


def fbm(Q, freq, octaves=4, seed=0):
    rng = np.random.default_rng(seed)
    acc, amp, tot = 0, 1, 0
    for o in range(octaves):
        g = rng.normal(size=(3, 3))
        Qr = Q @ g * freq * (2 ** o)
        acc = acc + amp * np.sin(Qr[:, 0] + rng.random() * 6) * np.sin(Qr[:, 1] + rng.random() * 6) * np.sin(Qr[:, 2] + rng.random() * 6)
        tot += amp
        amp *= 0.55
    return 0.5 + 0.5 * acc / tot


# leather base colour: swatch tiled in strip space (10 cm tile, across = b * 8 mm), offset per side/face
Tsw = np.asarray(Image.open(SW).convert("RGB"), np.float32)
th, tw = Tsw.shape[:2]
off = (sdv * 0.37 + face * 0.11)
uu = ((s / 0.10 + off) % 1) * (tw - 1)
vvv = (((b * 0.008) / 0.10 + 0.5 + off * 0.5) % 1) * (th - 1)
col = Tsw[vvv.astype(int), uu.astype(int)]
img = np.zeros((res, res, 3), np.float32)
img[valid] = col
Image.fromarray(pad(img)[::-1].clip(0, 255).astype(np.uint8)).save(OUT / "T_leather.png")
# gem colour: the painted v2r3 base colour at the same UV (gem UVs unchanged)
old = np.asarray(Image.open(A.old_basecolor).convert("RGB").resize((res, res), Image.LANCZOS), np.float32)[::-1]
img = np.zeros((res, res, 3), np.float32)
img[valid] = old[rows, cs]
Image.fromarray(pad(img)[::-1].clip(0, 255).astype(np.uint8)).save(OUT / "T_gem.png")
met = np.asarray(Image.open(A.old_metallic).convert("L").resize((res, res), Image.BILINEAR), np.float32)[::-1] / 255
mv = met[rows, cs]
gem = ~strap
save16("M_gem_metal", gem * sst(0.35, 0.6, mv))
save16("M_gem_stone", gem * (1 - sst(0.35, 0.6, mv)))
save16("M_strap", strap.astype(float))
n1 = fbm(Pv, 260.0, 3, 11)
n2 = fbm(Pv, 40.0, 3, 12)
ab = np.abs(b)
save16("M_edge_wear", strap * sst(0.8, 0.95, ab) * sst(0.35, 0.62, n1) * (face != 1))                  # pale scuffed edges
save16("M_edge_dark", strap * sst(0.55, 0.85, ab) * (1 - sst(0.8, 0.95, ab)) * 0.8)                   # darker burnished band
save16("M_mottle", strap * sst(0.55, 0.75, n2))                                                         # broad lighter wear
dash = (np.floor(s / 0.004) % 2 == 0)
save16("M_stitch", front * sst(0.08, 0.02, np.abs(ab - 0.7)) * dash)                                     # stitch line 2.8 mm in from each edge
save16("M_stitch_groove", front * sst(0.1, 0.03, np.abs(ab - 0.7)))
gem_hw = A.gem_half_width
rv = front & (np.abs(s - (gem_hw + 0.013)) * 1.0 < 0.004)
dr = np.sqrt(((s - (gem_hw + 0.013)) / 0.0024) ** 2 + (b * 0.008 / 0.0024) ** 2)
save16("M_rivet", front * sst(1.0, 0.75, dr))
save16("M_rivet_ring", front * sst(1.35, 1.05, dr) * (1 - sst(1.0, 0.75, dr)))
save16("M_scratch", strap * (face == 0) * sst(0.74, 0.8, fbm(Pv * np.array([1, 1, 4.0]), 600.0, 2, 21)) * sst(0.4, 0.65, n2))
# UzPainter normal mesh map: v2 geometry bake on the gem, flat on the straps
nrm = np.asarray(Image.open(A.old_normal).convert("RGB").resize((res, res), Image.BILINEAR), np.float32)[::-1]
N = np.zeros((res, res, 3), np.float32)
N[...] = [128, 128, 255]
gm = np.zeros((res, res), bool)
gm[rows[gem], cs[gem]] = True
gm = ndi.binary_dilation(gm, iterations=4)
N[gm] = nrm[gm]
Image.fromarray(N[::-1].astype(np.uint8)).save(OUT / "N_base.png")
print("MASKS24_DONE", res, "strap texels", int(strap.sum()), "gem texels", int(gem.sum()))
