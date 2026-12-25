"""Animation set of a hooked serpent: a long hard body that walks on two rows of rib hooks, with two separate mandibles and a
tail spike (the rig of hooked_serpent_rig_stage.py). System python: numpy + scipy. No Blender; the Blender side is
chain_quadruped_anim_blender.py, the stage tool hexapod_anim_stage.py --body hooked_serpent.

Every clip is authored here from the measured skeleton; no outside clip is used. It is built like serpent_clips.py and shares
its curves, its falling body and its times. What is different here:
  bones    never stretch: the body is one line of stiff rings. A clip says how high every joint is lifted, where every ring
           points (yaw, roll) and how far the front stands up (rise: 1 is the raised pose of the rig stage, the cobra of the
           concept); the pitch follows from the heights.
  hooks    a hook is stiff and hangs from its ring, so a point that holds the ground is solved from the ring that carries it:
           the point stays exactly on its place seen from above and digs in or hovers a few millimetres. A gait lifts them in a
           wave that runs along both rows, the sides half a step apart (tread); in every other clip a hook keeps its place
           until the body takes it out of reach, and then makes a step of its own (keep).
  limits   no joint bends further sideways, no hook swings further along the body than the rig stage measured on the mesh
           (bend_limit_deg, hook_swing_limit_deg; Skeleton.respect).
  mandibles close sideways like a trap, each on its own two joints; the throat flap hangs and lags.
  ground   it comes out of the ground and goes back into it (spawn_emerge, burrow): only there the mesh passes the ground.
Creature toward -Y, its left +X, up +Z; yaw positive to its left, pitch positive head up, roll positive its left side down.
Locomotion is in place; travel_cm is the way the game moves the actor in a clip that travels."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.sparse import csr_matrix

try:
    from . import chain_quadruped_clips as q, motion_continuity, serpent_clips as sc
    from .hooked_serpent_rig_stage import BONE, FLARE, RISE, RISE_JOINTS, TUCK
    from .clip_pool import clip_pool
except ImportError:
    import chain_quadruped_clips as q
    import motion_continuity
    import serpent_clips as sc
    from hooked_serpent_rig_stage import BONE, FLARE, RISE, RISE_JOINTS, TUCK
    from clip_pool import clip_pool

FPS, TAU = sc.FPS, sc.TAU
turn, keys, flow, bump, skin, ring_down, soft, ramp = sc.turn, sc.keys, sc.flow, sc.bump, sc.skin, sc.ring_down, sc.soft, sc.ramp
SPACE, TURN_BLEND_S = sc.SPACE, 0.5                                      # a longer body needs longer to curl up for a turn on the spot
BLENDS = [(a, b, TURN_BLEND_S if any(n.startswith('turn_') for n in (a, b)) else how) for a, b, how in sc.BLENDS]
TIMES = {**sc.TIMES, 'burrow': sc.TIMES['spawn']}
AIR = 0.34                               # metres the hub is raised in the air, so that the lowest point is at the root
WATER = 0.33                             # metres of the water surface over the root: the roof and the head break it
WAVE = 1.70                              # metres of body in one wave of its bends
STEPS = 3                                # steps of every hook in one wave: the steps run along the body in waves of WAVE / STEPS
WALK, WALK_S = 0.45, 1.2                 # m/s, seconds of one wave
RUN_S, RUN_SWEEP = 1.1, 15.0             # the running body follows the track of its head: its speed is the wave's
DIG = 0.010                              # metres a hook point may be under the ground: it digs in
LIFT = 24.0                              # degrees a stepping hook opens outward, so that its point leaves the ground
UPRIGHT = 16.0                           # degrees a joint may bend up or down (the raised pose of the rig stage has up to 15)
PAD = 40                                 # samples a gait is authored beyond both ends, so that every step has its past and future


class Skeleton:
    """bones: {name: {'head', 'tail', 'parent', 'deform'}} in parent-first order, metres; mesh: (V, T, rows, cols, vals, groups)."""

    def __init__(self, bones, mesh=None):
        self.names = list(bones)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.parent = [self.index[b['parent']] if b['parent'] else -1 for b in bones.values()]
        self.head = np.array([b['head'] for b in bones.values()], float)
        self.tail = np.array([b['tail'] for b in bones.values()], float)
        rings = sorted(n for n in self.names if n.startswith('body_'))
        self.n = len(rings)
        self.ring = [self.index[n] for n in rings]
        self.hub = next(k for k, i in enumerate(self.ring) if self.names[self.parent[i]] == 'root')
        front, rear = self.ring[:self.hub], self.ring[self.hub:]
        self.g = np.array([self.tail[front[0]], *(self.head[i] for i in front), *(self.tail[i] for i in rear)])      # joints, neck to spike
        self.d = np.diff(self.g, axis=0)
        self.long = np.linalg.norm(self.d, axis=1)
        self.m = np.r_[0, np.cumsum(self.long)]                    # metres behind the neck, at the joints
        slope = np.degrees(np.arcsin(self.d[:, 2] / self.long))
        self.slope = np.r_[slope[0], slope, slope[-1]]             # degrees every ring rises toward the tail at rest; head and spike turn with theirs
        self.mc = (self.m[1:] + self.m[:-1]) / 2                   # and at the middle of the rings
        self.s = self.mc / self.m[-1]                              # share of the body, 0 neck to 1 spike, per ring
        self.sg = self.m / self.m[-1]
        self.seg = np.r_[-0.06, self.s, 1.05]                      # the same with the head and the spike
        self.centre = self.head[self.ring[self.hub]]
        self.h, self.t = self.index['head'], self.index['tail']
        self.jaw = {side: (self.index[f'mandible_01_{side}'], self.index[f'mandible_02_{side}']) for side in 'lr'}
        self.flap = (self.index['flap_01'], self.index['flap_02'])
        self.height = float(np.ptp(self.tail[:, 1]))               # the size measures are shares of: the length of the body
        self.nose = float(-self.tail[self.h][1])                   # metres in front of the root
        # hooks: bone, ring that carries it, side, root and point at rest
        hooks = [n for n in self.names if n.startswith('hook_')]
        self.hook = np.array([self.index[n] for n in hooks])
        self.of = np.array([self.ring.index(self.parent[i]) for i in self.hook])
        self.side = np.array([1.0 if n.endswith('_l') else -1.0 for n in hooks])
        self.r = self.tail[self.hook] - self.head[self.hook]
        self.reach = np.linalg.norm(self.r, axis=1)
        self.yz = np.hypot(self.r[:, 1], self.r[:, 2])
        self.behind = self.m[self.hub] + (self.head[self.hook][:, 1] - self.centre[1])      # metres behind the neck
        self.dice = np.random.default_rng(7).uniform(0, 1, (3, len(hooks)))                 # no two hooks step alike
        self.bend, self.swing = np.full(self.n + 1, 10.0), np.full(len(hooks), 20.0)
        # the raised pose of the rig stage: how far every ring points up, degrees at rise 1
        size = lambda k: self.long[k]
        around = [(size(k) + size(k + 1)) / 2 for k in range(self.hub - 1, -1, -1)] + [(1.4 * BONE + size(0)) / 2]
        up = lambda part: {i: RISE * around[i] / sum(around[j] for j in part) for i in part}
        climb, level = up(range(RISE_JOINTS)), up(range(len(around) - RISE_JOINTS, len(around)))
        turns = np.cumsum([climb.get(i, 0) - level.get(i, 0) for i in range(len(around))])
        self.cobra = np.zeros(self.n)
        self.cobra[:self.hub] = turns[:-1][::-1]
        self.flare = np.zeros(self.n)
        self.flare[:self.hub] = [FLARE * np.clip((i - RISE_JOINTS + 2) / 3, 0, 1) for i in range(self.hub)][::-1]
        self.stance = np.zeros(self.n + 1)
        self.mesh = None
        self.radius = np.full(self.n, 0.18)
        if mesh is not None:
            V, T, rows, cols, vals, groups = mesh
            cols = np.array([self.index[g] for g in groups])[cols]
            W = csr_matrix((vals, (rows, cols)), shape=(len(V), len(self.names)))
            V = np.asarray(V, float)
            owner = np.asarray(W.argmax(1)).ravel()
            self.mesh = {'V': V, 'T': np.asarray(T), 'W': W, 'owner': owner}
            self.is_hook = np.isin(owner, self.hook)
            belly = np.array([V[owner == i, 2].min() for i in self.ring])
            self.radius = np.array([c[2] - b for c, b in zip((self.g[1:] + self.g[:-1]) / 2, belly)])
            own = {i: k + 1 for k, i in enumerate(self.ring)}
            own.update({self.t: self.n + 1, **{i: k + 1 for i, k in zip(self.hook, self.of)}})
            self.part = np.array([own.get(i, 0) for i in owner])   # 0 the head and what it carries, 1..n the rings, n + 1 the spike
            # every part by the vertices that can be its lowest one, however it is turned
            a = np.pi * (1 + 5 ** 0.5) * np.arange(160)
            z = 1 - (2 * np.arange(160) + 1) / 160
            ways = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1)
            keep = set()
            for b in np.unique(owner):
                v = np.flatnonzero(owner == b)
                keep.update(v[(V[v] @ ways.T).argmax(0)].tolist())
            self.hull = np.array(sorted(keep))
            # the stance: every ring as low as its hooks need to reach the ground, the belly just over it
            tip = self.tail[self.hook][:, 2]
            low = np.interp(self.m, np.sort(self.behind), gaussian_filter1d(tip[np.argsort(self.behind)], 3))
            longest = np.array([tip[np.abs(self.behind - m) < 0.09].min(initial=9.0) for m in self.m]) + 0.007     # no hook deep in the ground
            low = np.minimum(low, longest)
            clear = np.interp(self.m, self.mc, belly) - 0.010
            self.stance = -np.minimum(gaussian_filter1d(low, 1.0), clear)
        self.weight = self.radius ** 2 * self.long
        self.weight = self.weight / self.weight.sum()

    def respect(self, measured):
        """The limits of the rig report (measurement): degrees a joint bends sideways, degrees a hook swings along the body."""
        name = lambda k: self.names[self.ring[k]]
        bend = measured['bend_limit_deg']
        self.bend = np.array([bend['head']] + [bend[name(k if k < self.hub else k + 1)] for k in range(self.n - 1)] + [bend['tail']], float)
        self.swing = np.array([measured['hook_swing_limit_deg'][self.names[i]] for i in self.hook], float)
        return self


@dataclass
class Clip:
    name: str
    frames: int
    loop: bool
    skeleton: Skeleton
    speed: float = 0.0                           # cm/s
    turn_rate: float = 0.0                       # deg/s, positive to its left
    gait: str = None
    direction: str = None
    markers: list = field(default_factory=list)
    joins: dict = field(default_factory=dict)    # 'start'/'end' -> (clip, sample)
    facts: dict = field(default_factory=dict)
    on_ground: bool = True
    pad: int = 0                                 # samples authored beyond both ends, cut off by finish()
    steps: object = 'keep'                       # how the hooks find the ground: 'keep', {'phase': ...} (tread) or None (in the air)

    def __post_init__(self):
        s, n = self.skeleton, self.frames + 1 + 2 * self.pad
        self.sec = (np.arange(n) - self.pad) / FPS
        self.t = self.sec / (self.frames / FPS)
        self.yaw, self.roll = np.zeros((n, s.n + 2)), np.zeros((n, s.n + 2))      # 0 the head, 1..n the rings, n + 1 the spike
        self.lift, self.rise = np.zeros((n, s.n + 1)), np.zeros(n)
        self.hub, self.nod, self.wag = np.zeros((n, 3)), np.zeros(n), np.zeros(n)  # hub offset, metres; pitch of head and spike
        self.spread, self.jaw, self.pinch = np.zeros((n, 2)), np.zeros(n), np.zeros(n)      # mandibles: out (left, right), up, second joint in
        self.flap = np.zeros(n)
        self.fan, self.sweep = np.zeros((n, len(s.hook))), np.zeros((n, len(s.hook)))       # a hook in the air: out, forward
        self.travel = np.zeros(n)                                                 # cm, forward
        self.lam = np.ones((n, s.n))                                              # serpent_clips.Body reads it; these bones never stretch
        self.plant, self.hold, self.step = np.zeros((n, len(s.hook), 2)), np.zeros((n, len(s.hook))), np.zeros((n, len(s.hook)))

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame))})


CHANNELS = ('yaw', 'roll', 'lift', 'rise', 'hub', 'nod', 'wag', 'spread', 'jaw', 'pinch', 'flap', 'fan', 'sweep')


def like(c, t=None):
    """A scratch clip over the same samples."""
    d = Clip('_', c.frames, c.loop, c.skeleton, pad=c.pad)
    if t is not None:
        d.t = np.broadcast_to(np.asarray(t, float), c.t.shape).copy()
    return d


# ---- from the channels to the bones --------------------------------------------------------------------------------

def standing(s, rise):
    """(samples, joints) metres the front is lifted at `rise` (1: the raised pose)."""
    up = np.sin(np.radians(np.clip(np.asarray(rise)[:, None] * s.cobra, -75, 75))) * s.long
    out = np.zeros((len(up), s.n + 1))
    out[:, :-1] = np.cumsum(up[:, ::-1], axis=1)[:, ::-1]
    return out


def heights(c):
    return c.lift + standing(c.skeleton, c.rise)


def pitches(c):
    """(samples, rings + 2) pitch in degrees that puts every joint at its height."""
    s = c.skeleton
    climb = np.diff(s.g[:, 2] + heights(c), axis=1) / s.long
    ring = -np.degrees(np.arcsin(np.clip(climb, -0.98, 0.98)) - np.arcsin(s.d[:, 2] / s.long))
    return np.concatenate([(c.nod + 0.3 * ring[:, 0])[:, None], ring, (c.wag + 0.6 * ring[:, -1])[:, None]], 1)


def body(c):
    """(R, P): the turns of head, rings and spike (samples, rings + 2, 3, 3) and the joints between them (samples, rings + 1, 3)."""
    s = c.skeleton
    p = pitches(c)
    zero = np.zeros_like(p)
    R = turn(zero, zero, c.yaw) @ turn(s.slope - p, zero, zero) @ turn(zero, c.roll, zero) @ turn(-s.slope, 0, 0)      # it rolls about its own axis
    step = np.einsum('fkij,kj->fki', R[:, 1:-1], s.d)
    h = s.hub
    share = (s.centre[1] - s.g[h, 1]) / s.d[h, 1]
    up = heights(c)
    mid = s.centre + c.hub
    mid[:, 2] += up[:, h] * (1 - share) + up[:, h + 1] * share
    P = np.zeros((len(R), s.n + 1, 3))
    P[:, h] = mid - np.einsum('fij,j->fi', R[:, h + 1], s.centre - s.g[h])
    for k in range(h - 1, -1, -1):
        P[:, k] = P[:, k + 1] - step[:, k]
    for k in range(h, s.n):
        P[:, k + 1] = P[:, k] + step[:, k]
    return R, P


def roots(s, R, P):
    """(samples, hooks, 3) where the hooks hang."""
    k = s.of
    at = np.where((k >= s.hub)[None, :, None], P[:, k], P[:, k + 1])
    base = np.where((k >= s.hub)[:, None], s.g[k], s.g[k + 1])
    return at + np.einsum('fmij,mj->fmi', R[:, k + 1], s.head[s.hook] - base)


def angles(s, way):
    """(sweep, fan) in degrees that bring a hook at rest to the direction `way` (samples, hooks, 3), given in the frame of its ring."""
    way = way / np.linalg.norm(way, axis=-1, keepdims=True) * s.reach[:, None]
    r = s.r
    a = -np.arccos(np.clip(way[..., 1] / s.yz, -0.999, 0.999)) - np.arctan2(r[:, 2], r[:, 1])
    down = r[:, 1] * np.sin(a) + r[:, 2] * np.cos(a)
    side = np.arctan2(way[..., 0], -way[..., 2]) - np.arctan2(r[:, 0], -down)
    return -np.degrees(a), s.side * np.degrees((side + np.pi) % TAU - np.pi)


def hang(s, R, sweep, fan):
    """(samples, hooks, 3, 3) world turns of the hooks."""
    return R[:, s.of + 1] @ turn(-sweep, -fan * s.side, np.zeros_like(fan))


def aimed(s, R, at, plant):
    """What a hook needs to have its point over `plant` (samples, hooks, 2): sweep, fan, and the height its point then has."""
    flat = plant - at[..., :2]
    far = np.linalg.norm(flat, axis=-1, keepdims=True)
    flat = flat * np.minimum(1, 0.9 * s.reach[:, None] / np.maximum(far, 1e-9))
    down = -np.sqrt(s.reach ** 2 - (flat ** 2).sum(-1))
    way = np.einsum('fmji,fmj->fmi', R[:, s.of + 1], np.concatenate([flat, down[..., None]], -1))
    sweep, fan = angles(s, way)
    return sweep, fan, at[..., 2] + down


def hooks(c, R, P):
    """(samples, hooks, 3, 3) the hooks: on their places, on the way to the next one, or in the air; stopped by the ground."""
    s = c.skeleton
    at = roots(s, R, P)
    sweep, fan = c.sweep.copy(), c.fan + np.clip(c.rise, 0, 1.2)[:, None] * s.flare[s.of]
    fan = np.clip(fan, -TUCK, FLARE)
    if c.hold.any():
        a, b, _ = aimed(s, R, at, c.plant)
        sweep, fan = sweep + (a - sweep) * c.hold, fan + (b - fan) * c.hold + LIFT * c.step
    sweep = np.clip(sweep, -s.swing, s.swing)
    fan = np.clip(fan, -TUCK, FLARE)
    if c.on_ground:                                                       # a stiff hook under the ground gives way to the side
        point = lambda extra: at[..., 2] + np.einsum('fmij,mj->fmi', hang(s, R, sweep, np.clip(fan + extra, -TUCK, FLARE)), s.r)[..., 2]
        low = point(0.0)
        if (low < -DIG).any():
            best, done = np.zeros_like(low), low >= -DIG
            last = {1: low, -1: low}
            for k in range(1, 13):
                for sign in (1, -1):
                    now = point(sign * 6.0 * k)
                    hit = ~done & (now >= -DIG)
                    share = (-DIG - last[sign]) / np.maximum(now - last[sign], 1e-9)
                    best = np.where(hit, sign * 6.0 * (k - 1 + np.clip(share, 0, 1)), best)
                    done |= hit
                    last[sign] = now
            free = ~done
            best = np.where(free, np.where(last[1] > last[-1], 72.0, -72.0), best)
            fan = np.clip(fan + best, -TUCK, FLARE)
    return hang(s, R, sweep, fan), sweep, fan


def arm(c, side, k, head, extra, f=slice(None)):
    """World turns of the two bones of a mandible, `extra` degrees further up."""
    sign, out = 1 if side == 'l' else -1, c.spread[f, k]
    first = head[f] @ turn(-c.jaw[f] - extra, np.zeros_like(out), sign * out)
    return first, first @ turn(0.35 * np.maximum(out, 0), np.zeros_like(out), -sign * c.pinch[f])


def pushed_up(c, side, k, head, at):
    """(samples,) degrees the ground pushes a mandible up when the head comes down on it."""
    s = c.skeleton
    a, b = s.jaw[side]
    V, own = s.mesh['V'], s.mesh['owner']
    first, second = (V[s.hull[own[s.hull] == i]] for i in (a, b))
    hinge, elbow = s.head[a] - s.head[s.h], s.head[b] - s.head[a]

    def low(extra, f):
        A, B = arm(c, side, k, head, extra, f)
        z = at[f, 2] + np.einsum('fj,j->f', head[f][:, 2], hinge)
        one = (np.einsum('fj,vj->fv', A[:, 2], first - s.head[a])).min(1)
        two = np.einsum('fj,j->f', A[:, 2], elbow) + np.einsum('fj,vj->fv', B[:, 2], second - s.head[b]).min(1)
        return z + np.minimum(one, two)
    out, top = np.zeros(len(head)), -0.006
    f = np.flatnonzero(low(np.zeros(len(head)), slice(None)) < top)
    if len(f):
        steps = np.arange(0, 49, 6.0)
        z = np.stack([low(np.full(len(f), v), f) for v in steps], 1)
        z = np.maximum.accumulate(z, axis=1)
        for row, i in zip(z, f):
            j = int(np.argmax(row >= top)) if row[-1] >= top else len(steps) - 1
            out[i] = steps[j - 1] + 6.0 * np.clip((top - row[j - 1]) / max(row[j] - row[j - 1], 1e-9), 0, 1)
    return out


def hanging_flap(c):
    """(samples,) degrees: the flap of the throat keeps its own way down when the head turns, and comes late."""
    pitch = pitches(c)[:, 0]
    if len(pitch) < 4:
        return c.flap - 0.45 * pitch
    late = np.gradient(np.r_[pitch[-3:-1], pitch, pitch[1:3]])[2:-2] if c.loop and not c.pad else np.gradient(pitch, edge_order=2)
    return np.clip(c.flap - 0.45 * pitch - 0.07 * FPS * late, -20, 20)


def evaluate(c):
    """(D, G, H): turns carried by the parent and in the world (samples, bones, 3, 3), joints (samples, bones, 3)."""
    s = c.skeleton
    R, P = body(c)
    n, b = len(R), len(s.names)
    G, H = np.broadcast_to(np.eye(3), (n, b, 3, 3)).copy(), np.broadcast_to(s.head, (n, b, 3)).copy()
    for k, i in enumerate(s.ring):
        G[:, i] = R[:, k + 1]
        H[:, i] = P[:, k + 1] if k < s.hub else P[:, k]
    G[:, s.h], H[:, s.h] = R[:, 0], P[:, 0]
    G[:, s.t], H[:, s.t] = R[:, -1], P[:, -1]
    G[:, s.hook], c.swung, c.fanned = hooks(c, R, P)
    H[:, s.hook] = roots(s, R, P)
    zero = np.zeros(n)
    c.pushed = np.zeros((n, 2))
    for k, side in enumerate('lr'):
        a, b_ = s.jaw[side]
        if c.on_ground and s.mesh is not None:
            c.pushed[:, k] = pushed_up(c, side, k, G[:, s.h], H[:, s.h])
        G[:, a], G[:, b_] = arm(c, side, k, G[:, s.h], c.pushed[:, k])
    fall = hanging_flap(c)
    G[:, s.flap[0]] = G[:, s.h] @ turn(-0.45 * fall, zero, zero)
    G[:, s.flap[1]] = G[:, s.flap[0]] @ turn(-0.55 * fall, zero, zero)
    done = {*s.ring, s.h, s.t, *s.hook}
    turned = {*s.jaw['l'], *s.jaw['r'], *s.flap}
    for i, p in enumerate(s.parent):
        if p < 0 or i in done:
            continue
        if i not in turned:
            G[:, i] = G[:, p]
        H[:, i] = H[:, p] + np.einsum('fij,j->fi', G[:, p], s.head[i] - s.head[p])
    D = G.copy()
    for i, p in enumerate(s.parent):
        if p >= 0:
            D[:, i] = np.swapaxes(G[:, p], -1, -2) @ G[:, i]
    return D, G, H


def points(s, G, H):
    """(samples, hooks, 3) the points of the hooks."""
    return H[:, s.hook] + np.einsum('fmij,mj->fmi', G[:, s.hook], s.r)


def bellies(c, G=None, H=None):
    """((samples, rings + 2) lowest vertex of every part without its hooks, the same of the hooks)."""
    s = c.skeleton
    if G is None:
        _, G, H = evaluate(c)
    low = np.full((2, len(G), s.n + 2), 9.0)
    part, kind = s.part[s.hull], s.is_hook[s.hull].astype(int)
    for f in range(len(G)):
        z = skin(s, G, H, f, s.hull)[:, 2]
        np.minimum.at(low[:, f], (kind, part), z)
    return low


# ---- shaping -----------------------------------------------------------------------------------------------------------

def within(c):
    """No joint bends further sideways than the mesh allows: over three quarters of its limit a bend gives way softly."""
    s = c.skeleton
    limit = 0.98 * s.bend
    rel = np.diff(c.yaw, axis=1)
    u = np.abs(rel) / limit
    rel = np.sign(rel) * limit * np.where(u < 0.75, u, 0.75 + 0.25 * np.tanh((u - 0.75) / 0.25))
    yaw = np.concatenate([np.zeros((len(rel), 1)), np.cumsum(rel, axis=1)], 1)
    c.yaw = yaw - yaw[:, s.hub + 1:s.hub + 2] + c.yaw[:, s.hub + 1:s.hub + 2]


def eased(c):
    """The same up and down: a joint that would bend over three quarters of UPRIGHT + 2 gives way softly, the hub keeps its height."""
    s, top = c.skeleton, UPRIGHT + 2
    base = np.degrees(np.arcsin(s.d[:, 2] / s.long))
    slope = np.degrees(np.arcsin(np.clip(np.diff(s.g[:, 2] + heights(c), axis=1) / s.long, -0.98, 0.98))) - base
    rel = np.diff(slope, axis=1)
    u = np.abs(rel) / top
    if u.max() <= 0.75:
        return
    rel = np.sign(rel) * top * np.where(u < 0.75, u, 0.75 + 0.25 * np.tanh((u - 0.75) / 0.25))
    new = np.concatenate([np.zeros((len(rel), 1)), np.cumsum(rel, axis=1)], 1)
    new += slope[:, s.hub:s.hub + 1] - new[:, s.hub:s.hub + 1] + base
    z = np.concatenate([np.zeros((len(rel), 1)), np.cumsum(np.sin(np.radians(new)) * s.long, axis=1)], 1)
    old = s.g[:, 2] + heights(c)
    c.lift += z - z[:, s.hub:s.hub + 1] + old[:, s.hub:s.hub + 1] - old


def settle(c, sink=0.004, rounds=4):
    """Raise the joints wherever the skin of a tilted or rolled ring would go through the ground, or a hook that cannot give way."""
    wrap = 'wrap' if c.loop and not c.pad else 'nearest'
    for _ in range(rounds):
        low = bellies(c)
        need = np.maximum(np.maximum(-sink - low[0], -DIG - 0.001 - low[1]), 0)
        if need.max() < 0.001:
            break
        up = np.zeros_like(c.lift)
        up[:, 0] = np.maximum(need[:, 0], need[:, 1])
        up[:, 1:-1] = np.maximum(need[:, 1:-2], need[:, 2:-1])
        up[:, -1] = np.maximum(need[:, -2], need[:, -1])
        up = gaussian_filter1d(maximum_filter1d(up, 3, axis=1), 1.0, axis=1)        # a joint raised alone would stand its ring on end
        own = up.copy()
        k = slice(None, -1) if wrap == 'wrap' else slice(None)
        up[k] = gaussian_filter1d(maximum_filter1d(up[k], 5, axis=0, mode=wrap), 1.2, axis=0, mode=wrap)
        if wrap == 'wrap':
            up[-1] = up[0]
        n = np.arange(len(up))
        for end, far in (('start', n), ('end', n[::-1])):          # an end that meets another clip is not raised for its neighbours
            if end in c.joins and not c.pad:
                keep_ = soft(far / 4)[:, None]
                up = up * keep_ + own * (1 - keep_)
        if c.facts.get('impact') == 'start':                       # its first pose belongs to the clip before it
            up[0] = 0
        c.lift += up


def balance(c):
    """Put the middle of the weight back over its rest place, once for the whole clip."""
    s = c.skeleton
    _, P = body(c)
    mid = ((P[:, 1:] + P[:, :-1]) / 2 * s.weight[:, None]).sum(1)
    rest = ((s.g[1:] + s.g[:-1]) / 2 * s.weight[:, None]).sum(0)
    off = (mid - rest)[:-1 if c.loop else None].mean(0)
    c.hub[:, :2] -= off[:2]


def mix(c, a, b, w):
    """Fill c with a (w = 0) to b (w = 1). w: (samples,), or (samples, rings) to let the change run along the body."""
    s = c.skeleton
    w = np.asarray(w, float)
    ring = w if w.ndim == 2 else np.repeat(w[:, None], s.n, 1)
    seg = np.concatenate([ring[:, :1], ring, ring[:, -1:]], 1)
    joint = np.concatenate([ring[:, :1], (ring[:, 1:] + ring[:, :-1]) / 2, ring[:, -1:]], 1)
    first = ring[:, 0]
    per = {'yaw': seg, 'roll': seg, 'lift': joint, 'rise': first, 'hub': ring[:, s.hub, None], 'nod': first, 'wag': ring[:, -1],
           'spread': first[:, None], 'jaw': first, 'pinch': first, 'flap': first, 'fan': ring[:, s.of], 'sweep': ring[:, s.of]}
    for name in CHANNELS:
        x, y = getattr(a, name), getattr(b, name)
        setattr(c, name, x + (y - x) * per[name])
    return c


def over(c, w=1.0):
    """Take what is authored in c as an addition over the idle that goes on under it."""
    base = mix(like(c), resting(c, c.sec / 3.0), resting(c, (c.sec - c.sec[-1]) / 3.0), soft(c.t))      # it leaves and meets frame 0
    for name in CHANNELS:
        setattr(c, name, getattr(base, name) + w * getattr(c, name))
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


def bake_rise(c):
    """The raised front as plain heights: what falls has no pose of its own any more. The neck keeps its hooks open."""
    s = c.skeleton
    c.fan += np.clip(c.rise, 0, 1.2)[:, None] * s.flare[s.of]
    c.lift += standing(s, c.rise)
    c.rise = np.zeros_like(c.rise)


def curve(t, late, *pts):
    """flow() through the points, every part of the body `late` behind the one before it: (samples, parts)."""
    return np.stack([np.interp(t - x, t, flow(t, *pts)) for x in late], 1)


# ---- the hooks and the ground ---------------------------------------------------------------------------------------------

def paths(c):
    """(x, y, heading) of the actor in the world, per sample: metres, radians."""
    v, w = c.speed / 100, np.radians(c.turn_rate)
    a = w * c.sec
    x, y = (v / w * (1 - np.cos(a)), -v / w * np.sin(a)) if w else (0 * a, -v * c.sec)
    return x, y - c.travel / 100, a


def spun(xy, a):
    a = np.asarray(a)[(...,) + (None,) * (xy.ndim - 1 - np.ndim(a))]
    return np.stack([np.cos(a) * xy[..., 0] - np.sin(a) * xy[..., 1], np.sin(a) * xy[..., 0] + np.cos(a) * xy[..., 1]], -1)


def hanging_points(s, R, at):
    """(samples, hooks, 2) the ground under a hook that hangs as it does at rest."""
    return at[..., :2] + np.einsum('fmij,mj->fmi', R[:, s.of + 1], s.r)[..., :2]


def tread(c):
    """A gait: every hook steps when the wave reaches it. steps: {'phase': steps made by the wave, per sample; 'first', 'last':
    True where the clip leaves or meets the idle, whose hooks stand on their own places; 'duty': most of a step on the ground}.
    A hook holds the ground no longer than its swing allows at the speed it has there. Returns {hook: [(from, to, place)]} in
    samples and world metres."""
    s, st = c.skeleton, c.steps
    R, P = body(c)
    at = roots(s, R, P)
    x, y, a = paths(c)
    ground = spun(hanging_points(s, R, at), a) + np.stack([x, y], -1)[:, None]
    n = len(c.sec)
    k = np.arange(n)
    fine = np.arange((n - 1) * 12 + 1) / 12
    phase = np.interp(fine, k, st['phase'])
    pace = np.gradient(st['phase'])
    begin, end = c.pad, n - 1 - c.pad
    out = {}
    for i in range(len(s.hook)):
        speed = np.maximum(np.linalg.norm(np.gradient(ground[:, i], axis=0), axis=1), 1e-6)              # metres per sample
        way = np.gradient(ground[:, i], axis=0) / speed[:, None]
        lengthwise = np.abs((way * spun(np.broadcast_to([0.0, 1.0], (n, 2)), a + np.radians(c.yaw[:, s.of[i] + 1]))).sum(1))
        room = 2 * s.yz[i] * (lengthwise * np.sin(np.radians(0.90 * s.swing[i])) + (1 - lengthwise) * np.sin(np.radians(15.0)))
        duty = np.interp(fine, k, np.minimum(st.get('duty', 0.62), room * np.maximum(pace, 1e-4) / speed))
        own = phase - STEPS * (s.behind[i] - s.m[s.hub]) / WAVE + (0.5 if s.side[i] < 0 else 0.0)
        rows = []
        for j in range(int(np.floor(own[0])), int(np.floor(own[-1])) + 1):
            on = np.flatnonzero((own >= j) & (own < j + 1))
            if not len(on):
                continue
            off = on[own[on] - j >= duty[on]]
            last = off[0] if len(off) else on[-1] + 1
            if last <= on[0] or duty[on[0]] < 0.05:
                continue
            a_, b_ = fine[on[0]], fine[min(last, len(fine) - 1)]
            rows.append([a_, b_, np.array([np.interp((a_ + b_) / 2, k, ground[:, i, d]) for d in (0, 1)])])
        if st.get('first'):
            home = s.idle_place[i] + [x[begin], y[begin]]
            later = [r for r in rows if r[1] > begin + 1.5]
            if s.idle_holds[i]:
                rows = [[0.0, later[0][1] if later else float(n), home]] + later[1:]
            else:
                rows = [r for r in rows if r[0] > begin]
        if st.get('last'):
            home = spun(s.idle_place[i][None], a[end:end + 1])[0] + [x[end], y[end]]
            rows = [r for r in rows if r[0] <= end - 1]
            if s.idle_holds[i] and rows:
                rows[-1] = [rows[-1][0], float(n), home]
        out[i] = rows
    return out


def keep(c):
    """Every other clip: a hook stands where it stood in the idle until the body takes the place out of its reach; then it steps to
    where it hangs, and at the end it is back on its place. Same return as tread()."""
    s = c.skeleton
    R, P = body(c)
    at = roots(s, R, P)
    x, y, a = paths(c)
    n = len(c.sec)
    here = np.stack([x, y], -1)[:, None]
    under = hanging_points(s, R, at)
    world = under + here
    up = R[:, s.of + 1, 2, 2] > 0.80
    moving = np.abs(np.gradient(world, axis=0)).max(-1)

    def fits(i, place, tight):
        sweep, fan, z = (v[:, 0] for v in aimed(_one(s, i), R, at[:, i:i + 1], (np.asarray(place) - here)[:, :1]))
        return up[:, i] & (np.abs(sweep) < tight * s.swing[i]) & (fan < 34) & (fan > -22) & (np.abs(z - 0.001) < 0.016)
    out = {}
    for i in range(len(s.hook)):
        tight = 0.72 + 0.24 * s.dice[0, i]
        rows, f = [], 0
        reaches = np.abs(at[:, i, 2] + np.einsum('fij,j->fi', R[:, s.of[i] + 1], s.r[i])[:, 2]) < 0.013
        free = up[:, i] & reaches & (moving[:, i] < 0.045)
        ends = 'end' in c.joins and c.joins['end'][0] == 'idle'
        if 'start' in c.joins and c.joins['start'][0] == 'idle' and s.idle_holds[i]:
            place = s.idle_place[i] + here[0, 0]
            bad = np.flatnonzero(~fits(i, place, 0.98))
            f = int(bad[0]) if len(bad) else n
            rows.append([0, f, place])
        while f < n:
            wait = f + 5 + int(2 * s.dice[1, i]) if rows else f
            ok = np.flatnonzero(free[wait:]) if wait < n else []
            if not len(ok):
                break
            f = wait + int(ok[0])
            aim = min(f + 4, n - 1)
            place = world[aim, i] if free[aim] else world[f, i]
            good = fits(i, place, tight)
            bad = np.flatnonzero(~good[f + 1:])
            stop = f + 1 + int(bad[0]) if len(bad) else n
            rows.append([f, stop, place])
            f = max(stop, f + 1)
        if ends and s.idle_holds[i]:                                          # the last step is the one home
            place = s.idle_place[i] + here[-1, 0]
            good = fits(i, place, 0.98)
            bad = np.flatnonzero(~good)
            back = int(bad[-1]) + 1 if len(bad) else 0
            if not (rows and rows[-1][1] >= n and np.linalg.norm(rows[-1][2] - place) < 1e-3):
                swing = 5
                land = int(np.clip(back + swing + s.dice[2, i] * 0.6 * max(n - 2 - back - swing, 0), min(back, n - 2), n - 2))
                rows = [r for r in rows if r[0] < land - swing]
                if rows:
                    rows[-1][1] = min(rows[-1][1], max(land - swing, rows[-1][0] + 1))
                rows.append([land, n, place])
        out[i] = rows
    return out


class _one:
    """One hook of a skeleton, for aimed()."""

    def __init__(self, s, i):
        self.of, self.reach, self.r, self.yz, self.side = s.of[i:i + 1], s.reach[i:i + 1], s.r[i:i + 1], s.yz[i:i + 1], s.side[i:i + 1]


def trimmed(c, rows):
    """The same places, each held no longer than the hook can: inside its swing, its point in the ground and not over it."""
    s = c.skeleton
    R, P = body(c)
    at = roots(s, R, P)
    x, y, a = paths(c)
    n, k = len(c.sec), np.arange(len(c.sec))
    out = {}
    for i, stands in rows.items():
        out[i], one = [], _one(s, i)
        for f0, f1, place in stands:
            on = (k >= f0 - 1) & (k <= f1 + 1)
            j = k[on]
            plant = spun((place - np.stack([x, y], -1)[on])[:, None], -a[on])
            sweep, fan, z = (v[:, 0] for v in aimed(one, R[on], at[on][:, i:i + 1], plant))
            good = (np.abs(sweep) < 0.985 * s.swing[i]) & (fan < FLARE - 1) & (fan > 1 - TUCK) & (z > -DIG) & (z < 0.017)
            good[0] &= f0 <= j[0]
            inside = np.flatnonzero(good & (j >= f0) & (j < f1))
            if not len(inside):
                continue
            mid = inside[np.argmin(np.abs(j[inside] - (f0 + min(f1, n)) / 2))]
            lo = hi = mid
            while lo > 0 and good[lo - 1]:
                lo -= 1
            while hi < len(j) - 1 and good[hi + 1]:
                hi += 1
            end = f1 if hi == len(j) - 1 else min(f1, j[hi] + 0.5)
            out[i].append([max(f0, j[lo] - 0.5) if lo else f0, end, place])
    return out


def step_out(c, rows):
    """Write the places of tread() or keep() into the clip: where every point is wanted (in the frame of the actor), how far the hook
    is held to it, how far it is lifted on the way to the next one."""
    x, y, a = paths(c)
    n = len(c.sec)
    k = np.arange(n, dtype=float)
    for i, stands in rows.items():
        spot, hold, lift = np.zeros((n, 2)), np.zeros(n), np.zeros(n)
        for j, (f0, f1, place) in enumerate(stands):
            on = (k >= f0) & (k < f1) if f1 < n else k >= f0
            spot[on], hold[on] = place, 1.0
            if j + 1 < len(stands):
                g0, _, there = stands[j + 1]
                between = (k >= f1) & (k < g0)
                u = (k[between] - f1) / max(g0 - f1, 1e-9)
                spot[between] = place + (there - place) * soft(u)[:, None]
                lift[between] = np.sin(np.pi * u) ** 0.6
                long = g0 - f1
                hold[between] = 1.0 if long <= 12 else np.maximum(1 - soft((k[between] - f1) / 5), 1 - soft((g0 - k[between]) / 5))
            else:
                after = k >= f1
                spot[after] = place
                hold[after] = 1 - soft((k[after] - f1) / 5)
                lift[after] = 0.6 * np.sin(np.pi * np.clip((k[after] - f1) / 8, 0, 1))
        if stands and stands[0][0] > 0:
            f0 = stands[0][0]
            before = k < f0
            spot[before] = stands[0][2]
            hold[before] = 1 - soft((f0 - k[before]) / 5)
            lift[before] = 0.6 * np.sin(np.pi * np.clip((f0 - k[before]) / 8, 0, 1))
        c.plant[:, i] = spun((spot - np.stack([x, y], -1))[:, None], -a)[:, 0]
        c.hold[:, i], c.step[:, i] = hold, lift


def finish(c):
    """Limits, ground, steps; then the samples beyond both ends are cut off."""
    if 'simulated_from' not in c.facts:
        within(c)
    eased(c)
    if c.on_ground:
        settle(c)
    if c.steps is not None:
        rows = stand(c) if c.steps == 'stand' else keep(c) if c.steps == 'keep' else tread(c)
        for _ in range(3):
            step_out(c, trimmed(c, rows))
            if c.on_ground:
                settle(c, rounds=2)
        step_out(c, trimmed(c, rows))
    if c.pad:
        cut = slice(c.pad, c.pad + c.frames + 1)
        c.travel = c.travel - c.travel[c.pad]
        for name in (*CHANNELS, 'travel', 'lam', 'plant', 'hold', 'step', 'sec', 't'):
            setattr(c, name, getattr(c, name)[cut])
        c.pad = 0
    return c


# ---- the living body ---------------------------------------------------------------------------------------------------

def breathe(c, cycles, gain=1.0):
    """The ribs open and close: a slow wave through the hooks that hang free, the body rises a little with it."""
    s = c.skeleton
    a = TAU * cycles * c.t[:, None]
    c.lift += 0.0022 * gain * (1 + np.sin(a - TAU * 0.6 * s.sg))
    c.fan += 3.0 * gain * np.sin(a - TAU * 0.6 * s.s[s.of])
    c.sweep += 3.0 * gain * np.sin(a - TAU * 0.6 * s.s[s.of] - 1.2)


def at_ease(c):
    """The idle body: a loose S on its hooks, the front a little up, the head level, the spike off the ground, everything alive."""
    s = c.skeleton
    seg, w = s.seg, TAU * c.t[:, None]
    c.yaw += 11 * np.sin(TAU * (0.95 * seg + 0.10)) + 1.1 * np.sin(w - 4.0 * seg) * (0.6 + 0.6 * seg)
    c.yaw[:, 0] = 0.40 * c.yaw[:, 1] + 3.5 * np.sin(w[:, 0] + 0.8)
    c.lift += s.stance + 0.10 * np.clip((s.sg - 0.80) / 0.20, 0, 1) ** 2 * (1 + 0.10 * np.sin(w + 2.0))
    c.rise += 0.36 + 0.022 * np.sin(w[:, 0] + 0.4)
    c.nod += -5 + 1.8 * np.sin(w[:, 0] - 0.5)
    c.wag += -5 + 3 * np.sin(w[:, 0] + 1.6)
    c.roll += 1.4 * np.sin(w - 3 * seg)
    at = c.t % 1.0
    c.spread += np.stack([3 + 1.5 * np.sin(2 * w[:, 0]) + 4.0 * bump(at, 0.24, 0.33) - 2 * bump(at, 0.33, 0.42), 3 + 1.5 * np.sin(2 * w[:, 0] - 0.7) + 4.5 * bump(at, 0.61, 0.70) - 2 * bump(at, 0.70, 0.78)], 1)
    c.jaw += -2 + 2.0 * np.sin(2 * w[:, 0] - 0.4)
    c.pinch += 4 + 2.5 * np.sin(2 * w[:, 0] + 0.6)
    c.flap += 3 * np.sin(2 * w[:, 0] - 1.0)
    breathe(c, 2)
    return c


def resting(c, t=0.0):
    """The idle body through the clip; t: idle time in loops at the samples (the idle goes on under the action)."""
    d = at_ease(like(c, t))
    d.hub += c.skeleton.idle_hub
    return d


def prepare(s):
    """What every clip shares: where the idle stands (one constant offset) and on which places its hooks do."""
    c = Clip('_', 90, True, s)
    at_ease(c)
    balance(c)
    s.idle_hub = c.hub[0].copy()
    within(c)
    before = c.lift.copy()
    settle(c)
    s.stance = s.stance + (c.lift - before).max(0) + 0.001                    # so high that the idle itself needs no correction
    R, P = body(c)
    at = roots(s, R, P)
    s.idle_place = hanging_points(s, R, at)[:-1].mean(0)
    sweep, fan, z = aimed(s, R, at, np.broadcast_to(s.idle_place, at.shape[:2] + (2,)))
    s.idle_holds = (np.abs(z) < 0.016).all(0) & (np.abs(sweep) < s.swing).all(0) & (s.of > 3)
    return s


def idle(s):
    c = resting(Clip('idle', 90, True, s), np.arange(91) / 90)
    c.name, c.steps, c.joins = 'idle', 'stand', {}
    return c


def stand(c):
    """The idle itself: every hook that reaches the ground stays on its place."""
    s, n = c.skeleton, len(c.sec)
    return {i: [[0, n, s.idle_place[i]]] if s.idle_holds[i] else [] for i in range(len(s.hook))}


# ---- gaits ---------------------------------------------------------------------------------------------------------------

def bent(c, bend):
    """The body along the arc of a turn, bend: degrees per metre, positive to its left. The root is on the arc, the body behind it."""
    s = c.skeleton
    back = s.mc - s.m[s.hub] + s.centre[1]                                      # metres behind the root
    ends = np.r_[back[0] - 0.25, back, back[-1] + 0.18]
    ends = np.where(ends > 1.2, 1.2 + 0.75 * (ends - 1.2), ends)                # the tail cuts the corner a little
    c.yaw -= bend * ends
    k, b = np.radians(bend), s.centre[1]
    c.hub[:, 0] += (1 - np.cos(k * b)) / k
    c.hub[:, 1] += np.sin(k * b) / k - b


def waving(c, phase, sweep, calm):
    """A wave of bends from head to tail, drawn so that the rings swing across a straight way."""
    s = c.skeleton
    back = np.r_[s.mc[0] - 0.25, s.mc, s.mc[-1] + 0.18] - s.m[s.hub]
    c.yaw += sweep * calm * np.sin(TAU * (phase[:, None] - back / WAVE))
    c.hub[:, 0] += -np.radians(sweep) * WAVE / TAU * np.cos(TAU * phase)
    return back


def carry(c, high):
    """The neck and the head are held up by the first rings alone, so that the hooks behind them walk."""
    c.lift += np.outer(high, soft(1 - c.skeleton.sg / 0.26))


def rolling(c, phase, back, amount, mid):
    """The side whose hooks are in the air is a little higher."""
    c.roll += -amount * np.cos(TAU * (STEPS * (phase[:, None] - back / WAVE) - mid))


def walking(c, phase, rate=0.0, way=1):
    """The walk: the steps run down both rows, the body swings lightly over them, the head is carried."""
    s = c.skeleton
    p = np.asarray(phase, float)
    back = waving(c, p, 5.0, np.r_[0.30, np.interp(s.s, [0, 0.25, 1], [0.6, 1, 0.9]), 1.0])
    rolling(c, p, back, 2.4, 0.81)
    c.lift += s.stance + 0.006 + 0.003 * np.sin(TAU * 2 * STEPS * (p[:, None] - (s.m - s.m[s.hub]) / WAVE)) + 0.055 * np.clip((s.sg - 0.84) / 0.16, 0, 1) ** 2
    c.rise += 0.02
    carry(c, 0.085 + 0.010 * np.sin(TAU * 2 * p + 0.5))
    c.nod += -6 + 1.8 * np.sin(TAU * 2 * p)
    c.wag += -4 + 3 * np.sin(TAU * p + 1)
    c.spread += (2.5 + 1.5 * np.sin(TAU * p))[:, None] + np.outer(1.5 * np.sin(TAU * 2 * p + 0.6), [1, -1])
    c.jaw += -1 + 1.5 * np.sin(TAU * 2 * p + 0.3)
    c.pinch += 6 + 2 * np.sin(TAU * p + 2)
    c.flap += 4 * np.sin(TAU * 2 * p - 0.9)
    own = STEPS * (p[:, None] - (s.behind - s.m[s.hub]) / WAVE) + np.where(s.side < 0, 0.5, 0.0)
    c.sweep += way * -13 * np.cos(TAU * (own - 0.31))                           # hooks over the ground row on in step
    c.fan += 5 + 6 * np.sin(TAU * (own - 0.31))
    if rate:
        bent(c, rate / (WALK * way))
        c.yaw[:, 0] += 0.20 * rate
    return STEPS * p


def running(c, phase, rate=0.0):
    """The run: a fast wave; the whole body follows the track of its head, and the hooks tear it on in short grips."""
    s = c.skeleton
    p = np.asarray(phase, float)
    back = waving(c, p, RUN_SWEEP, np.r_[0.25, np.interp(s.s, [0, 0.25, 0.65, 1], [0.6, 1, 0.8, 0.65]), 0.8])
    c.roll += -5 * np.cos(TAU * (p[:, None] - back / WAVE)) * np.r_[0.3, np.ones(s.n), 1]
    rolling(c, p, back, 2.0, 0.6)
    c.lift += s.stance + 0.012 + 0.006 * np.sin(TAU * 2 * (p[:, None] - (s.m - s.m[s.hub]) / WAVE)) + 0.075 * np.clip((s.sg - 0.80) / 0.20, 0, 1) ** 2
    c.rise += 0.02
    carry(c, 0.070 + 0.014 * np.sin(TAU * 2 * p + 0.3))
    c.nod += -5 + 2.4 * np.sin(TAU * 2 * p - 0.4)
    c.wag += -4 + 5 * np.sin(TAU * p + 1)
    c.spread += (8 + 2.5 * np.sin(TAU * 2 * p))[:, None]
    c.jaw += -5 + 2 * np.sin(TAU * 2 * p + 0.5)
    c.pinch += -2 + 2 * np.sin(TAU * p)
    c.flap += -5 + 5 * np.sin(TAU * 2 * p - 1.0)
    own = STEPS * (p[:, None] - (s.behind - s.m[s.hub]) / WAVE) + np.where(s.side < 0, 0.5, 0.0)
    c.sweep += -17 * np.cos(TAU * (own - 0.12))
    c.fan += 8 + 8 * np.sin(TAU * (own - 0.12))
    if rate:
        bent(c, rate / RUN)
        c.roll -= 0.10 * rate * np.clip(1.1 - s.seg, 0, 1)
        c.yaw[:, 0] += 0.10 * rate
    return STEPS * p


RUN = WAVE * float(np.cos(np.radians(RUN_SWEEP) * np.sin(np.linspace(0, TAU, 400))).mean()) / RUN_S      # m/s
GAITS = {'walk': (walking, WALK_S, WALK), 'run': (running, RUN_S, RUN)}


def gait(s, kind, name=None, rate=0.0, way=1):
    move, long, v = GAITS[kind]
    c = Clip(name or kind, int(round(long * FPS)), True, s, speed=way * v * 100, turn_rate=rate, gait=kind, pad=PAD,
             direction='backward' if way < 0 else 'forward' if not rate else 'left' if rate > 0 else 'right')
    phase = move(c, c.t, rate, way) if kind == 'walk' else move(c, c.t, rate)
    c.steps = {'phase': phase}
    return c


def spin(s, side, rate=36.0):
    """turn in place: the body lies curled toward the turn, the hooks step it round, the spike follows off the ground."""
    sign = 1 if side == 'left' else -1
    c = Clip(f'turn_{side}', 36, True, s, turn_rate=sign * rate, gait='turn', direction=side, pad=PAD)
    p = c.t
    back = waving(c, p, 2.5, np.r_[0.4, np.ones(s.n), 1.2])
    rolling(c, p, back, 2.4, 0.81)
    c.yaw += sign * np.r_[16, np.interp(s.s, [0, 0.38, 1], [36, 0, -52]), -57]
    c.lift += s.stance + 0.006 + 0.09 * soft((s.sg - 0.62) / 0.38)
    c.rise += 0.26 + 0.03 * np.sin(TAU * 2 * p)
    c.nod += -5 + 2 * np.sin(TAU * 2 * p + 0.5)
    c.wag += -4 + 2 * np.sin(TAU * p + 2)
    c.spread += (4 + 2 * np.sin(TAU * p))[:, None]
    c.pinch += 4 + 2 * np.sin(TAU * p + 1)
    c.flap += 4 * np.sin(TAU * 2 * p - 1)
    own = STEPS * (p[:, None] - (s.behind - s.m[s.hub]) / WAVE) + np.where(s.side < 0, 0.5, 0.0)
    c.sweep += 9 * np.sin(TAU * own)
    c.fan += 8 + 9 * np.cos(TAU * own)
    balance(c)
    c.steps = {'phase': STEPS * p, 'duty': 0.55}
    c.facts['blend_s'] = TURN_BLEND_S
    return c


def passage(s, name, a, b, frames, quarter=0, spread=0.40):
    """A change between two of idle, walk and run. Both motions go on through it, the new one enters at the head and takes the
    body ring by ring; the phase and the speed at both ends are those of the loops it joins, and the hooks step on in one wave.
    quarter: a gait is left on any quarter of its cycle (0 to 3, one clip each: name, name_2 to name_4)."""
    c = Clip(f'{name}_{quarter + 1}' if quarter else name, frames, False, s, pad=PAD)
    T = frames / FPS
    sides, moves, ends, rates, entries = [], [], [], [], []
    for kind, other, start in ((a, b, True), (b, a, False)):
        d = like(c)
        if kind == 'idle':
            ends.append(('idle', 0))
            d = resting(c, c.sec / 3.0 if start else (c.sec - T) / 3.0)
            moves.append(np.zeros(len(c.sec)))
            rates.append(None)
            entries.append(None)
        else:
            move, cycle, v = GAITS[kind]
            slow = 0.35 if other == 'idle' else 1.0                         # a gait dies out or wakes up slowly
            turns = lambda sec: ramp(np.clip(sec, 0, T), T, *((1 / cycle, slow / cycle) if start else (slow / cycle, 1 / cycle)))
            whole = int(round(cycle * FPS))
            entry = round(whole * quarter / 4) if start else 0
            phase = turns(c.sec) + np.minimum(c.sec, 0) * (1 if start else slow) / cycle + np.maximum(c.sec - T, 0) * (slow if start else 1) / cycle
            phase = phase + entry / whole if start else phase - turns(np.array([T]))[0]
            move(d, phase)
            ends.append((kind, entry))
            moves.append(np.gradient(phase, 1 / FPS) * cycle * v)
            rates.append(STEPS * np.gradient(phase, 1 / FPS))
            entries.append(STEPS * entry / whole)
        sides.append(d)
    w = soft((c.t[:, None] - spread * s.s) / (1 - spread))
    mix(c, sides[0], sides[1], w)
    whole = (w * s.weight).sum(1)
    v = moves[0] * (1 - whole) + moves[1] * whole
    c.travel = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2)] / FPS * 100
    i, j = c.pad, c.pad + frames
    # the hooks: one wave through the whole change, that has the phase of the loop at every end where there is one
    even = [STEPS / GAITS[k if k != 'idle' else o][1] for k, o in ((a, b), (b, a))]
    rate = even[0] + (even[1] - even[0]) * soft(np.clip(c.sec / T, 0, 1))
    phase = np.r_[0, np.cumsum((rate[1:] + rate[:-1]) / 2)] / FPS
    phase -= phase[i]
    if entries[0] is not None:
        phase += entries[0]
        if entries[1] is not None:                                          # it has to arrive on a whole step
            off = np.round(phase[j]) - phase[j]
            phase += off * soft(np.clip(c.sec / T, 0, 1))
    else:
        phase -= phase[j]
    c.steps = {'phase': phase, 'first': a == 'idle', 'last': b == 'idle'}
    c.facts['speed_ends'] = [round(float(v[i]) * 100, 2), round(float(v[j]) * 100, 2)]
    c.facts['passage'] = {'from_cm_s': c.facts['speed_ends'][0], 'to_cm_s': c.facts['speed_ends'][1],      # ue_animbp.py: the movement follows it
                          'acceleration_cm_s2': round(abs(float(v[j] - v[i])) * 100 / T, 1), 'settled_frame': frames}
    c.joins = {'start': ends[0], 'end': ends[1]}
    return c


# ---- idle breaks ------------------------------------------------------------------------------------------------------------

def idle_sniff(s):
    """The head goes down to the ground and follows a trail from one side to the other, the mandibles feeling before it."""
    c = Clip('idle_sniff', 111, False, s)
    down = flow(c.t, (0, 0), (0.18, 1.0), (0.72, 0.95), (0.90, 0), (1, 0))
    c.rise -= 0.27 * down
    trail = curve(c.t, 0.0075 * np.arange(s.n + 2), (0, 0), (0.18, 0.55), (0.40, 1), (0.66, -1), (0.80, -0.5), (0.93, 0), (1, 0))
    c.yaw += 44 * trail * np.clip(1 - np.maximum(s.seg, 0) / 0.42, 0, 1)
    tick = np.sin(TAU * 4.6 * c.sec) * keys(c.t, (0.20, 0), (0.28, 1), (0.42, 0.3), (0.56, 1), (0.72, 0))
    c.nod += -5 * down + 1.8 * tick + 8 * bump(c.t, 0.70, 0.90)
    c.spread += np.stack([4 * down + 4 * tick, 4 * down - 4 * tick], 1)
    c.pinch += 6 * down
    c.flap += 4 * tick
    return over(c)


def stretch(s):
    """It draws itself into a tight S, then lies out long: the neck low and far forward, the mandibles wide, the hooks of the
    whole body opening one after the other, a tremble at the end of it."""
    c = Clip('stretch', 141, False, s)
    curl = flow(c.t, (0, 0), (0.24, 1.0), (0.36, 0.95), (0.56, -0.65), (0.78, -0.55), (0.93, 0), (1, 0))
    c.yaw += np.outer(curl, 12 * np.sin(TAU * (1.05 * s.seg + 0.12)))
    c.rise += 0.34 * np.maximum(curl, 0) - 0.42 * np.maximum(-curl, 0)
    long = np.maximum(-curl, 0) / 0.65
    shiver = np.sin(TAU * 9 * c.sec) * keys(c.t, (0.56, 0), (0.64, 1), (0.74, 0.8), (0.80, 0))
    c.nod += 16 * long + 1.0 * shiver
    c.spread += (17 * long + 1.2 * shiver)[:, None] - 5 * np.maximum(curl, 0)[:, None]
    c.jaw += -11 * long
    c.pinch += 12 * np.maximum(curl, 0) - 8 * long
    open_ = curve(c.t, 0.10 * s.s[s.of], (0, 0), (0.44, 0), (0.60, 1), (0.72, 1), (0.88, 0), (1, 0))
    c.fan += 30 * open_ * (s.s[s.of] < 0.3)
    c.lift += 0.10 * np.outer(long, np.clip((s.sg - 0.72) / 0.28, 0, 1) ** 2)
    c.wag += -12 * long + 2 * shiver
    c.roll += np.outer(shiver, 0.8 * np.sin(8 * s.seg))
    c.hub[:, 1] -= 0.05 * long - 0.03 * np.maximum(curl, 0)
    return over(c)


def idle_look(s):
    """Something moved: the front stands up into the cobra, the head goes round to one side, stops, and to the other."""
    c = Clip('idle_look', 114, False, s)
    up = flow(c.t, (0, 0), (0.20, 0.62), (0.28, 0.58), (0.72, 0.62), (0.92, 0), (1, 0))
    c.rise += up
    look = curve(c.t, 0.010 * np.arange(s.n + 2), (0, 0), (0.12, 0), (0.30, 1), (0.42, 0.92), (0.58, -0.95), (0.70, -0.85), (0.88, 0), (1, 0))
    c.yaw += 46 * look * np.clip(1 - np.maximum(s.seg, 0) / 0.42, 0, 1)
    c.roll[:, :6] += 6 * look[:, :6] * np.linspace(1, 0.2, 6)
    c.nod += -2 * up - 5 * bump(c.t, 0.28, 0.46) + 5 * bump(c.t, 0.50, 0.70)
    c.spread += np.stack([7 * bump(c.t, 0.26, 0.46) + 3 * up, 7 * bump(c.t, 0.54, 0.74) + 3 * up], 1)
    c.pinch -= 5 * up
    c.sweep += 6 * up[:, None] * np.sin(TAU * (1.2 * c.sec[:, None] - 1.1 * s.s[s.of]))
    return over(c)


def idle_roar(s):
    """The threat of the concept: the front stands right up, the hooks of the neck open like a hood, the mandibles spread in two
    pulls and the whole front trembles."""
    c = Clip('idle_roar', 96, False, s)
    up = flow(c.t, (0, 0), (0.16, 0.50), (0.24, 0.44), (0.38, 0.70), (0.70, 0.66), (0.92, 0), (1, 0))
    c.rise += up
    wide = flow(c.t, (0, 0), (0.10, -0.15), (0.24, 0.45), (0.30, 0.35), (0.42, 1.05), (0.70, 0.95), (0.80, -0.15), (0.92, 0), (1, 0))
    shake = np.sin(TAU * 10 * c.sec) * keys(c.t, (0.38, 0), (0.44, 1), (0.66, 0.8), (0.74, 0))
    c.spread += (17 * wide + 1.2 * shake)[:, None]
    c.jaw += -13 * wide + 0.8 * shake
    c.pinch += -10 * wide
    c.nod += 15 * wide - 4 * up + 0.9 * shake
    c.yaw[:, :5] += (1.4 * shake)[:, None] * np.array([1, 0.7, 0.45, 0.25, 0.1])
    beat = np.sin(TAU * (3.0 * c.sec[:, None] - 1.6 * s.s[s.of])) * keys(c.t, (0.2, 0), (0.42, 1), (0.68, 1), (0.85, 0))[:, None]
    c.sweep += 11 * beat
    c.flap += -10 * wide + 3 * shake
    c.wag += -12 * up
    c.lift += 0.06 * np.outer(up, np.clip((s.sg - 0.75) / 0.25, 0, 1) ** 2)
    c.mark('roar', 0.42 * c.frames)
    return over(c)


# ---- sleep ----------------------------------------------------------------------------------------------------------------------

def asleep(c, phase):
    """It lies curled on its belly, the hooks folded along the flanks, the mandibles shut; a slow breath goes through it."""
    s = c.skeleton
    w = TAU * np.asarray(phase)[:, None]
    c.yaw += np.r_[88, np.interp(s.s, [0, 0.44, 1], [80, 0, -74]), -80] + 0.7 * np.sin(w - 2.0 * s.seg)
    c.lift += -s.ground + 0.0045 * (1 + np.sin(w - 1.4 * s.sg)) * np.sin(np.pi * np.clip(s.sg * 0.8 + 0.1, 0, 1))
    c.nod += -2 + 0.8 * np.sin(w[:, 0] + 0.5)
    c.wag += -3
    c.jaw += 7 + 0.6 * np.sin(w[:, 0])
    c.pinch += 14
    c.spread += -3
    c.fan += 27 + 2.0 * np.sin(w - 1.4 * s.s[s.of])
    c.sweep += -11 + 1.5 * np.sin(w - 1.4 * s.s[s.of] + 1)
    if not hasattr(s, 'sleep_hub'):
        s.sleep_hub = np.zeros(3)
        full = Clip('_', 120, True, s)
        asleep(full, full.t)
        balance(full)
        s.sleep_hub = full.hub[0].copy()
    c.hub += s.sleep_hub
    return c


def sleep_loop(s):
    c = Clip('sleep_loop', 120, True, s)
    c.steps = None
    return asleep(c, c.t)


def sleep_enter(s):
    """It looks round once, winds itself up from the tail, sinks on its belly, and the head comes down last."""
    c = Clip('sleep_enter', 126, False, s)
    lead = np.linspace(0.14, 0.0, s.n)                                       # the tail comes in first
    mix(c, resting(c, c.sec / 3.0), asleep(like(c), (c.sec - c.sec[-1]) / 4.0), soft((c.t[:, None] - 0.08 - lead) / 0.66))
    sink = soft((c.t - 0.60) / 0.30)                                          # on its hooks until it lies as it wants
    down = -s.ground - s.stance
    c.lift += np.outer(soft((c.t - 0.08) / 0.66) - sink, -down)
    look = flow(c.t, (0, 0), (0.10, 1), (0.22, -0.8), (0.36, 0), (1, 0))
    c.yaw += 24 * np.outer(look, np.clip(1 - np.maximum(s.seg, 0) / 0.4, 0, 1))
    c.rise += 0.22 * bump(c.t, 0.04, 0.80)
    c.spread += (12 * bump(c.t, 0.66, 0.84))[:, None]
    c.jaw += -9 * bump(c.t, 0.66, 0.84)
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return c


def sleep_exit(s):
    """The head comes up, it yawns, stands up on its hooks and lets go of the coil."""
    c = Clip('sleep_exit', 108, False, s)
    lead = np.linspace(0.0, 0.16, s.n)
    mix(c, asleep(like(c), c.sec / 4.0), resting(c, (c.sec - c.sec[-1]) / 3.0), soft((c.t[:, None] - 0.20 - lead) / 0.62))
    down = -s.ground - s.stance
    c.lift += np.outer(soft((c.t - 0.12) / 0.20) - soft((c.t - 0.20) / 0.74), -down)
    c.rise += 0.42 * flow(c.t, (0, 0), (0.22, 0.9), (0.40, 1), (0.66, 0.4), (0.92, 0), (1, 0))
    yawn = flow(c.t, (0, 0), (0.12, 0), (0.30, 1), (0.42, 0.9), (0.54, 0), (1, 0))
    c.spread += (16 * yawn)[:, None]
    c.jaw += -12 * yawn
    c.nod += 11 * yawn
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return c


# ---- in the water ---------------------------------------------------------------------------------------------------------------

def swim(s, name, frames, speed=0.0, rate=0.0):
    """speed 0: it treads water, the rear hanging, a slow wave from head to tail. Else the wave drives it, the hooks laid back
    and rowing in waves of their own."""
    c = Clip(name, frames, True, s, speed=speed, turn_rate=rate, gait='swim', direction=None if not speed else 'forward' if not rate else 'left' if rate > 0 else 'right')
    c.on_ground, c.steps = False, None
    go = float(speed > 0)
    p = c.t
    back = waving(c, p, 7 + 8 * go, np.r_[0.25, np.interp(s.s, [0, 0.3, 1], [0.5, 0.9, 1.25]), 1.6])
    c.roll += (4 + 3 * go) * np.sin(TAU * (p[:, None] - back / WAVE) + 1.3)
    c.lift += 0.012 * np.sin(TAU * (p[:, None] - 0.8 * s.sg)) - (1 - go) * 0.17 * soft((s.sg - 0.30) / 0.75)
    c.rise += 0.16 + 0.12 * (1 - go) + 0.02 * np.sin(TAU * p + 0.4)
    if rate:
        bent(c, rate / (speed / 100))
        c.roll -= 0.22 * rate * np.clip(1.1 - s.seg, 0, 1)                    # it leans into the turn
    c.nod += -3 + 2.5 * np.sin(TAU * p + 0.6)
    c.spread += (3 + 2.5 * np.sin(TAU * p + 1))[:, None]
    c.pinch += 6
    c.flap += 5 * np.sin(TAU * p - 0.8)
    row = TAU * (2 * p[:, None] - 1.6 * s.s[s.of]) + np.where(s.side < 0, np.pi, 0)
    c.sweep += -7 + (10 + 4 * go) * np.sin(row)
    c.fan += 14 + 9 * np.cos(row)
    if not rate:
        balance(c)
    c.facts['water_line_m'] = WATER
    return c


# ---- attacks --------------------------------------------------------------------------------------------------------------------

def tighten(c, amount, sweep=11.0):
    """Fold the body into a tighter S, as a snake does before it strikes."""
    c.yaw += np.outer(amount, sweep * np.sin(TAU * (1.05 * c.skeleton.seg + 0.10)))


def trap(c, open_, shut):
    """The mandibles: spread wide and low (open_), or snapped together under the upper teeth (shut). The shut pose is the bite of the rig stage."""
    c.spread += (17 * open_ - 11 * shut)[:, None]
    c.jaw += -13 * open_ + 24 * shut
    c.pinch += -11 * open_ + 18 * shut
    c.flap += -10 * open_ + 12 * shut


def attack_bite(s):
    """From the cobra: it stands up, the trap open, comes down on what is in front of it and shakes it."""
    c = Clip('attack_bite', 42, False, s)
    hit = 0.45
    tighten(c, flow(c.t, (0, 0), (0.28, 0.8), (0.34, 0.8), (hit, -0.4), (0.60, -0.3), (0.88, 0), (1, 0)))
    c.rise += flow(c.t, (0, 0), (0.26, 0.66), (0.33, 0.70), (hit, -0.10), (0.52, -0.20), (0.66, -0.10), (0.90, 0), (1, 0))
    c.nod += flow(c.t, (0, 0), (0.30, 15), (hit - 0.03, 2), (hit + 0.05, -13), (0.62, -5), (0.88, 0), (1, 0))
    trap(c, flow(c.t, (0, 0), (0.20, 0.55), (0.34, 1.05), (hit - 0.03, 1.0), (hit + 0.04, 0), (1, 0)), flow(c.t, (0, 0), (hit - 0.03, 0), (hit + 0.04, 1), (0.68, 0.9), (0.86, 0), (1, 0)))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.30, 0.040), (hit, -0.055), (0.62, -0.045), (0.90, 0), (1, 0))
    worry = np.sin(TAU * 5.5 * (c.sec - hit * c.sec[-1])) * keys(c.t, (hit, 0), (hit + 0.06, 1), (0.68, 0.4), (0.80, 0))
    c.yaw[:, :7] += np.outer(worry, [12, 9.5, 7, 4.8, 3, 1.6, 0.6])
    c.roll[:, :6] += np.outer(np.roll(worry, 1), [8, 6, 4, 2.6, 1.4, 0.5])
    c.sweep += 9 * np.outer(flow(c.t, (0, 0), (0.30, -1), (hit, 1), (0.70, 0.5), (1, 0)), s.s[s.of] < 0.4)
    c.mark('contact', hit * c.frames)
    return over(c)


def attack_leap(s):
    """The lunge: it gathers itself, the hooks throw the whole body forward low over the ground, and the trap shuts in the air."""
    c = Clip('attack_leap', 54, False, s)
    off, hit, down = 0.31, 0.46, 0.60
    load = flow(c.t, (0, 0), (0.22, 1), (0.28, 1), (off + 0.07, -0.7), (hit, -0.8), (down + 0.05, 0.3), (0.80, 0), (1, 0))
    tighten(c, load, 13)
    c.rise += flow(c.t, (0, 0), (0.22, 0.50), (0.28, 0.52), (off + 0.06, 0.12), (hit, -0.10), (down, -0.12), (0.76, 0.12), (0.92, 0), (1, 0))
    u = np.clip((c.t[:, None] - off - 0.07 * s.sg) / (down - off - 0.02), 0, 1)
    c.lift += 0.26 * 4 * u * (1 - u) * (1 - 0.25 * s.sg)
    c.nod += flow(c.t, (0, 0), (0.24, 11), (off + 0.04, 9), (hit, -8), (down, -4), (down + 0.09, 7), (0.88, 0), (1, 0))
    trap(c, flow(c.t, (0, 0), (0.22, 0.5), (0.36, 1.1), (hit - 0.03, 1.05), (hit + 0.03, 0), (1, 0)), flow(c.t, (0, 0), (hit - 0.03, 0), (hit + 0.03, 1), (0.74, 0.8), (0.90, 0), (1, 0)))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.24, 0.05), (off, 0.03), (off + 0.08, 0), (1, 0))
    c.sweep += np.outer(flow(c.t, (0, 0), (0.24, 10), (off + 0.03, -24), (hit, -18), (down, 16), (0.74, 0), (1, 0)), np.ones(len(s.hook)))
    c.fan += np.outer(flow(c.t, (0, 0), (off, 0), (hit, 16), (down, 10), (0.76, 0), (1, 0)), np.ones(len(s.hook)))
    c.roll += np.outer(flow(c.t, (0, 0), (off, 0), (hit, 1), (down + 0.05, 0), (1, 0)), 7 * np.linspace(1, -0.4, s.n + 2))
    c.wag += flow(c.t, (0, 0), (0.24, -10), (hit, 12), (down + 0.06, -8), (0.85, 0), (1, 0))
    c.travel = 170 * flow(c.t, (0, 0), (off - 0.03, 0.0), (off + 0.05, 0.14), (down, 0.90), (down + 0.13, 1.0), (1, 1.0))
    c.mark('leap', off * c.frames)
    c.mark('contact', hit * c.frames)
    c.mark('land', down * c.frames)
    return over(c)


def attack_latch(s):
    """It bites, holds on, and the front half throws itself from side to side with the hooks of the neck closed round what it
    holds; then it lets go and drops back."""
    c = Clip('attack_latch', 78, False, s)
    hit, let = 0.36, 0.76
    tighten(c, flow(c.t, (0, 0), (0.22, 0.8), (0.28, 0.8), (hit, -0.3), (0.46, 0), (1, 0)))
    hold = flow(c.t, (0, 0), (hit - 0.05, 0), (hit + 0.04, 1), (let - 0.02, 1), (let + 0.12, 0), (1, 0))
    c.rise += flow(c.t, (0, 0), (0.24, 0.62), (hit - 0.05, 0.55), (hit + 0.02, 0.10), (0.46, 0.26), (0.60, 0.34), (let, 0.40), (0.92, 0), (1, 0))
    trap(c, flow(c.t, (0, 0), (0.18, 0.5), (0.28, 1.05), (hit - 0.03, 1), (hit + 0.03, 0), (let - 0.02, 0), (let + 0.05, 0.7), (0.92, 0), (1, 0)),
         flow(c.t, (0, 0), (hit - 0.03, 0), (hit + 0.03, 1), (let - 0.02, 1), (let + 0.05, 0), (1, 0)))
    clock = c.sec - hit * c.sec[-1]
    whip = np.sin(TAU * (1.75 * clock[:, None] - 0.55 * np.maximum(s.seg, 0)))
    c.yaw += hold[:, None] * whip * np.r_[34, np.interp(s.s, [0, 0.45, 1], [30, 3, 5]), 6]
    c.roll += hold[:, None] * np.sin(TAU * (1.75 * clock[:, None] - 0.5 * s.seg) + 1.2) * np.r_[17, np.interp(s.s, [0, 0.45, 1], [15, 3, 0]), 0]
    c.rise += 0.10 * hold * np.sin(TAU * 3.5 * clock)
    c.nod += flow(c.t, (0, 0), (0.24, 14), (hit, -7), (0.5, -2), (let, 5), (0.86, -4), (1, 0))
    c.fan -= np.outer(hold, 42 * (s.s[s.of] < 0.20) + 20 * ((s.s[s.of] >= 0.20) & (s.s[s.of] < 0.30)))      # they close on it
    c.sweep += 9 * hold[:, None] * np.sin(TAU * (3.5 * clock[:, None] - 0.8 * s.s[s.of]))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.24, 0.035), (hit, -0.05), (let, -0.03), (0.92, 0), (1, 0))
    c.mark('contact', hit * c.frames)
    c.mark('release', let * c.frames)
    return over(c)


def attack_tail(s):
    """The bone spike: it turns on its middle, the rear comes round off the ground in one long lash and drives the spike in from
    the side; it is drawn back over the ground."""
    c = Clip('attack_tail', 60, False, s)
    hit = 0.46
    late = 0.06 * np.maximum(s.seg - 0.3, 0)
    lash = curve(c.t, late, (0, 0), (0.24, -0.55), (0.29, -0.55), (0.43, 1.0), (0.54, 0.86), (0.90, 0), (1, 0))
    c.yaw += lash * np.r_[-34, np.interp(s.s, [0, 0.44, 1], [-28, 34, 118]), 126]
    rise_ = curve(c.t, late[1:-1].tolist() + [late[-1]], (0, 0), (0.22, 0.8), (0.36, 1.0), (hit, 0.75), (0.62, 0.15), (0.80, 0), (1, 0))
    c.lift += 0.30 * rise_ * soft((s.sg - 0.50) / 0.50)
    c.wag += flow(c.t, (0, 0), (0.26, -14), (hit - 0.05, -10), (hit + 0.02, 16), (0.66, 6), (0.9, 0), (1, 0))
    c.rise += flow(c.t, (0, 0), (0.24, 0.24), (hit, 0.05), (0.70, 0.10), (0.92, 0), (1, 0))
    c.spread += (12 * flow(c.t, (0, 0), (0.24, 0.6), (hit, 1), (0.70, 0.3), (0.9, 0), (1, 0)))[:, None]
    c.jaw += -8 * flow(c.t, (0, 0), (0.24, 0.6), (hit, 1), (0.70, 0.3), (0.9, 0), (1, 0))
    c.nod += 6 * flow(c.t, (0, 0), (0.24, 1), (hit, 0.6), (0.85, 0), (1, 0))
    c.fan += 12 * bump(c.t, 0.10, 0.80)[:, None] * (s.s[s.of] > 0.5)
    c.mark('contact', hit * c.frames)
    return over(c)


def attack_spit(s):
    """The furnace: it stands up, the hooks of the neck beat toward the throat one after the other, the head goes back, and it
    throws the ember of its throat forward through the open trap."""
    c = Clip('attack_spit', 60, False, s)
    hit = 0.50
    c.rise += flow(c.t, (0, 0), (0.24, 0.56), (0.42, 0.66), (hit + 0.02, 0.42), (0.62, 0.36), (0.92, 0), (1, 0))
    front = np.interp(c.t, [0.10, hit - 0.02], [0.75, -0.10])                    # where the swelling is, in shares of the body
    swell = np.exp(-((s.s[s.of] - front[:, None]) / 0.10) ** 2) * keys(c.t, (0.08, 0), (0.16, 1), (hit - 0.03, 1), (hit + 0.05, 0))[:, None]
    c.fan += 20 * swell
    c.sweep += 14 * swell
    c.lift += 0.010 * np.exp(-((s.sg - front[:, None]) / 0.10) ** 2) * keys(c.t, (0.08, 0), (0.16, 1), (hit - 0.03, 1), (hit + 0.05, 0))[:, None]
    c.nod += flow(c.t, (0, 0), (0.40, 20), (hit + 0.02, -8), (0.62, -5), (0.90, 0), (1, 0))
    trap(c, flow(c.t, (0, 0), (0.30, -0.2), (0.42, -0.2), (hit, 1.1), (0.64, 0.9), (0.80, 0.2), (0.92, 0), (1, 0)), 0 * c.t)
    c.flap += flow(c.t, (0, 0), (0.40, 10), (hit, -14), (0.64, -6), (0.9, 0), (1, 0))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.40, 0.035), (hit, -0.045), (0.60, -0.035), (0.90, 0), (1, 0))
    c.yaw[:, :5] += np.outer(np.sin(TAU * 8 * (c.sec - hit * c.sec[-1])) * keys(c.t, (hit, 0), (hit + 0.05, 1), (0.70, 0)), [1.8, 1.4, 0.9, 0.5, 0.2])
    c.mark('contact', hit * c.frames)
    c.mark('projectile', hit * c.frames)
    return over(c)


# ---- hits -----------------------------------------------------------------------------------------------------------------------

def hit(s, name, frames, side=0.0, push=0.0):
    c = Clip(name, frames, False, s)
    a = ring_down(c, 0.0, 2.4, 5.5) * soft(np.arange(len(c.t)) / 3 + 0.05)       # the blow lands over three samples, not in one
    a[0] = 0
    c.facts['impact'] = 'start'
    lag = np.stack([np.interp(c.t - 0.05 * max(x, 0), c.t, a, left=0) for x in s.seg], 1)
    c.yaw += side * lag * 20 * (0.45 - s.seg)
    c.roll += side * 9 * lag
    c.hub[:, 0] += -side * 0.030 * a
    c.hub[:, 1] += push * 0.045 * a
    c.rise += 0.24 * a
    c.nod += 12 * a
    wide = flow(c.t, (0, 0), (0.18, 1), (0.5, 0.3), (0.9, 0), (1, 0))
    c.spread += (12 * wide)[:, None]
    c.jaw += -8 * wide
    c.flap += -10 * a
    c.fan += -14 * lag[:, s.of + 1]
    return over(c)


# ---- the body without a will ------------------------------------------------------------------------------------------------------

class Limp(sc.Body):
    """serpent_clips.Body with the limits of this mesh: sideways joint by joint, up and down UPRIGHT."""

    def __init__(self, c, at):
        super().__init__(c, at)
        s = self.s
        self.LIMIT = 0.97 * s.bend
        self.rel = np.clip(self.rel, -self.LIMIT, self.LIMIT)
        self.most = np.radians(UPRIGHT - 1.5) * (s.long[1:] + s.long[:-1]) / 2


def rolled(s, roll):
    """(samples, joints) metres every joint has to rise, or may sink, so that its rings, turned by `roll` degrees, just lie on the
    ground with their skin; the hooks give way."""
    grid, need = np.arange(-400, 401, 5.0), []
    hard = s.hull[~s.is_hook[s.hull] & ~np.isin(s.mesh['owner'][s.hull], [*s.jaw['l'], *s.jaw['r'], *s.flap])]
    V, part = s.mesh['V'][hard], s.part[hard]
    mid, at = (np.r_[s.head[s.h][i], (s.g[1:, i] + s.g[:-1, i]) / 2, s.head[s.t][i]] for i in (2, 1))
    a = np.radians(grid)[:, None]
    for k in range(s.n + 2):
        v, b = V[part == k], np.radians(s.slope[k])
        up = np.cos(b) * (v[:, 2] - mid[k]) - np.sin(b) * (v[:, 1] - at[k])      # the ring laid level, then rolled
        low = mid[k] + (np.cos(a) * up - np.sin(a) * v[:, 0]).min(1)
        need.append(np.interp(roll[:, k], grid, -0.004 - low))
    need = np.array(need).T                                                    # (the mandibles are left out: a dead one is pushed up)
    up = np.maximum(need[:, 1:], need[:, :-1])
    return gaussian_filter1d(gaussian_filter1d(up, 1.0, axis=1), 1.0, axis=0)


def let_go(c, at, want, pull, arch=None, stiff=None, throw=None):
    """From sample `at` on the body has only weight, the speed of the authored motion and what the dying muscles do.
    want(k), arch(k): per joint; pull(k), stiff(k): numbers; k: samples since then. throw: (vx, vy, vz per joint) m/s, spin deg/s."""
    s, fade = c.skeleton, lambda k: 1 - soft(k / 14)
    if 'simulated_from' not in c.facts:
        within(c)
    bake_rise(c)
    body_, floor = Limp(c, at), rolled(s, c.roll)
    here = np.minimum(floor[at], c.lift[at])                                  # it stands on its hooks: they give way over a few samples
    floor = here + (floor - here) * soft((np.arange(len(floor)) - at) / 9)[:, None]
    body_.floor = floor[at].copy()
    if throw is not None:
        push, up, spin_ = throw
        mid = (body_.m[:, None] * body_.x).sum(0)
        r = body_.x - mid
        body_.u = body_.u + push + np.radians(spin_) * np.stack([-r[:, 1], r[:, 0]], 1)
        body_.vz = body_.vz + up
    nod, wag, had = c.nod[at], c.wag[at], body_.rel.copy()
    for k in range(1, len(c.sec) - at):
        aim = had + (np.asarray(want(k)) - had) * soft(k / 6)
        body_.step(aim, float(pull(k)), 0.0 if arch is None else np.asarray(arch(k)), 40.0 if stiff is None else float(stiff(k)), np.ones(s.n), floor[at + k])
        f = at + k
        c.yaw[f], c.lift[f], c.hub[f, :2] = body_.yaws(), body_.z, body_.hub - s.centre[:2]
        c.nod[f], c.wag[f] = nod * fade(k), wag * fade(k)
    c.facts['simulated_from'] = at
    return c


def blow(c, at, side=1.0):
    """The first samples of a death: the body jerks away from the blow, the trap flies open. Authored over the idle."""
    s = c.skeleton
    a = keys(c.t, (0, 0), (at * 0.85, 1), (1, 0.8))
    c.yaw += side * np.outer(a, 18 * (0.40 - s.seg))
    c.rise += 0.30 * a
    c.nod += 12 * a
    trap(c, a, 0 * a)


def dying(c, sec, *open_):
    """The mandibles sag, the flap hangs still; open_: curve of what is left of the open trap."""
    v = flow(sec, *open_)
    c.spread += (9 * v)[:, None] - np.outer(soft((sec - 0.8) / 0.8), [1.5, 3.5])
    c.jaw += -6 * v - 3 * soft((sec - 0.8) / 0.8)


def fold(c, sec, start, long, fan, sweep=0.0):
    """The hooks of a dead body close (fan < 0) or fall open one after the other."""
    s = c.skeleton
    w = soft((sec[:, None] - start - 0.35 * s.dice[0] - 0.4 * s.s[s.of]) / long)
    c.fan += w * (fan + 9 * (s.dice[1] - 0.5))
    c.sweep += w * (sweep + 12 * (s.dice[2] - 0.5))


def fall(s, name, frames, at, side):
    c = Clip(name, frames, False, s)
    blow(c, at / frames, side)
    over(c).joins = {'start': ('idle', 0)}
    return c, np.maximum(c.sec - at / FPS, 0), np.linspace(0, 1, s.n + 1)


def death(s):
    """It winds up round the wound, shakes, rolls over on its back and the hooks close over it."""
    frames, at = 108, 9
    c, sec, x = fall(s, 'death', frames, at, 1)
    seg = s.seg

    def want(k):
        t = k / FPS
        coil = flow(np.array([t]), (0, 0.1), (0.5, 1), (1.3, 0.9), (2.2, 0.6), (3.6, 0.55))[0]
        shake = np.sin(TAU * 5 * t - 6 * x) * np.interp(t, [0.2, 0.5, 1.4, 1.9], [0, 1, 0.7, 0])
        return -0.85 * s.bend * coil * np.sin(np.pi * (0.25 + 0.6 * x)) + 3 * shake
    c.roll += 176 * soft((sec[:, None] - 0.45 - 0.45 * seg) / 1.35)
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.3, 1.4, 2.1, 2.8], [9, 11, 8, 3.5, 2.2]), None, lambda k: np.interp(k / FPS, [0, 1.2, 2.0], [700, 500, 90]))
    dying(c, sec, (0, 0), (0.5, -0.6), (1.2, 0.3), (2.0, -0.3), (3.4, -0.3))
    fold(c, sec, 1.0, 1.0, -30)
    c.sweep += 14 * np.sin(TAU * (3 * sec[:, None] - 2 * s.s[s.of])) * np.interp(sec, [0, 0.3, 1.6, 2.4], [0, 1, 0.6, 0])[:, None]
    return c


def death_right(s):
    """It fights: the body throws itself from side to side on its hooks, slower and lower, and goes over on its flank and its back."""
    frames, at = 111, 8
    c, sec, x = fall(s, 'death_right', frames, at, -1)
    seg = s.seg
    power = lambda t: np.interp(t, [0, 0.25, 1.2, 2.1, 2.6], [0.4, 1, 0.8, 0.15, 0])
    c.roll += 138 * soft((sec[:, None] - 1.0 - 0.35 * seg) / 1.15) + 11 * np.sin(TAU * (1.7 * sec[:, None] - 0.5 * seg)) * np.interp(sec, [0, 0.3, 1.2, 2.0], [0, 1, 0.7, 0])[:, None]
    let_go(c, at, lambda k: power(k / FPS) * 0.9 * s.bend * np.sin(TAU * (1.7 * k / FPS - 0.6 * x)) + 0.5 * s.bend * soft(k / FPS / 2.0) * np.sin(np.pi * 1.6 * x),
           lambda k: np.interp(k / FPS, [0, 0.2, 1.2, 2.0, 2.6], [11, 17, 14, 4, 2.2]),
           lambda k: power(k / FPS) * 0.010 * np.sin(TAU * (1.7 * k / FPS - 0.4 * x[1:-1]) + 1.4), lambda k: np.interp(k / FPS, [0, 0.2, 1.2, 2.0, 2.6], [600, 1500, 1000, 150, 60]))
    dying(c, sec, (0, 0), (0.4, 0.4), (1.2, -0.4), (2.0, 0.1), (3.4, -0.3))
    c.sweep += 18 * np.sin(TAU * (2.6 * sec[:, None] - 1.5 * s.s[s.of]) + np.where(s.side > 0, 0, 2.0)) * np.interp(sec, [0, 0.3, 1.5, 2.3], [0, 1, 0.7, 0])[:, None]
    fold(c, sec, 1.6, 0.9, -12, -6)
    return c


def death_back(s):
    """The blow takes it off the ground backward; it comes down on its back and lies as it fell."""
    frames, at = 93, 9
    c, sec, x = fall(s, 'death_back', frames, at, 1)
    seg = s.seg
    c.roll += 184 * flow(np.clip(sec[:, None] / 1.0 - 0.10 * seg, 0, 1), (0, 0), (0.45, 0.60), (1, 1))

    def want(k):
        t = k / FPS
        twitch = np.interp(t, [1.55, 1.65, 1.8, 2.0], [0, 1, 0.5, 0]) * np.sin(TAU * 4.5 * t) * np.clip((x - 0.6) / 0.4, 0, 1)
        return np.interp(t, [0, 0.35, 0.9, 1.6], [1, 0.9, 0.6, 0.5]) * 0.8 * s.bend * np.sin(np.pi * 1.4 * x + 0.4) + 4 * twitch
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.35, 0.8, 1.5, 1.65, 2.1], [8, 6, 3, 2, 9, 2.2]), None, lambda k: np.interp(k / FPS, [0, 0.4, 0.9], [220, 120, 60]),
           throw=(np.array([-0.5, 1.5]), 2.5 * (1.1 - 0.65 * x), 25.0))
    dying(c, sec, (0, 0), (0.4, 0.6), (0.9, -0.5), (1.6, -0.2), (3, -0.3))
    c.sweep += -14 * bump(sec, 0.0, 0.9)[:, None]
    fold(c, sec, 0.9, 0.8, -26)
    return c


def death_collapse(s):
    """The front stands up once more to its full height, the strength leaves it, and it goes over on its side and half on its back, ring by ring."""
    frames, at = 102, 17
    c = Clip('death_collapse', frames, False, s)
    a = flow(c.t, (0, 0), (0.7 * at / frames, 1.05), (at / frames, 1), (1, 1))
    c.rise += 0.66 * a
    c.nod += 13 * a
    trap(c, a, 0 * a)
    over(c).joins = {'start': ('idle', 0)}
    x, seg = np.linspace(0, 1, s.n + 1), s.seg
    sec = np.maximum(c.sec - at / FPS, 0)
    c.roll += -146 * soft((sec[:, None] - 0.10 - 0.70 * np.maximum(seg, 0)) / 1.15)
    let_go(c, at, lambda k: 0.8 * s.bend * np.interp(k / FPS, [0, 0.6, 1.6], [0, 1, 0.8]) * np.cos(np.pi * 1.5 * x + 0.3) + 3 * np.interp(k / FPS, [1.6, 1.7, 1.9, 2.1], [0, 1, 0.5, 0]) * np.sin(TAU * 4.5 * k / FPS) * np.clip((x - 0.7) / 0.3, 0, 1),
           lambda k: np.interp(k / FPS, [0, 0.3, 0.9, 1.55, 1.7, 2.1], [8, 7, 5, 2.5, 8, 2.2]),
           lambda k: 0.012 * np.interp(k / FPS, [0, 0.25, 0.7], [1, 0.6, 0]) * np.where(x[1:-1] < 0.35, 1, 0), lambda k: np.interp(k / FPS, [0, 0.35, 0.9], [520, 170, 60]))
    dying(c, sec, (0, 0), (0.6, -0.4), (1.2, 0.4), (1.8, -0.3), (3, -0.3))
    fold(c, sec, 0.5, 0.9, 6, -8)
    return c


def death_forward(s):
    """Struck from behind: the rear is thrown up, the head goes into the ground, and it slides out flat on its belly with the hooks
    giving way to both sides."""
    frames, at = 97, 9
    c, sec, x = fall(s, 'death_forward', frames, at, 0.4)
    seg = s.seg
    c.roll += 13 * soft((sec[:, None] - 0.3 - 0.25 * (1 - seg)) / 0.9) * np.cos(2.2 * seg)

    def want(k):
        t = k / FPS
        late = np.sin(TAU * 4 * t) * np.interp(t, [1.6, 1.7, 1.9, 2.2], [0, 1, 0.5, 0]) * np.clip((x - 0.7) / 0.3, 0, 1)
        return 0.75 * s.bend * np.interp(t, [0, 0.4, 1.0, 1.6], [0.2, 1, 0.85, 0.7]) * np.sin(np.pi * (0.4 + 1.3 * x)) + 3.5 * late
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.35, 0.9, 1.55, 1.7, 2.2], [8, 7, 4, 2.5, 8, 2.2]),
           lambda k: 0.010 * np.interp(k / FPS, [0, 0.3, 0.7], [1, 0.8, 0]) * x[1:-1], lambda k: np.interp(k / FPS, [0, 0.4, 0.9], [380, 190, 60]),
           throw=(np.array([0.10, -1.6]), 2.6 * x ** 1.5 - 0.3, 14.0))
    dying(c, sec, (0, 0), (0.25, 0.4), (0.6, -0.8), (1.2, -0.3), (3, -0.3))
    fold(c, sec, 0.2, 0.7, 22, -10)
    return c


def knockdown(s, way):
    """way 'back': struck from the front, 'forward': from behind. Thrown on its back, the hooks row in the air, it rolls on over its
    side and comes up head first. travel_cm: the game moves the actor along with the throw."""
    sign = 1 if way == 'back' else -1
    frames, at, up = 96, 5, 40                                               # `up`: it starts to roll back on its belly
    c = Clip(f'knockdown_{way}', frames, False, s)
    a = like(c)
    blow(a, at / frames, 0.5 * sign)
    over(a)
    x, seg = np.linspace(0, 1, s.n + 1), s.seg
    sec = np.maximum(c.sec - at / FPS, 0)
    a.roll += sign * 176 * soft((sec[:, None] - 0.02 - 0.10 * (seg if sign > 0 else 1 - seg)) / 0.74)
    let_go(a, at, lambda k: 0.7 * s.bend * np.sin(np.pi * 1.3 * x + 0.3) + 0.4 * s.bend * np.sin(TAU * (2.0 * k / FPS - 0.6 * x)) * np.interp(k / FPS, [0.3, 0.6, 1.0], [0, 1, 1]),
           lambda k: np.interp(k / FPS, [0, 0.4, 0.8], [8, 7, 11]), None, lambda k: np.interp(k / FPS, [0, 0.4, 0.8], [260, 160, 300]),
           throw=(np.array([0.0, 1.2 * sign]), 1.9 * (1.1 - 0.5 * (x if sign > 0 else 1 - x)), 0.0))
    dying(a, sec, (0, 0), (0.3, 0.4), (0.7, -0.5), (1.3, 0.3), (2.0, 0), (3.2, 0))
    a.sweep += 20 * np.sin(TAU * (2.6 * sec[:, None] - 1.8 * s.s[s.of]) + np.where(s.side > 0, 0, 2.2)) * np.interp(sec, [0.1, 0.5, 2.0, 2.6], [0, 1, 1, 0])[:, None]
    b = resting(c, (c.sec - c.sec[-1]) / 3.0)
    b.fan += np.clip(b.rise, 0, 1.2)[:, None] * s.flare[s.of] - 0             # as plain heights, like what fell
    b.lift += standing(s, b.rise)
    b.rise[:] = 0
    b.roll += sign * 360                                                       # it goes on round, it does not turn back
    way_ = a.hub[:, 1] - a.hub[0, 1]
    a.hub[:, 1] -= way_
    c.travel = -100 * way_
    k = np.arange(frames + 1)
    mix(c, a, b, soft((k[:, None] - up - 14 * s.s) / 34))
    raised = flow(c.t, (0, 0), (up / frames, 0), (0.68, 0.30), (0.92, 0), (1, 0))
    c.lift += standing(s, raised)
    c.nod += 14 * raised
    c.facts.update(a.facts)
    c.facts['impact'] = 'start'
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    c.mark('down', at + 16)
    c.mark('get_up', up)
    return c


def death_start(s, of=death):
    """The blow and the first turn of the fall `of`, for the physics to take over."""
    whole = of(s)
    c = Clip(whole.name.replace('death', 'death_start'), 18, False, s)
    for name in CHANNELS:
        setattr(c, name, getattr(whole, name)[:19].copy())
    c.joins = {'start': ('idle', 0)}
    c.facts = dict(whole.facts)
    c.mark('ragdoll', 18)
    return c


# ---- out of the ground, into the ground ----------------------------------------------------------------------------------------------

def along(c, nose, high, low, flat):
    """Lay the body on a way through the air and the ground. A way: (points, 2) forward and up, metres, 5 mm apart; nose (samples,):
    how far the nose has gone on it. high: the way of the head that throws itself out or in; low: the way of the body that slides
    after it over the edge of the hole; flat (samples,): 0 to 1 from the one to the other. The rings keep their length."""
    s, P = c.skeleton, 0
    neck = nose - (s.nose + s.g[0, 1])
    for way, part in ((high, 1 - flat), (low, flat)):
        long = np.arange(len(way)) * 0.005
        at = lambda far: np.stack([np.interp(far, long, way[:, k]) for k in (0, 1)], -1)
        P = P + part[:, None, None] * np.concatenate([at(nose)[:, None], at(np.maximum(neck[:, None] - s.m, 0))], 1)
    tip, P = P[:, 0] - P[:, 1], P[:, 1:]
    c.lift += P[..., 1] - s.g[:, 2]
    ring = pitches(c)[:, 1]                                                   # the head is stiff: it points from the neck to where its nose should be
    c.nod += 0.7 * ring + 22 * np.tanh((np.degrees(np.arctan2(tip[:, 1], tip[:, 0])) - ring) / 22)
    c.wag += 0.4 * pitches(c)[:, -2]
    h = s.hub
    share = (s.centre[1] - s.g[h, 1]) / s.d[h, 1]
    c.hub[:, 1] += -(P[:, h, 0] * (1 - share) + P[:, h + 1, 0] * share) - s.centre[1]
    return P


def trail(*parts):
    """A way from (metres, slope at its end in degrees) pieces, the slope changing evenly along each: (points, 2), 5 mm apart."""
    slope, now = [], parts[0]
    for long, to in parts[1:]:
        n = int(round(long / 0.005))
        slope.append(now + (to - now) * soft((np.arange(n) + 0.5) / n))
        now = to
    a = np.radians(np.concatenate(slope))
    return np.vstack([[0, 0], np.cumsum(np.stack([np.cos(a), np.sin(a)], 1) * 0.005, axis=0)])


def spawn_emerge(s):
    """It bursts out of the ground: the ground lifts, the head breaks through and shoots up with the trap open, bends over and comes
    down in front of the hole, and the hooks pull the rest of the body out of it. The hole is where the root is at the start; the
    actor goes forward with the body (travel_cm). It starts wholly under the ground."""
    c = Clip('spawn_emerge', 84, False, s)
    c.on_ground = False
    below, end = 4.4, 2.75                                                    # metres of way under the ground; metres the actor goes: the spike is then out
    ways = []
    for way in (trail(62, (below, 62), (0.50, 60), (1.50, -36), (0.30, -36), (0.90, 0), (6.0, 0)), trail(62, (below, 62), (1.05, 0), (8.0, 0))):
        way[:, 1] += float(np.median(s.g[:s.hub, 2])) - way[-1, 1]            # its end lies on the ground
        k = int(np.argmax(way[:, 1] > 0))                                     # where it goes through the ground: the hole, at the root
        way[:, 0] -= way[k, 0]
        ways.append(way[k - int(3.9 / 0.005):])
    start = 3.9
    last = float(np.interp(s.nose + end, ways[1][:, 0], np.arange(len(ways[1])) * 0.005))
    nose = start + flow(c.t, (0, -0.36), (0.05, -0.26), (0.09, -0.28), (0.25, 1.25), (0.34, 1.62), (0.80, last - start - 0.06), (0.92, last - start), (1, last - start))
    a = like(c)
    P = along(a, nose, *ways, soft((c.t - 0.36) / 0.30))
    a.yaw += np.outer(flow(c.t, (0, 0), (0.18, 0), (0.30, 1), (0.42, -0.7), (0.62, 0.3), (0.8, 0), (1, 0)), 15 * np.clip(1 - np.maximum(s.seg, 0) / 0.5, 0, 1))
    trap(a, flow(c.t, (0, 0), (0.12, -0.2), (0.26, 1.05), (0.42, 0.9), (0.56, 0.1), (0.72, 0.4), (0.86, 0), (1, 0)), 0 * c.t)
    out = soft((P[..., 1] - 0.05) / 0.35)                                     # in the ground the hooks lie back, outside they open
    out = (out[:, s.of] + out[:, s.of + 1]) / 2
    a.sweep += -18 * (1 - out) + 13 * out * np.sin(TAU * (2.4 * c.sec[:, None] - 2.5 * s.s[s.of]))
    a.fan += -12 * (1 - out) + 20 * out
    move = np.interp(c.t, c.t, np.maximum(-(a.hub[:, 1] + s.centre[1]) + s.centre[1], 0))      # the hub is out: the actor goes with it
    move = np.maximum.accumulate(gaussian_filter1d(np.minimum(move, end), 4, mode='nearest'))
    move = (move - move[0]) / (move[-1] - move[0]) * end
    a.hub[:, 1] += move
    b = resting(c, (c.sec - c.sec[-1]) / 3.0)
    b.lift += standing(s, b.rise)
    b.fan += np.clip(b.rise, 0, 1.2)[:, None] * s.flare[s.of]
    b.rise[:] = 0
    mix(c, a, b, soft((c.t[:, None] - 0.52 - 0.18 * s.s) / 0.30))
    c.travel = 100 * move
    c.joins = {'end': ('idle', 0)}
    c.facts['through_the_ground'] = True
    out_at = int(np.argmax(nose > start - 0.05))
    c.mark('break_ground', out_at)
    c.mark('birth', out_at)
    c.mark('land', 0.45 * c.frames)
    return c


def burrow(s):
    """It goes down: the front stands up, throws itself head first into the ground, and the hooks push the body after it until the
    spike is gone. The actor goes forward to the hole (travel_cm). It ends wholly under the ground."""
    c = Clip('burrow', 75, False, s)
    c.on_ground = False
    lead, end = 5.0, 2.0                                                      # metres of ground before the hole on the way, metres the actor goes: to the hole
    ways = []
    for way in (trail(0, (lead, 0), (0.65, 34), (1.50, -60), (0.5, -62), (6.0, -62)), trail(0, (lead + 1.2, 0), (1.05, -62), (7.0, -62))):
        way[:, 1] += float(np.median(s.g[:s.hub, 2]))
        k = int(np.argmax(way[:, 1] < 0))
        way[:, 0] -= way[k, 0] - end
        ways.append(way[k - int(5.0 / 0.005):])
    first = float(np.interp(s.nose - 0.10, ways[0][:, 0], np.arange(len(ways[0])) * 0.005))
    last = 5.0 + s.nose + s.g[0, 1] + s.m[-1] + 1.0
    nose = flow(c.t, (0, first), (0.18, first - 0.02), (0.34, first + 0.55), (0.48, first + 1.35), (0.97, last - 0.35), (1, last - 0.3))
    a = like(c)
    P = along(a, nose, *ways, soft((c.t - 0.46) / 0.30))
    a.yaw += np.outer(flow(c.t, (0, 0), (0.30, 0), (0.50, 1), (0.66, -1), (0.82, 0.6), (0.95, 0), (1, 0)), 7 * np.sin(TAU * 0.8 * s.seg))
    trap(a, flow(c.t, (0, 0), (0.12, 0.7), (0.28, 1.0), (0.42, 0), (1, 0)), flow(c.t, (0, 0), (0.32, 0), (0.44, 0.7), (1, 0.6)))
    out = soft((P[..., 1] - 0.05) / 0.35)
    out = (out[:, s.of] + out[:, s.of + 1]) / 2
    a.sweep += -18 * (1 - out) + 14 * out * np.sin(TAU * (2.8 * c.sec[:, None] - 2.5 * s.s[s.of]))
    a.fan += -12 * (1 - out) + 14 * out
    move = end * soft((c.t - 0.27) / 0.55)
    a.hub[:, 1] += move
    b = resting(c, c.sec / 3.0)
    b.lift += standing(s, b.rise + 0.50 * bump(c.t, 0.02, 0.44))
    b.fan += np.clip(b.rise, 0, 1.2)[:, None] * s.flare[s.of]
    b.rise[:] = 0
    b.nod += 10 * bump(c.t, 0.02, 0.36)
    mix(c, b, a, soft((c.t[:, None] - 0.14 - 0.13 * s.s) / 0.29))
    c.travel = 100 * move
    c.joins = {'start': ('idle', 0)}
    c.facts['through_the_ground'] = True
    c.mark('dive', int(np.argmax(nose > 5.0)))
    c.mark('gone', int(np.argmax(np.maximum(P[:, 0, 1], P[:, -1, 1]) < -0.35)))
    return c


# ---- in the air ---------------------------------------------------------------------------------------------------------------------

def falling(c, phase):
    """In the air: a loose arch, the hooks reaching down and rowing."""
    s = c.skeleton
    p = np.asarray(phase, float)[:, None]
    pitch = 34 * (s.s - 0.45) * -1 + 5 * np.sin(TAU * (p - 0.7 * s.s))
    up = np.sin(np.radians(pitch)) * s.long
    z = np.zeros((len(p), s.n + 1))
    z[:, :-1] = np.cumsum(up[:, ::-1], axis=1)[:, ::-1]
    c.lift += z - z[:, s.hub:s.hub + 1]
    c.nod += 8 + 3 * np.sin(TAU * p[:, 0])
    c.wag += 8 * np.sin(TAU * p[:, 0] + 1)
    c.yaw += 11 * np.sin(TAU * (p - 0.85 * s.seg) + 0.7)
    c.roll += 7 * np.sin(TAU * (p - 0.4 * s.seg))
    c.spread += 8 + 3 * np.sin(TAU * p)
    c.jaw += -5
    c.sweep += 14 * np.sin(TAU * (p - 1.6 * s.s[s.of]) + np.where(s.side > 0, 0, np.pi))
    c.fan += 16 + 6 * np.cos(TAU * (p - 1.6 * s.s[s.of]))
    return c


def jump_loop(s):
    c = Clip('jump_loop', 24, True, s)
    c.on_ground, c.steps = False, None
    falling(c, c.t)
    c.hub[:, 2] += s.air
    return c


def jump_start(s):
    """It gathers itself on its hooks, throws the front up and springs: the rear leaves the ground last. rise_cm: the actor."""
    c = Clip('jump_start', 21, False, s)
    off = 12
    air = falling(like(c), (c.sec - c.sec[-1]) / 0.8)
    air.lift += s.air
    ground = resting(c, c.sec / 3.0)
    ground.lift += standing(s, ground.rise)
    ground.fan += np.clip(ground.rise, 0, 1.2)[:, None] * s.flare[s.of]
    ground.rise[:] = 0
    clear = air.lift.min(1) - s.stance.min()                                 # its arch hangs over the root: that height comes after the spring
    air.lift -= clear[:, None]
    mix(c, ground, air, soft((c.t - 0.16) / 0.84))
    c.lift += (clear * soft((np.arange(c.frames + 1) - off) / (c.frames - off)))[:, None]
    load = flow(c.t, (0, 0), (0.36, 1), (0.44, 0.95), (0.64, -0.35), (1, 0))
    tighten(c, load, 8)
    c.lift += -0.016 * np.outer(np.maximum(load, 0), np.ones(s.n + 1)) + standing(s, 0.30 * np.maximum(load, 0))
    c.nod += 9 * bump(c.t, 0.30, 0.95)
    up = np.maximum(c.sec - off / FPS, 0)
    c.facts['rise_cm'] = [round(float(v), 3) for v in 100 * (2.4 * up - 4.905 * up ** 2)]
    c.joins = {'start': ('idle', 0), 'end': ('jump_loop', 0)}
    c.mark('leave_ground', off)
    return c


def jump_land(s):
    """The hooks meet the ground first and give way, the belly comes down on it front to back, and it pushes itself up again."""
    frames, at = 48, 3
    c = Clip('jump_land', frames, False, s)
    falling(c, c.sec / 0.8)
    c.lift += s.air
    idle_ = resting(c, (c.sec - c.sec[-1]) / 3.0)
    idle_.lift += standing(s, idle_.rise)
    idle_.fan += np.clip(idle_.rise, 0, 1.2)[:, None] * s.flare[s.of]
    idle_.rise[:] = 0
    fall_ = {name: getattr(c, name).copy() for name in ('roll', 'spread', 'jaw', 'pinch', 'flap', 'fan', 'sweep')}
    target = np.diff(idle_.yaw, axis=1)
    bow = np.diff(s.g[:, 2] + idle_.lift, 2, axis=1) - np.diff(s.g[:, 2], 2)
    w = lambda k: soft((k / FPS - 0.25) / 0.7)
    had = 0.6 * np.diff(c.yaw[0])
    let_go(c, 0, lambda k: target[k] * w(k) + had * (1 - w(k)), lambda k: 7 + 7 * w(k), lambda k: bow[k] * w(k), lambda k: 160 + 700 * w(k), throw=(np.zeros(2), -4.0, 0.0))
    u, end = soft((c.t - 0.05) / 0.5), soft((c.t - 0.30) / 0.68)
    for name in ('yaw', 'lift', 'hub', 'nod', 'wag'):
        v, o = getattr(c, name), getattr(idle_, name)
        setattr(c, name, v + (o - v) * (end[:, None] if v.ndim == 2 else end))
    for name, v in fall_.items():
        o = getattr(idle_, name)
        setattr(c, name, v + (o - v) * (u[:, None] if v.ndim == 2 else u))
    k = np.arange(frames + 1)
    hop = lambda a, b: np.sin(np.pi * np.clip((k - a) / (b - a), 0, 1)) ** 1.5
    c.nod += 9 * hop(1, 9) - 5 * hop(8, 20)
    c.wag -= 14 * hop(2, 12)
    c.fan += np.outer(hop(1, 16), 14 * np.ones(len(s.hook)))
    c.spread += (9 * hop(1, 14))[:, None]
    c.facts['impact'] = 'start'                                               # the actor falls at 4 m/s and the ground stops it here
    was = jump_loop(s)
    c.flap += (hanging_flap(was)[0] - hanging_flap(c)[0]) * soft(1 - k / 8)
    c.joins = {'start': ('jump_loop', 0), 'end': ('idle', 0)}
    c.mark('land', at)
    return c


# ---- the set --------------------------------------------------------------------------------------------------------------------------

def parts():
    return [(idle,), (idle_sniff,), (stretch,), (idle_look,), (idle_roar,),
            (gait, 'walk'), (gait, 'walk', 'walk_backward', 0.0, -1), (gait, 'walk', 'walk_turn_left', 20.0), (gait, 'walk', 'walk_turn_right', -20.0),
            (gait, 'run'), (gait, 'run', 'run_turn_left', 38.0), (gait, 'run', 'run_turn_right', -38.0), (spin, 'left'), (spin, 'right'),
            (passage, 'walk_start', 'idle', 'walk', 27), (passage, 'run_start', 'idle', 'run', 33),
            *((passage, *way, k) for way in (('walk_stop', 'walk', 'idle', 30), ('run_stop', 'run', 'idle', 39), ('walk_to_run', 'walk', 'run', 24),
                                             ('run_to_walk', 'run', 'walk', 30)) for k in range(4)),
            (attack_bite,), (attack_leap,), (attack_latch,), (attack_tail,), (attack_spit,),
            (hit, 'flinch_front', 16, 0.0, 1.0), (hit, 'hit_reaction_left', 27, 1.0, 0.4), (hit, 'hit_reaction_right', 27, -1.0, 0.4),
            (death,), (death_right,), (death_forward,), (death_back,), (death_collapse,),
            (death_start,), (death_start, death_right), (death_start, death_forward), (death_start, death_back), (knockdown, 'back'), (knockdown, 'forward'),
            (sleep_enter,), (sleep_loop,), (sleep_exit,),
            (swim, 'swim_idle', 66), (swim, 'swim_forward', 36, 110.0), (swim, 'swim_turn_left', 36, 110.0, 34.0), (swim, 'swim_turn_right', 36, 110.0, -34.0),
            (spawn_emerge,), (burrow,), (jump_start,), (jump_loop,), (jump_land,)]


def measure(c, D, G, H):
    s = c.skeleton
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 4), 'loop': c.loop, 'declared_speed_cm_s': round(c.speed, 3)}
    out['root_still'] = bool(np.abs(D[:, 0] - np.eye(3)).max() < 1e-9 and np.abs(H[:, 0] - s.head[0]).max() < 1e-9)
    out['closure'] = round(float(np.linalg.norm(H[-1] - H[0], axis=1).max() / s.height), 6)
    line = np.concatenate([H[:, s.ring[:s.hub]], H[:, s.ring[s.hub + 1:]], H[:, [s.t]]], 1)
    out['ring_length'] = [round(float(v), 4) for v in (lambda r: (r.min(), r.max()))(np.linalg.norm(np.diff(line, axis=1), axis=2) / s.long[1:])]
    used = [s.h, *s.ring, s.t]
    bend = [np.degrees(np.arccos(np.clip((np.trace(np.swapaxes(G[:, a], -1, -2) @ G[:, b], axis1=1, axis2=2) - 1) / 2, -1, 1))).max() for a, b in zip(used, used[1:])]
    out['largest_joint_deg'] = [round(float(max(bend)), 1), s.names[used[int(np.argmax(bend))]]]
    side = np.abs(np.diff(c.yaw, axis=1)) / s.bend
    out['bend_share_of_limit'] = [round(float(side.max()), 3), s.names[used[int(side.max(0).argmax()) + (0 if side.max(0).argmax() <= s.hub else 1)]]]
    out['bend_up_down_deg'] = round(float(np.abs(np.diff(pitches(c)[:, 1:-1], axis=1)).max()), 1)
    swing = np.abs(c.swung) / s.swing
    out['hook_swing_share_of_limit'] = round(float(swing.max()), 3)
    out['hook_fan_deg'] = [round(float(c.fanned.min()), 1), round(float(c.fanned.max()), 1)]
    R, P = body(c)
    mid = (P[:, 1:] + P[:, :-1]) / 2
    low = bellies(c, G, H)
    whole = low.min(0)
    out['lowest_point_cm'] = round(float(whole.min()) * 100, 2)
    out['belly_cm'] = [round(float(v) * 100, 2) for v in (low[0][:, 1:-1].min(), np.median(low[0][:, 1:-1]))]
    leaves = next((k['frame'] for k in c.markers if k['name'] == 'leave_ground'), c.frames)
    out['nearest_ring_cm'] = round(float(whole[:leaves + 1].min(1).max()) * 100, 2)     # how far the whole body is off the ground at most, until it springs
    gap = 9.0
    for i in range(s.n):                                                       # rings of one body that lie in each other
        for j in range(i + 5, s.n):
            gap = min(gap, float((np.linalg.norm(mid[:, i] - mid[:, j], axis=1) / (s.radius[i] + s.radius[j])).min()))
    out['coil_gap'] = round(gap, 3)
    # the points of the hooks against the ground, in the world
    x, y, a = paths(c)
    tip = points(s, G, H)
    world = spun(tip[..., :2], a) + np.stack([x, y], -1)[:, None]
    go = np.linalg.norm(np.diff(world, axis=0), axis=2) * 100
    down = (c.hold > 0.999) & (c.step < 1e-6) & (tip[..., 2] < 0.02)
    on = down[1:] & down[:-1]
    out['planted_slip_cm_per_frame'] = round(float((go * on).max(initial=0)), 3)
    out['hooks_on_the_ground'] = [int(down.sum(1).min()), round(float(down.sum(1).mean()), 1), int(down.sum(1).max())]
    drag = (tip[1:, :, 2] < 0.003) & (tip[:-1, :, 2] < 0.003) & ~on & c.on_ground
    out['dragged_point_cm'] = round(float((go * drag).sum(0).max(initial=0)), 2)                 # of the worst hook, in the whole clip
    out['dragging_share'] = round(float((drag & (go > 0.15)).mean()), 4)                         # of all hooks in all frames
    move = H.copy()
    move[..., 1] -= c.travel[:, None] / 100
    out['jolts'] = motion_continuity.jolts(np.concatenate([move[:-1], move[:3] + (move[-1] - move[0])]) if c.loop else move, s.names)
    out['freeze_frames'] = list(motion_continuity.freeze(H))
    T = s.mesh['T']
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    rest = np.maximum(np.linalg.norm(s.mesh['V'][e[:, 0]] - s.mesh['V'][e[:, 1]], axis=1), 1e-9)
    worst, where = 0.0, 0
    for f in np.unique(np.linspace(0, c.frames, 15).astype(int)):
        X = skin(s, G, H, f)
        ratio = np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1) / rest
        share = float(((ratio > 1.5) | (ratio < 0.5)).mean())
        if share > worst:
            worst, where = share, int(f)
    out['edges_over_50pct'] = {'share': round(worst, 4), 'frame': where}
    if 'speed_ends' in c.facts:
        out['speed_ends_cm_s'] = c.facts['speed_ends']
    return out


def judge(c, m):
    """The limits of serpent_clips.judge, and those of this body: stiff bones, the bends and swings the mesh allows, hooks that hold."""
    bad = []
    fall_ = 'simulated_from' in c.facts
    if c.loop and m['closure'] > 1e-4:
        bad.append(f"loop does not close: {m['closure']}")
    if not m['root_still']:
        bad.append('the root moves')
    if c.on_ground and m['lowest_point_cm'] < (-2.5 if fall_ else -1.5):
        bad.append(f"the mesh sinks {-m['lowest_point_cm']} cm into the ground")
    if c.on_ground and not fall_ and 'leap' not in c.name and m['nearest_ring_cm'] > 2.0:
        bad.append(f"the whole body floats {m['nearest_ring_cm']} cm over the ground")
    if m['largest_joint_deg'][0] > 40:
        bad.append(f"a joint bends {m['largest_joint_deg']}")
    if not 0.98 <= m['ring_length'][0] or m['ring_length'][1] > 1.02:
        bad.append(f"a bone stretches: {m['ring_length']}")
    if m['bend_share_of_limit'][0] > 1.0:
        bad.append(f"a joint bends sideways over its limit: {m['bend_share_of_limit']}")
    if m['bend_up_down_deg'] > UPRIGHT + 4:
        bad.append(f"a joint bends {m['bend_up_down_deg']} degrees up or down")
    if m['hook_swing_share_of_limit'] > 1.0:
        bad.append(f"a hook swings over its limit: {m['hook_swing_share_of_limit']}")
    if m['coil_gap'] < 0.74:
        bad.append(f"the coil passes through itself: {m['coil_gap']} of the two radii")
    if m['planted_slip_cm_per_frame'] > 0.3:
        bad.append(f"a hook on the ground slips {m['planted_slip_cm_per_frame']} cm in one frame")
    if m['edges_over_50pct']['share'] > 0.03:
        bad.append(f"skin stretch {m['edges_over_50pct']}")
    if m['freeze_frames'][0] > 8 and not c.name.startswith('death') and 'through_the_ground' not in c.facts:
        bad.append(f"still for {m['freeze_frames'][0]} frames")
    family = next((k for k in sorted(TIMES, key=len, reverse=True) if f'{c.name}_'.startswith(f'{k}_')), None)
    if family and not TIMES[family][0] - 1e-6 <= m['seconds'] <= TIMES[family][1] + 1e-6:
        bad.append(f"{m['seconds']} s outside {TIMES[family]}")
    if family == 'attack':
        hits = [k['frame'] / c.frames for k in c.markers if k['name'] == 'contact']
        if len(hits) != 1 or not 0.35 <= hits[0] <= 0.60:
            bad.append(f'contact marker {hits} outside 0.35 to 0.60')
    for end, got in m.get('joins', {}).items():
        if got['gap_m'] > 0.004:
            bad.append(f"the {end} pose misses {c.joins[end][0]} by {got['gap_m']} m")
        if got['excess_m_s'] > 0.6 and c.facts.get('impact') != end:
            bad.append(f"the {end} changes the speed of {got['joint']} by {got['excess_m_s']} m/s")
    return bad


def ready(s):
    """What the clips need to know of the skeleton, once."""
    s.ground = np.zeros(s.n + 1)
    s.ground = -rolled(s, np.zeros((1, s.n + 2)))[0]                            # metres it can sink until the belly lies on the ground
    prepare(s)
    c = Clip('_', 120, True, s)
    asleep(c, c.t)
    within(c)
    before = c.lift.copy()
    settle(c)
    s.ground = s.ground - (c.lift - before).max(0) - 0.0005                     # like the idle, it needs no correction where it lies
    c = Clip('_', 24, True, s)
    c.on_ground = False
    falling(c, c.t)
    s.air = round(float(-bellies(c).min()), 3)                                  # the arch hangs with its lowest point at the root
    return s


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    c = part[0](_skeleton, *part[1:])
    finish(c)
    D, G, H = evaluate(c)
    m = measure(c, D, G, H)
    s, c.skeleton = c.skeleton, None
    return c, (D, H, sc.place(s, G, H)), m


def called(part):
    """Names a part of the set answers to: its author's and its clip's."""
    base = {spin: 'turn'}.get(part[0], part[0].__name__)
    more = [getattr(x, '__name__', x) for x in part[1:3] if isinstance(x, str) or callable(x)]
    return [part[0].__name__, *more, *(f'{base}_{x}' for x in more[:1])]


def author(s, workers=None, only=None):
    """Build, evaluate, measure and judge the set, the clips side by side. Returns (records, arrays for the Blender side)."""
    records, arrays = [], {}
    todo = [p for p in parts() if not only or any(x == o or x.startswith(o + '_') for o in only for x in called(p))]
    ready(s)
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    done = {c.name: result for c, result, _ in made}
    if len(done) != len(made):
        raise ValueError('duplicate clip names')
    loops = {c.name: c for c, _, _ in made}
    for c, (D, H, shift), m in made:
        c.skeleton = s
        m['joins'] = {}
        for end, (other, f) in c.joins.items():
            if other not in done:
                continue
            mine, theirs = H.copy(), done[other][1].copy()
            mine[..., 1] -= c.travel[:, None] / 100
            v, k = loops[other].speed / 100, loops[other].frames
            theirs[..., 1] -= (v * np.arange(k + 1) / FPS)[:, None]             # in the world: a loop moves on with its speed
            lead = -v * k / FPS
            long = np.concatenate([theirs[:-1] - [0, lead, 0], theirs])         # the cycle before it, so frame 0 has a past
            at = f + k
            a, b = (mine[1] - mine[0], long[at + 1] - long[at]) if end == 'start' else (mine[-1] - mine[-2], long[at] - long[at - 1])
            usual = np.linalg.norm(np.diff(long, 2, axis=0), axis=2).max(0)
            over_ = (np.linalg.norm(a - b, axis=1) - usual) * FPS
            gap = np.linalg.norm(H[0 if end == 'start' else -1] - done[other][1][f], axis=1).max()
            m['joins'][end] = {'to': other, 'gap_m': round(float(gap), 5), 'excess_m_s': round(float(max(0, over_.max())), 3), 'joint': s.names[int(over_.argmax())]}
        failures = judge(c, m)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': round(float(c.speed), 4),
                        'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': [round(float(v), 3) for v in c.travel] if np.any(c.travel) else None, 'gait': c.gait, 'direction': c.direction,
                        'turn_rate_deg_s': c.turn_rate, 'water_line_m': c.facts.get('water_line_m'), 'rise_cm': c.facts.get('rise_cm'), 'blend_s': c.facts.get('blend_s'),
                        'passage': c.facts.get('passage'), 'joins': {k: list(v) for k, v in c.joins.items()} or None,
                        'physics': None, 'solve': dict(c.facts), 'measured': m, 'failures': failures})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__head'] = q.from_matrix(D), shift, H
    return records, arrays
