"""Check pictures drawn by UzCatalog without a window, from an FBX: no Blender. For a stage that wants to see its own files, not for the catalogue.
  check_views.bake_pairs(HIGH.fbx, LOW.fbx, MAPS_PREFIX, VIEWS.json, OUT_DIR)      the pictures of bake_stage.py: the high in clay beside the low with its baked Normal and AO
  check_views.painted(LOW.fbx, MAPS_DIR, VIEWS.json, OUT_DIR, SIZE[, NAMES])         the pictures of paint_look.py: the low with its exported maps, lit and without light
  check_views.delivered(LOW.glb, MAPS, VIEWS, OUT_DIR, SIZE[, CUTOFF])               the pictures of engine_export_stage.py: the low of the delivery with its delivered maps, lit
The table: {name: [azimuth (0 front, 90 its left side), elevation, centre or null, width in metres or null]}; null is the whole body, taken from the low (as below).
Every picture is a start of UzCatalog (it has no option for several views). The light is that of UzCatalog, fixed to the camera. The turn on the graphics card is held for the set."""
import contextlib
import json
import shutil
import struct
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / 'scene'), str(HERE.parent / 'render')]
import eyes  # noqa: E402
import fbx  # noqa: E402
import glb_arrays  # noqa: E402
import gpu_turn  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

CATALOG = ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe'
CLAY = .32                     # the grey of an unpainted model in the catalogue; a lighter one burns out under its light
FAR = 60                       # times the size of the body: see unshadowed()
HALF = .3152988 / 1.2          # half the height that is seen, for every metre of --from
STANDARD = ROOT / 'Pipeline/render/Render-Comparison-Standard.json'
SOFT = .6                      # pixels of a picture drawn at twice the size; so the colour of a painted low comes nearest to Blender's, measured in 08-check-pictures.md


def upright(a):
    """+Z up, front to -Y, as glTF has it: +Y up, front to +Z."""
    return (a[:, [0, 2, 1]] * (1, 1, -1)).astype(np.float32)


def document(path, work):
    """The one mesh of an FBX."""
    out = Path(work) / 'read'
    fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', path, '--output-dir', out], f'import.fbx {Path(path).name}')
    meshes = uzsource.read(next(out.glob('*.uzsource')))['meshes']
    shutil.rmtree(out, ignore_errors=True)
    if len(meshes) != 1:
        raise ValueError(f'{path}: {len(meshes)} meshes, one is expected')
    return meshes[0]


def fan(sizes):
    """The corners of the triangles of faces with any number of sides."""
    if (sizes == 3).all():
        return np.arange(int(sizes.sum()))
    start = np.repeat(np.cumsum(sizes) - sizes, sizes - 2)
    step = np.arange(len(start)) - np.repeat(np.cumsum(sizes - 2) - (sizes - 2), sizes - 2)
    return np.stack([start, start + step + 1, start + step + 2], 1).ravel()


def points(mesh, layout):
    """What goes to the card: one point for every corner that differs, and the triangles over them."""
    corners, normals = mesh['corners'].astype(np.int64), mesh['corner_normals']
    rows = [mesh['uv'][0]['values'], mesh['corner_tangents']] if layout else []
    keys = [corners] + [np.round(column * 4096).astype(np.int64) for column in np.hstack([normals, *rows]).T]
    if layout:
        for k, column in enumerate(rows[0].T):
            keys[4 + k] = np.round(column * (1 << 22)).astype(np.int64)
    mixed = np.zeros(len(corners), np.uint64)
    for key in keys:           # one number for each corner in place of a sort over many columns
        mixed = (mixed ^ key.astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        mixed ^= mixed >> np.uint64(29)
    _, first, of = np.unique(mixed, return_index=True, return_inverse=True)
    out = {'POSITION': upright(mesh['positions'][corners[first]]), 'NORMAL': upright(normals[first])}
    if layout:
        uv, tangent = rows[0][first], rows[1][first]
        out['TEXCOORD_0'] = np.stack([uv[:, 0], 1 - uv[:, 1]], 1).astype(np.float32)
        out['TANGENT'] = np.hstack([upright(tangent[:, :3]), tangent[:, 3:]]).astype(np.float32)
    return out, of.ravel()[fan(mesh['face_sizes'].astype(np.int64))].astype(np.uint32)


def png(path, colour):
    """The bytes of a map in 8 bits; one that is read as a colour gets the curve of sRGB, or its values would be darkened."""
    a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if a is None:
        raise ValueError(f'{path} cannot be read')
    a = a / np.iinfo(a.dtype).max
    if colour:
        a = np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, .0031308) ** (1 / 2.4) - .055)
    return cv2.imencode('.png', np.round(a * 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()


def colours(path):
    """The bytes of a map as it is; one that carries transparency gets it into its colour, which is how Blender shows it: what is transparent is black."""
    raw = Path(path).read_bytes()
    if raw[25] not in (4, 6):  # the kind of colour in the head of a PNG: grey or RGB with alpha
        return raw
    a = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
    top = np.iinfo(a.dtype).max
    return cv2.imencode('.png', np.round(a[..., :3] * (a[..., 3:] / top) / top * 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()


def clay(maps):
    """The material of a high, or of a low with its baked maps: (the material, the pictures it names by number)."""
    pbr, material, images = {'baseColorFactor': [CLAY, CLAY, CLAY, 1], 'metallicFactor': 0, 'roughnessFactor': .6}, {'doubleSided': True}, []
    if 'AO' in maps:           # as the colour: the light of the catalogue would take it for the fill only
        pbr['baseColorTexture'] = {'index': len(images)}
        images.append(png(maps['AO'], True))
    if 'Normal' in maps:
        material['normalTexture'] = {'index': len(images)}
        images.append(png(maps['Normal'], False))
    return {'name': 'Check', 'pbrMetallicRoughness': pbr, **material}, images


def unshadowed(attributes, triangles):
    """With a triangle without area whose ends lie far off. The shadow of the key light in the catalogue is hard and nearly black, a neck under a chin cannot be judged in it, and no option
    leaves it out; its bias grows with the size of the model, past the size of the body it is gone. The shade by the angle to the light stays."""
    at = attributes['POSITION']
    middle, far = (at.min(0) + at.max(0)) / 2, float((at.max(0) - at.min(0)).max()) * FAR
    ends = {k: np.repeat(a[:1], 2, 0) for k, a in attributes.items()} | {'POSITION': np.array([middle - far, middle + far], np.float32)}
    return {k: np.vstack([a, ends[k]]) for k, a in attributes.items()}, np.append(triangles, np.array([0, 1, 0], np.uint32) + np.uint32(len(at)))


def write(out, attributes, triangles, material, images=()):
    """A GLB of one mesh with one material."""
    data, views, accessors = bytearray(), [], []

    def view(raw):
        data.extend(b'\0' * (-len(data) % 4))
        views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw)})
        data.extend(raw)
        return len(views) - 1

    def accessor(a, kind, component, **more):
        accessors.append({'bufferView': view(a.tobytes()), 'componentType': component, 'type': kind, 'count': len(a), **more})
        return len(accessors) - 1

    at = attributes['POSITION']
    named = {k: accessor(a, f'VEC{a.shape[1]}', 5126, **({'min': at.min(0).tolist(), 'max': at.max(0).tolist()} if k == 'POSITION' else {})) for k, a in attributes.items()}
    faces = accessor(triangles, 'SCALAR', 5125)
    pictures = [{'bufferView': view(raw), 'mimeType': 'image/png'} for raw in images]
    data.extend(b'\0' * (-len(data) % 4))
    head = json.dumps({'asset': {'version': '2.0', 'generator': 'check_views.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': 'Check', 'mesh': 0}],
                       'meshes': [{'primitives': [{'attributes': named, 'indices': faces, 'material': 0}]}], 'materials': [material],
                       **({'textures': [{'source': i} for i in range(len(pictures))], 'images': pictures} if pictures else {}),
                       'bufferViews': views, 'accessors': accessors, 'buffers': [{'byteLength': len(data)}]}).encode()
    head += b' ' * (-len(head) % 4)
    with open(out, 'wb') as file:
        file.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(head) + len(data), len(head), 0x4e4f534a) + head + struct.pack('<II', len(data), 0x4e4942))
        file.write(data)


def seen_from(view, box, across=1.):
    """--from of a view of the table; `box` is the lowest and the highest corner of the low, +Z up; `across` the width of the picture over its height."""
    azimuth, elevation, centre, width = view
    low, high = box
    x, y, z = (low + high) / 2 if centre is None else centre
    width = width or float((high - low).max()) * 1.1
    return ','.join(f'{v:.7g}' for v in (x, z, -y, azimuth, elevation, width / across / 2 / HALF))


class Draw:
    def __init__(self, work):
        self.work = Path(work)

    def glb(self, name, mesh, material, images=()):
        """The mesh of `document` with one material and its pictures."""
        out = self.work / f'{name}.glb'
        write(out, *unshadowed(*points(mesh, bool(images))), material, images)
        return out

    def __call__(self, shots, width, height):
        """Every (GLB, --from, PNG) of the list."""
        gpu_turn.take()
        try:
            for model, frame, out in shots:
                fbx.run([CATALOG, '--screenshot', out, '--model', model, '--size', f'{width}x{height}', '--from', frame], f'UzCatalog {out}')
                if not Path(out).is_file():
                    raise RuntimeError(f'UzCatalog wrote no {out}')
        finally:
            gpu_turn.give()


@contextlib.contextmanager
def drawn(work):
    """Its GLB files lie in a folder of their own inside `work` and are gone afterwards."""
    with tempfile.TemporaryDirectory(dir=work, prefix='.check-') as folder:
        yield Draw(folder)


def framed(view, positions, across):
    """A view without a centre, with the one that puts the outline in the middle of the picture, and the width that holds it."""
    azimuth, elevation, centre, width = view
    if centre is not None:
        return view
    a, e = np.radians([azimuth, elevation])
    away, right = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)]), np.array([np.cos(a), np.sin(a), 0])
    sides = np.stack([right, np.cross(away, right)])
    middle = (positions.min(0) + positions.max(0)) / 2
    flat = (positions - middle) @ sides.T
    low, high = flat.min(0), flat.max(0)
    return [azimuth, elevation, middle + (low + high) / 2 @ sides, width or float(max(high[0] - low[0], (high[1] - low[1]) * across)) * 1.05]


def ground(width, height):
    """What lies behind the model in the renders of the common standard. Dark hooves do not stand out from the nearly black ground of the catalogue, and the scripts that look for the figure in a picture expect this one."""
    stops = json.loads(STANDARD.read_text(encoding='utf-8'))['presets']['ref_match']['blender']['background']['screen_gradient_srgb8']
    up = 1 - (np.arange(height) + .5) / height
    column = np.stack([np.interp(up, [y for y, _ in stops], [rgb[k] for _, rgb in stops]) for k in (2, 1, 0)], 1)       # blue first, as OpenCV has it
    return np.repeat(column[:, None], width, 1)


def settled(picture, shape, width, height):
    """A picture drawn at twice the size, brought to its size as soft as Blender samples it and onto `ground`; `shape` is the same view with the model all white."""
    picture, shape = (cv2.resize(cv2.GaussianBlur(cv2.imread(str(f)), (0, 0), SOFT), (width, height), interpolation=cv2.INTER_AREA).astype(float) for f in (picture, shape))
    dark = shape.min((0, 1))
    free = np.clip((255 - shape) / np.maximum(255 - dark, 1), 0, 1) if dark.max() < 128 else 0.       # 0: the model fills the picture
    return np.round(np.clip(picture + free * (ground(width, height) - dark), 0, 255)).astype(np.uint8)


def glowing(texture=None):
    """A material that shows its colour without light, white without a texture: it is black, and it glows."""
    return {'name': 'Unlit', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1], 'metallicFactor': 1, 'roughnessFactor': 1}, 'emissiveFactor': [1, 1, 1],
            **({} if texture is None else {'emissiveTexture': {'index': texture}})}


def painted(low, maps, table, out, size, names=()):
    """board-<view>.png, the low with its exported maps in the light, and basecolor-<view>.png, its colour without light; of a view whose name starts with `close` only the first, as <view>.png.
    The whole low gets the one set of maps; the AO in the ORM and an Opacity map are not used, as before in paint_views_blender.py."""
    table, maps, out = json.loads(Path(table).read_text(encoding='utf-8')), Path(maps), Path(out)
    if unknown := set(names) - set(table):
        raise SystemExit(f'not in the table: {sorted(unknown)}; it has {sorted(table)}')
    found = [sorted(maps.glob(f'*_{kind}.png')) for kind in ('BaseColor', 'ORM', 'Normal', 'Emissive')]
    if not all(found):
        raise SystemExit(f'{maps} needs a BaseColor, an ORM, a Normal and an Emissive; it has {sorted(f.name for f in maps.glob("*.png"))}')
    images = [colours(files[0]) for files in found]
    out.mkdir(parents=True, exist_ok=True)
    lit = {'name': 'Painted', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}},
           'normalTexture': {'index': 2}, 'emissiveTexture': {'index': 3}, 'emissiveFactor': [1, 1, 1]}
    height, shots, made = round(size * .72), [], []
    with drawn(out) as draw:
        mesh = document(low, draw.work)
        models = {'board': draw.glb('board', mesh, lit, images), 'basecolor': draw.glb('basecolor', mesh, glowing(0), images[:1]), 'shape': draw.glb('shape', mesh, glowing())}
        box = mesh['positions'].min(0), mesh['positions'].max(0)
        for name in (n for n in table if not names or n in names):
            frame, close = seen_from(framed(table[name], mesh['positions'], size / height), box, size / height), name.startswith('close')
            tags = ('board',) if close else ('board', 'basecolor')
            shots += [(models[tag], frame, draw.work / f'{tag}-{name}.png') for tag in (*tags, 'shape')]
            made += [(draw.work / f'{tag}-{name}.png', draw.work / f'shape-{name}.png', out / (f'{name}.png' if close else f'{tag}-{name}.png')) for tag in tags]
        draw(shots, 2 * size, 2 * height)
        with ThreadPoolExecutor(4) as threads:             # OpenCV does its part outside the lock of Python
            list(threads.map(lambda m: cv2.imencode('.png', settled(m[0], m[1], size, height))[1].tofile(str(m[2])), made))
    return [f.name for _, _, f in made]


def from_glb(path):
    """What goes to the card of a GLB with one mesh of one material: its points in place, +Y up, and its triangles."""
    doc, blob = eyes.load(path)
    found = list(glb_arrays.placed(doc))
    if len(found) != 1 or len(found[0][0]['primitives']) != 1:
        raise ValueError(f'{path}: {len(found)} meshes, one of one material is expected')
    (mesh, here), = found
    part = mesh['primitives'][0]
    at, normal, uv = (eyes.values(doc, blob, part['attributes'][k]).astype(float) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
    return {'POSITION': (at @ here[:3, :3].T + here[:3, 3]).astype(np.float32), 'NORMAL': eyes.unit(normal @ np.linalg.inv(here[:3, :3])).astype(np.float32),
            'TEXCOORD_0': uv.astype(np.float32)}, eyes.values(doc, blob, part['indices']).ravel().astype(np.uint32)


def delivered(low, maps, table, out, size, cutoff=None):
    """engine-<view>.png of every view of `table` (a dict), square, in the light, on the ground of the common standard. `maps`: BaseColor, Normal, ORM and, where there is one, Emissive.
    `cutoff`: the material is cut where the alpha of the BaseColor is lower. As before in Blender the AO in the ORM is not used. Returns the paths."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cut = {} if cutoff is None else {'alphaMode': 'MASK', 'alphaCutoff': cutoff}
    images = [colours(maps['BaseColor']) if cutoff is None else Path(maps['BaseColor']).read_bytes(), *(Path(maps[k]).read_bytes() for k in ('ORM', 'Normal', 'Emissive') if k in maps)]
    lit = {'name': 'Delivered', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}, 'normalTexture': {'index': 2}, **cut,
           **({'emissiveTexture': {'index': 3}, 'emissiveFactor': [1, 1, 1]} if 'Emissive' in maps else {})}
    white = {**glowing(), **cut}
    if cut:                    # its colour stays black, only the alpha counts
        white['pbrMetallicRoughness'] = {**white['pbrMetallicRoughness'], 'baseColorTexture': {'index': 0}}
    attributes, triangles = from_glb(low)
    at = attributes['POSITION'] @ eyes.TO_GLB                                  # +Z up, as `seen_from` takes it
    box, made = (at.min(0).astype(float), at.max(0).astype(float)), [out / f'engine-{name}.png' for name in table]
    with drawn(out) as draw:
        models = {'lit': draw.work / 'lit.glb', 'shape': draw.work / 'shape.glb'}
        write(models['lit'], *unshadowed(attributes, triangles), lit, images)
        write(models['shape'], *unshadowed(attributes, triangles), white, images[:1] if cut else ())
        draw([(model, seen_from(view, box), draw.work / f'{tag}-{name}.png') for name, view in table.items() for tag, model in models.items()], 2 * size, 2 * size)
        for name, path in zip(table, made):
            cv2.imencode('.png', settled(draw.work / f'lit-{name}.png', draw.work / f'shape-{name}.png', size, size))[1].tofile(str(path))
    return [str(p) for p in made]


def bake_pairs(high, low, maps, table, out, size=1024):
    """<view>-high.png and <view>-low.png of every view: the high in clay, and the low in the same clay with the baked `<maps>_Normal.png` and `<maps>_AO.png`."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    table = json.loads(Path(table).read_text(encoding='utf-8'))
    with drawn(out) as draw:
        mesh = document(low, draw.work)
        box = mesh['positions'].min(0), mesh['positions'].max(0)
        models = {'high': draw.glb('high', document(high, draw.work), *clay({})),
                  'low': draw.glb('low', mesh, *clay({'Normal': f'{maps}_Normal.png', 'AO': f'{maps}_AO.png'}))}
        draw([(models[which], seen_from(view, box), out / f'{name}-{which}.png') for name, view in table.items() for which in models], size, size)
