"""Inside Blender (headless, --factory-startup): bake normal and AO from a part high onto every texture set of its low.

blender -b --factory-startup --python Pipeline/painting/part_bake_sets_blender.py -- --low DIR/low.blend
        --spec SPEC.json --out DIR [--resolution 4096] [--cage-extrusion 0.003] [--ray-distance 0.006]
        [--margin 16] [--ao-samples 64] [--maps normal ao]

The low (part_low_uv_blender.py output: object <part>_Low, one material per texture set, each in its own 0-1 UV square)
and the high (named by the colour-ID spec, opened read-only) meet in a working copy in world metres. Cycles bakes
selected-to-active into one image per material and map, so every set receives only its own faces:
DIR/maps/<material>_Normal.png (16-bit, tangent space, OpenGL Y+, non-colour) and DIR/maps/<material>_AO.png (16-bit).
AO misses are counted per set: texels inside the set's UV islands that stayed at the background value. Review renders
of the low with its normal maps beside the high (DIR/bake-<view>.png) close the stage evidence. Writes
DIR/bake-report.json; never saves the input files.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/render'))
import gpu_turn  # noqa: E402


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--spec', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--cage-extrusion', type=float, default=0.003)
    p.add_argument('--ray-distance', type=float, default=0.006)
    p.add_argument('--margin', type=int, default=16)
    p.add_argument('--ao-samples', type=int, default=64)
    p.add_argument('--ao-distance', type=float, default=0.25, help='occlusion distance in metres')
    p.add_argument('--device', choices=['auto', 'cpu'], default='auto')
    p.add_argument('--maps', nargs='+', default=['normal', 'ao'], choices=['normal', 'ao'])
    p.add_argument('--opacity', action='store_true',
                   help='also write <set>_Opacity.png: 1 where the normal bake ray hit the high, 0 where it missed '
                        '(a simple low over frayed hems and tears)')
    p.add_argument('--opacity-cage', type=float, default=0.0,
                   help='cage extrusion for the opacity pass (m); 0 = --cage-extrusion')
    p.add_argument('--opacity-ray', type=float, default=0.0,
                   help='ray distance for the opacity pass (m); 0 = --ray-distance. Longer than the normal ray, so deep '
                        'folds the low spans stay opaque while the gaps of a frayed hem still miss')
    p.add_argument('--batch', type=int, default=6,
                   help='texture sets baked per Cycles call: one call allocates all its targets at once')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def repo(path):
    return (ROOT / path).resolve()


def write_png16(path, rgb):
    """16-bit RGB PNG from a float array (rows bottom-up as Blender stores them)."""
    import struct
    import zlib
    data = (np.clip(np.flipud(rgb), 0.0, 1.0) * 65535.0 + 0.5).astype('>u2')
    h, w = data.shape[:2]
    raw = b''.join(b'\x00' + data[y].tobytes() for y in range(h))

    def chunk(tag, payload):
        return struct.pack('>I', len(payload)) + tag + payload + struct.pack('>I', zlib.crc32(tag + payload) & 0xffffffff)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def island_mask(me, mat_index, res):
    """Texels covered by the material's UV triangles (centre sampling)."""
    mask = np.zeros((res, res), bool)
    uv = me.uv_layers.active.data
    me.calc_loop_triangles()
    for tri in me.loop_triangles:
        if tri.material_index != mat_index:
            continue
        p = np.array([uv[li].uv[:] for li in tri.loops]) * res
        x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, res - 1), min(y1, res - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = p
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        inside = (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
        mask[y0:y1 + 1, x0:x1 + 1] |= inside
    return mask


def main():
    a = arguments()
    t0 = time.time()
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    out = Path(a.out).resolve(); (out / 'maps').mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()), load_ui=False)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    with bpy.data.libraries.load(str(repo(spec['high'])), link=False) as (src, dst):
        dst.objects = [spec.get('object', 'Mesh_0')]
    high = dst.objects[0]
    bpy.context.scene.collection.objects.link(high)
    bpy.context.view_layer.update()          # a freshly appended object's matrix_world is stale until the update
    high.data = high.data.copy()
    high.data.transform(high.matrix_world)
    high.matrix_world = Matrix.Identity(4)
    high.data.materials.clear()
    hco = np.array([v.co[:] for v in high.data.vertices]); lco = np.array([v.co[:] for v in low.data.vertices])
    gap = float(np.abs(np.concatenate([hco.min(0) - lco.min(0), hco.max(0) - lco.max(0)])).max())
    diagonal = float(np.linalg.norm(hco.max(0) - hco.min(0)))
    if gap > max(0.01, 0.15 * diagonal):          # a frame or scale mix-up, not a decimated tatter
        raise ValueError(f'high and low bounds differ by {gap:.4f} m: they do not share the world frame')
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    gpu_turn.queue()
    try:
        if a.device == 'cpu':
            raise KeyError('cpu requested')
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == kind
                    scene.cycles.device = 'GPU'
                    break
            except TypeError:
                continue
    except KeyError:
        pass
    scene.cycles.samples = 1
    bake = scene.render.bake
    bake.use_selected_to_active = True
    bake.cage_extrusion = a.cage_extrusion
    bake.max_ray_distance = a.ray_distance
    bake.margin = a.margin
    bake.margin_type = 'EXTEND'
    materials = [m for m in low.data.materials]
    report = {'schema': 'part-bake-sets-v1', 'low': str(Path(a.low).resolve()), 'resolution': a.resolution,
              'cage_extrusion_m': a.cage_extrusion, 'ray_distance_m': a.ray_distance, 'margin_px': a.margin,
              'sets': {}}
    masks = {}
    for i, mat in enumerate(materials):
        if not any(p.material_index == i for p in low.data.polygons):
            continue
        masks[mat.name] = island_mask(low.data, i, a.resolution)
    for kind in a.maps:
        names = [m.name for m in materials if m.name in masks]
        for first_set in range(0, len(names), a.batch):
            batch = set(names[first_set:first_set + a.batch])
            images, dummies = {}, []
            for i, mat in enumerate(materials):
                if mat.name not in masks:
                    continue
                if mat.name not in batch:
                    # outside this batch: an 8 x 8 target, so the call allocates only the batch's images
                    mat.use_nodes = True
                    dimg = bpy.data.images.new(f'{mat.name}_skip', 8, 8, alpha=True, float_buffer=True)
                    dnode = mat.node_tree.nodes.new('ShaderNodeTexImage'); dnode.image = dimg
                    for n in mat.node_tree.nodes:
                        n.select = False
                    dnode.select = True
                    mat.node_tree.nodes.active = dnode
                    dummies.append((mat, dnode, dimg))
                    continue
                mat.use_nodes = True
                nt = mat.node_tree
                img = bpy.data.images.new(f'{mat.name}_{kind}', a.resolution, a.resolution, alpha=True, float_buffer=True)
                img.colorspace_settings.name = 'Non-Color'
                img.pixels.foreach_set(np.zeros(a.resolution * a.resolution * 4, np.float32))
                node = nt.nodes.new('ShaderNodeTexImage'); node.image = img
                for n in nt.nodes:
                    n.select = False
                node.select = True
                nt.nodes.active = node
                images[mat.name] = (img, node)
            for o in bpy.context.view_layer.objects:
                o.select_set(o in (low, high))
            bpy.context.view_layer.objects.active = low
            t = time.time()
            if kind == 'normal':
                gpu_turn.bake(type='NORMAL', normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y',
                                    normal_b='POS_Z', use_selected_to_active=True, use_clear=True,
                                    cage_extrusion=a.cage_extrusion, max_ray_distance=a.ray_distance, margin=a.margin)
            else:
                scene.cycles.samples = a.ao_samples
                scene.world = scene.world or bpy.data.worlds.new('World')
                scene.world.light_settings.distance = a.ao_distance
                # the low lies on the high's surface: hide it from every secondary ray, or the AO rays starting on the
                # high hit the low and every texel reads as fully occluded
                for flag in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow',
                             'visible_volume_scatter'):
                    setattr(low, flag, False)
                gpu_turn.bake(type='AO', use_selected_to_active=True, use_clear=True,
                                    cage_extrusion=a.cage_extrusion, max_ray_distance=a.ray_distance, margin=a.margin)
                scene.cycles.samples = 1
            seconds = round(time.time() - t, 1)
            if kind == 'ao':
                # AO = 0 on used surface is a ray miss, not occlusion: rebake with a cage and ray three times larger and
                # fill only the texels the first pass missed
                first = {}
                for name, (img, node) in images.items():
                    px0 = np.empty(a.resolution * a.resolution * 4, np.float32); img.pixels.foreach_get(px0)
                    first[name] = px0.reshape(a.resolution, a.resolution, 4).copy()
                for factor in (3, 6):
                    if not any(((first[n][..., 3] <= 0) & masks[n]).any() for n in first):
                        break
                    scene.cycles.samples = a.ao_samples
                    gpu_turn.bake(type='AO', use_selected_to_active=True, use_clear=True,
                                        cage_extrusion=a.cage_extrusion * factor, max_ray_distance=a.ray_distance * factor,
                                        margin=a.margin)
                    scene.cycles.samples = 1
                    for name, (img, node) in images.items():
                        px1 = np.empty(a.resolution * a.resolution * 4, np.float32); img.pixels.foreach_get(px1)
                        px1 = px1.reshape(a.resolution, a.resolution, 4)
                        miss = (first[name][..., 3] <= 0) & masks[name]
                        first[name][miss] = px1[miss]
                        entry = report['sets'].setdefault(name, {'island_texels': int(masks[name].sum())})
                        entry[f'ao_refilled_x{factor}'] = int((miss & (px1[..., 3] > 0)).sum())
                for name, (img, node) in images.items():
                    miss = (first[name][..., 3] <= 0) & masks[name]
                    if miss.any():
                        # no ray reaches these texels even at six times the distance (a hidden cut edge): take the nearest
                        # baked texel of the same set, and record them apart from the ray hits
                        hit = (first[name][..., 3] > 0) & masks[name]
                        src = first[name]
                        filled = src.copy()
                        todo = miss.copy()
                        for _ in range(512):
                            if not todo.any():
                                break
                            grow = np.zeros_like(todo)
                            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                                shifted_hit = np.roll(np.roll(hit, dy, 0), dx, 1)
                                take = todo & shifted_hit & ~grow
                                filled[take] = np.roll(np.roll(filled, dy, 0), dx, 1)[take]
                                grow |= take
                            hit |= grow
                            todo &= ~grow
                        filled[..., 3][miss & ~todo] = 1.0
                        first[name] = filled
                        entry = report['sets'].setdefault(name, {'island_texels': int(masks[name].sum())})
                        entry['ao_filled_from_neighbours'] = int((miss & ~todo).sum())
                    img.pixels.foreach_set(first[name].ravel())
            for name, (img, node) in images.items():
                suffix = 'Normal' if kind == 'normal' else 'AO'
                path = out / 'maps' / f'{name}_{suffix}.png'
                px = np.empty(a.resolution * a.resolution * 4, np.float32); img.pixels.foreach_get(px)
                px = px.reshape(a.resolution, a.resolution, 4)
                write_png16(path, px[..., :3])
                inside = masks[name]
                miss = int(((px[..., 3] <= 0) & inside).sum())      # the bake writes alpha only where a ray hit the high
                entry = report['sets'].setdefault(name, {'island_texels': int(inside.sum())})
                entry[f'{kind}_map'] = str(path)
                entry[f'{kind}_misses'] = miss
                entry[f'{kind}_seconds'] = seconds
                entry[f'{kind}_range'] = [round(float(px[..., 0][inside].min()), 4), round(float(px[..., 0][inside].max()), 4)] if inside.any() else None
                mat = bpy.data.materials[name]
                mat.node_tree.nodes.remove(node)
                bpy.data.images.remove(img)
            for mat, dnode, dimg in dummies:
                mat.node_tree.nodes.remove(dnode)
                bpy.data.images.remove(dimg)
        if kind == 'normal':
            report['normal_maps'] = {n: str(out / 'maps' / f'{n}_Normal.png') for n in names}
    if a.opacity:
        # opacity: the high emits white and the low bakes it with no margin, so a texel whose ray finds no cloth (the
        # gaps of a frayed hem or a tear the simple low covers) stays black; the bake fills missed texels from their
        # neighbours only through the margin, which is off here. Opaque texels then grow 16 px past the islands.
        emit = bpy.data.materials.new('HighEmit'); emit.use_nodes = True
        ent = emit.node_tree
        for n in list(ent.nodes):
            if n.type != 'OUTPUT_MATERIAL':
                ent.nodes.remove(n)
        en = ent.nodes.new('ShaderNodeEmission'); en.inputs['Color'].default_value = (1, 1, 1, 1)
        ent.links.new(en.outputs['Emission'], next(n for n in ent.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
        high.data.materials.append(emit)
        for name in [m.name for m in materials if m.name in masks]:
            images = {}
            for mat in materials:
                if mat.name not in masks:
                    continue
                size = a.resolution if mat.name == name else 8
                img = bpy.data.images.new(f'{mat.name}_op', size, size, alpha=True, float_buffer=True)
                img.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
                node = mat.node_tree.nodes.new('ShaderNodeTexImage'); node.image = img
                for n in mat.node_tree.nodes:
                    n.select = False
                node.select = True; mat.node_tree.nodes.active = node
                images[mat.name] = (img, node)
            for o in bpy.context.view_layer.objects:
                o.select_set(o in (low, high))
            bpy.context.view_layer.objects.active = low
            gpu_turn.bake(type='EMIT', use_selected_to_active=True, use_clear=True,
                                cage_extrusion=a.opacity_cage or a.cage_extrusion,
                                max_ray_distance=a.opacity_ray or a.ray_distance, margin=0)
            img = images[name][0]
            px = np.empty(a.resolution * a.resolution * 4, np.float32); img.pixels.foreach_get(px)
            op = (px.reshape(a.resolution, a.resolution, 4)[..., 0] > 0.5)
            inside = masks[name]
            op &= inside
            grown = op.copy()
            for _ in range(16):
                g = grown.copy()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    g |= np.roll(np.roll(grown, dy, 0), dx, 1)
                grown = np.where(inside, op, g)
            write_png16(out / 'maps' / f'{name}_Opacity.png', np.repeat(grown[..., None].astype(np.float64), 3, axis=2))
            entry = report['sets'].setdefault(name, {'island_texels': int(inside.sum())})
            entry['opacity_map'] = str(out / 'maps' / f'{name}_Opacity.png')
            entry['transparent_share'] = round(float((inside & ~op).sum() / max(1, inside.sum())), 4)
            for mname, (im, node) in images.items():
                bpy.data.materials[mname].node_tree.nodes.remove(node); bpy.data.images.remove(im)
        high.data.materials.clear()
    # review renders: the low with its normal maps, clay, beside the high
    for i, mat in enumerate(materials):
        if mat.name not in masks or 'normal' not in a.maps:
            continue
        nt = mat.node_tree
        for n in list(nt.nodes):
            if n.type not in ('OUTPUT_MATERIAL', 'BSDF_PRINCIPLED'):
                nt.nodes.remove(n)
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1)
        bsdf.inputs['Roughness'].default_value = 0.6
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(out / 'maps' / f'{mat.name}_Normal.png'))
        tex.image.colorspace_settings.name = 'Non-Color'
        nmap = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(tex.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
        if a.opacity:
            otex = nt.nodes.new('ShaderNodeTexImage')
            otex.image = bpy.data.images.load(str(out / 'maps' / f'{mat.name}_Opacity.png'))
            otex.image.colorspace_settings.name = 'Non-Color'
            nt.links.new(otex.outputs['Color'], bsdf.inputs['Alpha'])
            mat.surface_render_method = 'DITHERED'
            mat.use_backface_culling = False
    clay = bpy.data.materials.new('HighClay'); clay.use_nodes = True
    bsdf = next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1); bsdf.inputs['Roughness'].default_value = 0.6
    high.data.materials.append(clay)
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0.25, 0.25, 0.25)
    sun = bpy.data.objects.new('Key', bpy.data.lights.new('Key', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
    scene.collection.objects.link(sun)
    fill = bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'SUN'))
    fill.data.energy = 1.5
    fill.rotation_euler = (math.radians(60), math.radians(-10), math.radians(215))
    scene.collection.objects.link(fill)
    scene.render.resolution_x, scene.render.resolution_y = 1000, 1000
    cam = bpy.data.objects.new('BakeCam', bpy.data.cameras.new('BakeCam'))
    scene.collection.objects.link(cam); scene.camera = cam
    cam.data.type = 'ORTHO'
    co = np.array([v.co[:] for v in low.data.vertices])
    centre = Vector(((co.min(0) + co.max(0)) / 2).tolist())
    cam.data.ortho_scale = float((co.max(0) - co.min(0)).max()) * 1.15
    shift = float((co.max(0) - co.min(0)).max()) * 1.3
    for o in (low, high):
        o.hide_render = False
    for vname, d in (('front', (0, -1, 0)), ('back', (0, 1, 0)), ('left', (1, 0, 0)), ('right', (-1, 0, 0))):
        dv = Vector(d); f = -dv
        right = f.cross(Vector((0, 0, 1))).normalized(); up = right.cross(f).normalized()
        for which, obj, other in (('low', low, high), ('high', high, low)):
            obj.hide_render = False; other.hide_render = True
            cam.matrix_world = Matrix.Translation(centre + dv * 2) @ Matrix((right, up, -f)).transposed().to_4x4()
            scene.render.filepath = str(out / f'bake-{vname}-{which}.png')
            bpy.ops.render.render(write_still=True)
    report['seconds_total'] = round(time.time() - t0, 1)
    (out / 'bake-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('BAKE', json.dumps({n: {k: v for k, v in e.items() if not k.endswith('_map')} for n, e in report['sets'].items()}), flush=True)


main()
