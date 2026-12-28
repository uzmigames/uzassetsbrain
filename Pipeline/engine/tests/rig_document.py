"""A small rig as a scene document for the tests: bones from {name: head, tail, parent}, every point held by one bone."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [p for p in (str(ROOT / 'Pipeline/scene'), str(ROOT / 'Pipeline/rig')) if p not in sys.path]
import toolbox  # noqa: E402
import uzsource  # noqa: E402


def write(path, bones, V, owner, loose=()):
    """`owner`: the name of the bone of every point; `loose`: bones that hold no skin."""
    names, V = list(bones), np.asarray(V, float)
    head, tail = (np.array([bones[n][k] for n in names], float) for k in ('head', 'tail'))
    length = np.linalg.norm(tail - head, axis=1)
    y = (tail - head) / length[:, None]                              # a bone runs along its Y; its roll is of no weight here
    z = np.cross(np.eye(3)[np.abs(y).argmin(1)], y)
    z /= np.linalg.norm(z, axis=1)[:, None]
    rest = np.tile(np.eye(4), (len(names), 1, 1))
    rest[:, :3, :3], rest[:, :3, 3] = np.stack([np.cross(y, z), y, z], 2), head
    scene = toolbox.triangles('Low', V, np.arange(len(V) // 3 * 3).reshape(-1, 3))
    scene['meshes'][0]['skin'] = {'offsets': np.arange(len(V) + 1, dtype=np.uint32), 'bones': np.array([names.index(n) for n in owner], np.uint32), 'weights': np.ones(len(V))}
    scene.update(name='Rig', rest=rest, bones=[{'name': n, 'parent': names.index(bones[n]['parent']) if bones[n]['parent'] else -1, 'deform': n not in loose, 'length': float(s)}
                                               for n, s in zip(names, length)])
    uzsource.write(path, scene)
