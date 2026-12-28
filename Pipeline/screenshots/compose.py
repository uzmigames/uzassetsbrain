"""Lays out the live set of a picture for UzCatalog from <creature>/Screenshots/scene.json, without Blender: which pieces stand where, the
lamps, the poses. The viewer draws, lights and changes it, and takes the pictures of the list.

    Tools/mesh-venv/Scripts/python.exe Pipeline/screenshots/compose.py "<Family>/<Name>" [picture ...]
            [--change FILE] [--sets | --previews]

--change: what was changed in the viewer goes into scene.json first (change.py). --sets: no pictures. --previews: only the pictures.
It runs the same code as the final picture (photograph.py and stage.py), only on plain arrays (noblender.py), so both show the same room.
A `.uzset` of this kind: b'UZSET003', the length of the header (uint32), the header (JSON), then the blocks it names, each from a
multiple of 16. Stones and props are shared by all sets: one `.uzpiece` each. Guide: Docs/Screenshots-Guide.md.
"""
import copy
import io
import json
import os
import struct
import subprocess
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import noblender   # noqa: E402
noblender.install()
import change   # noqa: E402
import outdoors   # noqa: E402
import photograph   # noqa: E402
import set_parts   # noqa: E402
import stage   # noqa: E402
sys.path.insert(0, str(HERE.parent / 'scene'))
import toolbox   # noqa: E402
from noblender import Mesh, Paint, Thing, Vector   # noqa: E402

PREVIEW = 1920, 1080

SETS = stage.ROOT / 'Pipeline/panel/cache/sets'
CUBE = HERE / 'agx-high-contrast.npz'            # how Blender turns light into the colours of the file: 48 a side, -10 to +6 stops
KINDS = ('BaseColor', 'color'), ('Normal', 'normal'), ('ORM', 'data'), ('Emissive', 'color')
stage.material = lambda name, build: Paint(name)


def glb(path):
    """The only mesh of a delivered prop and the pictures of its material."""
    raw = Path(path).read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc, data = json.loads(raw[20:20 + size]), memoryview(raw)[28 + size:]

    def array(i):
        a = doc['accessors'][i]
        width, kind = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']], {5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        return np.frombuffer(data, kind, a['count'] * width, doc['bufferViews'][a['bufferView']].get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, width)

    def picture(slot):
        im = doc['images'][doc['textures'][slot['index']]['source']]
        view = doc['bufferViews'][im['bufferView']]
        return im['name'], im.get('mimeType', 'image/png').split('/')[1].replace('jpeg', 'jpg'), bytes(data[view.get('byteOffset', 0):][:view['byteLength']])
    (part,), m = doc['meshes'][0]['primitives'], doc['materials'][0]
    v, n, uv = (array(part['attributes'][k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
    turn = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]   # noqa: E731   +Y up back to Blender's axes
    pbr = m['pbrMetallicRoughness']
    slots = [pbr['baseColorTexture'], m['normalTexture'], pbr['metallicRoughnessTexture']] + ([m['emissiveTexture']] if 'emissiveTexture' in m else [])
    glow = m.get('extensions', {}).get('KHR_materials_emissive_strength', {}).get('emissiveStrength', 1.) if len(slots) == 4 else 0.
    return turn(v), turn(n), np.c_[uv[:, 0], 1 - uv[:, 1]], array(part['indices']).reshape(-1, 3), [picture(s) for s in slots], glow


def body_of(file, clip, frame):
    """The points of a delivered model in a moment of a clip, +Z up and its head to -Y; a point that a seam of the UV split counts once."""
    model = outdoors.Glb(file)
    doc = {**model.doc, 'nodes': outdoors.posed(model, clip, frame / 30)}
    v = np.concatenate(outdoors.gathered(doc, model.array, doc['scenes'][doc.get('scene', 0)]['nodes']))
    v = v[np.sort(np.unique(np.round(v, 5), axis=0, return_index=True)[1])]
    return np.c_[v[:, 0], -v[:, 2], v[:, 1]]


class Sketch(stage.Stage):
    """The stage without Blender: it only remembers what was put on it."""
    kit = {}                                      # stones and props, for all pictures of a run
    objects = ()                                  # nothing stands in the way when the floor is measured

    def __init__(self, environment, seed=7):
        self.env = stage.ROOT / 'Environments' / environment
        self.textures, self.swatches = self.env / 'Project/textures', self.env / 'Concept/Swatches'
        self.scene, self.meshes, self.height, self.thick = self, self.kit.setdefault(environment, {}), None, 0.
        self.things, self.lamps, self.bodies, self.melt, self.grid, self.models = [], [], [], None, None, {}
        self.standing, self.wearer = [], None      # the places found on pieces, in the order of the picture; the file of a model by its name in the cast
        self.piece, self.tag = None, None

    @staticmethod
    def say(*words):
        pass

    def add(self, name, data):
        o = Thing(name, data)
        o.piece = self.piece
        self.things.append(o)
        return o

    def group(self, name):
        pass

    def mesh(self, name, v, f, normals=None):
        return Mesh(name, v, f, normals)

    @staticmethod
    def paint(mesh, name, values):
        mesh.values[name] = np.asarray(values, 'f4')

    def stone(self, name):
        new = name not in self.meshes
        m = super().stone(name)
        if new:
            m.source = self.made(name)
        return m

    def prop(self, name, tone=1., heat=1.):
        key = f'prop {name} {tone} {heat}'
        if key not in self.meshes:
            final, called = self.made(name), name.replace('/', '-').replace(' ', '')
            if final.suffix == '.glb':
                v, n, uv, f, maps, glow = glb(final)
                m = Mesh(called, v, f, n, uv)
                m.materials.append(Paint(f'Prop {name}', maps=maps, glow=glow * heat, tone=tone))
            else:
                d = np.load(final)
                m = Mesh(called if heat == 1 else f'{called}-{heat:g}', d['v'], d['f'], d['n'])
                for k, x in (('colour', d['c']), ('rough', d['uv1'][:, 0]), ('metal', d['uv1'][:, 1]), ('open', d['uv2'][:, 0]), ('heat', d['uv2'][:, 1] * heat)):
                    self.paint(m, k, x)
                m.materials.append(Paint('Stand-in', tone=tone))
            m.source = final
            self.meshes[key] = m
        return self.meshes[key]

    @staticmethod
    def wax(m):
        maps = m.materials[0]['maps']
        px = np.asarray(Image.open(io.BytesIO(maps[3][2])).convert('RGB')).max(2) / 255
        u, v = m.uv.T
        return px[((1 - v) % 1 * px.shape[0]).astype(int) % px.shape[0], (u % 1 * px.shape[1]).astype(int) % px.shape[1]] > .35

    @staticmethod
    def sample(path, u, v, coarser=1):
        im = Image.open(path)
        px = np.asarray(im.convert('F' if im.mode.startswith(('I', 'F')) else 'L'), 'f4')[::-1]
        px = px / max(px.max(), 1)
        h, w = px.shape[0] // coarser, px.shape[1] // coarser
        px = px[:h * coarser, :w * coarser].reshape(h, coarser, w, coarser).mean((1, 3))
        a, b = (u % 1) * w, (v % 1) * h
        i, j = a.astype('i4'), b.astype('i4')
        s, t = a - i, b - j
        at = lambda dj, di: px[(j + dj) % h, (i + di) % w]   # noqa: E731
        out = (at(0, 0) * (1 - s) + at(0, 1) * s) * (1 - t) + (at(1, 0) * (1 - s) + at(1, 1) * s) * t
        lo, hi = np.percentile(px[::7, ::7], (1, 99))
        return np.clip((out - lo) / (hi - lo), 0, 1).astype('f4')

    @staticmethod
    def ember(name='Sparks', strength=14., _ramp=None):
        return Paint('Sparks', tone=strength / 14)

    def ray_cast(self, _seen, origin, _down):
        """How high the floor is there: the highest point of what lies in a cell of 2 cm."""
        if self.grid is None:
            cell, half = .02, 13.
            n = round(2 * half / cell)
            top = np.full(n * n, -9., 'f4')
            for o in self.things:
                p = self.points(o)
                p = p[p[:, 2] > -.25]
                i, j = (((p[:, k] + half) / cell).astype('i4') for k in (0, 1))
                m = (i >= 0) & (j >= 0) & (i < n) & (j < n)
                np.maximum.at(top, j[m] * n + i[m], p[m, 2])
            top = top.reshape(n, n)
            for _ in range(2):
                near = np.max([np.roll(top, (a, b), (0, 1)) for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0))], 0)
                top = np.where(top < -1, near, top)
            self.grid = np.where(top < -1, -.09, top), cell, half
        top, cell, half = self.grid
        i, j = int((origin.x + half) / cell), int((origin.y + half) / cell)
        return True, Vector((origin.x, origin.y, float(top[j, i]) if 0 <= i < len(top) and 0 <= j < len(top) else 0.))

    def lava(self, level=-.045, half=12., strength=1.5, scale=1.):
        self.melt = strength, level
        m = self.mesh('Lava', np.array([(-half, -half, level), (half, -half, level), (half, half, level), (-half, half, level)], 'f4'), np.array([(0, 1, 2, 3)]))
        m.materials.append(Paint('Lava'))
        return self.add('Lava', m)

    # ---- the model: the viewer has its mesh, its bones and its clips

    def creature(self, blend, maps, wet=.25, flesh=.3, glow=1.7, inside=.012, tools=None, skin_from=0., fur=None, who=''):
        self.models[who] = {'maps': maps, 'tools': tools or {}, 'skin_from': skin_from}

    def through(self, o):
        pass                                      # the viewer knows a house by its parts

    def stand(self, clip, frame, x=0., y=0., yaw=0., scale=1., z=0., glow=1., who=''):
        return Thing(clip, Mesh(clip, np.zeros((0, 3)), np.zeros((0, 3), 'i4')))

    def perch(self, on, clip, frame, near, facing, reach=.5, up=(0, 0, 1), scale=1., glow=1., tries=500, sink=.004, seed=1, steepest=35., who='', stands=None):
        """Stands the model on whatever `on` is, where all its claws find ground (`geometry.footing` of UzToolbox). Its pose is never changed.
        `stands`: the place is known already, 3 rows of 4 numbers; with three claws on the ground many places are equally good, and the smallest rounding chooses."""
        if stands:
            self.standing.append(stands)
            return self.stand(clip, frame)
        v = body_of(self.wearer(who), clip, frame) * scale
        low, claws = v[v[:, 2] < .012 * scale], []
        while len(low):
            close = np.hypot(*(low - low[0])[:, :2].T) < .06 * scale
            claws.append([*low[close].mean(0)[:2].tolist(), 0.])
            low = low[~close]
        rng = np.random.default_rng(seed)
        body = v[rng.choice(len(v), min(260, len(v)), replace=False)]
        body = body[body[:, 2] > .03 * scale]
        points, corners, first = [], [], 0
        for o in on:
            m = np.array(o.matrix_world, float)
            points.append(np.asarray(o.data.v) @ m[:3, :3].T + m[:3, 3])
            corners.append(np.asarray(o.data.triangles()) + first)
            first += len(points[-1])
        how = {'near': list(map(float, near)), 'facing': list(map(float, facing)), 'up': list(map(float, up)), 'reach': reach, 'steepest': steepest, 'sink': sink,
               'feet': claws, 'body': body.tolist(), 'chance': rng.random(4 * tries).tolist()}
        with toolbox.working(SETS / f'footing-{os.getpid()}-{id(how)}') as work:
            file, report = toolbox.call('geometry.footing', work, 'place.json', fine=(0, 2), input=toolbox.triangles('Ground', np.concatenate(points), np.concatenate(corners)), how=how)
            found, said = json.loads(file.read_text(encoding='utf8')), report['summary']
        if not found['stands']:
            raise SystemExit(f'no place for {clip} near {near}')
        print(f'{clip}@{frame} stands: worst claw {said["plane_off_mm"]:.0f} mm off, {said["body_points_inside"]} of {len(body)} body points in the surface', flush=True)
        self.standing.append(found['place'])
        return self.stand(clip, frame)

    # ---- light and air

    def lamp(self, name, at, to, size, power, colour, spread=180.):
        o = Paint(name, kind=self.tag or 'lamps', name=name, piece=self.piece, at=list(at), to=list(to), size=size, power=power, colour=list(colour), spread=spread)
        o.data = o                                # the haze is set on it afterwards
        o.volume_factor = 1.
        self.lamps.append(o)
        return o

    def glow(self, name, at, power, colour, size=.12):
        o = self.lamp(name, list(map(float, at)), [0, 0, 0], size, power, colour, 0)
        o['kind'] = 'fires' if self.piece is None else 'candles'
        return o

    def light(self, *a, **k):
        self.tag = 'lights'
        super().light(*a, **k)

    def footlights(self, *a, **k):
        self.tag = 'footlights'
        super().footlights(*a, **k)

    def air(self, density=.007, **_):
        self.thick = density

    def world(self, colour=(.35, .42, .55), strength=.012):
        self.sky = [c * strength for c in colour]


class Layout(photograph.Set):
    """The set of photograph.py, that remembers which object belongs to which piece of the file."""
    def __init__(self, plan, shot):
        super().__init__(plan, shot, 'set')
        self.pieces, cast = [], photograph.cast_of(plan)
        self.st.wearer = lambda who: outdoors.library()[cast[who]['model'], cast[who].get('variant', '')]

    def piece(self, name, p):
        self.st.piece = len(self.pieces)
        group = next((g for g, ps in self.plan.get('pieces', {}).items() if name in ps), None)
        self.pieces.append({'name': name, 'group': group or 'Of this picture', 'own': group is None, 'at': p['at'], 'turn': p.get('turn', 0), 'scale': p.get('scale', 1), 'what': p['what'],
                            'candles': p.get('candles', 0), 'free': 'z' in p or 'hang' in p})
        super().piece(name, p)
        self.pieces[-1]['base'] = p['hang'] if 'hang' in p else float(self.named[name].location.z)
        self.st.piece = None

    def near(self, name, x, y):
        """The piece that a fire or coals at this place belong to; None: to none."""
        return next((k for k, p in enumerate(self.pieces) if change.belongs((x, y), name, p['name'], p)), None)


photograph.Stage = Sketch


# ---- the files

def packed(m, kind):
    """The vertices of a mesh as the viewer reads them, and its triangles."""
    f = m.triangles()
    v, uv = m.v, m.uv
    if m.flat:                                    # every face with its own corners
        v, f = v[f.ravel()], np.arange(f.size).reshape(-1, 3)
        n = np.repeat(np.cross(v[1::3] - v[::3], v[2::3] - v[::3]), 3, 0)
        values = {k: x[m.triangles().ravel()] for k, x in m.values.items()}
    else:
        n, values = m.normals, m.values
        if n is None:
            face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            n = np.stack([sum(np.bincount(f[:, c], face[:, k], len(v)) for c in range(3)) for k in range(3)], 1)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    out = np.zeros(len(v), set_parts.VERTEX)
    out['at'], out['normal'][:, :3] = v, np.round(np.clip(n, -1, 1) * 32767)
    if uv is not None:
        out['uv'] = np.round(np.clip(uv, 0, 1) * 65535)
    a, b = np.zeros((len(v), 4), 'f4'), np.zeros((len(v), 4), 'f4')
    one = lambda k, empty=0.: values.get(k, np.full(len(v), empty, 'f4'))   # noqa: E731
    if kind == 'rock':
        a[:, :3] = values['mask']
    elif kind == 'crust':
        a[:, 0], a[:, 1] = one('heat'), one('dust')
    elif kind == 'standin':
        a[:, :3], a[:, 3] = values['colour'], one('rough')
        b[:, 0], b[:, 1], b[:, 2], b[:, 3] = one('metal'), one('open', 1.), one('heat'), one('still')
    elif kind == 'ember':
        a[:, 0] = one('heat')
    out['a'], out['b'] = (np.round(np.clip(x, 0, 1) * 255) for x in (a, b))
    return out, f.astype('<u4')


def fresh(file, *sources):
    made = file.stat().st_mtime if file.is_file() else 0
    return made > max(Path(p).stat().st_mtime for p in (*sources, __file__))


def shared(m, kind, prefix):
    """A stone or a prop in a file of its own."""
    file = SETS / 'pieces' / f'{prefix}-{m.name}.uzpiece'
    if not fresh(file, m.source):
        v, f = packed(m, kind)
        aside = file.with_name(f'{file.name}.{os.getpid()}')
        file.parent.mkdir(parents=True, exist_ok=True)
        aside.write_bytes(b'UZPIECE1' + struct.pack('<II', len(v), f.size) + v.tobytes() + f.tobytes())
        set_parts.settle(aside, file)
    return file


def tiles(st, prefix, of):
    """The tiling pictures of the biome with their slopes, and how steep the white of each is. `of`: which swatch is the stone and which the crust."""
    plain = of == {'stone': 'stone', 'crust': 'crust'}
    folder, note = SETS / 'textures', SETS / 'textures' / (f'{prefix}-steep.json' if plain else f'{prefix}-{of["crust"]}-steep.json')
    files = {t: folder / f'{prefix}-{of[t]}-relief.png' for t in ('stone', 'crust')} | {'grain': folder / 'grain.png'}
    sources = [st.swatches / f'{of[t]}_{k}.png' for t in ('stone', 'crust') for k in ('height', 'rough')]
    if not all(f.is_file() for f in files.values()) or not fresh(note, *sources):
        read = lambda p: st.sample_whole(p)   # noqa: E731
        steep = {}
        for t in ('stone', 'crust'):
            px, steep[t] = set_parts.relief(read(st.swatches / f'{of[t]}_height.png'), read(st.swatches / f'{of[t]}_rough.png'))
            set_parts.png(files[t], px)
        px, steep['grain'] = set_parts.relief(set_parts.grain())
        set_parts.png(files['grain'], px)
        note.write_text(json.dumps(steep), encoding='utf8')
    return files, json.loads(note.read_text(encoding='utf8'))


def whole(path):
    im = Image.open(path)
    px = np.asarray(im.convert('F') if im.mode.startswith(('I', 'F')) else im.convert('L'), 'f4')[::-1]
    return px / (65535 if im.mode.startswith('I') else 255)


Sketch.sample_whole = staticmethod(whole)


def hair_of(glb_file, name):
    """The colours of the strands that a preview carries, as a file; None: it has no fur."""
    g = outdoors.Glb(glb_file)
    m = next((m for m in g.doc['materials'] if m['name'] == 'Hair'), None)
    if m is None:
        return None
    image = g.doc['images'][g.doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
    to, data = SETS / 'textures' / f'{name}-hair.png', bytes(g.view(image['bufferView']))
    if not (to.is_file() and to.read_bytes() == data):
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(data)
    return to


def compose(plan, shot, file):
    shot = copy.deepcopy(shot)
    start, layout = time.time(), Layout(plan, shot)
    st = layout.build()
    prefix, mood = st.env.name.replace(' ', ''), stage.DARK
    names, textures = {}, []
    molten = [SETS / 'textures' / f'{prefix}-melt-{k}.png' for k in ('near', 'far')]
    if st.melt and not all(f.is_file() for f in molten):
        for f, k in zip(molten, ('near', 'far')):
            f.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(st.textures / f'T_Melt_{k}.jpg') as im:
                set_parts.png(f, np.asarray(im.convert('RGB')))

    def texture(path, kind):
        path = Path(path)
        if path not in names:
            names[path] = len(textures)
            textures.append({'file': path.resolve().relative_to(stage.ROOT).as_posix(), 'kind': kind})
        return names[path]

    def maps_of(m, kind):
        paint = m.materials[0]
        if kind == 'melt':                       # kept with the pictures of the environment
            return [texture(f, 'color') for f in molten]
        if kind == 'prop':
            out = []
            for (name, form, data), (_, use) in zip(paint['maps'], KINDS):
                to = SETS / 'textures' / f'{prefix}-{name}.{form}'
                if not (to.is_file() and to.stat().st_size == len(data)):
                    to.parent.mkdir(parents=True, exist_ok=True)
                    to.write_bytes(data)
                out.append(texture(to, use))
            return out
        if kind in ('rock', 'crust'):
            which = 'stone' if kind == 'rock' else 'crust'
            broad = st.textures / 'T_Stone_ORMH.png'
            return [texture(st.swatches / f'{swatch[which]}_tile.png', 'color'), texture(relief[which], 'data')] + ([texture(broad, 'data')] if broad.is_file() else [])
        return []
    swatch = {'stone': next(k for k in ('stone', 'stone_field') if (st.swatches / f'{k}_tile.png').is_file()), 'crust': {**plan['ground'], **shot.get('ground', {})}.get('texture', 'ground_mud' if plan['ground']['kind'] == 'earth' else 'crust')}
    relief, steep = tiles(st, prefix, swatch)
    meshes, index, parts, of, blocks, place = [], {}, [], [], {}, 0

    def block(name, data):
        nonlocal place
        blocks[name] = (place, data)
        place += -(-len(data) // 16) * 16
    for k, o in enumerate(st.things):
        m = o.data
        if not len(m.v):
            continue
        if m.name == 'Coals':
            o.piece = layout.near(None, *m.v[:, :2].mean(0))
        name = m.materials[0].name
        kind = 'prop' if name.startswith('Prop ') else set_parts.kind_of(m)
        shell = 'shell' in o                    # of a house: the lamps counted from the camera shine through it
        if (id(m), shell) not in index:
            index[id(m), shell] = len(meshes)
            row = {'name': m.name, 'kind': kind if kind != 'rock' else name.lower(), 'maps': maps_of(m, kind)} | ({'shell': True} if shell else {})
            if m.source:
                row['file'] = shared(m, kind, prefix).relative_to(stage.ROOT).as_posix()
            else:
                v, f = packed(m, kind)
                block(f'v{len(meshes)}', v.tobytes())
                block(f'i{len(meshes)}', f.tobytes())
                row |= {'vertices': f'v{len(meshes)}', 'indices': f'i{len(meshes)}'}
            meshes.append(row)
        paint = m.materials[0]
        parts.append(np.concatenate([o.matrix_world[:3].ravel(), (paint.get('tone', 1.), 1., zlib.crc32(f'{o.name}{k}'.encode()) % 997 / 997, paint.get('glow', 0.))]))
        of.append((index[id(m), shell], -1 if o.piece is None else o.piece))
    block('parts', np.array(parts, '<f4').tobytes())
    block('of', np.array(of, '<i4').tobytes())
    block('height', (st.height if st.height is not None else np.zeros((2, 2))).astype('<f4').tobytes())
    block('cube', np.load(CUBE)['cube'].tobytes())
    for l in st.lamps:                            # a fire goes where its brazier goes
        if l['kind'] == 'fires':
            l['piece'] = layout.near(l['name'], *l['at'][:2])
    base, camera = f'Creatures/{plan["model"]}/', shot['camera']

    def skin(maps):
        have = st.wears(maps)
        return [texture(have[k], use) if k in have else -1 for k, use in KINDS]
    cast, seen, models = photograph.cast_of(plan), list(st.models), []
    library = outdoors.library() if len(seen) > 1 or cast[seen[0]]['model'] != plan['model'] or 'fur' in cast[seen[0]] else {}
    for who in seen:
        m, c = st.models[who], cast[who]
        row = {'maps': skin(m['maps']), 'tools': {k: skin(v) for k, v in m['tools'].items()}, 'skin_from': m['skin_from']}
        if library:
            preview = Path(library[c['model'], c.get('variant', '')])
            row['glb'] = preview.relative_to(stage.ROOT).as_posix()
            if hair := hair_of(preview, f'{c["model"].split("/")[1]}{c.get("variant", "")}'.replace(' ', '')):
                row['tools']['Hair'] = [texture(hair, 'color'), -1, -1, -1]
        models.append(row)
    lights = {k: [*v[:5], list(photograph.colour(v[5])), *v[6:]] for k, v in {**plan.get('lights', {}), **shot['lights']}.items() if v}
    actors = [{**c, 'model': seen.index(c.get('who', ''))} for c in shot['creatures']]
    for c, place in zip([c for c in actors if 'on' in c], st.standing, strict=True):   # `at` and `turn` as of the others, for the panel of the viewer: it stands where `stands` says
        c.update(at=c['near'][:2], turn=c.get('turn', 0), stands=place)
    header = {
        'format': 'uz.set/3', 'name': shot['name'], 'title': shot['title'], 'made': time.time(), 'plan': f'{base}Screenshots/scene.json',
        'camera': camera, 'room': plan.get('room', 7.5), 'half': plan['ground'].get('half', 9.),
        'finish': {'exposure': shot.get('exposure', 0.) + mood['exposure'], 'saturation': mood['saturation'], 'vignette': mood['vignette'], 'bloom': .3, 'fog': st.thick},
        'mood': mood['lamps'], 'reach': plan.get('reach', 1.7), 'haze': plan.get('haze', 1.), 'sky': st.sky, 'steep': steep, 'cube': {'side': 48, 'low': -10, 'span': 16},
        'melt': {'near': -1, 'far': -1, 'glow': st.melt[0] if st.melt else 0, 'level': -60}, 'grain': texture(relief['grain'], 'data'),
        'models': models, 'creatures': actors, 'lift': shot.get('lift', 0), 'pitch': shot.get('pitch', 0), 'floor': plan['ground']['kind'] == 'floor', 'line': [float(x) for x in st.line],
        'lamps': [{**l, 'haze': l.volume_factor} for l in st.lamps], 'lights': lights, 'footlights': [[*r[:4], list(photograph.colour(r[4]))] for r in layout.of('footlights', [])],
        'pieces': layout.pieces, 'left': change.left_out(plan, shot), 'props': sorted({p.stem.removeprefix('SM_Prop_') for p in (st.env / 'Project/kit').glob('SM_Prop_*.npz')} | {p.parents[1].name for p in st.env.glob('Props/*/Final/SM_*.glb')}),
        'meshes': meshes, 'textures': textures, 'blocks': {k: [at, len(d)] for k, (at, d) in blocks.items()}}
    head = json.dumps(header).encode()
    head += b' ' * (-(12 + len(head)) % 16)
    file.parent.mkdir(parents=True, exist_ok=True)
    aside = file.with_suffix('.part')
    with aside.open('wb') as f:
        f.write(b'UZSET003' + struct.pack('<I', len(head)) + head)
        for _, d in blocks.values():
            f.write(d + bytes(-len(d) % 16))
    os.replace(aside, file)
    print(f'{shot["name"]}: {len(parts)} parts, {len(meshes)} meshes, {len(st.lamps)} lamps, {file.stat().st_size / 1e6:.0f} MB, {time.time() - start:.1f} s', flush=True)


def previews(plan, wanted):
    """Lets the viewer take a quick picture of each set, for the list. A final one, larger, stays."""
    viewer, folder = stage.ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe', stage.ROOT / 'Creatures' / plan['model'] / 'Screenshots'
    if not viewer.is_file():
        return
    subprocess.run([sys.executable, str(stage.ROOT / 'Pipeline/panel/portal.py'), '--index'], check=True)

    def take(name):
        file = folder / f'{name}.png'
        if file.is_file():
            with Image.open(file) as im:
                if im.width > PREVIEW[0]:
                    return
        run = subprocess.run([str(viewer), '--model', plan['model'], '--shot', name, '--size', '{}x{}'.format(*PREVIEW), '--screenshot', str(file)], capture_output=True, text=True)
        if run.returncode:
            print(f'{name}: no preview: {run.stderr.strip()}')
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(take, wanted))
    subprocess.run([sys.executable, str(stage.ROOT / 'Pipeline/panel/portal.py'), '--index'], check=True)   # their size


def main(argv):
    file, how = stage.ROOT / 'Creatures' / argv[0] / 'Screenshots/scene.json', [a for a in argv[1:] if a in ('--sets', '--previews')]
    wanted = [a for a in argv[1:] if a not in how]
    plan = photograph.read_plan(file)
    if '--change' in wanted:
        i = wanted.index('--change')
        note = Path(wanted[i + 1])
        del wanted[i:i + 2]
        what = json.loads(note.read_text(encoding='utf8'))
        if what.get('format') != 'uz.scene-change/1':
            raise SystemExit(f'{note} is not a change of a scene')
        plan = change.merge(plan, what['picture'], what)
        before = SETS / plan['model'] / 'scene.before.json'      # one step back, if somebody wants it
        before.parent.mkdir(parents=True, exist_ok=True)
        before.write_bytes(file.read_bytes())
        aside = file.with_suffix('.part')
        aside.write_text(change.text(plan) + '\n', encoding='utf8', newline='\n')
        os.replace(aside, file)
        note.unlink()
    wanted = wanted or [s['name'] for s in plan['shots']]
    if '--previews' not in how:
        shots = {s['name']: s for s in plan['shots']}
        if missing := [n for n in wanted if n not in shots]:
            raise SystemExit(f'no picture called {", ".join(missing)}')
        jobs = [(plan, shots[n], stage.set_file(plan['model'], n)) for n in wanted]
        if len(jobs) < 3:
            for job in jobs:
                compose(*job)
        else:
            with ProcessPoolExecutor(3) as pool:
                list(pool.map(compose, *zip(*jobs)))
    if '--sets' not in how:
        previews(plan, wanted)


if __name__ == '__main__':
    main(sys.argv[1:])
