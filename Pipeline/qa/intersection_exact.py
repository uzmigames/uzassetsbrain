"""Optional exact-rational confirmation of float gate's failing crossing pairs.

Fractions represent the saved binary float coordinates exactly. No epsilon and
no float narrow-phase helpers participate in this independent plane-cut proof.
Confirmation is evidence; a disagreement never silently releases a float failure.
"""
from fractions import Fraction as F


def confirm_crossing(a, b, shared_points=()):
    def vector(p):
        return tuple(F(float(x)) for x in p)
    def sub(p, q):
        return tuple(x-y for x, y in zip(p, q))
    def dot(p, q):
        return sum(x*y for x, y in zip(p, q))
    def cross(p, q):
        return (p[1]*q[2]-p[2]*q[1], p[2]*q[0]-p[0]*q[2], p[0]*q[1]-p[1]*q[0])
    a, b = list(map(vector, a)), list(map(vector, b))
    na, nb = cross(sub(a[1], a[0]), sub(a[2], a[0])), cross(sub(b[1], b[0]), sub(b[2], b[0]))
    direction = cross(na, nb)
    if not any(direction):
        return dict(confirmed=False, reason='Exact planes parallel or degenerate')
    def cut(tri, plane_point, normal):
        distances = [dot(sub(p, plane_point), normal) for p in tri]
        points = [p for p, d in zip(tri, distances) if d == 0]
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if distances[i]*distances[j] < 0:
                t = distances[i]/(distances[i]-distances[j])
                points.append(tuple(x+t*(y-x) for x, y in zip(tri[i], tri[j])))
        return [dot(p, direction) for p in points]
    pa, pb = cut(a, b[0], nb), cut(b, a[0], na)
    if not pa or not pb:
        return dict(confirmed=False, reason='No exact plane cut')
    lo, hi = max(min(pa), min(pb)), min(max(pa), max(pb))
    shared = [dot(vector(p), direction) for p in shared_points]
    legal = bool(shared) and lo >= min(shared) and hi <= max(shared)
    positive = hi > lo and not legal
    return dict(confirmed=positive, reason='Positive exact overlap beyond shared simplex' if positive else 'No illegal positive exact overlap',
                projected_interval=[str(lo), str(hi)],
                length_squared_mm2=str((hi-lo)**2 / dot(direction, direction)) if hi >= lo else '0')
