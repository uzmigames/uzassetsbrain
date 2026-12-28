"""The set of one picture as UzCatalog shows it: everything that stands in front of the camera, with its light already on it.

Runs inside headless Blender on a `Stage` that is ready to be photographed, in place of the render. What is slow in the picture is
done once here: Cycles measures the light that falls on every vertex (lamps, melt, bounces), and one look all round from where the
model stands gives the reflections. The viewer only adds what depends on where it looks from. Guide: Docs/Screenshots-Guide.md.

A `.uzset` file: b'UZSET002', the length of the header (uint32), the header (JSON), then the blocks it names, each from a multiple of 16.
"""
import json
import math
import os
import struct
import time
import zlib
from pathlib import Path

import bpy
import gpu_turn                  # stage.py puts Pipeline/render in sys.path
import numpy as np

VERTEX = np.dtype([('at', '<f4', 3), ('normal', '<i2', 4), ('uv', '<u2', 2), ('light', '<f2', 4), ('a', 'u1', 4), ('b', 'u1', 4)])
KINDS = ('model', 'prop', 'rock', 'crust', 'melt', 'standin', 'ember', 'ash')
LUT, LUT_LOW, LUT_SPAN = 48, -10., 16.             # the colour cube: its edge, and the light it covers, in stops
PROBE = ((1024, 512, 0.), (512, 256, .12), (256, 128, .28), (128, 64, .45), (64, 32, .62), (32, 16, .8), (16, 8, 1.))   # width, height, roughness


# ---- small tools

def settle(aside, path):
    """Give a file that several pictures share its name, unless another export has just made the same one and is reading it."""
    try:
        os.replace(aside, path)
    except PermissionError:
        if not path.is_file():
            raise
        aside.unlink()


def png(path, pixels):
    """8 bits a channel, 3 or 4 of them, top row first. Written aside and moved, because two pictures may be exported at once."""
    h, w, c = pixels.shape
    rows = np.concatenate([np.zeros((h, 1), 'u1'), pixels.astype('u1').reshape(h, -1)], 1).tobytes()
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))   # noqa: E731
    aside = path.with_name(f'{path.name}.{os.getpid()}')
    path.parent.mkdir(parents=True, exist_ok=True)
    aside.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 1)) + chunk(b'IEND', b''))
    settle(aside, path)


def pixels_of(path):
    """A picture as stored, bottom row first, one float channel each."""
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    px = np.empty(w * h * im.channels, 'f4')
    im.pixels.foreach_get(px)
    return px.reshape(h, w, -1)


def relief(height, rough=None):
    """The slopes of a tiling height, the height and the roughness in one picture; and how steep its white is (height per tile)."""
    n = height.shape[0]
    du, dv = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * n / 2, (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * n / 2
    steep = float(np.percentile(np.abs(du), 99.7))
    out = np.stack([.5 + du / steep / 2, .5 + dv / steep / 2, height, rough if rough is not None else np.ones_like(height)], -1)
    return (np.clip(out, 0, 1) * 255 + .5).astype('u1')[::-1], steep


def fresh(*files):
    """These files are there and newer than the scripts that draw them."""
    code = max(Path(__file__).with_name(n).stat().st_mtime for n in ('realtime.py', 'stage.py'))
    return all(f.is_file() and f.stat().st_mtime > code for f in files)


def grain(n=1024, base=32, octaves=5, roughness=.66, seed=4):
    """Tiling noise with `base` bumps along its edge: a field of random slopes would do, waves of random phase are shorter to write."""
    rng = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.rfftfreq(n, 1 / n), indexing='ij')
    f = np.hypot(fx, fy)
    power = np.where((f > base * .5) & (f < base * 2 ** octaves), (np.maximum(f, 1) / base) ** (np.log2(roughness) - 1), 0) * np.minimum(1, (f / base) ** 2)
    h = np.fft.irfft2(power * np.exp(2j * np.pi * rng.random(f.shape)), s=(n, n))
    return np.clip(.5 + h / h.std() * .15, 0, 1).astype('f4')


def world_of(o):
    return np.array(o.matrix_world, 'f4')


def values(mesh, name, wide):
    a = mesh.attributes.get(name)
    out = np.zeros((len(mesh.vertices), 3) if wide else len(mesh.vertices), 'f4')
    if a is not None:
        a.data.foreach_get('vector' if wide else 'value', out.ravel() if not wide else (flat := np.empty(out.size, 'f4')))
        out = flat.reshape(-1, 3) if wide else out
    return out


def read(owner, what, count, width, kind='f4'):
    out = np.empty(count * width, kind)
    owner.foreach_get(what, out)
    return out.reshape(count, width) if width > 1 else out


# ---- the pieces

def kind_of(mesh):
    name = mesh.materials[0].name.split('.')[0]
    if name.startswith('Rock'):
        return 'rock'
    if name.startswith('Crust '):
        return 'crust'
    if name.startswith('Creature'):
        return 'model'
    return {'Lava': 'melt', 'Stand-in': 'standin', 'Leaf': 'standin', 'Sparks': 'ember', 'Flakes': 'ash'}.get(name, 'prop')


class Pieces:
    """Meshes with as many faces as their distance from the camera asks for."""
    def __init__(self, stage, eye, detail, kept):
        self.stage, self.eye, self.detail, self.made, self.kept = stage, np.array(eye), detail, {}, kept

    def coarser(self, o, finer=1.):
        """The mesh of an object, brought down in halves until its edges are about as long as `detail` times the distance."""
        m, mat = o.data, world_of(o)
        scale = float(np.linalg.norm(mat[:3, 0]))
        lo, hi = (np.array(o.bound_box[i]) for i in (0, 6))
        corners = np.array(o.bound_box) @ mat[:3, :3].T + mat[:3, 3]
        near = float(np.linalg.norm(np.maximum(0, np.maximum(corners.min(0) - self.eye, self.eye - corners.max(0)))))
        area = float(sum(((hi - lo)[i] * (hi - lo)[j] for i, j in ((0, 1), (1, 2), (0, 2))))) * 2 * scale ** 2 * 1.3   # a rough stone
        want = 2 * area / (self.detail * finer * max(near, .7) ** 1.3) ** 2
        halves = 2 * max(0, round(math.log(max(1, len(m.polygons) / max(want, 60)), 4)))      # few steps: the same piece stands in many places
        key = m.name, halves
        if key not in self.made:
            if halves:
                m = self.cut(m, halves)
            self.made[key] = m
        return self.made[key]

    def cut(self, m, halves):
        """The piece with that many times half its faces; kept in a file, because it stands in every picture of the biome."""
        file = self.kept / f'{m.name.split(".")[0]}-{len(m.polygons)}-{halves}.npz'
        names = [a.name for a in m.attributes if a.domain == 'POINT' and a.data_type in ('FLOAT', 'FLOAT_VECTOR') and a.name != 'position']
        if not file.is_file():
            t = bpy.data.objects.new('Coarser', m)
            bpy.context.scene.collection.objects.link(t)
            t.modifiers.new('d', 'DECIMATE').ratio = .5 ** halves
            seen = bpy.context.evaluated_depsgraph_get()
            few = bpy.data.meshes.new_from_object(t.evaluated_get(seen), preserve_all_data_layers=True, depsgraph=seen)
            bpy.data.objects.remove(t)
            few.calc_loop_triangles()
            aside = file.with_name(f'{os.getpid()}-{file.name}')
            file.parent.mkdir(parents=True, exist_ok=True)
            np.savez(aside, at=read(few.vertices, 'co', len(few.vertices), 3), tri=read(few.loop_triangles, 'vertices', len(few.loop_triangles), 3, 'i4'),
                     **{f'v_{n}': values(few, n, m.attributes[n].data_type == 'FLOAT_VECTOR') for n in names})
            settle(aside, file)
        with np.load(file) as d:
            out = self.stage.mesh(f'{m.name} {halves}', d['at'], d['tri'])
            for n in names:
                self.stage.paint(out, n, d[f'v_{n}'])
        out.materials.append(m.materials[0])
        return out


def corners_of(mesh):
    """Vertices split where the UV or the normal jumps: (row of the mesh's own vertex, normals, uv, triangles)."""
    mesh.calc_loop_triangles()
    loops = len(mesh.loops)
    own, tri = read(mesh.loops, 'vertex_index', loops, 1, 'i4'), read(mesh.loop_triangles, 'loops', len(mesh.loop_triangles), 3, 'i4')
    normal = read(mesh.corner_normals, 'vector', loops, 3)
    uv = read(mesh.uv_layers.active.data, 'uv', loops, 2) if mesh.uv_layers.active else np.zeros((loops, 2), 'f4')
    key = np.concatenate([own[:, None], np.round(normal * 200), np.round(uv * 16384)], 1).astype('i4')
    _, first, back = np.unique(key.view([('', 'i4')] * 6).ravel(), return_index=True, return_inverse=True)
    return own[first], normal[first], uv[first], back.reshape(-1)[tri]


def smooth_of(mesh):
    mesh.calc_loop_triangles()
    n = len(mesh.vertices)
    return np.arange(n), read(mesh.vertex_normals, 'vector', n, 3), np.zeros((n, 2), 'f4'), read(mesh.loop_triangles, 'vertices', len(mesh.loop_triangles), 3, 'i4')


def coats(mesh, kind):
    """The painted values of the vertices, in the two colours of the file."""
    n = len(mesh.vertices)
    a, b = np.zeros((n, 4), 'f4'), np.zeros((n, 4), 'f4')
    if kind == 'rock':
        a[:, :3] = values(mesh, 'mask', True)
    elif kind == 'crust':
        a[:, 0], a[:, 1] = values(mesh, 'heat', False), values(mesh, 'dust', False)
    elif kind == 'standin':
        a[:, :3], a[:, 3] = values(mesh, 'colour', True), values(mesh, 'rough', False)
        b[:, 0], b[:, 1], b[:, 2], b[:, 3] = (values(mesh, k, False) for k in ('metal', 'open', 'heat', 'still'))
    elif kind == 'ember':
        a[:, 0], a[:, 1] = values(mesh, 'heat', False), values(mesh, 'gold', False)
    return a, b


# ---- the light

def plain(m):
    """The material without its relief: the light is measured on the form, the viewer adds the relief."""
    c = m.copy()
    for node in c.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            for name in ('Normal', 'Coat Normal', 'Metallic'):
                for link in list(node.inputs[name].links):
                    c.node_tree.links.remove(link)
            node.inputs['Metallic'].default_value = 0
    return c


def measure(o, samples):
    """What Cycles finds to fall on every vertex of an object: the colour a white, matt one would have."""
    m = o.data
    for a in [a for a in m.color_attributes]:
        m.color_attributes.remove(a)
    c = m.color_attributes.new('Light', 'FLOAT_COLOR', 'POINT')
    m.color_attributes.active_color = c
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    s = bpy.context.scene
    s.cycles.samples, s.cycles.use_adaptive_sampling = samples, False
    s.render.bake.use_pass_direct, s.render.bake.use_pass_indirect, s.render.bake.use_pass_color, s.render.bake.margin = True, True, False, 0
    gpu_turn.bake(type='DIFFUSE', target='VERTEX_COLORS')
    out = np.empty(len(m.vertices) * 4, 'f4')
    m.color_attributes['Light'].data.foreach_get('color', out)
    return np.nan_to_num(out.reshape(-1, 4)[:, :3], posinf=0)


def joined(rows, stage):
    """All still pieces as one mesh, in the world, with the values their materials read: one measurement instead of hundreds."""
    slots, at, tri, index, parts = [], [], [], [], {k: [] for k in ('mask', 'colour', 'rough', 'metal', 'open', 'heat', 'dust')}
    uv, base = [], 0
    for mesh, mat, kind in rows:
        slot = mesh.materials[0].name
        if slot not in slots:
            slots.append(slot)
        v = read(mesh.vertices, 'co', len(mesh.vertices), 3) @ mat[:3, :3].T + mat[:3, 3]
        mesh.calc_loop_triangles()
        t = read(mesh.loop_triangles, 'vertices', len(mesh.loop_triangles), 3, 'i4')
        at.append(v), tri.append(t + base), index.append(np.full(len(t), slots.index(slot), 'i4'))
        for k in parts:
            parts[k].append(values(mesh, k, k in ('mask', 'colour')))
        corner = read(mesh.loop_triangles, 'loops', len(t), 3, 'i4').ravel()
        uv.append(read(mesh.uv_layers.active.data, 'uv', len(mesh.loops), 2)[corner] if mesh.uv_layers.active else np.zeros((len(corner), 2), 'f4'))
        base += len(v)
    m = stage.mesh('Joined', np.concatenate(at), np.concatenate(tri))
    for k, rows_ in parts.items():
        stage.paint(m, k, np.concatenate(rows_))
    m.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate(uv).ravel())
    for name in slots:
        m.materials.append(plain(bpy.data.materials[name]))
    m.polygons.foreach_set('material_index', np.concatenate(index))
    return stage.add('Joined', m)


def all_round(stage, at, samples, folder):
    """The view all round from a point, in the light of the scene; the lamps are seen in it."""
    s = stage.scene
    d = bpy.data.cameras.new('Round')
    d.type, d.panorama_type, d.clip_start = 'PANO', 'EQUIRECTANGULAR', .01
    o = stage.add('Round', d)
    o.location, o.rotation_euler = at, (math.pi / 2, 0, 0)      # the middle of the picture looks to +Y, its right to +X
    was, s.camera = s.camera, o
    lamps = [x for x in s.objects if x.type == 'LIGHT']
    for x in lamps:
        x.visible_camera = True
    s.compositing_node_group = None
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *PROBE[0][:2], 100
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.image_settings.file_format, s.render.image_settings.color_depth, s.render.image_settings.color_mode = 'OPEN_EXR', '32', 'RGB'
    s.render.filepath = str((folder / f'round-{os.getpid()}.exr').resolve())
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(s.render.filepath)
    px = np.empty(im.size[0] * im.size[1] * im.channels, 'f4')
    im.pixels.foreach_get(px)
    px = px.reshape(im.size[1], im.size[0], -1)[::-1, :, :3]     # top row first
    bpy.data.images.remove(im)
    os.remove(s.render.filepath)
    for x in lamps:
        x.visible_camera = False
    s.camera = was
    return np.nan_to_num(px)


def directions(w, h):
    u, v = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h)
    a, e = (u - .5) * 2 * np.pi, (.5 - v) * np.pi
    d = np.stack([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)], -1).astype('f4')
    return d, (np.cos(e) * 2 * np.pi ** 2 / (w * h)).astype('f4')


def smaller(px, w, h):
    return px.reshape(h, px.shape[0] // h, w, px.shape[1] // w, 3).mean((1, 3))


def blurred(px):
    """The same view as rougher and rougher surfaces mirror it (GGX), and the light it gives to a matt one (nine numbers a colour)."""
    out, few = [px], smaller(px, 128, 64)
    to, solid = directions(128, 64)
    to, solid, light = to.reshape(-1, 3), solid.ravel(), few.reshape(-1, 3)
    for w, h, rough in PROBE[1:]:
        if rough < .2:
            out.append(smaller(px, w, h))
            continue
        d, a2 = directions(w, h)[0].reshape(-1, 3), rough ** 4
        rows = []
        for part in np.array_split(d, max(1, len(d) // 4096)):
            cos = part @ to.T
            half = np.clip((1 + cos) / 2, 0, 1)                  # squared cosine to the middle of the two directions
            k = np.where(cos > 0, a2 / (half * (a2 - 1) + 1) ** 2 * cos, 0) * solid
            rows.append(k @ light / k.sum(1, keepdims=True))
        out.append(np.concatenate(rows).reshape(h, w, 3))
    x, y, z = to.T
    basis = np.stack([np.full_like(x, .282095), .488603 * y, .488603 * z, .488603 * x, 1.092548 * x * y, 1.092548 * y * z, .315392 * (3 * z * z - 1), 1.092548 * x * z, .546274 * (x * x - y * y)])
    band = np.array([1, *[2 / 3] * 3, *[1 / 4] * 5], 'f4')       # of a matt surface, over pi
    return out, (basis * solid) @ light * band[:, None]


# ---- colour, melt

def colour_cube(stage, folder):
    """How Blender turns light into the colours of the file, as a cube the viewer looks it up in: the same picture on both sides."""
    side = (np.arange(LUT) / (LUT - 1)).astype('f4')
    b, g, r = np.meshgrid(side, side, side, indexing='ij')
    light = 2 ** (np.stack([r, g, b], -1) * LUT_SPAN + LUT_LOW) - 2 ** LUT_LOW
    im = bpy.data.images.new('Cube', LUT * LUT, LUT, float_buffer=True)
    im.colorspace_settings.name = 'Linear Rec.709'
    im.pixels.foreach_set(np.concatenate([light, np.ones_like(light[..., :1])], -1).astype('f4').ravel())
    s = stage.scene
    kept = s.view_settings.exposure, s.render.dither_intensity
    s.view_settings.exposure, s.render.dither_intensity = 0, 0
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'PNG', 'RGB', '16'
    file = folder / f'cube-{os.getpid()}.png'
    im.save_render(str(file.resolve()), scene=s)
    out = pixels_of(file).reshape(LUT, LUT, LUT, -1)[..., :3]
    os.remove(file)
    s.view_settings.exposure, s.render.dither_intensity = kept
    return (np.concatenate([np.clip(out, 0, 1), np.ones_like(out[..., :1])], -1) * 65535 + .5).astype('<u2')


def melt_maps(stage, lava, folder, prefix):
    """The glow of the sheet of melt, near the model and all of it, as its material draws it."""
    s, out = stage.scene, []
    if lava is None:                     # a room without melt: the viewer's sheet of it lies dark and deep under the floor
        none = folder / 'no-melt.png'
        if not none.is_file():
            png(none, np.zeros((8, 8, 3)))
        return (none, none), 0., -60.
    m = lava.data.materials[0]
    glow = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'].default_value
    level = lava.data.vertices[0].co.z
    files = [folder / f'{prefix}-melt-{name}.png' for name in ('near', 'far')]
    if fresh(*files):
        return files, glow, level
    for name, half, side in (('near', 4.5, 4096), ('far', 12., 2048)):
        mesh = stage.mesh(f'Melt {name}', np.array([(-half, -half, level), (half, -half, level), (half, half, level), (-half, half, level)], 'f4'), np.array([(0, 1, 2, 3)]))
        mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array([0, 0, 1, 0, 1, 1, 0, 1], 'f4'))
        mesh.materials.append(m)
        o = stage.add(mesh.name, mesh)
        im = bpy.data.images.new(name, side, side, float_buffer=True)
        im.colorspace_settings.name = 'Linear Rec.709'
        node = m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = im
        m.node_tree.nodes.active = node
        for x in bpy.context.selected_objects:
            x.select_set(False)
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        s.cycles.samples = 4
        gpu_turn.bake(type='EMIT', target='IMAGE_TEXTURES')
        px = np.empty(side * side * 4, 'f4')
        im.pixels.foreach_get(px)
        px = np.clip(px.reshape(side, side, 4)[::-1, :, :3] / glow, 0, 1)
        file = folder / f'{prefix}-melt-{name}.png'
        png(file, np.where(px < .0031308, px * 12.92, 1.055 * px ** (1 / 2.4) - .055) * 255 + .5)
        out.append(file)
        m.node_tree.nodes.remove(node)
        bpy.data.objects.remove(o)
        bpy.data.images.remove(im)
    return out, glow, level


# ---- the file

def export(stage, file, name, title, camera, mood, exposure, samples=192, detail=.009, focus_on=None, room=7.5):
    """Writes the set. `camera`: what `Stage.camera` was given; `focus_on`: where the reflections are taken from; `room`: how far from the
    middle the camera of the viewer may go."""
    start, s = time.time(), stage.scene
    file, root = Path(file), Path(__file__).resolve().parents[2]
    shared = file.parents[2] / 'textures'
    shared.mkdir(parents=True, exist_ok=True)
    prefix = stage.env.name.replace(' ', '')
    stage.engine()
    s.view_settings.view_transform, s.view_settings.look = 'AgX', mood['look']
    s.cycles.max_bounces, s.cycles.diffuse_bounces, s.cycles.sample_clamp_indirect = 5, 3, 4.

    names, textures = {}, []

    def texture(path, kind):
        path = Path(path)
        if path not in names:
            names[path] = len(textures)
            textures.append({'file': path.resolve().relative_to(root).as_posix(), 'kind': kind})
        return names[path]

    pieces = Pieces(stage, camera['at'], detail, shared.with_name('pieces'))
    still, ticks, loose, lava = [], [], [], None
    for o in [o for o in s.objects if o.type == 'MESH' and not o.hide_render and o.name != 'Air']:
        kind = kind_of(o.data)
        if kind == 'melt':
            lava = o
        elif kind == 'model':
            ticks.append((o, o.data, kind))
        elif kind in ('ember', 'ash'):
            loose.append((o, o.data, kind))
        else:
            still.append((o, pieces.coarser(o, .35 if kind == 'standin' else 1.) if kind in ('rock', 'standin') else o.data, kind))
    if 'Air' in s.objects:
        s.objects['Air'].hide_render = True
    stage.say('pieces', len(still), 'faces', f'{sum(len(m.polygons) for _, m, _ in still):,}')

    one = joined([(m, world_of(o), k) for o, m, k in still], stage)
    for o, _, _ in still:
        o.hide_render = True
    for o, _, kind in loose:
        o.hide_render = kind == 'ash'
    whole = measure(one, samples)
    skin = [o.data.materials[0] for o, _, _ in ticks]
    for o, m, _ in ticks:
        m.materials[0] = plain(m.materials[0])
    on_model = [measure(o, samples * 4) for o, _, _ in ticks]
    for (o, m, _), was in zip(ticks, skin):
        m.materials[0] = was
    stage.say('light measured', f'{len(whole) + sum(map(len, on_model)):,} points', f'{time.time() - start:.0f} s')

    if focus_on is None:
        focus_on = np.array(camera['target'])
    for o, _, _ in ticks:
        o.visible_camera = False
    round_, matt = blurred(np.minimum(all_round(stage, focus_on, 256, shared), 60.))
    stage.say('reflections', f'{time.time() - start:.0f} s')
    cube = colour_cube(stage, shared)
    melt, melt_glow, level = melt_maps(stage, lava, shared, prefix)

    # the tiling pictures of the biome, with their slopes
    tiles = {}
    for t in ('stone', 'crust'):
        file_ = shared / f'{prefix}-{t}-relief.png'
        px, steep = relief(pixels_of(stage.swatches / f'{t}_height.png')[:, :, 0], pixels_of(stage.swatches / f'{t}_rough.png')[:, :, 0])
        if not fresh(file_):
            png(file_, px)
        tiles[t] = (texture(stage.swatches / f'{t}_tile.png', 'color'), texture(file_, 'data'), steep)
    px, grain_steep = relief(grain())
    if not fresh(shared / 'grain.png'):
        png(shared / 'grain.png', px)
    broad = texture(stage.textures / 'T_Stone_ORMH.png', 'data')

    # vertices and triangles, one range for each material
    ranges, parts, blocks, count, first = {}, [], [], 0, 0
    row = 0
    rows = [(o, m, k, None) for o, m, k in still] + [(o, m, k, l) for (o, m, k), l in zip(ticks, on_model)] + [(o, m, k, None) for o, m, k in loose]
    average = matt[0] * .282095
    lamps = [(x.data.energy, np.array(x.data.color)) for x in s.objects if x.type == 'LIGHT']                     # the air shows the colour of the lamps
    hue, grey = sum(p * c for p, c in lamps) / sum(p for p, _ in lamps), np.array((.2126, .7152, .0722))
    air = hue / (hue @ grey) * (average @ grey) * .55
    for o, mesh, kind, light in rows:
        n = len(mesh.vertices)
        if light is None and kind in ('ember', 'ash'):
            light = np.tile(average, (n, 1))
        elif light is None:
            light = whole[row:row + n]
            row += n
        own, normal, uv, tri = (corners_of if kind in ('model', 'prop') else smooth_of)(mesh)
        a, b = coats(mesh, kind)
        v = np.zeros(len(own), VERTEX)
        v['at'] = read(mesh.vertices, 'co', n, 3)[own]
        v['normal'][:, :3] = np.round(np.clip(normal, -1, 1) * 32767)
        v['uv'] = np.round(np.clip(uv, 0, 1) * 65535)
        v['light'][:, :3], v['light'][:, 3] = np.minimum(light[own], 1000), len(parts)
        v['a'], v['b'] = (np.round(np.clip(x[own], 0, 1) * 255) for x in (a, b))
        mat = mesh.materials[0]
        parts.append(np.concatenate([world_of(o)[:3].ravel(), (float(mat.get('tone', 1)), float(o.get('glow', 1)), zlib.crc32(o.name.encode()) % 997 / 997, glow_of(mat) if kind == 'prop' else stage.skin_from if kind == 'model' else 0)]))
        if kind == 'model':
            slots = tuple(texture(p, k) for p, k in stage.maps_used[mat.name])
        elif kind == 'prop':
            slots = prop_maps(mat, shared, prefix, texture)
        elif kind in ('rock', 'crust'):
            which = 'stone' if kind == 'rock' else 'crust'
            slots = (*tiles[which][:2], broad)
        else:
            slots = ()
        ranges.setdefault((kind if kind != 'rock' else mat.name.lower(), slots), []).append(tri.astype('<u4') + count)
        blocks.append(v)
        count += len(v)
    if len(parts) > 2048:                # the number of its part lies on a vertex in 16 bits
        raise SystemExit(f'{len(parts)} pieces in the set; at most 2048')
    draws, index = [], []
    for (kind, slots), list_ in ranges.items():
        t = np.concatenate(list_).ravel()
        draws.append({'kind': kind, 'first': first, 'count': len(t), 'maps': list(slots)})
        index.append(t)
        first += len(t)
    data = {'vertices': np.concatenate(blocks).tobytes(), 'indices': np.concatenate(index).tobytes(), 'parts': np.array(parts, '<f4').tobytes(), 'cube': cube.tobytes(),
            'round': b''.join(np.concatenate([p, np.ones_like(p[..., :1])], -1).astype('<f2').tobytes() for p in round_)}
    header = {'format': 'uz.set/2', 'name': name, 'title': title, 'made': time.time(),
              'camera': {k: list(v) if isinstance(v, tuple) else v for k, v in camera.items()},
              'room': room, 'finish': {'exposure': exposure + mood['exposure'], 'saturation': mood['saturation'], 'vignette': mood['vignette'], 'bloom': .3, 'fog': stage.thick, 'fog_colour': [float(x) for x in air]},
              'matt': matt.tolist(), 'round': [list(p) for p in PROBE], 'cube': {'side': LUT, 'low': LUT_LOW, 'span': LUT_SPAN},
              'steep': {'stone': tiles['stone'][2], 'crust': tiles['crust'][2], 'grain': grain_steep},
              'melt': {'near': texture(melt[0], 'color'), 'far': texture(melt[1], 'color'), 'glow': melt_glow, 'level': level},
              'grain': texture(shared / 'grain.png', 'data'), 'textures': textures, 'draws': draws, 'blocks': {}}
    place = 0
    for k, v in data.items():
        header['blocks'][k] = [place, len(v)]
        place += -(-len(v) // 16) * 16
    head = json.dumps(header).encode()
    head += b' ' * (-(12 + len(head)) % 16)
    file.parent.mkdir(parents=True, exist_ok=True)
    aside = file.with_suffix('.part')
    with aside.open('wb') as f:
        f.write(b'UZSET002' + struct.pack('<I', len(head)) + head)
        for v in data.values():
            f.write(v + bytes(-len(v) % 16))
    os.replace(aside, file)
    stage.say('set', file.name, f'{file.stat().st_size / 1e6:.0f} MB', f'{count:,} vertices', f'{first // 3:,} triangles', len(parts), 'parts', f'{time.time() - start:.0f} s')


def glow_of(material):
    body = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    return float(body.inputs['Emission Strength'].default_value) if body.inputs['Emission Color'].links else 0.


def prop_maps(material, folder, prefix, texture):
    """Colour, normal, ORM and glow (where it has one) of a delivered prop: its GLB holds them, the viewer reads files."""
    tree = material.node_tree
    body = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')

    def behind(socket):
        todo = [l.from_node for l in socket.links]
        while todo:
            n = todo.pop(0)
            if n.type == 'TEX_IMAGE' and n.image:
                return n.image
            todo += [l.from_node for i in n.inputs for l in i.links]
    out = []
    for socket, kind in (('Base Color', 'color'), ('Normal', 'normal'), ('Roughness', 'data'), ('Emission Color', 'color')):
        im = behind(body.inputs[socket])
        if im is None and socket == 'Emission Color':
            break
        file = folder / f'{prefix}-{im.name.replace("/", "_").replace(" ", "")}.{(im.file_format or "PNG").lower().replace("jpeg", "jpg")}'
        if im.packed_file and not (file.is_file() and file.stat().st_size == im.packed_file.size):
            file.write_bytes(im.packed_file.data)
        out.append(texture(file, kind))
    return tuple(out)
