"""uv_weld_micro.tri_metrics performance change (sweep-pruned overlap scan): the new pair enumeration must return
exactly the numbers of the all-pairs reference below (kept here verbatim from the pre-change tool), on a made-up
construction panel and on a small hand-built overlapping case. Pure python: bpy and
bmesh are stubbed, faces are faked from arrays."""
import importlib.util
import sys
import time
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()


def load_weld_module():
    """uv_weld_micro.py imports bpy and bmesh at the top: stub them, then restore sys.modules."""
    saved = {name: sys.modules.get(name) for name in ('bpy', 'bmesh')}
    sys.modules['bpy'], sys.modules['bmesh'] = types.ModuleType('bpy'), types.ModuleType('bmesh')
    try:
        spec = importlib.util.spec_from_file_location('uv_weld_micro_under_test', HERE.parents[1] / 'uv_weld_micro.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    return module


def reference_tri_metrics(bm, uvl, faces):
    """VERBATIM copy of tri_metrics before the sweep change (the reference the new code is compared against)."""
    tris = []; an = []; ar = []; flips = 0
    for f in faces:
        ls = f.loops
        for k in range(1, len(ls) - 1):
            L = [ls[0], ls[k], ls[k + 1]]
            x = np.array([l.vert.co[:] for l in L]); u = np.array([l[uvl].uv[:] for l in L])
            e1, e2 = x[1] - x[0], x[2] - x[0]; Ln = np.linalg.norm(e1)
            cx = e1 @ e2 / max(Ln, 1e-15); cy = np.sqrt(max(e2 @ e2 - cx * cx, 0))
            a2 = 0.5 * ((u[1, 0] - u[0, 0]) * (u[2, 1] - u[0, 1]) - (u[1, 1] - u[0, 1]) * (u[2, 0] - u[0, 0]))
            a3 = 0.5 * Ln * cy
            if a2 <= 0:
                flips += 1
            if a3 > 1e-14 and abs(a2) > 1e-16:
                B = np.array([[Ln, cx], [0, cy]]); D = np.stack([u[1] - u[0], u[2] - u[0]], 1)
                s = np.linalg.svd(D @ np.linalg.inv(B), compute_uv=False); an.append(s[0] / s[1]); ar.append(a3)
            tris.append((u, {l.vert.index for l in L}))
    an = np.array(an); ar = np.array(ar)
    p90 = float(np.interp(0.9 * ar.sum(), np.cumsum(ar[np.argsort(an)]), np.sort(an))) if len(an) else 0.0
    over = 0
    for i in range(len(tris)):
        for j in range(i + 1, len(tris)):
            (ti, vi), (tj, vj) = tris[i], tris[j]
            if len(vi & vj) >= 2:      # edge neighbours cannot overlap without a flip (flips are counted apart)
                continue
            if (ti.max(0) <= tj.min(0)).any() or (tj.max(0) <= ti.min(0)).any():
                continue
            if clip_area_ref(ti, tj) > 1e-12:
                over += 1
    return p90, flips, over


def clip_area_ref(a, b):
    """VERBATIM copy of clip_area (unchanged by the patch; the reference needs its own to stay self-contained)."""
    def ccw(t):
        return t if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0 else t[[0, 2, 1]]
    poly = [tuple(p) for p in ccw(a)]; cl = [tuple(p) for p in ccw(b)]
    for i in range(3):
        A, B = cl[i], cl[(i + 1) % 3]; out = []
        def inside(p):
            return (B[0] - A[0]) * (p[1] - A[1]) - (B[1] - A[1]) * (p[0] - A[0]) > 0
        for k in range(len(poly)):
            P, Q = poly[k], poly[(k + 1) % len(poly)]
            if inside(Q):
                if not inside(P):
                    out.append(inter_ref(P, Q, A, B))
                out.append(Q)
            elif inside(P):
                out.append(inter_ref(P, Q, A, B))
        poly = out
        if not poly:
            return 0.0
    return 0.5 * abs(sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1] for k in range(len(poly))))


def inter_ref(P, Q, A, B):
    d1 = (Q[0] - P[0], Q[1] - P[1]); d2 = (B[0] - A[0], B[1] - A[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-18:
        return Q
    t = ((A[0] - P[0]) * d2[1] - (A[1] - P[1]) * d2[0]) / den
    return (P[0] + t * d1[0], P[1] + t * d1[1])


class _Vertex:
    def __init__(self, co, index):
        self.co = np.asarray(co, np.float64)
        self.index = index


class _LoopUV:
    def __init__(self, uv):
        self.uv = np.asarray(uv, np.float64)


class _Loop:
    def __init__(self, vert, uv):
        self.vert = vert
        self._uv = _LoopUV(uv)

    def __getitem__(self, layer):
        return self._uv


class _Face:
    def __init__(self, loops):
        self.loops = loops


def faces_from_arrays(co, loop_vert, loop_uv, face_start, face_end):
    verts = [_Vertex(c, i) for i, c in enumerate(co)]
    faces = []
    for s, e in zip(face_start, face_end):
        faces.append(_Face([_Loop(verts[v], loop_uv[k]) for k, v in enumerate(loop_vert[s:e])]))
    return faces


def _panel(n=36):
    """A domed panel of 2 n n triangles, unwrapped on its plan and folded over itself along one edge, as a panel is after a repair: edge
    neighbours, overlaps and flipped triangles all occur in it."""
    rng = np.random.default_rng(5)
    x, y = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1), indexing='ij')
    x, y = x.ravel(), y.ravel()
    co = np.stack([x, y, .25 * np.sin(3 * x) * np.cos(2 * y)], 1) + rng.normal(0, .002, ((n + 1) ** 2, 3))
    uv = np.stack([np.where(x > .9, 1.8 - x, x), y], 1) + rng.normal(0, .001, ((n + 1) ** 2, 2))
    a = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel()
    tri = np.concatenate([np.stack([a, a + n + 1, a + 1], 1), np.stack([a + 1, a + n + 1, a + n + 2], 1)])
    tri = tri[np.lexsort((np.arange(len(tri)), np.tile(np.arange(n * n), 2)))]
    start = np.arange(len(tri)) * 3
    return {'co': co, 'loop_vert': tri.ravel(), 'loop_uv': uv[tri.ravel()], 'face_start': start, 'face_end': start + 3}


PANEL = _panel()


def panel_faces(limit=None):
    data = PANEL
    n = len(data['face_start']) if limit is None else min(limit, len(data['face_start']))
    return faces_from_arrays(data['co'], data['loop_vert'], data['loop_uv'],
                             data['face_start'][:n], data['face_end'][:n])


def small_overlapping_faces():
    co = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0],
                   [0.2, 0.2, 1], [1.2, 0.2, 1], [0.2, 1.2, 1],
                   [0, 0, 2], [1, 0, 2], [0, 1, 2]], np.float64)
    faces_spec = [([0, 1, 2], [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]),          # edge neighbour of the next one
                  ([2, 1, 3], [[0.0, 1.0], [1.0, 0.0], [1.0, 1.0]]),
                  ([4, 5, 6], [[0.05, 0.05], [0.5, 0.05], [0.05, 0.5]]),     # strictly inside the first in UV
                  ([7, 8, 9], [[0.6, 0.6], [0.6, 1.0], [1.0, 0.6]])]         # flipped winding in UV
    verts = [_Vertex(c, i) for i, c in enumerate(co)]
    return [_Face([_Loop(verts[v], uv) for v, uv in zip(idx, uvs)]) for idx, uvs in faces_spec]


class TriMetricsEquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weld = load_weld_module()

    def test_a_part_of_the_panel_matches_the_reference_exactly(self):
        faces = panel_faces(limit=400)
        expected = reference_tri_metrics(None, None, faces)
        got = self.weld.tri_metrics(None, None, faces)
        self.assertEqual(expected, got)

    def test_small_overlapping_case_matches_and_still_detects(self):
        faces = small_overlapping_faces()
        expected = reference_tri_metrics(None, None, faces)
        got = self.weld.tri_metrics(None, None, faces)
        self.assertEqual(expected, got)
        self.assertEqual(got[1], 1)            # the flipped triangle is still counted
        self.assertGreaterEqual(got[2], 1)     # the real UV overlap is still counted

    def test_empty_and_single_triangle_inputs(self):
        faces = small_overlapping_faces()
        self.assertEqual(self.weld.tri_metrics(None, None, []), reference_tri_metrics(None, None, []))
        self.assertEqual(self.weld.tri_metrics(None, None, faces[:1]), reference_tri_metrics(None, None, faces[:1]))

    def test_the_whole_panel_finishes_fast(self):
        faces = panel_faces()
        self.assertGreaterEqual(len(faces), 2000)
        start = time.time()
        p90, flips, over = self.weld.tri_metrics(None, None, faces)
        elapsed = time.time() - start
        self.assertTrue(np.isfinite(p90))
        self.assertLess(elapsed, 90.0, f'the sweep scan must not stall on a whole panel (took {elapsed:.1f}s)')


if __name__ == '__main__':
    unittest.main()

