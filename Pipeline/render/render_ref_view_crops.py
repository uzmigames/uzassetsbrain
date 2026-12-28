"""Draws a scene through the calibrated orthographic cameras of the reference views, only the region of the piece, in the light of UzCatalog on the ground of the ref_match standard; no Blender.
It is the picture for the "same as the reference" gate (compare with board_ref_vs_render.py).
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "render-ref-view-crops",
  "stages": ["render", "qa", "fit", "painting"],
  "status": "candidate",
  "runtime": "Python 3.12+; UzCatalog without a window, one short turn on the graphics card for the set; a .blend and an .fbx are read by UzToolbox",
  "inputs": {
    "scene": ".glb, .blend, .uzsource or .fbx with the piece and its support (body/clothing) in world coordinates, metres",
    "views": "one or more calibrated views JSON (place_by_reference_views.py format), one per piece; the file name gives the output prefix"
  },
  "outputs": {"png": "<OUT>/<prefix>_<view>.png, only the view's 'crop' region, at the reference resolution x --scale"},
  "effects": {"files": "writes only PNGs to --out; the scene is only read", "shared_app": false},
  "usage": "python Pipeline/render/render_ref_view_crops.py SCENE --out DIR --views V19.json:19 V20.json:20 [--scale 1 --exclude ref_26]",
  "archetypes": [],
  "limits": ["The camera reproduces the calibration; perspective views (ref_26) are left out", "No cast shadows; the light is fixed to the camera, so tone is compared between two of these pictures, not with one of the old renders", "A modifier in a .blend has to be applied first; the reader says so"],
  "replaces": ["Pipeline/archive/blender/render/render_ref_view_crops.py"]
}
CATALOG_JSON_END
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'creature'), str(HERE.parent / 'scene')]
import blend  # noqa: E402
import check_views  # noqa: E402
import eyes  # noqa: E402
import fbx  # noqa: E402
import glb  # noqa: E402
import uzsource  # noqa: E402


def read(path, work):
    """The scene as a document at rest, its pictures named by their whole path."""
    path, work = Path(path).resolve(), Path(work)
    kind = path.suffix.lower()
    if kind == '.glb':
        scene, home = glb.read(path, work / 'pictures'), work / 'pictures'
    elif kind == '.blend':
        blend.document(path, work / 'scene.uzsource')
        scene, home = uzsource.read(work / 'scene.uzsource'), work
    elif kind in ('.uzsource', '.fbx'):
        scene, home = fbx.load(path, work) if kind == '.uzsource' else read_fbx(path, work), path.parent
    else:
        raise SystemExit(f'{path.name}: a .glb, .blend, .uzsource or .fbx is expected')
    for material in scene.get('materials') or []:
        for key in blend.PICTURES:
            if material.get(key):
                material[key] = str((home / material[key]).resolve())
    for mesh in scene['meshes']:
        mesh.pop('skin', None)
    scene['bones'] = []
    return scene


def read_fbx(path, work):
    out = work / 'fbx'
    fbx.run([check_views.toolbox.program('import.fbx'), 'op', 'import.fbx', path, '--output-dir', out], f'import.fbx {path.name}')
    return uzsource.read(next(out.glob('*.uzsource')))


def camera(view):
    """Where the camera of a calibrated view looks when it sees only the crop: (azimuth, elevation, middle of the crop in the world, its height in metres)."""
    s, right, d = view['px_per_m'], np.array(view['right'], float), eyes.unit(np.array(view['dir'], float))
    middle = right * ((view['W'] / 2 - view['col0']) / s) + [0, 0, view['z0'] - (view['H'] / 2 - view['row0']) / s + view.get('z_offset', 0.)]
    x0, y0, x1, y1 = view['crop']
    across = eyes.unit(np.cross(d, [0, 0, 1]))
    middle = middle + across * (((x0 + x1) / 2 - view['W'] / 2) / s) - np.cross(across, d) * (((y0 + y1) / 2 - view['H'] / 2) / s)
    return float(np.degrees(np.arctan2(-d[0], d[1]))), float(np.degrees(np.arcsin(-d[2]))), middle, (y1 - y0) / s


def far_off(doc, blob):
    """The triangle of `check_views.unshadowed` as an object of its own: the hard shadow of the catalogue hides the edge of a piece on its support."""
    at = [np.array(doc['accessors'][p['attributes']['POSITION']][end]) for m in doc['meshes'] for p in m['primitives'] for end in ('min', 'max')]
    low, high = np.min(at, 0), np.max(at, 0)
    middle, far = (low + high) / 2, float((high - low).max()) * check_views.FAR
    ends = np.array([middle - far, middle + far, middle - far], np.float32)
    where = {'POSITION': eyes.store(doc, blob, ends, 'VEC3'), 'NORMAL': eyes.store(doc, blob, np.tile(np.float32([0, 0, 1]), (3, 1)), 'VEC3')}
    doc['accessors'][where['POSITION']].update(min=ends.min(0).tolist(), max=ends.max(0).tolist())
    doc['meshes'].append({'name': 'far', 'primitives': [{'attributes': where, 'indices': eyes.store(doc, blob, np.arange(3), 'SCALAR')}]})
    doc['nodes'].append({'name': 'far', 'mesh': len(doc['meshes']) - 1})
    doc['scenes'][0]['nodes'].append(len(doc['nodes']) - 1)


def models(scene, work):
    """The scene in its colours and the same all white, for `check_views.settled`: two GLB files."""
    glb.write(scene, work / 'lit.glb', pictures=work)
    doc, blob = eyes.load(work / 'lit.glb')
    blob = bytearray(blob)
    far_off(doc, blob)
    eyes.save(work / 'lit.glb', doc, blob)
    white = []
    for m in doc.get('materials', []):
        plain = {**check_views.glowing(), **{k: m[k] for k in ('alphaMode', 'alphaCutoff') if k in m}}
        if 'alphaMode' in m:                                                      # its colour stays black, only the alpha counts
            plain['pbrMetallicRoughness'] = {**plain['pbrMetallicRoughness'], 'baseColorTexture': m['pbrMetallicRoughness']['baseColorTexture']}
        white.append(plain)
    white.append(check_views.glowing())
    for mesh in doc['meshes']:
        for part in mesh['primitives']:
            part.setdefault('material', len(white) - 1)
            for name in [n for n in part['attributes'] if n.startswith('COLOR_')]:
                del part['attributes'][name]
    eyes.save(work / 'shape.glb', {**doc, 'materials': white}, blob)
    return work / 'lit.glb', work / 'shape.glb'


def wanted(specs, exclude, scale):
    """[(name of the picture, its camera, width, height in pixels)] of every view of the kind `ref`."""
    found = []
    for spec in specs:
        path, prefix = spec.rsplit(':', 1) if ':' in spec[2:] else (spec, '')
        for view in json.loads(Path(path).read_text(encoding='utf-8')):
            if view.get('kind') == 'ref' and view['name'] not in exclude:
                x0, y0, x1, y1 = view['crop']
                found.append((f'{prefix}_{view["name"]}' if prefix else view['name'], camera(view), round((x1 - x0) * scale), round((y1 - y0) * scale)))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--views', nargs='+', required=True, help='file.json:prefix')
    ap.add_argument('--samples', type=int, help='of the old render; taken and not used')
    ap.add_argument('--scale', type=float, default=1.)
    ap.add_argument('--exclude', default='ref_26')
    a = ap.parse_args()
    shots = wanted(a.views, set(a.exclude.split(',')), a.scale)
    a.out.mkdir(parents=True, exist_ok=True)
    with check_views.drawn(a.out.resolve()) as draw:
        lit, shape = models(read(a.scene, draw.work), draw.work)
        for name, (azimuth, elevation, (x, y, z), tall), width, height in shots:
            frame = ','.join(f'{v:.8g}' for v in (x, z, -y, azimuth, elevation, tall / 2 / check_views.HALF))
            pair = draw.work / f'{name}-lit.png', draw.work / f'{name}-shape.png'
            draw([(lit, frame, pair[0]), (shape, frame, pair[1])], 2 * width, 2 * height)
            cv2.imencode('.png', check_views.settled(*pair, width, height))[1].tofile(str(a.out / f'{name}.png'))
    print('REF_VIEW_CROPS_DONE', len(shots))


if __name__ == '__main__':
    main()
