"""What the material masks of garments, iron, leather and bone read, out of a scene file and baked maps. Plain numpy.

  python garment_io.py extract --source FILE --low NAME --out DIR [--lining-attribute LiningMask] [--normal PNG] [--ao PNG]
      low.npz        co points (metres, Z up), lt the corners of every triangle, lv the point of every corner, uv and cn (unit
                     normal) per corner, lining per point 0..1 (zero, with a warning, when the mesh has no such attribute)
      highnormal.npy the normal map of the high on this UV (OpenGL), H x W x 3, 0..1, bottom row first
      ao.npy         the ambient occlusion on this UV, H x W, 0..1, bottom row first
      Both maps come from the bake (`bake.maps` of UzToolbox, or UzPainter); they are only read here.

  python garment_io.py highrelief --source FILE --high NAME --out FILE.npz [--iterations 120]
      co, no and relief of every point of the high: its offset along the normal from a smoothed copy of the mesh.

FILE is a .uzsource, .glb or .blend (read by UzToolbox). Distances are metres.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import fbx  # noqa: E402
import glb  # noqa: E402


def mesh_of(source, node, work):
    source = Path(source)
    scene = glb.read(source, work) if source.suffix.lower() in ('.glb', '.gltf') else fbx.load(source, work)
    return fbx.pick(scene, node)['meshes'][0]


def picture(path):
    """0..1 as float32, bottom row first; 8 and 16 bits. Pillow cuts a 16 bit colour picture to 8, so OpenCV reads it."""
    import cv2
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.dtype not in (np.uint8, np.uint16):
        raise ValueError(f'{path}: not a picture of 8 or 16 bits')
    if im.ndim == 3:
        im = im[..., 2::-1]
    return im[::-1].astype(np.float32) / np.iinfo(im.dtype).max


def lining_of(mesh, name):
    """The attribute as one number per point; one per face goes to every point of the face."""
    n = len(mesh['positions'])
    for layer in mesh.get('attributes', ()):
        if layer['name'] != name:
            continue
        values = np.asarray(layer['values'], np.float32)
        if layer['domain'] == 'vertex' and len(values) == n:
            return values
        if layer['domain'] == 'face' and len(values) == len(mesh['face_sizes']):
            out = np.zeros(n, np.float32)
            np.maximum.at(out, np.asarray(mesh['corners']), np.repeat(values, mesh['face_sizes']))
            return out
        raise ValueError(f'{name}: {len(values)} values per {layer["domain"]} do not fit the mesh')
    return None


def extract(source, low, out, lining='LiningMask', normal=None, ao=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    mesh = mesh_of(source, low, out)
    if not mesh.get('uv'):
        raise ValueError(f'{low}: no UV')
    triangles, _ = glb.fans(np.asarray(mesh['face_sizes']))
    cn = np.asarray(mesh['corner_normals'], np.float32)
    cn = cn / np.maximum(np.linalg.norm(cn, axis=1, keepdims=True), 1e-12)
    inner = lining_of(mesh, lining)
    if inner is None:
        print(f'WARNING {low} has no attribute {lining}: the whole cloth counts as outside', file=sys.stderr)
    np.savez(out / 'low.npz', co=np.asarray(mesh['positions'], np.float32), lt=np.asarray(triangles, np.int32).reshape(-1, 3),
             lv=np.asarray(mesh['corners'], np.int32), uv=np.asarray(mesh['uv'][0]['values'], np.float32), cn=cn,
             lining=np.zeros(len(mesh['positions']), np.float32) if inner is None else inner)
    report = {'low': low, 'points': len(mesh['positions']), 'triangles': len(triangles), 'lining': inner is not None}
    if normal:
        n = picture(normal)
        if n.ndim != 3:
            raise ValueError(f'{normal}: a normal map has three channels')
        np.save(out / 'highnormal.npy', n[..., :3])
        report['normal'] = list(n.shape[:2])
    if ao:
        a = picture(ao)
        a = a if a.ndim == 2 else a[..., 0]
        np.save(out / 'ao.npy', a.astype(np.float16))
        report['ao_p5_p50_p95'] = np.percentile(a, [5, 50, 95]).round(3).tolist()
    (out / 'extract_report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    return report


def relief(points, corners, face_sizes, iterations=120):
    """Unit normals of the points (faces weighed by their area) and the offset from the smoothed mesh along them."""
    co, corners = np.asarray(points, float), np.asarray(corners)
    triangles = corners[np.asarray(glb.fans(np.asarray(face_sizes))[0]).reshape(-1, 3)]
    a, b, c = co[triangles].transpose(1, 0, 2)
    no = np.zeros_like(co)
    for k in range(3):
        np.add.at(no, triangles[:, k], np.cross(b - a, c - a))
    no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-30)
    ends = np.cumsum(face_sizes)
    follow = np.arange(1, len(corners) + 1)
    follow[ends - 1] = ends - face_sizes
    edges = np.unique(np.sort(np.stack([corners, corners[follow]], 1), axis=1), axis=0)
    n = len(co)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=n), 1)[:, None]
    s = co.copy()
    for _ in range(iterations):
        near = np.stack([np.bincount(edges[:, 0], s[edges[:, 1], k], n) + np.bincount(edges[:, 1], s[edges[:, 0], k], n) for k in range(3)], 1)
        s = .5 * s + .5 * near / degree
    return no, ((co - s) * no).sum(1)


def highrelief(source, high, out, iterations=120):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    mesh = mesh_of(source, high, out.parent)
    no, height = relief(mesh['positions'], mesh['corners'], mesh['face_sizes'], iterations)
    np.savez(out, co=np.asarray(mesh['positions'], np.float32), no=no.astype(np.float32), relief=height.astype(np.float32))
    return {'points': len(height), 'relief_mm_p5_p50_p95': np.percentile(height * 1000, [5, 50, 95]).round(3).tolist()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    e = sub.add_parser('extract')
    e.add_argument('--source', required=True)
    e.add_argument('--low', required=True)
    e.add_argument('--out', required=True)
    e.add_argument('--lining-attribute', default='LiningMask')
    e.add_argument('--normal')
    e.add_argument('--ao')
    h = sub.add_parser('highrelief')
    h.add_argument('--source', required=True)
    h.add_argument('--high', required=True)
    h.add_argument('--out', required=True)
    h.add_argument('--iterations', type=int, default=120)
    a = p.parse_args()
    print(json.dumps(extract(a.source, a.low, a.out, a.lining_attribute, a.normal, a.ao) if a.command == 'extract'
                     else highrelief(a.source, a.high, a.out, a.iterations)))


if __name__ == '__main__':
    main()
