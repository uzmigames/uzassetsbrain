"""A dying body as physics, baked into a clip (used by chain_quadruped_clips.py; numpy and scipy).

Hand-keyed deaths stay stiff on the ground: a keyed body holds its pose where a dead one gives
way joint by joint. Here the clip is authored up to the moment the legs give; from there the body and the legs are rigid
bodies: mass, inertia and contact points measured on the mesh, joints with limits, ground friction, legs that collide
with each other and with the trunk.

Second solver. The first one looked like rubber: it placed every bone by itself and pulled the joints together afterwards (position
based dynamics). To keep them together it needed the masses pressed toward each other, and its muscles were springs whose
damping knew only the two bones at the joint: head and paws threw the trunk about and every joint swung back. Now the
joints themselves are the unknowns (one turn per joint and the pelvis), so a joint cannot open and the masses are those of
the mesh. All forces act at once in one linear system per step, solved implicitly (semi-implicit Euler):
  muscle    a spring toward the authored pose, critically damped against the whole limb that hangs on the joint; it fades
  flesh     joint friction: a dry part, a share of the weight the joint carries (a dead joint stops where it is and stays),
            and a viscous part
  slack     what is left of a pull toward a half-bent limb, far weaker than the weight
Ground, limbs, joint limits and the tendons of the hind legs (hock and knee fold together) are inequalities on the speeds
of that step: they stop, they never throw back. fall_quality.py measures the result."""
from __future__ import annotations

import numpy as np
from scipy.linalg import lapack
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

G_ACC = np.array([0.0, 0.0, -9.81])
DENSITY = 1000.0
# joint limits in degrees about the rest axes: pitch, lean, turn. A knee, an elbow, a hock and a wrist bend one way only. The
# trunk is a rib cage on a stiff back: it gives in the loin, a little
LIMITS = {'spine_01': ((-8, 12), 5, 6), 'spine_02': ((-6, 8), 4, 5), 'chest': ((-3, 5), 3, 3),
          'neck': ((-42, 38), 22, 38), 'head': ((-38, 34), 16, 28), 'jaw': ((-16, 40), 2, 2),
          'upperarm': ((-70, 50), 36, 18), 'forearm': ((-95, 14), 6, 6), 'wrist': ((-14, 72), 8, 8),
          'hand': ((-28, 34), 10, 8), 'toe_front': ((-20, 46), 5, 5),
          'thigh': ((-62, 46), 32, 16), 'shin': ((-14, 80), 6, 6), 'hock': ((-86, 14), 6, 6),
          'foot': ((-34, 34), 10, 8), 'toe_back': ((-20, 46), 5, 5)}
# share of the weight on a joint that its dry friction holds: a trunk is packed with flesh, a limb is nearly free
DRY = {'spine_01': 0.5, 'spine_02': 0.5, 'chest': 0.5, 'neck': 0.24, 'jaw': 0.3}
# the tendons of a hind leg: the hock folds with the knee, up to this play in degrees. Without them a loaded leg gives at the
# hock alone and the creature ends on its knees with the rump in the air
TENDON = 28
# the half-bent limb of a dead animal, degrees of pitch from the rest pose
SLACK = {'upperarm': 6, 'forearm': -34, 'wrist': 40, 'hand': 10, 'toe_front': 22, 'thigh': -14, 'shin': 34, 'hock': -34,
         'foot': 14, 'toe_back': 22, 'neck': -6, 'head': 4, 'jaw': 12, 'spine_01': 5, 'spine_02': 5, 'chest': 3}


def stem(name):
    return name[:-2] if name.endswith(('_l', '_r')) else name


def exp_map(w):
    """Rotation matrices of rotation vectors (..., 3), radians."""
    a = np.linalg.norm(w, axis=-1)[..., None, None]
    K = np.zeros(w.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -w[..., 2], w[..., 1], -w[..., 0]
    K[..., 1, 0], K[..., 2, 0], K[..., 2, 1] = w[..., 2], -w[..., 1], w[..., 0]
    s = np.sinc(a / np.pi)
    c = 0.5 * np.sinc(a / (2 * np.pi)) ** 2
    return np.eye(3) + s * K + c * K @ K


def log_map(R):
    """Rotation vectors of rotation matrices (..., 3, 3), for turns well under half a circle."""
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    s = np.linalg.norm(v, axis=-1)
    a = np.arctan2(s, 0.5 * (np.trace(R, axis1=-2, axis2=-1) - 1))
    return v * (a / np.maximum(s, 1e-9))[..., None]


def orthonormal(R):
    x = R[..., :, 0] / np.linalg.norm(R[..., :, 0], axis=-1, keepdims=True)
    y = R[..., :, 1] - (R[..., :, 1] * x).sum(-1, keepdims=True) * x
    y /= np.linalg.norm(y, axis=-1, keepdims=True)
    return np.stack([x, y, np.cross(x, y)], -1)


def dot(a, b):
    return (a * b).sum(-1)


def mul(M, v):
    return np.einsum('...ij,...j->...i', M, v)


def skew(v):
    K = np.zeros(v.shape + (3,))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]
    K[..., 1, 0], K[..., 2, 0], K[..., 2, 1] = v[..., 2], -v[..., 1], v[..., 0]
    return K


def filled(V, T, h):
    """Middles of the cells of size h that lie inside the skin V, T. Along each of the three axes the crossings of every line
    with the skin are counted with their sign, so parts pushed into each other count once; two of the three must say inside,
    so a hole fills nothing. A piece of skin that is an open sheet (a wing) has no inside and is left out."""
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    _, piece = connected_components(coo_matrix((np.ones(len(e), np.int8), e.T), (len(V), len(V))), directed=False)
    edge, count = np.unique(e, axis=0, return_counts=True)
    many = np.bincount(piece[edge[:, 0]], minlength=piece.max() + 1)
    rim = np.bincount(piece[edge[count == 1, 0]], minlength=piece.max() + 1)
    T = T[(rim <= 0.02 * many)[piece[T[:, 0]]]]
    low = V.min(0) - 1.5 * h
    grid = np.ceil((V.max(0) + 1.5 * h - low) / h).astype(int)
    votes = np.zeros(grid, np.int8)
    for turn in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):                 # the last axis is the line
        P = ((V[T] - low) / h - 0.5)[..., turn]                    # cell i has its middle at i
        a, e1, e2 = P[:, 0], P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
        face = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        lo, hi = np.ceil(P[..., :2].min(1)).astype(int), np.floor(P[..., :2].max(1)).astype(int)
        cells = np.zeros(grid[list(turn)], np.int16)
        span = hi - lo + 1
        ok = (span > 0).all(1) & (np.abs(face) > 1e-12)
        for w in np.unique(span[ok], axis=0):
            t = np.flatnonzero(ok & (span == w).all(1))
            i, j = (k.ravel() for k in np.meshgrid(np.arange(w[0]), np.arange(w[1]), indexing='ij'))
            x, y = lo[t, 0, None] + i, lo[t, 1, None] + j
            dx, dy = x - a[t, 0, None], y - a[t, 1, None]
            u = (dx * e2[t, 1, None] - dy * e2[t, 0, None]) / face[t, None]
            v = (dy * e1[t, 0, None] - dx * e1[t, 1, None]) / face[t, None]
            on = (u >= 0) & (v >= 0) & (u + v < 1)
            z = np.floor(a[t, 2, None] + u * e1[t, 2, None] + v * e2[t, 2, None]).astype(int)
            np.add.at(cells, (x[on], y[on], np.clip(z[on], 0, cells.shape[2] - 1)), np.broadcast_to(np.sign(face[t, None]), on.shape)[on].astype(np.int16))
        votes += (np.cumsum(cells[:, :, ::-1], axis=2, dtype=np.int16)[:, :, ::-1] > 0).transpose(np.argsort(turn))
    inside = votes > 1
    return low + (np.argwhere(inside) + 0.5) * h


def solid(mesh, held, n, height):
    """(volume, middle, inertia about the middle for density 1) of the n parts a skin is dealt out to (held: part of every
    vertex, -1 none): what lies inside the skin belongs to the part of the nearest skin. A part too thin for the cells
    counts as an ellipsoid in its box."""
    h = 0.006 * height
    if 'filled' not in mesh:
        X = filled(mesh['V'], mesh['T'], h)
        mesh['filled'] = X, cKDTree(mesh['V']).query(X, workers=1)[1]
    X, near = mesh['filled']
    part = held[near]
    volume, middle, inertia = np.zeros(n), np.zeros((n, 3)), np.zeros((n, 3, 3))
    for i in range(n):
        P = X[part == i]
        if len(P) >= 60:
            volume[i], middle[i] = len(P) * h ** 3, P.mean(0)
            C = (P - middle[i]).T @ (P - middle[i]) * h ** 3 + np.eye(3) * volume[i] * h * h / 12
        else:
            P = mesh['V'][held == i]
            if len(P) < 4:
                continue
            turn = np.linalg.svd(P - P.mean(0), full_matrices=False)[2]
            own = (P - P.mean(0)) @ turn.T
            size = np.maximum(np.ptp(own, 0), 2 * h)
            volume[i], middle[i] = 0.5 * np.prod(size), P.mean(0) + turn.T @ (0.5 * (own.min(0) + own.max(0)))
            C = volume[i] * turn.T @ np.diag(size ** 2 / 20) @ turn
        inertia[i] = np.eye(3) * np.trace(C) - C
    return volume, middle, inertia


class Body:
    """The simulated bones of a skeleton: trunk, legs, paws. A bone that is not simulated (shoulder blade) goes with the
    one above it; the chains are left out (they have their own dynamics)."""

    def __init__(self, s, trunk):
        self.s = s
        self.bones = [s.index[n] for n in trunk] + [b for leg in s.legs.values() for b in (*leg['solved'], leg['foot'], leg['toe'])]
        self.bones.sort()
        self.at = {b: i for i, b in enumerate(self.bones)}
        self.names = [s.names[b] for b in self.bones]
        n = len(self.bones)
        chain = {s.index[b] for c in s.chains for b in c['bones']}
        carrier = np.full(len(s.names), -1)
        for b in range(len(s.names)):
            carrier[b] = self.at[b] if b in self.at else (-1 if b in chain or s.parent[b] < 0 else carrier[s.parent[b]])
        self.carrier = carrier
        self.parent = [-1 if s.parent[b] < 0 else carrier[s.parent[b]] for b in self.bones]
        held = carrier[s.mesh['owner']]
        V = s.mesh['V']
        self.points, self.radius = [], np.zeros(n)
        self.begin = np.zeros(n)                                    # share of a bone from which on it touches other limbs
        self.flat = np.zeros(n)                                     # metres the ground's push can shift under a soft part
        self.grip = np.ones(n)                                      # share of the ground's friction every part has
        way = np.random.default_rng(1).normal(size=(60, 3))         # directions whose farthest vertices touch the ground
        for i, b in enumerate(self.bones):
            P = V[held == i]
            a, z = s.head[b], s.tail[b]
            if len(P) < 12:                                         # a bone inside another part's skin
                P = np.vstack([P, a + np.linspace(0, 1, 9)[:, None] * (z - a)])
            axis = (z - a) / max(np.linalg.norm(z - a), 1e-9)
            off = P - a
            self.radius[i] = np.clip(np.percentile(np.linalg.norm(off - np.outer(off @ axis, axis), axis=1), 50), 0.008 * s.height, 0.12 * s.height)
            self.points.append(np.unique(P[np.argmax(P @ way.T, 0)], axis=0))
        self.weigh(s.mesh, held, s.height)
        self.points = [p - c for p, c in zip(self.points, self.com)]
        self.joints = np.array([i for i in range(n) if self.parent[i] >= 0])
        self.up = np.array([self.parent[i] for i in self.joints])
        self.low, self.high, self.slack = self.joint_rules()
        self.ties = self.tendons()
        # what may hit what: leg against the other leg of the pair, legs against the trunk, the skull against the paws
        group = {i: ('trunk', '') for i in range(n)}
        for key, leg in s.legs.items():
            for b in (*leg['solved'], leg['foot'], leg['toe']):
                group[self.at[b]] = key
        self.pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if group[i] != group[j] and self.parent[j] != i
                      and not (stem(self.names[j]) in ('upperarm', 'thigh') and group[i][0] == 'trunk')]

    def weigh(self, mesh, held, height):
        """Mass, middle and inertia of every part, from the volume its skin encloses. A bone with hardly any skin of its own
        (inside another part) weighs as a rod a fiftieth of the creature's height thick."""
        volume, self.com, inertia = solid(mesh, held, len(self.bones), height)
        least = np.pi / 4 * (0.02 * height) ** 2
        for i, b in enumerate(self.bones):
            along = self.s.tail[b] - self.s.head[b]
            rod = least * max(np.linalg.norm(along), 0.02 * height)
            if volume[i] < rod:
                volume[i], self.com[i] = rod, self.s.head[b] + 0.5 * along
                inertia[i] = rod * (np.eye(3) * ((along @ along) / 12 + (0.02 * height) ** 2 / 16) - np.outer(along, along) / 12)
        self.mass, inertia = DENSITY * volume, DENSITY * inertia
        self.inv_m, self.inv_i = 1 / self.mass, np.linalg.inv(inertia)

    def tendons(self):
        """(joint of the hock, joint of the knee) of every hind leg; the two fold in opposite senses."""
        at = {self.names[i]: j for j, i in enumerate(self.joints)}
        return np.array([(j, at['shin' + k[4:]]) for k, j in at.items() if stem(k) == 'hock' and 'shin' + k[4:] in at], int).reshape(-1, 2)

    def dryness(self):
        """Share of the weight on every joint that its dry friction holds."""
        return np.array([DRY.get(stem(self.names[i]), DRY.get(self.names[i].split('_')[0], 0.16)) for i in self.joints])

    def joint_rules(self):
        """(low, high, slack) of every joint: limits as rotation vectors about the rest axes, radians, and the turn of the
        limp joint. Another body plan overrides it (hexapod_clips.TickBody)."""
        lim = [LIMITS[stem(self.names[i])] for i in self.joints]
        return (np.radians([[l[0][0], -l[1], -l[2]] for l in lim]), np.radians([[l[0][1], l[1], l[2]] for l in lim]),
                exp_map(np.radians([[SLACK.get(stem(self.names[i]), 0), 0, 0] for i in self.joints]).astype(float)))


def capsules(b, x, R):
    """Segments of the simulated bones (heads and tails) in the world."""
    ids = b.bones
    head = b.s.head[ids] + b.begin[:, None] * (b.s.tail[ids] - b.s.head[ids])
    return x + mul(R, head - b.com), x + mul(R, b.s.tail[ids] - b.com)


def closest(a0, a1, b0, b1):
    """Closest points of segments a and b, batched."""
    u, v, w = a1 - a0, b1 - b0, a0 - b0
    a, e, f, c, d = dot(u, u), dot(v, v), dot(v, w), dot(u, w), dot(u, v)
    den = np.maximum(a * e - d * d, 1e-9)
    s = np.clip((d * f - c * e) / den, 0, 1)
    t = np.clip((d * s + f) / np.maximum(e, 1e-9), 0, 1)
    s = np.clip((t * d - c) / np.maximum(a, 1e-9), 0, 1)
    return a0 + s[..., None] * u, b0 + t[..., None] * v


def left_jacobian_inverse(v):
    """How the turns of a joint change its rotation vector v (..., 3)."""
    a = np.linalg.norm(v, axis=-1)
    K = skew(v)
    half = 0.5 * np.maximum(a, 1e-4)
    k = np.where(a < 1e-3, 1 / 12, (1 - half / np.tan(half)) / np.maximum(a, 1e-4) ** 2)
    return np.eye(3) - 0.5 * K + k[..., None, None] * K @ K


def settle_impulses(W, want, first, mu, start, rounds):
    """Impulses of the inequalities W lam >= want, lam >= 0. The first `first` rows are contacts, three by three (up, and two
    along the ground, held by friction mu, one per contact); the others push one way only. Accelerated projected gradient."""
    m = len(W)
    d = np.diag(W).copy()
    d[:first] = np.repeat(d[:first].reshape(-1, 3).mean(1), 3)
    scale = 1 / np.sqrt(np.maximum(d, 1e-12))
    A, b = W * scale[:, None] * scale[None], want * scale
    x = np.ones(m)
    for _ in range(6):
        x = A @ x
        x /= np.linalg.norm(x)
    step = 0.9 / float(x @ (A @ x))

    def allowed(z):
        up = np.maximum(z[:first:3], 0)
        side = z[:first].reshape(-1, 3)[:, 1:]
        far = np.linalg.norm(side, axis=1)
        z[:first:3] = up
        z[:first].reshape(-1, 3)[:, 1:] = side * np.minimum(1, mu * up / np.maximum(far, 1e-12))[:, None]
        z[first:] = np.maximum(z[first:], 0)
        return z
    lam = allowed(start / scale)
    y, t = lam.copy(), 1.0
    for _ in range(rounds):
        new = allowed(y - step * (A @ y - b))
        move = new - lam
        if (y - new) @ move > 0:                                   # it overshoots: start the momentum again
            y, t = new, 1.0
        else:
            t1 = 0.5 * (1 + np.sqrt(1 + 4 * t * t))
            y, t = new + (t - 1) / t1 * move, t1
        lam = new
        if np.abs(move).max() < 1e-6 * (1 + np.abs(lam).max()):
            break
    return lam * scale


def fall(s, trunk, G, H, start, tone, aim=None, kick=None, until=None, friction=0.75, flesh=5.0, slack_hz=0.3, substeps=8, rounds=60, fps=30, touch=0.0, make=None, limp_after=(0.0, 0.0)):
    """Let the body go at sample start of the evaluated clip (world turns G, heads H).

    tone: (samples, bones of Body) strength of the muscle in Hz toward the authored pose, per sample, critically damped;
    aim: extra pitch of the target in degrees, same shape (a last twitch); kick: (speed, spin) a blow gives the whole body,
    m/s and rad/s about its middle; until: the last simulated sample; flesh: how fast a joint loses its speed beside its dry
    friction, 1/s; slack_hz: the pull of a limp joint toward its half-bent rest (0.3 is under a tenth of the weight, 1 is as
    strong as the weight); make: the Body class of another body plan; limp_after: samples after start over which the soft
    parts of Body.flat lose their tension and stop rolling. Returns (turns of the simulated bones (samples, bones, 3, 3),
    heads of the pelvis (samples, 3), Body, report)."""
    b = (make or Body)(s, trunk)
    frames, n = len(G), len(b.bones)
    ids = np.array(b.bones)
    J, U = b.joints, b.up
    root = b.at[s.index[trunk[0]]]
    dt = 1.0 / fps / substeps
    end = frames - 1 if until is None else until
    Gs = G[:, ids]
    R, back = Gs[start].copy(), max(start - 1, 0)
    arm = np.zeros((n, 3))                                         # from the head of the bone above to its own, in the bone above
    arm[J] = np.einsum('jki,jk->ji', R[U], H[start][ids[J]] - H[start][ids[U]])
    mid = b.com - s.head[ids]
    above = np.eye(n)                                              # above[b, a]: b hangs on the joint of a
    for j, p in zip(J, U):
        above[j] += above[p]
    levels, depth = [], above.sum(1).astype(int)
    for k in range(2, depth.max() + 1):
        levels.append((np.flatnonzero(depth[J] == k)))
    inertia = np.linalg.inv(b.inv_i)
    root_i = np.linalg.cholesky(inertia)
    root_m = np.sqrt(b.mass)
    size = 3 + 3 * n
    turn_of = lambda a: 3 + 3 * a                                  # the unknowns: speed of the pelvis, then the turn at every joint

    def places(R, p0):
        p = np.zeros((n, 3))
        p[root] = p0
        for k in levels:
            p[J[k]] = p[U[k]] + mul(R[U[k]], arm[J[k]])
        return p, p + mul(R, mid)

    p, x = places(R, H[start, ids[root]])
    # the state the clip hands over, and the blow
    w = log_map(Gs[start] @ np.swapaxes(Gs[back], -1, -2)) * fps
    v0 = (H[start, ids[root]] - H[back, ids[root]]) * fps
    if kick is not None:
        middle = (x * b.mass[:, None]).sum(0) / b.mass.sum()
        v0 = v0 + np.asarray(kick[0], float) + np.cross(np.asarray(kick[1], float), p[root] - middle)
        w = w + np.asarray(kick[1], float)
    turns = w.copy()
    turns[J] -= w[U]
    u = np.concatenate([v0, turns.ravel()])
    # the limits: a joint that is already past one in the authored pose keeps that room
    axes = getattr(b, 'axes', None)                                # (joints, 3, 3): the limits are about these columns, not the world axes of rest
    axes = np.tile(np.eye(3), (len(J), 1, 1)) if axes is None else axes
    bent = lambda: log_map(np.swapaxes(R[U], -1, -2) @ R[J])
    now = np.einsum('jki,jk->ji', axes, bent())
    low, high = np.minimum(b.low, now - 0.02), np.maximum(b.high, now + 0.02)
    ties = np.asarray(getattr(b, 'ties', ()), int).reshape(-1, 2)
    play = np.maximum(np.radians(TENDON), np.abs(now[ties].sum(1)[:, 0]) + 0.02)
    held = np.swapaxes(Gs[:, U], -1, -2) @ Gs[:, J]                # the authored pose, joint by joint
    if aim is None:
        aim = np.zeros((frames, n))
    # what hangs on a joint: inertia about it and weight on it, the lighter side of the two
    hang = np.zeros(len(J)), np.zeros(len(J))
    for k, j in enumerate(J):
        sides = []
        for on in (above[:, j] > 0, above[:, j] == 0):
            r = x[on] - p[j]
            sides.append((float((np.trace(inertia[on], axis1=1, axis2=2) / 3 + b.mass[on] * (r ** 2).sum(1) * 2 / 3).sum()),
                          9.81 * float(np.linalg.norm((b.mass[on, None] * r).sum(0)))))
        hang[0][k], hang[1][k] = 1 / (1 / sides[0][0] + 1 / sides[1][0]), min(sides[0][1], sides[1][1])
    dry = b.dryness() * hang[1]
    grip = getattr(b, 'grip', np.ones(n))
    # limbs against each other
    pi, pj = (np.array(q, int) for q in zip(*b.pairs)) if b.pairs else (np.zeros(0, int), np.zeros(0, int))
    a0, a1 = capsules(b, x, R)
    c0, c1 = closest(a0[pi], a1[pi], a0[pj], a1[pj])
    room = np.minimum(b.radius[pi] + b.radius[pj], np.linalg.norm(c0 - c1, axis=-1) * 0.98)
    # the points that meet the ground
    count = max(len(k) for k in b.points)
    pts, real = np.zeros((n, count, 3)), np.zeros((n, count), bool)
    for i, k in enumerate(b.points):
        pts[i, :len(k)], real[i, :len(k)] = k, True
    out_R, out_p = [R.copy()], [p[root].copy()]
    load, warm, slips = np.zeros(n), {}, 0.0
    eye = np.eye(3)

    for f in range(start, end):
        for k in range(substeps):
            g = f + (k + 1) / substeps
            f1 = min(int(g), frames - 1)
            hz = (tone[f] + (tone[f + 1] - tone[f]) * (g - f))[J]
            pitch = np.zeros((len(J), 3))
            pitch[:, 0] = np.radians(aim[f] + (aim[f + 1] - aim[f]) * (g - f))[J]
            limp = np.clip((g - start - limp_after[0]) / max(limp_after[1] - limp_after[0], 1e-6), 0, 1)
            still = np.clip((g - end) / 20 + 1, 0, 1) if end == frames - 1 else 0.0                  # a clip that ends dead ends still
            rest = 0.3 + 10.0 * still
            # the speeds of every middle as a linear map of the unknowns, and the mass matrix
            K = skew(x[:, None] - p[None]) * above[:, :, None, None]
            Jv = np.zeros((n, 3, size))
            Jv[:, :, :3] = eye
            Jv[:, :, 3:] = -K.transpose(0, 2, 1, 3).reshape(n, 3, 3 * n)
            Fi = np.swapaxes(R @ root_i, -1, -2)
            Jw = (above[:, None, :, None] * Fi[:, :, None, :]).reshape(n, 3, 3 * n)
            stack = np.concatenate([(Jv * root_m[:, None, None]).reshape(3 * n, size),
                                    np.concatenate([np.zeros((3 * n, 3)), Jw.reshape(3 * n, 3 * n)], 1)])
            M = stack.T @ stack
            rel = u[3:].reshape(n, 3)
            w = above @ rel
            arms = p[:, None] - p[None]
            vo = u[:3] + (above[:, :, None] * np.cross(rel[None], arms)).sum(1)
            vx = mul(Jv, u)
            bias = (above[:, :, None] * np.cross(rel[None], vx[:, None] - vo[None])).sum(1)
            Iw = R @ inertia @ np.swapaxes(R, -1, -2)
            force = np.einsum('bij,bi->j', Jv, b.mass[:, None] * (G_ACC - bias))
            force[3:] -= (above.T @ np.cross(w, mul(Iw, w))).ravel()
            rhs = M @ u + dt * force
            M *= 1 + dt * rest
            # joints: muscle, slack, viscous and dry friction
            stiff, soft = hang[0] * (2 * np.pi * hz) ** 2, hang[0] * (2 * np.pi * slack_hz) ** 2
            here = np.swapaxes(R[J], -1, -2)
            turn = exp_map(pitch)
            pull = (stiff[:, None] * log_map(R[U] @ held[f1] @ turn @ here) + soft[:, None] * log_map(R[U] @ b.slack @ turn @ here))
            drag = hang[0] * (2 * (2 * np.pi * hz) + 2 * (2 * np.pi * slack_hz) + flesh) + (1 + 5 * still) * dry / np.maximum(np.linalg.norm(rel[J], axis=1), 0.02)
            at = (turn_of(J)[:, None] + np.arange(3)).ravel()
            rhs[at] += dt * pull.ravel()
            M[at, at] += np.repeat(dt * drag + dt * dt * (stiff + soft), 3)
            i = np.flatnonzero(load * b.flat * limp > 0)           # a limp bag lies on a flat spot: it does not roll like a ball
            for q in i:
                Q = (above[q][None, :, None] * eye[:2, None, :]).reshape(2, 3 * n)
                M[3:, 3:] += dt * load[q] * b.flat[q] * limp / max(np.linalg.norm(w[q, :2]), 0.05) * Q.T @ Q
            L, bad = lapack.dpotrf(M, lower=1)
            free, bad = lapack.dpotrs(L, rhs, lower=1)
            # the ground: the lowest points of every part that can reach it within this step
            r = np.einsum('bij,bkj->bki', R, pts)
            z = np.where(real, x[:, None, 2] + r[..., 2] - touch, 9.0)
            order = np.argsort(z, 1)[:, :6]
            who = np.repeat(np.arange(n), order.shape[1])
            which = order.ravel()
            gap = z[who, which]
            on = gap < 0.004 + 1.5 * dt * np.maximum(-(vx[who, 2] - 0.3), 0) + dt * np.linalg.norm(w[who], axis=1) * np.linalg.norm(r[who, which], axis=1)
            who, which, gap = who[on], which[on], gap[on]
            spot = x[who] + r[who, which]
            Jg = np.zeros((len(who), 3, size))
            Jg[:, :, :3] = eye
            Jg[:, :, 3:] = -(skew(spot[:, None] - p[None]) * above[who][:, :, None, None]).transpose(0, 2, 1, 3).reshape(len(who), 3, 3 * n)
            rows, want = [Jg[:, [2, 0, 1]].reshape(-1, size)], [np.stack([np.where(gap > 0, -gap / dt, np.minimum(-0.1 * gap / dt, 0.2)), 0 * gap, 0 * gap], 1).ravel()]
            keys = [(int(i), int(j)) for i, j in zip(who, which)]
            # limbs against each other and against the trunk
            a0, a1 = capsules(b, x, R)
            c0, c1 = closest(a0[pi], a1[pi], a0[pj], a1[pj])
            d = c0 - c1
            far = np.linalg.norm(d, axis=-1)
            m = np.flatnonzero(far < room + 0.02)
            if len(m):
                nrm = d[m] / np.maximum(far[m], 1e-9)[:, None]
                Jp = np.zeros((len(m), size))
                for side, sign in ((pi[m], 1.0), (pj[m], -1.0)):
                    lever = np.cross((c0 if sign > 0 else c1)[m][:, None] - p[None], nrm[:, None]) * above[side][:, :, None]
                    Jp[:, 3:] += sign * lever.reshape(len(m), 3 * n)
                rows.append(Jp)
                gap = far[m] - room[m]
                want.append(np.where(gap > 0, -gap / dt, np.minimum(-0.1 * gap / dt, 0.3)))
                keys += [(-1, int(i)) for i in m]
            # joint limits
            vec = bent()
            own = np.einsum('jki,jk->ji', axes, vec)
            lead = 0.05 + dt * np.linalg.norm(rel[J], axis=1)[:, None]
            change = np.swapaxes(axes, -1, -2) @ left_jacobian_inverse(vec) @ np.swapaxes(R[U], -1, -2)
            for sign, left in ((-1.0, high - own), (1.0, own - low)):
                j, c = np.nonzero(left < lead)
                if len(j):
                    Jl = np.zeros((len(j), size))
                    Jl[np.arange(len(j))[:, None], turn_of(J[j])[:, None] + np.arange(3)] = sign * change[j, c]
                    rows.append(Jl)
                    want.append(np.where(left[j, c] > 0, -left[j, c] / dt, np.minimum(-0.1 * left[j, c] / dt, 1.0)))
                    keys += [(-2 - int(sign > 0), int(a) * 3 + int(b_)) for a, b_ in zip(j, c)]
            if len(ties):                                          # hock and knee fold together
                both = own[ties, 0].sum(1)
                for sign in (-1.0, 1.0):
                    left = play + sign * both
                    j = np.flatnonzero(left < lead[ties].max(1)[:, 0])
                    if len(j):
                        Jl = np.zeros((len(j), size))
                        for side in ties[j].T:
                            Jl[np.arange(len(j))[:, None], turn_of(J[side])[:, None] + np.arange(3)] = sign * change[side, 0]
                        rows.append(Jl)
                        want.append(np.where(left[j] > 0, -left[j] / dt, np.minimum(-0.1 * left[j] / dt, 1.0)))
                        keys += [(-4 - int(sign > 0), int(a)) for a in j]
            A = np.concatenate(rows)
            if len(A):
                Y, bad = lapack.dtrtrs(L, A.T, lower=1)
                first = 3 * len(who)
                before = np.zeros(len(A))
                for q, key in enumerate(keys):
                    if key in warm:
                        if q < len(who):
                            before[3 * q:3 * q + 3] = warm[key]
                        else:
                            before[2 * len(who) + q] = warm[key]
                lam = settle_impulses(Y.T @ Y, np.concatenate(want) - A @ free, first, friction * grip[who], before, rounds)
                warm = {key: lam[3 * q:3 * q + 3] if q < len(who) else lam[2 * len(who) + q] for q, key in enumerate(keys)}
                load = np.bincount(who, lam[:first:3], n) / dt
                free = free + lapack.dtrtrs(L, Y @ lam, lower=1, trans=1)[0]
                slips = max(slips, float(np.maximum(np.concatenate(want) - A @ free, 0)[np.r_[np.arange(0, first, 3), np.arange(first, len(A))]].max()) if len(A) else 0.0)
            else:
                warm, load = {}, np.zeros(n)
            u = free
            w = above @ u[3:].reshape(n, 3)
            R = orthonormal(exp_map(dt * w) @ R)
            p, x = places(R, p[root] + dt * u[:3])
        out_R.append(R.copy())
        out_p.append(p[root].copy())
    turned, heads = Gs.copy(), H[:, ids[root]].copy()
    turned[start:end + 1], heads[start:end + 1] = np.array(out_R), np.array(out_p)
    turned[end + 1:], heads[end + 1:] = turned[end], heads[end]
    speed = np.linalg.norm(u[:3] + (above[:, :, None] * np.cross(u[3:].reshape(n, 3)[None], x[:, None] - p[None])).sum(1), axis=1).max()
    fell = heads[start:, 2]
    impact = start + int(np.flatnonzero(fell <= fell[-1] + 0.12 * (fell[0] - fell[-1]))[0])
    return turned, heads, b, {'joint_gap_mm': 0.0, 'mass_kg': round(float(b.mass.sum()), 1), 'impact': impact,
                              'speed_at_end_m_s': round(float(speed), 4)}
