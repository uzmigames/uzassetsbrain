"""Whether the triangles of a low are sound, before a UV, a bake and a rig stand on them. finalize.py writes the answer as `mesh` into low/report.json; the gate `mesh` of the recipe reads it.
checked(points, triangles, high): counts of the mesh by itself, and how much of its surface looks the other way than the high (points, triangles) at the same place.
A border is counted and not judged: garments and strands are open by construction. Pieces that go into each other are not counted: a creature is built that way."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

NO_AREA_MM2 = 1e-6                                          # a face of less is a line
FAULTS = ('non_manifold_edges', 'inconsistent_winding_edges', 'zero_area_faces', 'doubled_faces')


def groups(count, a, b):
    return connected_components(coo_matrix((np.ones(len(a), bool), (a, b)), (count, count)), directed=False)[1]


def topology(points, triangles):
    """(the counts, the piece of every face). Points in metres."""
    p, t = np.asarray(points, float), np.asarray(triangles, np.int64)
    corner = np.arange(3 * len(t))
    a, b = t.ravel(), np.roll(t, -1, 1).ravel()
    after = np.roll(corner.reshape(-1, 3), -1, 1).ravel()
    at, count = np.unique(np.sort(np.c_[a, b], 1), axis=0, return_inverse=True, return_counts=True)[1:]
    at = at.ravel()
    order = np.argsort(at, kind='stable')
    same = at[order][1:] == at[order][:-1]
    one, two = order[:-1][same], order[1:][same]            # two sides of faces that lie on one edge
    turned = a[one] != a[two]
    link = np.r_[one, after[one]], np.r_[np.where(turned, after[two], two), np.where(turned, two, after[two])]
    fan = groups(3 * len(t), *link)                         # the corners of a point that hang together over its edges
    fans = np.bincount(a[np.unique(fan, return_index=True)[1]], minlength=len(p))
    area = np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1) / 2 * 1e6
    piece = np.unique(groups(len(p), a, b)[t[:, 0]], return_inverse=True)[1].ravel()
    return {'pieces': int(piece.max()) + 1, 'border_edges': int((count == 1).sum()), 'non_manifold_edges': int((count > 2).sum()),
            'inconsistent_winding_edges': int((~turned & (count[at[one]] == 2)).sum()), 'zero_area_faces': int((area <= NO_AREA_MM2).sum()),
            'doubled_faces': int(len(t) - len(np.unique(np.sort(t, 1), axis=0))), 'points_of_several_fans': int((fans > 1).sum())}, piece


def facing(points, triangles, high):
    """Per face its area in m2 and whether the nearest face of the high looks the other way."""
    def faces(p, t):
        p = np.asarray(p, float)[np.asarray(t, np.int64)]
        return p.mean(1), np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])

    (middle, normal), (there, other) = faces(points, triangles), faces(*high)
    return np.linalg.norm(normal, axis=1) / 2, (normal * other[cKDTree(there).query(middle, workers=4)[1]]).sum(1) < 0


def inside_out(points, triangles, piece):
    """Closed pieces whose volume is negative. The high does not tell it: next to an eye lies the socket, which looks the other way."""
    p, t = np.asarray(points, float), np.asarray(triangles, np.int64)
    p = p - p.mean(0)
    at, count = np.unique(np.sort(np.c_[t.ravel(), np.roll(t, -1, 1).ravel()], 1), axis=0, return_inverse=True, return_counts=True)[1:]
    is_open = np.bincount(np.repeat(piece, 3), count[at.ravel()] == 1) > 0
    volume = np.bincount(piece, (p[t[:, 0]] * np.cross(p[t[:, 1]], p[t[:, 2]])).sum(1))
    return int((~is_open & (volume < 0)).sum())


def checked(points, triangles, high):
    counts, piece = topology(points, triangles)
    area, away = facing(points, triangles, high)
    return counts | {'faults': sum(counts[k] for k in FAULTS), 'pieces_inside_out': inside_out(points, triangles, piece), 'turned_share': round(float((area * away).sum() / area.sum()), 5)}
