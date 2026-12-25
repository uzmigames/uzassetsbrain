"""Inside Blender (headless, --factory-startup): the strand atlas of the hair cards, rendered from real strands.
  blender -b --factory-startup --python Pipeline/generation/hair_atlas_blender.py -- --out DIR/hair
          [--columns 8] [--strands 160] [--resolution 4096] [--seed 3]
The atlas matches the card UVs of Pipeline/generation/quadruped_hair.py: `columns` vertical strips, each a different
clump of strands from staggered roots near v = 1 (top; the opacity fades in over the top 8 %, so a card never shows a
straight start) to the tip (v = 0, bottom), thinning toward the tip, inside u in
[(c + 0.08) / columns, (c + 0.92) / columns]. Strands are poly curves with a round bevel, each with its own charcoal tone,
rendered top-down orthographic with a transparent film (Cycles emission, 32 samples). Writes DIR/Hair_BaseColor.png
(RGB), DIR/Hair_Opacity.png (alpha as grey) and DIR/Hair_RootTip.png (v gradient inside the strands), the inputs of the
Hair texture set in the paint stage, and DIR/atlas-report.json."""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--columns', type=int, default=8)
    p.add_argument('--strands', type=int, default=160)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--seed', type=int, default=3)
    a = p.parse_args(argv)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = np.random.default_rng(a.seed)
    scene = bpy.context.scene
    for c in range(a.columns):
        u0, u1 = (c + 0.08) / a.columns, (c + 0.92) / a.columns
        centre, half = (u0 + u1) / 2, (u1 - u0) / 2
        data = bpy.data.curves.new(f'Clump{c}', 'CURVE')
        data.dimensions = '3D'
        data.bevel_depth = 0.00045
        data.bevel_resolution = 1
        mats = []
        for k in range(4):                                             # four tones per clump: charcoal to dark grey-brown
            m = bpy.data.materials.new(f'Tone{c}_{k}')
            tone = rng.uniform(0.015, 0.06) * np.array([1.0, rng.uniform(0.92, 1.0), rng.uniform(0.85, 0.97)])
            m.use_nodes = True
            nt = m.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*tone, 1)
            o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], o.inputs[0])
            data.materials.append(m)
            mats.append(m)
        for _ in range(a.strands):
            x0 = centre + rng.uniform(-1, 1) * half * 0.95
            tip = rng.uniform(0.0, 0.25)                               # some strands stop before the tip of the card
            start = 0.995 - rng.uniform(0.0, 0.14)                     # staggered roots: no straight card start
            ys = np.linspace(start, tip, 24)
            t = (0.995 - ys) / 0.995
            drift = rng.normal(0, 0.15) * half * t ** 1.5 + 0.004 * np.sin(ys * rng.uniform(20, 45) + rng.uniform(0, 6))
            xs = centre + (x0 - centre) * (1 - 0.55 * t) + drift        # the clump narrows toward the tip
            spline = data.splines.new('POLY')
            spline.points.add(len(ys) - 1)
            for point, x, y, w in zip(spline.points, xs, ys, 1 - 0.7 * t):
                point.co = (x, y, 0, 1)
                point.radius = w
            spline.material_index = int(rng.integers(4))
        ob = bpy.data.objects.new(f'Clump{c}', data)
        scene.collection.objects.link(ob)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 1.0
    cam.location = (0.5, 0.5, 5)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = a.resolution
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    raw = out / 'atlas-rgba.png'
    scene.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(raw))
    px = np.array(img.pixels[:], dtype=np.float32).reshape(a.resolution, a.resolution, 4)  # bottom row first
    v = np.linspace(0, 1, a.resolution)[:, None] * np.ones((1, a.resolution))      # bottom 0 (tip) to top 1 (root)
    alpha = px[..., 3] * np.clip((1.0 - v) / 0.08, 0.0, 1.0) ** 0.7     # the root fades in over the top 8 % of the card
    rgb = np.where(alpha[..., None] > 0.02, px[..., :3], 0.03)            # PNG keeps straight alpha
    for name, channels in (('Hair_BaseColor', np.dstack([rgb, np.ones_like(alpha)])),
                           ('Hair_Opacity', np.dstack([alpha, alpha, alpha, np.ones_like(alpha)])),
                           ('Hair_RootTip', np.dstack([v * alpha, v * alpha, v * alpha, np.ones_like(alpha)]))):
        im = bpy.data.images.new(name, a.resolution, a.resolution, alpha=False)
        im.pixels.foreach_set(np.clip(channels, 0, 1).astype(np.float32).ravel())
        im.filepath_raw = str(out / f'{name}.png')
        im.file_format = 'PNG'
        im.save()
    raw.unlink()
    report = {'columns': a.columns, 'strands_per_column': a.strands, 'resolution': a.resolution, 'seed': a.seed,
              'coverage': round(float((alpha > 0.5).mean()), 4),
              'maps': [str(out / f'{n}.png') for n in ('Hair_BaseColor', 'Hair_Opacity', 'Hair_RootTip')]}
    (out / 'atlas-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('HAIR_ATLAS', json.dumps({'coverage': report['coverage']}))


main()
