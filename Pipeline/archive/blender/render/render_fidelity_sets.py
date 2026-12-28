"""Low + baked normal (one normal map per texture set / material slot) versus high, render_fidelity_pairs.py method.

blender -b WORK.blend --python Pipeline/render/render_fidelity_sets.py -- --cams CAMS.json --only a,b --normals SLOT=PNG,... --out DIR --tag T
    [--hv HIGH.npy] [--high 00-Corpo-High] [--low 00-Corpo-Low] [--samples 64] [--json OUT.json] [--modes H,LN,L] [--gpu]
Same as Pipeline/archive/blender/render/render_fidelity_pairs.py: blender_render_standard.apply(Render-Comparison-Standard.json),
neutral grey Principled (linear 0.18, roughness 0.5) on high / low+normal / low, MAE over the union of the two exact
Workbench silhouettes (flat, transparent film), MAE inside both, p95 and silhouette IoU. Differences from that tool:
per-material-slot normal maps (the body has three texture sets) and cameras given explicitly (ortho or perspective).
"""
import argparse, json, sys
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0, r"Pipeline\render")
import blender_render_standard as standard
import mathutils


class camlib:
    """camera from {"eye", "tgt", "ortho" | "lens", "res", optional "roll", "clip_start", "clip_end"}"""
    @staticmethod
    def place(sc, cam, v):
        cd = cam.data; cam.location = v["eye"]
        fwd = mathutils.Vector(v["tgt"]) - mathutils.Vector(v["eye"])
        cam.rotation_euler = fwd.to_track_quat('-Z', 'Y').to_euler()
        if "roll" in v: cam.rotation_euler.rotate_axis('Z', v["roll"] * 3.14159265 / 180)
        if "ortho" in v: cd.type = 'ORTHO'; cd.ortho_scale = v["ortho"]
        else: cd.type = 'PERSP'; cd.lens = v["lens"]
        cd.clip_start, cd.clip_end = v.get("clip_start", 0.005), v.get("clip_end", 30)
        sc.render.resolution_x, sc.render.resolution_y = v["res"]; sc.render.resolution_percentage = 100

p = argparse.ArgumentParser()
p.add_argument('--cams', required=True); p.add_argument('--only'); p.add_argument('--normals', required=True)
p.add_argument('--out', required=True); p.add_argument('--tag', required=True); p.add_argument('--hv')
p.add_argument('--high', default='00-Corpo-High'); p.add_argument('--low', default='00-Corpo-Low')
p.add_argument('--samples', type=int, default=64); p.add_argument('--json'); p.add_argument('--modes', default='H,LN,L')
p.add_argument('--gpu', action='store_true')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
sc = bpy.context.scene
H, L = bpy.data.objects[a.high], bpy.data.objects[a.low]
if a.hv:
    co = np.load(a.hv).astype(np.float32); H.data.vertices.foreach_set('co', co.ravel()); H.data.update()
ev = standard.apply(r"Pipeline\render\Render-Comparison-Standard.json")
sc.cycles.samples = a.samples
device = standard.use_gpu(sc) if a.gpu else 'CPU'
uvname = L.data.uv_layers.active.name


def grey(name, img=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.18, 0.18, 0.18, 1); b.inputs['Roughness'].default_value = 0.5
    b.inputs['Metallic'].default_value = 0.0
    if img is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; t.interpolation = 'Linear'
        img.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.space = 'TANGENT'; nm.uv_map = uvname
        nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m


normals = {}
for kv in a.normals.split(','):
    k, v = kv.split('=', 1); normals[int(k)] = bpy.data.images.load(v, check_existing=True)
m_h, m_l = grey('FID high'), grey('FID low')
m_ln = {k: grey(f'FID ln {k}', img) for k, img in normals.items()}
saved = {o.name: [s.material for s in o.material_slots] for o in (H, L)}
for o in sc.objects:
    if o.type == 'MESH': o.hide_render = True
cd = bpy.data.cameras.new('fid'); cam = bpy.data.objects.new('fid', cd); sc.collection.objects.link(cam); sc.camera = cam


added_slot = False
if not H.material_slots:
    H.data.materials.append(None); added_slot = True


def set_mats(o, mode):
    for i, s in enumerate(o.material_slots):
        s.link = 'OBJECT'
        s.material = m_h if mode == 'H' else (m_l if mode == 'L' else m_ln[i])


def load_rgb(path):
    img = bpy.data.images.load(str(path)); img.colorspace_settings.name = 'Non-Color'
    w, h = img.size; px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
    bpy.data.images.remove(img); return np.clip(px * 255.0, 0, 255)


def silhouette(obj, path):
    st = (sc.render.engine, sc.display.shading.light, sc.display.shading.color_type, tuple(sc.display.shading.single_color),
          sc.display.shading.show_cavity, sc.render.film_transparent)
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'FLAT'; sc.display.shading.color_type = 'SINGLE'
    sc.display.shading.single_color = (1, 1, 1); sc.display.shading.show_cavity = False; sc.render.film_transparent = True
    obj.hide_render = False; sc.render.filepath = str(path); bpy.ops.render.render(write_still=True); obj.hide_render = True
    img = bpy.data.images.load(str(path)); w, h = img.size
    al = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, 3]; bpy.data.images.remove(img)
    (sc.render.engine, sc.display.shading.light, sc.display.shading.color_type, single, sc.display.shading.show_cavity,
     sc.render.film_transparent) = st
    sc.display.shading.single_color = single
    return al > 0.5


cams = json.load(open(a.cams)); names = a.only.split(',') if a.only else list(cams)
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
modes = a.modes.split(',')
res = {}
for n in names:
    camlib.place(sc, cam, cams[n])
    shots = {}
    for md in modes:
        obj = H if md == 'H' else L
        set_mats(obj, md); obj.hide_render = False
        sc.render.filepath = str(out / f'{a.tag}-{n}-{md}.png'); bpy.ops.render.render(write_still=True)
        obj.hide_render = True
        shots[md] = load_rgb(sc.render.filepath)
    if 'H' in shots and 'LN' in shots:
        mh = silhouette(H, out / f'{a.tag}-{n}-maskH.png'); ml = silhouette(L, out / f'{a.tag}-{n}-maskL.png')
        u = mh | ml; dif = np.abs(shots['H'] - shots['LN']).mean(2)
        res[n] = {'mae_255': round(float(dif[u].mean()), 2), 'p95_255': round(float(np.percentile(dif[u], 95)), 1),
                  'mae_inside_both_255': round(float(dif[mh & ml].mean()), 2), 'silhouette_iou': round(float((mh & ml).sum() / max(u.sum(), 1)), 4),
                  'silhouette_high_only_px': int((mh & ~ml).sum()), 'silhouette_low_only_px': int((ml & ~mh).sum()), 'camera': cams[n]}
for o in (H, L):
    for s, m in zip(o.material_slots, saved[o.name]):
        s.material = m; s.link = 'DATA'
    for s in o.material_slots: s.link = 'DATA'
if added_slot:
    H.data.materials.pop()
summ = {'preset': ev.get('preset_label'), 'samples': a.samples, 'device': device, 'material': 'Principled grey linear 0.18, roughness 0.5',
        'normals': {k: v for k, v in (kv.split('=', 1) for kv in a.normals.split(','))}, 'per_view': res}
if a.json: json.dump(summ, open(a.json, 'w'), indent=1)
print('RESULT fid', json.dumps({k: (v['mae_255'], v['mae_inside_both_255'], v['silhouette_iou']) for k, v in res.items()}))
