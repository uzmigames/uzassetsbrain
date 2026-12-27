"""Pictures of the body high in clay, and of marker spheres at joint landmarks on a transparent ground beside them, so that no marker is ever hidden (ruler.py lays one on the other).

  python Pipeline/rig/marks_render.py BODY.blend|.uzsource MARKS.json OUTDIR VIEWS.json [OBJECT]

OBJECT: the one mesh that is shown, 00-Corpo-High by default. MARK_R in the environment: the radius of a sphere in metres (.006).
MARKS.json: {"name": [x,y,z], ...}; VIEWS.json: [{"name","center":[x,y,z],"dir":[dx,dy,dz],"scale":m,"res":[w,h]}]. Marks with the same word before the first _ share a colour."""
import colorsys
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402


def ball(n=80):
    """Points and triangles of a round body of radius 1, seen from outside."""
    k = np.arange(n) + .5
    up, turn = 1 - 2 * k / n, np.pi * (1 + 5 ** .5) * k
    points = np.c_[np.cos(turn) * np.sqrt(1 - up ** 2), np.sin(turn) * np.sqrt(1 - up ** 2), up]
    tri = ConvexHull(points).simplices
    a, b, c = points[tri].transpose(1, 0, 2)
    inward = np.einsum('ij,ij->i', np.cross(b - a, c - a), a) < 0
    tri[inward] = tri[inward][:, ::-1]
    return points, tri


def spheres(marks, radius):
    points, tri = ball()
    scene = toolbox.triangles('marks', np.vstack([points * radius + p for p in marks.values()]), np.concatenate([(tri + k * len(points)).ravel() for k in range(len(marks))]))
    words = list(dict.fromkeys(name.split('_')[0] for name in marks))
    colours = [list(colorsys.hsv_to_rgb(zlib.crc32(w.encode()) % 360 / 360, .9, 1.)) for w in words]
    scene['materials'] = [{'name': w, 'base_color': c, 'emissive_color': c, 'emissive_factor': 1., 'roughness': 1., 'metallic': 0.} for w, c in zip(words, colours)]
    scene['meshes'][0].update(node='marks', face_sizes=np.full(len(tri) * len(marks), 3, np.uint32), materials=list(range(len(words))),
                              face_materials=np.repeat([words.index(name.split('_')[0]) for name in marks], len(tri)).astype(np.uint32))
    return scene


def main(body, marks, out, views, name='00-Corpo-High'):
    marks, views, out = json.loads(Path(marks).read_text(encoding='utf-8')), json.loads(Path(views).read_text(encoding='utf-8')), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cameras = {}
    for v in views:
        center, way = np.array(v['center'], float), np.array(v['dir'], float)
        cameras[v['name']] = {'eye': (center + way / np.linalg.norm(way) * 3).tolist(), 'target': center.tolist(), 'width': v['scale'], 'size': v.get('res', [900, 900])}
    with toolbox.working(out / 'marks') as work:
        scene = fbx.load(body, work)
        scene.pop('not_carried', None)
        scene['meshes'] = [m for m in scene['meshes'] if name in (m['name'], m.get('node'))]
        if not scene['meshes']:
            raise SystemExit(f'{body} has no mesh {name}')
        for end, shown, flags in (('', scene, ()), ('_mk', spheres(marks, float(os.environ.get('MARK_R', '.006'))), ('--painted', '--cut-out'))):
            room = work / f'pictures{end}'
            room.mkdir()
            folder, _ = toolbox.call('geometry.picture', room, '', *flags, fine=(0, 2), input=shown, cameras={'cameras': cameras})      # 2: a view without a marker is an empty picture
            for view in cameras:
                (folder / f'{view}.png').replace(out / f'{view}{end}.png')
    print('MARKS_DONE')


if __name__ == '__main__':
    main(*sys.argv[1:])
