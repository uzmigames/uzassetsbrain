"""The range of motion of a rig, without Blender: the same poses, counts, verdict and files as quadruped_rom_blender.py, and as rom_where_blender.py of the Giant Quadruped that runs it.

  python Pipeline/rig/body_rom.py --rig RIG --out DIR --poses POSES.json [--height M] [--patches] [--no-pictures]

RIG: the rig.uzsource of body_rig.py; a .blend is taken too, UzToolbox reads it. The one mesh <Name>_Low, triangles.
POSES: {"poses": {pose: {bone: [axis, degrees]}}, "limits": {count: most}, "pose_limits": {pose: {count: most}}, "skinned": true, "views": {name: degrees}}; the first pose is the rest, {}. The turns are
about the head of a bone as it stands, from the root outwards: X (positive turns a hanging bone forward), Y, Z or a vector, in the axes of the world; ["MOVE", [x, y, z]] in metres; a bone that turns and
moves has its second entry under its name with an x.
Per pose: stretched edges, triangles inside out (rom_skin_metrics.py), pairs of triangles that cross and did not at rest, sorted into contacts inside a joint and collisions; `skinned`: a joint reaches over
two links, without it over the cut between two rigid pieces. A pose that names a bone the rig does not have ends the run. Writes DIR/rom-report.json.
--height M (metres, 1080 pixels of a picture): DIR/where-<pose>.npz: the posed points, the triangles inside out, the pairs that cross and how many pixels of each such triangle 16 cameras see (8 directions, 10
and 35 degrees above the ground). --patches: also DIR/patch-<pose>-<camera>.png, red inside out, blue any other surface from its back; computed here, without the graphics card.
Pictures for the eye, by UzCatalog: DIR/review/rom-<pose>-<view>.png, the bones in them in DIR/review/rom-bones.json, DIR/review/weights-<view>.png. Limits and measures: Docs/analysis/blender-free/13-clips.md."""
import argparse
import contextlib
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene'), str(HERE.parent / 'creature')]
import body_clips  # noqa: E402
import rom_skin_metrics  # noqa: E402
import toolbox  # noqa: E402
from mesh_crossings import _pierce as pierce  # noqa: E402

AXES = {'X': (-1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}
TOUCH = .002                   # metres: triangles nearer than this at rest that move together only repeat their contact at rest
REACH = .04                    # metres round the cut between two rigid pieces that belong to their joint
EYES = np.array([(math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)) for e in map(math.radians, (10, 35)) for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
PATCH = (1700, 1500)           # pixels of a patch picture
PICTURE = (1200, 900)
WORKERS = 6                    # poses side by side
VIEWS = {'side': 90, 'three_quarter': 45}


class Refused(Exception):
    pass


class Body:
    """The rig as arrays: points, triangles, weights and rest frames, and the poses on it."""
    def __init__(self, scene, mesh):
        self.V, self.T = np.asarray(mesh['positions'], np.float64), np.asarray(mesh['corners'], np.int64).reshape(-1, 3)
        own = mesh['corner_normals'] if 'corner_normals' in mesh else mesh['vertex_normals'][self.T.ravel()] if 'vertex_normals' in mesh else None
        self.normals = None if own is None else np.asarray(own, np.float64)                                 # of the corners
        self.names, self.parent = [b['name'] for b in scene['bones']], [b['parent'] for b in scene['bones']]
        self.rest, self.length = scene['rest'].astype(np.float64), [b['length'] for b in scene['bones']]
        self.order = body_clips.levels(scene)
        skin = mesh['skin']
        self.rows, self.cols = np.repeat(np.arange(len(self.V)), np.diff(skin['offsets'].astype(np.int64))), skin['bones'].astype(np.int64)
        self.weights = np.zeros((len(self.V), len(self.names)))
        self.weights[self.rows, self.cols] = skin['weights']
        total = self.weights.sum(1, keepdims=True)
        if (total < 1e-6).any():
            raise Refused(f'{int((total < 1e-6).sum())} vertices without weight, the first {np.flatnonzero(total[:, 0] < 1e-6)[:5].tolist()}')
        self.weights /= total
        self.vals = self.weights[self.rows, self.cols]
        strongest = np.lexsort((-self.vals, self.rows))                    # of equals the first one of the vertex
        self.owner = self.cols[strongest[np.unique(self.rows[strongest], return_index=True)[1]]]
        held = {i for i, b in enumerate(scene['bones']) if b.get('deform', True)} | set(self.cols.tolist())
        self.link = np.array([p if i in held and p in held else -1 for i, p in enumerate(self.parent)])      # parents among the bones that may hold skin
        slots = [scene['materials'][k]['name'] for k in mesh.get('materials', ())]
        used = mesh.get('face_materials', np.zeros(len(self.T), int))
        self.hair = np.isin(used, [k for k, n in enumerate(slots) if n in ('Hair', 'Mane')])
        e = np.unique(np.sort(np.concatenate([self.T[:, [0, 1]], self.T[:, [1, 2]], self.T[:, [2, 0]]]), 1), axis=0)
        own = np.zeros(len(self.V), bool)
        own[self.T[self.hair]] = True
        self.edges, self.bone_edge = e, ~own[e].any(1)

    def moved(self, turns, pose=''):
        """What the pose does to every bone, (bones, 4, 4), rest to pose."""
        out, todo = np.tile(np.eye(4), (len(self.names), 1, 1)), []
        for name, way in turns.items():
            bone = name[:-1] if name.endswith('x') and name[:-1] in self.names else name
            if bone not in self.names:
                raise Refused(f'pose {pose}: bones missing from the rig: {[bone]}')
            i, depth = self.names.index(bone), 0
            j = i
            while self.parent[j] >= 0:
                j, depth = self.parent[j], depth + 1
            todo.append((depth, i, way))
        below = {}
        for i in reversed(self.order):
            below[i] = [i] + [k for c in below for k in below[c] if self.parent[c] == i]
        for _, i, (axis, amount) in sorted(todo, key=lambda t: t[0]):
            step = np.eye(4)
            if axis == 'MOVE':
                step[:3, 3] = amount
            else:
                way = np.array(AXES[axis] if isinstance(axis, str) else axis, float)
                half = math.radians(amount) / 2
                step[:3, :3] = body_clips.matrices(np.r_[math.cos(half), math.sin(half) * way / np.linalg.norm(way)])
                head = (out[i] @ self.rest[i])[:3, 3]
                step[:3, 3] = head - step[:3, :3] @ head
            out[below[i]] = step @ out[below[i]]
        return out

    def skin(self, moves):
        co = np.einsum('nij,nj->ni', moves[self.cols, :3, :3], self.V[self.rows]) + moves[self.cols, :3, 3]
        return np.stack([np.bincount(self.rows, co[:, k] * self.vals, len(self.V)) for k in range(3)], 1)

    def attributes(self, co, moves):
        """The corners of a pose for a GLB: points and normals, +Y up."""
        from check_views import upright
        linear = np.stack([np.stack([np.bincount(self.rows, moves[self.cols, i, j] * self.vals, len(co)) for j in range(3)], 1) for i in range(3)], 1)
        corners, n = self.T.ravel(), np.repeat(np.cross(co[self.T[:, 1]] - co[self.T[:, 0]], co[self.T[:, 2]] - co[self.T[:, 0]]), 3, 0)
        if self.normals is not None:
            cofactor = np.cross(linear[:, [1, 2, 0]], linear[:, [2, 0, 1]])         # turns a normal as the inverse transpose does, without dividing
            n = np.einsum('nij,nj->ni', cofactor[corners], self.normals)
        return {'POSITION': upright(co[corners]), 'NORMAL': upright(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20))}


def candidates(low, high, split):
    """Pairs of boxes that meet, i before j. `split`: only one of the first `split` with one of the others. Every box is laid into the cells it reaches; a pair counts in the one cell where its overlap begins."""
    size = high - low
    cell = max(float(np.percentile(size.max(1), 90)), 1e-6)
    ground = low.min(0)
    a, b = np.floor((low - ground) / cell).astype(np.int64), np.floor((high - ground) / cell).astype(np.int64)
    n = b - a + 1
    count = n.prod(1)
    who = np.repeat(np.arange(len(low)), count)
    k = np.arange(len(who)) - np.repeat(np.cumsum(count) - count, count)
    at = a[who] + np.stack([k % n[who, 0], k // n[who, 0] % n[who, 1], k // (n[who, 0] * n[who, 1])], 1)
    span = b.max(0) + 1
    key = (at[:, 2] * span[1] + at[:, 1]) * span[0] + at[:, 0]
    order = np.lexsort((who, key))
    key, who, at = key[order], who[order], at[order]
    end = np.searchsorted(key, key, 'right')
    more = end - np.arange(len(key)) - 1
    out, begin = [], np.r_[0, np.cumsum(more)]
    for first in range(0, len(key), 200_000):
        rows = np.arange(first, min(first + 200_000, len(key)))
        i = np.repeat(rows, more[rows])
        j = i + 1 + np.arange(len(i)) - (np.repeat(begin[rows], more[rows]) - begin[first])
        p, q = who[i], who[j]
        if split:
            keep = (p < split) & (q >= split)
            i, p, q = i[keep], p[keep], q[keep]
        keep = ((low[p] <= high[q]) & (high[p] >= low[q])).all(1) & (at[i] == np.maximum(a[p], a[q])).all(1)
        out.append(np.stack([p[keep], q[keep]], 1))
    return np.concatenate(out) if out else np.zeros((0, 2), np.int64)


def crossings(co, A, B=None):
    """Pairs of triangles that pass through each other, without a corner in common: rows of A among themselves, i before j, or of A and of B."""
    tri = A if B is None else np.concatenate([A, B])
    if not len(A) or B is not None and not len(B):
        return np.zeros((0, 2), np.int64)
    pairs = candidates(co[tri].min(1), co[tri].max(1), 0 if B is None else len(A))
    ta, tb = tri[pairs[:, 0]], tri[pairs[:, 1]]
    keep = ~(ta[:, :, None] == tb[:, None]).any((1, 2))
    pairs, ta, tb = pairs[keep], ta[keep], tb[keep]
    hit = np.zeros(len(pairs), bool)
    for k in ((0, 1), (1, 2), (2, 0)):
        hit |= pierce(co, ta[:, k], tb) | pierce(co, tb[:, k], ta)
    return pairs[hit] - (0 if B is None else np.array([0, len(A)]))


def to_triangle(p, a, b, c):
    """Distance of points to triangles, row by row: to the face where the foot lies in it, else to the nearest side."""
    def side(u, v):
        d = v - u
        t = np.clip(((p - u) * d).sum(1) / np.maximum((d * d).sum(1), 1e-30), 0, 1)
        return np.linalg.norm(p - u - t[:, None] * d, axis=1)
    n = np.cross(b - a, c - a)
    size = np.linalg.norm(n, axis=1)
    inside = size > 1e-30
    for u, v in ((a, b), (b, c), (c, a)):
        inside &= (np.cross(v - u, p - u) * n).sum(1) >= 0
    face = np.abs(((p - a) * n).sum(1)) / np.maximum(size, 1e-30)
    return np.minimum(np.where(inside, face, np.inf), np.minimum(np.minimum(side(a, b), side(b, c)), side(c, a)))


def only_touched(body, co, ta, tb, moves):
    """Pairs that repeat a contact at rest: near each other there, and carried along together."""
    V, near = body.V, np.full(len(ta), np.inf)
    for k in range(3):
        near = np.minimum(near, np.minimum(to_triangle(V[ta[:, k]], *V[tb].transpose(1, 0, 2)), to_triangle(V[tb[:, k]], *V[ta].transpose(1, 0, 2))))
    m = moves[body.owner[ta[:, 0]]]
    carried = np.einsum('nij,nkj->nki', m[:, :3, :3], V[tb]) + m[:, None, :3, 3]
    return (near < TOUCH) & (np.linalg.norm(carried - co[tb], axis=2).max(1) < TOUCH)


def cuts(body):
    """{two bones: the points where their pieces were cut apart}: points at one place that hang on exactly two bones."""
    _, place = np.unique(np.round(body.V, 6), axis=0, return_inverse=True)
    pairs = np.unique(np.stack([place.ravel(), body.owner], 1), axis=0)
    at, first, count = np.unique(pairs[:, 0], return_index=True, return_counts=True)
    spot = np.zeros(len(at), int)
    spot[place.ravel()[::-1]] = np.arange(len(body.V))[::-1]
    out = {}
    for p, f in zip(at[count == 2], first[count == 2]):
        out.setdefault((int(pairs[f, 1]), int(pairs[f + 1, 1])), []).append(body.V[spot[p]])
    return {k: np.array(v) for k, v in out.items()}


def in_joint(body, g, h, c, d, skinned, cut):
    """Contacts inside a joint, for pairs of triangles of the bones g and h with their middles c and d at rest."""
    link = np.r_[body.link, -2]                          # -1, no parent, looks up -2, which is nobody
    p, q = link[g], link[h]
    same, near = g == h, (p == h) | (q == g)
    if skinned:                                          # one skin: up to two links apart
        return same | near | (p >= 0) & (p == q) | (link[p] == h) | (link[q] == g)
    out = same.copy()
    for k in np.flatnonzero(near & ~same):
        border = cut.get((int(min(g[k], h[k])), int(max(g[k], h[k]))))
        out[k] = border is not None and max(np.linalg.norm(border - x, axis=1).min() for x in (c[k], d[k])) < REACH
    return out


def seen_of(co, tri, failed, scale):
    """(failed, 16): how many pixels of each of these triangles are open to every camera, judged at its middle."""
    out = np.zeros((len(failed), len(EYES)))
    if not len(failed):
        return out
    a, b, c = (co[tri[:, k]] for k in range(3))
    area, middle = np.cross(b - a, c - a)[failed] / 2, (a + b + c)[failed] / 3

    def one(k):
        eye = EYES[k]
        right, up = axes_of(eye)
        flat = np.stack([right, up])
        start = middle + eye * 2e-3
        p, P, deep = start @ flat.T, [x @ flat.T for x in (a, b, c)], np.stack([x @ eye for x in (a, b, c)], 1)
        low, high = np.minimum(np.minimum(*P[:2]), P[2]), np.maximum(np.maximum(*P[:2]), P[2])
        near = np.flatnonzero((low <= p.max(0)).all(1) & (high >= p.min(0)).all(1) & (deep.max(1) > (start @ eye).min()))
        # only triangles whose box holds one of the points, asked on a grid of them
        size = np.maximum((p.max(0) - p.min(0)) / 256, 1e-9)
        cell = np.minimum(((p - p.min(0)) / size).astype(int), 255)
        sums = np.zeros((257, 257), int)
        np.add.at(sums, (cell[:, 0] + 1, cell[:, 1] + 1), 1)
        sums = sums.cumsum(0).cumsum(1)
        i, j = (np.clip(((x[near] - p.min(0)) / size).astype(int), 0, 255) for x in (low, high))
        near = near[sums[j[:, 0] + 1, j[:, 1] + 1] - sums[i[:, 0], j[:, 1] + 1] - sums[j[:, 0] + 1, i[:, 1]] + sums[i[:, 0], i[:, 1]] > 0]
        covered = np.zeros(len(p), bool)
        for part in np.array_split(near, max(len(near) * len(p) // 4_000_000, 1)):
            u, v, w = (x[part] for x in P)
            cross = lambda s, t: (t[:, 0] - s[:, 0]) * (p[:, None, 1] - s[:, 1]) - (t[:, 1] - s[:, 1]) * (p[:, None, 0] - s[:, 0])
            e = np.stack([cross(v, w), cross(w, u), cross(u, v)], -1)
            whole = e.sum(-1)
            hit = ((e >= 0).all(-1) | (e <= 0).all(-1)) & (np.abs(whole) > 1e-18)
            row, col = np.nonzero(hit)
            depth = (e[row, col] / whole[row, col, None] * deep[part][col]).sum(1)
            covered[row[depth > (start[row] @ eye)]] = True
        return np.where(covered, 0, np.abs(area @ eye) * scale ** 2)
    for k in range(len(EYES)):
        out[:, k] = one(k)
    return out


def axes_of(eye):
    """Right and up of a picture seen from `eye`, a direction away from the body."""
    right = np.cross((0, 0, 1), eye)
    right /= np.linalg.norm(right)
    return right, np.cross(eye, right)


def raster(co, tri, face, eye, scale, size=PATCH, back=(206, 206, 208)):
    """The triangles in flat colours, `face` (triangles, 3) from 0 to 255, seen from far away, each pixel the nearest one at its middle; no smoothing."""
    (w, h), (right, up) = size, axes_of(eye)
    p = co - (co.min(0) + co.max(0)) / 2
    x, y, z = (p @ right * scale + w / 2)[tri], (h / 2 - p @ up * scale)[tri], (p @ eye)[tri]
    first, last = (np.clip(np.ceil(v - .5), 0, h).astype(np.int64) for v in (y.min(1), y.max(1)))      # rows whose middle lies in the triangle
    double = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    count = np.where(np.abs(double) > 1e-12, last - first, 0)
    picture, nearest = np.tile(np.array(back, np.uint8), (w * h, 1)), np.full(w * h, -np.inf)
    t = np.repeat(np.arange(len(tri)), count)
    row = first[t] + np.arange(len(t)) - np.repeat(np.cumsum(count) - count, count)
    middle, left, end = row + .5, np.full(len(t), np.inf), np.full(len(t), -np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):                                  # where the row meets the sides
        a, b = y[t, i], y[t, j]
        meets = (a <= middle) != (b <= middle)
        at = x[t, i] + (middle - a) / np.where(meets, b - a, 1) * (x[t, j] - x[t, i])
        left, end = np.where(meets, np.minimum(left, at), left), np.where(meets, np.maximum(end, at), end)
    left, end = (np.clip(np.ceil(np.nan_to_num(v, posinf=0, neginf=0) - .5), 0, w).astype(np.int64) for v in (left, end))
    wide = np.maximum(end - left, 0)
    t, row, middle = (np.repeat(v, wide) for v in (t, row, middle))
    col = np.repeat(left, wide) + np.arange(len(t)) - np.repeat(np.cumsum(wide) - wide, wide)
    dx, dy = col + .5 - x[t, 0], middle - y[t, 0]
    slope_x = ((z[:, 1] - z[:, 0]) * (y[:, 2] - y[:, 0]) - (z[:, 2] - z[:, 0]) * (y[:, 1] - y[:, 0])) / np.where(count > 0, double, 1)
    slope_y = ((z[:, 2] - z[:, 0]) * (x[:, 1] - x[:, 0]) - (z[:, 1] - z[:, 0]) * (x[:, 2] - x[:, 0])) / np.where(count > 0, double, 1)
    deep, at = z[t, 0] + slope_x[t] * dx + slope_y[t] * dy, row * w + col
    np.maximum.at(nearest, at, deep)
    top = np.flatnonzero(deep == nearest[at])[::-1]                        # of two at one place the first triangle
    picture[at[top]] = face[t[top]]
    return picture.reshape(h, w, 3)


def patches(out, pose, co, tri, failed, scale):
    import cv2
    normal = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    for k, eye in enumerate(EYES):
        face = np.full((len(tri), 3), 188, np.uint8)
        face[normal @ eye < 0] = 0, 0, 255
        face[failed] = 255, 0, 0
        cv2.imencode('.png', raster(co, tri, face, eye, scale)[..., ::-1])[1].tofile(str(out / f'patch-{pose}-{k:02d}.png'))


def judge(body, co, moves, tri_bone, at_rest, spec, cut):
    """The entry of one pose, its triangles inside out, the pairs that collide (rows of the triangles without hair) and what crosses at all."""
    T, bone = body.T, ~body.hair
    entry = rom_skin_metrics.edge_metrics(body.V, co, body.edges, body.weights, body.bone_edge)
    looks = rom_skin_metrics.normal_metrics(body.V, co, T, body.weights, moves)
    n0, n1 = (np.cross(x[T[:, 1]] - x[T[:, 0]], x[T[:, 2]] - x[T[:, 0]]) for x in (body.V, co))
    n0 = np.einsum('nij,nj->ni', moves[body.owner[T[:, 0]], :3, :3], n0)
    turned = (n0 * n1).sum(1) / np.maximum(np.linalg.norm(n0, axis=1) * np.linalg.norm(n1, axis=1), 1e-12)

    def fresh(crossing, key, A, B):
        """Those that do not cross at rest and do not only repeat a contact there."""
        code = crossing[:, 0] * len(B) + crossing[:, 1]
        if key not in at_rest:
            at_rest[key] = code
        crossing = crossing[~np.isin(code, at_rest[key])]
        return crossing[~only_touched(body, co, A[crossing[:, 0]], B[crossing[:, 1]], moves)] if len(crossing) else crossing
    new = fresh(crossings(co, tri_bone), 'skin', tri_bone, tri_bone)
    g, h = body.owner[tri_bone[new[:, 0], 0]], body.owner[tri_bone[new[:, 1], 0]]
    middle = body.V[tri_bone].mean(1)
    c, d = middle[new[:, 0]], middle[new[:, 1]]
    joint = in_joint(body, g, h, c, d, spec.get('skinned'), cut)
    far = new[~joint]
    entry.update(inverted_triangles=int(looks['failed'][bone].sum()), new_intersections=len(far), joint_contacts=int(joint.sum()), raw_dominant_inverted_triangles=int((turned[bone] < -.5).sum()),
                 orientation_flipped_triangles=int(looks['flipped'][bone].sum()), degenerate_triangles=int(looks['degenerate'][bone].sum()), invalid_skin_triangles=int(looks['invalid_skin'][bone].sum()))
    stiff = (body.weights > 0).sum(1) == 1
    rigid = stiff[T].all(1) & (body.owner[T] == body.owner[T[:, :1]]).all(1)
    entry['orientation_failure_triangles'] = {}
    for kind, region in (('rigid', rigid), ('blend', ~rigid)):
        ids = np.flatnonzero(bone & region & looks['failed'])
        entry['orientation_failure_triangles'][kind] = {'count': len(ids), 'first_triangle_ids': ids[:12].tolist()}
    names = [tuple(sorted((body.names[i], body.names[j]))) for i, j in zip(g[~joint], h[~joint])]
    where = ((c + d) / 2)[~joint]
    entry['intersecting_bones'] = [[f'{x}/{y}', n, [round(float(v), 3) for v in where[[k for k, name in enumerate(names) if name == (x, y)]].mean(0)]]
                                   for (x, y), n in sorted(Counter(names).items(), key=lambda t: (-t[1], t[0]))[:6]]
    rest_length, length = (np.linalg.norm(x[body.edges[:, 0]] - x[body.edges[:, 1]], axis=1) for x in (body.V, co))
    stretch = np.abs(length / np.maximum(rest_length, 1e-9) - 1)[~body.bone_edge]
    entry['hair_edges_over_25pct'] = round(float((stretch > .25).mean()), 5) if len(stretch) else 0.
    if body.hair.any():
        cards = T[body.hair]
        into = fresh(crossings(co, cards, tri_bone), 'hair', cards, tri_bone)
        entry['hair_bone_contacts'] = len(into)
        pairs = Counter(f'{body.names[i]}>{body.names[j]}' for i, j in zip(body.owner[cards[into[:, 0], 0]], body.owner[tri_bone[into[:, 1], 0]]))
        entry['hair_contact_bones'] = [[k, n] for k, n in sorted(pairs.items(), key=lambda t: (-t[1], t[0]))[:6]]
    return entry, np.flatnonzero(bone & looks['failed']), far


def framed(co, azimuth):
    """[azimuth, elevation, centre, width] of a level view that holds the whole figure."""
    a = math.radians(azimuth)
    right, away = np.array([math.cos(a), math.sin(a), 0]), np.array([math.sin(a), -math.cos(a), 0])
    base = np.stack([right, (0, 0, 1), away])
    flat = co @ base.T
    low, high = flat.min(0), flat.max(0)
    return [azimuth, 0, (low + high) / 2 @ base, float(max(high[0] - low[0], (high[1] - low[1]) * PICTURE[0] / PICTURE[1])) * 1.12]


def in_picture(points, view):
    """Points as shares of the picture from its upper left corner; the frame of UzCatalog has no perspective."""
    azimuth, _, centre, width = view
    a, across = math.radians(azimuth), PICTURE[0] / PICTURE[1]
    p = points - centre
    return np.stack([.5 + p @ (math.cos(a), math.sin(a), 0) / width, .5 - p[:, 2] / width * across], 1)


def pictures(body, posed, out, views):
    """`posed`: {pose: (points, moves)}."""
    import check_views as cv
    import cv2
    review, lines, shots = out / 'review', {}, []
    corners = body.T.ravel()
    faces = np.arange(len(corners), dtype=np.uint32)

    with cv.drawn(review) as draw:
        for pose, (co, moves) in posed.items():
            model = draw.work / f'{pose}.glb'
            cv.write(model, *cv.unshadowed(body.attributes(co, moves), faces), cv.clay({})[0])
            for name, azimuth in views.items():
                view, file = framed(co, azimuth), f'rom-{pose}-{name}.png'
                shots.append((model, cv.seen_from(view, (None, None), PICTURE[0] / PICTURE[1]), review / file))
                stand = moves @ body.rest
                ends = [in_picture(p, view) for p in (stand[:, :3, 3], stand[:, :3, 3] + stand[:, :3, 1] * np.array(body.length)[:, None])]
                lines[file] = [[n, a.tolist(), b.tolist()] for n, a, b in zip(body.names, *ends)]
        # one colour for every bone, on the triangles by their first corner
        colours = np.random.default_rng(5).uniform(40, 255, (1, len(body.names), 3)).astype(np.uint8)
        still, _ = next(iter(posed.values()))
        uv = np.stack([(np.repeat(body.owner[body.T[:, 0]], 3) + .5) / len(body.names), np.full(len(corners), .5)], 1).astype(np.float32)
        tinted = {**body.attributes(still, np.tile(np.eye(4), (len(body.names), 1, 1))), 'TEXCOORD_0': uv}
        cv.write(draw.work / 'weights.glb', *cv.unshadowed(tinted, faces), {'name': 'Bones', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': .6}},
                 [cv2.imencode('.png', np.repeat(colours, 4, 0))[1].tobytes()])
        shots += [(draw.work / 'weights.glb', cv.seen_from(framed(still, azimuth), (None, None), PICTURE[0] / PICTURE[1]), review / f'weights-{name}.png') for name, azimuth in views.items()]
        draw(shots, *PICTURE)
    (review / 'rom-bones.json').write_text(json.dumps(lines), encoding='utf8')


def measure(job, pose, co, moves):
    """The entry of one pose with its verdict, and its files."""
    body, out, spec, scale = (job[k] for k in ('body', 'out', 'spec', 'scale'))
    bones = body.T[~body.hair]
    entry, failed, far = judge(body, co, moves, bones, job['at_rest'], spec, job['cut'])
    limits = {**spec['limits'], **(spec.get('pose_limits') or {}).get(pose, {})}
    entry['technical_status'] = 'pass' if all(entry[k] <= v for k, v in limits.items()) else 'fail'
    if job['patches']:
        patches(out, pose, co, body.T, failed, scale)
    if job['where']:
        np.savez_compressed(out / f'where-{pose}.npz', co=co, tri=body.T, failed=failed, seen=seen_of(co, body.T, failed, scale), far=np.flatnonzero(~body.hair)[far[np.lexsort(far.T[::-1])]])
    return entry


def begin(job):
    global JOB
    JOB = job


def measured(pose, co, moves):
    return measure(JOB, pose, co, moves)


def run(rig, out, spec, height=None, with_patches=False, with_pictures=True):
    out = Path(out).resolve()
    (out / 'review').mkdir(parents=True, exist_ok=True)
    poses = spec['poses']
    if not poses or next(iter(poses.values())):
        raise Refused('the first pose is the rest pose, without a turn')
    with toolbox.working(out / 'rom') as work:
        scene, mesh = body_clips.open_rig(rig, work)
    if not mesh.get('node', mesh['name']).endswith('_Low'):
        raise Refused(f"the mesh of the rig is named <Name>_Low, found {mesh.get('node', mesh['name'])}")
    body = Body(scene, mesh)
    moves = {pose: body.moved(turns, pose) for pose, turns in poses.items()}                           # a bone that is missing ends it before anything is measured
    posed = {pose: (body.skin(m), m) for pose, m in moves.items()}
    job = {'body': body, 'out': out, 'spec': spec, 'cut': {} if spec.get('skinned') else cuts(body), 'scale': 1080 / (height or 9.), 'patches': with_patches, 'where': with_patches or bool(height), 'at_rest': {}}
    first, *others = posed
    report = {first: measure(job, first, *posed[first])}                                               # fills at_rest
    with contextlib.ExitStack() as pool:
        if len(others) > 1:
            workers = pool.enter_context(ProcessPoolExecutor(min(WORKERS, len(others)), initializer=begin, initargs=(job,)))
            waiting = {pose: workers.submit(measured, pose, *posed[pose]) for pose in others}
        else:
            waiting = {}
        if with_pictures:
            pictures(body, posed, out, {**VIEWS, **(spec.get('views') or {})})
        report |= {pose: waiting[pose].result() if waiting else measure(job, pose, *posed[pose]) for pose in others}
    report['technical_status'] = 'pass' if all(v['technical_status'] == 'pass' for v in report.values()) else 'fail'
    (out / 'rom-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--rig', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--poses', required=True)
    p.add_argument('--height', type=float)
    p.add_argument('--patches', action='store_true')
    p.add_argument('--no-pictures', action='store_true')
    a = p.parse_args(argv)
    try:
        report = run(a.rig, a.out, json.loads(Path(a.poses).read_text(encoding='utf8')), a.height, a.patches, not a.no_pictures)
    except (Refused, body_clips.Refused) as why:
        raise SystemExit(f'ROM refused: {why}')
    print('ROM', json.dumps(report))


if __name__ == '__main__':
    main()
