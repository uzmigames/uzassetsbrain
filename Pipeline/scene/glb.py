"""GLB at rest out of a scene document, and a GLB as it stands back into a document without bones (`glb.read(IN.glb, FOLDER)`), in numpy: metres, +Y up. No clips; who has some adds them by the names of the bone nodes.

  glb.write(scene, OUT.glb)                              every mesh of the document, each a node with the name of its `node`; no pictures
  glb.write(scene, OUT.glb, pictures=FOLDER)             with the maps of the materials, their bytes as they are; FOLDER: the one that the document names them from
      all_bones=True                                     every bone is a joint (cloth solver); else those that deform or hold a weight, `root` and what carries them
      most=4                                             only the four heaviest bones of a point, as the engine files want it; else JOINTS_1, WEIGHTS_1 ... as far as they are needed
      least=1e-4                                         lighter weights are left out, as Blender's exporter did in the files of the engine; else none is

A mesh becomes one primitive per material; a point is doubled where normal, tangent, UV or colour differ. A mesh with weights hangs on the one skin, one without stands in the world. Polygons become fans.
Colours: COLOR_0 stays white, because glTF multiplies the picture with it; the layers of the document follow from COLOR_1 on, linear.
`properties['specular']` of a mesh, a JSON text {material: level, .5 the usual one}, becomes KHR_materials_specular: the document itself has no place for it.
Limits and measures: Docs/analysis/blender-free/15-hair-and-dress.md."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'panel'))
import hair_mesh  # noqa: E402

UP = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])                                # Z up to Y up
FLOAT, SHORT, LONG, BYTE = 5126, 5123, 5125, 5121
SAME = 1e4                                                                        # normals and tangents that agree to so many steps of 1 are one point
KIND = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}


class Refused(Exception):
    pass


def joints_of(scene, all_bones=False):
    """The bones that become joints, by their numbers in the document."""
    bones = scene.get('bones') or []
    held = {int(b) for m in scene['meshes'] if 'skin' in m for b in np.unique(np.asarray(m['skin']['bones'])[np.asarray(m['skin']['weights']) > 0])}
    kept = {i for i, b in enumerate(bones) if all_bones or b.get('deform', True) or b['name'] == 'root' or i in held}
    for i in sorted(kept):
        while bones[i]['parent'] >= 0:
            i = bones[i]['parent']
            kept.add(i)
    return sorted(kept)


def skeleton(scene, kept):
    """(nodes, exact rest frames turned to Y up, as inverse matrices) of the joints; a node stands in its parent."""
    bones, rest = scene['bones'], np.asarray(scene['rest'], float)[kept]
    u, _, v = np.linalg.svd(UP @ rest[:, :3, :3])                                 # exact rotations: delivery.cook_uzengine refuses a skin that is 4e-5 off one
    turn, place, at = u @ v, rest[:, :3, 3] @ UP.T, {old: i for i, old in enumerate(kept)}
    parent, nodes = [at.get(bones[old]['parent'], -1) for old in kept], []
    for i, old in enumerate(kept):
        above, off = (np.eye(3), place[i]) if parent[i] < 0 else (turn[parent[i]], place[i] - place[parent[i]])
        below = [k for k, p in enumerate(parent) if p == i]
        nodes.append({'name': bones[old]['name'], 'translation': (above.T @ off).tolist(), 'rotation': Rotation.from_matrix(above.T @ turn[i]).as_quat().tolist(), **({'children': below} if below else {})})
    bind = np.tile(np.eye(4), (len(kept), 1, 1))
    bind[:, :3, :3], bind[:, :3, 3] = turn.transpose(0, 2, 1), -np.einsum('nji,nj->ni', turn, place)
    return nodes, [i for i, p in enumerate(parent) if p < 0], bind


def held(skin, kept, bones, most, least):
    """Joints and weights of every point, the heaviest first, in rows of 4, 8 ... places; they add up to one."""
    many, bone, weight = np.diff(skin['offsets'].astype(np.int64)), skin['bones'].astype(np.int64), skin['weights'].astype(float)
    new = np.full(bones, -1)
    new[kept] = np.arange(len(kept))
    row = np.repeat(np.arange(len(many)), many)
    order = np.lexsort((-weight, row))
    col = np.arange(len(row)) - np.repeat(np.cumsum(many) - many, many)
    use = (col < (most or len(row) + 1)) & (weight[order] > 0) & (weight[order] >= least)
    row, col, order = row[use], col[use], order[use]
    wide = -(-(int(col.max(initial=0)) + 1) // 4) * 4
    joints, weights = np.zeros((2, len(many), wide))
    joints[row, col], weights[row, col] = new[bone[order]], weight[order]
    total = weights.sum(1, keepdims=True)
    if (total <= 0).any():
        raise Refused(f'{int((total <= 0).sum())} points without weight')
    return joints.astype(np.int64), weights / total


def linear(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def one_point(corner, rows):
    """The corners that stand for a point of the file, in the order in which they come, and the point of every corner."""
    mixed = np.zeros(len(corner), np.uint64)
    for key in (corner, *np.hstack(rows).T):                                      # one number for each corner in place of a sort over many columns
        mixed = (mixed ^ key.astype(np.int64).astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        mixed ^= mixed >> np.uint64(29)
    _, first, of = np.unique(mixed, return_index=True, return_inverse=True)
    order = np.argsort(first)
    place = np.empty(len(order), np.int64)
    place[order] = np.arange(len(order))
    return first[order], place[of.ravel()]


def fans(sizes):
    """The corners of the triangles of polygons, and the polygon of each triangle."""
    if (sizes == 3).all():
        return np.arange(int(sizes.sum())), np.arange(len(sizes))
    start, face = np.repeat(np.cumsum(sizes) - sizes, sizes - 2), np.repeat(np.arange(len(sizes)), sizes - 2)
    step = np.arange(len(start)) - np.repeat(np.cumsum(sizes - 2) - (sizes - 2), sizes - 2)
    return np.stack([start, start + step + 1, start + step + 2], 1).ravel(), face


class File:
    def __init__(self, scene, pictures):
        self.scene, self.folder, self.images = scene, pictures and Path(pictures), {}
        self.doc, self.blob = {'asset': {'version': '2.0', 'generator': 'Pipeline/scene/glb.py'}, 'accessors': [], 'bufferViews': [], 'buffers': [{}], 'nodes': [], 'meshes': []}, bytearray()
        self.adder = hair_mesh.Adder(self.doc, self.blob)

    def picture(self, name):
        path = (self.folder / name).resolve()
        if path not in self.images:
            if path.suffix.lower() not in KIND or not path.is_file():
                raise Refused(f'no picture {path}')
            view = self.adder.view(path.read_bytes())
            self.adder.doc.setdefault('samplers', [{'magFilter': 9729, 'minFilter': 9987}])
            image = self.adder.put('images', {'bufferView': view, 'mimeType': KIND[path.suffix.lower()], 'name': path.stem})
            self.images[path] = self.adder.put('textures', {'sampler': 0, 'source': image})
        return {'index': self.images[path]}

    def material(self, m, specular):
        out, pbr, wears = {'name': m['name']}, {}, lambda key: self.folder is not None and m.get(key)
        strength = m.get('emissive_factor', 0.) if m.get('emissive_map') or any(m.get('emissive_color', ())) else 0.
        if strength:
            if wears('emissive_map'):
                out['emissiveTexture'] = self.picture(m['emissive_map'])
            colour = np.ones(3) if m.get('emissive_map') else np.array(m['emissive_color'], float)
            if wears('emissive_map') or not m.get('emissive_map'):                # a glow whose picture is left out would light the whole mesh
                out['emissiveFactor'] = (colour * min(strength, 1.)).tolist()
                if strength > 1:
                    out['extensions'] = {'KHR_materials_emissive_strength': {'emissiveStrength': strength}}
        if wears('normal_map'):
            out['normalTexture'] = self.picture(m['normal_map'])
        if wears('orm_map'):
            out['occlusionTexture'] = pbr['metallicRoughnessTexture'] = self.picture(m['orm_map'])
        else:
            pbr.update(metallicFactor=m.get('metallic', 0.), roughnessFactor=m.get('roughness', .5))
        if wears('base_color_map'):
            pbr['baseColorTexture'] = self.picture(m['base_color_map'])
            if 'alpha_cutoff' in m:
                out.update(alphaMode='MASK', alphaCutoff=m['alpha_cutoff'])
        else:
            pbr['baseColorFactor'] = [*m.get('base_color', (.8, .8, .8)), 1]
        if m.get('two_sided'):
            out['doubleSided'] = True
        if specular != .5:
            shine = {'specularFactor': 2 * specular} if specular < .5 else {'specularColorFactor': [2 * specular] * 3}
            out.setdefault('extensions', {})['KHR_materials_specular'] = shine
        for name in out.get('extensions', ()):
            if name not in self.doc.setdefault('extensionsUsed', []):
                self.doc['extensionsUsed'].append(name)
        return {**out, 'pbrMetallicRoughness': pbr}

    def mesh(self, mesh, kept, most, least):
        """Its number, and how many points and triangles it has."""
        co, corners = np.asarray(mesh['positions'], float) @ UP.T, np.asarray(mesh['corners']).astype(np.int64)
        sizes = np.asarray(mesh.get('face_sizes', np.full(len(corners) // 3, 3))).astype(np.int64)
        if len(corners) and (corners.min() < 0 or corners.max() >= len(co)):
            raise Refused(f'{mesh["name"]}: a corner that names no point')
        normals = np.asarray(mesh['corner_normals']) if 'corner_normals' in mesh else np.asarray(mesh['vertex_normals'])[corners] if 'vertex_normals' in mesh else None
        tangents = mesh.get('corner_tangents')
        columns = {}
        if normals is not None:
            columns['NORMAL'] = (normals @ UP.T, 'VEC3', FLOAT, '<f4', {})
        if tangents is not None:
            columns['TANGENT'] = (np.c_[tangents[:, :3] @ UP.T, tangents[:, 3]], 'VEC4', FLOAT, '<f4', {})
        for k, layer in enumerate(mesh.get('uv', ())):
            columns[f'TEXCOORD_{k}'] = (layer['values'] * (1., -1.) + (0., 1.), 'VEC2', FLOAT, '<f4', {})
        layers = mesh.get('colors', ())
        if len(layers):
            columns['COLOR_0'] = (np.full((len(corners), 4), 255), 'VEC4', BYTE, '<u1', {'normalized': True})
        for k, layer in enumerate(layers, 1):
            values = np.clip(np.asarray(layer['values'], float), 0, 1)
            columns[f'COLOR_{k}'] = (np.round(np.c_[linear(values[:, :3]), values[:, 3]] * 65535), 'VEC4', SHORT, '<u2', {'normalized': True})
        if not all(np.isfinite(c[0]).all() for c in columns.values()) or not np.isfinite(co).all():
            raise Refused(f'{mesh["name"]}: a number that is not finite')
        rows = [np.round(a * (SAME if n in ('NORMAL', 'TANGENT') else 1 << 24 if n.startswith('TEX') else 1)) for n, (a, *_) in columns.items()] or [np.zeros((len(corners), 1))]
        skin = held(mesh['skin'], kept, len(self.scene['bones']), most, least) if 'skin' in mesh else None

        triangles, face = fans(sizes)
        slot = np.asarray(mesh['face_materials'])[face] if len(mesh.get('materials', ())) else np.zeros(len(face), int)
        slots, primitives, points = mesh.get('materials') or [None], [], 0
        for k, material in enumerate(slots):
            used = triangles.reshape(-1, 3)[slot == k].ravel()
            if not len(used):
                continue
            first, index = one_point(corners[used], [r[used] for r in rows])
            first = used[first]
            here = co[corners[first]].astype('<f4')
            drawn = {'POSITION': self.adder.accessor(here, 'VEC3', FLOAT, min=here.min(0).tolist(), max=here.max(0).tolist())}
            for name, (values, kind, component, stored, more) in columns.items():
                drawn[name] = self.adder.accessor(values[first].astype(stored), kind, component, **more)
            if skin:
                few = len(kept) <= 256
                for s in range(skin[0].shape[1] // 4):
                    part = [a[corners[first], 4 * s:4 * s + 4] for a in skin]
                    if s and not part[1].any():
                        break
                    drawn[f'JOINTS_{s}'] = self.adder.accessor(part[0].astype('<u1' if few else '<u2'), 'VEC4', BYTE if few else SHORT)
                    drawn[f'WEIGHTS_{s}'] = self.adder.accessor(part[1].astype('<f4'), 'VEC4', FLOAT)
            small = len(first) < 65535
            primitives.append({'attributes': drawn, 'indices': self.adder.accessor(index.astype('<u2' if small else '<u4'), 'SCALAR', SHORT if small else LONG, index=True), **({} if material is None else {'material': material})})
            points += len(first)
        return self.adder.put('meshes', {'name': mesh['name'], 'primitives': primitives}), points, len(face)


def write(scene, out, pictures=None, all_bones=False, most=None, least=0):
    """Writes OUT; {'bones', 'vertices', 'triangles'} of what is in it."""
    file, kept, told = File(scene, pictures), joints_of(scene, all_bones), {'vertices': 0, 'triangles': 0}
    doc, tops = file.doc, []
    shine = {}
    for mesh in scene['meshes']:
        shine.update(json.loads(mesh.get('properties', {}).get('specular', '{}')))
    if scene.get('materials'):
        doc['materials'] = [file.material(m, shine.get(m['name'], .5)) for m in scene['materials']]
    if kept:
        doc['nodes'], roots, bind = skeleton(scene, kept)
    hangs = []
    for mesh in scene['meshes']:
        number, points, triangles = file.mesh(mesh, kept, most, least)
        told['vertices'] += points
        told['triangles'] += triangles
        skinned = 'skin' in mesh
        (hangs if skinned else tops).append(len(doc['nodes']))
        doc['nodes'].append({'name': mesh.get('node', mesh['name']), 'mesh': number, **({'skin': 0} if skinned else {})})
    if kept:
        doc['skins'] = [{'name': 'Armature', 'joints': list(range(len(kept))), 'inverseBindMatrices': file.adder.accessor(bind.transpose(0, 2, 1).astype('<f4'), 'MAT4', FLOAT)}]
        del doc['bufferViews'][-1]['target']                                      # matrices are no vertices
        tops.append(len(doc['nodes']))
        doc['nodes'].append({'name': 'Armature', 'children': [*roots, *hangs]})
    doc.update(scene=0, scenes=[{'name': 'Scene', 'nodes': tops}])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    hair_mesh.write(Path(out), doc, file.blob)
    return {'bones': len(kept), **told}


def matrix_of(node):
    if 'matrix' in node:
        return np.array(node['matrix'], float).reshape(4, 4).T
    m = np.eye(4)
    m[:3, :3] = Rotation.from_quat(node.get('rotation', (0, 0, 0, 1))).as_matrix() * node.get('scale', (1, 1, 1))
    m[:3, 3] = node.get('translation', (0, 0, 0))
    return m


def picture_of(doc, blob, texture, folder):
    number = doc['textures'][texture['index']]['source']
    image = doc['images'][number]
    end = {'image/png': '.png', 'image/jpeg': '.jpg'}.get(image.get('mimeType'))
    if 'bufferView' not in image or not end:
        raise Refused(f'picture {number} is outside the file or neither PNG nor JPEG')
    view = doc['bufferViews'][image['bufferView']]
    at = view.get('byteOffset', 0)
    (folder / f'{number:02d}{end}').write_bytes(blob[at:at + view['byteLength']])
    return f'{number:02d}{end}'


def weighed(folder, name, roughness, metallic):
    """The roughness and metal map with the factors of its material in it: glTF multiplies them, the document takes the map alone."""
    if roughness == metallic == 1:
        return name
    from PIL import Image
    with Image.open(folder / name) as picture:
        r, g, b = picture.convert('RGB').split()
    out = f'{Path(name).stem}-r{roughness:g}-m{metallic:g}.png'
    Image.merge('RGB', (r, *(c.point([round(v * f) for v in range(256)]) for c, f in ((g, roughness), (b, metallic))))).save(folder / out)
    return out


def material_of(doc, blob, m, number, folder):
    pbr, glow = m.get('pbrMetallicRoughness', {}), m.get('emissiveFactor', (0, 0, 0))
    out = {'name': m.get('name', f'Material{number}'), 'base_color': list(pbr.get('baseColorFactor', (1, 1, 1, 1))[:3]), 'roughness': pbr.get('roughnessFactor', 1.), 'metallic': pbr.get('metallicFactor', 1.)}
    if any(glow):
        out.update(emissive_color=list(glow), emissive_factor=m.get('extensions', {}).get('KHR_materials_emissive_strength', {}).get('emissiveStrength', 1.))
    for key, texture in (('base_color_map', pbr.get('baseColorTexture')), ('orm_map', pbr.get('metallicRoughnessTexture')), ('normal_map', m.get('normalTexture')), ('emissive_map', m.get('emissiveTexture'))):
        if texture:
            out[key] = picture_of(doc, blob, texture, folder)
    if 'orm_map' in out:
        out['orm_map'] = weighed(folder, out['orm_map'], out['roughness'], out['metallic'])
    if m.get('alphaMode', 'OPAQUE') != 'OPAQUE':
        out['alpha_cutoff'] = m.get('alphaCutoff', .5)
    if m.get('doubleSided'):
        out['two_sided'] = True
    return out


def mesh_of(doc, blob, node, worlds, world, bare):
    """One mesh of the document for a node: its primitives in a row, at their place in the world; with a skin, in the pose in which its joints stand.
    `bare`: the number of the material for primitives that name none."""
    source = doc['meshes'][node['mesh']]
    world = np.eye(4) if 'skin' in node else world                                # glTF: the joints alone place a mesh with a skin
    linear = world[:3, :3]
    slots = list(dict.fromkeys(p.get('material', bare) for p in source['primitives']))
    points, corners, faces, first = [], [], [], 0
    for p in source['primitives']:
        have = {k: hair_mesh.values(doc, blob, v) for k, v in p['attributes'].items() if k in ('POSITION', 'NORMAL') or k.startswith(('TEXCOORD_', 'JOINTS_', 'WEIGHTS_'))}
        count = len(have['POSITION'])
        c = np.asarray(hair_mesh.values(doc, blob, p['indices']) if 'indices' in p else np.arange(count)).astype(np.int64).reshape(-1, 3)
        c = c[:, ::-1] if np.linalg.det(linear) < 0 else c                        # a mirrored node turns its faces round
        points.append(have)
        corners.append((c + first).ravel())
        faces.append(np.full(len(c), slots.index(p.get('material', bare)), np.uint32))
        first += count
    corners = np.concatenate(corners)

    def layer(key):
        return np.vstack([h[key] for h in points]).astype(float) if all(key in h for h in points) else None

    positions, normals = layer('POSITION'), layer('NORMAL')
    if 'skin' in node:
        skin = doc['skins'][node['skin']]
        rest = hair_mesh.values(doc, blob, skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1) if 'inverseBindMatrices' in skin else np.eye(4)
        moved = np.array([worlds[j] for j in skin['joints']]) @ rest
        by = np.zeros((len(positions), 4, 4))
        for k in range(8):
            if layer(f'JOINTS_{k}') is not None:
                for n in range(4):
                    by += layer(f'WEIGHTS_{k}')[:, n, None, None] * moved[layer(f'JOINTS_{k}')[:, n].astype(int)]
        positions = np.einsum('nij,nj->ni', by[:, :3], np.c_[positions, np.ones(len(positions))])
        normals = None if normals is None else np.einsum('nij,nj->ni', by[:, :3, :3], normals)
    name = node.get('name', source.get('name', 'Mesh'))
    out = {'name': source.get('name', name), 'node': name, 'positions': (positions @ linear.T + world[:3, 3]) @ UP, 'corners': corners.astype(np.uint32),
           'face_sizes': np.full(len(corners) // 3, 3, np.uint32), 'materials': slots, 'face_materials': np.concatenate(faces)}
    if normals is not None:
        normals = normals @ np.linalg.inv(linear) @ UP
        out['corner_normals'] = (normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None])[corners]
    maps = [(k, layer(f'TEXCOORD_{k}')) for k in range(8)]
    maps = [{'name': f'UVMap{k or ""}', 'values': (uv * (1., -1.) + (0., 1.))[corners]} for k, uv in maps if uv is not None]
    return {**out, 'uv': maps} if maps else out


def read(path, folder):
    """A GLB of triangles as it stands, as a scene document without bones: a skin in the pose of its nodes, clips not looked at. Its pictures are written into `folder`, from which the document names them.
    Refused, never guessed: shape keys, lines and points, sparse numbers, pictures outside the file, extensions that the file requires (compression)."""
    path, folder = Path(path), Path(folder)
    doc, blob = hair_mesh.read(path)
    primitives = [p for m in doc.get('meshes', ()) for p in m['primitives']]
    for what, there in (('shape keys', any(p.get('targets') for p in primitives)), ('lines or points', any(p.get('mode', 4) != 4 for p in primitives)),
                        ('sparse numbers', any('sparse' in a for a in doc.get('accessors', ()))), (f'extensions {doc.get("extensionsRequired")}', doc.get('extensionsRequired'))):
        if there:
            raise Refused(f'{path.name} has {what}: only triangles are read')
    folder.mkdir(parents=True, exist_ok=True)
    materials = [material_of(doc, blob, m, k, folder) for k, m in enumerate(doc.get('materials', ()))]
    if any('material' not in p for p in primitives):
        materials.append({'name': 'None', 'base_color': [1., 1., 1.], 'roughness': 1., 'metallic': 1.})
    worlds, line = {}, [(n, np.eye(4)) for n in doc['scenes'][doc.get('scene', 0)]['nodes']]
    while line:
        number, above = line.pop(0)
        node = doc['nodes'][number]
        worlds[number] = above @ matrix_of(node)
        line += [(child, worlds[number]) for child in node.get('children', ())]
    meshes = [mesh_of(doc, blob, doc['nodes'][n], worlds, world, len(doc.get('materials', ()))) for n, world in worlds.items() if 'mesh' in doc['nodes'][n]]
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': path.stem, 'materials': materials, 'bones': [], 'meshes': meshes, 'clips': []}
