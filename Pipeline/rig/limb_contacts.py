"""How deep the limbs of a posed creature sit inside its trunk, its head and each other (numpy, scipy and the Toolbox, no
Blender). Any body plan: the caller names the bones. mesh_crossings.py says which triangles cross; this says how far a limb is
inside, also when a whole paw has gone in and nothing crosses near it, and it knows the open rib cage: a paw between the ribs
is in the body although it touches no skin.

  c = Contacts(V, T, owner, limbs, parts, cage)     owner (n,): the strongest bone of every vertex
  c.enter(P)                                        {(limb, part): (metres, vertex)}: the depth that FEW vertices reach, beyond
                                                    what the rest pose has
  c.ways(P)                                         {(limb, part): (vertices, ways out)}: where to push the limb
  bend(P, V, pieces)                                how much rigid pieces (ribs) change their shape, metres per piece

V, T    a closed skin whose faces point out (seams split in the vertices are fine as long as the points meet)
limbs   {name: bones} the free part of each limb, from the elbow or the knee down
parts   {name: bones} what no limb may enter: trunk, head ...
cage    (n,) bool, optional: the rigid vertices of the rib cage; their convex hull is closed, whatever holes it has

depths() is computed by the Toolbox (uzasset_rig.dll, Toolbox/src/limb_contacts.cpp) in this process, and needs it built, once
per machine: cmake -S Toolbox -B Toolbox/out/fbx && cmake --build Toolbox/out/fbx --config Release --target uzasset_rig"""
import ctypes
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull, QhullError

FEW = 6                            # vertices: a depth fewer than these reach is a fold of the skin, not a limb
CELL = 0.012                       # cell of the ray grid as a share of the size of the creature
LIBRARY = Path(__file__).resolve().parents[2] / 'Toolbox/out/fbx/Release/uzasset_rig.dll'
VERSION = 1                        # of its functions, uzrig_version()


@lru_cache(maxsize=1)
def library():
    """The compiled kernels."""
    try:
        lib = ctypes.CDLL(str(LIBRARY))
        found = lib.uzrig_version()
    except (OSError, AttributeError) as error:
        found = error
    if found != VERSION:
        raise RuntimeError(f'the clips need {LIBRARY} version {VERSION} (found: {found}). Build it: cmake -S Toolbox -B Toolbox/out/fbx && '
                           'cmake --build Toolbox/out/fbx --config Release --target uzasset_rig')
    of, whole, real = np.ctypeslib.ndpointer, ctypes.c_int32, ctypes.c_double
    ints, reals = of(np.int32, flags='C'), of(np.float64, flags='C')
    lib.uzrig_contacts_create.argtypes = [whole, reals, whole, ints, ints, whole, ints, ints, whole, ints, real, real]
    lib.uzrig_contacts_create.restype = ctypes.c_void_p
    lib.uzrig_contacts_free.argtypes, lib.uzrig_contacts_free.restype = [ctypes.c_void_p], None
    lib.uzrig_contacts_depths.argtypes = [ctypes.c_void_p, reals, ctypes.POINTER(ctypes.c_int64), ints, ints, ints, ints, ints, reals]
    lib.uzrig_contacts_depths.restype = ctypes.c_int64
    return lib


class Compiled:
    """The skin, the limbs and the parts of one Contacts inside the library."""
    def __init__(self, lib, c):
        own, flat = list(c.limbs.values()), lambda x: np.ascontiguousarray(x, np.int32)
        self.lib, self.room = lib, sum(map(len, own))
        self.at = lib.uzrig_contacts_create(len(c.V), np.ascontiguousarray(c.V, float), len(c.T), flat(c.T), flat(c.part), len(own),
                                            flat(np.cumsum([0, *map(len, own)])), flat(np.concatenate([*own, []])), len(c.solid), flat(c.solid), c.skin, c.cell)
        if not self.at:
            raise ValueError('uzasset_rig.dll refused this mesh')
        self.near = np.empty((2, max(self.room, 1)), np.int32)
        self.inside = np.empty((3, max(self.room, 1) * (len(own) + 1)), np.int32)
        self.way = np.empty((self.inside.shape[1], 3))

    def __del__(self):
        if getattr(self, 'at', None):
            self.lib.uzrig_contacts_free(self.at)

    def depths(self, P):
        """(near vertices, their limbs), (vertices, limbs, parts, ways out) of what is inside, grouped by limb and part."""
        count = ctypes.c_int64()
        n = self.lib.uzrig_contacts_depths(self.at, P, ctypes.byref(count), *self.near, *self.inside, self.way)
        if n < 0:
            raise ValueError('uzasset_rig.dll refused this pose: a coordinate is no number')
        return self.near[:, :count.value].astype(np.intp), self.inside[:, :n].astype(np.intp), self.way[:n].copy()


def turned_over(V, T):
    """Share of the edges that two faces run along in the same direction, or that have no second face: 0 on a closed skin
    whose faces all point to one side; vertices at one point count as one."""
    _, same = np.unique(np.round(V / max(float(np.ptp(V, axis=0).max()), 1e-12), 7), axis=0, return_inverse=True)
    t = same.reshape(-1)[T]
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).astype(np.int64)
    e = e[e[:, 0] != e[:, 1]]
    key, back = e[:, 0] * len(V) + e[:, 1], e[:, 1] * len(V) + e[:, 0]
    one, n = np.unique(key, return_counts=True)
    m = np.zeros(len(one), int)
    other, k = np.unique(back, return_counts=True)
    at = np.clip(np.searchsorted(other, one), 0, len(other) - 1)
    m[other[at] == one] = k[at][other[at] == one]
    return float(np.abs(n - m).sum() / max(len(e), 1))


def planes(corners):
    """Faces (k, 4) of the convex hull; corners that hold no volume give one no point can be behind."""
    try:
        return ConvexHull(corners).equations
    except QhullError:
        return np.array([[0.0, 0.0, 0.0, 1.0]])


class Contacts:
    def __init__(self, V, T, owner, limbs, parts, cage=None):
        self.V, self.T = np.asarray(V, float), np.asarray(T)
        wrong, corner = turned_over(self.V, self.T), self.V[self.T] - self.V.mean(0)
        if wrong > 0.02 or np.einsum('ij,ij->', corner[:, 0], np.cross(corner[:, 1], corner[:, 2])) <= 0:
            raise ValueError(f'the skin must be closed with its faces pointing out ({wrong:.0%} of its edges are open or turned over)')
        owner = np.asarray(owner)
        self.cell = CELL * float(np.ptp(self.V, axis=0).max())
        self.skin = 1e-4 * float(np.ptp(self.V, axis=0).max())             # a point is asked for just above its own skin
        self.limbs = {k: np.flatnonzero(np.isin(owner, list(b))) for k, b in limbs.items()}
        self.names = [None, *limbs, *parts]                                # 0: joints, chains, seams
        of = np.zeros(len(self.V), int)
        for i, bones in enumerate([*limbs.values(), *parts.values()]):
            of[np.isin(owner, list(bones))] = i + 1
        corner = of[self.T]
        self.part = np.where((corner == corner[:, :1]).all(1), corner[:, 0], 0)
        self.solid = np.unique(self.T[self.part > len(limbs)])
        self.cage = None if cage is None else np.flatnonzero(cage)
        self.compiled = None
        self.rest = self.depths(self.V)

    def __getstate__(self):                                                # another process makes its own
        return {**self.__dict__, 'compiled': None}

    def depths(self, P):
        """{(limb, part): (vertices, (k, 3) the shortest way out, metres)} of what lies inside in this pose."""
        P = np.ascontiguousarray(P, float)
        if P.shape != self.V.shape:
            raise ValueError(f'a pose of {self.V.shape} is wanted, not {P.shape}')
        if self.compiled is None:
            self.compiled = Compiled(library(), self)
        (verts, limb), (own, into, part), way = self.compiled.depths(P)
        out, ends = {}, np.flatnonzero(np.diff(into, prepend=-1, append=-1) | np.diff(part, prepend=-1, append=-1))
        for a, b in zip(ends, ends[1:]):
            out[self.names[into[a]], self.names[part[a]]] = own[a:b], way[a:b]
        return self._in_cage(out, P, verts, limb)

    def _in_cage(self, out, P, verts, limb):
        """Adds what of verts, all near the body, is between the ribs."""
        names = list(self.limbs)
        if self.cage is not None and len(verts):
            low, high = P[self.cage].min(0), P[self.cage].max(0)
            near = np.flatnonzero(((P[verts] > low) & (P[verts] < high)).all(1))
            if len(near):
                hull = planes(P[self.cage])
                d = -(P[verts[near]] @ hull[:, :3].T + hull[:, 3])
                best = d.argmin(1)
                d = d[np.arange(len(near)), best]
                for i in np.unique(limb[near[d > 0]]):
                    own = (d > 0) & (limb[near] == i)
                    out[names[i - 1], 'cage'] = (verts[near[own]], hull[best[own], :3] * d[own][:, None])
        return out

    def ways(self, P):
        """depths() without what the rest pose has: {(limb, part): (vertices, ways out)}."""
        out = {}
        for key, (verts, way) in self.depths(np.asarray(P, float)).items():
            if key in self.rest:                                           # what the creature is built with is no fault
                base = np.zeros(len(self.V))
                base[self.rest[key][0]] = np.linalg.norm(self.rest[key][1], axis=1)
                d = np.maximum(np.linalg.norm(way, axis=1), 1e-12)
                way = way * (np.maximum(d - base[verts], 0) / d)[:, None]
            out[key] = verts, way
        return out

    def enter(self, P):
        out = {}
        for key, (verts, way) in self.ways(P).items():
            d = np.linalg.norm(way, axis=1)
            if len(d) >= FEW:
                i = np.argsort(-d, kind='stable')[FEW - 1]
                if d[i] > 0:
                    out[key] = (float(d[i]), int(verts[i]))
        return out


def bend(P, V, pieces):
    """The change of shape of every rigid piece: the largest distance of its vertices from the best rigid placement of the
    rest shape (Kabsch 1976), metres. pieces: lists of vertices."""
    out = []
    for own in pieces:
        a, b = V[own] - V[own].mean(0), P[own] - P[own].mean(0)
        u, _, vt = np.linalg.svd(a.T @ b)
        flip = np.array([1.0, 1.0, np.sign(np.linalg.det(vt.T @ u.T))])
        out.append(float(np.linalg.norm(a @ (vt.T * flip @ u.T).T - b, axis=1).max()))
    return np.array(out)
