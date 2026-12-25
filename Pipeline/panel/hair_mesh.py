"""The strands of a groom inside the preview of a creature, so that UzCatalog shows the fur on the model and in the clips.

  add(GLB, STRANDS.npz, BASECOLOR, tint={group: factor}, share=1.0, wide=1.0)

STRANDS is the lod0.npz of Docs/Creatures/Animals/Farm-Animals/groom/levels.py: co and radius of the points (metres, frame of the low, Z up), offset of the strands,
group, groups, root_uv. Every strand becomes a flat ribbon turned by a random angle about itself, seen from both sides, that ends in a point. It moves with the skin
under its root (the same four bones and weights) and has the painted colour there times the tint of its group, as the engine does. The place of the hair on the
body is found by the UV of the roots: a rig may stand some centimetres away from the low. The viewer draws it like any other mesh; its light is not touched.
Two more arrays are optional, for long hair: normal, a direction for each point that the light takes in place of that of the
skin under the root, so that a lock looks round; shade, a factor for each strand, so that the ones that lie deep are darker. A third one, surface, is its roughness and
its share of coloured shine: the shine of dark hair is brown, the plain one of the viewer makes it grey."""
import io
import json
import struct

import numpy as np

JSON, BIN = 0x4E4F534A, 0x004E4942
NUMBER = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
ROOT_SHADE, TIP_SHADE = .62, 1.06      # of the painted colour: the root lies in the shade of the coat
OFF_THE_SKIN = .02                     # metres: roots that lie further away on the middle strand belong to another mesh


def read(path):
    data = path.read_bytes()
    magic, _version, _length = struct.unpack_from('<4sII', data)
    size, kind = struct.unpack_from('<II', data, 12)
    if magic != b'glTF' or kind != JSON:
        raise ValueError(f'{path.name} is no GLB')
    doc, at = json.loads(data[20:20 + size]), 20 + size
    size, kind = struct.unpack_from('<II', data, at)
    if kind != BIN:
        raise ValueError(f'{path.name} has no data of its own')
    return doc, bytearray(data[at + 8:at + 8 + size])


def write(path, doc, blob):
    doc['buffers'][0]['byteLength'] = len(blob)
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    blob = bytes(blob) + b'\0' * (-len(blob) % 4)
    path.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)) + struct.pack('<II', len(text), JSON) + text
                     + struct.pack('<II', len(blob), BIN) + blob)


def values(doc, blob, at):
    """One accessor as an array, normalized whole numbers as fractions."""
    a = doc['accessors'][at]
    view, dtype, width = doc['bufferViews'][a['bufferView']], np.dtype('<' + NUMBER[a['componentType']]), WIDTH[a['type']]
    start, step = view.get('byteOffset', 0) + a.get('byteOffset', 0), view.get('byteStride') or dtype.itemsize * width
    out = np.ndarray((a['count'], width), dtype, blob, start, (step, dtype.itemsize)).copy()
    return out / np.float32(np.iinfo(dtype).max) if a.get('normalized') and dtype.kind == 'u' else out


class Adder:
    def __init__(self, doc, blob):
        self.doc, self.blob = doc, blob

    def view(self, data, target=None):
        self.blob += b'\0' * (-len(self.blob) % 4)
        self.doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.blob), 'byteLength': len(data), **({'target': target} if target else {})})
        self.blob += data
        return len(self.doc['bufferViews']) - 1

    def accessor(self, array, kind, component, index=False, **more):
        self.doc['accessors'].append({'bufferView': self.view(array.tobytes(), 34963 if index else 34962), 'componentType': component, 'count': len(array),
                                      'type': kind, **more})
        return len(self.doc['accessors']) - 1

    def put(self, name, item):
        self.doc.setdefault(name, []).append(item)
        return len(self.doc[name]) - 1


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def body(doc, blob):
    """The part of the model with the most corners, with its skin: (number of its node, position, normal, uv, joints, weights)."""
    found = []
    for i, node in enumerate(doc['nodes']):
        for p in doc['meshes'][node['mesh']]['primitives'] if 'mesh' in node else ():
            found.append((doc['accessors'][p['attributes']['POSITION']]['count'], i, p['attributes']))
    _count, i, at = max(found, key=lambda f: f[0])
    get = lambda name: values(doc, blob, at[name]) if name in at else None
    return i, get('POSITION'), get('NORMAL'), get('TEXCOORD_0'), get('JOINTS_0'), get('WEIGHTS_0')


def chosen(strands, share, wide):
    """An even share of the strands: (index of their points, strand of each point, place 0..1 along it, points of each, their numbers, radius)."""
    offset = strands['offset']
    count = np.diff(offset)
    keep = np.random.default_rng(7).permutation(len(count))[:max(1, round(len(count) * share))]
    keep = np.sort(keep[count[keep] > 1])
    size = count[keep]
    first = np.r_[0, np.cumsum(size)[:-1]]
    strand = np.repeat(np.arange(len(keep)), size)
    step = np.arange(size.sum()) - first[strand]
    return offset[keep][strand] + step, strand, step / (size[strand] - 1), size, keep, strands['radius'] * wide


def ribbons(co, strand, along, size, radius, normal, own=None):
    """Corners, normals and faces of the ribbons; `normal` is that of the skin at each root, `own` one for each point of the hair, for the light alone."""
    first = np.r_[0, np.cumsum(size)[:-1]]
    last = first + size - 1
    before, after = np.maximum(np.arange(len(co)) - 1, first[strand]), np.minimum(np.arange(len(co)) + 1, last[strand])
    way = unit(co[after] - co[before])
    n = normal[strand]
    side = np.cross(way, n)
    weak = np.linalg.norm(side, axis=1) < .1                               # a hair that stands straight up has no side of its own
    side[weak] = np.cross(way[weak], [.31, .87, .38])
    side = unit(side)
    turn = np.random.default_rng(3).uniform(-np.pi / 2, np.pi / 2, len(size))[strand, None]
    side = side * np.cos(turn) + np.cross(way, side) * np.sin(turn)        # else the outline, where hair is seen from its edge, would have none
    half = (radius * (1 - along ** 3))[:, None] * side
    corner = np.stack((co - half, co + half), 1).reshape(-1, 3)
    n = n if own is None else own
    light = unit(n - .7 * way * (way * n).sum(1, keepdims=True))           # lit like the coat it grows from, not like a leaf
    a = np.flatnonzero(np.arange(len(co)) < last[strand]) * 2
    face = np.stack((a, a + 1, a + 2, a + 2, a + 1, a + 3), 1).reshape(-1, 3)
    face = face[~np.isin(face[:, 2], last * 2 + 1)]                        # the tip is one point: its second face would be empty
    return corner, np.repeat(light, 2, 0), np.concatenate((face, face[:, ::-1]))      # both sides, each with the light of the coat


def colours(picture, uv, tint):
    """A small picture with two texels for each strand, root and tip, and where they are: (PNG, uv of the roots, uv of the tips)."""
    from PIL import Image
    with Image.open(picture) as im:
        px = np.asarray(im.convert('RGB'))
    h, w = px.shape[:2]
    at = np.clip((uv % 1) * (w, h), 0, (w - 1, h - 1)).astype(int)
    c = px[at[:, 1], at[:, 0]] / 255.
    linear = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * tint[:, None]
    wide = int(np.ceil(np.sqrt(len(uv) / 2)))
    high = int(np.ceil(len(uv) / wide)) * 2
    out = np.zeros((high, wide, 3))
    place = np.empty(len(uv), int)
    place[np.lexsort((linear.sum(1), tint))] = np.arange(len(uv))          # neighbours are alike: the small levels of the picture mix them
    col, row = place % wide, place // wide * 2
    for r, shade in ((row, ROOT_SHADE), (row + 1, TIP_SHADE)):
        out[r, col] = linear * shade
    out = np.clip(out, 0, 1)
    srgb = np.where(out <= .0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - .055)
    file = io.BytesIO()
    Image.fromarray(np.round(srgb * 255).astype('u1')).save(file, 'PNG')
    uv0 = np.stack(((col + .5) / wide, (row + .5) / high), 1)
    return file.getvalue(), uv0, uv0 + (0, 1 / high)


def add(path, strands, picture, tint=None, share=1.0, wide=1.0):
    """Puts the hair into the GLB. ValueError when the roots do not lie on its body."""
    from scipy.spatial import cKDTree
    doc, blob = read(path)
    at_node, position, normal, uv, joints, weights = body(doc, blob)
    node = doc['nodes'][at_node]
    with np.load(strands) as z:
        s = {k: z[k] for k in ('co', 'radius', 'offset', 'group', 'groups', 'root_uv', 'normal', 'shade', 'surface') if k in z}
    point, strand, along, size, keep, radius = chosen(s, share, wide)
    co = s['co'][point].astype('f8')[:, [0, 2, 1]] * (1, 1, -1)             # Z up to Y up
    root, root_uv = co[along == 0], s['root_uv'][keep] * (1, -1) + (0, 1)
    if uv is None:
        raise ValueError('the model has no UV')
    apart, near = cKDTree(uv).query(root_uv)
    sure = apart <= np.median(apart)
    shift = np.median(position[near[sure]] - root[sure], 0)
    co, root = co + shift, root + shift
    away, near = cKDTree(position).query(root)
    if np.median(away) > OFF_THE_SKIN:
        raise ValueError(f'the hair lies {np.median(away) * 100:.1f} cm off the skin: it belongs to another mesh')
    own = unit(s['normal'][point].astype('f8')[:, [0, 2, 1]] * (1, 1, -1)) if 'normal' in s else None
    corner, light, face = ribbons(co, strand, along, size, radius[point], unit(normal[near].astype('f8')), own)
    names = [str(g) for g in s['groups']]
    factor = np.array([(tint or {}).get(n, 1.) for n in names])[s['group'][keep]] * (s['shade'][keep] if 'shade' in s else 1)
    png, uv0, uv1 = colours(picture, root_uv, factor)
    where = np.repeat(uv0[strand] + (uv1 - uv0)[strand] * along[:, None], 2, 0)

    add_ = Adder(doc, blob)
    corner = corner.astype('<f4')
    at = {'POSITION': add_.accessor(corner, 'VEC3', 5126, min=corner.min(0).tolist(), max=corner.max(0).tolist()),
          'NORMAL': add_.accessor(light.astype('<f4'), 'VEC3', 5126), 'TEXCOORD_0': add_.accessor(where.astype('<f4'), 'VEC2', 5126)}
    if joints is not None:
        bone = np.repeat(near[strand], 2)
        at['JOINTS_0'] = add_.accessor(joints[bone].astype('<u2'), 'VEC4', 5123)
        at['WEIGHTS_0'] = add_.accessor(weights[bone].astype('<f4'), 'VEC4', 5126)
    rough, shine = (round(float(v), 3) for v in s.get('surface', (.62, 0)))
    image = add_.put('images', {'bufferView': add_.view(png), 'mimeType': 'image/png', 'name': 'hair'})
    texture = add_.put('textures', {'source': image})
    material = add_.put('materials', {'name': 'Hair', 'pbrMetallicRoughness': {'baseColorTexture': {'index': texture}, 'metallicFactor': shine, 'roughnessFactor': rough}})
    index = add_.accessor(face.astype('<u4').ravel(), 'SCALAR', 5125, index=True)
    mesh = add_.put('meshes', {'name': 'Hair', 'primitives': [{'attributes': at, 'indices': index, 'material': material}]})
    own = add_.put('nodes', {'name': 'Hair', 'mesh': mesh, **{k: node[k] for k in ('skin', 'translation', 'rotation', 'scale', 'matrix') if k in node}})
    parent = next((n for n in doc['nodes'] if at_node in n.get('children', [])), None)
    (parent['children'] if parent else doc['scenes'][doc.get('scene', 0)]['nodes']).append(own)
    write(path, doc, blob)
    return {'strands': len(keep), 'triangles': len(face) // 2, 'shift_m': [round(float(v), 4) for v in shift], 'off_the_skin_mm': round(float(np.median(away)) * 1000, 2)}
