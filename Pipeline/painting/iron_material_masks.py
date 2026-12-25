"""Forged metal masks (hammered iron with rust) per texel of the low, following the tunic standard: relief of the high, AO of the high,
seeded 3D noise and colour swatches taken from the reference, projected in 3D (triplanar).
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "painting-iron-material-masks",
  "stages": ["painting"],
  "status": "candidate",
  "runtime": "System Python 3; numpy, scipy, Pillow",
  "inputs": {
    "work": "folder with raster.npz (garment_material_masks.py fields), ao.npy (garment_blender_io.py extract with --high-object) and highrelief.npz (garment_blender_io.py highrelief)",
    "swatches": "--iron-swatch and --rust-swatch: flat, seamless BaseColor swatches (Docs/Library/Swatches), in metres per repeat --iron-tile/--rust-tile"
  },
  "outputs": {"png": "T_iron, T_rust (sRGB 8-bit) and M_edge, M_rim_rust, M_seam_rust, M_rust_stain, M_cav, M_sheen (16-bit, image rows flipped as in the other mask tools)"},
  "effects": {"files": "writes only to --out", "shared_app": false},
  "usage": "python Pipeline/painting/iron_material_masks.py --work W --out OUT --iron-swatch ferro.png --rust-swatch ferrugem.png",
  "archetypes": ["plate-armour"],
  "limits": ["Relief thresholds in metres calibrated for plates with a 2-4 mm rim; another piece scale needs adjustment", "Combine with leather_distress_masks.py (hammer/pits/gash rules) for the hammered finish"]
}
CATALOG_JSON_END
"""
import argparse, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--iron-swatch", required=True); ap.add_argument("--rust-swatch", required=True)
ap.add_argument("--iron-tile", type=float, default=0.10); ap.add_argument("--rust-tile", type=float, default=0.05)
A = ap.parse_args(); W, OUT = Path(A.work), Path(A.out); OUT.mkdir(parents=True, exist_ok=True)
rz = np.load(W / "raster.npz"); valid = rz["tri_id"] >= 0; P = rz["P"]; N = rz["N"]; res = valid.shape[0]
ao = ndi.zoom(np.load(W / "ao.npy").astype(np.float32), res / np.load(W / "ao.npy").shape[0], order=1)[valid]
hr = np.load(W / "highrelief.npz"); tree = cKDTree(hr["co"])
Pv = P[valid]; Nv = N[valid]
_, j = tree.query(Pv, k=6); rel = hr["relief"][j].mean(1)                       # high relief at each texel (m)
def pad(img):
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True); return img[tuple(idx)]
def save16(name, vals):
    m = np.zeros((res, res)); m[valid] = np.clip(vals, 0, 1)
    Image.fromarray((pad(m)[::-1] * 65535 + 0.5).astype(np.uint16)).save(OUT / f"{name}.png"); print(name, "mean", round(float(m[valid].mean()), 4))
def sst(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def fbm(Q, freq, octaves=4, seed=0):
    rng = np.random.default_rng(seed); acc = 0; amp = 1; tot = 0
    for o in range(octaves):
        g = rng.normal(size=(3, 3)); Qr = Q @ g * freq * (2 ** o)
        acc = acc + amp * np.sin(Qr[:, 0] + rng.random() * 6) * np.sin(Qr[:, 1] + rng.random() * 6) * np.sin(Qr[:, 2] + rng.random() * 6); tot += amp; amp *= 0.55
    return 0.5 + 0.5 * acc / tot
def tri(path, size_m, seed):
    T = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255; th, tw = T.shape[:2]; off = np.random.default_rng(seed).random(6) * size_m
    w = np.abs(Nv) ** 4; w /= w.sum(1, keepdims=True) + 1e-12   # texels with a null normal get no colour instead of NaN
    s = lambda u, v: T[(((v / size_m) % 1) * (th - 1)).astype(int), (((u / size_m) % 1) * (tw - 1)).astype(int)]
    c = s(Pv[:, 1] + off[0], Pv[:, 2] + off[1]) * w[:, :1] + s(Pv[:, 0] + off[2], Pv[:, 2] + off[3]) * w[:, 1:2] + s(Pv[:, 0] + off[4], Pv[:, 1] + off[5]) * w[:, 2:3]
    out = np.zeros((res, res, 3), np.float32); out[valid] = c; return (pad(out)[::-1] * 255).clip(0, 255).astype(np.uint8)
Image.fromarray(tri(A.iron_swatch, A.iron_tile, 1)).save(OUT / "T_iron.png")
Image.fromarray(tri(A.rust_swatch, A.rust_tile, 2)).save(OUT / "T_rust.png")
clus = fbm(Pv, 35.0, 4, 70)                                                       # 2-4 cm clusters where wear/rust gather
save16("M_edge", sst(0.00012, 0.00045, rel) * sst(0.3, 0.55, fbm(Pv, 350.0, 3, 41)))             # rims, rivets, raised ridges
save16("M_rim_rust", sst(0.00012, 0.0005, rel) * sst(0.5, 0.7, clus) * sst(0.35, 0.6, fbm(Pv, 160.0, 3, 51)))
save16("M_seam_rust", np.maximum(sst(0.8, 0.45, ao), sst(-0.0001, -0.0005, rel)) * sst(0.4, 0.62, fbm(Pv, 140.0, 4, 11)))
save16("M_rust_stain", sst(0.62, 0.78, clus) * sst(0.4, 0.65, fbm(Pv, 90.0, 4, 31)))           # clustered stains, not dots
save16("M_cav", sst(0.9, 0.5, ao))
save16("M_sheen", sst(0.0, 0.0004, rel) * sst(0.45, 0.65, fbm(Pv, 25.0, 3, 81)))                  # broad lit metal on raised areas
print("IRON_MASKS_DONE", res)
