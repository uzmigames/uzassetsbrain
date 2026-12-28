"""A photo set out of doors: creatures with their fur, posed at a moment of their clips, among the finished pieces of a map, drawn by
UzCatalog's mode Render (sky, hills, mist, grass). No Blender, no new ground. The set is data, one JSON file:

  {"format": "uz.outdoor-set/1", "out": "<folder of the pictures>",
   "places": {"yard": {"ground": 0, "pieces": [{"prop": "Environments/<Place>/Props/Trough", "at": [x, z], "turn": 30}, ...],
                       "scenes": [{"model": "Environments/<Place>/Houses", "object": "Barn", "at": [x, z], "turn": 0}]}},
   "shots": [{"name": "both", "place": "yard", "light": "evening", "sun": -70,
              "cast": [{"model": "Animals/Ox", "variant": "Red", "clip": "idle", "time": 1.2, "at": [x, z], "turn": 25}],
              "eye": [x, y, z], "look": [x, y, z], "field": 35}]}

  Tools/mesh-venv/Scripts/python.exe Pipeline/screenshots/outdoors.py SET.json [NAME ...] [--size 1920x1080] [--sharp] [--exe UzCatalog.exe] [--map]

Metres, Y up, a creature with turn 0 looks to +Z; turn is counted from +Z to +X. `field` is the height of the picture in degrees: the viewer has 35, a smaller one is cut out of a larger picture.
"hide": [names] leaves pieces of the houses out that are still stand-ins; "without": [names] leaves pieces of the place out of one shot.
A shot with "film": SECONDS becomes numbered pictures at 30 a second, in a folder of its name: the clips run (a loop goes round), and a creature whose cast line has "speed": metres a
second goes on in the way it looks. Take the speed of `Final/animations/clips.json`, or the feet slide. "still": SECONDS shows one moment of it. --workers N: how many viewers draw it.
--sharp draws at twice the size and brings it down. --map writes the plan seen from above of every shot, with what stands in what (circles that overlap are named).
"""
import argparse
import hashlib
import io
import json
import math
import os
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
VIEW = 35.0
KINDS = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Glb:
    def __init__(self, file):
        self.file = Path(file)
        with open(file, 'rb') as f:
            head = f.read(20)
            size = struct.unpack('<I', head[12:16])[0]
            self.doc = json.loads(f.read(size))
            f.read(8)
            self.data = f.read()

    def view(self, index):
        v = self.doc['bufferViews'][index]
        at = v.get('byteOffset', 0)
        return self.data[at:at + v['byteLength']]

    def array(self, index):
        a = self.doc['accessors'][index]
        v = self.doc['bufferViews'][a['bufferView']]
        n, kind = WIDE[a['type']], np.dtype(KINDS[a['componentType']])
        at, step = v.get('byteOffset', 0) + a.get('byteOffset', 0), v.get('byteStride') or n * kind.itemsize
        if step == n * kind.itemsize:
            return np.frombuffer(self.data, kind, a['count'] * n, at).reshape(-1, n)
        return np.stack([np.frombuffer(self.data, kind, n, at + i * step) for i in range(a['count'])])


def library():
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get('models'), list) and 'name' in x:
                for m in x['models']:
                    if isinstance(m, dict) and m.get('glb'):
                        for name in {x.get('id'), f"{x.get('family')}/{x['name']}"}:
                            out.setdefault((name, m.get('variant') or (m['piece'] if str(name).startswith('Environments') else '')), ROOT / m['glb'])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(json.loads((ROOT / 'Pipeline/panel/cache/catalog.json').read_text(encoding='utf8')))
    return out


def pieces_of(model, glb):
    """Which mesh of a scene of a map is which piece: level_scene.py writes them in the order of their names, the mirrored ones after them."""
    folder, piece = (ROOT / model).parent, model.rsplit('/', 1)[1]
    note = next(s for s in json.loads((folder / 'catalog.json').read_text(encoding='utf8'))['scenes'] if s['piece'] == piece)
    sys.path.insert(0, str(ROOT / 'Pipeline/panel'))
    import level_scene
    placed = [p for *_room, many in level_scene.rooms(json.loads((folder / note['level']).read_text(encoding='utf8'))) for p in many]
    names = [m for m in sorted({p['mesh'] for p in placed}) if not level_scene.LEFT_OUT.match(m)]
    names += sorted({p['mesh'] for p in placed if p['scale'][0] < 0} & set(names))
    if len(names) != len(glb.doc['meshes']):
        raise SystemExit(f'{model}: {len(names)} pieces in the plan and {len(glb.doc["meshes"])} in the preview; build it again (portal.py --build)')
    return [n.removeprefix('SM_Prop_') for n in names]


def quat(degrees):
    a = math.radians(degrees) / 2
    return [0, math.sin(a), 0, math.cos(a)]


def posed(glb, clip, moment):
    """The nodes of the file at a moment of a clip."""
    nodes = [dict(n) for n in glb.doc['nodes']]
    if not clip:
        return nodes
    anim = next((a for a in glb.doc['animations'] if a['name'] == clip), None)
    if anim is None:
        raise SystemExit(f'{glb.file.name} has no clip {clip}')
    for c in anim['channels']:
        s = anim['samplers'][c['sampler']]
        t, v = glb.array(s['input'])[:, 0], glb.array(s['output'])
        i = int(np.clip(np.searchsorted(t, moment, 'right') - 1, 0, len(t) - 1))
        now = v[i].astype(float)
        if s.get('interpolation', 'LINEAR') == 'LINEAR' and i + 1 < len(t) and moment > t[i]:
            k, then = (moment - t[i]) / (t[i + 1] - t[i]), v[i + 1].astype(float)
            if c['target']['path'] == 'rotation' and now @ then < 0:
                then = -then
            now = now * (1 - k) + then * k
        if c['target']['path'] == 'rotation':
            now = now / np.linalg.norm(now)
        node = nodes[c['target']['node']]
        node.pop('matrix', None)
        node[c['target']['path']] = [float(x) for x in now]
    return nodes


def moving(glb, clip, start, times, loop):
    """What every node of a clip does at the moments of a film: {(node, path): values}."""
    anim = next(a for a in glb.doc['animations'] if a['name'] == clip)
    long = max(glb.doc['accessors'][s['input']]['max'][0] for s in anim['samplers'])
    at = (times + start) % long if loop else np.minimum(times + start, long)
    out = {}
    for c in anim['channels']:
        s = anim['samplers'][c['sampler']]
        t, v = glb.array(s['input'])[:, 0], glb.array(s['output']).astype(float)
        i = np.clip(np.searchsorted(t, at, 'right') - 1, 0, len(t) - 1)
        j = np.minimum(i + 1, len(t) - 1)
        k = np.where(j > i, (at - t[i]) / np.where(j > i, t[j] - t[i], 1), 0) if s.get('interpolation', 'LINEAR') == 'LINEAR' else np.zeros(len(at))
        k = np.clip(k, 0, 1)[:, None]
        a, b = v[i], v[j]
        if c['target']['path'] == 'rotation':
            b = np.where((a * b).sum(1, keepdims=True) < 0, -b, b)
            m = a * (1 - k) + b * k
            out[c['target']['node'], 'rotation'] = m / np.linalg.norm(m, axis=1, keepdims=True)
        else:
            out[c['target']['node'], c['target']['path']] = a * (1 - k) + b * k
    return out


class Scene:
    def __init__(self, ground, kept=None):
        self.kept = kept   # a folder for the pictures that were brought down: the same props stand in every place
        extras = {'meadow': 1, **({'ground': ground} if ground is not None else {})}
        self.doc = {'asset': {'version': '2.0', 'generator': 'outdoors.py', 'extras': extras}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'materials': [],
                    'textures': [], 'images': [], 'accessors': [], 'bufferViews': [], 'skins': []}
        self.parts, self.size, self.known = [], 0, {}

    def bytes(self, data, **more):
        self.doc['bufferViews'].append({'buffer': 0, 'byteOffset': self.size, 'byteLength': len(data), **more})
        data = bytes(data) + b'\0' * (-len(data) % 4)
        self.parts.append(data)
        self.size += len(data)
        return len(self.doc['bufferViews']) - 1

    def once(self, key, make):
        if key not in self.known:
            self.known[key] = make()
        return self.known[key]

    def accessor(self, glb, index):
        def make():
            a = dict(glb.doc['accessors'][index])
            data = glb.array(index)
            a['bufferView'] = self.bytes(data.tobytes())
            a.pop('byteOffset', None)
            self.doc['accessors'].append(a)
            return len(self.doc['accessors']) - 1
        return self.once((glb.file, 'a', index), make)

    def numbers(self, values, kind):
        values = np.asarray(values, '<f4')
        a = {'bufferView': self.bytes(values.tobytes()), 'componentType': 5126, 'count': len(values), 'type': kind}
        if kind == 'SCALAR':
            a.update(min=[float(values.min())], max=[float(values.max())])
        self.doc['accessors'].append(a)
        return len(self.doc['accessors']) - 1

    def film(self, times, tracks):
        """One clip of the whole scene: tracks {(node, path): values at the times}."""
        clock = self.numbers(times, 'SCALAR')
        one = {'name': 'film', 'samplers': [], 'channels': []}
        for (node, path), values in tracks.items():
            one['samplers'].append({'input': clock, 'output': self.numbers(values, 'VEC4' if path == 'rotation' else 'VEC3'), 'interpolation': 'LINEAR'})
            one['channels'].append({'sampler': len(one['samplers']) - 1, 'target': {'node': node, 'path': path}})
        self.doc['animations'] = [one]

    def image(self, data, mime):
        self.doc['images'].append({'bufferView': self.bytes(data), 'mimeType': mime})
        self.doc['textures'].append({'source': len(self.doc['images']) - 1})
        return len(self.doc['textures']) - 1

    def material(self, glb, index, side=None, better=None):
        def make():
            m = json.loads(json.dumps(glb.doc['materials'][index]))
            m.pop('extensions', None)

            def picture(view):
                source = glb.doc['images'][glb.doc['textures'][view['index']]['source']]
                kind = next((k for k in (better or {}) if source.get('name', '').endswith(k)), None)
                data, mime = (Path(better[kind]).read_bytes(), 'image/png') if kind else (glb.view(source['bufferView']), source['mimeType'])
                if side:
                    kept = self.kept and self.kept / f'{hashlib.sha1(data).hexdigest()}-{side}.png'
                    if kept and kept.is_file():
                        return self.image(kept.read_bytes(), 'image/png')
                    im = Image.open(io.BytesIO(data))
                    if im.width > side:
                        to = io.BytesIO()
                        im.convert('RGB').resize((side, side * im.height // im.width), Image.LANCZOS).save(to, 'PNG', compress_level=1)
                        data, mime = to.getvalue(), 'image/png'
                        if kept:
                            part = kept.with_suffix(f'.{os.getpid()}')   # two of these may run side by side
                            part.write_bytes(data)
                            os.replace(part, kept)
                return self.image(data, mime)
            pbr = m.get('pbrMetallicRoughness', {})
            for holder, key in ((pbr, 'baseColorTexture'), (pbr, 'metallicRoughnessTexture'), (m, 'normalTexture'), (m, 'occlusionTexture'), (m, 'emissiveTexture')):
                if key in holder:
                    source = glb.doc['textures'][holder[key]['index']]['source']
                    holder[key] = {'index': self.once((glb.file, 'i', source), lambda: picture(holder[key]))}
            self.doc['materials'].append(m)
            return len(self.doc['materials']) - 1
        return self.once((glb.file, 'm', index), make)

    def mesh(self, glb, index, **how):
        def make():
            m = {'name': glb.doc['meshes'][index].get('name', ''), 'primitives': []}
            for p in glb.doc['meshes'][index]['primitives']:
                q = {'attributes': {k: self.accessor(glb, v) for k, v in p['attributes'].items()}}
                if 'indices' in p:
                    q['indices'] = self.accessor(glb, p['indices'])
                if 'material' in p:
                    q['material'] = self.material(glb, p['material'], **how)
                m['primitives'].append(q)
            self.doc['meshes'].append(m)
            return len(self.doc['meshes']) - 1
        return self.once((glb.file, 'mesh', index), make)

    def add(self, glb, nodes, roots, name, at, turn, height=0, scale=1, **how):
        """A part of another file under a node of its own; instances and skins come with it."""
        out, to = self.doc['nodes'], {}
        out.append({'name': name, 'translation': [at[0], height, at[1]], 'rotation': quat(turn), 'scale': [scale] * 3, 'children': []})
        top = len(out) - 1
        self.doc['scenes'][0]['nodes'].append(top)

        def copy(i):
            n = {k: v for k, v in nodes[i].items() if k in ('name', 'translation', 'rotation', 'scale', 'matrix')}
            out.append(n)
            to[i] = here = len(out) - 1
            if 'mesh' in nodes[i]:
                n['mesh'] = self.mesh(glb, nodes[i]['mesh'], **how)
            many = nodes[i].get('extensions', {}).get('EXT_mesh_gpu_instancing')
            if many:
                n['extensions'] = {'EXT_mesh_gpu_instancing': {'attributes': {k: self.accessor(glb, v) for k, v in many['attributes'].items()}}}
                self.doc['extensionsUsed'] = self.doc['extensionsRequired'] = ['EXT_mesh_gpu_instancing']
            children = [copy(c) for c in nodes[i].get('children', [])]
            if children:
                n['children'] = children
            return here
        out[top]['children'] = [copy(r) for r in roots]
        skins = {}
        for i, here in to.items():
            if 'skin' in nodes[i]:
                s = nodes[i]['skin']
                if s not in skins:
                    old = glb.doc['skins'][s]
                    self.doc['skins'].append({'joints': [to[j] for j in old['joints']], 'inverseBindMatrices': self.accessor(glb, old['inverseBindMatrices'])})
                    skins[s] = len(self.doc['skins']) - 1
                out[here]['skin'] = skins[s]
        return top, to

    def write(self, file):
        doc = {k: v for k, v in self.doc.items() if v or k in ('scene',)}
        doc['buffers'] = [{'byteLength': self.size}]
        head = json.dumps(doc, separators=(',', ':')).encode()
        head += b' ' * (-len(head) % 4)
        with open(file, 'wb') as f:
            f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(head) + self.size) + struct.pack('<I4s', len(head), b'JSON') + head + struct.pack('<I4s', self.size, b'BIN\0'))
            for p in self.parts:
                f.write(p)


def painted(model, variant):
    """The 4K maps of the paint, where the creature has them; of a variant only the colour is its own."""
    folder = ROOT / 'Creatures' / model / 'Final'
    master, out = folder / 'master', {}
    for end, name in (('-normal', 'Normal'), ('-orm', 'ORM'), ('-basecolor', 'BaseColor')):
        own = sorted((folder / 'Variants' / variant).rglob(f'*_{name}.png')) if variant else []
        found = own or ([] if variant and name == 'BaseColor' else sorted(master.glob(f'*_{name}.png')))
        if found:
            out[end] = found[0]
    return out


def box(scene, name):
    """The points of one top node, posed."""
    d = scene.doc
    blob = b''.join(scene.parts)

    def read(i):
        a = d['accessors'][i]
        v = d['bufferViews'][a['bufferView']]
        return np.frombuffer(blob, KINDS[a['componentType']], a['count'] * WIDE[a['type']], v['byteOffset']).reshape(a['count'], -1)
    return np.concatenate(gathered(d, read, [next(i for i in d['scenes'][0]['nodes'] if d['nodes'][i]['name'] == name)]))


def gathered(d, read, tops):
    """The points of these nodes and all below them as they are posed, one array for each primitive: skinned meshes by their joints."""
    def local(n):
        m = np.eye(4)
        x, y, z, w = n.get('rotation', [0, 0, 0, 1])
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get('scale', [1, 1, 1]))
        m[:3, 3] = n.get('translation', [0, 0, 0])
        return np.array(n['matrix']).reshape(4, 4).T if 'matrix' in n else m
    world, points = {}, []

    def walk(i, parent):
        world[i] = parent @ local(d['nodes'][i])
        for c in d['nodes'][i].get('children', []):
            walk(c, world[i])
    for top in tops:
        walk(top, np.eye(4))
    for i, m in world.items():
        n = d['nodes'][i]
        if 'mesh' not in n or 'extensions' in n:
            continue
        for p in d['meshes'][n['mesh']]['primitives']:
            v = np.c_[read(p['attributes']['POSITION']), np.ones(d['accessors'][p['attributes']['POSITION']]['count'])]
            if 'skin' in n:
                s = d['skins'][n['skin']]
                bones = np.stack([world[j] for j in s['joints']]) @ read(s['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
                j, w = read(p['attributes']['JOINTS_0']), read(p['attributes']['WEIGHTS_0']).astype(float)
                v = np.einsum('vk,vkab,vb->va', w / w.sum(1, keepdims=True), bones[j], v)
            else:
                v = v @ m.T
            points.append(v[:, :3])
    return points


def build(given, shot, files, file, kept=None):
    place = given['places'][shot['place']]
    scene, cache = Scene(place.get('ground'), kept), {}

    def opened(f):
        return cache.setdefault(f, Glb(f))
    named = []
    for p in [*place.get('pieces', []), *shot.get('pieces', [])]:
        if p['prop'].split('/')[-1] in shot.get('without', []):
            continue
        glb = opened(next((ROOT / p['prop'] / 'Final').glob('*.glb')))
        name = f"{p['prop'].split('/')[-1]} {len(named)}"
        scene.add(glb, glb.doc['nodes'], glb.doc['scenes'][0]['nodes'], name, p['at'], p.get('turn', 0), p.get('height', 0), p.get('scale', 1), side=p.get('side', 2048))
        named.append(name)
    for p in place.get('scenes', []):
        glb = opened(files[tuple(p['model'].rsplit('/', 1))])
        root = next(i for i in glb.doc['scenes'][0]['nodes'] if glb.doc['nodes'][i]['name'] == p['object'])
        nodes = [dict(n) for n in glb.doc['nodes']]
        nodes[root]['translation'] = [0, nodes[root].get('translation', [0, 0, 0])[1], 0]
        if hide := set(shot.get('hide', given.get('hide', []))):   # pieces of a house that are not finished yet
            names = pieces_of(p['model'], glb)
            nodes[root]['children'] = [i for i in nodes[root]['children'] if names[nodes[i]['mesh']] not in hide]
        scene.add(glb, nodes, [root], p['object'], p['at'], p.get('turn', 0), p.get('height', 0))
    times, tracks = np.arange(round(shot.get('film', 0) * 30)) / 30, {}
    for k, c in enumerate(shot['cast']):
        glb = opened(files[c['model'], c.get('variant', '')])
        nodes = posed(glb, c.get('clip'), c.get('time', 0))
        name = f"{c['model'].split('/')[-1]} {k}"
        top, to = scene.add(glb, nodes, glb.doc['scenes'][0]['nodes'], name, c['at'], c.get('turn', 0), c.get('height', 0), better=painted(c['model'], c.get('variant', '')), side=c.get('side', 2048 if len(times) else 4096))
        named.append(name)
        if len(times):
            tracks.update({(to[n], path): v for (n, path), v in moving(glb, c['clip'], c.get('time', 0), times, c.get('loop', True)).items()})
            a, gone = math.radians(c.get('turn', 0)), times * c.get('speed', 0)
            tracks[top, 'translation'] = np.stack([c['at'][0] + math.sin(a) * gone, np.full(len(times), c.get('height', 0.)), c['at'][1] + math.cos(a) * gone], 1)
    if tracks:
        scene.film(times, tracks)
    scene.write(file)
    return scene, named


def lens(shot):
    """--eye of the viewer for an eye and a point that is looked at: the viewer counts from the middle of the scene and in shares of its size."""
    eye, look = np.array(shot['eye'], float), np.array(shot['look'], float)
    back = eye - look
    far = np.linalg.norm(back)
    return math.degrees(math.atan2(back[0], back[2])), math.degrees(math.asin(back[1] / far)), far


def plan(scene, named, shot, file):
    side, half = 1400, 12
    im = Image.new('RGB', (side, side), (32, 34, 30))
    from PIL import ImageDraw
    pen = ImageDraw.Draw(im)
    middle = np.array([shot['look'][0], shot['look'][2]])
    to = lambda p: (side / 2 + (p[..., 0] - middle[0]) * side / 2 / half, side / 2 + (p[..., 1] - middle[1]) * side / 2 / half)
    seen, spread = {}, 0.12
    for k, name in enumerate(named):
        v = box(scene, name)
        cells = np.unique(np.floor(v / spread).astype(int), axis=0)
        seen[name] = {tuple(c) for c in cells}
        x, y = to(np.unique(np.floor(v[:, ::2] / .04).astype(int), axis=0) * .04)
        colour = tuple(int(q) for q in 90 + 150 * np.abs(np.sin(np.array([1.3, 2.1, 3.7]) * (k + 1))))
        for a, b in zip(x, y):
            pen.point((a, b), colour)
        c = to(v[:, ::2].mean(0))
        pen.text(c, name, (255, 255, 255))
        print(f'  {name:18s} x {v[:, 0].min():6.2f} {v[:, 0].max():6.2f}  y {v[:, 1].min():5.2f} {v[:, 1].max():5.2f}  z {v[:, 2].min():6.2f} {v[:, 2].max():6.2f}')
    for i, a in enumerate(named):
        for b in named[i + 1:]:
            if both := len(seen[a] & seen[b]):
                print(f'  {a} and {b} share {both} cells of {spread} m')
    e, l = to(np.array([shot['eye'][0], shot['eye'][2]])), to(middle)
    pen.line([e, l], (255, 220, 80), 2)
    im.save(file)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('set', type=Path)
    p.add_argument('names', nargs='*')
    p.add_argument('--size', default='1920x1080')
    p.add_argument('--sharp', action='store_true')
    p.add_argument('--map', action='store_true')
    p.add_argument('--exe', type=Path, default=ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe')
    p.add_argument('--out', type=Path)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--keep', action='store_true', help='leave the scene file beside the picture')
    args = p.parse_args()
    given, files = json.loads(args.set.read_text(encoding='utf8')), library()
    out = (args.out or ROOT / given['out']).resolve()
    kept = out / 'maps'
    kept.mkdir(parents=True, exist_ok=True)
    for shot in given['shots']:
        if args.names and shot['name'] not in args.names:
            continue
        if shot.get('field', VIEW) > VIEW:
            raise SystemExit(f"{shot['name']}: a field of {shot['field']} is more than the {VIEW:.0f} degrees the viewer has; go farther away")
        began, work = time.time(), out / f"{shot['name']}.glb"
        scene, named = build(given, shot, files, work, kept)
        if args.map:
            print(shot['name'])
            plan(scene, named, shot, out / f"{shot['name']}-map.png")
        yaw, pitch, far = lens(shot)
        w, h = map(int, shot.get('size', args.size).split('x'))
        k = 2 if args.sharp else 1
        cut = math.tan(math.radians(shot.get('field', VIEW)) / 2) / math.tan(math.radians(VIEW) / 2)
        bw, bh = round(w * k / cut), round(h * k / cut)
        if max(bw, bh) > 8192:
            q = 8192 / max(bw, bh)
            bw, bh = int(bw * q), int(bh * q)

        def take(picture, moment=None):
            run = subprocess.run([str(args.exe.resolve()), '--model', str(work), '--mode', 'render', '--light', shot.get('light', 'evening'), '--sun', str(shot.get('sun', -70)),
                                  *([] if moment is None else ['--clip', 'film', '--time', f'{moment:.4f}']),
                                  '--from', ','.join(f'{x:.5f}' for x in (*shot['look'], yaw, pitch, far)), '--size', f'{bw}x{bh}', '--screenshot', str(picture)],
                                 capture_output=True, text=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if run.returncode:
                raise SystemExit(f"{shot['name']}: {run.stderr.strip()}")
            im = Image.open(picture).convert('RGB')
            cw, ch = round(im.width * cut), round(im.height * cut)
            im = im.crop(((im.width - cw) // 2, (im.height - ch) // 2, (im.width - cw) // 2 + cw, (im.height - ch) // 2 + ch))
            im.resize((w, h), Image.LANCZOS).save(picture)
        if 'film' in shot and 'still' not in shot:
            frames = out / shot['name']
            frames.mkdir(exist_ok=True)
            with ThreadPoolExecutor(args.workers) as pool:
                list(pool.map(lambda i: take(frames / f'{i:04d}.png', i / 30), range(round(shot['film'] * 30))))
        else:
            take(out / f"{shot['name']}.png", shot.get('still') if 'film' in shot else None)
        if not args.keep:
            work.unlink()
        print(shot['name'], f'{bw}x{bh}', f'{time.time() - began:.1f} s', flush=True)


if __name__ == '__main__':
    main()
