"""Material masks from part IDs of the low, and cabochon (domed stone) masks, written into the low's UV.

  blender -b piece.blend --python part_masks.py -- faceattr --low LOW --attribute bake_part --values 0 1 2
          --names M_part_tiras M_part_engaste M_part_gema --out-dir DIR [--resolution 2048 --margin 16]
      Emission bake of the low onto its own UV (no selected-to-active): one mask per integer value of a FACE
      attribute (part IDs set when the low was built). 16-bit PNG, row 0 = top, plus a .npy (row 0 = v 0).

  python part_masks.py cabochon --work W --stone-mask DIR/M_part_gema.npy --out-dir DIR [--rules R.json]
      Needs W/raster.npz from garment_material_masks.py fields at the same resolution. Fits the stone frame from
      its texels (centre = mean position, axis = mean normal), then writes
        M_gem_rim     radial distance from the axis, normalised to the stone outline (deeper colour at the edge)
        M_gem_center  inverse of the rim (milky centre)
        M_gem_cloud   3D fbm clouds/veins inside the stone (freq per metre), for the milky inclusions
        M_gem_lobe    one broad soft milky lobe (gaussian) offset inside the dome, in the stone plane: "lobe_offset"
                      [up, left] in units of the semi-axes, world up = +Z and viewer left = -X; "lobe_sigma" likewise
        M_gem_veins   thin vein lines: edges (F2-F1 < "vein_width_m") of 3D Voronoi cells of "vein_cell_m", kept only
                      where a 3D fbm ("vein_keep_freq", "vein_keep_range") is high, so a few lines cross the stone
        (opt-in, rule "vein_warp_m") M_gem_veins2: irregular veins - the 3D position is domain-warped by fbm
                      ("vein_warp_m", "vein_warp_freq") before the Voronoi, the width varies over "vein_width_range"
                      (fbm), lines are broken into fragments ("vein_frag_freq", "vein_frag_range") and carry a strength
                      0.45..1 ("vein_strong_range" on fbm) so most read faint and only a few full
        (opt-in, rule "mottle_lo_freq") M_gem_mottle_light / M_gem_mottle_dark (low-frequency 3D fbm above/below its
                      median), M_gem_mottle_mid (fbm at "mottle_mid_freq"), M_gem_edge (outer band of the stone,
                      "edge_range" on the normalised radius) for a rim tint
      With --setting-mask (and --edge-mask): M_set_high = height of the setting texels along the stone axis,
      smoothstepped over "set_high_range" (1 = highest rim); M_m_edge_high = edge mask x M_set_high.
      Rules: {"rim": [0.55, 0.95], "center": [0.0, 0.6], "cloud_freq": 160.0, "cloud_range": [0.5, 0.7], "seed": 51,
              "lobe_offset": [0.3, 0.25], "lobe_sigma": 0.45, "vein_cell_m": 0.007, "vein_width_m": 0.0004,
              "vein_keep_freq": 60.0, "vein_keep_range": [0.5, 0.62], "set_high_range": [0.55, 0.85]}
Values are masks for UzPainter fill layers; colours/roughness stay in the layer stack (see the piece report).
"""
import argparse
import json
import sys


def _bake_values(argv):
    import bpy
    import numpy as np
    p = argparse.ArgumentParser()
    p.add_argument("cmd"); p.add_argument("--low", required=True); p.add_argument("--attribute", required=True)
    p.add_argument("--values", type=int, nargs="+", required=True); p.add_argument("--names", nargs="+", required=True)
    p.add_argument("--out-dir", required=True); p.add_argument("--resolution", type=int, default=2048)
    p.add_argument("--margin", type=int, default=16)
    a = p.parse_args(argv)
    if len(a.values) != len(a.names):
        raise ValueError("--values and --names must have the same length")
    lo = bpy.data.objects[a.low]; sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    lo.hide_set(False); lo.hide_render = False; lo.select_set(True); bpy.context.view_layer.objects.active = lo
    out = {}
    for val, name in zip(a.values, a.names):
        m = bpy.data.materials.new("PartMask_" + name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = a.attribute; at.attribute_type = "GEOMETRY"
        cmp = nt.nodes.new("ShaderNodeMath"); cmp.operation = "COMPARE"; cmp.inputs[1].default_value = float(val); cmp.inputs[2].default_value = 0.5
        em = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(at.outputs["Fac"], cmp.inputs[0]); nt.links.new(cmp.outputs[0], em.inputs["Color"]); nt.links.new(em.outputs[0], o.inputs["Surface"])
        img = bpy.data.images.new("bake_" + name, a.resolution, a.resolution, float_buffer=True, is_data=True)
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.nodes.active = tn
        lo.data.materials.clear(); lo.data.materials.append(m)
        bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=a.margin, margin_type="EXTEND")
        px = np.array(img.pixels[:], np.float32).reshape(a.resolution, a.resolution, 4)[..., 0]   # row 0 = v 0
        np.save(f"{a.out_dir}/{name}.npy", px)
        img16 = bpy.data.images.new("png_" + name, a.resolution, a.resolution, float_buffer=True, is_data=True)
        img16.pixels.foreach_set(np.repeat(np.clip(px, 0, 1)[..., None], 4, axis=2).ravel().astype(np.float32))
        img16.filepath_raw = f"{a.out_dir}/{name}.png"; img16.file_format = "PNG"
        sc.render.image_settings.color_depth = "16"; img16.save_render(f"{a.out_dir}/{name}.png", scene=sc)
        out[name] = {"value": val, "fraction_gt_0.5": float((px > 0.5).mean())}
    print("PART_MASKS_DONE", json.dumps(out))


def _cabochon(a):
    import runpy
    from pathlib import Path
    import numpy as np
    from PIL import Image
    from scipy import ndimage as ndi
    G = runpy.run_path(str(Path(__file__).with_name("garment_material_masks.py")), run_name="lib")
    R = json.loads(Path(a.rules).read_text(encoding="utf-8")) if a.rules else {}
    rz = np.load(f"{a.work}/raster.npz"); valid = rz["tri_id"] >= 0
    stone = np.load(a.stone_mask) > 0.5
    if stone.shape != valid.shape:
        raise ValueError(f"stone mask {stone.shape} != raster {valid.shape}")
    sel = stone & valid
    P = rz["P"][sel].astype(np.float64); N = rz["N"][sel].astype(np.float64)
    c = P.mean(0); ax = N.mean(0); ax /= np.linalg.norm(ax)
    q = P - c; q -= np.outer(q @ ax, ax)
    # elliptical outline: principal axes of the in-plane positions, radius normalised per direction
    u, s, vt = np.linalg.svd(q, full_matrices=False); e1, e2 = vt[0], vt[1]
    x, y = q @ e1, q @ e2; ax1, ax2 = np.percentile(np.abs(x), 99.5), np.percentile(np.abs(y), 99.5)
    r = np.sqrt((x / ax1) ** 2 + (y / ax2) ** 2)
    sst = G["sstep"]
    rim = sst(*R.get("rim", [0.55, 0.95]), r)
    cen = 1 - sst(*R.get("center", [0.0, 0.6]), r)
    cl = sst(*R.get("cloud_range", [0.5, 0.7]), G["fbm"](P, float(R.get("cloud_freq", 160.0)), 4, int(R.get("seed", 51))))
    up = np.array([0.0, 0.0, 1.0]) - ax[2] * ax; up /= np.linalg.norm(up)
    left = np.array([-1.0, 0.0, 0.0]) - (-ax[0]) * ax; left /= np.linalg.norm(left)
    su, sl = np.percentile(np.abs(q @ up), 99.5), np.percentile(np.abs(q @ left), 99.5)
    ou, ol = R.get("lobe_offset", [0.3, 0.25]); sg = float(R.get("lobe_sigma", 0.45))
    du, dl = (q @ up) / su - ou, (q @ left) / sl - ol
    lobe = np.exp(-(du ** 2 + dl ** 2) / (2 * sg ** 2))
    cell = float(R.get("vein_cell_m", 0.007)); c0 = np.floor(P / cell).astype(np.int64)
    f1 = np.full(len(P), np.inf); f2 = np.full(len(P), np.inf)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cc = c0 + np.array([dx, dy, dz]); j = np.stack([G["hash3"](cc[:, 0], cc[:, 1], cc[:, 2], 600 + k) for k in range(3)], 1)
                d = np.linalg.norm(P - (cc + j) * cell, axis=1); f2 = np.where(d < f1, f1, np.minimum(f2, d)); f1 = np.minimum(f1, d)
    keep = sst(*R.get("vein_keep_range", [0.5, 0.62]), G["fbm"](P, float(R.get("vein_keep_freq", 60.0)), 3, int(R.get("seed", 51)) + 7))
    veins = (1 - sst(0, float(R.get("vein_width_m", 0.0004)), f2 - f1)) * keep * (1 - sst(0.85, 1.0, r))
    extra = []
    if "vein_warp_m" in R:
        sd = int(R.get("seed", 51))
        wp = np.stack([G["fbm"](P, float(R.get("vein_warp_freq", 150.0)), 3, sd + 30 + k) for k in range(3)], 1) - 0.5
        Pw = P + wp * 2 * float(R["vein_warp_m"])
        cell2 = float(R.get("vein_cell_m", 0.013)); c2 = np.floor(Pw / cell2).astype(np.int64)
        g1 = np.full(len(P), np.inf); g2 = np.full(len(P), np.inf)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cc = c2 + np.array([dx, dy, dz]); j = np.stack([G["hash3"](cc[:, 0], cc[:, 1], cc[:, 2], 600 + k) for k in range(3)], 1)
                    d = np.linalg.norm(Pw - (cc + j) * cell2, axis=1); g2 = np.where(d < g1, g1, np.minimum(g2, d)); g1 = np.minimum(g1, d)
        w0, w1 = R.get("vein_width_range", [0.00015, 0.0005])
        wv = w0 + (w1 - w0) * G["fbm"](P, float(R.get("vein_width_freq", 250.0)), 2, sd + 40)
        frag = sst(*R.get("vein_frag_range", [0.45, 0.6]), G["fbm"](P, float(R.get("vein_frag_freq", 400.0)), 3, sd + 41))
        strong = 0.45 + 0.55 * sst(*R.get("vein_strong_range", [0.6, 0.75]), G["fbm"](P, float(R.get("vein_strong_freq", 80.0)), 2, sd + 42))
        v2_ = (1 - sst(0, 1, (g2 - g1) / wv)) * keep * frag * strong * (1 - sst(0.85, 1.0, r))
        extra.append(("M_gem_veins2", v2_))
    if "mottle_lo_freq" in R:
        sd = int(R.get("seed", 51))
        f = G["fbm"](P, float(R["mottle_lo_freq"]), 3, sd + 50); med = np.median(f)
        mr = float(R.get("mottle_lo_span", 0.12))
        extra += [("M_gem_mottle_light", sst(med, med + mr, f)), ("M_gem_mottle_dark", sst(med, med - mr, f)),
                  ("M_gem_mottle_mid", sst(*R.get("mottle_mid_range", [0.45, 0.65]), G["fbm"](P, float(R.get("mottle_mid_freq", 500.0)), 3, sd + 51))),
                  ("M_gem_edge", sst(*R.get("edge_range", [0.78, 0.98]), r))]
    pad = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    written = {}
    if a.setting_mask:
        setm = np.load(a.setting_mask) > 0.5; ss = setm & valid
        h = (rz["P"][ss].astype(np.float64) - c) @ ax; hn = (h - h.min()) / (np.ptp(h) + 1e-12)
        hi = np.zeros(valid.shape, np.float32); hi[ss] = sst(*R.get("set_high_range", [0.55, 0.85]), hn); hi = hi[pad[0], pad[1]] * setm
        Image.fromarray((hi[::-1] * 65535 + 0.5).astype(np.uint16)).save(f"{a.out_dir}/M_set_high.png"); written["M_set_high"] = round(float(hi[ss].mean()), 4)
        if a.edge_mask:
            e = np.asarray(Image.open(a.edge_mask)).astype(np.float64)[::-1] / 65535
            eh = np.clip(e * hi, 0, 1)
            Image.fromarray((eh[::-1] * 65535 + 0.5).astype(np.uint16)).save(f"{a.out_dir}/M_m_edge_high.png"); written["M_m_edge_high"] = round(float(eh[ss].mean()), 4)
    for name, v in [("M_gem_rim", rim), ("M_gem_center", cen), ("M_gem_cloud", cl), ("M_gem_lobe", lobe), ("M_gem_veins", veins)] + extra:
        t = np.zeros(valid.shape, np.float32); t[sel] = np.clip(v, 0, 1); t = t[pad[0], pad[1]] * ndi.binary_dilation(stone, iterations=2)
        Image.fromarray((t[::-1] * 65535 + 0.5).astype(np.uint16)).save(f"{a.out_dir}/{name}.png"); written[name] = round(float(t[sel].mean()), 4)
    print("CABOCHON_MASKS_DONE", json.dumps({"centre": c.round(5).tolist(), "axis": ax.round(4).tolist(), "semi_axes_mm": [round(ax1 * 1000, 2), round(ax2 * 1000, 2)], **written}))


def main():
    if "bpy" in sys.modules:
        argv = sys.argv[sys.argv.index("--") + 1:]
        if argv and argv[0] == "faceattr":
            _bake_values(argv); return
        raise SystemExit("inside Blender only the faceattr command exists")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cabochon"); c.add_argument("--work", required=True); c.add_argument("--stone-mask", required=True)
    c.add_argument("--out-dir", required=True); c.add_argument("--rules")
    c.add_argument("--setting-mask", help="setting part mask .npy (row 0 = v 0): writes M_set_high")
    c.add_argument("--edge-mask", help="metal edge mask PNG (row 0 = top), with --setting-mask: writes M_m_edge_high")
    a = p.parse_args()
    _cabochon(a)


try:
    import bpy  # noqa: F401
except ImportError:
    pass
main()
