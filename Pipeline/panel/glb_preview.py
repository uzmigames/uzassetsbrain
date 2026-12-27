"""The preview model of the catalogue without Blender: one GLB from a scene document, a GLB/glTF or an FBX, with the maps that are given to it.

  glb_preview.make(SOURCE, OUT.glb, maps, max_tris)      what glb_preview_blender.py does with a .blend, by the same rules; writes OUT.glb and then OUT.json
  glb_preview.document(FILE.blend)                       the scene document that stands beside a .blend under the same name and is not older; else None

  .uzsource   read as it is (Pipeline/scene/uzsource.py)
  .fbx        made a document by UzToolbox (import.fbx)
  .glb .gltf  only gets its maps: points, skin and clips go over as they are, tangents are added when a normal map needs them

The rules of the old exporter that hold here too: a material takes the set whose name ends with its name or holds it, the one material left takes the one set left, one set goes to every material; without maps
one grey material; colours of the points go, because they would tint the model; an object with the property `hand_item` keeps its own maps and is not counted; bones only with clips; the four heaviest bones of a
point; more triangles than max_tris are reduced (geometry.simplify), a model that moves never. Pictures go in byte for byte.
What it does not do, it says with Refused, and the caller goes the old way. Measures: Docs/analysis/blender-free/20-preview-without-blender.md."""
import base64
import io
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene'), str(HERE.parent / 'creature')]
import glb  # noqa: E402
import hair_mesh  # noqa: E402

FLOAT = 5126
KINDS = ('.uzsource', '.glb', '.gltf', '.fbx')
GREY = {'baseColorFactor': [.62, .62, .62, 1], 'metallicFactor': 0, 'roughnessFactor': .75}
Refused = glb.Refused


def document(blend):
    """The document that whoever wrote the .blend wrote beside it. An older one belongs to a state that is gone."""
    twin = Path(blend).with_suffix('.uzsource')
    return twin if twin.is_file() and twin.stat().st_mtime >= Path(blend).stat().st_mtime - 2 else None


def make(source, out, maps, max_tris=300_000):
    source, out = Path(source), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    kind, work, half = source.suffix.lower(), out.with_name(out.stem + '.work'), out.with_name(out.name + '.half')
    if kind not in KINDS:
        raise Refused(f'{source.name}: this kind needs Blender')
    try:
        if kind in ('.glb', '.gltf'):
            stats = dress(source, half, maps, max_tris, work)
        else:
            stats = of_scene(read(source, work), half, maps, max_tris, work, source.parent)
        os.replace(half, out)
    finally:
        half.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)
    out.with_suffix('.json').write_text(json.dumps(stats), encoding='utf8')      # last: the model is complete
    return stats


def read(source, work):
    import toolbox
    import uzsource
    if source.suffix.lower() == '.uzsource':
        return uzsource.read(source)
    work.mkdir(parents=True, exist_ok=True)
    made, _ = toolbox.call('import.fbx', work, '', input=source)
    made = sorted(made.glob('*.uzsource'))
    if len(made) != 1:
        raise Refused(f'{source.name}: import.fbx left {len(made)} documents')
    return uzsource.read(made[0])


# ------------------------------------------------------------ the materials

def matched(names, maps):
    """{name of a material: the set of maps it takes, or None}."""
    sets = [k for k, v in maps.items() if v.get('normal') or v.get('ao') or v.get('basecolor')]
    match = {n: next((k for k in sets if n and (k.endswith(n) or n in k)), None) for n in names}
    left, spare = [n for n in names if not match[n]], [k for k in sets if k not in match.values()]
    if len(left) == len(spare) == 1:
        match[left[0]] = spare[0]
    return {n: k or (sets[0] if len(sets) == 1 else None) for n, k in match.items()}


class Maps:
    """Materials and pictures of one file; a picture that two sets share goes in once."""
    def __init__(self, doc, blob):
        self.adder, self.there = hair_mesh.Adder(doc, blob), {}

    def picture(self, key, data, name):
        if key not in self.there:
            doc = self.adder.doc
            doc.setdefault('samplers', [{'magFilter': 9729, 'minFilter': 9987}])
            image = self.adder.put('images', {'bufferView': self.adder.view(data() if callable(data) else data), 'mimeType': glb.KIND['.png' if name.endswith('.png') else '.jpg'], 'name': Path(name).stem})
            self.there[key] = self.adder.put('textures', {'sampler': 0, 'source': image})
        return {'index': self.there[key]}

    def file(self, path):
        return self.picture(str(path), Path(path).read_bytes, Path(path).name.lower())

    def packed(self, orm, ao):
        """The picture for occlusion, roughness and metal: the packed map, with the baked occlusion in its red band when it has another one there. One picture instead of two on the card."""
        from PIL import Image, ImageChops, ImageStat
        with Image.open(orm) as a, Image.open(ao) as b:
            shade = b.convert('L')
            small = [im.resize((256, 256), Image.BOX) for im in (a.convert('RGB').getchannel('R'), shade)]
            if ImageStat.Stat(ImageChops.difference(*small)).mean[0] < 1.5:
                return self.file(orm)
            red, green, blue = a.convert('RGB').split()
            whole, out = Image.merge('RGB', (shade.resize(a.size, Image.LANCZOS) if shade.size != a.size else shade, green, blue)), io.BytesIO()
        whole.save(out, 'PNG', compress_level=1)
        return self.picture(f'{orm}|{ao}', out.getvalue(), 'orm.png')

    def material(self, name, maps):
        has = {k: v for k, v in (maps or {}).items() if v and Path(v).is_file()}
        out, pbr = {'name': f'preview_{name}', 'doubleSided': True}, dict(GREY)
        if 'basecolor' in has:
            del pbr['baseColorFactor']
            pbr['baseColorTexture'] = self.file(has['basecolor'])
            if has['basecolor'].endswith('.png'):                                 # its opacity as alpha (hair cards): a cutout
                out.update(alphaMode='MASK', alphaCutoff=.4)
        elif 'ao' in has:
            del pbr['baseColorFactor']
            pbr['baseColorTexture'] = self.file(has['ao'])
        if 'orm' in has:
            del pbr['metallicFactor'], pbr['roughnessFactor']
            pbr['metallicRoughnessTexture'] = self.file(has['orm'])
        if 'basecolor' in has and 'ao' in has:
            out['occlusionTexture'] = self.file(has['ao'])
            if 'orm' in has:
                out['occlusionTexture'] = pbr['metallicRoughnessTexture'] = self.packed(has['orm'], has['ao'])
        if 'emissive' in has:
            out.update(emissiveTexture=self.file(has['emissive']), emissiveFactor=[1, 1, 1])
        if 'normal' in has:
            out['normalTexture'] = self.file(has['normal'])
        return {**out, 'pbrMetallicRoughness': pbr}


# ------------------------------------------------------------ tangents

def tangents(co, normal, uv, tri):
    """The tangent (3) and the side of its partner (1) of every corner of the triangles, as MikkTSpace has them: weighed by the angle at the corner, joined where point, normal, UV and side agree. co: a row per
    point; tri: rows of three points; normal, uv (V upwards): a row per corner."""
    p, n, t = co[tri].astype(float), normal.reshape(-1, 3, 3).astype(float), uv.reshape(-1, 3, 2).astype(float)
    e1, e2, d1, d2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    side = np.where(det < 0, -1., 1.)
    along = unit((e1 * d2[:, 1:] - e2 * d1[:, 1:]) * side[:, None])
    on = along[:, None] - n * np.einsum('tcj,tj->tc', n, along)[..., None]
    angle = np.empty((len(tri), 3))
    for k in range(3):                                                            # measured in the plane of the normal
        a, b = (unit(e - n[:, k] * (n[:, k] * e).sum(1, keepdims=True)) for e in (p[:, (k + 1) % 3] - p[:, k], p[:, (k + 2) % 3] - p[:, k]))
        angle[:, k] = np.arccos(np.clip((a * b).sum(1), -1, 1))
    angle[np.abs(det) < 1e-20] = 0                                                # a triangle without room in the UV has no direction
    corner = tri.ravel()
    _, first, of = np.unique(co, axis=0, return_index=True, return_inverse=True)
    first, of = glb.one_point(of.ravel()[corner], [np.round(normal * glb.SAME), np.round(uv * (1 << 24)), np.repeat(side, 3)[:, None]])
    added = unit(on).reshape(-1, 3) * angle.reshape(-1, 1)
    total = np.stack([np.bincount(of, added[:, k], len(first)) for k in range(3)], 1)[of]
    lost = np.linalg.norm(total, axis=1) < 1e-12
    if lost.any():                                                                # any direction across the normal
        flat = normal[lost].astype(float)
        total[lost] = np.cross(flat, np.eye(3)[np.abs(flat).argmin(1)])
    return np.c_[unit(total), np.repeat(side, 3)]


def unit(v):
    long = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(long > 1e-30, long, 1)


def smooth(co, tri):
    """A normal for every corner of a mesh that brings none: one per point, weighed by the area."""
    face = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    return unit(np.stack([np.bincount(tri.ravel(), np.repeat(face[:, k], 3), len(co)) for k in range(3)], 1))[tri.ravel()]


# ------------------------------------------------------------ out of a document

def name_of(mesh):
    return mesh.get('node', mesh['name'])


def of_scene(scene, out, maps, max_tris, work, folder):
    meshes = [m for m in scene['meshes'] if not m.get('properties', {}).get('hidden')]
    if not meshes:
        raise Refused('the document has no mesh')
    held = [m for m in meshes if m.get('properties', {}).get('hand_item')]
    keep = [m for m in meshes if m not in held] if held else meshes
    skins = any('skin' in m for m in meshes)
    if scene.get('clips') and any('skin' not in m for m in held):
        raise Refused('an item in the hand that hangs on no bone of the document')
    plays = bool(scene.get('clips') and skins)
    sizes = [np.asarray(m['face_sizes']) if 'face_sizes' in m else np.full(len(m['corners']) // 3, 3) for m in keep]
    tris = int(sum((s.astype(int) - 2).sum() for s in sizes))
    corners = np.concatenate([m['positions'] for m in keep])
    stats = {'objects': len(keep), 'vertices': sum(len(m['positions']) for m in keep), 'faces': int(sum(len(s) for s in sizes)), 'triangles': tris,
             'materials': len({s for m in keep for s in slots(m, scene)}), 'uv_maps': max(len(m.get('uv', ())) for m in keep),
             'size_m': [round(float(v), 3) for v in np.ptp(corners, 0)], 'bones': len(scene['bones']) if plays else 0, 'clips': len(scene['clips']) if plays else 0,
             'preview_decimated': tris > max_tris and not plays}

    match = matched(sorted({s for m in keep for s in slots(m, scene)}), maps) if maps else {}
    made, own = {}, {m['name']: {k: v for k, v in m.items() if not k.endswith('_map') or (folder / v).is_file()} for m in scene.get('materials', ())}
    new = [{**m} for m in meshes]
    for mesh in new:
        mesh.pop('colors', None)
        old = slots(mesh, scene)
        if any(name_of(mesh) == name_of(h) for h in held):
            wanted = [name_of(mesh)] if not old else old
            if not old:
                made[wanted[0]] = json.loads(mesh['properties'].get('maps', '{}'))
        elif not maps:
            wanted = ['clay'] * max(len(old), 1)
            made['clay'] = {}
        else:
            only = next(iter(maps)) if len(maps) == 1 else None
            wanted = [match.get(s) or s for s in old] or [only]
            made.update({k: maps[k] for k in wanted if k in maps})
        put_on(mesh, wanted)
        if not plays:
            mesh.pop('skin', None)
        if 'uv' in mesh and len(mesh['uv']):
            lay(mesh)
    listed = list(dict.fromkeys(n for m in new for n in m['materials']))
    for mesh in new:
        mesh['materials'] = [listed.index(n) for n in mesh['materials']]
    scene = {**scene, 'meshes': new, 'materials': [own.get(n, {'name': n}) if n not in made else {'name': n} for n in listed]}
    if not plays:
        scene = {**scene, 'bones': [], 'clips': [], 'rest': np.zeros((0, 4, 4))}
    glb.write(scene, out, pictures=folder, all_bones=True, most=4)
    if stats['preview_decimated']:
        work.mkdir(parents=True, exist_ok=True)
        whole = work / 'whole.glb'
        os.replace(out, whole)
        fewer(whole, out, max_tris / tris, work)
    import eyes
    doc, blob = eyes.load(out)
    if plays:
        import glb_clips
        glb_clips.add(doc, blob, scene)
    worn = Maps(doc, blob)
    doc['materials'] = [worn.material(m['name'], made[m['name']]) if m['name'] in made else {**m, 'doubleSided': True} for m in doc['materials']]
    hair_mesh.write(out, doc, blob)
    return stats


def slots(mesh, scene):
    """The materials of the slots of a mesh, by name."""
    return [scene['materials'][k]['name'] for k in mesh.get('materials', ())]


def put_on(mesh, wanted):
    """The materials by their new names; slots that got the same one become one."""
    names = list(dict.fromkeys(wanted))
    face = mesh.get('face_materials')
    count = len(mesh['face_sizes']) if 'face_sizes' in mesh else len(mesh['corners']) // 3
    mesh['materials'] = names
    mesh['face_materials'] = np.zeros(count, np.uint32) if face is None or len(names) == 1 else np.array([names.index(w) for w in wanted], np.uint32)[np.asarray(face)]


def lay(mesh):
    """The tangents of a mesh with a UV, for every corner of its polygons; its normals too when it has none."""
    corners, co = np.asarray(mesh['corners']).astype(np.int64), np.asarray(mesh['positions'], float)
    sizes = np.asarray(mesh['face_sizes']).astype(np.int64) if 'face_sizes' in mesh else np.full(len(corners) // 3, 3)
    of, _ = glb.fans(sizes)
    tri = corners[of].reshape(-1, 3)
    if 'corner_normals' in mesh:
        normal = np.asarray(mesh['corner_normals'])
    elif 'vertex_normals' in mesh:
        normal = np.asarray(mesh['vertex_normals'])[corners]
    else:
        normal = np.zeros((len(corners), 3))
        normal[of] = smooth(co, tri)
    mesh['corner_normals'] = normal
    uv = np.asarray(mesh['uv'][0]['values'])
    laid = np.zeros((len(corners), 4))
    laid[of] = tangents(co, normal[of], uv[of], tri)
    mesh['corner_tangents'] = laid


def fewer(whole, out, ratio, work):
    """Fewer triangles for a model that stands still, by UzToolbox."""
    import toolbox
    made, _ = toolbox.call('geometry.simplify', work, 'simplified.glb', '--ratio', f'{ratio:.6f}', '--uv-texture', '0', '--samples', '1000', '--preview-resolution', '64', fine=(0, 2), input=whole)
    shutil.copyfile(made, out)


# ------------------------------------------------------------ out of a GLB

def opened(path):
    """(document, block of data) of a GLB, or of a .gltf with its files beside it."""
    import eyes
    if path.suffix.lower() == '.glb':
        try:
            return eyes.load(path)
        except SystemExit as why:
            raise Refused(str(why)) from None
    doc, blob, start = json.loads(path.read_text(encoding='utf8')), bytearray(), []

    def data(uri):
        return base64.b64decode(uri.split(',', 1)[1]) if uri.startswith('data:') else (path.parent / uri).read_bytes()
    if doc.get('extensionsRequired'):
        raise Refused(f'{path.name} needs {doc["extensionsRequired"]}')
    for b in doc.get('buffers', ()):
        blob += bytes(-len(blob) % 4)
        start.append(len(blob))
        blob += data(b['uri'])
    for v in doc.get('bufferViews', ()):
        v.update(buffer=0, byteOffset=start[v.get('buffer', 0)] + v.get('byteOffset', 0))
    for image in doc.get('images', ()):
        if 'uri' in image:
            name = image.pop('uri')
            bits = data(name)
            blob += bytes(-len(blob) % 4)
            doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(bits)})
            image.update(bufferView=len(doc['bufferViews']) - 1, mimeType='image/png' if bits[:4] == b'\x89PNG' else 'image/jpeg')
            blob += bits
    doc['buffers'] = [{'byteLength': len(blob)}]
    return doc, blob


def stands(doc):
    """The matrix of every node in the world."""
    whole, todo = {}, [(n, np.eye(4)) for n in doc['scenes'][doc.get('scene', 0)]['nodes']]
    while todo:
        n, above = todo.pop()
        node, own = doc['nodes'][n], np.eye(4)
        if 'matrix' in node:
            own = np.array(node['matrix'], float).reshape(4, 4).T
        else:
            own[:3, :3] = Rotation.from_quat(node.get('rotation', (0, 0, 0, 1))).as_matrix() * np.array(node.get('scale', (1, 1, 1)), float)
            own[:3, 3] = node.get('translation', (0, 0, 0))
        whole[n] = above @ own
        todo += [(k, whole[n]) for k in node.get('children', ())]
    return whole


def dress(source, out, maps, max_tris, work):
    """The GLB with the maps on it. Everything is laid out again, because whoever reads the preview next (mark_eyes, the hair) wants plain floats without gaps."""
    old, data = opened(source)
    drawn = [(n, old['nodes'][n], m) for n, m in sorted(stands(old).items()) if 'mesh' in old['nodes'][n]]
    if not drawn:
        raise Refused(f'{source.name} has no mesh')
    if any(p.get('mode', 4) != 4 or 'targets' in p for _, n, _ in drawn for p in old['meshes'][n['mesh']]['primitives']):
        raise Refused(f'{source.name}: lines, points or shapes that blend')
    held = {n for n, node, _ in drawn if node.get('extras', {}).get('hand_item')}
    keep = [d for d in drawn if d[0] not in held]
    many = lambda p: old['accessors'][p['indices']]['count'] if 'indices' in p else old['accessors'][p['attributes']['POSITION']]['count']  # noqa: E731
    tris = sum(many(p) // 3 for _, n, _ in keep for p in old['meshes'][n['mesh']]['primitives'])
    plays = bool(old.get('animations'))
    if tris > max_tris and not plays and not old.get('skins'):
        work.mkdir(parents=True, exist_ok=True)
        less = work / 'less.glb'
        plain = work / 'whole.glb'
        hair_mesh.write(plain, {**old, 'buffers': [{}]}, data)
        fewer(plain, less, max_tris / tris, work)
        full = counted(old, data, keep, tris, plays, True)
        dress(less, out, maps, 1 << 60, work)
        return full

    names = [m.get('name', f'material_{k}') for k, m in enumerate(old.get('materials', ()))]
    used = {p.get('material') for _, n, _ in keep for p in old['meshes'][n['mesh']]['primitives']}
    match = matched(sorted({names[k] for k in used if k is not None}), maps) if maps else {}
    only = next(iter(maps)) if len(maps) == 1 else None
    doc, blob = {'asset': {'version': '2.0', 'generator': 'Pipeline/panel/glb_preview.py'}, 'accessors': [], 'bufferViews': [], 'buffers': [{}], 'meshes': [], 'materials': []}, bytearray()
    worn, moved, look, faces = Maps(doc, blob), {}, {}, {}
    adder = worn.adder

    def again(at, **more):
        """An accessor of the old file in the new one, as floats when it holds fractions."""
        if at not in moved:
            a = old['accessors'][at]
            values = hair_mesh.values(old, data, at)
            if a.get('normalized') and values.dtype.kind == 'i':
                values = np.maximum(values / np.float32(np.iinfo(values.dtype).max), -1)
            whole = values.dtype.kind in 'ui' and not a.get('normalized')
            moved[at] = adder.accessor(values if whole else values.astype('<f4'), a['type'], a['componentType'] if whole else FLOAT, **{k: a[k] for k in ('min', 'max') if k in a and not a.get('normalized')}, **more)
        return moved[at]

    def kept_as_it_was(k):
        """A material that no set of maps belongs to, with its own pictures."""
        mat = json.loads(json.dumps(old['materials'][k])) if k is not None else {'name': 'plain', 'pbrMetallicRoughness': dict(GREY)}
        for slot in (mat, mat.get('pbrMetallicRoughness', {})):
            for key in [x for x in slot if x.endswith('Texture')]:
                image = old['images'][old['textures'][slot[key]['index']]['source']]
                view = old['bufferViews'][image['bufferView']]
                start = view.get('byteOffset', 0)
                name = f'{image.get("name", "picture")}{".png" if image.get("mimeType") == "image/png" else ".jpg"}'
                slot[key]['index'] = worn.picture(('old', image['bufferView']), bytes(data[start:start + view['byteLength']]), name)['index']
        mat.pop('extensions', None)
        return {**mat, 'doubleSided': True}

    def wears(n, k):
        """The number of the material of a part: (node, its old material)."""
        if n in held:
            own = json.loads(old['nodes'][n]['extras'].get('maps', '{}'))
            key = ('held', n) if k is None else ('old', k)
            build = (lambda: worn.material(old['nodes'][n].get('name', 'item'), own)) if k is None else (lambda: kept_as_it_was(k))
        elif not maps:
            key, build = 'clay', lambda: worn.material('clay', {})
        else:
            one = match.get(names[k]) if k is not None else only
            key, build = (('set', one), lambda: worn.material(one, maps[one])) if one else (('old', k), lambda: kept_as_it_was(k))
        if key not in look:
            look[key] = adder.put('materials', build())
        return look[key]

    for n, node, _ in drawn:
        parts = []
        for p in old['meshes'][node['mesh']]['primitives']:
            has, number = p['attributes'], wears(n, p.get('material'))
            wants = doc['materials'][number].get('normalTexture') and 'TEXCOORD_0' in has
            if 'NORMAL' in has and not (wants and 'TANGENT' not in has):
                attributes = {k: again(v) for k, v in has.items() if not k.startswith('COLOR')}
                small = {k: v for k, v in p.items() if k not in ('attributes', 'indices', 'material', 'extensions')}
                index = {}
                if 'indices' in p:
                    if ('i', p['indices']) not in moved:
                        flat = hair_mesh.values(old, data, p['indices']).ravel()
                        moved['i', p['indices']] = adder.accessor(flat, 'SCALAR', old['accessors'][p['indices']]['componentType'], index=True)
                    index = {'indices': moved['i', p['indices']]}
                parts.append({**small, 'attributes': attributes, **index, 'material': number})
            else:
                parts.append({**laid_anew(old, data, p, adder, wants), 'material': number})
        faces[n] = adder.put('meshes', {'name': old['meshes'][node['mesh']].get('name', node.get('name', 'mesh')), 'primitives': parts})
    doc['nodes'] = [{k: v for k, v in {**node, **({'mesh': faces[n]} if n in faces else {})}.items() if k not in ('camera', 'extensions') and (k != 'mesh' or n in faces)} for n, node in enumerate(old['nodes'])]
    if old.get('skins') and plays:
        doc['skins'] = []
        for skin in old['skins']:
            at = again(skin['inverseBindMatrices'])
            doc['bufferViews'][doc['accessors'][at]['bufferView']].pop('target', None)
            doc['skins'].append({**skin, 'inverseBindMatrices': at})
        doc['animations'] = []
        for clip in old['animations']:
            keys = [{**s, 'input': again(s['input']), 'output': again(s['output'])} for s in clip['samplers']]
            for s in keys:
                for at in (s['input'], s['output']):
                    doc['bufferViews'][doc['accessors'][at]['bufferView']].pop('target', None)
            doc['animations'].append({**clip, 'samplers': keys})
    else:
        for node in doc['nodes']:
            node.pop('skin', None)
        for mesh in doc['meshes']:
            for p in mesh['primitives']:
                p['attributes'] = {k: v for k, v in p['attributes'].items() if not k.startswith(('JOINTS', 'WEIGHTS'))}
    doc.update(scene=0, scenes=[old['scenes'][old.get('scene', 0)]])
    hair_mesh.write(out, doc, blob)
    return counted(old, data, keep, tris, plays, False)


def laid_anew(old, data, p, adder, wants):
    """One part with normals and tangents that its file does not have: its corners are joined again where they agree."""
    has = {k: hair_mesh.values(old, data, v) for k, v in p['attributes'].items() if not k.startswith(('COLOR', 'TANGENT'))}
    co = has.pop('POSITION').astype(float)
    tri = (hair_mesh.values(old, data, p['indices']).ravel().astype(np.int64) if 'indices' in p else np.arange(len(co))).reshape(-1, 3)
    corner = tri.ravel()
    normal = has.pop('NORMAL')[corner].astype(float) if 'NORMAL' in has else smooth(co, tri)
    rows = {'NORMAL': normal}
    if wants:
        rows['TANGENT'] = tangents(co, normal, has['TEXCOORD_0'][corner] * (1, -1) + (0, 1), tri)
    first, index = glb.one_point(corner, [np.round(v * glb.SAME) for v in rows.values()])
    here = co[corner[first]].astype('<f4')
    drawn = {'POSITION': adder.accessor(here, 'VEC3', FLOAT, min=here.min(0).tolist(), max=here.max(0).tolist())}
    drawn.update({k: adder.accessor(v[first].astype('<f4'), f'VEC{v.shape[1]}', FLOAT) for k, v in rows.items()})
    for k, v in has.items():
        v = v[corner[first]]
        whole = k.startswith('JOINTS')
        drawn[k] = adder.accessor(v.astype('<u2' if whole else '<f4'), f'VEC{v.shape[1]}', 5123 if whole else FLOAT)
    return {'attributes': drawn, 'indices': adder.accessor(index.astype('<u4'), 'SCALAR', 5125, index=True)}


def counted(old, data, keep, tris, plays, reduced):
    """The figures of the file as it came."""
    boxes, points = [], 0
    for n, node, place in keep:
        for p in old['meshes'][node['mesh']]['primitives']:
            co = hair_mesh.values(old, data, p['attributes']['POSITION']).astype(float)
            points += len(co)
            boxes.append(co if 'skin' in node else co @ place[:3, :3].T + place[:3, 3])
    size = np.ptp(np.concatenate(boxes), 0)[[0, 2, 1]]                            # +Y up in the file, Z up in the figures
    parts = [p for _, n, _ in keep for p in old['meshes'][n['mesh']]['primitives']]
    return {'objects': len(keep), 'vertices': points, 'faces': tris, 'triangles': tris, 'materials': len({p['material'] for p in parts if 'material' in p}),
            'uv_maps': max(sum(k.startswith('TEXCOORD') for k in p['attributes']) for p in parts), 'size_m': [round(float(v), 3) for v in size],
            'bones': len({j for s in old.get('skins', ()) for j in s['joints']}) if plays else 0, 'clips': len(old.get('animations', ())) if plays else 0, 'preview_decimated': reduced}
