"""As much of Blender's Python as stage.py needs to lay out a set, without Blender: meshes as plain arrays, objects with a place in the world.

Import it before stage.py: it takes the place of `bpy` and `mathutils`. Nothing is rendered with it; compose.py writes what was laid out
for UzCatalog, which draws and lights it.
"""
import math
import sys
import types

import numpy as np


class Vector:
    __slots__ = ('v',)

    def __init__(self, v=(0., 0., 0.)):
        self.v = np.array(tuple(v), 'f8')

    x = property(lambda s: float(s.v[0]), lambda s, k: s.v.__setitem__(0, k))
    y = property(lambda s: float(s.v[1]), lambda s, k: s.v.__setitem__(1, k))
    z = property(lambda s: float(s.v[2]), lambda s, k: s.v.__setitem__(2, k))
    length = property(lambda s: float(np.linalg.norm(s.v)))

    def __iter__(self):
        return iter(self.v.tolist())

    def __len__(self):
        return len(self.v)

    def __getitem__(self, i):
        return float(self.v[i])

    def __array__(self, dtype=None, copy=None):
        return np.array(self.v, dtype)

    def __add__(self, o):
        return Vector(self.v + np.asarray(tuple(o)))

    def __sub__(self, o):
        return Vector(self.v - np.asarray(tuple(o)))

    def __mul__(self, k):
        return Vector(self.v * k)

    __radd__, __rmul__ = __add__, __mul__

    def __neg__(self):
        return Vector(-self.v)

    def normalized(self):
        return Vector(self.v / max(self.length, 1e-12))


class Matrix:
    def __init__(self, rows):
        self.m = np.array(rows, 'f8')

    def __matmul__(self, o):
        return Vector(self.m @ np.asarray(tuple(o))) if isinstance(o, Vector) else Matrix(self.m @ o.m)

    def __array__(self, dtype=None, copy=None):
        return np.array(self.m, dtype)


class Euler(Vector):
    def to_matrix(self):
        (a, b, c), (d, e, f) = np.cos(self.v), np.sin(self.v)
        return Matrix([(c * b, c * e * d - f * a, c * e * a + f * d), (f * b, f * e * d + c * a, f * e * a - c * d), (-e, b * d, b * a)])


class Paint(dict):
    """A material by its name; what it needs beyond that lies in it."""
    def __init__(self, name, /, **more):
        super().__init__(more)
        self.name = name


class Rows:
    def __init__(self, mesh, rows):
        self.mesh, self.rows = mesh, rows

    def __len__(self):
        return len(self.rows)

    def foreach_get(self, what, out):
        out[:] = self.rows.ravel()

    def foreach_set(self, what, values):
        self.mesh.flat = what == 'use_smooth' and not np.any(values)


class Mesh:
    def __init__(self, name, v, f, normals=None, uv=None):
        self.name, self.v, self.f, self.normals, self.uv = name, np.asarray(v, 'f4').reshape(-1, 3), np.asarray(f, 'i4'), normals, uv
        self.values, self.materials, self.flat, self.source = {}, [], False, None

    vertices = property(lambda s: Rows(s, s.v))
    polygons = property(lambda s: Rows(s, s.f))

    def triangles(self):
        return self.f if self.f.shape[1] == 3 else np.concatenate([self.f[:, [0, 1, 2]], self.f[:, [0, 2, 3]]])


class Thing(dict):
    """An object: what it is and where it stands."""
    def __init__(self, name, data):
        super().__init__()
        self.name, self.data, self.parent, self.piece = name, data, None, None
        self._at, self._turn, self.scale, self._whole = Vector(), Euler(), (1., 1., 1.), None

    location = property(lambda s: s._at, lambda s, v: setattr(s, '_at', Vector(v)))
    rotation_euler = property(lambda s: s._turn, lambda s, v: setattr(s, '_turn', Euler(v)))

    @property
    def matrix_world(self):
        if self._whole is not None:
            return self._whole
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = self._turn.to_matrix().m * np.asarray(self.scale), self._at.v
        return m

    @matrix_world.setter
    def matrix_world(self, m):
        self._whole = np.array(m, 'f8')


class Quiet:
    """Whatever is asked of Blender's state while a set is laid out: nothing happens."""
    def __getattr__(self, name):
        return self

    def __call__(self, *a, **k):
        return self


def install():
    if 'bpy' in sys.modules:
        return
    bpy, mathutils, tree = types.ModuleType('bpy'), types.ModuleType('mathutils'), types.ModuleType('mathutils.bvhtree')
    bpy.data = bpy.context = bpy.ops = bpy.app = Quiet()
    mathutils.Vector, mathutils.Matrix, mathutils.Euler, mathutils.bvhtree, tree.BVHTree = Vector, Matrix, Euler, tree, None
    sys.modules.update({'bpy': bpy, 'mathutils': mathutils, 'mathutils.bvhtree': tree})


assert math.isclose(np.linalg.det(Euler((.3, .5, .7)).to_matrix().m), 1, abs_tol=1e-9)
