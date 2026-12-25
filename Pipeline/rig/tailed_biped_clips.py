"""Animation set of a biped without arms (the rig of tailed_biped_rig_stage.py): a head as long as the rest of the body on
two digitigrade legs, balanced by a straight tail. System python: numpy + scipy. No Blender; the stage tool is
tailed_biped_anim_stage.py. Every clip is authored here from the measured skeleton; no outside clip is used.

A clip is a set of controls per sample, not bone keys (class Clip): where the body is and how it leans, how the head
looks, how far the jaw is shut, where the ball of each foot stands. `evaluate` turns them into the world pose of every
bone: the legs are solved to the ground, the tail is a chain with mass that trails what the body does and swings against
the head, the jaw muscles stand between the skull and the jaw (Rig.bow). Clips are in place: a planted foot moves back at
exactly the declared speed, `travel` holds the way of a clip that goes somewhere.

The weight of the head: the stance is measured, not typed: the body stands as far back over its feet as its centre of
mass asks (Skeleton.balance), and every clip that stands is judged by the same centre.
A fall is authored up to the blow and is physics from there (limp_body.fall, baked); what gets up steps back to its feet.

Signs: pitch lifts the head, roll leans to the creature's left, yaw looks to its left, degrees; go(left, back, up) in
centimetres of a creature 72 cm high, scaled to this one; jaw 1 = teeth together, 0 = the open rest, -1 = GAPE."""
from __future__ import annotations


import numpy as np

try:
    from . import fall_quality, limp_body, motion_continuity, tailed_biped_pose as tp, tailed_biped_skeleton as body, winged_biped_pose as wp
    from .chain_quadruped_clips import flow, keys
    from .clip_pool import clip_pool
except ImportError:
    import fall_quality
    import limp_body
    import motion_continuity
    import tailed_biped_pose as tp
    import tailed_biped_skeleton as body
    import winged_biped_pose as wp
    from chain_quadruped_clips import flow, keys
    from clip_pool import clip_pool

FPS = 30
X, Y, Z, mul = tp.X, tp.Y, tp.Z, tp.mul
LEG = (*tp.LEG, 'foot')
BEND = np.cos(np.radians(17)), np.sin(np.radians(17))    # most a joint of the tail bends
HANG = np.array([16.0, -34.0, 30.0, -20.0])              # a leg that hangs in the air: thigh, shin, hock, foot
SMOOTH = lambda f, w: np.exp(-0.5 * ((f[:, None] - f[None]) / w) ** 2)


def wave(t, cycles=1.0, phase=0.0):
    return np.sin(2 * np.pi * (cycles * np.asarray(t, float) + phase))


class Skeleton(tp.Rig):
    """The rig with its mesh and what the clips need of it."""

    def __init__(self, bones, measurement, mesh=None):
        super().__init__({'bones': [{'name': n, **b} for n, b in bones.items()], 'measurement': measurement})
        self.height = float(self.notes['height_m'])
        self.k = self.height / 72.0                                  # metres of one authored centimetre
        self.skin = self.owner = None
        if mesh is not None:
            V, T, rows, cols, vals, groups = mesh
            self.skin = body.Skin(V, T, np.asarray(rows), np.asarray(cols), np.asarray(vals), list(groups), self)
            order = np.argsort(vals, kind='stable')
            self.owner = np.zeros(len(V), int)
            self.owner[np.asarray(rows)[order]] = np.array(self.skin.ids)[np.asarray(cols)[order]]
            self.mesh = {'V': self.skin.V, 'T': self.skin.T, 'owner': self.owner}      # what limp_body weighs
        self.toe_tip = min(self.tail[t][1] for q in 'lr' for t in self.toes[q])
        self.back, self._folds = 0.0, None
        if self.skin is not None:
            self.back = self.balance()

    def verts(self, *starts):
        ids = [i for n, i in self.at.items() if n.startswith(starts)]
        return np.flatnonzero(np.isin(self.owner, ids))

    def folds(self):
        """{leg: (shin, hock)} degrees a limp leg folds before its foot is in its own thigh: read from the mesh, at most what
        ROOM gives."""
        if self._folds is None:
            self._folds = {}
            for q in 'lr':
                def clear(shin, hock):
                    whole = {'shin_' + q: X(shin), 'hock_' + q: X(shin + hock)}
                    whole['foot_' + q] = whole['hock_' + q]
                    whole.update({t: whole['hock_' + q] for t in self.toes[q]})
                    G, H = self.pose(whole)
                    hit = self.skin.crossings(self.skin.pose(G[0], H[0]), [('foot_' + q, 'under')])
                    return not hit or max(deep for _, deep in hit.values()) < 500 * PINNED * self.height
                (most, _), (_, bend) = ROOM['shin'][0], ROOM['hock'][0]
                shin = next((a for a in np.arange(most, -30, 4.0) if clear(a, 30) and clear(a, 5)), -30.0)
                hock = next((b for b in np.arange(bend, 20, -4.0) if clear(shin, b) and clear(0.6 * shin, b)), 20.0)
                self._folds[q] = float(shin), float(hock)
        return self._folds

    def middle(self, P):
        """Centre of mass of the posed body, one density inside a closed skin."""
        t = P[self.skin.T]
        v = np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2]))
        return (t.sum(1) * v[:, None]).sum(0) / (4 * v.sum())

    def balance(self):
        """Metres the standing body goes back so that its weight falls a third of the way from the ball to the claws."""
        P = X(3.0)
        whole = {'pelvis': P, 'jaw': P @ X(0.7 * self.shut)}
        G, H = self.pose(whole)
        ball = np.mean([self.ball[q][1] for q in 'lr'])
        want = ball + 0.35 * (self.toe_tip - ball)
        return float(np.clip(want - self.middle(self.skin.pose(G[0], H[0]))[1], 0, 0.17 * self.height))


class Clip:
    def __init__(self, s, name, frames, loop=False, speed=0.0, gait=None, turn_rate=0.0):
        self.skeleton, self.name, self.frames, self.loop, self.gait = s, name, frames, loop, gait
        self.speed, self.turn_rate = float(speed), float(turn_rate)              # cm/s forward, deg/s to its left
        n = self.n = frames + 1
        self.f = np.arange(n, dtype=float)
        self.t = self.f / frames
        z = lambda *k: np.zeros((n, *k))
        self.move, self.travel = z(3), z(3)
        self.pitch, self.roll, self.yaw = z(), z(), z()
        self.bend, self.neck = z(3), z(3)                            # trunk; neck and head together: pitch, roll, yaw
        self.level, self.jaw = z(), z()                              # head kept level 0-1; jaw 1 shut, -1 wide open
        self.tail, self.tail_level = z(len(s.tails_), 2), z()        # per bone: up, to its left
        self.whip = 1.0                                              # how much the tail is a chain with mass (0: keyed)
        self.ball, self.foot = {q: z(3) for q in 'lr'}, {q: z(3) for q in 'lr'}      # offset from rest; pitch, roll, yaw
        self.air, self.hang = {q: z() for q in 'lr'}, {q: np.tile(HANG, (n, 1)) for q in 'lr'}
        self.splay, self.grip = {q: z() for q in 'lr'}, {q: z() for q in 'lr'}      # knee outward; toes curled
        self.planted = {q: np.ones(n, bool) for q in 'lr'}
        self.whole = {}                                              # bone -> (samples, 3, 3) of a simulated body, over all
        self.markers, self.joins, self.facts = [], {}, {}
        self.water_line = self.posed = None                          # posed: (G, H, miss) of a clip that is solved already
        self.tail_ends = None                                        # ((points, speed) of the tail before the clip, after it)
        self.hock_ends, self.hock = {q: (None, None) for q in 'lr'}, {}             # hock turns before and after it; its own

    def go(self, left=0.0, back=0.0, up=0.0):
        self.move += np.stack([np.broadcast_to(v, (self.n,)) for v in (left, back, up)], 1) * self.skeleton.k

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame)) % self.frames if self.loop else int(round(frame))})

    def wag(self, up=0.0, side=0.0, first=0):
        """Adds a turn to every tail bone from first on."""
        self.tail[:, first:, 0] += np.asarray(up, float)[..., None] if np.ndim(up) == 1 else up
        self.tail[:, first:, 1] += np.asarray(side, float)[..., None] if np.ndim(side) == 1 else side

    def swish(self, amp, cycles, lag=0.075, up=0.0, phase=0.0, env=1.0):
        """A wave that runs down the tail, growing toward the tip: amp degrees a bone to the side, up degrees a bone."""
        n = self.tail.shape[1]
        for k in range(n):
            grow = 0.35 + 0.65 * k / (n - 1)
            self.tail[:, k, 1] += env * amp * grow * wave(self.t, cycles, phase - lag * k)
            self.tail[:, k, 0] += env * up * grow * wave(self.t, 2 * cycles, phase - 2 * lag * k + 0.1)

    def round(self, yaw):
        """Turns the whole body about the middle of its feet instead of the pelvis."""
        s = self.skeleton
        yaw = np.asarray(yaw, float)
        arm = (s.head['pelvis'] + [0, s.back, 0]) * [1, 1, 0] - np.mean([s.ball[q] for q in 'lr'], 0) * [1, 1, 0]
        self.yaw += yaw
        self.move += mul(Z(yaw), arm) - arm


# ---------------------------------------------------------------- from controls to bones

def hanging(c, G, H):
    """The joints of the tail and its tip (samples, joints, 3)."""
    s = c.skeleton
    ids = [s.at[n] for n in s.tails_]
    return np.concatenate([H[:, ids], (H[:, ids[-1]] + mul(G[:, ids[-1]], s.tails[ids[-1]] - s.heads[ids[-1]]))[:, None]], 1)


def whip(c, G, H):
    """The tail as a chain with mass: its joints are pulled to the authored pose, firmly at the root, softly at the tip, and
    trail what the body does. A loop runs until it repeats."""
    s = c.skeleton
    ids = [s.at[n] for n in s.tails_]
    way = 0.6 * (c.travel - c.travel[:1] - c.f[:, None] * (c.travel[1] - c.travel[0]))      # the speed it comes in with pulls nothing
    want = hanging(c, G, H) + way[:, None]
    length = np.linalg.norm(np.diff(want[0], axis=0), axis=1)
    k = np.linspace(0, 1, want.shape[1])
    hz = 7.0 * (1 - k) + 2.4 * k
    rate, damp = (2 * np.pi * hz[:, None]) ** 2, 2 * 0.42 * 2 * np.pi * hz[:, None]
    steps, dt = 6, 1 / FPS / 6
    p, v = want[0].copy(), np.zeros_like(want[0])
    if c.tail_ends:                                                  # taken over from the clip before, with its speed
        p, v = c.tail_ends[0][0].copy(), c.tail_ends[0][1].copy()
    elif not c.loop:
        v = (want[1] - want[0]) * FPS
    out = np.zeros_like(want)
    for _ in range(4 if c.loop else 1):
        out[0] = p
        for f in range(c.frames):
            drift = (want[f + 1] - want[f]) * FPS
            for i in range(steps):
                goal = want[f] + (want[f + 1] - want[f]) * (i + 1) / steps
                v = (v + dt * rate * (goal - p) + dt * damp * 0.45 * drift) / (1 + dt * damp)
                q = p + dt * v
                q[:2] = goal[:2]
                last = (q[1] - q[0]) / np.linalg.norm(q[1] - q[0])
                for j in range(2, len(q)):
                    d = q[j] - q[j - 1]
                    d = d / np.linalg.norm(d)
                    along = d @ last
                    if along < BEND[0]:                              # a joint of the tail gives this much and no more
                        off = d - along * last
                        d = BEND[0] * last + BEND[1] * off / max(np.linalg.norm(off), 1e-9)
                    q[j], last = q[j - 1] + d * length[j - 1], d
                v, p = (q - p) / dt, q
            out[f + 1] = p
    if c.loop:                                                       # the last trace of the start is spread over the clip
        out += (out[0] - out[-1])[None] * c.t[:, None, None]
    elif c.tail_ends and c.tail_ends[1]:                             # and handed to the next one where it wants it
        over = min(16, c.frames)
        u = np.clip((c.f - c.frames + over) / over, 0, 1)[:, None, None]
        (p, v), last = c.tail_ends[1], way[-1] - way[-2]
        out += (p + way[-1] - out[-1]) * u * u * (3 - 2 * u) + (v / FPS + last - out[-1] + out[-2]) * over * u * u * (u - 1)      # at its place, with its speed
    out = want + c.whip * (out - want)
    return {s.order[b]: tp.between(want[:, j + 1] - want[:, j], out[:, j + 1] - out[:, j]) @ G[:, b] for j, b in enumerate(ids)}


def legs_of(c, P, pelvis):
    """World rotations of the leg bones and toes, and how far a foot is from its place, metres."""
    s, whole, miss = c.skeleton, {}, {}
    for q in 'lr':
        a, side = c.air[q], 1 if q == 'l' else -1
        turn = Z(c.foot[q][:, 2])
        foot = turn @ Y(c.foot[q][:, 1]) @ X(c.foot[q][:, 0])
        stand, far = s.plant(q, P, pelvis, c.ball[q], foot, c.loop, c.splay[q], c.hock_ends[q], c.hock)
        miss[q] = np.where(a < 1e-3, far, 0)
        up = P @ Y(-side * c.splay[q])
        for i, b in enumerate(LEG):
            up = up @ X(c.hang[q][:, i])
            whole[f'{b}_{q}'] = tp.slerp(stand[f'{b}_{q}'], up, a) if a.max() > 0 else stand[f'{b}_{q}']
        flat = np.clip(1 - 3 * a, 0, 1) * (c.foot[q][:, 0] < 0)      # the heel rises over toes that stay on the ground
        for b in s.toes[q]:
            d = s.tail[b] - s.head[b]
            curl = wp.rot(np.cross(d, (0, 0, -1.0)), c.grip[q])
            if b.split('_')[1] == '01':
                root = tp.slerp(whole['foot_' + q], turn, flat) if s.front(b) else whole['foot_' + q]
                last = whole[b] = root @ curl
            else:
                whole[b] = last @ curl
    return whole, miss


def evaluate(c):
    """(G, H) of every bone and the metres a planted foot misses its place."""
    s = c.skeleton
    heading = Z(c.yaw)
    P = heading @ Y(c.roll) @ X(c.pitch)
    half = c.bend / 2
    joint = Z(half[:, 2]) @ Y(half[:, 1]) @ X(half[:, 0])
    whole = {'pelvis': P, 'spine': P @ joint}
    C = whole['chest'] = whole['spine'] @ joint
    whole['head'] = N = tp.slerp(C, heading, c.level) @ Z(c.neck[:, 2]) @ X(c.neck[:, 0]) @ Y(c.neck[:, 1])
    whole['neck'] = tp.slerp(C, N, np.full(c.n, 0.4))
    wide = np.where(c.jaw < 0, -tp.GAPE * np.tanh(-c.jaw * 1.4) / np.tanh(1.4), 0)
    whole['jaw'] = N @ X(np.where(c.jaw < 0, np.maximum(wide, -tp.GAPE), np.minimum(c.jaw, 1) * s.shut))
    flat, run = tp.slerp(P, heading, c.tail_level), np.eye(3)
    for k, b in enumerate(s.tails_):
        run = run @ Z(-c.tail[:, k, 1]) @ X(-c.tail[:, k, 0])
        whole[b] = tp.slerp(P, flat, np.full(c.n, min(1, (k + 1) / 3))) @ run
    legs, miss = legs_of(c, c.whole.get('pelvis', P), s.head['pelvis'] + c.move)
    whole.update(legs)
    whole.update(c.whole)
    move = {'pelvis': c.move}
    G, H = s.world(whole, move=move, samples=c.n)
    if c.whip:
        whole.update({b: R for b, R in whip(c, G, H).items() if b not in c.whole})
        G, H = s.world(whole, move=move, samples=c.n)
    s.bow(G, H)
    for q in 'lr':
        i = s.at['foot_' + q]
        ball = H[:, i] + mul(G[:, i], s.tails[i] - s.heads[i])
        if 'foot_' + q not in c.whole:
            miss[q] = np.where(c.air[q] < 1e-3, np.linalg.norm(ball - s.ball[q] - c.ball[q], axis=1), 0)
    return G, H, miss


# ---------------------------------------------------------------- poses handed from clip to clip

PLAIN = ('move', 'pitch', 'roll', 'yaw', 'bend', 'neck', 'level', 'jaw', 'tail', 'tail_level')
SIDED = ('ball', 'foot', 'air', 'hang', 'splay', 'grip')
_poses = {}


def snapshot(c, f=0):
    """The controls of one sample. The tail is taken as it hangs, after the chain's own motion."""
    out = {k: np.array(getattr(c, k)[f]) for k in PLAIN}
    out.update({k: {q: np.array(getattr(c, k)[q][f]) for q in 'lr'} for k in SIDED})
    G, H, _ = evaluate(c)
    points = hanging(c, G, H)
    after = f + 1 if f < c.frames else 1 if c.loop else f
    out['tail_points'] = points[f], (points[after] - points[f]) * FPS
    out['hock'] = {q: float(c.hock[q][f]) for q in 'lr'}
    return out


def start_of(make, s, f=0):
    key = (id(s), make.__name__, f)
    if key not in _poses:
        _poses[key] = snapshot(make(s), f)
    return _poses[key]


def mix(c, a, b, w, only=PLAIN + SIDED):
    """Fills controls with the way from pose a to pose b; w is 0..1 per sample."""
    w = np.broadcast_to(np.asarray(w, float), (c.n,))
    blend = lambda x, y: np.multiply.outer(1 - w, x) + np.multiply.outer(w, y)
    for k in only:
        setattr(c, k, blend(a[k], b[k]) if k in PLAIN else {q: blend(a[k][q], b[k][q]) for q in 'lr'})
    c.tail_ends = a['tail_points'], b['tail_points']
    c.hock_ends = {q: (a['hock'][q], b['hock'][q]) for q in 'lr'}
    return c


def going_on(c, before, over):
    """What the loop before c would still have moved after its first frame goes on in c and dies away."""
    at, left = np.arange(c.n) % before.frames, 1 - keys(c.f, (0, 0), (over, 1))
    more = lambda v: (v[at] - v[0]) * left.reshape(-1, *[1] * (v.ndim - 1))
    for k in PLAIN:
        setattr(c, k, getattr(c, k) + more(getattr(before, k)))
    for q in 'lr':
        c.hang[q] = c.hang[q] + more(before.hang[q])
    return c


def held(s, name, frames):
    """A clip that starts and ends in the idle's first pose."""
    c = Clip(s, name, frames)
    pose = start_of(idle, s)
    mix(c, pose, pose, 0.0)
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


def bite(c, *points):
    """The jaw through (frame, value) points; between them it moves as authored, before and after it stays."""
    c.jaw[:] = flow(c.f, *points)
    return c


def step(c, q, a, b, to, lift=5.0, heel=-24.0):
    """A foot lifts at frame a and stands at frame b on `to` (centimetres from rest: left, back[, degrees of yaw])."""
    f, i, s = c.f, int(a), c.skeleton
    w, u = keys(f, (a, 0), (b, 1)), np.clip((f - a) / (b - a), 0, 1)
    for k in (0, 1):
        c.ball[q][:, k] += w * (to[k] * s.k - c.ball[q][i, k])
    c.ball[q][:, 2] += lift * s.k * np.sin(np.pi * u ** 0.85) ** 1.2
    c.foot[q][:, 0] += keys(u, (0, 0), (0.25, heel), (0.8, 7), (1, 0))
    c.grip[q] += 16 * keys(u, (0, 0), (0.35, 1), (0.8, 0))
    if len(to) > 2:
        c.foot[q][:, 2] += w * (to[2] - c.foot[q][i, 2])
    c.planted[q] &= ~((f > a) & (f < b))
    c.mark(f'footstep_{q}', b)
    return c


def tremble(c, hz, seed=0):
    """Small fast unrest, -1 to 1, never the same twice."""
    t = c.f / FPS
    return 0.5 * np.sin(2 * np.pi * hz * t + seed) + 0.3 * np.sin(2 * np.pi * hz * 1.73 * t + 2 * seed + 1) + 0.2 * np.sin(2 * np.pi * hz * 0.61 * t + 5 * seed)


def shake_off(c, at, hz, decay):
    """What a blow or a jerk leaves behind: starts at frame `at`, swings and dies; peak about 1."""
    s = np.maximum(c.f - at, 0) / FPS
    return np.sin(2 * np.pi * hz * s) * np.exp(-decay * s) * 1.35


def clear_ground(c, gap=0.4):
    """What would pass through the ground of the head stands on it: the head is pitched up by what its lowest point is
    under the ground, evened over the frames around, until it is clear."""
    s = c.skeleton
    if s.skin is None:
        return c
    mine = s.verts('head', 'jaw', 'masseter')
    for _ in range(6):
        G, H, _ = evaluate(c)
        need = np.zeros(c.n)
        for f in range(c.n):
            P = s.skin.pose(G[f], H[f])[mine]
            z = P[:, 2] + c.travel[f, 2] - gap * s.k
            low = z < 0
            if low.any():
                arm = np.maximum(np.linalg.norm(P[low, :2] - H[f, s.at['neck'], :2], axis=1), 0.12 * s.height)
                need[f] = np.degrees((-z[low] / arm).max())
        if need.max() < 0.05:
            break
        c.neck[:, 0] += (SMOOTH(c.f, 1.4) * need[None]).max(1) * 1.02
    return c


def clear_legs(c):
    """What would bring a leg into the head: the knee of that leg goes outward, and that moment of the clip is played nearer
    to the standing pose, until nothing touches. The standing pose itself is clear, so this ends."""
    s = c.skeleton
    if s.skin is None:
        return c
    home, pairs = start_of(idle, s), [('leg_l', 'face'), ('leg_r', 'face'), ('skull', 'back')]
    free = np.ones(c.n, bool)
    if 'simulated' in c.facts:
        free[c.facts['simulated'][0]:c.facts['simulated'][1] + 1] = False
    todo = np.flatnonzero(free)
    for _ in range(9):
        G, H, _ = evaluate(c)
        hit = {p[0]: np.zeros(c.n) for p in pairs}
        for f in todo:
            for pair, (count, deep) in s.skin.crossings(s.skin.pose(G[f], H[f]), pairs).items():
                hit[pair.split('>')[0]][f] = deep > 500 * DEEP * s.height
        any_ = np.maximum.reduce(list(hit.values()))
        if not any_.any():
            break
        spread = lambda v: (SMOOTH(c.f, 2.5) * v[None]).max(1) * free * ends_free(c)
        for q in 'lr':
            near = spread(hit['leg_' + q])
            c.splay[q] += np.minimum(5 * near, np.maximum(32 - c.splay[q], 0))
            c.hang[q][:, 0] -= 5 * near * (c.air[q] > 0)               # in the air the thigh also stays further back
        w = 0.10 * spread(any_)
        for k in ('pitch', 'roll', 'bend', 'neck', 'level'):
            v = getattr(c, k)
            v += np.multiply.outer(w, np.ones(np.shape(home[k]))) * (home[k] - v)
        c.move[:, 2] += w * (home['move'][2] - c.move[:, 2])
        low_hip(c)                                                   # nearer to standing is higher: the feet stay reached
        todo = np.flatnonzero(spread(any_) > 0.01)
    return c


def touching(c):
    """Millimetres the parts of the body are inside each other, summed over the samples: what a gait must not have."""
    s = c.skeleton
    if s.skin is None:
        return 0.0
    G, H, miss = evaluate(c)
    worst = 1e5 * max(max(m.max() for m in miss.values()) - 1e-3, 0)
    for f in range(0, c.frames, 2):
        worst += sum(deep + 0.05 * count for count, deep in s.skin.crossings(s.skin.pose(G[f], H[f]), body.Skin.BODY).values())
    return worst


def fitted(make, ladder):
    """The longest stride this body allows: the first step of the ladder in which no leg goes through the head and no foot
    misses the ground; the one that touches least when there is none."""
    best = None
    for rung in ladder:
        c = make(*rung)
        c.facts['stride'] = list(rung)
        worst = touching(c)
        if best is None or worst < best[0]:
            best = worst, c
        if worst == 0:
            break
    return best[1]


# ---------------------------------------------------------------- standing

def stance(c):
    """On the ground between two actions: weight back over the feet, a little lower than at rest, teeth nearly together."""
    c.move[:, 1] += c.skeleton.back
    c.go(up=-1.6)
    c.pitch += 3.0
    c.jaw += 0.62
    c.level += 0.35
    c.tail_level += 0.6
    c.wag(up=0.3)
    for q in 'lr':
        c.splay[q] += 4.0
    return c


def alive(c, breaths, env=1.0, sway=1.0):
    """Breath, the weight that never stands still, the tail that thinks for itself."""
    t = c.t
    c.bend[:, 0] += env * 1.0 * wave(t, breaths)
    c.go(left=env * sway * 1.3 * wave(t, 1, 0.1), up=env * 0.45 * wave(t, breaths, -0.08))
    c.roll += env * sway * 1.0 * wave(t, 1, 0.05)
    c.neck[:, 2] += env * sway * 4.0 * wave(t, 1, 0.32)
    c.neck[:, 0] += env * 1.2 * wave(t, breaths, -0.2)
    c.jaw += env * 0.13 * wave(t, breaths, 0.1)
    c.swish(1.9 * sway, 1, up=0.35, env=env, phase=0.05)
    return c


def idle(s):
    return alive(stance(Clip(s, 'idle', 96, True)), 2)


# ---------------------------------------------------------------- steps

def gait(c, duty, lift, wide=0.0, push=30.0, ahead=0.0, order=None, splay=10.0):
    """Feet of a cycle: planted they go back with the ground (straight, or round the turn), in the air they swing through
    with the knee a little outward, clear of the cheeks. order: leg -> share of the cycle at which it lands. ahead, wide,
    lift: centimetres."""
    s, period = c.skeleton, c.frames / FPS
    c.facts['duty'] = duty
    v, w = c.speed / 100, np.radians(c.turn_rate)
    order = order or {'l': 0.0, 'r': 0.5}
    for q, start in order.items():
        side = 1 if q == 'l' else -1
        mid = s.ball[q] + np.array([side * wide, -ahead, 0]) * s.k
        centre = np.array([v / w, 0, 0]) if abs(w) > 1e-6 else None

        def at(tau):
            if centre is None:
                return mid + np.stack([0 * tau, v * tau, 0 * tau], -1)
            return centre + mul(Z(np.degrees(-w * tau)), mid - centre)
        hold = duty * period
        p = (c.t - start) % 1.0
        p = np.where(p > 1 - 1e-9, 0.0, p)
        down = p < duty - 1e-9
        tau = (p - duty / 2) * period
        u = np.clip((p - duty) / (1 - duty), 0, 1)
        a, b = at(np.array([hold / 2]))[0], at(np.array([-hold / 2]))[0]
        eps = 1e-4
        va, vb = ((at(np.array([x + eps]))[0] - at(np.array([x - eps]))[0]) / (2 * eps) * period * (1 - duty) for x in (hold / 2, -hold / 2))
        h = np.stack([2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2], -1)
        swing = h[:, :1] * a + h[:, 1:2] * va * 0.55 + h[:, 2:3] * b + h[:, 3:] * vb * 0.8
        swing[:, 2] = s.ball[q][2] + lift * s.k * np.sin(np.pi * u ** 0.85) ** 1.15
        c.ball[q] = np.where(down[:, None], at(tau), swing) - s.ball[q]
        c.planted[q] = down
        turn = np.degrees(w) * hold / 2
        c.foot[q][:, 2] = np.where(down, -np.degrees(w) * tau, -turn + 2 * turn * keys(u, (0, 0), (1, 1)))
        c.foot[q][:, 0] = keys(p, (0, 3), (0.08, 0), (duty * 0.60, 0), (duty, -push), (duty + 0.3 * (1 - duty), -push * 1.25), (duty + 0.82 * (1 - duty), 6), (1, 3))
        c.grip[q] = 20 * keys(u, (0, 0), (0.35, 1), (0.8, 0), (1, 0)) - 6 * keys(u, (0.6, 0), (0.9, 1), (1, 0.3)) * ~down
        c.splay[q] += splay * np.sin(np.pi * u) ** 2
        c.mark(f'footstep_{q}', start * c.frames)
    return order


def low_hip(c):
    """Lowers the body until both legs reach their steps: a cycle as a whole, another clip only around the moment."""
    lowered = 0.0
    for _ in range(10):
        miss = evaluate(c)[2]
        far = np.maximum(miss['l'] * c.planted['l'], miss['r'] * c.planted['r'])
        if far.max() < 1e-4 or lowered > 0.16 * c.skeleton.height:
            break
        down = np.where(far > 1e-4, np.minimum(1.2 * far + 0.002, 0.03), 0)
        down = np.full(c.n, down.max()) if c.loop else (SMOOTH(c.f, 2.5) * down[None]).max(1) * ends_free(c)
        c.move[:, 2] -= down
        lowered += float(down.max())
    return c


def ends_free(c, over=3):
    """0 on the first and the last sample, which other clips share, 1 from `over` samples on."""
    return keys(c.f, (0, 0), (over, 1), (c.frames - over, 1), (c.frames, 0))


def carried(c, duty, bob, sway, lean, nod, swing):
    """What a stride does to the body: it rides over the foot that stands, the hips turn with the step, the heavy head
    stays behind every push and the tail swings against it."""
    t, on = c.t, lambda late=0.0: np.cos(2 * np.pi * (c.t - duty / 2 - late))      # +1 in the middle of the left stand
    c.go(left=sway * on(), up=bob * wave(t, 2, -0.28))
    c.roll += lean * on(0.04)
    c.yaw -= swing * np.cos(2 * np.pi * (t - 0.02))
    c.bend[:, 2] += 1.3 * swing * np.cos(2 * np.pi * (t - 0.07))
    c.bend[:, 0] += 0.4 * nod * wave(t, 2, -0.14)
    c.neck[:, 0] += nod * wave(t, 2, -0.02)                          # the head arrives after the body
    c.neck[:, 2] += 0.9 * swing * np.cos(2 * np.pi * (t - 0.12))
    c.neck[:, 1] += -0.6 * lean * on(0.10)
    c.jaw += 0.07 * wave(t, 2, 0.12)
    for k in range(c.tail.shape[1]):                                 # against the head: the whole tail, root first
        c.tail[:, k, 1] += -0.55 * swing * np.cos(2 * np.pi * (t - 0.10 - 0.035 * k))
        c.tail[:, k, 0] += -0.35 * nod * wave(t, 2, -0.10 - 0.05 * k)


def lean_in(c, rate, roll, bend, neck, tail):
    side = np.sign(rate)
    c.roll += side * roll
    c.bend[:, 2] += side * bend
    c.neck[:, 2] += side * neck
    c.wag(side=side * tail)                                          # the tail lies into the turn, on the inner side


# (share of the speed, share of the standing shift of the weight, degrees the knee goes out, centimetres the feet stand
# further back): from the longest stride to one that any head leaves room for
STRIDES = {'walk': ((1.0, 0.9, 12, 4), (1.0, 0.7, 22, 4), (0.94, 0.55, 26, 4), (0.88, 0.45, 30, 5), (0.80, 0.35, 32, 6), (0.80, 0.0, 34, 9),
                    (0.72, -0.2, 36, 12)),
           'run': ((1.0, 0.3, 16, 8), (1.0, 0.15, 24, 8), (0.94, 0.05, 28, 9), (0.90, -0.2, 32, 11), (0.88, -0.35, 36, 13), (0.85, -0.5, 40, 14),
                   (0.72, -0.5, 40, 14))}


def walk(s, name='walk', speed=66.0, rate=0.0, frames=22):
    duty = 0.62

    def make(fast, share, splay, late):
        c = stance(Clip(s, name, frames, True, fast * speed * s.height / 0.72, 'walk', rate))
        c.move[:, 1] -= (1 - share) * s.back
        gait(c, duty, 6.0, wide=-3.0, ahead=-late, splay=splay)
        carried(c, duty, 1.0, 2.8, 2.2, 1.8, 4.0)
        if rate:
            lean_in(c, rate, 2.5, 7 * (0.4 + 0.6 * share), 12 * (0.4 + 0.6 * share), 1.8)
        c.pitch += 3 if speed < 0 else 1
        return low_hip(c)
    return fitted(make, STRIDES['walk'])


def run(s, name='run', speed=230.0, rate=0.0, frames=16):
    duty = 0.42

    def make(fast, share, splay, late):
        c = stance(Clip(s, name, frames, True, fast * speed * s.height / 0.72, 'run', rate))
        c.move[:, 1] -= (1 - share) * s.back                         # it falls forward and catches itself
        gait(c, duty, 10.0, wide=-3.0, push=44, ahead=-late, splay=splay)
        carried(c, duty, 1.8, 2.0, 2.4, 2.4, 5.0)
        c.pitch += 1.5
        c.go(up=1.6)
        c.jaw -= 0.25
        c.wag(up=0.7)
        if rate:
            lean_in(c, rate, 8, 8 * (0.7 + share), 12 * (0.7 + share), 2.4)
        return low_hip(c)
    return fitted(make, STRIDES['run'])


def turn_in_place(s, name, rate):
    t_, side = 0.66, np.sign(rate)

    def make(fast, share, splay, late):
        c = stance(Clip(s, name, 26, True, 0.0, 'turn', fast * rate))
        t = c.t
        c.move[:, 1] -= (1 - share) * s.back
        gait(c, t_, 5.0, push=14, ahead=-late, splay=splay, order={'l': 0.0, 'r': 0.5} if side > 0 else {'r': 0.0, 'l': 0.5})
        c.go(left=2.2 * side * np.cos(2 * np.pi * (t - 0.33)), up=0.7 * wave(t, 2, -0.3))
        c.roll += 1.2 * side + 1.4 * side * np.cos(2 * np.pi * (t - 0.33))
        c.bend[:, 2] += side * 8 * (0.3 + 0.7 * share)
        c.neck[:, 2] += side * (0.3 + 0.7 * share) * (14 + 2.5 * wave(t, 2, 0.1))
        c.neck[:, 0] += 1.4 * wave(t, 2, 0.0)
        c.wag(side=side * 2.4)
        c.swish(1.6, 1, up=0.4)
        return low_hip(c)
    return fitted(make, [(1.0, 1.0, 10, 0)] + [(f, a, b, d - 4) for f, a, b, d in STRIDES['walk']])


# ---------------------------------------------------------------- idle breaks

def idle_look(s):
    """Something moved: the head goes round, waits, tilts; then the other side, and a snap of the teeth."""
    c = held(s, 'idle_look', 104)
    f = c.f
    side = flow(f, (0, 0), (7, 3), (16, -30), (21, -28), (42, -33), (50, -22), (61, 32), (66, 30), (86, 34), (99, 2), (104, 0))
    c.neck[:, 2] += side
    c.neck[:, 1] += flow(f, (0, 0), (22, 0), (29, 11), (42, 10), (52, 0), (68, 0), (74, -13), (86, -11), (98, 0), (104, 0))
    c.neck[:, 0] += flow(f, (0, 0), (16, 5), (32, 1), (60, 6), (90, 0), (104, 0))
    late = flow(f, (0, 0), (20, -1), (44, -1), (66, 1), (88, 1), (104, 0))
    c.bend[:, 2] += 8 * late
    c.go(left=-1.6 * late, up=0.9 * flow(f, (0, 0), (16, 1), (46, 0.3), (60, 1), (90, 0), (104, 0)))
    c.roll += -1.4 * late
    c.jaw += flow(f, (0, 0), (68, 0), (73, -0.75), (77, 0.35), (81, 0.1), (85, -0.4), (89, 0.3), (94, 0), (104, 0))
    env = keys(f, (0, 0), (12, 1), (90, 1), (104, 0))
    c.wag(side=1.6 * late)                                           # the tail balances the turned head
    c.swish(2.2, 3, lag=0.10, up=0.6, env=env)
    return c


def idle_sniff(s):
    """The muzzle goes to the ground, works along it from side to side in short breaths, and comes up with a snort."""
    c = held(s, 'idle_sniff', 118)
    f = c.f
    low = flow(f, (0, 0), (24, 1), (32, 0.96), (78, 1), (98, 0), (118, 0))
    c.go(back=-6.0 * low, up=-6.5 * low)
    c.pitch += -17 * low
    c.neck[:, 0] += -13 * low
    c.level *= 1 - 0.9 * low
    along = flow(f, (0, 0), (22, 0), (40, 0.85), (62, -1), (78, 0.2), (92, 0), (118, 0))
    c.yaw += 11 * along                                              # the whole body turns: the head alone would bring a cheek onto a knee
    c.go(left=-3.0 * along)
    c.neck[:, 2] += 3 * along
    c.roll += 1.5 * along
    puff = keys(f, (24, 0), (30, 1), (74, 1), (80, 0))
    c.neck[:, 0] += puff * 1.1 * np.sin(2 * np.pi * 3.4 * f / FPS)
    c.jaw += puff * (0.10 + 0.10 * np.sin(2 * np.pi * 3.4 * f / FPS + 0.8))
    snort = shake_off(c, 97, 2.6, 5.0) * keys(f, (0, 1), (110, 1), (118, 0))
    c.neck[:, 1] += 10 * snort
    c.neck[:, 0] += 4 * snort
    c.jaw += -0.5 * keys(f, (96, 0), (100, 1), (108, 0))
    c.wag(up=1.6 * low, side=-1.8 * along)
    c.swish(1.6, 4, env=low)
    for q in 'lr':
        c.splay[q] += 30 * keys(f, (4, 0), (18, 1), (82, 1), (104, 0))
    return clear_ground(c)


def idle_roar(s):
    """It fills its chest, the body rises on the legs and the whole mouth opens; the roar shakes it down to the tail."""
    c = held(s, 'idle_roar', 96)
    f = c.f
    dip = keys(f, (0, 0), (13, 1), (24, 0))
    up = flow(f, (0, 0), (13, 0), (27, 1.05), (32, 1), (64, 1), (84, 0), (96, 0))
    shiver = keys(f, (25, 0), (31, 1), (58, 1), (66, 0))
    c.go(back=1.5 * dip + 1.5 * up, up=-4.5 * dip + 1.6 * up)
    c.pitch += -5 * dip + 10 * up
    c.bend[:, 0] += -3 * dip + 4 * up + 0.5 * shiver * tremble(c, 8)
    c.neck[:, 0] += -7 * dip + 8 * up + 1.0 * shiver * tremble(c, 9, 1)
    c.neck[:, 2] += 7 * shiver * np.sin(2 * np.pi * (f - 26) / 38)
    c.neck[:, 1] += 2.0 * shiver * tremble(c, 7, 4)
    c.jaw += (1 - c.jaw) * dip
    wide = flow(f, (0, 0), (18, 0), (29, 1), (60, 0.95), (72, 0), (96, 0))
    c.jaw = c.jaw * (1 - wide) - wide * (0.96 + 0.05 * shiver * tremble(c, 11, 2))
    c.wag(up=flow(f, (0, 0), (13, 0.8), (29, -1.8), (60, -1.4), (86, 0), (96, 0)))
    c.swish(1.4, 5, env=shiver)
    c.mark('roar', 28)
    return c


def idle_shake(s):
    """A shiver that starts at the skull and runs to the tip of the tail."""
    c = held(s, 'idle_shake', 66)
    f = c.f
    turn = lambda late, up, down: keys(f, (7 + late, 0), (13 + late, 1), (up + late, 1), (down + late, 0))
    swing = lambda late: np.sin(2 * np.pi * 4.6 * (f - late) / FPS)
    c.neck[:, 1] += 20 * turn(0, 28, 42) * swing(0)
    c.neck[:, 2] += 6 * turn(1, 28, 42) * swing(1.5)
    c.bend[:, 1] += 8 * turn(3, 30, 44) * swing(2.2)
    c.roll += 3.4 * turn(4, 31, 46) * swing(3.0)
    for k in range(c.tail.shape[1]):
        c.tail[:, k, 1] += 5.5 * (0.45 + 0.09 * k) * turn(6 + 1.2 * k, 30, 42) * swing(5 + 1.2 * k)
    low = keys(f, (0, 0), (8, 1), (32, 1), (50, 0))
    c.go(back=1.0 * low, up=-2.8 * low)
    c.neck[:, 0] += -5 * low + 3 * keys(f, (46, 0), (54, 1), (66, 0))
    c.jaw += -0.30 * turn(0, 28, 40) + 0.12 * turn(0, 28, 40) * swing(0.7)
    return c


def stretch(s):
    """One leg long to the back, then the other, and a yawn that opens the whole mouth while the body sinks on its legs."""
    c = held(s, 'stretch', 146)
    f = c.f
    for q, a in (('l', 4), ('r', 48)):
        side = 1 if q == 'l' else -1
        far = keys(f, (a, 0), (a + 13, 1), (a + 27, 1), (a + 41, 0))
        c.go(left=-side * 7.6 * keys(f, (a - 3, 0), (a + 5, 1), (a + 34, 1), (a + 44, 0)), back=-1.0 * far, up=-0.8 * far)
        c.roll += -side * 3.0 * far
        way = keys(f, (a, 0), (a + 5, 0.12), (a + 14, 1), (a + 27, 1), (a + 36, 0.10), (a + 41, 0))
        c.ball[q] += np.outer(far, np.array([-side * 5.0, 56.0, 11.0]) * s.k) * [1, 0, 1]
        c.ball[q][:, 1] += 56.0 * s.k * way
        c.ball[q][:, 2] += 6.0 * s.k * (keys(f, (a, 0), (a + 5, 1), (a + 13, 0)) + keys(f, (a + 28, 0), (a + 36, 1), (a + 41, 0)))
        c.foot[q][:, 0] += -96 * way
        c.splay[q] += 6 * far
        c.planted[q] &= ~((f > a) & (f < a + 41))
        c.mark(f'footstep_{q}', a + 41)
        c.grip[q] += -14 * far
        c.neck[:, 2] += -side * 6 * far
        c.wag(side=-side * 1.4 * far, up=0.8 * far)
    low = flow(f, (0, 0), (90, 0), (108, 1), (122, 1), (138, 0), (146, 0))
    quiver = keys(f, (104, 0), (110, 1), (120, 1), (126, 0))
    c.go(back=4.0 * low, up=-6.0 * low)
    c.pitch += 5 * low
    c.neck[:, 0] += 8 * low
    c.neck[:, 1] += 5 * quiver * np.sin(2 * np.pi * (f - 104) / 24)
    wide = flow(f, (0, 0), (90, 0), (108, 1), (121, 0.97), (131, 0), (146, 0))
    c.jaw = c.jaw * (1 - wide) - wide * (0.95 + 0.04 * quiver * tremble(c, 9))
    c.jaw += (1 - c.jaw) * keys(f, (131, 0), (135, 1), (138, 1), (144, 0)) * 0.7
    c.wag(up=1.4 * low)
    c.swish(1.5, 3, env=keys(f, (0, 0), (20, 1), (126, 1), (146, 0)))
    return c


# ---------------------------------------------------------------- blows

def attack_bite(s):
    """The weight goes back, the mouth opens, a long step and the whole body behind the teeth; it tears once."""
    c = held(s, 'attack_bite', 40)
    f, hit = c.f, 16
    back = keys(f, (0, 0), (9, 1), (hit - 1, 0))
    out = flow(f, (0, 0), (9, 0), (hit, 1), (hit + 3, 1.04), (26, 0.75), (37, 0), (40, 0))
    tear = keys(f, (hit, 0), (hit + 3, 1), (24, 1), (29, 0))
    c.go(back=4.5 * back - 20 * out, up=-2.5 * back - 3.0 * out)
    c.pitch += 6 * back - 5 * out
    c.bend[:, 0] += 2 * back - 3 * out
    c.neck[:, 0] += 6 * back - 5 * out + 5 * tear * np.abs(np.sin(np.pi * (f - hit) / 9.0))
    c.neck[:, 2] += tear * 9 * np.sin(2 * np.pi * (f - hit) / 10.0)
    c.neck[:, 1] += tear * 8 * np.sin(2 * np.pi * (f - hit) / 10.0 + 0.7)
    j = c.jaw[0]
    bite(c, (0, j), (4, 0.4), (11, -1), (13, -1), (hit, 1), (26, 1), (34, j - 0.05), (40, j))
    step(c, 'l', 7, hit, (0, -23), 5.5)
    step(c, 'l', 28, 37, (0, 0), 4.0)
    c.foot['r'][:, 0] += -30 * keys(f, (10, 0), (hit, 1), (26, 1), (34, 0))
    c.wag(up=flow(f, (0, 0), (9, -1.2), (hit + 1, 2.2), (28, 0.5), (40, 0)))
    c.mark('contact', hit)
    return clear_ground(c)


def attack_snap(s):
    """A quick snap to its left with nothing behind it but the neck: the blow between two others."""
    c = held(s, 'attack_snap', 28)
    f, hit = c.f, 12
    wind = flow(f, (0, 0), (7, -1), (hit, 1), (hit + 3, 0.95), (28, 0))
    c.neck[:, 2] += 21 * wind
    c.bend[:, 2] += 9 * wind
    c.neck[:, 1] += 10 * wind
    c.neck[:, 0] += 5 * keys(f, (0, 0), (7, 1), (hit, 0)) - 3 * keys(f, (8, 0), (hit, 1), (24, 0))
    c.go(left=2.2 * wind, back=2.0 * keys(f, (0, 0), (6, 1), (hit, 0)) - 5.0 * flow(f, (0, 0), (6, 0), (hit, 1), (16, 0.9), (28, 0)))
    c.roll += 2.5 * wind
    j = c.jaw[0]
    bite(c, (0, j), (7, -0.95), (9, -0.95), (hit, 1), (19, 1), (28, j))
    c.wag(side=2.6 * flow(f, (0, 0), (8, -0.7), (hit + 2, 1), (28, 0)))
    c.mark('contact', hit)
    return c


def attack_shake(s):
    """It bites low, holds, and shakes what it holds to pieces with the whole trunk."""
    c = held(s, 'attack_shake', 60)
    f, hit = c.f, 22
    back = keys(f, (0, 0), (11, 1), (hit - 1, 0))
    out = flow(f, (0, 0), (11, 0), (hit, 1), (hit + 3, 1.03), (44, 0.85), (55, 0), (60, 0))
    hold = keys(f, (hit + 1, 0), (hit + 5, 1), (41, 1), (47, 0))
    swing = lambda late: np.sin(2 * np.pi * 3.3 * (f - hit - 1 - late) / FPS)
    c.go(left=1.6 * hold * swing(2), back=3.5 * back - 13 * out, up=-2.0 * back - 6.5 * out)
    c.pitch += 6 * back - 9 * out
    c.neck[:, 0] += 6 * back - 6 * out + 2 * hold
    c.neck[:, 2] += 17 * hold * swing(0)
    c.neck[:, 1] += 12 * hold * swing(0.8)
    c.bend[:, 2] += 9 * hold * swing(1.2)
    c.roll += 2.5 * hold * swing(2)
    j = c.jaw[0]
    bite(c, (0, j), (6, 0.3), (15, -1), (18, -1), (hit, 1), (46, 1), (54, j - 0.05), (60, j))
    step(c, 'r', 10, hit, (-1.5, -19), 5.0)
    step(c, 'r', 46, 56, (0, 0), 4.0)
    c.foot['l'][:, 0] += -20 * keys(f, (14, 0), (hit, 1), (42, 1), (52, 0))
    for k in range(c.tail.shape[1]):
        c.tail[:, k, 1] += -3.2 * hold * swing(2 + 0.8 * k)
    c.wag(up=flow(f, (0, 0), (11, -0.8), (hit + 1, 2.4), (44, 1.4), (60, 0)))
    c.mark('contact', hit)
    return clear_ground(c)


def attack_lunge(s):
    """It sinks on its legs, throws itself forward off both feet with the mouth wide open and lands on the bite."""
    c = held(s, 'attack_lunge', 52)
    f, up, hit, down, k = c.f, 14.0, 24, 25.0, s.k
    far = -96.0
    crouch = keys(f, (0, 0), (9, 1), (up, 0))
    u = np.clip((f - up) / (down - up), 0, 1)
    air = (f > up) & (f < down)
    c.travel[:, 1] = far * k * u                                     # the ground under the feet
    total = flow(f, (0, 0), (9, 5), (up, -13), (down, far - 15), (34, far - 7), (46, far), (52, far))      # the way of the body, one push
    c.go(back=total - far * u)
    c.travel[:, 2] = 13.0 * k * 4 * u * (1 - u)
    c.go(up=-9.5 * crouch + 1.5 * keys(f, (up - 3, 0), (up, 1), (up + 5, 0)) - 7.5 * flow(f, (0, 0), (down - 1, 0), (down + 5, 1), (44, 0), (52, 0)))
    c.pitch += flow(f, (0, 0), (9, 5), (up, 12), (hit - 3, 10), (hit + 3, -6), (40, 1), (52, 0))
    c.neck[:, 0] += flow(f, (0, 0), (9, 5), (hit - 4, 9), (hit + 2, -7), (40, 0), (52, 0))
    j = c.jaw[0]
    bite(c, (0, j), (8, 0.5), (18, -1), (21, -1), (hit, 1), (38, 1), (46, j - 0.05), (52, j))
    for q, late in (('l', 0.0), ('r', 1.5)):
        land = down + late
        c.planted[q] = (f <= up) | (f >= land)
        c.foot[q][:, 0] += keys(f, (8, 0), (up, -46), (up + 4, -40), (land - 3, 12), (land, 4), (land + 2, 0))
        c.air[q] = keys(f, (up + 0.5, 0), (up + 4, 1), (land - 4, 1), (land, 0))
        c.hang[q][:] = [10, -50, 34, -18]
        reach = keys(f, (up + 4, 0), (land - 2, 1))[:, None]
        c.hang[q] = c.hang[q] * (1 - reach) + np.array([22, -10, 14, 6]) * reach
        c.splay[q] += 10 * air
        c.ball[q][:, 2] += k * 5 * np.sin(np.pi * np.clip((f - up) / (land - up), 0, 1))
        c.grip[q] += 18 * keys(f, (up, 0), (up + 4, 1), (land - 3, 0))
        c.mark(f'footstep_{q}', land)
    c.wag(up=flow(f, (0, 0), (9, -1.4), (up + 3, 2.6), (down, -0.6), (down + 6, 1.8), (52, 0)))
    c.mark('contact', hit)
    return clear_ground(over_ground(c))


def wheel(c, q, *points):
    """The foot goes round the middle of both feet with (frame, degrees) points; it stands while two points are equal."""
    s, f = c.skeleton, c.f
    yaw = flow(f, *points)
    arm = (s.ball[q] - np.mean([s.ball[k] for k in 'lr'], 0)) * [1, 1, 0]
    c.ball[q][:, :2] += (mul(Z(yaw), arm) - arm)[:, :2]
    c.foot[q][:, 2] += yaw
    for (a, u), (b, v) in zip(points, points[1:]):
        if u != v:
            w = np.clip((f - a) / (b - a), 0, 1)
            c.ball[q][:, 2] += 3.6 * s.k * np.sin(np.pi * w ** 0.85) ** 1.2
            c.foot[q][:, 0] += -20 * np.sin(np.pi * np.clip(w * 1.5, 0, 1)) + 5 * np.sin(np.pi * np.clip(w * 3 - 2, 0, 1))
            c.planted[q] &= ~((f > a) & (f < b))
            c.mark(f'footstep_{q}', b)


def attack_tail(s):
    """It winds up, leaps round once on the spot and the tail comes past in front like a whip; two steps catch the turn."""
    c = held(s, 'attack_tail', 48)
    f, hit, off, on = c.f, 18, 12, 21.5
    spin = flow(f, (0, 0), (6, -18), (9, -6), (off, 42), (hit, 185), (on, 262), (28, 338), (35, 364), (42, 360), (48, 360))
    c.round(spin)
    t = np.clip((f - off) / (on - off), 0, 1)
    leap = 9.81 / 8 * ((on - off) / FPS) ** 2 * 4 * t * (1 - t)      # as high as the time in the air asks
    c.move[:, 2] += leap
    c.go(up=flow(f, (0, 0), (7, -5.5), (off, -0.5), (on, -0.5), (26, -5.5), (38, -0.4), (48, 0)))
    fast = np.gradient(spin) / 20.0 * ends_free(c)
    c.roll += 3.0 * fast                                             # leaning in, the head leads, the tail trails and is thrown
    c.neck[:, 2] += 5 * np.clip(fast, -0.5, 1.1)
    c.bend[:, 2] += 2 * np.clip(fast, -0.5, 1.1)
    c.wag(side=flow(f, (0, 0), (7, 1.8), (13, 3.6), (hit + 2, -5.0), (30, -2.5), (38, 0.6), (48, 0)), up=-0.5 * keys(f, (2, 0), (9, 1), (30, 1), (42, 0)))
    j = c.jaw[0]
    bite(c, (0, j), (8, 0.9), (30, 0.9), (48, j))
    wheel(c, 'r', (0, 0), (off, 0), (on, 270), (24, 270), (31, 360), (48, 360))
    wheel(c, 'l', (0, 0), (4, 0), (9, 30), (off, 30), (on, 292), (30, 292), (37, 360), (48, 360))
    for q in 'lr':
        c.air[q] = 0.8 * keys(f, (off, 0), (off + 3, 1), (on - 3, 1), (on, 0))         # in the air the legs hang, clear of the cheeks
        c.hang[q][:] = [2, -24, 20, -6]
        c.ball[q][:, 2] += leap
        c.splay[q] += 12 * keys(f, (off, 0), (15, 1), (26, 1), (38, 0))
    c.mark('leave_ground', off)
    c.mark('contact', hit)
    return c


def attack_slam(s):
    """It rears up as high as the legs go and brings the skull down on the ground like a hammer."""
    c = held(s, 'attack_slam', 56)
    f, hit = c.f, 26
    rear = flow(f, (0, 0), (17, 1), (20, 1), (hit, 0), (56, 0))
    slam = flow(f, (0, 0), (19, 0), (hit, 1), (hit + 5, 0.90), (hit + 10, 0.96), (48, 0), (56, 0))
    c.go(back=3.0 * rear - 5.0 * slam, up=1.8 * rear - 9.5 * slam)
    c.pitch += 14 * rear - 14 * slam
    c.bend[:, 0] += 4 * rear - 3 * slam
    c.neck[:, 0] += 7 * rear - 12 * slam
    c.level *= 1 - np.clip(rear + slam, 0, 1)
    j = c.jaw[0]
    bite(c, (0, j), (12, 0.75), (hit - 3, 1), (40, 1), (56, j))
    recoil = shake_off(c, hit, 3.4, 6.0) * keys(f, (0, 1), (44, 1), (52, 0))
    c.go(up=0.9 * recoil)
    c.neck[:, 0] += 2.2 * np.abs(recoil)
    for q in 'lr':
        c.foot[q][:, 0] += -14 * keys(f, (10, 0), (18, 1), (hit - 2, 0))
        c.splay[q] += 30 * keys(f, (12, 0), (hit - 3, 1), (42, 1), (55, 0))      # knees apart: the cheeks come down between them
    c.wag(up=flow(f, (0, 0), (17, -2.2), (hit + 2, 3.0), (44, 0.8), (56, 0)))
    c.mark('contact', hit)
    return clear_ground(c)


# ---------------------------------------------------------------- being hit

def flinch(s, name, push, pitch=0.0, roll=0.0, yaw=0.0, frames=15, deep=1.0):
    """A blow from one side: the body goes with it at once, the heavy head and the tail a moment later."""
    c = held(s, name, frames)
    f = c.f
    end = keys(f, (0, 1), (frames - 6, 1), (frames, 0))
    hit, late, last = (shake_off(c, k + 0.3 * max(deep - 1, 0) / 0.5, 1.8, 5.6) * end for k in (0.55, 1.6, 2.7))     # a mass this heavy takes the blow up later
    c.go(left=push[0] * hit, back=push[1] * hit, up=-2.6 * deep * np.abs(hit))
    c.pitch += pitch * hit
    c.roll += roll * hit
    c.yaw += 0.4 * yaw * hit
    c.bend += np.stack([0.4 * pitch * late, 0.7 * roll * late, 0.6 * yaw * late], -1)
    c.neck += np.stack([-0.8 * pitch * last, -0.8 * roll * last, 1.2 * yaw * late], -1)
    wide = flow(f, (0, 0), (1, 0.15), (3.3, 1), (7, 0.8), (frames - 2, 0))      # a jaw has mass too: it does not start at full speed
    c.jaw = c.jaw * (1 - wide) - 0.55 * wide * min(deep, 1.4)
    c.wag(up=1.8 * deep * last, side=1.8 * np.sign(push[0]) * last if push[0] else 0.0)
    return c


def flinches(s, which):
    how = {'flinch_front': ((0, 7), 8, 0, 0), 'flinch_back': ((0, -7), -6, 0, 4), 'flinch_left': ((-6.5, 1), 1.5, -7, -11),
           'flinch_right': ((6.5, 1), 1.5, 7, 11)}[which]
    return flinch(s, which, *how)


def hit_reaction(s):
    """A heavy blow from the front: thrown on its back foot, two steps to stand again."""
    c = flinch(s, 'hit_reaction', (1.5, 11), 12, 3, 8, frames=29, deep=1.5)
    step(c, 'r', 2, 9, (-1, 13), 4.5)
    step(c, 'r', 18, 27, (0, 0), 3.5)
    return c


def hit_reaction_stun(s):
    """Struck on the skull: the legs go wide, the head hangs and rolls round. The part between stun_loop_start and
    stun_loop_end repeats for as long as the stun lasts."""
    c = held(s, 'hit_reaction_stun', 104)
    f, a, b = c.f, 24.0, 78.0
    dull = flow(f, (0, 0), (5, 0.5), (16, 1.06), (a, 1), (b, 1), (96, 0), (104, 0))
    hit = shake_off(c, 0.4, 1.8, 5.0) * keys(f, (0, 1), (16, 1), (a, 0))
    w = 2 * np.pi * (f - a) / (b - a)
    on = keys(f, (12, 0), (a, 1), (b, 1), (94, 0))
    c.go(left=2.6 * on * np.sin(w), back=5 * hit + 3.5 * dull, up=-3 * np.abs(hit) - 5.0 * dull + 0.8 * on * np.sin(2 * w + 0.6))
    c.pitch += 7 * hit - 4 * dull + 1.2 * on * np.sin(2 * w)
    c.roll += 3.0 * on * np.sin(w + 0.3)
    c.bend[:, 2] += 5 * on * np.sin(w - 0.4)
    c.neck[:, 0] += -8 * dull + 4.5 * on * np.cos(w) - 6 * hit
    c.neck[:, 2] += 10 * on * np.sin(w - 0.7)
    c.neck[:, 1] += 7 * on * np.sin(w - 1.4)
    c.level *= 1 - 0.8 * dull
    c.jaw = c.jaw * (1 - dull) + dull * (0.05 + 0.12 * on * np.sin(2 * w))
    step(c, 'l', 5, 12, (4.0, -4.0), 3.5)
    step(c, 'r', 12, 19, (-4.0, 3.0), 3.5)
    step(c, 'l', 82, 90, (0, 0), 3.5)
    step(c, 'r', 92, 100, (0, 0), 3.5)
    c.wag(up=-1.6 * dull)
    for k in range(c.tail.shape[1]):
        c.tail[:, k, 1] += -2.4 * on * np.sin(w - 0.5 - 0.25 * k)
    c.mark('stun_loop_start', a)
    c.mark('stun_loop_end', b)
    return clear_ground(c)


# ---------------------------------------------------------------- jump, water, sleep

def over_ground(c, gap=0.0):
    """Lifts the way of the clip where the mesh would be in the ground while no foot stands on it."""
    s = c.skeleton
    if s.skin is None:
        return c
    G, H, _ = evaluate(c)
    air = ~(c.planted['l'] | c.planted['r'])
    need = np.zeros(c.n)
    for f in np.flatnonzero(air):
        need[f] = max(gap - s.skin.pose(G[f], H[f])[:, 2].min() - c.travel[f, 2], 0)
    c.travel[:, 2] += (SMOOTH(c.f, 1.6) * need[None]).max(1) * air
    return c


def falling(s, name='jump_loop'):
    """In the air: the tail up against the weight of the head, the legs ready for the ground."""
    def make(thigh, splay):
        c = Clip(s, name, 24, True, 0.0, 'air')
        t = c.t
        c.move[:, 1] += 0.5 * s.back
        c.pitch += 5 + 2.0 * wave(t, 1)
        c.roll += 1.6 * wave(t, 1, 0.3)
        c.level += 0.5
        c.tail_level += 0.3
        c.jaw += 0.30 + 0.05 * wave(t, 1, 0.3)
        c.neck[:, 0] += 2 + 2.6 * wave(t, 1, -0.15)
        c.neck[:, 2] += 2.0 * wave(t, 1, 0.15)
        for q, late in (('l', 0.0), ('r', 0.5)):
            c.air[q][:] = 1
            c.planted[q][:] = False
            c.hang[q][:] = [thigh, -20 - 0.4 * (12 - thigh), 18, -4]
            c.hang[q] += 9 * wave(t, 1, late)[:, None] * [1, -1, 1, 0.6]       # it treads the air for the ground
            c.splay[q][:] = splay
            c.grip[q][:] = 6
            c.ball[q][:] = [0, 0, 6 * s.k]
        c.wag(up=1.9)
        for k in range(c.tail.shape[1]):
            c.tail[:, k, 0] += 1.6 * wave(t, 1, -0.07 * k)
            c.tail[:, k, 1] += 2.2 * wave(t, 1, 0.25 - 0.07 * k)
        return c
    return fitted(make, ((12, 7), (9, 11), (6, 15), (3, 19), (0, 23), (-4, 27)))


def jump_start(s):
    c = Clip(s, 'jump_start', 15)
    f, up, k = c.f, 8.0, s.k
    air, stand = start_of(falling, s), start_of(idle, s)
    mix(c, stand, air, keys(f, (up - 2, 0), (15, 1)))
    c.go(back=flow(f, (0, 0), (4, 2.5), (up, -3), (15, 0)), up=flow(f, (0, 0), (4, -9.5), (up + 0.5, 3.0), (15, 0)))
    c.pitch += flow(f, (0, 0), (4, 3), (up, 8), (15, 0))
    c.neck[:, 0] += flow(f, (0, 0), (4, -4), (up, 5), (15, 0))
    for q in 'lr':
        c.air[q] = keys(f, (up + 0.3, 0), (up + 5, 1))
        c.ball[q] = np.tile(stand['ball'][q], (c.n, 1)) + np.outer(keys(f, (up + 0.3, 0), (up + 5, 1)), [0, 0, 10 * k])
        c.foot[q][:, 0] = keys(f, (4, 0), (up, -46), (up + 5, -20))
        c.splay[q] = stand['splay'][q] + 6 * keys(f, (0, 0), (4, 1), (up, 0)) + keys(f, (up, 0), (15, 1)) * (air['splay'][q] - stand['splay'][q])
        c.planted[q] = f <= up
    c.wag(up=flow(f, (0, 0), (4, 1.8), (up + 2, -2.4), (15, 0)))
    c.travel[:, 2] = np.where(f > up, 34 * k * (1 - np.clip(1 - (f - up) / (c.frames - up), 0, 1) ** 2), 0)
    over_ground(c)
    c.mark('leave_ground', up)
    c.joins = {'start': ('idle', 0), 'end': ('jump_loop', 0)}
    return c


def jump_land(s):
    c = Clip(s, 'jump_land', 20)
    f, touch, k = c.f, 5.0, s.k
    air, stand = start_of(falling, s), start_of(idle, s)
    going_on(mix(c, air, stand, keys(f, (0, 0), (14, 1))), falling(s), 6)
    c.go(back=flow(f, (0, 0), (touch + 4, -2.5), (20, 0)), up=flow(f, (0, 0), (touch, -0.5), (touch + 4, -10.0), (touch + 10, 0.6), (20, 0)))
    c.pitch += flow(f, (0, 0), (touch + 4, 1), (touch + 10, 2), (20, 0))
    c.neck[:, 0] += flow(f, (0, 0), (touch, 2), (touch + 5, -8), (touch + 11, 2), (20, 0))      # the head arrives last
    c.jaw += flow(f, (0, 0), (touch + 4, 0.35), (touch + 8, 0.1), (20, 0))
    for q, late in (('l', 0.0), ('r', 1.0)):
        on = touch + late
        c.air[q] = keys(f, (0, 1), (on - 1, 0))
        c.ball[q] = np.tile(stand['ball'][q], (c.n, 1)) + np.outer(keys(f, (0, 1), (on, 0)), [0, 0, 6 * k])
        c.foot[q][:, 0] = keys(f, (0, 0), (on - 1, -7), (on + 1.5, 0))                # the toes meet the ground first
        c.grip[q] *= keys(f, (0, 1), (on - 1, 0))
        c.splay[q] = air['splay'][q] + keys(f, (0, 0), (18, 1)) * (stand['splay'][q] - air['splay'][q]) + 7 * keys(f, (on, 0), (on + 4, 1), (17, 0))
        c.planted[q] = f >= on
        c.mark(f'footstep_{q}', on)
    c.travel[:, 2] = 7.3 * k * np.maximum(touch - f, 0)
    c.wag(up=flow(f, (0, 0), (touch + 3, 2.6), (touch + 10, -0.8), (20, 0)))
    over_ground(c)
    c.joins = {'start': ('jump_loop', 0), 'end': ('idle', 0)}
    return c


def swim(s, name, frames, speed=0.0, rate=0.0):
    """Afloat like a crocodile: the back and the skull plate over the water, the tail drives, the legs paddle."""
    side, go = np.sign(rate), speed > 0

    def make(splay, back):
        c = Clip(s, name, frames, True, speed * s.height / 0.72, 'swim', rate)
        t = c.t
        c.water_line = round(0.60 * s.height, 4)
        c.move[:, 1] += 0.4 * s.back
        c.pitch += (3 if go else 9) + 1.6 * wave(t, 1, 0.3)
        c.level += 0.55
        c.tail_level += 0.8
        c.jaw += 0.93 + 0.03 * wave(t, 1)
        c.neck[:, 0] += (6 if go else 9) + 1.6 * wave(t, 1, 0.75)
        c.go(up=1.0 + 1.4 * wave(t, 1, 0.1))
        c.roll += 2.2 * wave(t, 1, 0.55)
        c.yaw += (4.0 if go else 1.5) * wave(t, 1, 0.42)
        c.bend[:, 2] += (6.0 if go else 2.0) * wave(t, 1, 0.52)
        c.neck[:, 2] += -(7.0 if go else 2.0) * wave(t, 1, 0.47)
        beats, k = (2, 1.0) if go else (1, 0.6)
        for q, late in (('l', 0.0), ('r', 0.5)):
            c.air[q][:] = 1
            c.planted[q][:] = False
            c.hang[q][:] = [2 - back, -26 + 0.5 * back, 24, -14]
            c.hang[q] += k * np.stack([20 * wave(t, beats, late), 17 * wave(t, beats, late - 0.14), 14 * wave(t, beats, late - 0.22),
                                       24 * wave(t, beats, late - 0.30)], -1)
            c.splay[q][:] = splay
            c.grip[q] = -8 + 22 * np.clip(wave(t, beats, late + 0.25), 0, 1)
        c.swish(7.5 if go else 3.4, 1, lag=0.105, phase=0.1)
        if side:
            c.roll += side * 6
            c.bend[:, 2] += side * 6
            c.neck[:, 2] += side * 9
            c.wag(side=side * 2.8)
        return c
    return fitted(make, ((9, 0), (14, 6), (18, 12), (22, 18), (26, 24), (30, 30)))


def lair(s):
    """Asleep: belly and chin on the ground, the legs folded out at the sides, the tail round to its left."""
    c = Clip(s, 'lair', 2, True)
    pose = start_of(idle, s)
    mix(c, pose, pose, 0.0)
    c.tail_ends = None
    c.go(up=-29.0)
    c.pitch += 3.0
    c.bend[:, 2] += 4
    c.neck[:, 2] += 6
    c.neck[:, 0] += 1.0
    c.level *= 0
    c.jaw[:] = 0.7
    c.tail_level[:] = 0.9
    c.wag(up=-4.2)
    c.tail[:, 4:, 0] += 6.0
    c.wag(side=7.0)
    for q, side in (('l', 1), ('r', -1)):
        c.splay[q][:] = 70
        c.ball[q][:, 0] += side * 16 * s.k
        c.foot[q][:, 2] = side * 45
    if s.skin is not None:                                           # down until the belly lies
        G, H, _ = evaluate(c)
        c.move[:, 2] -= s.skin.pose(G[0], H[0])[s.verts('pelvis', 'spine', 'chest'), 2].min() - 0.003 * s.height
    return clear_ground(c)


def sleep_loop(s):
    c = Clip(s, 'sleep_loop', 120, True)
    pose = start_of(lair, s)
    mix(c, pose, pose, 0.0)
    c.tail_ends = None
    slow = 0.5 - 0.5 * np.cos(2 * np.pi * c.t ** 0.85)                # in quicker than out
    c.go(up=0.9 * slow)
    c.bend[:, 0] += 1.6 * slow
    c.neck[:, 0] += -0.8 * slow
    c.jaw += -0.10 * keys(c.t, (0.45, 0), (0.6, 1), (0.8, 0))
    c.tail[:, 5:, 1] += -2.4 * keys(c.t, (0.62, 0), (0.67, 1), (0.76, 0))[:, None]
    return clear_ground(c)


def sleep_enter(s):
    """Treads its place, sinks in two halts with the legs going wide, lays the chin down and breathes out."""
    c = Clip(s, 'sleep_enter', 112)
    f = c.f
    a, b = start_of(idle, s), start_of(sleep_loop, s)
    mix(c, a, b, 0.0)
    down = flow(f, (12, 0), (34, 0.45), (42, 0.48), (68, 1.0), (112, 1))
    for q, side, at in (('l', 1, 4), ('r', -1, 15)):
        step(c, q, at, at + 10, (b['ball'][q][0] / s.k, b['ball'][q][1] / s.k, side * 45), 4.0, heel=-16.0)
        c.splay[q] = a['splay'][q] + down * (b['splay'][q] - a['splay'][q])
    for k, w in (('move', down), ('pitch', down), ('bend', down), ('neck', keys(f, (30, 0), (78, 1))), ('level', down), ('jaw', keys(f, (30, 0), (60, 1))),
                 ('tail', keys(f, (24, 0), (88, 1))), ('tail_level', down)):
        setattr(c, k, a[k] + np.multiply.outer(w, b[k] - a[k]))
    c.neck[:, 2] += flow(f, (0, 0), (12, 14), (30, -14), (52, 0), (112, 0))
    c.neck[:, 0] += flow(f, (0, 0), (16, -9), (36, -4), (58, 4), (84, 0), (112, 0))
    c.go(left=1.8 * flow(f, (0, 0), (9, -1), (20, 1), (32, 0), (112, 0)))
    c.bend[:, 0] += 1.6 * keys(f, (84, 0), (92, 1), (108, 0))
    yawn = keys(f, (44, 0), (55, 1), (60, 1), (70, 0))
    c.jaw = c.jaw * (1 - yawn) - 0.85 * yawn
    c.neck[:, 0] += 8 * yawn
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return clear_ground(c)


def sleep_exit(s):
    """The head comes up first and looks, then the legs push the body up and a shiver runs off it."""
    c = Clip(s, 'sleep_exit', 88)
    f = c.f
    a, b = start_of(sleep_loop, s), start_of(idle, s)
    mix(c, a, b, 0.0)
    up = flow(f, (24, 0), (31, -0.03), (54, 1.05), (62, 1), (88, 1))
    head = flow(f, (3, 0), (22, 0.7), (40, 0.8), (56, 1), (88, 1))
    for k, w in (('move', up), ('pitch', up), ('bend', up), ('neck', head), ('level', up), ('jaw', head), ('tail', keys(f, (18, 0), (62, 1))),
                 ('tail_level', up)):
        setattr(c, k, a[k] + np.multiply.outer(w, b[k] - a[k]))
    c.neck[:, 0] += 13 * keys(f, (4, 0), (20, 1), (30, 1), (52, 0))
    c.neck[:, 2] += flow(f, (0, 0), (10, 0), (22, -16), (32, 8), (48, 0), (88, 0))
    for q, at in (('l', 54), ('r', 66)):
        c.splay[q] = a['splay'][q] + up * (b['splay'][q] - a['splay'][q])
        step(c, q, at, at + 10, (0, 0, 0), 4.0, heel=-16.0)
    turn = keys(f, (62, 0), (67, 1), (73, 1), (83, 0))
    c.neck[:, 1] += 8 * turn * np.sin(2 * np.pi * 4.6 * f / FPS)
    c.bend[:, 1] += 4 * turn * np.sin(2 * np.pi * 4.6 * f / FPS - 1)
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return clear_ground(c)


# ---------------------------------------------------------------- the limp body

TRUNK = ['pelvis', 'spine', 'chest', 'neck', 'head']
PITCH = np.array([[-1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]).T                 # columns: pitch, roll, yaw of the clips
# joint limits in degrees about those axes: pitch from to, roll, yaw
ROOM = {'spine': ((-9, 7), 7, 8), 'chest': ((-9, 7), 7, 8), 'neck': ((-9, 9), 9, 12), 'head': ((-11, 11), 12, 15), 'thigh': ((-60, 50), 26, 12),
        'shin': ((-90, 32), 6, 6), 'hock': ((-46, 70), 6, 6), 'foot': ((-52, 44), 12, 10), 'tail': ((-15, 15), 5, 15)}
SLACK = {'thigh': 12, 'shin': -34, 'hock': 30, 'foot': -14, 'neck': -2, 'head': -3, 'tail': -1.5}      # where a limp joint comes to rest
# share of the weight on a joint that its dry friction holds, and of the ground's friction a part has: the trunk is packed with
# flesh, a tail that is held stands in a hoop, a leg that sticks where it kneels props the rump up
DRY = {'spine': 0.5, 'chest': 0.5, 'neck': 0.3, 'head': 0.3, 'jaw': 0.3, 'tail': 0.04}
GRIP = 0.35


def part(name):
    return name.split('_')[0]


def group(name):
    p = part(name)
    return 'trunk' if name in TRUNK else 'jaw' if p == 'jaw' else 'tail' if p == 'tail' else 'leg' + name[-2:]


class Frame:
    """What limp_body reads of a skeleton."""

    def __init__(self, s):
        self.s, self.index, self.head, self.tail, self.names = s, s.at, s.heads, s.tails.copy(), s.order
        self.at, self.mesh, self.height = s.at, s.mesh, s.height
        for q in 'lr':                                               # a foot is as long as its toes
            self.tail[s.at['foot_' + q]] = np.mean([s.tail[b.replace('_01_', '_02_')] for b in s.toes[q] if '_01_' in b and s.front(b)], 0)


FACE = 93         # percentile of the distance from its axis that counts as the thickness of the head and of the jaw


class LimpBody(limp_body.Body):
    """Trunk with the skull, the jaw, both legs and the tail as rigid bodies measured on the mesh. The jaw muscles are no
    bodies: the bow is solved between skull and jaw afterwards. A toe goes with its foot."""

    def __init__(self, frame, trunk):
        s = frame.s
        self.s = frame
        self.names = list(trunk) + ['jaw'] + s.tails_ + [f'{b}_{q}' for q in 'lr' for b in LEG]
        self.names.sort(key=s.at.get)
        self.bones = [s.at[n] for n in self.names]
        self.at = {b: i for i, b in enumerate(self.bones)}
        n = len(self.bones)
        carrier = np.full(len(s.order), -1)
        for b, p in enumerate(s.parent):
            carrier[b] = self.at.get(b, carrier[p] if p >= 0 else -1)
        self.carrier = carrier
        self.parent = [carrier[s.parent[b]] if s.parent[b] >= 0 else -1 for b in self.bones]
        held, V, height = carrier[s.owner], s.skin.V, s.height
        way = np.random.default_rng(1).normal(size=(500, 3))                 # the crest has horns: many directions
        self.points, self.radius, self.begin, self.flat = [], np.zeros(n), np.zeros(n), np.zeros(n)
        for i, b in enumerate(self.bones):
            a, z = frame.head[b], frame.tail[b]
            P = V[held == i]
            if len(P) < 12:
                P = np.vstack([P, a + np.linspace(0, 1, 9)[:, None] * (z - a)])
            axis = (z - a) / max(np.linalg.norm(z - a), 1e-9)
            off = P - a
            wide, along = np.linalg.norm(off - np.outer(off @ axis, axis), axis=1), off @ axis
            if self.names[i] in ('head', 'jaw'):                     # the legs lie against the cheeks: the widest part counts,
                self.radius[i] = min(np.percentile(wide, FACE), 0.36 * height)                      # and its round end stops where the cheeks stop
                self.begin[i] = np.clip((self.radius[i] + along.min()) / np.linalg.norm(z - a), 0, 0.5)
            else:
                self.radius[i] = np.clip(np.percentile(wide, 50 if self.names[i] in TRUNK else 88), 0.008 * height, 0.17 * height)
            self.points.append(np.unique(P[np.argmax(P @ way.T, 0)], axis=0))
        self.grip = np.array([1.0 if k in TRUNK or k == 'jaw' else GRIP for k in self.names])
        self.weigh(s.mesh, held, height)
        self.points = [p - c for p, c in zip(self.points, self.com)]
        self.joints = np.array([i for i in range(n) if self.parent[i] >= 0])
        self.up = np.array([self.parent[i] for i in self.joints])
        self.low, self.high, self.slack = self.joint_rules()
        self.ties = self.tendons()
        kind = [group(b) for b in self.names]
        near = ({'trunk', 'jaw'}, {'trunk', 'tail'}, {'jaw', 'tail'})
        face = ('head', 'jaw')
        self.pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if kind[i] != kind[j] and {kind[i], kind[j]} not in near
                      and ('thigh' not in (part(self.names[i]), part(self.names[j])) or face[0] in (self.names[i], self.names[j]) or face[1] in (self.names[i], self.names[j]))]

    def dryness(self):
        return np.array([DRY.get(part(self.names[i]), own) for i, own in zip(self.joints, super().dryness())])

    def joint_rules(self):
        s, low, high, slack = self.s.s, [], [], []
        self.axes = np.tile(PITCH, (len(self.joints), 1, 1))
        for i in self.joints:
            kind = part(self.names[i])
            (a, b), roll, yaw = ((-tp.GAPE, s.shut), 0.3, 0.3) if kind == 'jaw' else ROOM[kind]
            if kind == 'shin':
                a = s.folds()[self.names[i][-1]][0]
            if kind == 'hock':
                b = s.folds()[self.names[i][-1]][1]
            low.append((a, -roll, -yaw))
            high.append((b, roll, yaw))
            slack.append(X(float(0.15 * s.shut if self.names[i] == 'jaw' else SLACK.get(part(self.names[i]), 0.0))))
        return np.radians(np.array(low, float)), np.radians(np.array(high, float)), np.array(slack)


def angles(R):
    """(pitch, roll, yaw) in degrees with R = Z(yaw) @ Y(roll) @ X(pitch)."""
    roll = np.arcsin(np.clip(-R[..., 2, 0], -1, 1))
    return np.degrees(np.stack([-np.arctan2(R[..., 2, 1], R[..., 2, 2]), roll, np.arctan2(R[..., 1, 0], R[..., 0, 0])], -1))


def let_go(c, at, muscle, until=None, **how):
    """From sample at (to until, or the end) the creature is dead weight: it takes the state and the speed the clip has
    there. muscle: (bone name, samples since at) -> Hz of the pull toward the authored pose."""
    s = c.skeleton
    end = c.frames if until is None else until
    G, H, _ = evaluate(c)
    H = H + c.travel[:, None]
    frame, since = Frame(s), c.f - at
    names = LimpBody(frame, TRUNK).names
    tone = np.stack([np.broadcast_to(np.asarray(muscle(n, since), float), since.shape) for n in names], 1)
    turns, pelvis, limp, facts = limp_body.fall(frame, TRUNK, G, H, at, tone, until=end, make=LimpBody, **how)
    facts['quality'] = fall_quality.measure(limp, turns, pelvis, at, end, facts['impact'])
    c.facts['physics'] = facts
    sim = {n: turns[:, i] for i, n in enumerate(limp.names)}
    # the solver holds a limit to a fraction of a degree; the teeth ask for all of it
    pitch = np.clip(angles(np.swapaxes(sim['head'], -1, -2) @ sim['jaw'])[:, 0], -tp.GAPE, s.shut)
    sim['jaw'] = sim['head'] @ X(pitch)
    inside = (c.f >= at) & (c.f <= end)
    full = {}
    for b, n in enumerate(s.order):
        i = limp.carrier[b]
        if i < 0 or n.startswith('masseter'):
            continue
        carried_ = sim[limp.names[i]] @ np.swapaxes(G[:, limp.bones[i]], -1, -2) @ G[:, b]
        full[n] = np.where(inside[:, None, None], carried_, G[:, b])
    c.whole.update(full)
    c.move[inside] = (pelvis - s.head['pelvis'] - c.travel)[inside]
    for q in 'lr':
        c.planted[q][inside] = False
    swing_back(c, at, end)
    # the mesh never sinks into the ground: what the points of the bodies missed lifts the whole body, smoothly
    G, H, _ = evaluate(c)
    sunk = np.zeros(c.n)
    for f in range(at, end + 1):
        sunk[f] = max(0.0, -0.005 * s.height - s.skin.pose(G[f], H[f])[:, 2].min() - c.travel[f, 2])
    lift = (SMOOTH(c.f, 2.0) * sunk[None]).max(1) * np.clip((c.f - at) / 3, 0, 1)
    c.move[:, 2] += np.where(inside, lift, 0)
    facts['lifted_cm'] = round(100 * float(sunk.max()), 1)
    c.facts['simulated'] = [int(at), int(end)]
    return c


def swing_back(c, at, end, every=2):
    """The solver knows the limbs as round bars. Where the mesh of a limp leg still ends up in the head or in the other leg it
    lies a little elsewhere: turned at the hip, back and outward, by the smallest turn that is clear and does not push it
    into the ground, or else by the one that is least of both (let_go lifts the body out of the ground). The leg that lies
    lower goes first. The turns are evened over the frames, so it looks twice."""
    s = c.skeleton
    G, H, _ = evaluate(c)
    low = lambda q: H[end, s.at['foot_' + q], 2]
    first, second = sorted('lr', key=low)
    turns = sorted(((b, o) for b in range(0, 31, 5) for o in range(0, 31, 5)), key=sum)
    most = 0.0
    for q in (first, second, first, second):
        side, hip = 1 if q == 'l' else -1, s.at['thigh_' + q]
        ids = [s.at[n] for n in s.order if n.endswith('_' + q) and part(n) in (*LEG, 'toe1', 'toe2', 'toe3', 'toe4', 'toe5')]
        mine = np.unique(s.skin.parts['leg_' + q])
        pairs = [('leg_' + q, 'face')] + ([('leg_l', 'leg_r')] if q == second else [])
        up = G[:, s.parent[hip]]
        found, last = np.zeros((c.n, 2)), (0, 0)

        def swung(f, turn):
            g, h = G[f].copy(), H[f].copy()
            R = up[f] @ Y(-side * float(turn[1])) @ X(-float(turn[0])) @ up[f].T
            g[ids], h[ids] = R @ G[f, ids], H[f, hip] + (H[f, ids] - H[f, hip]) @ R.T
            return s.skin.pose(g, h)
        for f in range(at, end + 1, every):
            floor = min(swung(f, (0, 0))[mine, 2].min(), -0.003 * s.height) - 0.004 * s.height
            best = None
            for turn in [(0, 0), last, *sorted(turns, key=lambda k: sum(k) + 0.4 * (abs(k[0] - last[0]) + abs(k[1] - last[1])))]:
                P = swung(f, turn)
                sunk = max(0.0, floor - P[mine, 2].min()) / s.height
                if sunk > 0.03:
                    continue
                deep = max((d for _, d in s.skin.crossings(P, pairs).values()), default=0.0)
                if best is None or deep + 0.1 * sum(turn) + 250 * sunk < best[0]:
                    best = deep + 0.1 * sum(turn) + 250 * sunk, turn
                if deep < 400 * PINNED * s.height and not sunk:
                    best = 0.0, turn
                    break
            found[f] = last = best[1] if best else last              # none is clear: the one that is in the least
        if found.any():
            most = max(most, found.sum(1).max())
            found = np.stack([np.interp(c.f, np.arange(at, end + 1, every), found[at:end + 1:every, k]) for k in (0, 1)], 1)
            found = (SMOOTH(c.f, 2.5)[:, :, None] * found[None]).max(1) * (keys(c.f, (at, 0), (at + 6, 1)) * (c.f <= end))[:, None]
            R = up @ Y(-side * found[:, 1]) @ X(-found[:, 0]) @ np.swapaxes(up, -1, -2)
            for n in [s.order[i] for i in ids]:
                c.whole[n] = R @ c.whole[n]
            G, H, _ = evaluate(c)
    c.facts['physics']['leg_moved_deg'] = round(float(most), 1)


def fade(trunk=9.0, limbs=6.0, jaw=6.0, tail=5.0, hold=0.0, late=None):
    """Muscles that lose their strength: samples to a third of it, by part. hold: samples before it starts; late: {bone
    start: extra samples}, the leg that gives way last."""
    rate = {'trunk': (6.5, trunk), 'jaw': (5.0, jaw), 'tail': (4.0, tail), 'leg': (9.0, limbs)}

    def muscle(name, k):
        hz, r = rate[group(name).split('_')[0]]
        wait = hold + sum(v for n, v in (late or {}).items() if name.endswith(n[-2:]) and part(name) == part(n))
        return hz * np.exp(-np.maximum(k - wait, 0) / r) + (0.3 if name in TRUNK else 0.0)
    return muscle


def finish(c, at, start, muscle, **how):
    """The death goes on as physics from sample at; start: only the authored beginning and the first frames of the fall, for
    an engine that lets its own ragdoll take over from here."""
    clear_legs(low_hip(c))
    if start:
        short = cut(c, Clip(c.skeleton, c.name, at + 3))
        short.joins = {'start': ('idle', 0)}
        short.mark('ragdoll', short.frames)
        return short
    let_go(c, at, muscle, **how)
    c.joins = {'start': ('idle', 0)}
    c.mark('remove_collidability', 3)
    c.mark('body_fall', c.facts['physics']['impact'])
    return c


def cut(full, c):
    for k in PLAIN + ('travel',):
        setattr(c, k, getattr(full, k)[:c.n].copy())
    for k in SIDED + ('planted',):
        setattr(c, k, {q: getattr(full, k)[q][:c.n].copy() for q in 'lr'})
    c.markers = [m for m in full.markers if m['frame'] <= c.frames]
    c.tail_ends = None if full.tail_ends is None else (full.tail_ends[0], None)
    c.hock_ends = {q: (full.hock_ends[q][0], None) for q in 'lr'}
    c.facts = {'cut': True}
    return c


def death(s, name='death', side=1, start=False):
    """Struck in the flank: thrown against its far leg, the mouth wide open, and over on its side under its own head."""
    c = held(s, name, 78)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (9, 0.7), (18, 0.4), (78, 0.4))
    lean = flow(f, (0, 0), (3, 0.05), (14, 1), (78, 1.1))
    near = 'r' if side < 0 else 'l'
    c.go(left=side * (3.0 * hit + 7.5 * lean), back=1.5 * hit, up=1.0 * hit - 5.0 * lean)
    c.roll += side * 25 * lean
    c.yaw += -side * 7 * hit
    c.pitch += 6 * hit
    c.bend += np.stack([3 * hit, side * 5 * hit, -side * 8 * hit], -1)
    c.neck += np.stack([8 * hit, -side * 8 * hit, -side * 14 * hit], -1)
    wide = keys(f, (0, 0), (4, 1), (16, 0.9), (34, 0.5))
    c.jaw = c.jaw * (1 - wide) - 0.95 * wide
    c.wag(up=-1.8 * hit, side=side * 2.0 * hit)
    step(c, near, 4, 11, (side * 1.5, 3), 4.0)                       # not out to the side: there the leg props the dead body up
    return finish(c, 12, start, fade(hold=1.0, late={'thigh_' + near: -1.0}), slack_hz=0.7, flesh=5.0, kick=((side * 0.6, 0, 0), (0, side * 4.5, 0)))


def death_forward(s, name='death_forward', start=False):
    """Hit from behind: both knees give and the skull ploughs the ground."""
    c = held(s, name, 76)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (12, 0.8), (76, 0.8))
    c.go(left=1.0 * hit, back=-9.0 * hit, up=-4.0 * keys(f, (3, 0), (13, 1)))
    c.pitch += -5 * hit
    c.bend[:, 0] += 3 * keys(f, (0, 0), (4, 1), (12, -0.6), (76, -0.6))
    c.neck[:, 0] += 10 * keys(f, (0, 0), (5, 1), (13, 0.1))
    c.neck[:, 2] += 7 * hit
    wide = keys(f, (0, 0), (5, 1), (18, 0.7), (40, 0.4))
    c.jaw = c.jaw * (1 - wide) - 0.85 * wide
    c.wag(up=2.4 * hit, side=0.8 * hit)
    step(c, 'r', 4, 11, (0, -17), 3.5)
    return finish(c, 11, start, fade(limbs=3.0), kick=((0.1, -0.7, 0.0), (0.7, 0.5, 0.3)), slack_hz=0.7, flesh=4.5)


def death_back(s, name='death_back', start=False):
    """Thrown over backwards by a blow on the skull: it sits down on its tail and rolls off it."""
    c = held(s, name, 82)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (12, 1.2), (82, 1.2))
    c.go(left=-1.0 * hit, back=7.0 * hit, up=1.5 * hit - 3.0 * keys(f, (4, 0), (12, 1)))
    c.pitch += 16 * hit
    c.roll += 8 * keys(f, (3, 0), (14, 1))
    c.bend[:, 0] += 4 * hit
    c.bend[:, 2] += 4 * hit
    c.neck[:, 0] += 9 * keys(f, (0, 0), (4, 1), (12, 0.6))
    c.neck[:, 1] += 6 * hit
    wide = keys(f, (0, 0), (4, 1), (22, 0.9), (44, 0.5))
    c.jaw = c.jaw * (1 - wide) - 1.0 * wide
    c.wag(up=1.2 * hit)
    step(c, 'l', 3, 10, (1, 13), 4.0)
    return finish(c, 11, start, fade(limbs=4.0, trunk=6.0), kick=((0.4, 0.6, 0.2), (-1.5, 5.5, 0.3)), slack_hz=0.7, flesh=4.0)


def death_collapse(s, name='death_collapse', start=False):
    """Bled out: it sways, the head grows too heavy, comes up once more, and everything lets go."""
    c = held(s, name, 112)
    f = c.f
    weak = flow(f, (0, 0), (20, 0.4), (46, 1), (112, 1))
    sway = np.sin(2 * np.pi * f / 27.0) * keys(f, (0, 0), (12, 1), (46, 1), (58, 0))
    c.go(left=2.2 * sway, back=1.0 * weak, up=-6.5 * weak)
    c.roll += 4 * sway + 4 * weak
    c.pitch += -4 * weak
    c.bend[:, 1] += 3 * sway
    c.neck[:, 0] += -13 * weak + 12 * keys(f, (30, 0), (39, 1), (50, 0))
    c.neck[:, 2] += 6 * sway - 6 * weak
    c.level *= 1 - np.clip(weak, 0, 1)
    pant = flow(f, (0, c.jaw[0]), (14, 0.0), (22, 0.45), (31, -0.55), (38, -0.7), (47, 0.1), (56, -0.2), (112, -0.2))
    c.jaw[:] = pant
    c.wag(up=-1.8 * weak)
    step(c, 'l', 14, 22, (5, -5), 4.0, heel=-16.0)
    clear_ground(c)
    return finish(c, 46, start, fade(trunk=12, limbs=7, tail=6, late={'thigh_l': 4, 'shin_l': 4}), slack_hz=0.7, flesh=6.0)


# ---------------------------------------------------------------- knocked down, and up again

def get_up(c, at, end, trunk, head, tail, feet, low):
    """From where the body lies at sample end into the authored pose of the clip. trunk, head, tail: 0..1 per sample, how
    much of the authored pose is reached; feet: side -> (lift, stand), the samples of the step that brings a foot from
    where it fell to where it stands. The way the fall carried the body becomes the clip's travel. low: how far the
    authored pose is still the crouch it rises from, 1..0 per sample."""
    s, f = c.skeleton, c.f
    after = f > end
    low = low * after
    c.go(up=-11.5 * low, back=1.0 * low)
    c.pitch += 4 * low
    c.level *= 1 - low
    for q in 'lr':
        c.splay[q] += 36 * low
    G, H, _ = evaluate(c)
    foot = {q: s.at['foot_' + q] for q in 'lr'}
    fell = {q: H[end, i] + G[end, i] @ (s.tails[i] - s.heads[i]) for q, i in foot.items()}
    lies = {n: R[end] for n, R in c.whole.items()}
    drift = np.outer(keys(f, (at, 0), (end, 1)), (c.move[end] - c.move[-1]) * [1, 1, 0])
    c.travel += drift
    share = {'trunk': trunk, 'jaw': head, 'tail': tail}
    kind = lambda n: 'trunk' if part(n) in ('root', 'mount', 'mouth') else 'leg' if n.startswith('toe') else group(n).split('_')[0]
    legs = [n for n in c.whole if kind(n) == 'leg']
    held_ = {n: c.whole[n].copy() for n in legs}
    for n, R in c.whole.items():
        if n not in legs:
            w = head if n in ('neck', 'head', 'mouth') else share[kind(n)]
            R[after] = tp.slerp(lies[n], G[:, s.at[n]], w)[after]
    c.whole['jaw'] = c.whole['head'] @ X(np.clip(angles(np.swapaxes(c.whole['head'], -1, -2) @ c.whole['jaw'])[:, 0], -tp.GAPE, s.shut))
    c.move[~after] -= drift[~after]
    begin = c.move[end] + 0.0
    c.move[after] = (begin + trunk[:, None] * (c.move - begin))[after]
    for q in 'lr':
        a, b = feet[q]
        w, u = keys(f, (a, 0), (b, 1)), np.clip((f - a) / (b - a), 0, 1)
        home, angle = c.ball[q].copy(), angles(lies['foot_' + q])
        lying = fell[q] - s.ball[q] - drift[end]
        c.ball[q][after] = (lying + w[:, None] * (home - lying) + np.outer(4.5 * s.k * np.sin(np.pi * u) ** 1.2, [0, 0, 1]))[after]
        c.foot[q][after] = (angle + w[:, None] * (c.foot[q] - angle))[after]
        c.planted[q] = np.where(after, f >= b, c.planted[q])
        c.air[q][after] = 0
        c.mark(f'footstep_{q}', b)
    quick = keys(f, (end, 0), (end + 10, 1))
    mine = s.verts('pelvis', 'spine', 'chest', 'neck', 'head', 'jaw', 'masseter', 'thigh', 'shin', 'hock', 'tail')
    for _ in range(10):                                              # the legs to the way of the body, the body out of the ground
        for n in legs:
            c.whole.pop(n, None)
        G, _, _ = evaluate(c)
        c.whole.update({n: np.where(after[:, None, None], tp.slerp(lies[n], G[:, s.at[n]], quick), held_[n]) for n in legs})
        G, H, _ = evaluate(c)
        sunk, hit = np.zeros(c.n), {q: np.zeros(c.n) for q in 'lr'}
        for k in range(end + 1, c.n):
            Q = s.skin.pose(G[k], H[k])
            sunk[k] = max(0.0, -0.005 * s.height - Q[mine, 2].min() - c.travel[k, 2])
            for pair, (_, deep) in s.skin.crossings(Q, [('leg_l', 'face'), ('leg_r', 'face')]).items():
                hit[pair[4]][k] = deep > 500 * DEEP * s.height
        if sunk.max() < 0.002 * s.height and not (hit['l'] + hit['r']).any():
            break
        on = np.clip((f - end) / 3, 0, 1) * ends_free(c)
        c.move[:, 2] += (SMOOTH(f, 3.0) * sunk[None]).max(1) * on
        for q in 'lr':                                               # a knee that rises into the cheek goes outward, the body higher
            wide = (SMOOTH(f, 3.0) * hit[q][None]).max(1) * on
            c.splay[q] += np.minimum(7 * wide, np.maximum(56 - c.splay[q], 0))
            c.move[:, 2] += 0.006 * s.height * wide
    return c


def knockdown(s, name, hit_, frames, at, end, muscle, kick, feet, **times):
    c = held(s, name, frames)
    hit = keys(c.f, (0, 0), (4, 1), (at + 1, 1), (at + 2, 0))
    hit_(c, hit)
    wide = keys(c.f, (0, 0), (4, 1), (28, 0.6), (48, 0))
    c.jaw = c.jaw * (1 - wide) - 0.8 * wide
    clear_legs(low_hip(c))
    let_go(c, at, muscle, until=end, kick=kick, slack_hz=0.8, flesh=5.5)
    c.markers = [m for m in c.markers if m['frame'] <= at]
    c.mark('body_fall', c.facts['physics']['impact'])
    return get_up(c, at, end, feet=feet, **times)


def knockdown_forward(s):
    """Struck from behind: down on its chest and its chin; it gets its feet under it and pushes up. The tail keeps its
    strength: a limp one is on the ground before the body is, and the body coming down throws it up again."""
    def blow(c, hit):
        c.pitch += -5 * hit
        c.go(back=-6.0 * hit)
        c.neck[:, 0] += 9 * hit
    f = np.arange(93.0)
    return knockdown(s, 'knockdown_forward', blow, 92, 6, 34, fade(trunk=16, limbs=4, jaw=10, tail=18), ((0.0, -1.1, 0.2), (0.4, 0, 0)),
                     {'l': (40, 52), 'r': (52, 63)}, trunk=flow(f, (34, 0), (56, 1), (92, 1)), head=flow(f, (33, 0), (50, 1), (92, 1)),
                     tail=flow(f, (34, 0), (66, 1), (92, 1)), low=1 - keys(f, (56, 0), (88, 1)))


def knockdown_back(s):
    """Struck on the skull: over on its haunches and its tail; it rolls forward on its feet and rises."""
    def blow(c, hit):
        c.pitch += 10 * hit
        c.go(back=7.0 * hit)
        c.neck[:, 0] += 7 * hit
    f = np.arange(97.0)
    return knockdown(s, 'knockdown_back', blow, 96, 6, 34, fade(trunk=22, limbs=4, jaw=10, tail=9), ((0.05, 0.9, 0.2), (-1.0, 0.4, 0.15)),
                     {'r': (42, 54), 'l': (54, 66)}, trunk=flow(f, (34, 0), (58, 1), (96, 1)), head=flow(f, (33, 0), (52, 1), (96, 1)),
                     tail=flow(f, (34, 0), (68, 1), (96, 1)), low=1 - keys(f, (60, 0), (92, 1)))


# ---------------------------------------------------------------- the set

def parts():
    """(author, arguments): one entry per clip."""
    try:
        from .tailed_biped_passages import PASSAGES                 # they build on this module
    except ImportError:
        from tailed_biped_passages import PASSAGES
    return [(idle,), (walk,), (walk, 'walk_backward', -42.0, 0.0, 26), (walk, 'walk_turn_left', 62.0, 50.0), (walk, 'walk_turn_right', 62.0, -50.0),
            (run,), (run, 'run_turn_left', 215.0, 70.0), (run, 'run_turn_right', 215.0, -70.0), (turn_in_place, 'turn_left', 75.0),
            (turn_in_place, 'turn_right', -75.0), (stretch,), (idle_look,), (idle_sniff,), (idle_roar,), (idle_shake,),
            (attack_bite,), (attack_snap,), (attack_shake,), (attack_lunge,), (attack_tail,), (attack_slam,),
            *[(flinches, f'flinch_{k}') for k in ('front', 'back', 'left', 'right')], (hit_reaction,), (hit_reaction_stun,),
            (knockdown_forward,), (knockdown_back,), (jump_start,), (falling, 'jump_loop'), (jump_land,),
            (swim, 'swim_idle', 60), (swim, 'swim_forward', 32, 90.0), (swim, 'swim_turn_left', 32, 90.0, 45.0), (swim, 'swim_turn_right', 32, 90.0, -45.0),
            (sleep_enter,), (sleep_loop,), (sleep_exit,), (death,), (death, 'death_right', -1), (death_forward,), (death_back,), (death_collapse,),
            (death, 'death_start', 1, True), (death, 'death_start_right', -1, True), (death_forward, 'death_start_forward', True),
            (death_back, 'death_start_back', True), *PASSAGES]


# ---------------------------------------------------------------- measured and judged

BANDS = {'walk': ((0.6, 2.0), (0.52, 0.66)), 'run': ((0.5, 1.4), (0.41, 0.57)), 'turn': ((0.5, 1.4), (0.5, 0.8)), 'swim': ((0.8, 2.5), None)}
TIMES = {'idle': (2.0, 6.5), 'stretch': (2.5, 5.0), 'attack': (0.8, 2.4), 'flinch': (0.5, 0.5), 'hit_reaction': (0.5, 1.0), 'hit_reaction_stun': (2.0, 4.5),
         'death': (1.0, 4.5), 'death_start': (0.4, 1.0), 'knockdown': (2.0, 4.5), 'jump_start': (0.2, 0.5), 'jump_loop': (0.3, 1.5),
         'jump_land': (0.3, 0.7), 'sleep_enter': (1.5, 5.0), 'sleep_loop': (2.0, 10.0), 'sleep_exit': (1.5, 3.0)}
LAID = 0.36        # of the height: where the hips and the tail of a dead body end at most; standing they are at 0.64
DEEP, PINNED = 0.004, 0.014      # of the height: how far one part may press into another in a living clip; under a dead weight
STANDS = ('idle', 'hit_reaction_stun')                               # the weight stays over the feet all through


def ground_way(c):
    """(samples, 3) way of the actor and its heading in degrees: what the game adds to a clip made in place."""
    v, w, t = c.speed / 100, np.radians(c.turn_rate), c.f / FPS
    way = np.stack([0 * t, -v * t, 0 * t], -1) if not w else np.stack([v / w * (1 - np.cos(w * t)), -v / w * np.sin(w * t), 0 * t], -1)
    return way + c.travel, np.degrees(w * t)


def outside(points, at):
    """Metres the point lies outside the convex hull of the points on the ground; negative inside."""
    from scipy.spatial import ConvexHull, QhullError
    try:
        hull = ConvexHull(points)
    except (QhullError, ValueError):
        return 0.0
    return float((hull.equations[:, :2] @ at + hull.equations[:, 2]).max())


def measure(c, G, H, miss):
    """The numbers of one clip, read back from the evaluated bones and from the posed mesh of its samples."""
    s, n, h = c.skeleton, c.n, c.skeleton.height
    way, heading = ground_way(c)
    turned = Z(heading)
    tips = H + mul(G, s.tails - s.heads)
    W = np.concatenate([H, tips], 1)
    W = mul(turned[:, None], W) + way[:, None]
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 3), 'loop': c.loop}
    out['closure'] = round(float(np.linalg.norm(np.concatenate([H, tips], 1)[-1] - np.concatenate([H, tips], 1)[0], axis=1).max() / h), 6)
    out['foot_miss_mm'] = round(max(float((m * c.planted[q]).max()) for q, m in miss.items()) * 1000, 2)
    slip = drag = 0.0
    dead = np.zeros(n, bool)
    if 'simulated' in c.facts:
        a, b = c.facts['simulated']
        dead[a:b + 1] = True
        if b < c.frames:
            out['seam_step_m'] = round(float(np.linalg.norm(H[b + 1] - H[b], axis=1).max()), 4)
        ids = [s.at[k] for k in ('pelvis', *s.tails_)]
        top = max(ids, key=lambda i: H[-1, i, 2])
        out['ends_up'] = [round(float(H[-1, top, 2] + c.travel[-1, 2]), 3), s.order[top]]
    out['feet'] = {}
    for q in 'lr':
        i = s.at['foot_' + q] + len(s.order)
        ball, on = W[:, i], c.planted[q]
        moved = np.linalg.norm(np.diff(ball[:, :2], axis=0), axis=1) * 100
        both = on[1:] & on[:-1]
        slip = max(slip, float((moved * both).max(initial=0)))
        lies = dead.copy()                                           # a leg that lies does not stand: it counts again from its first step on
        if lies.any() and not lies[-1]:
            lies[:np.flatnonzero(on & (np.arange(n) > c.facts['simulated'][1]))[0]] = True
        near, run_ = (ball[:, 2] <= s.ball[q][2] + 0.006 * h) & ~lies, 0.0
        for step_, touch in zip(moved, near[1:] & near[:-1]):
            run_ = run_ + step_ if touch else 0.0
            drag = max(drag, run_)
        out['feet'][q] = {'duty': round(float(on[:-1].mean()), 3), 'contacts': int(np.sum(on[:-1] & ~np.roll(on[:-1], 1)))}
    ground = c.gait not in ('swim', 'air')
    if ground:
        out['worst_slip_cm_per_frame'], out['worst_drag_cm'] = round(slip, 3), round(drag, 2)
    meets = {int(f) for on in c.planted.values() for f in np.flatnonzero(np.diff(on.astype(int)))} | {m['frame'] for m in c.markers}
    names = s.order + [b + ' tip' for b in s.order]
    out['jolts'] = [j for j in motion_continuity.jolts(W, names) if all(abs(j[0] - f - 0.5) > 2 for f in meets)]
    out['still_frames'] = int(motion_continuity.freeze(W)[0])
    jaw = angles(np.swapaxes(G[:, s.at['head']], -1, -2) @ G[:, s.at['jaw']])[:, 0]
    out['jaw_deg'] = [round(float(jaw.min()), 2), round(float(jaw.max()), 2)]
    if s.skin is None:
        return out
    low, off, cross, stretched = np.zeros(n), -np.inf, {}, (0.0, 0)
    e, rest = s.skin.edges, s.skin.length
    hits = {m['frame'] for m in c.markers} | {int(jaw.argmax()), int(jaw.argmin()), c.frames}
    for f in range(n):
        P = s.skin.pose(G[f], H[f])
        low[f] = P[:, 2].min() + c.travel[f, 2]
        if f % 2 and f not in hits:
            continue
        for pair, (count, deep) in s.skin.crossings(P).items():
            old = cross.get(pair, [0, 0, 0.0, f])
            cross[pair] = [old[0] + 1, *((count, deep, f) if (deep, count) > (old[2], old[1]) else old[1:])]
        if f % 6 == 0:
            ratio = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / rest
            stretched = max(stretched, (float(((ratio > 1.25) | (ratio < 0.75)).mean()), f))
            if ground and not dead[f] and (c.planted['l'][f] or c.planted['r'][f]):
                foot = P[s.skin.sole]
                foot = foot[foot[:, 2] < foot[:, 2].min() + 0.02 * h]
                far = outside(foot[:, :2], s.middle(P)[:2])
                if far > off:
                    off, out['off_balance'] = far, [round(100 * far, 1), f]
    out['lowest_cm'] = [round(100 * float(low.min()), 2), int(low.argmin())]
    if c.water_line is not None:
        top = lambda *names_: min(float(s.skin.pose(G[f], H[f])[s.verts(*names_), 2].max()) for f in range(0, n, 4))
        out['head_above_water_m'], out['back_above_water_m'] = round(top('head') - c.water_line, 3), round(top('spine', 'chest') - c.water_line, 3)
    out['crossings'] = {k: dict(zip(('samples', 'pairs', 'depth_mm', 'frame'), v)) for k, v in cross.items()}
    out['edges_over_25pct'] = {'share': round(stretched[0], 4), 'frame': stretched[1]}
    tight = int(jaw.argmax())
    out['teeth_clearance_mm'] = s.skin.mouth(G[tight], H[tight])['clearance_mm']
    out['skin_stretch_max'] = s.skin.mouth(G[int(jaw.argmin())], H[int(jaw.argmin())])['skin_stretch_max']
    return out


def family(name, table):
    return next((k for k in sorted(table, key=len, reverse=True) if f'{name}_'.startswith(f'{k}_')), None)


def judge(c, m):
    """What of the clip fails, in words."""
    bad, s, ground = [], c.skeleton, c.gait not in ('swim', 'air')
    h, limp = s.height, 'simulated' in c.facts
    say = lambda wrong, text: bad.append(text) if wrong else None
    say(c.loop and m['closure'] > 1e-4, f"the loop does not close: {m['closure']} of the height")
    say(m['foot_miss_mm'] > 2, f"a foot misses its place by {m['foot_miss_mm']} mm")
    say(m['jaw_deg'][1] > s.shut + 0.05, f"the jaw closes {m['jaw_deg'][1]} degrees, the teeth meet after {s.shut}")
    say(m['jaw_deg'][0] < -tp.GAPE - 0.05, f"the jaw opens {-m['jaw_deg'][0]} degrees past its rest, the rig is checked to {tp.GAPE}")
    if ground:
        say(m['worst_slip_cm_per_frame'] > 0.15, f"a planted foot slips {m['worst_slip_cm_per_frame']} cm in one frame")
        say(m['worst_drag_cm'] > 2.5 * h, f"a foot is dragged {m['worst_drag_cm']} cm along the ground instead of stepping")
        say('lowest_cm' in m and m['lowest_cm'][0] < -1.4 * h, f"the mesh sinks {-m.get('lowest_cm', [0])[0]} cm into the ground at frame {m.get('lowest_cm', [0, 0])[1]}")
    say(m.get('seam_step_m', 0) > 0.04 * h, f"the body jumps {m.get('seam_step_m')} m where the simulation hands it back")
    for pair, x in m.get('crossings', {}).items():
        mouth = tuple(pair.split('>')) in body.Skin.MOUTH
        say(mouth or x['depth_mm'] > 1000 * h * (PINNED if limp else DEEP), f"{pair.replace('>', ' passes through ')}: {x['depth_mm']} mm at frame {x['frame']}")
    if 'edges_over_25pct' in m:
        say(m['edges_over_25pct']['share'] > (0.12 if limp else 0.05), f"skin stretch: {m['edges_over_25pct']}")
        say(m['skin_stretch_max'] > 4.0, f"the skin of the mouth is pulled to {m['skin_stretch_max']} times its length")
    for text in fall_quality.judge(c.facts['physics']['quality']) if limp else ():
        say(True, f'the fall does not read as a heavy body: {text}')
    if limp and c.name.startswith('death'):
        say(m['ends_up'][0] > LAID * h, f"it does not lie down: {m['ends_up'][1]} is {round(100 * m['ends_up'][0])} cm over the ground at the end")
    if family(c.name, STANDS) and 'off_balance' in m:
        say(m['off_balance'][0] > 1.0, f"the weight is {m['off_balance'][0]} cm outside the feet at frame {m['off_balance'][1]}")
    say(not limp and m['still_frames'] > 6 and not c.name.startswith('sleep'), f"{m['still_frames']} frames in which nothing moves")
    if c.loop:
        say(bool(m['jolts']), f"jolts away from the contacts: {m['jolts']}")
    secs, steps = m['seconds'], [k for k in c.markers if k['name'].startswith('footstep')]
    if c.gait in BANDS:
        cycle, duty = BANDS[c.gait]
        say(not cycle[0] <= secs <= cycle[1], f'cycle {secs} s outside {cycle}')
        if duty:
            for q, foot in m['feet'].items():
                say(not duty[0] <= foot['duty'] <= duty[1], f"foot {q} duty {foot['duty']} outside {duty}")
                say(foot['contacts'] != 1, f"foot {q} has {foot['contacts']} contacts in the cycle")
            say(len(steps) != 2, 'one footstep marker per foot is required')
    kind = family(c.name, TIMES)
    say(kind and not TIMES[kind][0] - 1e-6 <= secs <= TIMES[kind][1] + 1e-6, f'{secs} s outside {TIMES.get(kind)}')
    say(kind == 'death_start' and [k['frame'] for k in c.markers if k['name'] == 'ragdoll'] != [c.frames], 'death_start needs one ragdoll marker on its last frame')
    if kind == 'attack':
        hits = [round(k['frame'] / c.frames, 3) for k in c.markers if k['name'] == 'contact']
        say(len(hits) != 1 or not 0.35 <= hits[0] <= 0.60, f'contact marker {hits} outside 0.35 to 0.60')
    say(kind in ('jump_land', 'sleep_exit') and {k['name'] for k in steps} != {'footstep_l', 'footstep_r'}, 'a footstep marker per foot is required where the feet land')
    if c.water_line is not None and 'head_above_water_m' in m:
        say(m['head_above_water_m'] < 0.04 * h or m['back_above_water_m'] < 0, f"head {m['head_above_water_m']} m and back {m['back_above_water_m']} m over the water line")
    for end, gap in m.get('joins', {}).items():
        say(gap > 1e-3, f'the {end} pose misses {c.joins[end][0]} by {gap} of the height')
    for end, (over, joint) in m.get('join_speed', {}).items():       # where two clips meet nothing may show it
        say(over > 1.0, f'the {end} breaks the movement of {c.joins[end][0]}: {joint} changes its speed by {over} m/s too much')
    if 'passage' in c.facts:
        say(bool(m['jolts']), f"jolts away from the contacts: {m['jolts']}")
        say(m['still_frames'] > 2, f"{m['still_frames']} frames in which nothing moves")
    return bad


def quaternions(R):
    """(..., 4) w x y z of rotation matrices, safe at half a turn."""
    from scipy.spatial.transform import Rotation
    return Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat()[:, [3, 0, 1, 2]].reshape(*R.shape[:-2], 4)


def name_of(part_):
    return part_[1] if len(part_) > 1 and isinstance(part_[1], str) else part_[0].__name__


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part_):
    c = part_[0](_skeleton, *part_[1:])
    if c.posed is None and c.gait is None and not c.loop and 'cut' not in c.facts and 'simulated' not in c.facts:
        clear_legs(low_hip(c))
    if c.name != name_of(part_):
        raise ValueError(f'{name_of(part_)} is authored as {c.name}')
    G, H, miss = c.posed or evaluate(c)
    m = measure(c, G, H, miss)
    D, shift = _skeleton.keys(G, H)
    c.skeleton = None                                                # the caller has it; it is not sent back with every clip
    return c, G, H, quaternions(D), shift, m


def author(s, workers=None, only=None):
    """Builds, evaluates, measures and judges the set, the clips side by side in so many processes. Returns (records, arrays
    for the Blender side, {clip: (G, H)})."""
    records, arrays = [], {}
    todo = [p for p in parts() if not only or any(name_of(p).startswith(o) for o in only)]
    if not todo:
        raise ValueError(f'no clip starts with {only}')
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    posed = {c.name: (G, H) for c, G, H, *_ in made}
    if len(posed) != len(made):
        raise ValueError('duplicate clip names')
    loops = {c.name: c.loop for c, *_ in made}
    for c, G, H, turn, shift, m in made:
        c.skeleton = s
        for end, (other, f) in c.joins.items():
            if other in posed:
                gap, over, j = motion_continuity.join(H, end, posed[other][1], f, loops[other])
                m.setdefault('joins', {})[end] = round(gap / s.height, 6)
                m.setdefault('join_speed', {})[end] = [round(over, 3), s.order[j]]
        travel = np.round(100 * c.travel, 3)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': round(c.speed, 2), 'gait': c.gait,
                        'turn_rate_deg_s': c.turn_rate, 'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': (-travel[:, 1]).tolist() if np.any(travel[:, 1]) else None,
                        'rise_cm': travel[:, 2].tolist() if np.any(travel[:, 2]) else None, 'water_line_m': c.water_line,
                        'joins': {k: list(v) for k, v in c.joins.items()} or None, 'physics': c.facts.get('physics'),
                        'passage': c.facts.get('passage'),
                        'measured': m, 'failures': judge(c, m)})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__travel'] = turn, shift, c.travel
    return records, arrays, posed
