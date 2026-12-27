"""python Pipeline/creature/region_views.py HIGH LEGEND.json VIEWS.json OUT export|views: the regions of a high, looked at from the cameras of a table. In the place of label_views.py, without Blender.
export: OUT/high.npz (V, T in metres, `object`). views: from OUT/high.npz, or from HIGH where that is missing, with OUT/labels.npy (one legend number per triangle): clay (views/), the colours of the legend without light
(id-views/, exact: no blended pixel) and with light (labels-*.png), the cameras (views/cameras.json), spec.json, views-spec.json.
HIGH: arrays (.npz with V and T, or co and tri; metres, in place), .uzsource, .fbx or .glb; a high that exists only as .blend is read by Blender first. Its largest mesh is taken; triangles only.
VIEWS.json: {"views": {name: [azimuth (0 front, 90 its left side), elevation, width in metres, x, y, z of the centre]}}. The pictures are numpy on the processor: no turn on the graphics card."""
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene')]
import eyes  # noqa: E402
import fbx  # noqa: E402
import finalize  # noqa: E402
import glb_arrays  # noqa: E402
import toolbox  # noqa: E402

PIXELS = 1254
WORKERS = 12                    # views drawn at once, each in a program of its own, about 1 GB for a high of 3 million triangles
CLAY = .8                      # linear grey of the clay
LIGHT = 1.12                   # times the lamps of finalize.py, which were fitted to pictures without creases; so the mean light is that of the old pictures
CREASE = .5                    # how much a ridge is lighter and a crease darker, at a full turn of the surface within a pixel
SOFT = 1.                      # softness of the lit pictures, in steps of half a pixel


def largest(found):
    """(name, points, corners) of the mesh with the most triangles."""
    name, v, t, sizes = max(found, key=lambda m: len(m[2]))
    if sizes is not None and (np.asarray(sizes) != 3).any():
        raise SystemExit(f'{name} has faces that are no triangles')
    return name, np.asarray(v, np.float32), np.asarray(t, np.int32).reshape(-1, 3)


def read(path, room):
    """Name, points (metres, +Z up) and triangles of a high. `room`: a folder for what is made on the way."""
    path = Path(path)
    if path.suffix == '.npz':
        z = np.load(path)
        v, t = (z['V'], z['T']) if 'V' in z.files else (z['co'], z['tri'])
        return largest([(str(z['object']) if 'object' in z.files else path.stem, v, t, None)])
    if path.suffix == '.glb':
        found = []
        for v, t in glb_arrays.meshes(*eyes.load(path)):       # its points are split where normals or UV differ; the regions need them whole
            _, first, place = np.unique(np.round(v, 7), axis=0, return_index=True, return_inverse=True)
            found.append((path.stem, v[first], place.reshape(-1)[t], None))
        return largest(found)
    with tempfile.TemporaryDirectory(prefix='.high-', dir=room) as work:
        if path.suffix == '.fbx':
            out = Path(work) / 'read'
            fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', path, '--output-dir', out], f'import.fbx {path.name}')
            path = next(out.glob('*.uzsource'))
        return largest([(m.get('node', m['name']), m['positions'], m['corners'], m.get('face_sizes')) for m in fbx.load(path, work)['meshes']])


def cameras(table):
    """The table as places and axes in the world, +Z up."""
    out = {}
    for name, (azimuth, elevation, width, *centre) in table.items():
        a, e = np.radians([azimuth, elevation])
        away, up = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)]), np.array([-np.sin(a) * np.sin(e), np.cos(a) * np.sin(e), np.cos(e)])
        out[name] = {'location': (np.array(centre, float) + away * 20).tolist(), 'forward': (-away).tolist(), 'up': up.tolist(), 'right': np.cross(-away, up).tolist(), 'ortho_scale': width, 'resolution': PIXELS}
    return out


def pictures(v, n, t, labels, flat, camera):
    """The three pictures of one camera, RGB: clay, flat colours, colours in light. `flat`: the colours of the legend, 0 to 255.
    One drawing with two steps to the pixel: every second one lies on the middle of a pixel, and those alone are the flat picture."""
    size, scale = 2 * PIXELS, 2 * PIXELS / camera['ortho_scale']
    frame = np.stack([camera['right'], camera['up'], -np.array(camera['forward'])], 1)
    q = ((v - camera['location']) @ frame * [scale, -scale, 1] + [PIXELS - 1, PIXELS - 1, 20]).astype(np.float32)       # half the memory of float64, which is what several views at once wait for
    side = ((q[:, 0] < 0) | (q[:, 0] > size) << 1 | (q[:, 1] < 0) << 2 | (q[:, 1] > size) << 3).astype(np.uint8)
    inside = np.flatnonzero(side[t[:, 0]] & side[t[:, 1]] & side[t[:, 2]] == 0)                                      # the others lie wholly beside the picture
    face, _, wa, wb = eyes.nearest(q, t[inside], size)
    seen = np.flatnonzero(face >= 0)
    face = inside[face[seen]]
    a, b, c = t[face].T
    wa, wb = wa[seen, None], wb[seen, None]
    turned = (n @ frame).astype(np.float32)
    normal = eyes.unit(turned[a] * wa + turned[b] * wb + turned[c] * (1 - wa - wb)).astype(np.float32)
    normal *= np.where(normal[:, 2:] < 0, np.float32(-1), np.float32(1))       # the inside of a thin sheet is lit like its outside
    light, shine = finalize.studio(normal)
    whole = np.zeros((size * size, 3), np.float32)
    whole[seen] = normal
    whole = whole.reshape(size, size, 3)
    bend = cv2.filter2D(whole[..., 0], -1, np.float32([[-1, 0, 0, 0, 1]])) + cv2.filter2D(whole[..., 1], -1, np.float32([[1], [0], [0], [0], [-1]]))
    light = LIGHT * light * (1 + CREASE * np.tanh(bend.ravel()[seen]))
    ids = np.zeros((size * size, 3), np.uint8)
    ids[seen] = flat[labels[face]]
    colour = np.where(flat <= 10, flat / 255 / 12.92, ((flat / 255 + .055) / 1.055) ** 2.4).astype(np.float32)

    def lit(rgb):
        image = np.zeros((size * size, rgb.shape[-1]), np.float32)
        image[seen] = np.clip(rgb * light[:, None] + shine[:, None], 0, 1)
        image = cv2.GaussianBlur(image.reshape(size, size, -1), (0, 0), SOFT)[::2, ::2]
        return finalize.SHOWN[(image * 65535).astype(np.uint16)]

    return np.repeat(lit(np.float32([CLAY]))[..., None], 3, 2), ids.reshape(size, size, 3)[::2, ::2], lit(colour[labels[face]])


def draw(job):
    """One view, in a program of its own; all of them look at the same arrays on the disk."""
    room, out, name, camera = job
    mesh = [np.load(f'{room}/{what}.npy', mmap_mode='r') for what in ('points', 'normals', 'corners', 'labels', 'colours')]
    for path, image in zip((f'views/{name}.png', f'id-views/{name}.png', f'labels-{name}.png'), pictures(*mesh, camera)):
        finalize.save(out / path, image)


def shown(path):
    return os.path.relpath(path).replace('\\', '/')


def main():
    high, legend, table, out, mode = sys.argv[1:]
    out = Path(out).resolve()
    arrays = out / 'high.npz'
    if mode == 'export':
        name, v, t = read(high, out)
        np.savez(arrays, V=v, T=t, object=name)
        print('EXPORT', len(v), len(t))
        return
    if mode != 'views':
        raise SystemExit(f'export or views, not {mode}')
    name, v, t = read(arrays if arrays.is_file() else high, out)
    labels, layers = np.load(out / 'labels.npy'), json.loads(Path(legend).read_text(encoding='utf-8'))['layers']
    if len(labels) != len(t):
        raise SystemExit(f'{len(labels)} labels for {len(t)} triangles')
    views, flat = cameras(json.loads(Path(table).read_text(encoding='utf-8'))['views']), np.array([layer['rgb'] for layer in layers], np.uint8)
    for folder in ('views', 'id-views'):
        (out / folder).mkdir(parents=True, exist_ok=True)
    v = v.astype(float)
    n = eyes.smooth(v, t)

    os.environ['OPENBLAS_NUM_THREADS'] = '1'                   # for the programs started now: each draws on one core
    with tempfile.TemporaryDirectory(prefix='.views-', dir=out) as room:
        for what, array in (('points', v), ('normals', n), ('corners', t), ('labels', labels), ('colours', flat)):
            np.save(f'{room}/{what}.npy', array)
        with ProcessPoolExecutor(min(WORKERS, len(views))) as pool:      # threads wait for each other here
            list(pool.map(draw, [(room, out, *view) for view in views.items()]))
    high = shown(high)
    for path, record in (('views/cameras.json', {'schema': 'part-views-v1', 'high': high, 'object': name, 'views': views}),
                         ('spec.json', {'high': high, 'object': name, 'legend': shown(out / 'legend.json'), 'materials': {layer['colour']: layer['material'] for layer in layers},
                                        'cameras': shown(out / 'views/cameras.json'), 'views': [{'camera': view, 'image': shown(out / f'id-views/{view}.png')} for view in views]}),
                         ('views-spec.json', {'high': high})):
        (out / path).write_text(json.dumps(record, indent=1), encoding='utf-8')
    print('LABEL VIEWS', len(views))


if __name__ == '__main__':
    main()
