"""The strands of a groom inside the preview of a creature, so that UzCatalog shows the fur on the model and in the clips.

  add(GLB, STRANDS.npz, BASECOLOR, tint={group: factor}, share=1.0, wide=1.0)

STRANDS is the lod0.npz of Docs/Creatures/Animals/Farm-Animals/groom/levels.py: co and radius of the points (metres, frame of the low, Z up), offset of the strands,
group, groups, root_uv. Every strand becomes a flat ribbon turned by a random angle about itself, seen from both sides, that ends in a point. It moves with the skin
under its root (the same four bones and weights) and has the painted colour there times the tint of its group, as the engine does. The place of the hair on the
body is found by the UV of the roots: a rig may stand some centimetres away from the low. The viewer draws it like any other mesh; its light is not touched.
Two more arrays are optional, for long hair: normal, a direction for each point that the light takes in place of that of the
skin under the root, so that a lock looks round; shade, a factor for each strand, so that the ones that lie deep are darker. A third one, surface, is its roughness and
its share of coloured shine: the shine of dark hair is brown, the plain one of the viewer makes it grey. A fourth one, look = 'hair' (the players only), asks for the hair material of the viewer
(Toolbox/catalog/src/hair.hlsli): the mesh then also says which way each hair goes, from root to tip. Without it every byte stays as it was. A fifth one, under, is the
colour below each root (three bytes), read in place of the picture: the hair keeps its colour when the skin gets another sheet.
For a horse (the War Horse, 2026-12-25) more: joints, weights and bones, as in the cards (card_mesh.py): the bones each point moves with, in place of those of the skin under its root, for a mane that swings and
for short hair that keeps to the skin under its tip; sheet_uv (strands, 2, 2), the places of its root and of its tip in the picture of the hair cards (`sheet`, from the top left): strands and cards then have
the same colour. name: the mesh and its material, so that the layers of a coat are told apart."""
import io
import json
import struct

import numpy as np

JSON, BIN = 0x4E4F534A, 0x004E4942
NUMBER = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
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

    def view(self, data, target=None, stride=None):
        self.blob += b'\0' * (-len(self.blob) % 4)
        self.doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.blob), 'byteLength': len(data), **({'target': target} if target else {}), **({'byteStride': stride} if stride else {})})
        self.blob += data
        return len(self.doc['bufferViews']) - 1

    def accessor(self, array, kind, component, index=False, **more):
        self.doc['accessors'].append({'bufferView': self.view(array.tobytes(), 34963 if index else 34962), 'componentType': component, 'count': len(array),
                                      'type': kind, **more})
        return len(self.doc['accessors']) - 1

    def small(self, array, kind):
        """Fractions of one byte (-1 to 1, VEC3 with a byte of room, or VEC4) or, for a VEC2 of 0 to 1, of two bytes: a third of the room."""
        if kind == 'VEC2':
            return self.accessor(np.round(np.clip(array, 0, 1) * 65535).astype('<u2'), kind, 5123, normalized=True)
        whole = np.zeros((len(array), 4), 'i1')
        whole[:, :array.shape[1]] = np.round(np.clip(array, -1, 1) * 127)
        self.doc['accessors'].append({'bufferView': self.view(whole.tobytes(), 34962, 4), 'componentType': 5120, 'count': len(array), 'type': kind, 'normalized': True})
        return len(self.doc['accessors']) - 1

    def put(self, name, item):
        self.doc.setdefault(name, []).append(item)
        return len(self.doc[name]) - 1


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def body(doc, blob):
    """The part of the model with the most corners, with its skin: (number of its node, position, normal, uv, joints, weights). A player's skin may lie on several sheets (body, head):
    then all the parts of that node whose material is skin, one after the other."""
    skin = {k for k, m in enumerate(doc.get('materials', [])) if m.get('extras', {}).get('skin')}
    hair = {k for k, m in enumerate(doc.get('materials', [])) if m.get('extras', {}).get('hair')}      # a layer that is on it already may have more corners than the body
    found = []
    for i, node in enumerate(doc['nodes']):
        for p in doc['meshes'][node['mesh']]['primitives'] if 'mesh' in node else ():
            if p.get('material') in hair:
                continue
            found.append((doc['accessors'][p['attributes']['POSITION']]['count'], i, p['attributes'], p.get('material') in skin))
    largest = max(found, key=lambda f: f[0])
    i = largest[1]
    parts = [f[2] for f in found if f[1] == i and f[3]] if largest[3] else [largest[2]]
    get = lambda name: np.concatenate([values(doc, blob, at[name]) for at in parts]) if all(name in at for at in parts) else None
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


def ways(co, strand, size):
    """The way of the hair at each of its points, from root to tip."""
    first = np.r_[0, np.cumsum(size)[:-1]]
    last = first + size - 1
    return unit(co[np.minimum(np.arange(len(co)) + 1, last[strand])] - co[np.maximum(np.arange(len(co)) - 1, first[strand])])


def ribbons(co, strand, along, size, radius, normal, own=None):
    """Corners, normals and faces of the ribbons; `normal` is that of the skin at each root, `own` one for each point of the hair, for the light alone."""
    first = np.r_[0, np.cumsum(size)[:-1]]
    last = first + size - 1
    way = ways(co, strand, size)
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


def colours(picture, uv, tint, under=None, ends=None):
    """A small picture with two texels for each strand, root and tip, and where they are: (PNG, uv of the roots, uv of the tips).
    tint: three factors (red, green, blue, linear) for each strand. under: the colour below each root, when the groom brings it, in place of the picture.
    ends (strands, 2, 2): the places of root and tip in a picture that has both; no shade is added to them."""
    from PIL import Image

    def read_at(uv):
        at = np.clip((uv % 1) * (w, h), 0, (w - 1, h - 1)).astype(int)
        return px[at[:, 1], at[:, 0]]

    def linear_of(under):
        c = under / 255.
        return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * tint
    if under is None:
        with Image.open(picture) as im:
            px = np.asarray(im.convert('RGB'))
        h, w = px.shape[:2]
    if ends is None:
        linear = linear_of(read_at(uv) if under is None else under)
        both = linear * ROOT_SHADE, linear * TIP_SHADE
    else:
        both = linear_of(read_at(ends[:, 0])), linear_of(read_at(ends[:, 1]))
        linear = both[0] + both[1]
    wide = int(np.ceil(np.sqrt(len(uv) / 2)))
    high = int(np.ceil(len(uv) / wide)) * 2
    out = np.zeros((high, wide, 3))
    place = np.empty(len(uv), int)
    place[np.lexsort((linear.sum(1), tint.sum(1)))] = np.arange(len(uv))          # neighbours are alike: the small levels of the picture mix them
    col, row = place % wide, place // wide * 2
    for r, colour in ((row, both[0]), (row + 1, both[1])):
        out[r, col] = colour
    out = np.clip(out, 0, 1)
    srgb = np.where(out <= .0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - .055)
    file = io.BytesIO()
    Image.fromarray(np.round(srgb * 255).astype('u1')).save(file, 'PNG')
    uv0 = np.stack(((col + .5) / wide, (row + .5) / high), 1)
    return file.getvalue(), uv0, uv0 + (0, 1 / high)


def add(path, strands, picture, tint=None, share=1.0, wide=1.0, sheet=None, name='Hair'):
    """Puts the hair into the GLB. ValueError when the roots do not lie on its body, or a bone of the hair is not in its skeleton."""
    from scipy.spatial import cKDTree
    doc, blob = read(path)
    at_node, position, normal, uv, joints, weights = body(doc, blob)
    node = doc['nodes'][at_node]
    with np.load(strands) as z:
        s = {k: z[k] for k in ('co', 'radius', 'offset', 'group', 'groups', 'root_uv', 'normal', 'shade', 'surface', 'look', 'under', 'joints', 'weights', 'bones', 'sheet_uv')
             if k in z}
    point, strand, along, size, keep, radius = chosen(s, share, wide)
    co = s['co'][point].astype('f8')[:, [0, 2, 1]] * (1, 1, -1)             # Z up to Y up
    root, root_uv = co[along == 0], s['root_uv'][keep] * (1, -1) + (0, 1)
    if uv is None:
        raise ValueError('the model has no UV')
    apart, near = cKDTree(uv).query(root_uv)
    sure = apart <= np.median(apart)
    skin, move = cKDTree(position), position[near] - root
    shift = np.median(move[sure], 0)
    away, near = skin.query(root + shift)
    if np.median(away) > OFF_THE_SKIN:                                      # a part of the body has gone to a sheet of its own and its roots name the old one: the shift that most roots agree on
        kinds, which, count = np.unique(np.round(move / .02), axis=0, return_inverse=True, return_counts=True)
        shift = np.median(move[np.abs(move - kinds[count.argmax()] * .02).max(1) < .03], 0)
        away, near = skin.query(root + shift)
    co, root = co + shift, root + shift
    if np.median(away) > OFF_THE_SKIN:
        raise ValueError(f'the hair lies {np.median(away) * 100:.1f} cm off the skin: it belongs to another mesh')
    own = unit(s['normal'][point].astype('f8')[:, [0, 2, 1]] * (1, 1, -1)) if 'normal' in s else None
    corner, light, face = ribbons(co, strand, along, size, radius[point], unit(normal[near].astype('f8')), own)
    factor = np.array([np.broadcast_to((tint or {}).get(str(n), 1.), 3) for n in s['groups']], float)[s['group'][keep]]   # one number, or one each for red, green and blue: hair that is not of the hue of the skin
    if 'shade' in s:
        factor = factor * s['shade'][keep][:, None]
    by_sheet = sheet is not None and 'sheet_uv' in s
    png, uv0, uv1 = colours(sheet if by_sheet else picture, root_uv, factor, s['under'][keep] if 'under' in s and not by_sheet else None, s['sheet_uv'][keep] if by_sheet else None)
    where = np.repeat(uv0[strand] + (uv1 - uv0)[strand] * along[:, None], 2, 0)

    add_ = Adder(doc, blob)
    corner = corner.astype('<f4')
    as_hair, whole_coat = str(s.get('look', '')) == 'hair', 'bones' in s     # a whole coat has millions of corners: small numbers, and each face once, seen from both sides
    at = {'POSITION': add_.accessor(corner, 'VEC3', 5126, min=corner.min(0).tolist(), max=corner.max(0).tolist()),
          'NORMAL': add_.small(light, 'VEC3') if whole_coat else add_.accessor(light.astype('<f4'), 'VEC3', 5126),
          'TEXCOORD_0': add_.small(where, 'VEC2') if whole_coat else add_.accessor(where.astype('<f4'), 'VEC2', 5126)}
    one_face = whole_coat and as_hair                                        # the hair material lights both sides alike; the plain one turns the light of a back side round, so there both faces stay
    if one_face:
        face = face[:len(face) // 2]
    if as_hair:
        way = np.repeat(ways(co, strand, size), 2, 0)
        way = np.c_[way, np.ones(len(way))]
        at['TANGENT'] = add_.small(way, 'VEC4') if whole_coat else add_.accessor(way.astype('<f4'), 'VEC4', 5126)
    if joints is not None and 'bones' in s:
        order = [doc['nodes'][j]['name'] for j in doc['skins'][node['skin']]['joints']]
        used, own_w = s['joints'][point], s['weights'][point]
        lost = [str(s['bones'][i]) for i in np.unique(used[own_w > 0]) if str(s['bones'][i]) not in order]
        if lost:
            raise ValueError(f'bones of the hair that the model does not have: {lost[:5]}')
        number = np.array([order.index(str(b)) if str(b) in order else 0 for b in s['bones']])
        byte = np.floor(own_w / own_w.sum(1, keepdims=True) * 255 + .5).astype(int)
        byte[np.arange(len(byte)), byte.argmax(1)] += 255 - byte.sum(1)           # 255 in all, or the hair shrinks toward the origin
        at['JOINTS_0'] = add_.accessor(np.repeat(np.where(own_w > 0, number[used], 0), 2, 0).astype('<u2'), 'VEC4', 5123)
        at['WEIGHTS_0'] = add_.accessor(np.repeat(byte, 2, 0).astype('u1'), 'VEC4', 5121, normalized=True)
    elif joints is not None:
        bone = np.repeat(near[strand], 2)
        at['JOINTS_0'] = add_.accessor(joints[bone].astype('<u2'), 'VEC4', 5123)
        at['WEIGHTS_0'] = add_.accessor(weights[bone].astype('<f4'), 'VEC4', 5126)
    rough, shine = (round(float(v), 3) for v in s.get('surface', (.62, 0)))
    image = add_.put('images', {'bufferView': add_.view(png), 'mimeType': 'image/png', 'name': name.lower()})
    texture = add_.put('textures', {'source': image})
    material = add_.put('materials', {'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': texture}, 'metallicFactor': shine, 'roughnessFactor': rough},
                                      **({'doubleSided': True} if one_face else {}), **({'extras': {'hair': 1}} if as_hair else {})})
    index = add_.accessor(face.astype('<u4').ravel(), 'SCALAR', 5125, index=True)
    mesh = add_.put('meshes', {'name': name, 'primitives': [{'attributes': at, 'indices': index, 'material': material}]})
    own = add_.put('nodes', {'name': name, 'mesh': mesh, **{k: node[k] for k in ('skin', 'translation', 'rotation', 'scale', 'matrix') if k in node}})
    parent = next((n for n in doc['nodes'] if at_node in n.get('children', [])), None)
    (parent['children'] if parent else doc['scenes'][doc.get('scene', 0)]['nodes']).append(own)
    write(path, doc, blob)
    return {'strands': len(keep), 'triangles': len(face) // (1 if one_face else 2), 'shift_m': [round(float(v), 4) for v in shift], 'off_the_skin_mm': round(float(np.median(away)) * 1000, 2)}
