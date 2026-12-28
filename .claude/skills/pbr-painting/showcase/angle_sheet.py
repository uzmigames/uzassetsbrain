"""Clay pictures of the posed low from twelve directions, to pick the angles of a showcase; drawn by UzToolbox, without a window.
  python angle_sheet.py --low LOW --pose POSE.npy --out DIR
LOW: the document or .blend with the mesh <Name>_Low; POSE: from pose_export.py, with its rest.npy beside it. Writes az<azimuth>_el<elevation>.png, 270 = straight in front (-Y)."""
import argparse
import sys
from pathlib import Path

import numpy as np

PIPELINE = Path(__file__).resolve().parents[4] / 'Pipeline'
sys.path.insert(0, str(PIPELINE / 'scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402


def cameras(points):
    low, high = points.min(0), points.max(0)
    aim, size, out = np.array([*(low + high)[:2] / 2, low[2] + .45 * (high[2] - low[2])]), float((high - low).max()), {}
    for azimuth in (200, 225, 250, 290, 315, 340):
        for elevation in (8, 30):
            a, e = np.radians([azimuth, elevation])
            toward = np.array([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)])
            out[f'az{azimuth:03d}_el{elevation:02d}'] = {'eye': (aim + toward * size * 1.9).tolist(), 'target': aim.tolist(), 'lens': 35, 'size': [640, 360]}
    return out


def run(low, pose, out):
    pose, out = Path(pose).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with toolbox.working(out / 'sheet') as work:
        scene = fbx.load(low, work)
        mesh = next((m for m in scene['meshes'] if m.get('node', m['name']).endswith('_Low')), None)
        if mesh is None:
            raise SystemExit(f"SHEET refused: no mesh <Name>_Low in {low}, only {[m.get('node', m['name']) for m in scene['meshes']]}")
        rest, points = np.load(pose.with_name('rest.npy')), np.load(pose)
        if len(points) != len(mesh['positions']):
            raise SystemExit(f"SHEET refused: the pose has {len(points)} vertices, the low {len(mesh['positions'])}")
        points = points + (np.asarray(mesh['positions'], float) - rest).mean(0)
        shown = toolbox.triangles(mesh['name'], points, mesh['corners'], face_sizes=mesh['face_sizes'])
        views = cameras(points)
        folder, _ = toolbox.call('geometry.picture', work, '', input=shown, cameras={'cameras': views})
        for name in views:
            (folder / f'{name}.png').replace(out / f'{name}.png')
    print('SHEET done')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--pose', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    run(a.low, a.pose, a.out)
