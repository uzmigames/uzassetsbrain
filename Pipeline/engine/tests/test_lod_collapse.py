"""lod_collapse.py on small meshes: UV seam, open border, two close islands, skin weights, a sheet with holes, the same bytes
twice, and the refusal of a target it cannot reach. The script runs as the stage runs it (python -S -E, its own NumPy)."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / 'Pipeline/engine/lod_collapse.py'
PX = 4096.0


def write_skinned(path, position, uv, faces, weights):
    """A GLB with per-corner positions and UVs and two-joint weights (V, 2); faces index position, uv is (T, 3, 2)."""
    corners = position[faces].reshape(-1, 3).astype('<f4')
    joints = np.tile(np.array([0, 1, 0, 0], '<u2'), (len(corners), 1))
    weight = np.c_[weights[faces].reshape(-1, 2), np.zeros((len(corners), 2))].astype('<f4')
    data = [corners, uv.reshape(-1, 2).astype('<f4'), joints, weight, np.arange(len(corners), dtype='<u4')]
    kinds = [(5126, 'VEC3'), (5126, 'VEC2'), (5123, 'VEC4'), (5126, 'VEC4'), (5125, 'SCALAR')]
    views, accessors, offset = [], [], 0
    for k, (array, (component, kind)) in enumerate(zip(data, kinds)):
        views.append({'buffer': 0, 'byteOffset': offset, 'byteLength': array.nbytes})
        accessors.append({'bufferView': k, 'componentType': component, 'count': len(array), 'type': kind})
        offset += array.nbytes
    doc = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': offset}], 'bufferViews': views, 'accessors': accessors,
           'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'TEXCOORD_0': 1, 'JOINTS_0': 2, 'WEIGHTS_0': 3},
                                       'indices': 4}]}]}
    text = json.dumps(doc).encode()
    text += b' ' * (-len(text) % 4)
    body = b''.join(a.tobytes() for a in data)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(body)) + struct.pack('<I4s', len(text), b'JSON')
                           + text + struct.pack('<I4s', len(body), b'BIN\0') + body)


def read(path):
    """(positions (T, 3, 3), UVs (T, 3, 2)) of a GLB written by the script."""
    raw = Path(path).read_bytes()
    length = struct.unpack_from('<I', raw, 12)[0]
    doc, body = json.loads(raw[20:20 + length]), raw[28 + length:]
    position, uv, index = (np.frombuffer(body, kind, a['count'] * n, doc['bufferViews'][k]['byteOffset']).reshape(-1, n)
                           for k, (a, kind, n) in enumerate(zip(doc['accessors'], ('<f4', '<f4', '<u4'), (3, 2, 1))))
    faces = index.reshape(-1, 3)
    return position[faces], uv[faces]


def grid(nx, ny, keep=lambda i, j: True):
    """Faces of an nx by ny vertex grid, quads split along one diagonal."""
    return np.array([f for j in range(ny - 1) for i in range(nx - 1) if keep(i, j) for a in [j * nx + i]
                     for f in ((a, a + 1, a + nx + 1), (a, a + nx + 1, a + nx))])


def edges_of(points):
    """{edge as a pair of position keys: how many triangles use it}."""
    count = {}
    for t in points:
        keys = [p.astype('<f4').tobytes() for p in t]
        for k in range(3):
            e = tuple(sorted((keys[k], keys[(k + 1) % 3])))
            count[e] = count.get(e, 0) + 1
    return count


def border(points):
    return {e for e, n in edges_of(points).items() if n == 1}


def uv_area(uv):
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    return (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2


def seam_pairs(points, uv):
    """The edges whose two triangles have different UVs."""
    seen = {}
    for p, u in zip(points, uv):
        for k in range(3):
            a, b = (p[k].tobytes(), u[k].tobytes()), (p[(k + 1) % 3].tobytes(), u[(k + 1) % 3].tobytes())
            a, b = sorted((a, b))
            seen.setdefault((a[0], b[0]), []).append((a[1], b[1]))
    return {e for e, sides in seen.items() if len(sides) == 2 and sides[0] != sides[1]}


def outline(uv):
    """UV edges (in px) used by one triangle only."""
    count = {}
    for u in uv:
        for k in range(3):
            e = tuple(sorted((tuple(u[k]), tuple(u[(k + 1) % 3]))))
            count[e] = count.get(e, 0) + 1
    return np.array([e for e, n in count.items() if n == 1]) * PX


def gap(one, two, steps=65):
    """Smallest distance between two outlines, sampled along their edges."""
    at = np.linspace(0, 1, steps)[None, :, None]
    a, b = ((o[:, :1] + at * (o[:, 1:] - o[:, :1])).reshape(-1, 2) for o in (one, two))
    return min(np.sqrt(((b - p) ** 2).sum(1)).min() for p in a)


def tube(turns=48, rings=33):
    """A tube open at both ends, unrolled with one seam; weights run from one joint to the other in its middle third."""
    angle, z = np.meshgrid(np.arange(turns) * 2 * np.pi / turns, np.linspace(0, 1, rings))
    position = np.c_[0.2 * np.cos(angle).ravel(), 0.2 * np.sin(angle).ravel(), z.ravel()]
    faces, uv = [], []
    for j in range(rings - 1):
        for i in range(turns):
            a, b = j * turns + i, j * turns + (i + 1) % turns
            u0, u1, v0, v1 = i / turns * .5 + .1, (i + 1) / turns * .5 + .1, j / (rings - 1) * .4 + .1, (j + 1) / (rings - 1) * .4 + .1
            faces += [(a, b, b + turns), (a, b + turns, a + turns)]
            uv += [((u0, v0), (u1, v0), (u1, v1)), ((u0, v0), (u1, v1), (u0, v1))]
    w = np.clip((position[:, 2] - 1 / 3) * 3, 0, 1)
    return position, np.array(uv), np.array(faces), np.c_[1 - w, w]


def pillow(shape, centre, offset, scale=1.0):
    """A closed pillow over a flat shape (rings of points towards centre): a front and a back chart sewn at the rim. Front
    UV = (x, y) * 0.3 + offset, back mirrored one tile-third to the right."""
    rings = [centre + (shape - centre) * s for s in (1, .75, .5, .25)]
    n = len(shape)
    flat = np.concatenate(rings + [centre[None]])
    inner = len(flat) - n
    front = np.c_[flat, np.r_[np.zeros(n), np.full(inner, .02 * scale)]]
    back = np.c_[flat[n:], np.full(inner, -.02 * scale)]
    faces = [f for r in range(3) for i in range(n) for a, b in [(r * n + i, r * n + (i + 1) % n)]
             for f in ((a, b, b + n), (a, b + n, a + n))] + [(3 * n + i, 3 * n + (i + 1) % n, 4 * n) for i in range(n)]
    faces = np.array(faces)
    other = np.where(faces < n, faces, faces + inner)[:, ::-1]
    position = np.concatenate([front, back])
    chart = flat * .3 + offset
    mirrored = np.r_[chart, chart[n:]] * [-1, 1] + [.95 + 0, 0]
    return position, np.concatenate([chart[faces], mirrored[other]]), np.concatenate([faces, other])


class LodCollapse(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def run_script(self, mesh, ratio, name='out', change=None):
        """(process, (positions, UVs) or None); change = module constants replaced for a control run."""
        position, uv, faces, *weights = mesh
        source, out = self.dir / 'source.glb', self.dir / f'{name}.glb'
        write_skinned(source, position, uv, faces, weights[0] if weights else np.tile([1., 0.], (len(position), 1)))
        argv = [str(source), str(source), str(out), str(ratio)]
        code = (f'import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import lod_collapse as m; '
                f'[setattr(m, k, v) for k, v in {change!r}.items()]; sys.exit(m.main({argv!r}))')
        done = subprocess.run([sys.executable, '-S', '-E', *(['-c', code] if change else [str(SCRIPT), *argv])],
                              capture_output=True, text=True, encoding='utf8')
        self.assertNotIn('Traceback', done.stderr)
        return done, read(out) if out.is_file() else None

    def reduced(self, mesh, ratio, **more):
        done, result = self.run_script(mesh, ratio, **more)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLessEqual(len(result[0]), int(len(mesh[2]) * ratio))
        return result

    def test_a_uv_seam_stays_closed_and_on_the_seam(self):
        mesh = tube()
        source = mesh[0][mesh[2]].astype('<f4')
        points, uv = self.reduced(mesh, 0.25)
        self.assertEqual(border(points), border(source))                      # sewn: only the two open ends are open
        x = [np.frombuffer(p, '<f4') for e in seam_pairs(points, uv) for p in e]
        self.assertTrue(x)
        self.assertLess(len(seam_pairs(points, uv)), len(seam_pairs(source, mesh[1].astype('<f4'))))   # it did collapse
        self.assertTrue(all(abs(p[1]) < 1e-6 and p[0] > 0 for p in x))        # and never left the line of the source seam
        area = uv_area(uv)
        self.assertGreater(area.min(), 0)
        self.assertAlmostEqual(area.sum(), uv_area(mesh[1]).sum(), 5)         # no fold, no overlap, no hole in the chart

    def test_an_open_border_does_not_move(self):
        n = 25
        x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
        position = np.c_[x.ravel(), y.ravel(), .05 * np.sin(6 * x.ravel())]
        faces = grid(n, n)
        uv = (np.c_[x.ravel(), y.ravel()] * .5 + .2)[faces]
        points, result = self.reduced((position, uv, faces), 0.2)
        self.assertEqual(border(points), border(position[faces].astype('<f4')))
        self.assertGreater(uv_area(result).min(), 0)

    def test_an_island_never_comes_nearer_than_the_gap(self):
        # a small closed pillow whose chart lies in the notch of a large one, 43 px from its bottom: cutting the notch short
        # by one or two of its corners already comes nearer than 40
        notch = np.linspace(np.pi / 2, 3 * np.pi / 2, 25)
        rim = np.concatenate([[[0, 0], [.5, 0], [1, 0], [1, .15]],
                              np.c_[1 + .35 * np.cos(notch), .5 - .35 * np.sin(notch)][1:-1],
                              [[1, .85], [1, 1], [.5, 1], [0, 1], [0, .75], [0, .5], [0, .25]]])
        turn = np.arange(16) * 2 * np.pi / 16
        big = pillow(rim, np.array([.35, .5]), np.array([.02, .02]))
        small = pillow(np.c_[.805 + .12 * np.cos(turn), .5 + .12 * np.sin(turn)], np.array([.805, .5]), np.array([.02, .02]), .5)
        mesh = (np.concatenate([big[0], small[0] + [0, 0, 1]]), np.concatenate([big[1], small[1]]),
                np.concatenate([big[2], small[2] + len(big[0])]))
        source = mesh[0][mesh[2]]

        def nearest(points, uv):
            front = uv[:, :, 0].max(1) < .45
            low = points[:, :, 2].max(1) < .5
            return gap(outline(uv[front & low]), outline(uv[front & ~low]))
        self.assertGreater(nearest(source, mesh[1].astype('<f4')), 40)
        ratio = 0.25
        points, uv = self.reduced(mesh, ratio)
        self.assertGreaterEqual(nearest(points, uv), 39.99)
        loose = self.reduced(mesh, ratio, name='loose', change={'GAP_PX': -1.0})
        self.assertLess(nearest(*loose), 39.99)                               # the control: without the rule it does

    def test_the_skin_weights_steer_the_collapse(self):
        # a flat strip with a ridge of weight along its middle, where no border vertex helps: the geometry costs nothing, so
        # only the weights tell that the middle row is needed
        nx, ny = 61, 13
        x, y = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, .2, ny))
        position, faces = np.c_[x.ravel(), y.ravel(), 0 * x.ravel()], grid(nx, ny)
        w = 1 - abs(position[:, 1] - .1) * 10
        mesh = (position, (np.c_[x.ravel(), y.ravel()] * .8 + .1)[faces], faces, np.c_[1 - w, w])

        def error(points):
            """Largest difference between the weights on the source vertices and those the triangles interpolate there."""
            at = 1 - abs(points[:, :, 1] - .1) * 10
            worst = 0.0
            for p, wanted in zip(position[:, :2], w):
                a, b, c = points[:, 0, :2], points[:, 1, :2], points[:, 2, :2]
                d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
                s = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
                t = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])) / d
                k = np.argmax(np.minimum(np.minimum(s, t), 1 - s - t))
                worst = max(worst, abs(at[k] @ [1 - s[k] - t[k], s[k], t[k]] - wanted))
            return worst
        weighted = error(self.reduced(mesh, 0.2)[0])
        blind = error(self.reduced(mesh, 0.2, name='blind', change={'WEIGHT_M': 0.0})[0])
        self.assertLess(weighted, 0.1)
        self.assertLess(weighted, blind / 2)

    def test_a_single_sheet_keeps_its_holes(self):
        n = 41
        x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
        position = np.c_[x.ravel(), y.ravel(), .1 * np.sin(3 * x.ravel()) * np.cos(2 * y.ravel())]
        faces = grid(n, n, lambda i, j: not (8 <= i < 14 and 10 <= j < 18) and not (24 <= i < 33 and 20 <= j < 26))
        uv = (np.c_[x.ravel(), y.ravel()] * .6 + .1)[faces]
        points, result = self.reduced((position, uv, faces), 0.15)
        self.assertEqual(border(points), border(position[faces].astype('<f4')))
        count = edges_of(points)
        vertices = len({k for e in count for k in e})
        self.assertEqual(vertices - len(count) + len(points), -1)             # Euler number of a disc with two holes
        self.assertEqual(max(count.values()), 2)
        self.assertGreater(uv_area(result).min(), 0)
        self.assertAlmostEqual(uv_area(result).sum(), uv_area(uv).sum(), 5)

    def test_a_thin_triangle_on_edge_is_refused_and_a_broad_or_older_one_is_not(self):
        code = """import sys
sys.path.insert(0, sys.argv[1])
from lod_collapse import slit
import numpy as np
up, good = np.array([0, 0, 1.]), np.array([0, .1, .995])
steep = np.array([0, np.sin(np.radians(70)), np.cos(np.radians(70))])
print([bool(slit(*case, up)) for case in ((.041, steep, good), (.041, good, good), (.5, steep, good), (.041, steep, steep))])"""
        done = subprocess.run([sys.executable, '-S', '-E', '-c', code, str(SCRIPT.parent)], capture_output=True, text=True)    # as the stage: numba refuses the NumPy of this process
        # 2.2 mm high, 54 mm long, 70 degrees off: a bright line under a jaw; flat; broad; it stood so before, this step does not make it
        self.assertEqual(done.stdout.strip(), '[True, False, False, False]', done.stderr)

    def test_the_same_input_gives_the_same_bytes(self):
        mesh = tube(24, 17)
        self.reduced(mesh, 0.3, name='one')
        self.reduced(mesh, 0.3, name='two')
        self.assertEqual((self.dir / 'one.glb').read_bytes(), (self.dir / 'two.glb').read_bytes())

    def test_an_unreachable_target_leaves_no_mesh(self):
        # the border alone needs more triangles than the target
        done, result = self.run_script(tube(24, 9), 0.05)
        self.assertEqual((done.returncode, result), (3, None))
        self.assertIn('cannot be reached legally', done.stderr)
        self.assertFalse((self.dir / 'out.glb').exists())


if __name__ == '__main__':
    unittest.main()
