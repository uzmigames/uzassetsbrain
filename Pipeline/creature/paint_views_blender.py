"""Inside Blender (headless): renders of the painted low under the common standard (ref_match).
  blender -b --factory-startup --python paint_views_blender.py -- --low LOW.blend --maps DIR --table VIEWS.json --out DIR [--size 1400] [--views NAME ...]
Writes <out>/board-<view>.png (lit PBR: BaseColor, ORM, Normal OpenGL, Emissive) and <out>/basecolor-<view>.png (unlit
BaseColor); a view whose name starts with `close` is only lit. Orthographic cameras.
VIEWS.json, the table of bake_views_blender.py: {name: [azimuth (0 front, 90 its left side), elevation, centre or null, width in
metres or null]}; without a centre the view frames the silhouette."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.override.md').exists())
sys.path.insert(0, str(ROOT / 'Pipeline/render'))
import blender_render_standard as standard  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True); p.add_argument('--maps', required=True); p.add_argument('--out', required=True); p.add_argument('--table', required=True)
    p.add_argument('--size', type=int, default=1400); p.add_argument('--views', nargs='*')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.low)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o, do_unlink=True)
    maps = Path(a.maps); views = json.loads(Path(a.table).read_text(encoding='utf-8'))
    unknown = set(a.views or ()) - set(views)
    if unknown:
        raise SystemExit(f'not in the table: {sorted(unknown)}; it has {sorted(views)}')
    img = lambda n, cs: (lambda i: (setattr(i.colorspace_settings, 'name', cs), i)[1])(bpy.data.images.load(str(next(maps.glob(f'*_{n}.png')))))
    mat = bpy.data.materials.new('Painted'); mat.use_nodes = True
    nt = mat.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def tex(n, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(n, cs); return t
    base = tex('BaseColor', 'sRGB'); orm = tex('ORM', 'Non-Color'); nrm = tex('Normal', 'Non-Color'); emi = tex('Emissive', 'sRGB')
    nt.links.new(base.outputs['Color'], bsdf.inputs['Base Color'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(orm.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness']); nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(nrm.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    nt.links.new(emi.outputs['Color'], bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 1.0
    unlit = bpy.data.materials.new('Unlit'); unlit.use_nodes = True
    ut = unlit.node_tree; ut.nodes.clear()
    ub = ut.nodes.new('ShaderNodeTexImage'); ub.image = base.image
    ue = ut.nodes.new('ShaderNodeEmission'); uo = ut.nodes.new('ShaderNodeOutputMaterial')
    ut.links.new(ub.outputs['Color'], ue.inputs['Color']); ut.links.new(ue.outputs['Emission'], uo.inputs['Surface'])
    low.data.materials.clear(); low.data.materials.append(mat)

    scene = bpy.context.scene
    standard.apply(str(ROOT / 'Pipeline/render/Render-Comparison-Standard.json'), scene, preset='ref_match')
    print('DEVICE', standard.use_gpu(scene))
    scene.render.resolution_x, scene.render.resolution_y = a.size, round(a.size * .72)
    cd = bpy.data.cameras.new('Cam'); cd.type, cd.clip_end = 'ORTHO', 100
    cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
    v = np.array([low.matrix_world @ x.co for x in low.data.vertices]); lo, hi = v.min(0), v.max(0); c = (lo + hi) / 2
    for name, (az, el, centre, scale) in views.items():
        if a.views and name not in a.views:
            continue
        az, el = math.radians(az), math.radians(el); d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))); rot = d.to_track_quat('Z', 'Y').to_euler()
        if centre is None:                                                                 # frame the projected silhouette
            m3 = np.array(rot.to_matrix()); q = (v - c) @ m3; a0, a1 = q.min(0), q.max(0)
            centre = c + m3 @ ((a0 + a1) / 2 * [1, 1, 0]); scale = scale or max(a1[0] - a0[0], (a1[1] - a0[1]) / .72) * 1.05
        cam.location = Vector(centre) + d * 10; cam.rotation_euler = rot; cd.ortho_scale = scale
        for tag, m in (('board', mat), ('basecolor', unlit)):
            if name.startswith('close') and tag == 'basecolor':
                continue
            low.data.materials[0] = m
            scene.render.filepath = str(out / (f'{name}.png' if name.startswith('close') else f'{tag}-{name}.png'))
            bpy.ops.render.render(write_still=True); print('RENDER', name, tag)


if __name__ == '__main__':
    main()
