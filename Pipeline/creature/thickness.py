"""python Pipeline/creature/thickness.py MESH.npz OUT.npz: per face, the distance to the next surface behind it (th: thickness) and in front of it (op: opening), metres; 9 where nothing is met. MESH.npz: co, tri. The rays are the operation geometry.thickness of UzToolbox; no Blender."""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import toolbox  # noqa: E402


def measure(co, tri, work):
    """(thickness, opening) of every triangle in metres."""
    out, _ = toolbox.call('geometry.thickness', work, 'measured.uzsource', input=toolbox.triangles('Mesh', co, tri))
    a = {x['name']: np.asarray(x['values'], np.float32) for x in out['meshes'][0]['attributes']}
    return a['thickness'], a['opening']


def main():
    source, out = sys.argv[1:]
    t0 = time.time()
    d = np.load(source)
    with toolbox.working(out) as work:
        th, op = measure(d['co'], d['tri'], work)
    np.savez(out, th=th, op=op)
    print('THICK', len(th), np.percentile(th * 1000, [5, 25, 50, 75]).round(1), round(time.time() - t0))


if __name__ == '__main__':
    main()
