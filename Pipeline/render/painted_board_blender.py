"""Inside Blender (headless, --factory-startup): review renders of a painted creature low from its exported UzPainter maps.
  blender -b --factory-startup --python Pipeline/render/painted_board_blender.py -- --low LOW.blend --maps DIR/maps
          --prefix saddled quadruped --review DIR/review
Each material of the <name>_Low object takes <prefix>_<Material>[_<UDIM>]_{BaseColor,Normal,ORM}.png from --maps (a
tiled image when the files carry UDIM numbers), and _Opacity as alpha when present (hair cards). Writes, under a
neutral key + fill light (Cycles, orthographic):
  board-<view>.png       the lit material (BaseColor, OpenGL normal, ORM roughness/metal, AO multiplied into colour)
  basecolor-<view>.png   the unlit BaseColor (emission), the colour read without light
  close-<part>.png       lit closes of the head, the legs and the tail
Views: side, three_quarter, front, back. Never saves the low."""
import argparse
import math
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


def load(maps, prefix, material, kind, colour=True):
    files = sorted(maps.glob(f'{prefix}_{material}_*{kind}.png'))
    if not files:
        return None
    tiled = [f for f in files if re.search(rf'_{material}_(\d{{4}})_{kind}\.png$', f.name)]
    if tiled:
        first = tiled[0]
        img = bpy.data.images.load(str(first))
        img.source = 'TILED'
        img.filepath = str(first).replace(re.search(r'_(\d{4})_', first.name).group(1), '<UDIM>', 1)
        for f in tiled[1:]:
            n = int(re.search(rf'_{material}_(\d{{4}})_', f.name).group(1))
            if not img.tiles.get(n):
                img.tiles.new(tile_number=n)
        img.reload()
    else:
        img = bpy.data.images.load(str(files[0]))
    img.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return img


def build(mat, maps, prefix, unlit, names=None):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = lambda img: (lambda t: (setattr(t, 'image', img), t)[1])(nt.nodes.new('ShaderNodeTexImage'))
    key = (names or {}).get(mat.name, mat.name)
    base = load(maps, prefix, key, 'BaseColor')
    if base is None:
        return False
    bc = tex(base)
    alpha_img = load(maps, prefix, key, 'Opacity', colour=False)
    if unlit:
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(bc.outputs['Color'], em.inputs['Color'])
        shader = em
        if alpha_img:
            mix = nt.nodes.new('ShaderNodeMixShader')
            tr = nt.nodes.new('ShaderNodeBsdfTransparent')
            nt.links.new(tex(alpha_img).outputs['Color'], mix.inputs['Fac'])
            nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
            shader = mix
        nt.links.new(shader.outputs[0], out.inputs['Surface'])
        return True
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    orm_img = load(maps, prefix, key, 'ORM', colour=False)
    colour = bc.outputs['Color']
    if orm_img:
        orm = tex(orm_img)
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(orm.outputs['Color'], sep.inputs[0])
        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
        mul.inputs['Factor'].default_value = 1.0
        nt.links.new(bc.outputs['Color'], mul.inputs['A']); nt.links.new(sep.outputs[0], mul.inputs['B'])
        colour = mul.outputs['Result']
        nt.links.new(sep.outputs[1], bsdf.inputs['Roughness']); nt.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
    nt.links.new(colour, bsdf.inputs['Base Color'])
    nrm_img = load(maps, prefix, key, 'Normal', colour=False)
    if nrm_img:
        nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex(nrm_img).outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    if alpha_img:
        nt.links.new(tex(alpha_img).outputs['Color'], bsdf.inputs['Alpha'])
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    return True


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--maps', required=True)
    p.add_argument('--prefix', required=True)
    p.add_argument('--review', required=True)
    p.add_argument('--rename', nargs='*', default=[], help='LOW=SET: a low material exported under its texture-set name (Hair=Mane)')
    a = p.parse_args(argv)
    names = dict(x.split('=', 1) for x in a.rename)
    maps, review = Path(a.maps).resolve(), Path(a.review).resolve()
    review.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()))
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o)
    v = np.array([(low.matrix_world @ x.co)[:] for x in low.data.vertices])
    lo, hi = v.min(0), v.max(0)
    centre, size = Vector(((lo + hi) / 2).tolist()), float(max(hi - lo))
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 48
    scene.render.resolution_x, scene.render.resolution_y = 1800, 1350
    scene.view_settings.view_transform = 'Standard'
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.5, 0.5, 0.52, 1)
    for name, energy, rot in (('Key', 3.5, (50, 0, 35)), ('Fill', 1.2, (60, 0, -140))):
        l = bpy.data.objects.new(name, bpy.data.lights.new(name, 'SUN'))
        l.data.energy = energy
        l.rotation_euler = tuple(math.radians(r) for r in rot)
        scene.collection.objects.link(l)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam); scene.camera = cam
    cam.data.type = 'ORTHO'; cam.data.clip_end = 100
    q = (math.sin(math.radians(45)), -math.cos(math.radians(45)), 0)
    views = {'side': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2), centre, size * 1.05),
             'three_quarter': (q, (math.pi / 2, 0, math.radians(45)), centre, size * 1.05),
             'front': ((0, -1, 0), (math.pi / 2, 0, 0), centre, size * 1.05),
             'back': ((0, 1, 0), (math.pi / 2, 0, math.pi), centre, size * 1.05)}
    closes = {'head': (q, (math.pi / 2, 0, math.radians(45)), Vector((0.0, float(lo[1]) + 0.2, float(hi[2]) - 0.25)), 0.75),
              'legs': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2), Vector((0.0, float(centre.y), 0.35)), 1.0),
              'tail': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2), Vector((0.0, float(hi[1]) - 0.2, 0.9)), 1.4)}

    def shoot(table, prefix):
        for view, (d, rot, target, scale) in table.items():
            cam.location = target + Vector(d) * 10
            cam.rotation_euler = rot
            cam.data.ortho_scale = scale
            scene.render.filepath = str(review / f'{prefix}-{view}.png')
            bpy.ops.render.render(write_still=True)
    mats = [m for m in low.data.materials if m]
    painted = [m.name for m in mats if build(m, maps, a.prefix, unlit=False, names=names)]
    shoot(views, 'board')
    shoot(closes, 'close')
    for m in mats:
        build(m, maps, a.prefix, unlit=True, names=names)
    shoot(views, 'basecolor')
    print('PAINTED_BOARD', painted)


main()
