"""Pictures of an exported pose for its review: the reference camera view plus front, 3/4, side, back.

  python Pipeline/rig/render_pose_views.py POSE.glb OUTDIR [CAMERA.json] [samples]

Every reviewer judges the same exported candidate, so the views come from the GLB, not from the producer's working scene; a .uzsource or .blend is taken too.
CAMERA.json is the camera fitted to the reference (matrix_world, ORTHO with ortho_scale or PERSP with lens_mm/sensor_width_mm,
resolution "res" or "resolution"); it renders ref.png at the reference framing. The four orbit views are orthographic, 2.25 m
tall, aimed at 0.98 m. Light and colour: the dome of `geometry.picture` of UzToolbox, the same for every piece; samples is the finer edge, 2 by default.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import fbx  # noqa: E402
import glb  # noqa: E402
import toolbox  # noqa: E402

ORBIT = {'front': (0, -1, .05), 'three-quarter': (.62, -.78, .08), 'side': (1, 0, .05), 'back': (0, 1, .05)}


def fitted(path):
    """The camera of the reference in the words of geometry.picture."""
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    out = {'matrix': np.array(d['matrix_world'], float).ravel().tolist(), 'size': d.get('res') or d.get('resolution'), 'shift': d.get('shift', [0, 0])}
    if d.get('type', 'ORTHO') == 'ORTHO':
        return {**out, 'width': d['ortho_scale']}
    return {**out, 'lens': d['lens_mm'], 'sensor': d.get('sensor_width_mm', 36.), 'fit': {'AUTO': 'auto', 'HORIZONTAL': 'width', 'VERTICAL': 'height'}[d.get('sensor_fit', 'AUTO')]}


def orbit():
    aim = np.array([0, 0, .98])
    return {name: {'eye': (aim + np.array(v) / np.linalg.norm(v) * 6).tolist(), 'target': aim.tolist(), 'width': 2.25, 'size': [768, 1152]} for name, v in ORBIT.items()}


def main(pose, out, *more):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cameras = {**({'ref': fitted(more[0])} if more and more[0].endswith('.json') else {}), **orbit()}
    samples = more[-1] if more and more[-1].isdigit() else '2'
    with toolbox.working(out / 'views') as work:
        scene = glb.read(pose, work) if Path(pose).suffix.lower() == '.glb' else fbx.load(pose, work)
        folder, _ = toolbox.call('geometry.picture', work, '', '--painted', '--cut-out', '--samples', samples, input=scene, cameras={'cameras': cameras})
        for name in cameras:
            (folder / f'{name}.png').replace(out / f'{name}.png')
    print('POSE_VIEWS_DONE', out)


if __name__ == '__main__':
    main(*sys.argv[1:])
