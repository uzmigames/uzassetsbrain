"""Inside Blender (headless): four cinematic stills of the painted low. Volumetric haze, cool rim and back light, warm key, depth of field;
with --glow the light of a glowing core.
  blender -b --factory-startup --python render_art.py -- --low LOW.blend --maps DIR --out DIR [--pose POSE.npy] [--detail DETAIL.json]
          [--glow] [--samples 256] [--only art-lowangle|art-head|art-silhouette|art-game]
The low is the object named *_Low, its head toward -Y; the maps are *_BaseColor, *_ORM, *_Normal and, when it has one, *_Emissive (png).
DETAIL.json, paths beside it or absolute, gives a close-up the relief that the game map is too small for (the game maps are not changed):
  {"id": "maps/X_ID.png", "swatches": "../Concept/Swatches",
   "regions": [{"rgb": [255, 0, 0], "swatch": "muscle", "tile_cm": 12, "relief": 0.6, "pores": 0.2}]}
Values that worked: flesh 0.55-0.6 with pores 0.2-0.25; chitin 0.8, bone 0.15, a burning core 0.4, all without pores."""
import argparse
import json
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


DETAIL = {}


def painted(low, maps):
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
    if DETAIL:
        # Close-up detail (render only): each region's swatch height, box-projected at its physical tile size, masked by the ID,
        # plus fine pores on the flesh; bumped over the baked normal.
        idt = nt.nodes.new('ShaderNodeTexImage'); idt.image = bpy.data.images.load(DETAIL['id']); idt.image.colorspace_settings.name = 'Non-Color'
        idt.interpolation = 'Closest'
        coord = nt.nodes.new('ShaderNodeTexCoord'); total = None
        for rgb, swatch, tile_cm, amp in DETAIL['regions']:
            d = nt.nodes.new('ShaderNodeVectorMath'); d.operation = 'DISTANCE'; d.inputs[1].default_value = [v / 255 for v in rgb]
            nt.links.new(idt.outputs['Color'], d.inputs[0])
            m = nt.nodes.new('ShaderNodeMapRange'); m.inputs['From Min'].default_value = 0.15; m.inputs['From Max'].default_value = 0.0
            nt.links.new(d.outputs['Value'], m.inputs['Value'])
            mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = [100.0 / tile_cm] * 3
            nt.links.new(coord.outputs['Object'], mp.inputs['Vector'])
            h = nt.nodes.new('ShaderNodeTexImage'); h.image = bpy.data.images.load(f"{DETAIL['swatches']}/{swatch}_height.png")
            h.image.colorspace_settings.name = 'Non-Color'; h.projection = 'BOX'; h.projection_blend = 0.3
            nt.links.new(mp.outputs['Vector'], h.inputs['Vector'])
            if amp[1] > 0:  # fine pores on flesh
                pn = nt.nodes.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 900; pn.inputs['Detail'].default_value = 4
                nt.links.new(coord.outputs['Object'], pn.inputs['Vector'])
                pm = nt.nodes.new('ShaderNodeMath'); pm.operation = 'MULTIPLY_ADD'; pm.inputs[1].default_value = amp[1] / amp[0]
                nt.links.new(pn.outputs['Fac'], pm.inputs[0]); nt.links.new(h.outputs['Color'], pm.inputs[2]); src = pm.outputs[0]
            else:
                src = h.outputs['Color']
            w = nt.nodes.new('ShaderNodeMath'); w.operation = 'MULTIPLY'; nt.links.new(src, w.inputs[0])
            k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = amp[0]
            nt.links.new(m.outputs['Result'], k.inputs[0]); nt.links.new(k.outputs[0], w.inputs[1])
            if total is None:
                total = w.outputs[0]
            else:
                s_ = nt.nodes.new('ShaderNodeMath'); s_.operation = 'ADD'; nt.links.new(total, s_.inputs[0]); nt.links.new(w.outputs[0], s_.inputs[1]); total = s_.outputs[0]
        bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.003; bump.inputs['Strength'].default_value = 1.0
        nt.links.new(total, bump.inputs['Height']); nt.links.new(nm.outputs['Normal'], bump.inputs['Normal'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    if any(maps.glob('*_Emissive.png')):
        nt.links.new(tex('Emissive', 'sRGB').outputs['Color'], bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 8.0
    low.data.materials.clear(); low.data.materials.append(mat)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True); p.add_argument('--maps', required=True); p.add_argument('--out', required=True)
    p.add_argument('--samples', type=int, default=256); p.add_argument('--only', default='')
    p.add_argument('--detail', default='', help='DETAIL.json: adds close-up relief per region from the swatches')
    p.add_argument('--glow', action='store_true', help='warm light from the middle of the body, for a creature with a glowing core')
    p.add_argument('--pose', default='', help='posed vertex positions (.npy, world metres) from pose_export.py, same vertex order')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.low, a.maps, a.out, a.pose, a.detail = (str(Path(f).resolve()) if f else '' for f in (a.low, a.maps, a.out, a.pose, a.detail))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.low)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o, do_unlink=True)
    if a.detail:
        spec, folder = json.loads(Path(a.detail).read_text(encoding='utf-8')), Path(a.detail).resolve().parent
        DETAIL.update(id=str(folder / spec['id']), swatches=str(folder / spec['swatches']), regions=[
            (r['rgb'], r['swatch'], r['tile_cm'], (r['relief'], r.get('pores', 0.0))) for r in spec['regions']])
    painted(low, Path(a.maps))
    v0 = np.array([low.matrix_world @ x.co for x in low.data.vertices])
    head_idx = np.where((v0[:, 1] < v0[:, 1].min() + 0.14 * np.ptp(v0[:, 1])) & (v0[:, 2] < v0[:, 2].min() + 0.6 * np.ptp(v0[:, 2])))[0]
    if a.pose:
        P = np.load(a.pose); assert len(P) == len(low.data.vertices), (len(P), len(low.data.vertices))
        rest = Path(a.pose).with_name('rest.npy')
        if rest.exists():
            W = np.array([low.matrix_world @ x.co for x in low.data.vertices])
            R = np.load(rest); off = (W - R).mean(0); dev = np.linalg.norm(W - R - off, axis=1)
            print('POSE_ORDER_CHECK offset_m', off.round(4).tolist(), 'max_mm', round(float(dev.max()) * 1000, 3))
            assert dev.max() < 0.01, 'vertex order differs from the skinned low'
            P = P + off  # the skinned low may sit at a translated origin; same vertex order
        inv = np.array(low.matrix_world.inverted())
        P = (np.c_[P, np.ones(len(P))] @ inv.T)[:, :3]
        low.data.vertices.foreach_set('co', P.astype(np.float32).ravel()); low.data.update()
    v = np.array([low.matrix_world @ x.co for x in low.data.vertices]); lo, hi = v.min(0), v.max(0); c = Vector((lo + hi) / 2)
    size, H = float(np.ptp(v, axis=0).max()), float(hi[2] - lo[2])
    hv = v[head_idx]; head = Vector((hv.min(0) + hv.max(0)) / 2)  # head picked on the rest pose, followed into the posed mesh
    core = Vector((c[0], c[1] - 0.05 * size, lo[2] + 0.45 * H))

    gpu_turn.queue()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
            for d in prefs.devices: d.use = True
            scene.cycles.device = 'GPU'; break
        except Exception:
            continue
    scene.cycles.samples = a.samples; scene.cycles.use_denoising = True
    scene.cycles.volume_step_rate = 1.0
    scene.render.image_settings.color_depth = '8'; scene.render.dither_intensity = 1.5; scene.cycles.max_bounces = 8
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except TypeError:
        pass
    world = bpy.data.worlds.new('Dark'); scene.world = world; world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.006, 0.008, 0.014, 1); bg.inputs['Strength'].default_value = 1.0

    # ground: dark wet stone
    bpy.ops.mesh.primitive_plane_add(size=size * 14, location=(c[0], c[1], lo[2]))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new('Ground'); gm.use_nodes = True; gt = gm.node_tree
    gb = next(n for n in gt.nodes if n.type == 'BSDF_PRINCIPLED')
    noise = gt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 2.2; noise.inputs['Detail'].default_value = 14
    vor = gt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 3.0
    mix = gt.nodes.new('ShaderNodeMath'); mix.operation = 'MULTIPLY'
    gt.links.new(noise.outputs['Fac'], mix.inputs[0]); gt.links.new(vor.outputs['Distance'], mix.inputs[1])
    ramp = gt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.012, 0.011, 0.011, 1); ramp.color_ramp.elements[1].color = (0.09, 0.08, 0.075, 1)
    gt.links.new(mix.outputs[0], ramp.inputs['Fac']); gt.links.new(ramp.outputs['Color'], gb.inputs['Base Color'])
    rr = gt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.12; rr.inputs['To Max'].default_value = 0.7
    gt.links.new(noise.outputs['Fac'], rr.inputs['Value']); gt.links.new(rr.outputs['Result'], gb.inputs['Roughness'])
    bump = gt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.5
    gt.links.new(mix.outputs[0], bump.inputs['Height']); gt.links.new(bump.outputs['Normal'], gb.inputs['Normal'])
    ground.data.materials.append(gm)

    # haze: a volume box around the scene
    bpy.ops.mesh.primitive_cube_add(size=1, location=(c[0], c[1], lo[2] + size * 1.5))
    fog = bpy.context.active_object; fog.scale = (size * 12, size * 12, size * 3)
    fm = bpy.data.materials.new('Haze'); fm.use_nodes = True; ft = fm.node_tree; ft.nodes.clear()
    vol = ft.nodes.new('ShaderNodeVolumePrincipled'); vol.inputs['Density'].default_value = 0.014
    vol.inputs['Color'].default_value = (0.75, 0.8, 0.9, 1); vol.inputs['Anisotropy'].default_value = 0.45
    fo = ft.nodes.new('ShaderNodeOutputMaterial'); ft.links.new(vol.outputs['Volume'], fo.inputs['Volume'])
    fog.data.materials.append(fm)

    def light(kind, name, loc, energy, colour, target, **kw):
        d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = colour
        for k, val in kw.items(): setattr(d, k, val)
        o = bpy.data.objects.new(name, d); scene.collection.objects.link(o); o.location = loc; look(o, target); return o
    if a.glow:
        light('POINT', 'CoreGlow', core, 260, (1.0, 0.33, 0.06), core, shadow_soft_size=0.3 * size)
        light('POINT', 'GroundEmber', Vector((core[0], core[1], lo[2] + 0.08 * H)), 60, (1.0, 0.25, 0.04), core, shadow_soft_size=0.4)

    cd = bpy.data.cameras.new('Cam'); cd.clip_end = size * 60; cd.dof.use_dof = True
    cam = bpy.data.objects.new('Cam', cd); scene.collection.objects.link(cam); scene.camera = cam
    shot_lights = []

    def shot(name, cam_dir, dist, aim, lens, fstop, focus, lights):
        if a.only and a.only != name:
            return
        for o in shot_lights:
            bpy.data.objects.remove(o, do_unlink=True)
        shot_lights.clear(); shot_lights.extend(light(*l[:6], **(l[6] if len(l) > 6 else {})) for l in lights)
        fog.hide_render = name == 'art-game'
        cam.location = aim + Vector(cam_dir).normalized() * size * dist; look(cam, aim)
        cd.lens = lens; cd.dof.aperture_fstop = fstop; cd.dof.focus_distance = (cam.location - focus).length
        scene.render.filepath = str(out / f'{name}.png'); bpy.ops.render.render(write_still=True); print('RENDER', name)

    top = Vector((c[0], c[1], hi[2]))
    # 1. low angle, looking up at the head; cold back light cuts the silhouette through the haze
    shot('art-lowangle', (0.70, -0.70, 0.04), 1.5, Vector((c[0], c[1] - 0.15 * size, lo[2] + 0.55 * H)), 24, 4.0, head,
         [('SPOT', 'Back', c + Vector((-0.9, 1.4, 1.4)) * size, 6000, (0.5, 0.65, 1.0), top, {'spot_size': math.radians(40), 'spot_blend': 0.5, 'shadow_soft_size': 0.3}),
          ('SPOT', 'Key', c + Vector((1.3, -0.3, 1.6)) * size, 2500, (1.0, 0.78, 0.55), head, {'spot_size': math.radians(35), 'spot_blend': 0.7, 'shadow_soft_size': 0.2})])
    # 2. the head, close, shallow focus on the teeth
    shot('art-head', (0.55, -0.83, 0.12), 0.95, head, 85, 2.8, head,
         [('SPOT', 'Rim', head + Vector((-0.6, 0.8, 0.9)) * size, 1800, (0.5, 0.65, 1.0), head, {'spot_size': math.radians(30), 'spot_blend': 0.6, 'shadow_soft_size': 0.1}),
          ('SPOT', 'Key', head + Vector((0.95, -0.3, 0.8)) * size, 900, (1.0, 0.75, 0.5), head, {'spot_size': math.radians(30), 'spot_blend': 0.8, 'shadow_soft_size': 0.15})])
    # 3. profile against a strong back light in the haze: silhouette and rim
    shot('art-silhouette', (0.94, -0.34, 0.12), 2.2, Vector((c[0], c[1], lo[2] + 0.5 * H)), 50, 5.6, c,
         [('SPOT', 'Backlight', c + Vector((-2.1, 0.8, 1.0)) * size, 14000, (0.45, 0.6, 1.0), c, {'spot_size': math.radians(35), 'spot_blend': 0.4, 'shadow_soft_size': 0.2}),
          ('SPOT', 'Top', c + Vector((0.2, 0, 2.2)) * size, 1500, (1.0, 0.8, 0.6), c, {'spot_size': math.radians(40), 'spot_blend': 0.8, 'shadow_soft_size': 0.3})])
    # 4. game view, high three-quarter camera, without the haze
    shot('art-game', (0.85, -0.5, 0.7), 2.7, Vector((c[0], c[1], lo[2] + 0.45 * H)), 50, 11, c,
         [('SUN', 'Key', c + Vector((0.7, -0.8, 2.2)) * size, 7.0, (1.0, 0.8, 0.6), c, {'angle': math.radians(5)}),
          ('SPOT', 'Rim', c + Vector((-1.0, 1.3, 1.0)) * size, 3500, (0.45, 0.6, 1.0), top, {'spot_size': math.radians(35), 'spot_blend': 0.5})])


if __name__ == '__main__':
    main()
