"""Inside Blender (headless): two views of the painted low in the light of a dark action game: a high, isometric-like camera and a lower one,
dark stone ground, warm key from above, cool rim, dark ambient; with --glow the light of a glowing core. Cycles on the graphics card, AgX.
  blender -b --factory-startup --python render_showcase.py -- --low LOW.blend --maps DIR --out DIR [--glow] [--samples 256]"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'Pipeline/render'))
import gpu_turn  # noqa: E402  (one Blender at a time on the graphics card)


def look(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True); p.add_argument('--maps', required=True); p.add_argument('--out', required=True)
    p.add_argument('--samples', type=int, default=256)
    p.add_argument('--glow', action='store_true', help='warm light from the middle of the body, for a creature with a glowing core')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.low, a.maps, a.out = (str(Path(f).resolve()) for f in (a.low, a.maps, a.out))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.low)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o, do_unlink=True)
    maps = Path(a.maps)
    mat = bpy.data.materials.new('Painted'); mat.use_nodes = True
    nt = mat.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def tex(n, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(next(maps.glob(f'*_{n}.png'))))
        t.image.colorspace_settings.name = cs; return t
    base, orm, nrm = tex('BaseColor', 'sRGB'), tex('ORM', 'Non-Color'), tex('Normal', 'Non-Color')
    nt.links.new(base.outputs['Color'], bsdf.inputs['Base Color'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(orm.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness']); nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(nrm.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    if any(maps.glob('*_Emissive.png')):
        nt.links.new(tex('Emissive', 'sRGB').outputs['Color'], bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 6.0
    low.data.materials.clear(); low.data.materials.append(mat)

    v = np.array([low.matrix_world @ x.co for x in low.data.vertices]); lo, hi = v.min(0), v.max(0); c = (lo + hi) / 2
    size = float(np.ptp(v, axis=0).max())
    gpu_turn.queue()
    scene = bpy.context.scene
    try:
        scene.render.engine = 'CYCLES'
    except TypeError:
        pass
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
            for d in prefs.devices: d.use = True
            scene.cycles.device = 'GPU'; break
        except Exception:
            continue
    scene.cycles.samples = a.samples; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new('Dark'); scene.world = world; world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.012, 0.014, 0.02, 1); bg.inputs['Strength'].default_value = 1.0

    # ground: dark wet stone with a procedural break-up
    bpy.ops.mesh.primitive_plane_add(size=size * 8, location=(c[0], c[1], lo[2]))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new('Ground'); gm.use_nodes = True; gt = gm.node_tree
    gb = next(n for n in gt.nodes if n.type == 'BSDF_PRINCIPLED')
    noise = gt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 1.6; noise.inputs['Detail'].default_value = 12
    ramp = gt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.018, 0.016, 0.016, 1); ramp.color_ramp.elements[1].color = (0.06, 0.052, 0.048, 1)
    gt.links.new(noise.outputs['Fac'], ramp.inputs['Fac']); gt.links.new(ramp.outputs['Color'], gb.inputs['Base Color'])
    rr = gt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.55; rr.inputs['To Max'].default_value = 0.8
    gt.links.new(noise.outputs['Fac'], rr.inputs['Value']); gt.links.new(rr.outputs['Result'], gb.inputs['Roughness'])
    bump = gt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.4
    gt.links.new(noise.outputs['Fac'], bump.inputs['Height']); gt.links.new(bump.outputs['Normal'], gb.inputs['Normal'])
    ground.data.materials.append(gm)

    def light(kind, name, loc, energy, colour, target=c, **kw):
        d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = colour
        for k, val in kw.items(): setattr(d, k, val)
        o = bpy.data.objects.new(name, d); scene.collection.objects.link(o); o.location = loc; look(o, target); return o
    light('SUN', 'Key', c + Vector((-0.6, -0.9, 2.2)) * size, 5.0, (1.0, 0.8, 0.6), angle=math.radians(6))
    light('SPOT', 'RimCool', c + Vector((0.9, 1.4, 0.9)) * size, 1100, (0.45, 0.6, 1.0), spot_size=math.radians(30), spot_blend=0.5, target=(c[0], c[1], hi[2] - 0.25 * (hi[2] - lo[2])))
    if a.glow:
        light('POINT', 'CoreGlow', (c[0], c[1] - 0.05 * size, lo[2] + 0.4 * (hi[2] - lo[2])), 120, (1.0, 0.36, 0.08), shadow_soft_size=0.25 * size)
    light('AREA', 'Fill', c + Vector((1.2, -1.0, 0.8)) * size, 70, (0.7, 0.6, 0.65), size=size)

    cd = bpy.data.cameras.new('Cam'); cd.lens = 50; cd.clip_end = size * 40
    cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
    aim = Vector((c[0], c[1], lo[2] + 0.5 * (hi[2] - lo[2])))
    shots = {'game-iso': (-0.75, -1.0, 1.25, 3.3), 'game-hero': (-1.0, -0.65, 0.5, 2.7)}
    for name, (x, y, z, dist) in shots.items():
        d = Vector((x, y, z)).normalized()
        cam.location = aim + d * size * dist; look(cam, aim)
        scene.render.filepath = str(out / f'{name}.png'); bpy.ops.render.render(write_still=True); print('RENDER', name)


if __name__ == '__main__':
    main()
