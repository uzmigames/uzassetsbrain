"""Animation test set of a quadruped with back appendage chains (the rig of chain_quadruped_rig_stage.py).
System python: numpy + scipy. No Blender; the Blender side is chain_quadruped_anim_blender.py, the stage tool is
chain_quadruped_anim_stage.py.

The bands were measured on AAA games. Every clip is
authored here from the measured skeleton; no outside clip is used.

Turns are right-handed rotations in degrees about the world axes of the rest pose, carried by the parent bone
(creature toward -Y, its left +X, up +Z): X positive pitches forward (head down, jaw open, upright chain toward the
head, hanging leg backward); Y positive leans an upright bone to the creature's left; Z positive turns the head left.
A clip holds per frame the turn of every bone plus the pelvis translation. Nothing is scaled; only the pelvis
translates. The legs are solved: the ball of every foot (head of the toe bone) follows its path exactly, the last leg
bone keeps its authored pitch, and the three bones above take the smallest turns that reach it. The solve starts from
the rest pose on every frame, so a closed path gives a closed loop.

Locomotion is in place: a planted foot moves backward at exactly the declared speed. Moves that travel keep the bones in
place too; travel_cm is the distance per frame, and a planted foot is compensated by it."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy.interpolate import CubicHermiteSpline, CubicSpline, PchipInterpolator
from scipy.sparse import csr_matrix

try:
    from . import fall_quality, limb_contacts, limp_body, limp_rope, motion_continuity
    from .clip_pool import clip_pool
except ImportError:
    import fall_quality
    import limb_contacts
    import limp_body
    import limp_rope
    import motion_continuity
    from clip_pool import clip_pool

FPS = 30
LEGS = {('front', s): (('scapula', 'upperarm', 'forearm', 'wrist', 'hand', 'toe_front'), s) for s in 'lr'}
LEGS.update({('back', s): (('thigh', 'shin', 'hock', 'foot', 'toe_back'), s) for s in 'lr'})
TRUNK = ('pelvis', 'spine_01', 'spine_02', 'chest', 'neck', 'head', 'jaw')
INSIDE = 0.008                     # share of the height a leg may sink into the trunk, the head or another leg: flesh gives that much
REACH = 0.985                      # a leg never straightens past this share of its length
ROOM = (0.005, 48.0)               # a leg passes the body this share of the height away, elbow or knee turned out up to these degrees
WIDE = 90                          # percentile of the distance of its skin that a trunk bone is given as a radius in a fall
KNEE = 70                          # degrees a knee folds in a fall: past them the calf is inside the haunch
SPACE = 'space'
TAKES_CAGE = True                  # its Skeleton takes the rigid ribs of the dump as the last part of the mesh
BLENDS = [*(b for side in ('left', 'right') for b in (             # the changes animbp_graph.py makes between clips that do not join:
              ('idle', f'turn_{side}', 0.2), (f'turn_{side}', 'idle', 0.2),                   # from, to, seconds of its Dead Blending
              ('walk', f'walk_turn_{side}', SPACE), (f'walk_turn_{side}', 'walk', SPACE),
              ('run', f'run_turn_{side}', SPACE), (f'run_turn_{side}', 'run', SPACE),
              ('swim_forward', f'swim_turn_{side}', SPACE), (f'swim_turn_{side}', 'swim_forward', SPACE))),
          ('idle', 'walk_backward', 0.3), ('walk_backward', 'idle', 0.3), ('walk_backward', 'walk_start', 0.3),
          ('idle', 'swim_idle', 0.3), ('swim_idle', 'idle', 0.3), ('walk', 'swim_forward', 0.3), ('swim_forward', 'walk', 0.3),
          ('swim_idle', 'swim_forward', SPACE), ('swim_forward', 'swim_idle', SPACE),
          ('jump_start', 'jump_loop', 0.2), ('jump_loop', 'jump_land', 0.2),
          *(('idle', c, 0.2) for c in ('attack_lash', 'attack_bite', 'flinch_front', 'flinch_back', 'flinch_left', 'flinch_right', 'hit_reaction'))]
BANDS = {'walk': {'cycle_s': (0.6, 2.0), 'duty': (0.52, 0.66)}, 'run': {'cycle_s': (0.5, 1.4), 'duty': (0.41, 0.57)},
         'turn': {'cycle_s': (0.5, 1.4), 'duty': (0.5, 0.8)}, 'swim': {'cycle_s': (0.8, 2.5)}}


def turn(x=0.0, y=0.0, z=0.0):
    """Rotation matrices (..., 3, 3) of Rz Ry Rx; angles in degrees, broadcast together."""
    x, y, z = np.broadcast_arrays(*(np.radians(np.asarray(a, float)) for a in (x, y, z)))
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    return np.stack([np.stack([cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx], -1),
                     np.stack([sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx], -1),
                     np.stack([-sy, cy * sx, cy * cx], -1)], -2)


def keys(t, *points):
    """Smooth curve through (time, value) points with flat tangents; constant outside. t is 0..1."""
    t = np.asarray(t, float)
    ts, vs = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
    i = np.clip(np.searchsorted(ts, t, 'right') - 1, 0, len(ts) - 2)
    u = np.clip((t - ts[i]) / np.maximum(ts[i + 1] - ts[i], 1e-9), 0, 1)
    return vs[i] + (vs[i + 1] - vs[i]) * u * u * (3 - 2 * u)


def flow(t, *points):
    """Curve through (time, value) points that keeps its speed through the points on the way and is flat only where the
    movement turns and at both ends. keys() stops at every point: right for a hold, stiff for a blow or a fall."""
    ts, vs = np.array([p[0] for p in points], float), np.array([p[1] for p in points], float)
    slope = PchipInterpolator(ts, vs).derivative()(ts)
    slope[0] = slope[-1] = 0.0
    return CubicHermiteSpline(ts, vs, slope)(np.clip(np.asarray(t, float), ts[0], ts[-1]))


def ring(c, at, hz, decay, fade=0.25):
    """The answer of a body to a blow at sample time at (0..1): off at once, peak 1 a quarter period later, back through
    zero, a smaller swing the other way, still by the end. hz: swings per second; decay: 1/s."""
    def wave(s):                                               # a mass does not start at full speed: 40 ms to get going
        return np.exp(-decay * s) * np.sin(2 * np.pi * hz * s) * (1 - np.exp(-s / 0.04))
    peak = wave(np.linspace(0, 0.5 / hz, 400)).max()
    return wave(np.maximum(c.t - at, 0.0) * c.frames / FPS) / peak * keys(c.t, (0, 1), (1 - fade, 1), (1, 0))


class Skeleton:
    """bones: {name: {'head', 'tail', 'parent', 'deform'}} in parent-first order, metres."""

    def __init__(self, bones, mesh=None):
        self.names = list(bones)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.parent = [self.index[b['parent']] if b['parent'] else -1 for b in bones.values()]
        if any(p >= i for i, p in enumerate(self.parent)):
            raise ValueError('bones must be listed parent first')
        self.head = np.array([b['head'] for b in bones.values()], float)
        self.tail = np.array([b['tail'] for b in bones.values()], float)
        chains = sorted({n.rsplit('_', 1)[0] for n in self.names if n.startswith('chain_') and n[-2:].isdigit()})
        rows = sorted({c.split('_')[1] for c in chains})
        self.chains = [{'name': c, 'row': rows.index(c.split('_')[1]), 'side': {'l': 1, 'r': -1, 'c': 0}[c.split('_')[2]],
                        'bones': sorted(n for n in self.names if n.startswith(c + '_') and n[-2:].isdigit())} for c in chains]
        self.rows = len(rows)
        self.legs = {}
        for key, (stems, side) in LEGS.items():
            ids = [self.index[f'{stem}_{side}'] for stem in stems]
            solved, foot, toe = ids[-5:-2], ids[-2], ids[-1]
            joints = [self.head[i] for i in solved] + [self.head[foot]]
            self.legs[key] = {'solved': solved, 'foot': foot, 'toe': toe, 'ball': self.head[toe].copy(),
                              'v': np.diff(np.array(joints), axis=0), 'side': 1 if side == 'l' else -1,
                              'blade': ids[0] if key[0] == 'front' else None, 'near': None,
                              # the way round the line from the top to the paw that takes the elbow, behind it, or the knee, before it, outward
                              'outward': (1 if side == 'l' else -1) * (1 if key[0] == 'front' else -1),
                              'toe_length': float(np.linalg.norm(self.tail[toe] - self.head[toe])),
                              # the way the leg folds in the air: elbow forward and paw back, knee forward and hock up
                              'fold': (10.0, -34.0, 30.0, 0.0) if key[0] == 'front' else (-16.0, 34.0, -24.0, 0.0)}
            self.legs[key]['length'] = float(np.linalg.norm(self.legs[key]['v'], axis=1).sum())
        self.height = float(self.tail[:, 2].max())
        self.mesh = None
        if mesh is not None:
            V, T, rows_, cols, vals, groups, *cage = mesh         # cage: (n,) bool, the rigid vertices of the ribs
            cols = np.array([self.index[g] for g in groups])[cols]
            W = csr_matrix((vals, (rows_, cols)), shape=(len(V), len(self.names)))
            self.mesh = {'V': np.asarray(V, float), 'T': np.asarray(T), 'W': W,
                         'owner': np.asarray(W.argmax(1)).ravel(),
                         'cage': np.asarray(cage[0], bool) if cage and cage[0] is not None and np.any(cage[0]) else None}
            if self.mesh['cage'] is not None:
                self.keep_clear()

    def keep_clear(self):
        """What the legs go round. Of each leg a spread of skin points of its long bones and their weights (the bones of the
        leg, then all others); the ribs, the neck and the head for a foreleg, the belly for a hind leg, each as half-spaces
        in the rest frame of its bone, with the depth every point may have (what the rest pose has)."""
        V, W, owner = (self.mesh[k] for k in ('V', 'W', 'owner'))
        i = np.arange(120) + 0.5
        z, a = 1 - 2 * i / len(i), np.pi * (1 + 5 ** 0.5) * i
        away = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
        of = lambda *names: np.isin(owner, [self.index[b] for b in names])
        around = {'front': [('chest', self.mesh['cage']), ('neck', of('neck')), ('head', of('head', 'jaw'))],
                  'back': [('pelvis', of('pelvis', 'spine_01'))]}
        for key, leg in self.legs.items():
            own = np.flatnonzero(np.isin(owner, leg['solved'][1:]))
            if not len(own):
                continue
            _, first = np.unique(np.floor(V[own] / (0.02 * self.height)).astype(int), axis=0, return_index=True)
            own = own[first]                                       # one point in every cell of 2 % of the height
            facing = away[away[:, 0] * leg['side'] > -0.3]         # it goes round its own side, not through to the other
            walls = []
            for bone, body in around[key[0]]:
                if body.any() and self.index[bone] < leg['solved'][0]:
                    far = (facing @ V[body].T).max(1)
                    walls.append((self.index[bone], facing, far, np.maximum((far - V[own] @ facing.T).min(1), -ROOM[0] * self.height)))
            leg['near'] = {'points': V[own], 'weights': W[own][:, leg['solved']].toarray(), 'walls': walls}

    def contacts(self):
        """The measure of what is inside what, for the free part of each leg (below the elbow or the knee)."""
        if not hasattr(self, '_contacts'):
            m = self.mesh
            limbs = {f'{key[0]}_{key[1]}': [f'{stem}_{key[1]}' for stem in stems[-4:]] for key, (stems, _) in LEGS.items()}
            self._contacts = limb_contacts.Contacts(m['V'], m['T'], np.array(self.names)[m['owner']], limbs,
                                                    {'trunk': TRUNK[:4], 'head': TRUNK[4:]}, m['cage'])
        return self._contacts

    def verts(self, names):
        """Vertices whose strongest bone is one of names."""
        return np.flatnonzero(np.isin(self.mesh['owner'], [self.index[n] for n in names]))


@dataclass
class Clip:
    name: str
    frames: int                                  # intervals; the clip has frames + 1 samples, the last one included
    loop: bool
    skeleton: Skeleton
    rot: dict = field(default_factory=dict)      # bone -> (samples, 3) degrees
    move: np.ndarray = None                      # pelvis translation, metres
    ball: dict = field(default_factory=dict)     # leg -> (samples, 3) offset of the ball from rest, metres
    pitch: dict = field(default_factory=dict)    # leg -> (samples,) pitch of the last leg bone, degrees
    fold: dict = field(default_factory=dict)     # leg -> (samples,) 0..1, how much the leg folds in the air
    planted: dict = field(default_factory=dict)  # leg -> (samples,) bool, the authored contact
    roll: dict = field(default_factory=dict)     # leg -> (samples,) side turn (world Y) of the paw, degrees
    speed: float = 0.0                           # declared speed, cm/s (negative: backward)
    travel: np.ndarray = None                    # cm per sample
    markers: list = field(default_factory=list)
    yaw: dict = field(default_factory=dict)      # leg -> (samples,) turn of the paw about the vertical, degrees
    gait: str = None                             # band family of a cycle (BANDS); None: the clip name
    turn_rate: float = 0.0                       # declared turn of the actor, deg/s, positive to its left
    direction: str = None                        # forward, backward, left, right: for the engine's blend spaces
    water_line: float = None                     # swim: height of the water surface above the rest ground, metres
    joins: dict = field(default_factory=dict)    # 'start'/'end' -> (clip, sample) whose pose this one must meet
    facts: dict = field(default_factory=dict)    # extra numbers of the clip record
    short: dict = field(default_factory=dict)    # leg -> (samples,) metres the paw misses its place by, set by evaluate
    bias: dict = field(default_factory=dict)     # leg -> (samples, 4) degrees: the bend the leg solve starts from
    out: dict = field(default_factory=dict)      # leg -> (samples,) degrees: the elbow or knee turned away from the body, the paw in place
    given: dict = field(default_factory=dict)    # leg -> ((samples,) share, (samples, 5, 3, 3) turns of its bones) in place of the solve
    physics: tuple = None                        # (first, last sample, {bone id: world turns}): there these bones are given

    def __post_init__(self):
        n = self.frames + 1
        self.t = np.linspace(0, 1, n)
        self.move = np.zeros((n, 3))
        self.travel = np.zeros(n)
        for leg in self.skeleton.legs:
            self.ball[leg] = np.zeros((n, 3))
            self.pitch[leg] = np.zeros(n)
            self.fold[leg] = np.zeros(n)
            self.out[leg] = np.zeros(n)
            self.planted[leg] = np.ones(n, bool)
            self.roll[leg] = np.zeros(n)
            self.yaw[leg] = np.zeros(n)
            self.bias[leg] = np.zeros((n, 4))

    def add(self, bone, x=0.0, y=0.0, z=0.0):
        r = self.rot.setdefault(bone, np.zeros((self.frames + 1, 3)))
        for axis, value in enumerate((x, y, z)):
            r[:, axis] += value

    def chain(self, c, x=0.0, y=0.0):
        """x, y: functions of the bone's place along the chain (0 base .. 1 tip) and its index, or numbers."""
        n = len(c['bones'])
        for k, bone in enumerate(c['bones']):
            u = k / max(n - 1, 1)
            self.add(bone, *(v(u, k) if callable(v) else v for v in (x, y)))

    def mark(self, name, at):
        self.markers.append({'name': name, 'frame': int(round(at * self.frames))})


def solve_leg(leg, parent_rot, hip, target, fold, bias=0.0):
    """Turns (samples, 3 bones, 3, 3) of the three solved bones so that the end of the third reaches target."""
    v = leg['v']
    u = np.einsum('fji,fj->fi', parent_rot, target - hip)
    far = np.linalg.norm(u, axis=1)
    limit = REACH * leg['length']
    clamped = far > limit
    u = u * np.where(clamped, limit / np.maximum(far, 1e-9), 1.0)[:, None]
    n = len(u)
    mobility = np.array([1.0, 1.0, 0.8, 0.7])                # three pitches, then the sideways lean of the top bone
    want = np.outer(fold, np.radians(leg['fold'])) + np.radians(bias)

    def place(q):
        d = np.degrees(q)
        a, b, c = turn(d[:, 0], d[:, 3]), turn(d[:, 1]), turn(d[:, 2])
        return np.einsum('fij,fj->fi', a, v[0] + np.einsum('fij,fj->fi', b, v[1] + np.einsum('fij,j->fi', c, v[2]))), (a, b, c)

    q = want.copy()
    for _ in range(60):
        p, _turns = place(q)
        J = np.empty((n, 3, 4))
        for k in range(4):
            step = q.copy()
            step[:, k] += 1e-5
            J[:, :, k] = (place(step)[0] - p) / 1e-5
        JW = J * mobility
        A = np.einsum('fik,fjk->fij', JW, J) + 1e-9 * np.eye(3)
        pinv = np.einsum('k,fik,fij->fkj', mobility, J, np.linalg.inv(A))
        back = 0.5 * (want - q)
        dq = np.einsum('fkj,fj->fk', pinv, u - p - np.einsum('fik,fk->fi', J, back)) + back
        size = np.abs(dq).max(1, keepdims=True)
        dq *= np.minimum(1.0, 0.35 / np.maximum(size, 1e-9))
        q = q + dq
    p, (a, b, c) = place(q)
    return np.stack([a, b, c], 1), clamped, np.linalg.norm(p - u, axis=1)


def between(A, B, w):
    """The rotation at share w of the way from A to B, (..., 3, 3)."""
    w = np.asarray(w, float)[..., None]
    return A @ limp_body.exp_map(limp_body.log_map(np.swapaxes(A, -1, -2) @ B) * w)


def elbow_out(s, leg, G, H, parent, line, turns):
    """Degrees (samples,) by which the leg turns about the line from its top to its paw, the elbow or the knee outward, so
    that its skin passes the body outside. A function of the pose alone: two clips that meet in a pose meet in this too."""
    near, body, top = leg['near'], near_body(s, leg), H[:, leg['solved'][0]]
    held = 1 - near['weights'].sum(1)                              # the share that stays with the body
    a = held[:, None] * (np.einsum('fij,nj->fni', G[:, body], near['points'] - s.head[body]) + (H[:, body] - top)[:, None])
    p, R, at = np.zeros_like(a), G[:, parent], np.zeros_like(top)
    for k, bone in enumerate(leg['solved']):
        if k:
            at = at + np.einsum('fij,j->fi', R, s.head[bone] - s.head[leg['solved'][k - 1]])
        R = R @ turns[:, k]
        p += near['weights'][:, k, None] * (at[:, None] + np.einsum('fij,nj->fni', R, near['points'] - s.head[bone]))
    out, sides = np.zeros(len(H)), []
    for bone, away, far, deep in near['walls']:
        n = np.einsum('kj,fij->fik', away, G[:, bone])             # the half-spaces as they stand, and how far in a point is
        wall = far - away @ s.head[bone] - np.einsum('fik,fi->fk', n, top - H[:, bone])
        sides.append((n, wall, deep, ((wall[:, None] - (a + p) @ n).min(2) - deep).max(1)))
    busy = np.flatnonzero(np.max([lack for *_, lack in sides], axis=0) > 0)
    if not len(busy):
        return out
    a, p, line = a[busy], p[busy], line[busy]
    along = np.einsum('fni,fi->fn', p, line)[..., None] * line[:, None]
    parts = a + along, p - along, np.cross(line[:, None], p) * leg['outward']
    angles = np.radians(np.linspace(0, ROOM[1], 17))
    lack = np.full((len(busy), len(angles)), -np.inf)
    for n, wall, deep, _ in sides:
        a, b, c = (x @ n[busy] for x in parts)
        a = wall[busy, None] - a
        lack = np.maximum(lack, np.stack([((a - b * np.cos(t) - c * np.sin(t)).min(2) - deep).max(1) for t in angles], 1))
    enough = np.maximum(lack.min(1) + 0.002 * s.height, 0)         # where it cannot pass free, no further than it helps
    first = (lack <= enough[:, None]).argmax(1)
    f = np.arange(len(first))
    before, now = lack[f, np.maximum(first - 1, 0)], lack[f, first]
    out[busy] = ROOM[1] / 16 * np.where(first > 0, first - 1 + (before - enough) / np.maximum(before - now, 1e-12), 0.0)
    return out


def near_body(s, leg):
    return s.index['chest' if leg['blade'] is not None else 'pelvis']


def evaluate(clip):
    """Forward pass with the leg solve. Returns turns D (samples, bones, 3, 3), world turns G, heads H, log."""
    s = clip.skeleton
    n, nb = clip.frames + 1, len(s.names)
    D = np.tile(np.eye(3), (n, nb, 1, 1))
    for bone, r in clip.rot.items():
        D[:, s.index[bone]] = turn(r[:, 0], r[:, 1], r[:, 2])
    G, H = np.empty((n, nb, 3, 3)), np.empty((n, nb, 3))
    leg_of = {leg['solved'][0]: key for key, leg in s.legs.items()}
    pelvis = s.index['pelvis']
    trunk = {s.index[b] for b in TRUNK}
    log = {'reach_clamped_frames': {}, 'leg_error_mm': 0.0}
    for b in range(nb):
        p = s.parent[b]
        if p < 0:
            G[:, b], H[:, b] = D[:, b], s.head[b]
            continue
        H[:, b] = H[:, p] + np.einsum('fij,j->fi', G[:, p], s.head[b] - s.head[p])
        if b == pelvis:
            H[:, b] += clip.move
        if b in leg_of:
            key = leg_of[b]
            leg = s.legs[key]
            foot_turn = turn(clip.pitch[key], clip.roll[key], clip.yaw[key])
            ball = leg['ball'] + clip.ball[key]
            target = ball - np.einsum('fij,j->fi', foot_turn, leg['ball'] - s.head[leg['foot']])
            turns, clamped, error = solve_leg(leg, G[:, p], H[:, b], target, clip.fold[key], clip.bias[key])
            line = unit(target - H[:, b])
            away = clip.out[key] + (elbow_out(s, leg, G, H, p, line, turns) if leg['near'] else 0.0)
            if np.any(away):
                line = np.einsum('fji,fj->fi', G[:, p], line)
                turns[:, 0] = limp_body.exp_map(np.radians(away * leg['outward'])[:, None] * line) @ turns[:, 0]
            clip.short[key] = np.maximum(np.linalg.norm(target - H[:, b], axis=1) - REACH * leg['length'], 0)
            for k, bone in enumerate(leg['solved']):
                D[:, bone] = turns[:, k]
            top = np.einsum('fij,fjk,fkl,flm->fim', G[:, p], turns[:, 0], turns[:, 1], turns[:, 2])
            D[:, leg['foot']] = np.einsum('fji,fjk->fik', top, foot_turn)
            # the toes hang as far as the ball has left the ground, never through it
            room = np.degrees(np.arcsin(np.clip(clip.ball[key][:, 2] / leg['toe_length'], 0, 1)))
            toe = turn(np.where(clip.planted[key], 0.0, np.minimum(0.6 * clip.pitch[key], room)), clip.roll[key], clip.yaw[key])
            D[:, leg['toe']] = np.einsum('fji,fjk->fik', foot_turn, toe)
            if key in clip.given:
                share, turns = clip.given[key]
                bones = [*leg['solved'], leg['foot'], leg['toe']]
                D[:, bones] = between(D[:, bones], turns, share[:, None])
                clamped &= share <= 0
                clip.short[key] = np.where(share > 0, 0.0, clip.short[key])
            if clip.physics:
                clamped[clip.physics[0]:clip.physics[1] + 1] = False
                clip.short[key][clip.physics[0]:clip.physics[1] + 1] = 0.0
            if clamped.any():
                log['reach_clamped_frames']['_'.join(key)] = int(clamped.sum())
            log['leg_error_mm'] = max(log['leg_error_mm'], float(error.max() * 1000))
        G[:, b] = np.einsum('fij,fjk->fik', G[:, p], D[:, b])
        if clip.physics and b in clip.physics[2]:
            first, last, given = clip.physics
            G[first:last + 1, b] = given[b][first:last + 1]
            for k in range(1, 5):                              # four samples from the simulated bend to the solved one
                if last + k < n and b not in trunk:
                    G[last + k, b] = between(given[b][last], G[last + k, b], k / 5)
            D[first:last + 5, b] = np.einsum('fji,fjk->fik', G[first:last + 5, p], G[first:last + 5, b])
    log['leg_error_mm'] = round(log['leg_error_mm'], 3)
    return D, G, H, log


def skin(s, G, H, frame, verts=None):
    """Vertices of one sample under linear blend skinning."""
    m = s.mesh
    V = m['V'] if verts is None else m['V'][verts]
    W = m['W'] if verts is None else m['W'][verts]
    offset = H[frame] - np.einsum('bij,bj->bi', G[frame], s.head)
    M = np.asarray(W @ np.concatenate([G[frame].reshape(len(s.names), 9), offset], 1))
    return np.einsum('nij,nj->ni', M[:, :9].reshape(-1, 3, 3), V) + M[:, 9:]


# ---- secondary motion --------------------------------------------------------------------------------------------

def swing_between(a, b):
    """Rotations (..., 3, 3) of the smallest turn from unit vectors a to unit vectors b."""
    v = np.cross(a, b)
    w = (a * b).sum(-1)[..., None, None]
    K = np.zeros(v.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -v[..., 2], v[..., 1], -v[..., 0]
    K -= np.swapaxes(K, -1, -2)
    return np.eye(3) + K + K @ K / np.maximum(1 + w, 1e-6)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def euler_of(R):
    """The angles in degrees (samples, 3) that turn() takes, continuous along the samples."""
    e = np.stack([np.arctan2(R[:, 2, 1], R[:, 2, 2]), -np.arcsin(np.clip(R[:, 2, 0], -1, 1)), np.arctan2(R[:, 1, 0], R[:, 0, 0])], -1)
    return np.degrees(np.unwrap(e, axis=0))


def body_capsules(s, H, G):
    """The trunk as capsules (segments per sample, radius): what the chains may not pass through."""
    names = [n for n in TRUNK[:-1]]
    a = H[:, [s.index[n] for n in names]]
    tails = s.tail[[s.index[n] for n in names]] - s.head[[s.index[n] for n in names]]
    b = a + np.einsum('fbij,bj->fbi', G[:, [s.index[n] for n in names]], tails)
    radius = []
    for n in names:
        i, r = s.index[n], 0.05 * s.height
        if s.mesh is not None and len(own := s.verts((n,))):
            axis = unit(s.tail[i] - s.head[i])
            d = s.mesh['V'][own] - s.head[i]
            r = float(np.percentile(np.linalg.norm(d - np.outer(d @ axis, axis), axis=1), 50))
        radius.append(r)
    return a, b, np.array(radius)


def follow_through(c, hz=(4.5, 1.6), damp=0.4, limp=0.0, ends=(0.0, 0.22), carry=None, mass=1.0, bend=38.0, steps=16):
    """The chains get mass: every bone of a chain is a damped pendulum that springs back to its authored direction,
    softer from the base to the tip (hz), carried by the bend of the bone before it and thrown by the acceleration of
    the chain's root, so a chain lags, whips, overshoots and settles by itself; it lies on the ground and slides off
    the trunk. limp (0..1, number or per sample): the springs let go and gravity takes over. ends: shares of the clip
    over which the authored pose is blended back at its start and end (a clip that joins another). carry: (samples, 3)
    metres the game moves the actor, on top of travel. mass: how strongly the root's acceleration throws the chain.
    A loop is run until it repeats. The result is written back as the turns of the chain bones."""
    s, n = c.skeleton, c.frames + 1
    _, G, H, _ = evaluate(c)
    offset = np.zeros((n, 3))
    offset[:, 1] -= c.travel / 100
    if carry is not None:
        offset += carry
    limp = np.broadcast_to(np.asarray(limp, float), (n,))
    loops = 4 if c.loop else 1
    total = c.frames * loops * steps
    dt = 1.0 / FPS / steps
    at = np.arange(total + 1) / steps
    span = np.arange(c.frames * loops + 1)
    tile = lambda v: v if loops == 1 else np.concatenate([v[:-1]] * loops + [v[-1:]])
    fine = lambda v: PchipInterpolator(span, tile(v), axis=0)(at)
    slack = fine(limp)
    capA, capB, capR = body_capsules(s, H, G)
    capA, capB = fine(capA), fine(capB)
    weight = keys(c.t, (0, 0 if ends[0] else 1), (max(ends[0], 1e-6), 1), (max(1 - ends[1], ends[0] + 2e-6), 1),
                  (1 + 1e-6, 0 if ends[1] else 1))
    if ends[1]:
        weight[-1] = 0.0
    for count in sorted({len(ch['bones']) for ch in s.chains}):
        group = [ch for ch in s.chains if len(ch['bones']) == count]
        ids = np.array([[s.index[b] for b in ch['bones']] for ch in group])
        pick = np.arange(len(group))
        tails = np.einsum('fcij,cj->fci', G[:, ids[:, -1]], s.tail[ids[:, -1]] - s.head[ids[:, -1]])
        P = np.concatenate([H[:, ids], (H[:, ids[:, -1]] + tails)[:, :, None]], 2)          # samples, chains, points
        length = np.linalg.norm(np.diff(P[0], axis=1), axis=-1)
        want = unit(np.diff(P, axis=2))
        aim, root = unit(fine(want)), fine(P[:, :, 0])
        smooth = CubicSpline(span, tile(P[:, :, 0]), axis=0, bc_type='periodic' if c.loop else 'clamped')
        push = (smooth(at, 2) + (0 if loops > 1 else CubicSpline(span, offset, axis=0, bc_type='clamped')(at, 2)[:, None])) * FPS ** 2
        u = np.linspace(0, 1, count)
        omega = 2 * np.pi * hz[0] * (hz[1] / hz[0]) ** u
        size = 0.016 * s.height * (1 - 0.55 * np.linspace(0, 1, count + 1))
        arm = 0.6 * length.sum(1)[:, None]
        d, v = aim[0].copy(), np.zeros_like(aim[0])
        out = np.empty((total + 1,) + d.shape)
        out[0] = d
        limit = np.radians(bend)
        for k in range(1, total + 1):
            hold = 1 - slack[k]
            throw = (-mass * push[k] - np.array([0, 0, 9.81 * slack[k]])) / arm
            drive = (aim[k] - aim[k - 1]) / dt
            new = np.empty_like(d)
            place = root[k]
            turned = np.tile(np.eye(3), (len(group), 1, 1))
            for i in range(count):
                stiff = omega[i] * (0.15 + 0.85 * hold)
                target = np.einsum('cij,cj->ci', turned, aim[k, :, i])
                f = throw - (throw * d[:, i]).sum(-1, keepdims=True) * d[:, i]
                acc = stiff ** 2 * (target - d[:, i]) - 2 * (damp + 0.3 * slack[k]) * stiff * (v[:, i] - 0.6 * hold * drive[:, i]) + f
                v[:, i] += acc * dt
                e = unit(d[:, i] + v[:, i] * dt)
                cos_ = np.clip((e * target).sum(-1), -1, 1)
                room = limit * (0.4 if i == 0 else 1.0)
                over = np.arccos(cos_) > room
                if over.any():                                     # joint limit
                    side = unit(e - target * cos_[:, None])
                    e = np.where(over[:, None], target * np.cos(room) + side * np.sin(room), e)
                L = length[:, i, None]
                if i >= 2:                                         # off the trunk
                    p = (place + e * L)[:, None]
                    a, ab = capA[k][None], (capB[k] - capA[k])[None]
                    w = np.clip(((p - a) * ab).sum(-1) / np.maximum((ab ** 2).sum(-1), 1e-12), 0, 1)[..., None]
                    gap = p - (a + w * ab)
                    far = np.linalg.norm(gap, axis=-1)
                    deep = np.maximum(capR[None] + size[i + 1] - far, 0)
                    best = deep.argmax(1)
                    if deep.max() > 0:
                        out_ = gap[pick, best] / np.maximum(far[pick, best], 1e-9)[:, None] * deep[pick, best][:, None]
                        e = unit(e * L + np.clip(out_, -0.25 * L, 0.25 * L))
                floor = np.clip((size[i + 1] - place[:, 2]) / L[:, 0], -0.999, 0.999)
                low = e[:, 2] < floor
                if low.any():                                      # on the ground
                    flat = unit(e * [1, 1, 0]) * np.sqrt(1 - floor ** 2)[:, None]
                    flat[:, 2] = floor
                    e = np.where(low[:, None], flat, e)
                v[:, i] = np.clip((e - d[:, i]) / dt, -45, 45) * np.where(low, np.exp(-12 * dt), 1.0)[:, None]
                new[:, i] = e
                turned = swing_between(target, e) @ turned if hold > 0 else turned
                place = place + e * L
            d = new
            out[k] = d
        got = out[::steps][-n:]
        if c.loop:                                                 # the last period repeats to a hair: close it exactly
            got = unit(got + np.linspace(0, 1, n)[:, None, None, None] * (got[0] - got[-1])[None])
            got[-1] = got[0]
        got = unit(want + weight[:, None, None, None] * (got - want))
        part = np.flatnonzero((weight > 0) & (weight < 1))         # half simulated, half authored: keep it off the ground too
        spot = P[part, :, 0]
        for i in range(count):
            L = length[None, :, i]
            floor = np.clip((size[i + 1] - spot[..., 2]) / L, -0.999, 0.999)
            e = got[part, :, i]
            flat = unit(e * [1, 1, 0]) * np.sqrt(1 - floor ** 2)[..., None]
            flat[..., 2] = floor
            e = np.where((e[..., 2] < floor)[..., None], flat, e)
            got[part, :, i] = e
            spot = spot + e * L[..., None]
        turns = np.einsum('fckij,fckjl->fckil', swing_between(want, got), G[:, ids])
        for j, ch in enumerate(group):
            above = G[:, s.parent[ids[j, 0]]]
            for k, bone in enumerate(ch['bones']):
                c.rot[bone] = euler_of(np.einsum('fji,fjk->fik', above, turns[:, j, k]))
                above = turns[:, j, k]
    return c


def drape(c, limp, hz=(3.6, 1.6), slack=0.4, ends=(0.0, 0.2), limit=42.0, root=34.0, damp=0.7):
    """The chains as ropes (limp_rope.py) for the clips in which they go limp: held to their authored pose by the muscles
    (hz, base and tip) where limp is 0, dead weight on the skin of the body and on the ground where it is 1; slack: the
    pull, in Hz, that is left toward the authored bend, the curl a loose chain keeps. limp: per sample, or per sample
    and chain. ends as in follow_through. A loop runs twice and keeps the second round."""
    s, n = c.skeleton, c.frames + 1
    _, G, H, _ = evaluate(c)
    offset = np.zeros((n, 3))
    offset[:, 1] -= c.travel / 100
    limp = np.broadcast_to(np.asarray(limp, float).reshape(n, -1), (n, len(s.chains)))
    rounds = 2 if c.loop else 1
    tile = lambda v: v if rounds == 1 else np.concatenate([v[:-1]] * rounds + [v[-1:]])
    weight = keys(c.t, (0, 0 if ends[0] else 1), (max(ends[0], 1e-6), 1), (max(1 - ends[1], ends[0] + 2e-6), 1), (1 + 1e-6, 0 if ends[1] else 1))
    if ends[1]:
        weight[-1] = 0.0
    body = None
    if s.mesh is not None:
        ids, look = limp_rope.shell(s, s.chains)
        own = s.mesh['owner'][ids]
        body = (tile(np.stack([skin(s, G, H, f, ids) for f in range(n)]) + offset[:, None]), tile(np.einsum('fnij,nj->fni', G[:, own], look)))
    for count in sorted({len(ch['bones']) for ch in s.chains}):
        some = [k for k, ch in enumerate(s.chains) if len(ch['bones']) == count]
        group, loose = [s.chains[k] for k in some], limp[:, some]
        ids = np.array([[s.index[b] for b in ch['bones']] for ch in group])
        tips = H[:, ids[:, -1]] + np.einsum('fcij,cj->fci', G[:, ids[:, -1]], s.tail[ids[:, -1]] - s.head[ids[:, -1]])
        P = np.concatenate([H[:, ids], tips[:, :, None]], 2) + offset[:, None, None]
        want = unit(np.diff(P, axis=2))
        u = np.linspace(0, 1, count)
        stiff = (1 - loose)[:, :, None] * (hz[0] * (hz[1] / hz[0]) ** u) + loose[:, :, None] * slack
        got = limp_rope.simulate(tile(P), np.linalg.norm(np.diff(P[0], axis=1), axis=-1), np.array([limp_rope.thickness(s, ch) for ch in group]),
                                 tile(stiff), tile(loose), body, limit=limit, root=root, damp=damp)[-n:]
        if c.loop:
            got = unit(got + np.linspace(0, 1, n)[:, None, None, None] * (got[0] - got[-1])[None])
            got[-1] = got[0]
        got = unit(want + weight[:, None, None, None] * (got - want))
        for j, ch in enumerate(group):                             # the turn is handed down the chain: no bone is wrung
            above, carried = G[:, s.parent[ids[j, 0]]], np.tile(np.eye(3), (n, 1, 1))
            for k, bone in enumerate(ch['bones']):
                target = np.einsum('fij,fj->fi', carried, want[:, j, k])
                carried = limp_rope.swing(target, got[:, j, k]) @ carried
                now = carried @ G[:, ids[j, k]]
                c.rot[bone] = euler_of(np.einsum('fji,fjk->fik', above, now))
                above = now
    return c


def hang(c, key, w, loose, pitch=0.0):
    """Carry a paw with the body instead of the ground: w (0..1, per sample) moves its ball from the authored place to
    loose (metres, (3,) or (samples, 3)) below the top of the leg, in the frame of the bone the leg hangs from. Call it
    when the body is authored."""
    s = c.skeleton
    leg = s.legs[key]
    _, G, H, _ = evaluate(c)
    top = leg['solved'][0]
    at = H[:, top] + np.einsum('fij,fj->fi', G[:, s.parent[top]], np.broadcast_to(np.asarray(loose, float), (c.frames + 1, 3)))
    w = np.broadcast_to(np.asarray(w, float), c.t.shape)
    c.ball[key] += (at - leg['ball'] - c.ball[key]) * w[:, None]
    c.pitch[key] += (pitch - c.pitch[key]) * w
    c.planted[key] = c.planted[key] & (w <= 1e-6)


# ---- shared layers -----------------------------------------------------------------------------------------------

def stance(clip):
    """The pose every clip starts from: mouth a little open, chains lifted toward vertical (OCC-0001)."""
    clip.add('jaw', x=7)
    clip.add('neck', x=-3)
    clip.add('head', x=3)
    for c in clip.skeleton.chains:
        clip.chain(c, x=lambda u, k, r=c['row']: 0.8 + 0.5 * r)


def sway(clip, cycles, amp, lag=0.8, side=0.85, phase=0.0, fine=0.35, env=1.0):
    """Tentacle writhe: a wave that travels from the base to the tip of every chain, about one wavelength along it, so the chain
    bends in an S instead of swinging like a rod; a finer wave at twice the rate on top; the side turn a quarter period
    behind the pitch turn, so the bend rotates around the chain. Whole cycles, so a loop closes. env: 0..1 per sample
    (or a number) scaling the writhe over the clip."""
    for c in clip.skeleton.chains:
        own = phase + 2.1 * c['row'] + (0.9 if c['side'] < 0 else 0.0)

        def wave(u, k, q):
            w = 2 * np.pi * cycles * clip.t
            return amp * env * (0.3 + 0.7 * u) * (np.sin(w - lag * k - q) + fine * np.sin(2 * w - 1.6 * lag * k - 1.7 * q))
        clip.chain(c, x=lambda u, k, q=own: wave(u, k, q), y=lambda u, k, q=own: side * wave(u, k, q + 0.5 * np.pi))


def settle(clip, *points):
    """Envelope 0..1 over the clip."""
    return keys(clip.t, *points)


def idle(s):
    """Loose idle: the weight rolls from one side to the other once per loop, the roll travels up the
    spine to the head with a lag per bone, the head tilts and looks around, two breaths per loop, a snarl twitch."""
    c = Clip('idle', 120, True, s)
    stance(c)
    sway(c, 1, 14.0)
    sway(c, 3, 4.0, phase=1.1, fine=0.0)
    w = 2 * np.pi * c.t
    h = s.height
    shift = np.sin(w)
    breath = np.sin(2 * w)
    c.move[:, 0] = 0.03 * h * shift
    c.move[:, 1] = 0.006 * h * np.sin(w + 1.0)
    c.move[:, 2] = -0.005 * h * (1 - np.cos(2 * w)) / 2 - 0.006 * h * np.sin(w) ** 2
    c.add('pelvis', y=4.5 * np.sin(w + 0.4), z=3.5 * np.sin(w - 0.3))
    c.add('spine_01', y=-1.0 * np.sin(w), z=-2.0 * np.sin(w - 0.6))
    c.add('spine_02', x=1.0 * breath, y=-1.2 * np.sin(w - 0.5), z=-2.5 * np.sin(w - 1.0))
    c.add('chest', x=-2.2 * breath, y=-3.0 * np.sin(w - 0.9), z=-4.0 * np.sin(w - 1.4))
    c.add('neck', x=3.0 * np.sin(w + 0.8) + 1.5 * np.sin(2 * w - 1.2), y=2.0 * np.sin(w - 1.6), z=5.0 * np.sin(w - 2.0))
    c.add('head', x=-2.0 * np.sin(w + 0.6) + 2.0 * np.sin(3 * w), y=8.0 * np.sin(w - 2.4), z=10.0 * np.sin(w - 2.4))
    snarl = np.maximum(0.0, np.sin(3 * w - 0.5)) ** 6
    c.add('jaw', x=2.5 * (1 - np.cos(2 * w - 0.6)) + 6.0 * snarl)
    for side, sign in (('l', 1), ('r', -1)):
        c.add(f'scapula_{side}', x=1.5 * sign * shift)
    return c


def cycle(clip, phases, duty, stride, lift, roll):
    """Foot paths of a locomotion cycle. phases: leg -> start of its contact (0..1); stride in metres."""
    s = clip.skeleton
    step = stride * duty
    for key, start in phases.items():
        ph = (clip.t - start) % 1.0
        ph[np.isclose(ph, 1.0)] = 0.0
        down = ph < duty - 1e-9
        u = np.clip((ph - duty) / (1 - duty), 0, 1)
        slope = step / duty * (1 - duty)
        h = u * u * (3 - 2 * u)
        back = (u ** 3 - 2 * u ** 2 + u) * slope + (u ** 3 - u ** 2) * slope
        clip.ball[key][:, 1] += under_hip(s, s.legs[key]) + np.where(down, -step / 2 + step * ph / duty, step / 2 - step * h + back)
        clip.ball[key][:, 2] += np.where(down, 0.0, lift * np.sin(np.pi * u ** 0.85) ** 1.5)
        clip.pitch[key] += np.where(down, roll * keys(ph / duty, (0.0, 0.0), (0.62, 0.0), (1.0, 1.0)),
                                    roll * keys(u, (0.0, 1.0), (0.3, 1.9), (0.85, -0.2), (1.0, 0.0)))
        clip.fold[key] = np.where(down, 0.0, np.sin(np.pi * u) ** 2)
        clip.planted[key] = down
        clip.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(round(start * clip.frames)) % clip.frames})
        blade = s.legs[key]['blade']
        swing = np.where(down, -1 + 2 * ph / duty, np.cos(np.pi * u))
        if blade is not None:
            clip.add(s.names[blade], x=0.5 * roll * 0.5 * swing)


def stride_fit(s, speed, duty, cycle_band, drops):
    """(frames, drop): the longest cycle whose contact length every leg can reach, with the body lowered as little as
    possible (drops, metres, tried in order). The contact is centred under the top of the leg (under_hip)."""
    for drop in drops:
        for frames in range(int(cycle_band[1] * FPS), int(np.ceil(cycle_band[0] * FPS)) - 1, -1):
            half = speed / 100 * frames / FPS * duty / 2
            if all(np.linalg.norm(s.head[leg['foot']] + [0, under_hip(s, leg) + sign * half, drop] - s.head[leg['solved'][0]])
                   <= 0.955 * leg['length'] for leg in s.legs.values() for sign in (-1, 1)):
                return frames, drop
    raise ValueError(f'no cycle between {cycle_band} s lets the legs cover {speed} cm/s')


def under_hip(s, leg):
    """Shift along y that brings the middle of the contact under the top of the leg."""
    return float(s.head[leg['solved'][0]][1] - s.head[leg['foot']][1])


def walk(s, speed=130.0):
    duty = 0.60
    frames, drop = stride_fit(s, speed, duty, BANDS['walk']['cycle_s'], s.height * np.array([0.025, 0.04, 0.055]))
    c = Clip('walk', frames, True, s, speed=speed)
    stance(c)
    stride = speed / 100 * c.frames / FPS
    order = {('back', 'l'): 0.0, ('front', 'l'): 0.25, ('back', 'r'): 0.5, ('front', 'r'): 0.75}
    cycle(c, order, duty, stride, 0.075 * s.height, 24)
    walk_body(c, drop)
    return c


WALK_ORDER = {('back', 'l'): 0.0, ('front', 'l'): 0.25, ('back', 'r'): 0.5, ('front', 'r'): 0.75}
RUN_ORDER = {('back', 'l'): 0.0, ('front', 'r'): 0.04, ('back', 'r'): 0.5, ('front', 'l'): 0.54}


def walk_body(c, drop):
    """The trunk, head and chains of the walk."""
    s = c.skeleton
    w = 2 * np.pi * c.t
    c.move[:, 2] = -drop + 0.008 * s.height * np.sin(2 * w - 0.6)
    c.move[:, 0] = 0.010 * s.height * np.sin(w + 0.4)
    c.add('pelvis', y=2.4 * np.sin(w + 0.2), z=3.0 * np.sin(w))
    c.add('spine_01', z=-2.0 * np.sin(w))
    c.add('spine_02', y=-1.5 * np.sin(w), z=-2.0 * np.sin(w + 0.4))
    c.add('chest', y=-2.2 * np.sin(w - 1.2), x=1.2 * np.sin(2 * w))
    c.add('neck', x=2.5 * np.sin(2 * w + 0.8) + 3, z=2.4 * np.sin(w + 0.9))
    c.add('head', x=-2.0 * np.sin(2 * w + 0.4) - 3, z=2.0 * np.sin(w + 1.4))
    c.add('jaw', x=1.5 * np.sin(2 * w))
    sway(c, 1, 13.0)


def run(s, speed=400.0):
    duty = 0.46
    frames, drop = stride_fit(s, speed, duty, BANDS['run']['cycle_s'], s.height * np.array([0.04, 0.055, 0.07, 0.085]))
    c = Clip('run', frames, True, s, speed=speed)
    stance(c)
    stride = speed / 100 * c.frames / FPS
    order = {('back', 'l'): 0.0, ('front', 'r'): 0.04, ('back', 'r'): 0.5, ('front', 'l'): 0.54}
    cycle(c, order, duty, stride, 0.11 * s.height, 34)
    run_body(c, drop)
    return c


def run_body(c, drop):
    """The trunk, head and chains of the run."""
    s = c.skeleton
    w = 2 * np.pi * c.t
    c.move[:, 2] = -drop + 0.014 * s.height * np.sin(2 * w - 1.2)
    c.add('pelvis', x=2.5 * np.sin(2 * w), y=2.0 * np.sin(w), z=3.5 * np.sin(w))
    c.add('spine_01', x=-2.0 * np.sin(2 * w), z=-2.5 * np.sin(w))
    c.add('spine_02', x=-2.0 * np.sin(2 * w + 0.3), z=-2.5 * np.sin(w + 0.3))
    c.add('chest', x=2.0 * np.sin(2 * w + 0.6), y=-2.0 * np.sin(w))
    c.add('neck', x=6 + 3.5 * np.sin(2 * w + 1.2), z=1.5 * np.sin(w + 0.8))
    c.add('head', x=-6 - 2.5 * np.sin(2 * w + 0.9))
    c.add('jaw', x=5 + 3 * np.sin(2 * w))
    for ch in s.chains:                                        # the wind lays the chains back
        c.chain(ch, x=-7.0 + 2.0 * ch['row'])
    sway(c, 1, 11.0, side=0.5)


def keep_feet(c, rounds=6):
    """Lower the body on the frames where a planted paw would be pulled off the ground by a leg at full length."""
    s = c.skeleton
    for _ in range(rounds):
        evaluate(c)
        lack = np.max([np.where(c.planted[key], c.short[key], 0) for key in s.legs], axis=0)
        if lack.max() < 1e-4:
            return
        f = np.arange(c.frames + 1)
        near = np.exp(-0.5 * ((f[:, None] - f[None]) / 1.5) ** 2) * lack[None]
        c.move[:, 2] -= 1.5 * near.max(1) * np.minimum(1, 8 * np.minimum(c.t, 1 - c.t) if not hasattr(c, 'fall') else 1)


FOLDED = {'front': (34.0, -78.0, 18.0, 0.0), 'back': (-40.0, 74.0, -62.0, 0.0)}   # elbow back and forearm forward; knee forward, hock down


def fold_legs(c, w, reach=(-0.24, -0.16), out=(0.05, 0.10), pitch=(-14.0, -14.0)):
    """The legs of a creature lying on its belly: the forearms flat in front of the chest with the elbows back, the hind
    legs folded under the hips with the hocks down. w: 0..1, a number, per sample, or a dict per 'front'/'back'.
    reach and out: where the paws lie from their rest place (front, back), metres of a leg's length."""
    s = c.skeleton
    for key, leg in s.legs.items():
        i = 0 if key[0] == 'front' else 1
        k = np.broadcast_to(np.asarray(w[key[0]] if isinstance(w, dict) else w, float), c.t.shape)
        c.bias[key] += np.outer(k, FOLDED[key[0]])
        c.ball[key][:, 1] += reach[i] * leg['length'] * k
        c.ball[key][:, 0] += leg['side'] * out[i] * leg['length'] * k
        c.pitch[key] += pitch[i] * k


def trunk_verts(s):
    return s.verts(list(TRUNK[:4]) + [n for n in s.names if n.startswith(('scapula', 'thigh'))])


def rest_on(c, down, verts=None, rounds=4, sink=0.01, frames=None):
    """Bring the body down by the envelope down (0..1) until its lowest skin touches the ground at the frames where it
    lies (down at 1), then lift the frames on the way where it would pass through it."""
    s = c.skeleton
    verts = trunk_verts(s) if verts is None else verts
    lying = np.flatnonzero(down > 0.999) if frames is None else np.asarray(frames)
    probe = sorted({int(lying[0]), int(lying[len(lying) // 2]), int(lying[-1])})
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        low = min(float(skin(s, G, H, f, verts)[:, 2].min()) for f in probe)
        c.move[:, 2] -= (low + sink) * down
    _, G, H, _ = evaluate(c)
    c.move[:, 2] += [max(0.0, -sink - float(skin(s, G, H, f, verts)[:, 2].min())) for f in range(c.frames + 1)]


def head_down(c, down, gap=0.0, axis='x', sign=1, most=80.0):
    """Lower the head by the neck (and a little by the head) until the skull or the jaw touches the ground, on the
    envelope down."""
    s = c.skeleton
    skull = s.verts(('neck', 'head', 'jaw'))
    full = np.flatnonzero(down >= down.max() - 1e-3)
    f = int(full[len(full) // 2])
    low = lambda: float(skin(s, *evaluate(c)[1:3], f, skull)[:, 2].min()) - gap

    def bend_(deg):
        c.add('neck', **{axis: sign * 0.65 * deg * down})
        c.add('head', **{axis: sign * 0.35 * deg * down})
    given = 0.0
    while low() < 0 and given > -most:
        bend_(-3.0)
        given -= 3.0
    for step in (12.0, 4.0, 1.0):
        while given + step <= most:
            bend_(step)
            if low() < 0:
                bend_(-step)
                break
            given += step
    return given


def tilt_angle(s, drop):
    """Degrees the trunk pitches about the hips when the chest comes down by drop metres and the hips stay."""
    span = float(np.linalg.norm(s.head[s.index['chest']] - s.head[s.index['pelvis']]))
    return float(np.degrees(np.arcsin(np.clip(drop / span, -0.9, 0.9))))


def clear_trunk(c, sink=0.015):
    """Lift the body on the frames where its trunk would pass through the ground, the lift spread to the frames around."""
    s = c.skeleton
    verts = trunk_verts(s)
    f = np.arange(c.frames + 1)
    for _ in range(3):
        _, G, H, _ = evaluate(c)
        lack = np.array([max(0.0, -sink - float(skin(s, G, H, k, verts)[:, 2].min())) for k in f])
        if lack.max() < 0.002:
            return
        c.move[:, 2] += (np.exp(-0.5 * ((f[:, None] - f[None]) / 1.2) ** 2) * lack[None]).max(1)


class Flesh(limp_body.Body):
    """The simulated body with a trunk as wide as its skin. limp_body gives a bone the median distance of its skin, which for a
    rib cage is two thirds of its half width: a leg that lies on such a body is inside the ribs."""

    def __init__(self, s, trunk):
        super().__init__(s, trunk)
        held = self.carrier[s.mesh['owner']]
        for i, b in enumerate(self.bones):
            off = s.mesh['V'][held == i] - s.head[b]
            if self.names[i] in trunk and len(off) >= 12:
                along = s.tail[b] - s.head[b]
                on = np.clip(off @ along / (along @ along), 0, 1)
                self.radius[i] = max(self.radius[i], np.percentile(np.linalg.norm(off - on[:, None] * along, axis=1), WIDE))

    def joint_rules(self):
        low, high, slack = super().joint_rules()
        knee = [limp_body.stem(self.names[i]) == 'shin' for i in self.joints]
        high[knee, 0] = np.minimum(high[knee, 0], np.radians(KNEE))
        return low, high, slack


def way_out(P, H, legs, free, inside):
    """{leg: turn about its shoulder or hip, as a vector} that takes what is inside (Contacts.ways) out, the least turn that
    does; of two legs in each other both go half the way. free: {leg: share of the leg that a turn moves}."""
    pulls = {}
    for (limb, part), (verts, way) in inside.items():
        far, key, other = np.linalg.norm(way, axis=1), tuple(limb.split('_')), tuple(part.split('_'))
        deep = far > 0.25 * np.partition(far, -limb_contacts.FEW)[-limb_contacts.FEW]
        verts, way = verts[deep], way[deep]
        half = 0.5 if free[key] > 0 and free.get(other, 0.0) > 0 else 1.0
        for leg, push in ((key, way), (other, -way)):
            if free.get(leg, 0.0) > 0:
                pulls.setdefault(leg, []).append((P[verts] - H[legs[leg]['solved'][0]], half * push))
    out = {}
    for leg, found in pulls.items():
        arm, push = (np.concatenate(v) for v in zip(*found))
        far = np.maximum(np.linalg.norm(push, axis=1), 1e-9)
        lever = np.cross(arm, push / far[:, None])                 # how far a turn about each axis takes a vertex its way out
        pull = (lever * far[:, None]).T @ lever
        turned = np.linalg.solve(pull + (0.02 * np.trace(pull) + 1e-12) * np.eye(3), (lever * far[:, None]).T @ far)
        out[leg] = turned * min(1.0 / max(free[leg], 0.3), 0.35 / max(np.linalg.norm(turned), 1e-9))
    return out


def legs_out(c, rounds=8, wide=2.5):
    """Where nothing steers a leg - it is thrown by a fall, or carried in its joints on the way up - its skin can still run into
    the body or another leg. There the whole leg is turned about its shoulder or hip, the short way out and no further than
    it needs; the turn comes and goes over the frames around. A turn can push a leg into something else: the best of the
    rounds is what stays."""
    s, n = c.skeleton, c.frames + 1
    f, (first, last, turns) = np.arange(n), c.physics
    thrown = (f >= first) & (f <= last)
    free = {key: np.where(thrown, 1.0, c.given[key][0] if key in c.given else 0.0) for key in s.legs}
    enough = 0.6 * INSIDE * s.height
    ask = set(np.flatnonzero(np.max(list(free.values()), axis=0) > 0))
    depth, best = np.zeros(n), None
    for done in range(rounds + 1):
        _, G, H, _ = evaluate(c)
        out = {key: np.zeros((n, 3)) for key in s.legs}
        for k in ask:
            P, now, inside, depth[k] = skin(s, G, H, k), {key: free[key][k] for key in s.legs}, {}, 0.0
            for (limb, part), (verts, way) in s.contacts().ways(P).items():
                if len(verts) < limb_contacts.FEW or max(now[tuple(limb.split('_'))], now.get(tuple(part.split('_')), 0.0)) <= 0:
                    continue
                far_in = np.partition(np.linalg.norm(way, axis=1), -limb_contacts.FEW)[-limb_contacts.FEW]
                depth[k] = max(depth[k], far_in)
                if far_in > 0.5 * enough:
                    inside[limb, part] = verts, way
            if depth[k] > enough:
                for key, turned in way_out(P, H[k], s.legs, now, inside).items():
                    out[key][k] = turned
        left = float((np.maximum(depth - enough, 0) ** 2).sum())
        if best is None or left < best[0]:
            best = left, {b: t.copy() for b, t in turns.items()}, {key: bent.copy() for key, (_, bent) in c.given.items()}
        if not left or done == rounds:
            break
        for key, leg in s.legs.items():
            bell = np.exp(-0.5 * ((f[:, None] - f[None]) / wide) ** 2)
            size = np.linalg.norm(out[key], axis=1)
            if not size.any():
                continue
            turned = unit(bell @ out[key]) * (bell * size[None]).max(1)[:, None] * np.clip((f - first) / 3, 0, 1)[:, None]
            turned = limp_body.exp_map(turned)
            for b in (*leg['solved'], leg['foot'], leg['toe']):
                turns[b] = np.where(thrown[:, None, None], turned @ turns[b], turns[b])
            if key in c.given:                                     # its turns are told from the bone above
                share, bent = c.given[key]
                above = G[:, s.parent[leg['solved'][0]]]
                bent[:, 0] = np.swapaxes(above, 1, 2) @ turned @ above @ bent[:, 0]
        ask = {j for k in np.flatnonzero(depth > enough) for j in range(k - 6, k + 7) if 0 <= j < n}
    turns.update(best[1])
    for key, bent in best[2].items():
        c.given[key][1][:] = bent


def let_go(c, at, muscle, aim=None, until=None, travels=False, **how):
    """From sample at (to until, or the end) the body is dead weight: limp_body.fall takes the state and the speed the
    clip has there and simulates the trunk and the legs; the clip carries the result. muscle: function (bone name,
    frames since at) -> Hz of the spring toward the authored pose; aim: the same -> extra degrees of pitch. travels: the
    way the body slides along its axis becomes the travel of the clip, so the body stays in place for the game."""
    s = c.skeleton
    end = c.frames if until is None else until
    _, G, H, _ = evaluate(c)
    flesh = Flesh(s, TRUNK)
    names = flesh.names
    since = np.arange(c.frames + 1) - at
    table = lambda fn: np.stack([np.broadcast_to(np.asarray(fn(n, since), float), since.shape) for n in names], 1)
    turns, pelvis, body, facts = limp_body.fall(s, TRUNK, G, H, at, table(muscle), table(aim) if aim else None, until=end, make=lambda *_: flesh, **how)
    c.facts['physics'] = facts
    c.physics = (at, end, {b: turns[:, i] for i, b in enumerate(body.bones)})
    c.move[at:end + 1] = (pelvis - s.head[s.index['pelvis']])[at:end + 1]
    f = np.arange(c.frames + 1)
    if travels:
        way = np.interp(f, f[at:end + 1], c.move[at:end + 1, 1] - c.move[at, 1])
        near = np.exp(-0.5 * ((f[:, None] - f[None]) / 1.5) ** 2) * (f[None] >= at)
        way = near @ way / np.maximum(near.sum(1), 1e-9)
        way = np.where(f <= at, 0.0, way - way[at] * np.clip(1 - (f - at) / 6, 0, 1))
        way[end:] = way[end]
        c.travel = -100.0 * way
        c.move[at:end + 1, 1] -= way[at:end + 1]
    for key in s.legs:
        c.planted[key][at:end + 1] = False
    legs_out(c)
    skin_of = np.flatnonzero(np.isin(s.mesh['owner'], [i for i, n in enumerate(s.names) if not n.startswith('chain_')]))
    _, G, H, _ = evaluate(c)
    sunk = np.array([max(0.0, -0.01 - float(skin(s, G, H, k, skin_of)[:, 2].min())) if at <= k <= end else 0.0 for k in f])
    lift = (np.exp(-0.5 * ((f[:, None] - f[None]) / 2.0) ** 2) * sunk[None]).max(1) * np.clip(since / 3.0, 0, 1)
    c.move[at:end + 1, 2] += lift[at:end + 1]                      # soft skin around the hard points rides a little higher
    facts['lifted_cm'] = round(float(sunk.max()) * 100, 2)
    _, G, H, _ = evaluate(c)
    seen = fall_quality.measure(flesh, G[:, flesh.bones], H[:, s.index['pelvis']], at, end, facts['impact'])
    c.facts['fall'] = {k: v if isinstance(v, (str, list)) else float(v) for k, v in seen.items()}


def lash(s):
    """Attack 1 (third version; the owner rejected the attacks twice, and in the second one the front tips crossed 1.4 m
    in a single frame and the rear lifted the paws by a hand's width). A short dip, then the whole body rears over the
    hind legs, paws curled off the ground, roaring, every chain drawn back and open; the body falls forward with all its
    weight, and as the forepaws hit the ground the rows whip over the shoulders one after the other, the front row past
    both sides of the head. The chains have mass (follow_through): the strike travels down them and the tips recoil."""
    c = Clip('attack_lash', 60, False, s)
    stance(c)
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    sway(c, 1, 6.0, env=settle(c, (0, 1), (0.3, 0.3), (0.7, 0.3), (1, 1)))
    dip = flow(t, (0, 0), (F(6), 1), (F(14), 0), (1, 0))
    rear = flow(t, (0, 0), (F(5), 0), (F(20), 0.96), (F(25), 1.04), (F(32), 0), (1, 0))
    slam = flow(t, (0, 0), (F(25), 0), (F(33), 1), (F(37), 0.8), (F(43), 0.86), (F(57), 0), (1, 0))
    late = flow(t, (0, 0), (F(26), 0), (F(36), 1), (F(41), 0.55), (F(46), 0.7), (F(58), 0), (1, 0))
    roar = flow(t, (0, 0), (F(9), 0), (F(18), 1), (F(26), 0.9), (F(33), 0.25), (F(40), 0.35), (F(54), 0), (1, 0))
    c.move[:, 1] = h * (0.02 * dip + 0.05 * rear - 0.13 * slam)
    c.move[:, 2] = h * (-0.055 * dip - 0.03 * rear - 0.10 * slam)
    c.add('pelvis', x=5 * dip - 31 * rear + 4 * slam)
    c.add('spine_01', x=-5 * rear + 2 * slam)
    c.add('spine_02', x=-3 * dip - 6 * rear + 3 * slam)
    c.add('chest', x=2 * dip - 5 * rear + 5 * slam)
    growl = np.sin(2 * np.pi * 5.0 * t * c.frames / FPS) * bump(t, F(15), F(28))
    c.add('neck', x=10 * dip - 4 * rear + 16 * late, z=2.5 * growl)
    c.add('head', x=-4 * dip + 6 * rear - 14 * late, z=3.5 * growl)
    c.add('jaw', x=34 * roar)
    share = np.array([0.34, 0.27, 0.18, 0.11, 0.06, 0.03, 0.01, 0.0])   # bent at the root: the lash lands stretched out
    for ch in s.chains:
        n, r, side = len(ch['bones']), min(ch['row'], 2), ch['side'] or 1
        late_row = F(2 * r)
        coil = flow(t, (0, 0), (F(5), 0), (F(20), 0.95), (F(23) + late_row, 1), (F(32) + late_row, 0), (1, 0))
        whip = flow(t, (0, 0), (F(23) + late_row, 0), (F(34) + late_row, 1), (F(41) + late_row, 0.94), (F(57), 0), (1, 0))
        part = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 8), share)
        part = part / part.sum()
        reach, wide = (76.0, 90.0, 108.0)[r], (14.0, 30.0, 46.0)[r]
        c.chain(ch, x=lambda u, k: -62 * coil * (0.5 + u) / n + reach * whip * part[k],
                y=lambda u, k: side * (20 * coil * (1.4 - 0.8 * u) / n + wide * whip * part[k]))
    for key in s.legs:
        if key[0] == 'front':
            first = key[1] == 'l'                                  # one paw leads
            off = flow(t, (0, 0), (F(8 if first else 10), 0), (F(16 if first else 18), 1), (F(26), 1), (F(31 if first else 32), 0), (1, 0))
            hang(c, key, off, np.array([0.0, -0.34, -0.60]) * s.legs[key]['length'], 35.0)
            c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': 31 if first else 32})
    clear_head(c)
    follow_through(c, hz=(6.0, 3.0), damp=0.5)
    c.mark('contact', F(34))
    return c


def bite(s):
    """Attack 2. In
    place, read by the body: it sinks back over loaded hind legs with the head level on the target, springs - the
    forepaws leave the ground and land a stride ahead, the hind legs drive to full length, the neck shoots out with the
    jaws wide - and the jaws clamp shut as the weight arrives; the head tears the bite from side to side with the
    shoulders behind it, rips it up and back, and the creature steps back into its stance."""
    c = Clip('attack_bite', 54, False, s)
    stance(c)
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    sway(c, 1, 6.0, env=settle(c, (0, 1), (0.3, 0.3), (0.75, 0.4), (1, 1)))
    load = flow(t, (0, 0), (F(11), 0.95), (F(14), 1), (F(20), 0), (1, 0))
    lunge = flow(t, (0, 0), (F(14), 0), (F(23), 1), (F(27), 0.93), (F(35), 0.86), (F(48), 0), (1, 0))
    clamp = flow(t, (0, 0), (F(22), 0), (F(25), 1), (F(29), 0.7), (F(37), 0.8), (F(44), 0), (1, 0))
    rip = flow(t, (0, 0), (F(34), 0), (F(40), 1), (F(50), 0), (1, 0))
    tear = np.sin(2 * np.pi * (t * c.frames - 25) / 6.5) * flow(t, (0, 0), (F(25), 0), (F(28), 1), (F(33), 0.75), (F(39), 0), (1, 0))
    c.move[:, 1] = h * (0.075 * load - 0.235 * lunge)
    c.move[:, 2] = h * (-0.12 * load - 0.055 * lunge)
    c.move[:, 0] = 0.018 * h * tear
    c.add('pelvis', x=5 * load - 5 * lunge + 3 * clamp, z=-4 * tear)
    c.add('spine_01', x=-3 * load + 1 * lunge, z=-2 * tear)
    c.add('spine_02', x=-3 * load + 2 * lunge, z=2 * tear, y=3 * tear)
    c.add('chest', x=5 * load - 2 * lunge + 5 * clamp - 4 * rip, z=6 * tear, y=5 * tear)
    c.add('neck', x=6 * load - 7 * lunge + 14 * clamp - 22 * rip, z=14 * tear, y=6 * tear)
    c.add('head', x=-15 * load - 12 * lunge + 16 * clamp - 8 * rip, z=15 * tear, y=-14 * tear)
    c.add('jaw', x=flow(t, (0, 0), (F(8), -8), (F(14), 6), (F(21), 44), (F(24), -19), (F(37), -18), (F(42), 14), (F(50), 0), (1, 0)))
    for ch in s.chains:
        n, side = len(ch['bones']), ch['side'] or 1
        c.chain(ch, x=lambda u, k: (-46 * load + 58 * flow(t, (0, 0), (F(15), 0), (F(25), 1), (F(34), 0.35), (F(48), 0), (1, 0))) / n,
                y=lambda u, k: side * (18 * load * (1 - u) + 10 * clamp) / n)
    for key in s.legs:
        if key[0] != 'front':
            continue
        lead = 0 if key[1] == 'r' else 1                           # one paw a frame ahead of the other
        out_ = bump(t, F(14 + lead), F(23 + lead))
        home = bump(t, F(39 + 4 * lead), F(46 + 4 * lead))
        ahead = keys(t, (0, 0), (F(14 + lead), 0), (F(23 + lead), 1), (F(39 + 4 * lead), 1), (F(46 + 4 * lead), 0), (1, 0))
        c.ball[key][:, 1] = -0.30 * h * ahead
        c.ball[key][:, 2] = h * (0.11 * out_ + 0.05 * home)
        c.pitch[key] = 38 * out_ + 24 * home
        c.fold[key] = 0.8 * out_ + 0.6 * home
        c.planted[key] = (out_ + home) <= 0
        for f in (23 + lead, 46 + 4 * lead):
            c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': f})
    clear_head(c)
    follow_through(c, hz=(5.0, 1.9), damp=0.35)
    c.mark('contact', F(24))
    return c


def jolt(s, name, push, pitch=0.0, lean=0.0, yaw=0.0, sink=0.05, jaw=14.0, frames=15, stagger=False):
    """Reaction to a blow. The body is off at once in the direction of the blow and swings back past its stance; the
    blow runs from the hips to the head, each part a little later and further; the chains are whipped by the body's own
    movement (follow_through). push: share of the height; pitch, lean and yaw: degrees summed over the spine, the neck
    and the head. The feet hold, or with stagger the forepaws are knocked back a step and return."""
    c = Clip(name, frames, False, s)
    stance(c)
    h = s.height
    hz = 1.9 * 15 / frames if stagger else 2.0
    hit = lambda late: ring(c, late / c.frames, hz, 6.5)
    hips, chest, neck, head = hit(0.0), hit(0.4), hit(0.9), hit(1.6)
    c.move[:, 0], c.move[:, 1] = push[0] * h * hips, push[1] * h * hips
    c.move[:, 2] = -sink * h * np.abs(hips)
    for key, leg in s.legs.items():                                # the legs give the way they fold
        c.bias[key] += np.outer(8.0 * sink * np.abs(hips), leg['fold'])
    c.add('pelvis', x=0.06 * pitch * hips, y=0.35 * lean * hips, z=-0.12 * yaw * hips)
    c.add('spine_01', x=0.06 * pitch * hips, z=0.08 * yaw * hips)
    c.add('spine_02', x=0.1 * pitch * chest, y=0.2 * lean * chest, z=0.12 * yaw * chest)
    c.add('chest', x=0.14 * pitch * chest, y=0.25 * lean * chest, z=0.2 * yaw * chest)
    c.add('neck', x=0.36 * pitch * neck, y=0.1 * lean * neck, z=0.4 * yaw * neck)
    c.add('head', x=0.3 * pitch * head, y=0.3 * lean * head, z=0.32 * yaw * head)
    c.add('jaw', x=jaw * np.abs(hit(0.5)))
    for side, sign in (('l', 1), ('r', -1)):
        c.add(f'scapula_{side}', x=0.12 * pitch * chest, y=0.15 * lean * chest)
    sway(c, 1, 5.0)
    if stagger:
        F = lambda f: f / c.frames
        for key, a, b in ((('front', 'l'), 1, 13), (('front', 'r'), 2, 17)):   # off the ground before the chest is
            up = bump(c.t, F(a), F(a + 5)) + 0.7 * bump(c.t, F(b), F(b + 5))
            c.ball[key][:, 1] += push[1] * h * keys(c.t, (0, 0), (F(a), 0), (F(a + 5), 1), (F(b), 1), (F(b + 5), 0), (1, 0))
            c.ball[key][:, 2] += 0.06 * h * up
            c.pitch[key] += 26 * up
            c.fold[key] = 0.6 * up
            c.planted[key] = up <= 0
            c.markers += [{'name': f'footstep_{key[0]}_{key[1]}', 'frame': f} for f in (a + 5, b + 5)]
    keep_feet(c)
    clear_head(c)
    follow_through(c, hz=(4.0, 2.0), damp=0.35, ends=(0.0, 0.45), bend=24.0, mass=0.8)
    return c


def reactions(s):
    return [jolt(s, 'flinch_front', (0, 0.055), pitch=-46, yaw=9),
            jolt(s, 'flinch_back', (0, -0.055), pitch=-32, yaw=-22, sink=0.06),
            jolt(s, 'flinch_left', (-0.055, 0), pitch=-10, lean=-22, yaw=42),
            jolt(s, 'flinch_right', (0.055, 0), pitch=-10, lean=22, yaw=-42),
            jolt(s, 'hit_reaction', (0.02, 0.075), pitch=-74, lean=12, yaw=-24, sink=0.045, jaw=30, frames=24, stagger=True)]


def clear_head(c, gap=0.02, step=3.0):
    """Raise the neck and head on the frames where the skull or the jaw would pass through the ground."""
    s = c.skeleton
    if s.mesh is None:
        return
    skull = s.verts(('neck', 'head', 'jaw'))
    for _ in range(14):
        _, G, H, _ = evaluate(c)
        low = np.array([float(skin(s, G, H, f, skull)[:, 2].min()) for f in range(c.frames + 1)])
        sunk = low < (0.0 if hasattr(c, 'fall') else gap)           # a fallen head lies on the ground
        if c.physics:                                               # nothing here moves a simulated head
            sunk[c.physics[0]:c.physics[1] + 1] = False
        if not sunk.any():
            return
        spread = np.array([max(np.exp(-0.5 * ((f - g) / 2.5) ** 2) for g in np.flatnonzero(sunk)) for f in range(c.frames + 1)])
        spread *= np.minimum(1, 4 * np.minimum(c.t, 1 - c.t)) if not hasattr(c, 'fall') else np.minimum(1, 8 * c.t)
        if c.physics:                                               # and what follows it sets in from nothing
            spread *= np.clip((np.arange(c.frames + 1) - c.physics[1]) / 8, 0, 1)
        c.add('neck', x=-0.6 * step * spread)
        c.add('head', x=-0.4 * step * spread)


def death(s, side=1):
    """A keyed death stays stiff on the ground, so only the blow is authored - the head thrown up
    in a scream, a stagger to the side the body will fall to, the first leg giving way. From there on it is dead weight
    (let_go): the muscles fade leg by leg, the body topples by its own mass, every joint gives when the ground stops the
    bone before it, the limbs come to lie half bent on each other, one last kick, the breath goes out."""
    c = Clip('death', 75, False, s)
    lay(c, idle_start(s))
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    let = 13
    alive(c, 1, env=settle(c, (0, 1), (F(20), 0), (1, 0)))
    hit = flow(t, (0, 0), (F(5), 1), (F(9), 0.75), (F(18), 0.1), (F(26), 0), (1, 0))
    lean = flow(t, (0, 0), (F(4), 0), (F(20), 1), (1, 1))
    sag = flow(t, (0, 0), (F(5), 0), (F(20), 1), (1, 1))
    c.move += h * np.stack([side * 0.075 * lean, 0.05 * hit, -0.02 * hit - 0.10 * sag], -1)
    c.add('pelvis', x=-7 * sag, y=side * 20 * lean, z=side * 4 * lean)
    c.add('spine_01', x=-2 * hit)
    c.add('spine_02', x=-4 * hit, y=side * 4 * lean)
    c.add('chest', x=-8 * hit + 6 * sag, y=side * 4 * lean)
    c.add('neck', x=-30 * hit + 12 * sag, z=-side * 10 * hit, y=-side * 8 * lean)
    c.add('head', x=-14 * hit, z=-side * 6 * hit)
    c.add('jaw', x=34 * hit + 8 * sag)
    keep_feet(c)
    near = 'l' if side > 0 else 'r'                                # the legs on the side it falls to give first
    gone = {('front', near): 1.0, ('back', near): 0.0, ('back', 'r' if side > 0 else 'l'): 4.0, ('front', 'r' if side > 0 else 'l'): 6.0}

    def muscle(name, k):
        part = limp_body.stem(name)
        if part in ('jaw', 'neck', 'head'):
            return 5.0 * np.exp(-np.maximum(k, 0) / 7.0)
        if part in TRUNK:
            return 6.0 * np.exp(-np.maximum(k, 0) / 9.0) + 0.5
        row = 'front' if part in LEGS[('front', 'l')][0] else 'back'
        fade = np.exp(-np.maximum(k - gone[(row, name[-1])], 0) / 2.5)
        kick = np.exp(-0.5 * ((k - 38) / 2.5) ** 2) if row == 'back' and name[-1] != near else 0.0
        return 9.0 * fade + 2.0 * kick

    def twitch(name, k):
        jerk = np.exp(-0.5 * ((k - 38) / 1.8) ** 2) - 0.6 * np.exp(-0.5 * ((k - 43) / 2.0) ** 2)
        return {'thigh': -9.0, 'shin': 13.0, 'hock': -8.0}.get(limp_body.stem(name), 0.0) * jerk if name[-1] != near else 0.0
    let_go(c, let, muscle, twitch)
    loosen(c, flow(t, (0, 0), (F(10), 0), (F(34), 1), (1, 1)), lead=0.0)
    drape(c, flow(t, (0, 0), (F(8), 0), (F(30), 0.95), (F(40), 1), (1, 1)), hz=(3.6, 1.4), ends=(0.0, 0.0))
    c.joins = {'start': ('idle', 0)}
    c.mark('remove_collidability', 0.1)
    down = c.facts['physics']['impact']
    c.mark('land', down / c.frames)
    return c


def prone_pose(s, beside=False):
    """Flat on the belly over its own four paws, ready to push up: every paw where it stands in the idle pose. beside: the
    hind legs folded beside the belly, as in the sleep; under it there is no room for them."""
    c = Clip('_prone', 4, False, s)
    lay(c, idle_start(s))
    fold_legs(c, 1.0, reach=(0.0, -0.16 * beside), out=(0.0, 0.30 * beside), pitch=(0.0, -14.0 * beside))
    rest_on(c, np.ones(c.frames + 1))
    head_down(c, np.ones(c.frames + 1), gap=0.05 * s.height)
    lift_legs(c, last=False, elbows=False)
    return snapshot(c, -1)


def stand_up(c, at, steps, home_steps, roll, front, rear):
    """From wherever the simulated body lies at sample at, up to the idle start pose, the way an animal gets up: the
    trunk rolls onto the belly (roll: 1 as it fell .. 0 on the belly), the front pushes up, then the rear (front, rear:
    1 down .. 0 up). Every paw stays where it fell until its own step (steps: leg -> first and last sample), is lifted
    off the ground, carried to its place and set down; the body rises over paws that already stand. A hind paw comes down
    beside the belly first and steps to its standing place as the rump leaves the ground (home_steps)."""
    s = c.skeleton
    D, G, H, _ = evaluate(c)
    home, prone = idle_start(s), prone_pose(s, beside=True)
    way = Clip('_way', c.frames, False, s)
    lie_down(way, front, rear, home, prone)
    for key, step in home_steps.items():
        step_to(way, key, [step], [prone, home], 0.03)
    c.markers += way.markers
    stood = evaluate(way)[0]                                       # the legs as they are once every paw stands
    f = np.arange(c.frames + 1)
    after = f > at
    for bone in TRUNK:
        path = turn(*way.rot.get(bone, np.zeros((c.frames + 1, 3))).T)
        left = limp_body.log_map(path[at].T @ D[at, s.index[bone]])
        w = roll ** (1.6 if bone in ('neck', 'head', 'jaw') else 1.0)     # the head is up first
        c.rot[bone] = np.where(after[:, None], euler_of(path @ limp_body.exp_map(left * w[:, None])), c.rot.get(bone, np.zeros((c.frames + 1, 3))))
    c.move[after] = (way.move + np.outer(roll, c.move[at] - way.move[at]))[after]
    fell = {key: euler_of(G[at, leg['foot']][None])[0] for key, leg in s.legs.items()}
    for key, leg in s.legs.items():                                # until its step a paw stays where it fell
        waits = after & (f <= steps[key][0])
        c.ball[key][after], c.ball[key][waits] = way.ball[key][after], H[at, leg['toe']] - leg['ball']
        for axis, name in enumerate(('pitch', 'roll', 'yaw')):
            getattr(c, name)[key][after], getattr(c, name)[key][waits] = getattr(way, name)[key][after], fell[key][axis]
        c.bias[key][after] = way.bias[key][after]
        c.bias[key][waits] = [*(euler_of(D[at, k][None])[0, 0] for k in leg['solved']), euler_of(D[at, leg['solved'][0]][None])[0, 1]]
        c.fold[key][after] = 0.0
    D = evaluate(c)[0]
    for key, leg in s.legs.items():
        # the step is made in the joints, each from its fallen bend to its standing one: the leg folds past the hip as a
        # leg does (a paw carried on a line runs through the hip and flips the knee), and the solve takes over at the landing
        a, b = steps[key]
        go = keys(f, (a, 0), (a + 0.8 * (b - a), 1))               # over its place first, then set down
        up = np.where((f > a) & (f < b), np.sin(np.pi * np.clip((f - a) / (b - a), 0, 1)), 0.0)
        c.ball[key][:, 2] += 0.05 * s.height * up
        if key[0] == 'back':                                       # round the belly, not through it
            c.ball[key][:, 0] += 0.12 * leg['side'] * s.height * up
        bones = [*leg['solved'], leg['foot'], leg['toe']]
        turns = np.stack([between(D[a, k], stood[:, k], go) for k in bones], 1)
        carried = (0.0, -12.0, 58.0) if key[0] == 'front' else (-14.0, 8.0, 0.0)    # clear of the ground, the wrist hanging
        share = (0.2, 0.2, 0.6)                                    # it lies folded already: more in the upper joints presses the shin into the belly
        for k, most in enumerate(leg['fold'][:3]):
            aside = -14.0 * leg['side'] * up if key[0] == 'back' and not k else 0.0      # and a hind leg clear of the belly
            turns[:, k] = turns[:, k] @ turn((share[k] * most + carried[k]) * up, aside)
        c.given[key] = (np.where((f > a) & (f < b), 1 - keys(f, (a + 0.6 * (b - a), 0), (b, 1)), 0.0), turns)
        c.planted[key][:] = np.where(after, (f >= b) & way.planted[key], c.planted[key])
        c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(b)})


def knockdown(s, forward):
    """Thrown down and up again (measured, a keyed version dragged its paws up to 117 cm along the ground). The blow is a
    speed and a spin given to the simulated body, the muscles still half alive, so the legs, the head and the slide on
    the ground answer to it; the slide is the travel of the clip. Then stand_up: no paw moves but by a step.
    forward: struck from behind - the rear flies up, the forelegs give, the face ploughs into the ground.
    back: struck in the face - it rears, sits down on its haunches and falls to its side."""
    c = Clip('knockdown_forward' if forward else 'knockdown_back', 96 if forward else 99, False, s)
    lay(c, idle_start(s))
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    size = h / 2.475
    down = 40 if forward else 43                                   # the last simulated sample
    f = t * c.frames

    def muscle(name, k):
        part = limp_body.stem(name)
        if part in ('neck', 'head', 'jaw'):
            return 1.6
        return 3.0 if part in TRUNK else 1.4 + 3.0 * np.exp(-np.maximum(k, 0) / 3.0)
    blow = ((0.0, -2.0, 1.2), (2.4, 0.0, 0.0)) if forward else ((0.0, 2.2, 1.8), (-2.4, 1.0, 0.0))
    let_go(c, 1, muscle, kick=(np.array(blow[0]) * np.sqrt(size), np.array(blow[1]) / np.sqrt(size)), until=down, travels=True,
           slack_hz=0.6)
    steps = {('back', 'l'): (down + 2, down + 17), ('back', 'r'): (down + 7, down + 22),       # the hind legs are drawn in
             ('front', 'l'): (down + 6, down + 17), ('front', 'r'): (down + 12, down + 24)}    # while the body rolls over
    roll = flow(f, (0, 1), (down, 1), (down + 20, 0), (c.frames, 0))
    front = flow(f, (0, 1), (down + 17, 1), (down + 33, 0), (c.frames, 0))
    rear = flow(f, (0, 1), (down + 25, 1), (down + 42, 0), (c.frames, 0))
    home_steps = {('back', 'l'): (down + 27, down + 35), ('back', 'r'): (down + 34, down + 42)}
    stand_up(c, down, steps, home_steps, roll, front, rear)
    a, b = down + 36, c.frames - 2                                 # it shakes itself, from the head back
    shake = lambda late: np.sin(2 * np.pi * (f - a - late) / 7) * bump(f - late, a, b - 3) ** 1.3
    look = bump(f, down + 4, down + 34)
    c.add('neck', x=-12 * look, z=9 * shake(1), y=4 * shake(1))
    c.add('head', x=3 * look, z=11 * shake(0), y=-9 * shake(0))
    c.add('jaw', x=9 * look)
    c.add('chest', y=6 * shake(2))
    c.add('spine_02', y=-4 * shake(3))
    keep_feet(c)
    clear_trunk(c)
    legs_out(c)
    lift_legs(c)
    c.fall = {}
    clear_head(c)
    alive(c, 2, env=settle(c, (0, 1), (F(10), 0), (F(down + 30), 0), (1, 1)))
    limp = flow(f, (0, 0), (4, 0.25), (18, 0.92), (down, 0.9), (down + 32, 0), (c.frames, 0))
    loosen(c, limp, lead=0.0)
    drape(c, limp, ends=(0.0, 0.14))
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    c.mark('land', c.facts['physics']['impact'] / c.frames)
    return c


# ---- the MMO and mount set ---------------------------------------------------

LEG_CURVES = ('ball', 'pitch', 'fold', 'roll', 'yaw', 'bias', 'out')


def snapshot(c, f=0):
    """One sample of a clip as a pose another clip can start from or end on."""
    pose = {'rot': {b: r[f].copy() for b, r in c.rot.items()}, 'move': c.move[f].copy()}
    for k in LEG_CURVES:
        pose[k] = {leg: np.copy(v[f]) for leg, v in getattr(c, k).items()}
    return pose


def group_of(name):
    """Body part of a bone or a leg key, for per-part envelopes."""
    if isinstance(name, tuple):
        return name[0]
    if name.startswith('chain_'):
        return 'chains'
    if name in ('neck', 'head', 'jaw'):
        return 'head'
    return 'front' if name.startswith('scapula') else 'trunk'


def lay(c, pose, env=1.0, minus=None):
    """Add env * (pose - minus) to the clip. env: a number, a per-sample envelope, or a dict of them per body part
    (trunk, head, chains, front, back; 'all' for the rest). With minus, the clip moves from minus toward pose."""
    def weight(part):
        w = env.get(part, env.get('all', 0.0)) if isinstance(env, dict) else env
        return np.broadcast_to(np.asarray(w, float), c.t.shape)
    zero = {'rot': {}, 'move': 0.0, **{k: {} for k in LEG_CURVES}}
    minus = minus or zero
    for bone in set(pose['rot']) | set(minus['rot']):
        d = pose['rot'].get(bone, 0.0) - minus['rot'].get(bone, 0.0)
        c.add(bone, *(np.outer(weight(group_of(bone)), d * np.ones(3)).T))
    c.move += np.outer(weight('trunk'), pose['move'] - minus['move'])
    for k in LEG_CURVES:
        for leg in c.skeleton.legs:
            d = pose[k][leg] - minus[k].get(leg, 0.0)
            w = weight(group_of(leg))
            getattr(c, k)[leg] += np.outer(w, d) if k in ('ball', 'bias') else w * d


def idle_start(s):
    """The pose the idle starts on: the stretch, the jump, the sleep and the death leave from it or come back to it."""
    return snapshot(idle(s), 0)


def alive(c, cycles, env=1.0, side=0.85):
    """The idle writhe of the chains (14 deg, with the 4 deg tremor) as a change from its first sample, scaled by env:
    a clip that starts on the idle start pose keeps its tentacles moving and, with whole cycles, ends on it again."""
    tmp = Clip('_alive', c.frames, c.loop, c.skeleton)
    sway(tmp, cycles, 14.0, side=side)
    sway(tmp, 3 * cycles, 4.0, phase=1.1, fine=0.0)
    w = np.broadcast_to(np.asarray(env, float), c.t.shape)
    for bone, r in tmp.rot.items():
        c.add(bone, *((r - r[0]) * w[:, None]).T)


def bump(t, a, b):
    """0 outside (a, b), a half sine inside."""
    return np.where((t > a) & (t < b), np.sin(np.pi * np.clip((t - a) / (b - a), 0, 1)), 0.0)


def arc_cycle(clip, phases, duty, cycle_s, lift, roll, speed, rate, wide=0.0, hind=1.0):
    """Foot paths of a cycle while the game moves the actor at speed (cm/s, negative backward) and turns it at rate
    (deg/s, positive to its left). A planted ball holds still in the world, so in the clip it turns about the turn
    centre (speed / rate to the left of the root; the root itself in place) at -rate, and the paw yaws with it; the
    straight case is cycle(). The swing is the Hermite curve that leaves and meets the contact path at its own
    velocity. wide: metres the contacts sit outward of the rest feet. hind: share of the lift the hind paws take."""
    s = clip.skeleton
    v, w = speed / 100.0, np.radians(rate)
    contact, swing = duty * cycle_s, (1 - duty) * cycle_s
    centre = np.array([v / w, 0.0]) if w else None

    def at(mid, tau):
        tau = np.asarray(tau, float)
        if not w:
            return mid + np.outer(tau, [0.0, v])
        a, d = -w * tau, mid - centre
        return centre + np.stack([np.cos(a) * d[0] - np.sin(a) * d[1], np.sin(a) * d[0] + np.cos(a) * d[1]], -1)

    def vel(mid, tau):
        return (at(mid, [tau + 1e-5]) - at(mid, [tau - 1e-5]))[0] / 2e-5
    for key, start in phases.items():
        leg = s.legs[key]
        mid = leg['ball'][:2] + [leg['side'] * wide, under_hip(s, leg)]
        ph = (clip.t - start) % 1.0
        ph[np.isclose(ph, 1.0)] = 0.0
        down = ph < duty - 1e-9
        u = np.clip((ph - duty) / (1 - duty), 0, 1)[:, None]
        tau = (ph / duty - 0.5) * contact
        p0, p1 = at(mid, [contact / 2])[0], at(mid, [-contact / 2])[0]
        m0, m1 = vel(mid, contact / 2) * swing, vel(mid, -contact / 2) * swing
        air = (2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * m0 + (3 * u ** 2 - 2 * u ** 3) * p1 + (u ** 3 - u ** 2) * m1
        path = np.where(down[:, None], at(mid, tau), air)
        clip.ball[key][:, :2] += path - leg['ball'][:2]
        uu = u[:, 0]
        a0, a1, da = -rate * contact / 2, rate * contact / 2, -rate * swing
        turned = (2 * uu ** 3 - 3 * uu ** 2 + 1) * a0 + (uu ** 3 - 2 * uu ** 2 + uu) * da + (3 * uu ** 2 - 2 * uu ** 3) * a1 + (uu ** 3 - uu ** 2) * da
        clip.yaw[key] += np.where(down, -rate * tau, turned)
        clip.ball[key][:, 2] += np.where(down, 0.0, (lift if leg['blade'] is not None else hind * lift) * np.sin(np.pi * uu ** 0.85) ** 1.5)
        clip.pitch[key] += np.where(down, roll * keys(ph / duty, (0.0, 0.0), (0.62, 0.0), (1.0, 1.0)),
                                    roll * keys(uu, (0.0, 1.0), (0.3, 1.9), (0.85, -0.2), (1.0, 0.0)))
        clip.fold[key] = np.where(down, 0.0, np.sin(np.pi * uu) ** 2)
        clip.planted[key] = down
        clip.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(round(start * clip.frames)) % clip.frames})
        if leg['blade'] is not None:
            clip.add(s.names[leg['blade']], x=0.25 * roll * np.where(down, -1 + 2 * ph / duty, np.cos(np.pi * uu)))


def arc_fit(s, speed, rate, duty, cycle_s, drops, wide=0.0):
    """The first drop (metres, tried in order) at which every leg reaches its whole contact path, else None."""
    v, w = speed / 100.0, np.radians(rate)
    tau = np.linspace(-0.5, 0.5, 9) * duty * cycle_s
    for drop in drops:
        ok = True
        for leg in s.legs.values():
            mid = leg['ball'][:2] + [leg['side'] * wide, under_hip(s, leg)]
            if w:
                cen = np.array([v / w, 0.0])
                a, d = -w * tau, mid - cen
                path = cen + np.stack([np.cos(a) * d[0] - np.sin(a) * d[1], np.sin(a) * d[0] + np.cos(a) * d[1]], -1)
            else:
                path = mid + np.outer(tau, [0.0, v])
            foot = s.head[leg['foot']] + np.c_[path - leg['ball'][:2], np.full(len(tau), drop)]
            if np.linalg.norm(foot - s.head[leg['solved'][0]], axis=1).max() > 0.955 * leg['length']:
                ok = False
                break
        if ok:
            return drop
    return None


def bend(c, sign, curve, lean, trail, look):
    """A body turning: the spine curves toward the turn a few degrees per bone, the body leans into it with the head
    kept level, the head looks into it, the chains trail to the outside. sign +1 turns left. curve: degrees summed over
    the spine; look: degrees summed over the neck and the head (study 06: spine bend 10 to 20, lean 10 to 30, the
    neck and head carry most of a turn layer)."""
    for bone, share in (('spine_01', 0.2), ('spine_02', 0.35), ('chest', 0.45)):
        c.add(bone, z=sign * curve * share)
    c.add('neck', z=sign * 0.55 * look)
    c.add('head', z=sign * 0.45 * look)
    c.add('pelvis', y=sign * lean)
    c.add('chest', y=sign * 0.3 * lean)
    c.add('head', y=-sign * 0.8 * lean)
    for ch in c.skeleton.chains:
        n = len(ch['bones'])
        c.chain(ch, y=lambda u, k, n=n: -sign * trail * 8 * (0.4 + u) / n)


def gait_turn(s, kind, side, rate):
    """walk_turn_left/right and run_turn_left/right: the walk or the run with its cycle, speed and duty, on the arc of
    the declared turn rate (the inside legs step shorter, the outside longer), curved and leaning into the turn. When a
    leg cannot reach the arc the rate drops by steps of 15 deg/s; the record keeps the rate used."""
    sign = 1 if side == 'left' else -1
    if kind == 'walk':
        speed, duty, order, lift, roll = 130.0, 0.60, WALK_ORDER, 0.075, 24
        frames, drop = stride_fit(s, speed, duty, BANDS['walk']['cycle_s'], s.height * np.array([0.025, 0.04, 0.055]))
        drops = s.height * np.array([0.025, 0.04, 0.055, 0.07])
        curve, lean, trail, look = 14.0, 8.0, 1.2, 27.0
    else:
        speed, duty, order, lift, roll = 400.0, 0.46, RUN_ORDER, 0.11, 34
        frames, drop = stride_fit(s, speed, duty, BANDS['run']['cycle_s'], s.height * np.array([0.04, 0.055, 0.07, 0.085]))
        drops = s.height * np.array([0.04, 0.055, 0.07, 0.085, 0.1])
        curve, lean, trail, look = 18.0, 12.0, 2.0, 30.0
    for r in np.arange(rate, 0, -15.0):
        turn_drop = arc_fit(s, speed, sign * r, duty, frames / FPS, drops)
        if turn_drop is not None:
            break
    else:
        raise ValueError(f'no turn rate lets the legs follow the {kind} arc')
    c = Clip(f'{kind}_turn_{side}', frames, True, s, speed=speed, gait=kind, turn_rate=sign * float(r), direction=side)
    stance(c)
    # the body is lower in a turn: a hind paw as high as on the straight takes its hock into the groin
    arc_cycle(c, order, duty, frames / FPS, lift * s.height, roll, speed, sign * r, hind=0.65)
    (walk_body if kind == 'walk' else run_body)(c, max(drop, turn_drop))
    bend(c, sign, curve, lean, trail, look)
    c.add('neck', x=-1.5 * lean)                               # the leaning, turned head is carried higher
    return c


def walk_turn_left(s):
    return gait_turn(s, 'walk', 'left', 60.0)


def walk_turn_right(s):
    return gait_turn(s, 'walk', 'right', 60.0)


def run_turn_left(s):
    return gait_turn(s, 'run', 'left', 90.0)


def run_turn_right(s):
    return gait_turn(s, 'run', 'right', 90.0)


def walk_backward(s, speed=-70.0):
    """Backpedal: the walk's footfall order reversed in time, shorter steps, the planted feet moving forward at the
    declared speed; the head low and watching, the weight rolling from side to side, the chains leaning forward."""
    duty = 0.62
    drops = s.height * np.array([0.02, 0.035, 0.05])
    for frames in range(33, 17, -1):
        drop = arc_fit(s, speed, 0.0, duty, frames / FPS, drops)
        if drop is not None:
            break
    else:
        raise ValueError('no walk cycle lets the legs backpedal')
    c = Clip('walk_backward', frames, True, s, speed=speed, gait='walk', direction='backward')
    stance(c)
    order = {('back', 'l'): 0.0, ('front', 'r'): 0.25, ('back', 'r'): 0.5, ('front', 'l'): 0.75}
    arc_cycle(c, order, duty, frames / FPS, 0.06 * s.height, 16, speed, 0.0)
    w = 2 * np.pi * c.t
    h = s.height
    c.move[:, 2] = -drop + 0.006 * h * np.sin(2 * w + 0.4)
    c.move[:, 0] = 0.012 * h * np.sin(w + 0.3)
    c.add('pelvis', x=1.5, y=3.0 * np.sin(w + 0.5), z=-3.0 * np.sin(w))
    c.add('spine_01', y=-1.0 * np.sin(w), z=1.5 * np.sin(w - 0.4))
    c.add('spine_02', y=-1.6 * np.sin(w - 0.4), z=2.0 * np.sin(w - 0.8))
    c.add('chest', x=1.0 * np.sin(2 * w), y=-2.4 * np.sin(w - 0.9))
    c.add('neck', x=6 + 2.0 * np.sin(2 * w + 0.5), y=1.5 * np.sin(w - 1.4), z=4.0 * np.sin(w - 1.6))
    c.add('head', x=-4 - 1.5 * np.sin(2 * w), z=5.0 * np.sin(w - 2.0))
    c.add('jaw', x=2.0 + 2.0 * np.sin(2 * w + 1.0))
    for ch in s.chains:                                       # the chains lean into the way it goes
        c.chain(ch, x=1.5)
    sway(c, 1, 13.0)
    return c


def turn_in_place(s, side, rate=60.0):
    """turn_left/turn_right, played while the game turns the actor in place at the declared rate: the feet shuffle
    around the root one after the other, each planted ball turning about the root's vertical at -rate, the body
    twisted toward the turn, the weight rolling over the steps."""
    sign = 1 if side == 'left' else -1
    duty, sweep, wide = 0.62, 30.0, 0.035 * s.height
    frames = int(round(sweep / rate / duty * FPS))
    drop = arc_fit(s, 0.0, sign * rate, duty, frames / FPS, s.height * np.array([0.015, 0.03, 0.045, 0.06]), wide)
    if drop is None:
        raise ValueError('no stance lets the legs turn in place')
    c = Clip(f'turn_{side}', frames, True, s, gait='turn', turn_rate=sign * rate, direction=side)
    stance(c)
    order = {('back', 'l'): 0.0, ('front', 'l'): 0.25, ('back', 'r'): 0.5, ('front', 'r'): 0.75}
    if sign < 0:
        order = {('back', 'r'): 0.0, ('front', 'r'): 0.25, ('back', 'l'): 0.5, ('front', 'l'): 0.75}
    arc_cycle(c, order, duty, frames / FPS, 0.05 * s.height, 16, 0.0, sign * rate, wide)
    w = 2 * np.pi * c.t
    h = s.height
    c.move[:, 2] = -drop - 0.006 * h * (1 - np.cos(2 * w)) / 2
    c.move[:, 0] = 0.008 * h * np.sin(w + 0.6)
    c.add('pelvis', y=sign * 3.0 + 4.5 * np.sin(w + 0.3), z=-sign * 3.0 + 1.5 * np.sin(w))
    c.add('spine_01', z=sign * 2.5, y=-1.0 * np.sin(w - 0.3))
    c.add('spine_02', z=sign * 4.0 + 1.0 * np.sin(w - 0.5), y=-1.5 * np.sin(w - 0.6))
    c.add('chest', z=sign * 5.0 + 1.5 * np.sin(w - 0.9), y=sign * 3.0 - 2.5 * np.sin(w - 1.0), x=1.0 * np.sin(2 * w))
    c.add('neck', z=sign * 15.0 + 3.0 * np.sin(w - 1.3), x=2 + 1.5 * np.sin(2 * w + 0.6))
    c.add('head', z=sign * 13.0 + 3.0 * np.sin(w - 1.7), y=4.0 * np.sin(w - 1.9) - sign * 6.0, x=-2)
    c.add('jaw', x=1.5 * np.sin(2 * w - 0.4))
    for ch in s.chains:
        n = len(ch['bones'])
        c.chain(ch, y=lambda u, k, n=n: -sign * 10 * (0.4 + u) / n)
    sway(c, 1, 12.0)
    return c


def turn_left(s):
    return turn_in_place(s, 'left')


def turn_right(s):
    return turn_in_place(s, 'right')


def stretch(s):
    """Idle break. The whole animal stretches, front then rear: the
    forepaws walk far out, the chest sinks between them with the hips high, and it trembles there with a wide yawn, the
    chains drawn out forward to their tips; then it pulls itself forward over the forelegs, back hollow and head high,
    one hind leg reaching out behind it off the ground, the chains swept back; the paws step home and a shake runs from
    the head to the hips."""
    c = Clip('stretch', 148, False, s)
    t, h = c.t, s.height
    f = t * c.frames
    home, low = idle_start(s), prone_pose(s)
    bow = flow(f, (0, 0), (15, 0), (43, 1), (73, 1), (93, 0), (148, 0))
    pull = flow(f, (0, 0), (76, 0), (97, 1), (109, 1), (126, 0), (148, 0))
    yawn = flow(f, (0, 0), (40, 0), (52, 1), (66, 1), (76, 0), (148, 0))
    lie_down(c, 0.86 * bow, np.zeros_like(t), home, low)
    far = {k: dict(home[k]) for k in ('ball', 'yaw')}
    for side, sd in (('l', 1), ('r', -1)):
        far['ball'][('front', side)] = home['ball'][('front', side)] + h * np.array([0.012 * sd, -0.15, 0.0])
    step_to(c, ('front', 'l'), [(6, 17), (120, 130)], [home, far, home], 0.03)
    step_to(c, ('front', 'r'), [(15, 26), (111, 121)], [home, far, home], 0.03)
    tremble = np.sin(2 * np.pi * 9.0 * f / FPS) * np.maximum(bump(f, 46, 72), 0.8 * bump(f, 92, 111))
    # the bow: weight back over the hips, the breastbone pushed to the ground, the neck long, then up into the yawn
    c.move += np.outer(bow, [0.0, 0.035 * h, 0.012 * h]) + np.outer(pull, [0.0, -0.075 * h, -0.004 * h])
    c.move[:, 2] += 0.0012 * h * tremble
    c.add('spine_01', x=-4 * bow - 5 * pull)
    c.add('spine_02', x=-5 * bow - 6 * pull)
    c.add('chest', x=-3 * bow - 5 * pull, y=0.5 * tremble)
    c.add('pelvis', x=5 * bow - 3 * pull)
    c.add('neck', x=10 * bow - 20 * yawn - 18 * pull, z=5 * bump(f, 80, 112))
    c.add('head', x=6 * bow - 16 * yawn + 2 * pull + 0.8 * tremble, z=6 * bump(f, 80, 112))
    c.add('jaw', x=44 * yawn - 7 * bow * (1 - yawn) + 1.2 * tremble * yawn)
    # the hind leg reaches out behind, shakes and comes back to its place
    leg = ('back', 'l')
    reach = flow(f, (0, 0), (84, 0), (99, 1), (109, 1), (121, 0), (148, 0))
    c.ball[leg] += np.outer(reach, [0.02 * h, 0.205 * h, 0.125 * h]) + np.outer(0.0025 * tremble * reach, [0, 0, h])
    c.pitch[leg] += 62 * reach
    c.bias[leg] += np.outer(reach, [30.0, -26.0, 24.0, 0.0])         # straight behind it, not folded
    c.planted[leg] &= reach <= 0
    c.markers.append({'name': 'footstep_back_l', 'frame': 121})
    a, b = 121, 146                                                # the shake, from the head back
    shake = lambda late: np.sin(2 * np.pi * (f - a - late) / 6.5) * bump(f - late, a, b - 4) ** 1.2
    c.add('head', y=-10 * shake(0), z=12 * shake(0))
    c.add('neck', y=5 * shake(1), z=9 * shake(1))
    c.add('chest', y=7 * shake(2))
    c.add('spine_02', y=-5 * shake(3))
    c.add('pelvis', y=4 * shake(4))
    c.fall = {'down': bow}
    keep_feet(c)
    clear_trunk(c)
    lift_legs(c, elbows=False)
    clear_head(c)
    alive(c, 3, env=1 - 0.75 * np.maximum(bow, pull))
    for ch in s.chains:                                            # drawn out straight: forward in the bow, back in the pull
        n, sd, row = len(ch['bones']), ch['side'] or 1, min(ch['row'], 2)
        late = 2.5 * row
        out = flow(f, (0, 0), (18 + late, 0), (48 + late, 1), (70 + late, 1), (90 + late, 0), (152, 0))
        back = flow(f, (0, 0), (78 + late, 0), (99 + late, 1), (110 + late, 1), (128 + late, 0), (152, 0))
        c.chain(ch, x=lambda u, k, n=n: ((62 - 8 * row) * out * (1.5 - u) - (44 - 6 * row) * back * (0.4 + 1.2 * u) + 9 * u * tremble) / n,
                y=lambda u, k, n=n, sd=sd: sd * (30 * out * (0.6 + 0.8 * u) + 16 * back) / n)
    follow_through(c, hz=(4.2, 1.8), damp=0.45)
    del c.fall
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


AIR = {'front': (0.0, -0.40, -0.56), 'back': (0.0, 0.46, -0.72)}   # paws in the air, below the top of the leg, in leg lengths


def airborne(c, w, nose=-9.0):
    """The leap: the body stretched, forelegs tucked forward, hind legs trailing after the push, the chains streaming
    back. w: 0..1 per sample; nose: pitch of the body."""
    s, h = c.skeleton, c.skeleton.height
    w = np.broadcast_to(np.asarray(w, float), c.t.shape)
    c.move[:, 2] += 0.03 * h * w
    c.add('pelvis', x=nose * w)
    c.add('spine_01', x=-2.0 * w)
    c.add('chest', x=3.0 * w)
    c.add('neck', x=(-0.5 * nose - 8.0) * w)
    c.add('head', x=4.0 * w)
    c.add('jaw', x=5.0 * w)
    for ch in s.chains:
        n = len(ch['bones'])
        c.chain(ch, x=lambda u, k, n=n, r=ch['row']: -(58.0 - 16.0 * r) * (1.3 - 0.6 * u) / n * w)


def paws_in_air(c, w, drift=None):
    for key, leg in c.skeleton.legs.items():
        loose = np.array(AIR[key[0]]) * leg['length']
        extra = np.zeros((c.frames + 1, 3)) if drift is None else drift(key) * leg['length']
        hang(c, key, w[key[0]] if isinstance(w, dict) else w, loose + extra, 42.0 if key[0] == 'front' else 48.0)


def jump_start(s):
    """Sinks deep over loaded legs, then drives up: the head and the chest rise first with the forelegs tucking in, the
    hind legs push to full length and leave the ground last; it ends in the leap jump_loop holds."""
    c = Clip('jump_start', 11, False, s)
    lay(c, idle_start(s))
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    alive(c, 1, env=0.4)
    load = flow(t, (0, 0), (F(4), 1), (F(8), 0), (1, 0))
    push = flow(t, (0, 0), (F(4), 0), (F(9), 0.9), (1, 1))
    c.move[:, 2] += h * (-0.13 * load + 0.04 * push)
    c.move[:, 1] += h * (0.045 * load - 0.06 * push)
    c.add('pelvis', x=4 * load - 13 * push)
    c.add('spine_02', x=-4 * load)
    c.add('chest', x=5 * load - 3 * bump(t, F(4), F(10)))
    c.add('neck', x=-6 * load - 12 * bump(t, F(4), 1.05))
    c.add('head', x=-6 * load)
    c.add('jaw', x=-14 * load + 10 * bump(t, F(4), 1.05))
    airborne(c, push, nose=-9.0)
    for ch in s.chains:
        n = len(ch['bones'])
        c.chain(ch, x=lambda u, k, n=n: -26 * load * (0.5 + u) / n)
    paws_in_air(c, {'front': flow(t, (0, 0), (F(5), 0), (F(10), 1), (1, 1)), 'back': flow(t, (0, 0), (F(8), 0), (1, 1))})
    follow_through(c, hz=(5.5, 2.6), damp=0.45, ends=(0.0, 0.0))
    c.mark('takeoff', F(9))
    c.joins = {'start': ('idle', 0)}
    return c


def jump_loop(s):
    """In the air, looped: the leap held, the legs drifting, the body floating a little, the chains fluttering."""
    c = Clip('jump_loop', 24, True, s)
    lay(c, idle_start(s))
    w = 2 * np.pi * c.t
    h = s.height
    airborne(c, 1.0)
    c.move[:, 2] += 0.006 * h * np.sin(w)
    c.add('pelvis', x=1.6 * np.sin(w - 0.4), y=1.5 * np.sin(w + 0.8))
    c.add('chest', x=-1.5 * np.sin(w - 0.9))
    c.add('neck', x=2.5 * np.sin(w - 1.2), z=1.5 * np.sin(w))
    c.add('head', x=-1.5 * np.sin(w - 1.6))
    c.add('jaw', x=2 * np.sin(w))
    phase = {('front', 'l'): 0.0, ('front', 'r'): 1.3, ('back', 'l'): 2.2, ('back', 'r'): 3.3}
    paws_in_air(c, 1.0, lambda key: np.stack([0 * w, 0.05 * np.sin(w + phase[key]), 0.035 * np.sin(w + phase[key] + 1.0)], -1))
    for key in s.legs:
        c.planted[key][:] = False
    sway(c, 1, 9.0, lag=1.1, side=0.5)
    sway(c, 2, 4.0, phase=0.7, fine=0.0)
    return c


def jump_land(s):
    """Comes down from the leap: the forelegs reach for the ground and take it first, the hind feet two frames later, the
    whole weight sinks deep into the legs with the head dipping after it and the chains whipping down, then it rises
    into the idle start pose."""
    c = Clip('jump_land', 20, False, s)
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    start, home = snapshot(jump_loop(s), 0), idle_start(s)
    lay(c, start)
    touch = {'front': 3, 'back': 5}
    lay(c, home, {'trunk': flow(t, (0, 0), (F(5), 0.9), (F(9), 1), (1, 1)), 'head': flow(t, (0, 0), (F(9), 1), (1, 1)),
                  'chains': flow(t, (0, 0), (F(10), 0.9), (1, 1)), 'front': keys(t, (0, 0), (F(touch['front']), 1), (1, 1)),
                  'back': keys(t, (0, 0), (F(touch['back']), 1), (1, 1))}, minus=start)
    hit = flow(t, (0, 0), (F(2), 0), (F(7), 1), (F(18), 0), (1, 0))
    late = flow(t, (0, 0), (F(4), 0), (F(9), 1), (F(19), 0), (1, 0))
    c.move[:, 2] += -0.15 * h * hit
    c.move[:, 1] += -0.03 * h * hit
    c.add('pelvis', x=7 * bump(t, F(1), F(8)) - 2 * hit)
    c.add('spine_02', x=-3 * hit)
    c.add('chest', x=5 * hit)
    c.add('neck', x=17 * late - 12 * bump(t, F(1), F(6)))
    c.add('head', x=-9 * late)
    c.add('jaw', x=12 * hit)
    for key in s.legs:
        c.planted[key] = t * c.frames >= touch[key[0]] - 1e-9
        c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': touch[key[0]]})
    clear_head(c)
    fell = np.zeros((c.frames + 1, 3))                             # the fall the game stops at the touch
    fell[:, 2] = 0.09 * np.maximum(3 - t * c.frames, 0)
    follow_through(c, hz=(4.6, 2.0), damp=0.4, carry=fell, ends=(0.0, 0.3))
    c.mark('land', F(touch['front']))
    c.joins = {'end': ('idle', 0)}
    return c


def paddle(c, key, cycles, start, reach, depth, base, curl):
    """A dog paddle: the paw reaches forward, pulls down and back (the power stroke), folds and comes forward high."""
    ph = 2 * np.pi * (cycles * c.t - start)
    c.ball[key][:, 1] += base[0] - reach * np.cos(ph)
    c.ball[key][:, 2] += base[1] - depth * np.sin(ph)
    rec = np.maximum(0.0, -np.sin(ph))
    c.pitch[key] += curl * rec - 8 * np.maximum(0.0, np.sin(ph))
    c.fold[key] = 0.25 + 0.75 * rec
    c.planted[key] = np.zeros(c.frames + 1, bool)


def swim(s, name, frames, cycles, speed=0.0, side=None, rate=0.0):
    """Swim loops: the body floats with the front up and the head held high, the legs paddle under it (no ground),
    the spine undulates, the chains float and undulate (streaming back when it moves). The water line (metres above
    the rest ground, where the game holds the surface) is set a margin under the lowest top of the back."""
    sign = {'left': 1, 'right': -1}.get(side, 0)
    c = Clip(name, frames, True, s, speed=speed, gait='swim', turn_rate=sign * rate,
             direction=side or ('forward' if speed else None))
    stance(c)
    h = s.height
    w = 2 * np.pi * c.t
    stroke = 2 * np.pi * cycles * c.t
    fast = 1.0 if speed else 0.55
    for key in s.legs:
        front = key[0] == 'front'
        outside = 1.0 + 0.2 * sign * (-leg_side(s, key))
        start = {('front', 'l'): 0.0, ('front', 'r'): 0.5, ('back', 'r'): 0.12, ('back', 'l'): 0.62}[key]
        paddle(c, key, cycles, start, (0.15 if front else 0.13) * h * fast * outside, (0.06 if front else 0.05) * h * fast,
               ((-0.03 if front else 0.10) * h, (0.14 if front else 0.08) * h), 50 if front else 40)
    c.move[:, 2] = 0.006 * h * np.sin(2 * stroke - 0.8)            # floating
    c.add('pelvis', x=-7 - 1.5 * np.sin(2 * stroke), y=7.0 * np.sin(w + 0.3), z=3.0 * np.sin(w))
    c.add('spine_01', z=-4.0 * np.sin(w - 0.4), y=-2.0 * np.sin(w))
    c.add('spine_02', z=-5.0 * np.sin(w - 0.9), x=1.0 * np.sin(2 * stroke), y=-3.0 * np.sin(w - 0.4))
    c.add('chest', z=-5.0 * np.sin(w - 1.4), y=-6.0 * np.sin(w - 0.8))
    c.add('neck', x=-22 + 2.0 * np.sin(2 * stroke + 0.6), z=2.5 * np.sin(w - 2.0))
    c.add('head', x=12 - 1.5 * np.sin(2 * stroke + 0.3), y=3.0 * np.sin(w - 2.4), z=3.0 * np.sin(w - 2.4))
    c.add('jaw', x=2.0 + 2.0 * np.sin(w + 1.0))
    for ch in s.chains:
        n = len(ch['bones'])
        # laid back from the root (the root bones carry most of it, so the chain lies over the water instead of
        # standing up and curling at the tip): about 70 deg down the chain when moving, 35 deg afloat
        c.chain(ch, x=lambda u, k, n=n: (-70.0 if speed else -35.0) * (1.5 - u) / n)
    sway(c, 1, 16.0, lag=1.15, side=0.7)
    sway(c, 2, 5.0, phase=0.6, fine=0.0, lag=1.3)
    if sign:
        bend(c, sign, 16.0, 6.0, 1.5, 22.0)
    # the ridge of the back: the upper tenth of the spine's skin (spikes and humps aside); the water 2 % of the height
    # under it, and under the top of the head by 4.5 % at least
    back = s.verts(('spine_01', 'spine_02')) if s.mesh is not None else None
    skull = s.verts(('head',)) if s.mesh is not None else None
    _, G, H, _ = evaluate(c)
    if back is not None:
        top = min(float(np.percentile(skin(s, G, H, f, back)[:, 2], 90)) for f in range(0, c.frames + 1, 3))
        head = min(float(skin(s, G, H, f, skull)[:, 2].max()) for f in range(0, c.frames + 1, 3))
    else:
        top = float(H[:, [s.index[b] for b in ('spine_01', 'spine_02')], 2].max(1).min())
        head = float(H[:, s.index['head'], 2].min())
    c.water_line = round(min(top - 0.02 * h, head - 0.045 * h), 3)
    c.facts = {'back_top_min_m': round(top, 3), 'head_top_min_m': round(head, 3)}
    return c


def leg_side(s, key):
    return s.legs[key]['side']


def swim_idle(s):
    return swim(s, 'swim_idle', 60, 2)


def swim_forward(s):
    return swim(s, 'swim_forward', 60, 2, speed=150.0)


def swim_turn_left(s):
    return swim(s, 'swim_turn_left', 60, 2, speed=150.0, side='left', rate=60.0)


def swim_turn_right(s):
    return swim(s, 'swim_turn_right', 60, 2, speed=150.0, side='right', rate=60.0)


def forearms(c, yaw, ahead=0.27, out=0.08):
    """Lay the forearms on the ground ahead of the shoulders of a chest that lies turned by yaw degrees: each paw as far
    ahead of its own shoulder as leaves its elbow on the ground (further ahead the elbow would go under the ground)."""
    s = c.skeleton
    size = s.height / 2.475
    away = turn(z=np.array([yaw]))[0]
    _, _, H, _ = evaluate(c)
    for key, leg in s.legs.items():
        if key[0] != 'front':
            continue
        place = away @ np.array([leg['side'] * out, -ahead, 0.0]) * size
        c.ball[key][:, :2] += (H[:, leg['solved'][0]] + place - H[:, leg['foot']])[:, :2]
        c.yaw[key] += yaw
        elbow = s.verts([s.names[b] for b in leg['solved'][:2]])
        for _ in range(20):
            _, G, H1, _ = evaluate(c)
            if float(skin(s, G, H1, -1, elbow)[:, 2].min()) > -0.004 * size:
                break
            c.ball[key] += away @ np.array([0.0, 0.015, 0.0]) * size


# a loose chain, per row and side (degrees in all): how far it falls outward, how far it leans along the body (+ toward
# the head) and the curl of its outer half (+ toward the head once it lies). No two alike: one goes around the head, one
# along the back, some over the ribs; six chains that fall the same way look like a machine
LOOSE = {(0, 1): (110.0, 75.0, 130.0), (0, -1): (100.0, -120.0, 80.0), (1, 1): (-130.0, -70.0, -120.0),
         (1, -1): (150.0, 10.0, 170.0), (2, 1): (100.0, -30.0, 160.0), (2, -1): (-100.0, 40.0, 120.0)}


def loosen(c, w, lead=1.0):
    """Add the shape a loose chain falls into (LOOSE) to the chains, w (0..1, per sample); lead: how much of the way it
    is led down by the muscles (0: only the curl)."""
    for ch in c.skeleton.chains:
        n, sd = len(ch['bones']), ch['side'] or 1
        fall, along, curl = LOOSE[(min(ch['row'], 2), sd)]
        u = np.linspace(0, 1, n)
        early, late = np.maximum(1 - 1.9 * u, 0) + 1e-3, np.maximum(u - 0.35, 0) + 1e-3
        early, late = lead * early / early.sum(), late / late.sum()
        c.chain(ch, x=lambda u, k: w * (along * early[k] + curl * late[k]), y=lambda u, k: w * sd * fall * early[k])


def curled_up(s, side=1):
    """Asleep on the belly, rolled a little onto one hip and curled: the forearms flat in front of the chest, the hind
    legs folded beside the belly, the neck around to one side with the chin on the ground and the mouth shut; the chains are only
    the curl a loose chain falls into (LOOSE), where they come to lie is up to drape."""
    c = Clip('_sleep', 2, False, s)
    lay(c, idle_start(s))
    down = np.ones(c.frames + 1)
    c.add('pelvis', y=-side * 7.0, z=-side * 5.0)
    c.add('spine_01', z=side * 6.0)
    c.add('spine_02', z=side * 8.0, y=side * 2.0)
    c.add('chest', z=side * 9.0, y=side * 3.0)
    c.add('neck', z=side * 30.0)
    c.add('head', z=side * 26.0, y=side * 6.0)
    c.add('jaw', x=-21.0)
    fold_legs(c, 1.0, out=(0.05, 0.30))
    rest_on(c, down)
    forearms(c, side * 45.0)                                   # along the head, so it lies beside the paw and not on it
    lift_legs(c, last=False, elbows=False)
    c.add('head', x=20.0)                                      # the chin comes down, not the throat
    head_down(c, down)
    loosen(c, 1.0)
    for key in s.legs:
        c.planted[key][:] = True
    return snapshot(c, -1)


def sleep_pose(s):
    """The pose the sleep starts on and is left from: the first sample of the loop."""
    return snapshot(sleep_loop(s), 0)


def lift_legs(c, rounds=5, last=True, elbows=True):
    """Raise the ball of a leg on the frames where that leg's skin would pass through the ground (a folding leg is as
    thick as it is). The first and the last frame stay as they are: they are
    the poses the clip joins (last=False: the end is free). elbows=False: the forelegs answer for their paws only (a paw
    raised over an elbow that lies on the ground would push the elbow down)."""
    s = c.skeleton
    if s.mesh is None:
        return
    inside = np.minimum(1.0, 6 * (np.minimum(c.t, 1 - c.t) if last else c.t))
    parts = {key: s.verts([s.names[b] for b in (*leg['solved'][0 if elbows or key[0] == 'back' else 2:], leg['foot'], leg['toe'])])
             for key, leg in s.legs.items()}
    ridden = np.zeros(c.frames + 1)
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        sunk = {key: np.array([max(0.0, -float(skin(s, G, H, f, v)[:, 2].min())) for f in range(c.frames + 1)])
                for key, v in parts.items()}
        if max((v * inside).max() for v in sunk.values()) < 0.005:
            break
        for key, v in sunk.items():
            free = c.given[key][0] if key in c.given else 0.0      # a leg moved in its joints: the body rides over it
            c.ball[key][:, 2] += v * inside * (1 - free)
            c.move[:, 2] += 0.5 * v * inside * free
            ridden += 0.5 * v * inside * free
    if ridden.any():                                               # it heaves itself up ahead of the leg, in one push
        f = np.arange(c.frames + 1)
        push = np.exp(-0.5 * ((f[:, None] - f[None]) / 5.0) ** 2) * ridden[None]
        k = np.clip((f - c.physics[1]) / 7, 0, 1)
        c.move[:, 2] += push.max(1) * k * k * (3 - 2 * k) - ridden


def ride_over(c, bones, allowed, rounds=4):
    """The body rides up over those of its bones whose skin would be pressed further than allowed (metres) through the
    ground."""
    s = c.skeleton
    if s.mesh is None:
        return
    own = s.verts(bones)
    f = np.arange(c.frames + 1)
    near = np.exp(-0.5 * ((f[:, None] - f[None]) / 4.0) ** 2)
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        sunk = np.array([max(0.0, -float(skin(s, G, H, k, own)[:, 2].min()) - allowed) for k in f])
        if sunk.max() < 0.004:
            break
        c.move[:, 2] += (near * sunk[None]).max(1)


def over_elbows(c):
    """The body rides up over a foreleg whose elbow would be pressed through the ground while it lets itself down."""
    s = c.skeleton
    ride_over(c, [s.names[b] for key, leg in s.legs.items() if key[0] == 'front' for b in leg['solved'][:2]], 0.006 * s.height)


def over_roots(c):
    """A body that fell on the root of a chain lies on it: the fall is measured on the body alone, and a root cannot turn
    out of the way as the rest of the chain does. It may be pressed in as far as a lying chain."""
    ride_over(c, [ch['bones'][0] for ch in c.skeleton.chains], 0.014 * c.skeleton.height)


def over_ground(c, rounds=3):
    """Lift a chain that lies, turned about its root, by what its skin sinks into the ground: between two poses that lie
    on the ground the way of a blend goes through it. Its ends stay: they do not sink more than a lying chain does."""
    s = c.skeleton
    if s.mesh is None:
        return
    allowed = 0.014 * s.height
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        deep = False
        for ch in s.chains:
            ids, own = [s.index[b] for b in ch['bones']], s.verts(ch['bones'])
            root, up = H[:, ids[0]], np.array([0.0, 0.0, 1.0])
            turned = np.zeros((c.frames + 1, 3))
            for k in range(c.frames + 1):
                P = skin(s, G, H, k, own)
                i = P[:, 2].argmin()
                sunk = -float(P[i, 2]) - allowed
                if sunk > 0:
                    way = P[i] - root[k]
                    flat = max(float(np.hypot(way[0], way[1])), 0.1 * s.height)
                    turned[k] = np.cross([way[0], way[1], 0.0], up) / flat * min(sunk / flat, 0.3)
            if np.any(turned):
                deep = True
                above, bone = G[:, s.parent[ids[0]]], ch['bones'][0]
                c.rot[bone] = euler_of(np.swapaxes(above, 1, 2) @ limp_body.exp_map(turned) @ G[:, ids[0]])
        if not deep:
            break


def lie_down(c, front, rear, home, lying):
    """The body between the standing pose home and the pose lying: front and rear (0 up .. 1 down, per sample) go down
    separately, the trunk pitching about the hips while only one of them is down. The paws are left to the caller."""
    s = c.skeleton
    lay(c, home)
    lay(c, lying, {'trunk': rear, 'front': front, 'back': rear}, minus=home)
    drop = float(home['move'][2] - lying['move'][2])
    lead = front - rear                                            # sitting (front up) the forelegs only reach so far
    pitch = tilt_angle(s, 0.86 * drop) * np.where(lead > 0, 0.66 * lead, 0.62 * lead)
    c.add('pelvis', x=pitch)
    c.add('neck', x=-0.7 * pitch)                                  # the head keeps its level while the trunk pitches
    c.add('head', x=-0.25 * pitch)
    for key in s.legs:                                             # a leg starts to bend the way it will lie at once
        early = np.sin(0.5 * np.pi * np.clip(2.6 * (front if key[0] == 'front' else rear), 0, 1))
        c.bias[key][:] = home['bias'][key] + np.outer(early, lying['bias'][key] - home['bias'][key])


def step_to(c, key, times, places, lift):
    """The paw goes from place to place (poses, one more than times), one low step between the samples (a, b) of each
    times, and holds its place before, between and after."""
    s = c.skeleton
    f = c.t * c.frames
    c.ball[key][:], c.yaw[key][:] = places[0]['ball'][key], places[0]['yaw'][key]
    c.planted[key] = np.ones(c.frames + 1, bool)
    for (a, b), p, q in zip(times, places, places[1:]):
        go = keys(f, (a, 0), (b, 1))
        up = np.where((f > a) & (f < b), np.sin(np.pi * np.clip((f - a) / (b - a), 0, 1)), 0.0)
        c.ball[key] += np.outer(go, q['ball'][key] - p['ball'][key])
        c.yaw[key] += go * (q['yaw'][key] - p['yaw'][key])
        c.ball[key][:, 2] += lift * s.height * up
        c.pitch[key] += 22 * up
        c.planted[key] &= up <= 0
        c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(b)})


@lru_cache(maxsize=2)
def falling_asleep(s, after=64):
    """Lies down as an animal does (third version; in the second one the forelegs folded in the air under a hovering
    body, and a paw jumped 66 cm in one frame): it sniffs the spot, walks the forepaws forward one after the other and
    lets itself down on its elbows with the hips still up, the hind legs step in and fold, the hip drops to one side;
    the neck comes around, the chin goes down last with a long breath out, and the chains sink over its back and onto the
    ground as it falls asleep. after: samples more than the clip has, for the chains to come to rest."""
    c = Clip('sleep_enter', 126 + after, False, s)
    t, h = c.t * c.frames / 126, s.height
    F = lambda f: f / 126
    home, lying = idle_start(s), curled_up(s)
    front = flow(t, (0, 0), (F(18), 0), (F(50), 1), (2, 1))
    rear = flow(t, (0, 0), (F(46), 0), (F(80), 1), (2, 1))
    lie_down(c, front, rear, home, lying)
    curl = flow(t, (0, 0), (F(52), 0), (F(106), 1), (2, 1))
    lay(c, lying, {'head': curl}, minus=home)
    sniff = flow(t, (0, 0), (F(12), 1), (F(20), 0.75), (F(28), 0.9), (F(46), 0), (2, 0))
    carry = flow(t, (0, 0), (F(40), 0), (F(62), 1), (F(80), 0.75), (F(108), 0), (2, 0))
    c.add('neck', x=16 * sniff - 26 * carry, z=5 * np.sin(2 * np.pi * t * 126 / 22) * sniff)
    c.add('head', x=8 * sniff + 4 * carry)
    c.add('jaw', x=5 * bump(t, F(82), F(118)) - 6 * sniff)
    sigh = bump(t, F(98), F(124))
    c.add('chest', x=1.8 * sigh)
    c.add('spine_02', x=-2.2 * sigh)
    square = {k: dict(lying[k]) for k in ('ball', 'yaw')}          # on its elbows, before the hip rolls over
    square['ball'][('front', 'r')] = lying['ball'][('front', 'l')] * [-1, 1, 1]
    square['yaw'][('front', 'r')] = 0.0
    step_to(c, ('front', 'l'), [(8, 19)], [home, lying], 0.028)
    step_to(c, ('front', 'r'), [(17, 28), (56, 69)], [home, square, lying], 0.028)
    step_to(c, ('back', 'l'), [(40, 51)], [home, lying], 0.028)
    step_to(c, ('back', 'r'), [(49, 60)], [home, lying], 0.028)
    c.fall = {'down': np.minimum(front, rear)}
    keep_feet(c)
    clear_trunk(c)
    lift_legs(c, last=False, elbows=False)
    over_elbows(c)
    clear_head(c)
    chains = flow(t, (0, 0), (F(30), 0), (F(84), 1), (2, 1))      # they are laid down first, then let go
    lay(c, lying, {'chains': chains}, minus=home)
    alive(c, 3, env=1 - chains)
    drape(c, flow(t, (0, 0), (F(56), 0), (F(98), 1), (2, 1)), ends=(0.0, 0.0))
    return c


def sleep_enter(s):
    """falling_asleep up to the first sample of the loop: what the chains still move after it is spread over the end."""
    long, n = falling_asleep(s), 127
    c = Clip('sleep_enter', n - 1, False, s)
    c.rot = {bone: r[:n].copy() for bone, r in long.rot.items()}
    c.move = long.move[:n].copy()
    for name in (*LEG_CURVES, 'planted'):
        for key in s.legs:
            getattr(c, name)[key] = getattr(long, name)[key][:n].copy()
    c.markers = [dict(m) for m in long.markers]
    c.fall = {'down': long.fall['down'][:n]}
    asleep = sleep_pose(s)
    late = keys(c.t, (0, 0), (0.72, 0), (1, 1))
    for bone, r in c.rot.items():
        end = turn(*asleep['rot'][bone])
        c.rot[bone] = euler_of(between(turn(*r.T), np.broadcast_to(end, (n, 3, 3)), late))
    c.move += np.outer(late, asleep['move'] - c.move[-1])
    for name in LEG_CURVES:
        for key in s.legs:
            curve = getattr(c, name)[key]
            left = asleep[name][key] - curve[-1]
            curve += np.outer(late, left) if curve.ndim == 2 else late * left
    over_ground(c)
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return c


@lru_cache(maxsize=2)
def sleep_loop(s):
    """Asleep, looped (8.67 s): three slow deep breaths that lift the back and puff the jaw; the chains lie where they
    fell, limp (drape), carried by the ribs that breathe under them, two of them twitch in a dream, a hind paw kicks."""
    c = Clip('sleep_loop', 260, True, s)
    t, h = c.t, s.height
    lay(c, snapshot(falling_asleep(s), -1))
    phase = (3 * t) % 1.0                                      # three breaths: a quicker inhale, a long exhale
    breath = np.where(phase < 0.4, keys(phase / 0.4, (0, 0), (1, 1)), keys((phase - 0.4) / 0.6, (0, 1), (1, 0)))
    c.move[:, 2] += 0.01 * h * breath
    c.add('spine_02', x=-2.5 * breath)
    c.add('chest', x=2.0 * breath)
    c.add('jaw', x=3.0 * (1 - np.cos(2 * np.pi * 3 * t - 0.5)) / 2)
    limp = np.ones((c.frames + 1, len(s.chains)))
    for k, ch in enumerate(s.chains):
        n, sd, at = len(ch['bones']), ch['side'] or 1, {(1, 1): 0.62, (2, -1): 0.31}.get((ch['row'], ch['side']))
        if at:
            awake = np.exp(-0.5 * ((t - at) / 0.022) ** 2)
            jerk = np.exp(-0.5 * ((t - at) / 0.010) ** 2) - 0.6 * np.exp(-0.5 * ((t - at - 0.03) / 0.012) ** 2)
            limp[:, k] -= 0.55 * awake
            c.chain(ch, x=lambda u, k, n=n: 90 * u * jerk / n, y=lambda u, k, n=n, sd=sd: -sd * 40 * u * jerk / n)
    kick = bump(t, 0.78, 0.82) + 0.6 * bump(t, 0.83, 0.86)
    c.ball[('back', 'l')][:, 2] += 0.012 * h * kick
    c.pitch[('back', 'l')] += 15 * kick
    c.planted[('back', 'l')] &= kick <= 0
    drape(c, limp, ends=(0.0, 0.0))
    c.joins = {'start': ('sleep_loop', 0)}
    return c


def sleep_exit(s):
    """Wakes and stands: the head comes up and around, the forelegs push the chest up, the hind legs follow, the chains
    gather themselves off the ground, and a shake runs from the head to the hips before it stands in the idle pose."""
    c = Clip('sleep_exit', 81, False, s)
    t, h = c.t, s.height
    F = lambda f: f / c.frames
    home, lying = idle_start(s), sleep_pose(s)
    front = flow(t, (0, 1), (F(16), 1), (F(38), 0), (1, 0))
    rear = flow(t, (0, 1), (F(32), 1), (F(54), 0), (1, 0))
    lie_down(c, front, rear, home, lying)
    lay(c, lying, {'head': flow(t, (0, 1), (F(3), 1), (F(27), 0), (1, 0))}, minus=home)
    alert = flow(t, (0, 0), (F(4), 0), (F(20), 1), (F(34), 0.6), (F(52), 0), (1, 0))
    c.add('neck', x=-18 * alert)
    c.add('head', x=6 * alert, z=-10 * bump(t, F(16), F(40)))
    c.add('jaw', x=20 * bump(t, F(18), F(38)))
    a, b = F(55), F(78)
    wave = lambda late: np.sin(2 * np.pi * ((t - a) * c.frames - late) / 7) * bump(t - F(late), a, b - F(3)) ** 1.3
    c.add('head', y=-9 * wave(0), z=12 * wave(0))
    c.add('neck', y=5 * wave(1), z=9 * wave(1))
    c.add('chest', y=8 * wave(2))
    c.add('spine_02', y=-5 * wave(3))
    c.add('pelvis', y=5 * wave(4))
    steps = {('front', 'l'): (18, 28), ('front', 'r'): (25, 35), ('back', 'l'): (36, 46), ('back', 'r'): (43, 53)}
    for key, (f0, f1) in steps.items():
        step_to(c, key, [(f0, f1)], [lying, home], 0.03)
    c.out['front', 'l'] += 8 * bump(t, F(18), F(28))               # from beside the head, round the breast
    c.fall = {'down': np.minimum(front, rear)}
    keep_feet(c)
    clear_trunk(c)
    lift_legs(c, elbows=False)
    clear_head(c)
    chains = flow(t, (0, 1), (F(10), 1), (F(52), 0), (1, 0))
    lay(c, lying, {'chains': chains}, minus=home)
    alive(c, 1, env=1 - chains)
    drape(c, flow(t, (0, 1), (F(8), 1), (F(40), 0), (1, 0)), hz=(3.8, 1.7), ends=(0.0, 0.14))
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return c


def death_start(s):
    """The blow before the ragdoll: the body is thrown back with the head up
    and the jaws open in a scream, the chains spasm, the hind legs start to buckle and the body starts to tip; it is
    still moving on the last frame, where the `ragdoll` marker hands it to the physics."""
    c = Clip('death_start', 18, False, s)
    lay(c, idle_start(s))
    t, h = c.t, s.height
    hit = settle(c, (0, 0), (0.2, 1), (0.6, 0.65), (1, 0.5))
    buckle = np.clip((t - 0.25) / 0.75, 0, 1) ** 2
    alive(c, 1, env=1 - 0.8 * buckle)
    c.move[:, 1] += 0.05 * h * hit
    c.move[:, 0] += 0.02 * h * buckle
    c.move[:, 2] += -0.03 * h * hit - 0.09 * h * buckle
    c.add('pelvis', x=-10 * buckle, y=9 * buckle)
    c.add('spine_02', x=3 * hit, y=3 * buckle)
    c.add('chest', x=-7 * hit + 5 * buckle, y=3 * buckle)
    c.add('neck', x=-24 * hit + 10 * buckle, z=-6 * hit, y=-4 * buckle)
    c.add('head', x=-10 * hit, z=-6 * hit)
    c.add('jaw', x=30 * hit)
    c.add('scapula_l', x=4 * buckle)
    for ch in s.chains:
        n, sd = len(ch['bones']), ch['side'] or 1
        lag = lambda u: keys(t - 0.1 * u, (0, 0), (0.16, -1), (0.5, 0.7), (1, 0.15))
        c.chain(ch, x=lambda u, k, n=n: 90 * (0.5 + u) * lag(u) / n,
                y=lambda u, k, n=n, sd=sd: sd * 30 * (0.3 + u) * bump(t - 0.06 * u, 0.1, 0.7) / n)
    keep_feet(c)
    follow_through(c, hz=(3.8, 1.6), damp=0.3, limp=0.6 * buckle, ends=(0.0, 0.0))
    c.mark('remove_collidability', 0.25)                       # 150 ms, as the study's deaths (06, section 8)
    c.mark('ragdoll', 1.0)
    c.joins = {'start': ('idle', 0)}
    return c


def parts():
    """The whole set as (function, arguments after the skeleton); reactions gives several clips."""
    try:
        from .chain_quadruped_passages import PASSAGES             # they build on this module
        from .chain_quadruped_variants import VARIANTS
    except ImportError:
        from chain_quadruped_passages import PASSAGES
        from chain_quadruped_variants import VARIANTS
    return [(idle,), (walk,), (run,), (lash,), (bite,), (reactions,), (death,), (knockdown, True), (knockdown, False),
            (stretch,), (walk_backward,), (walk_turn_left,), (walk_turn_right,), (run_turn_left,), (run_turn_right,),
            (turn_left,), (turn_right,), (jump_start,), (jump_loop,), (jump_land,), (swim_idle,), (swim_forward,),
            (swim_turn_left,), (swim_turn_right,), (sleep_enter,), (sleep_loop,), (sleep_exit,), (death_start,),
            *VARIANTS, *PASSAGES]


def clips_of(part):
    """The names of the clips a part of the set makes."""
    fn, *rest = part
    name, tail = fn.__name__, lambda k: f'_{k + 1}' if k else ''
    if name == 'reactions':
        return ['flinch_front', 'flinch_back', 'flinch_left', 'flinch_right', 'hit_reaction']
    if name in ('lash', 'bite', 'claw_left', 'claw_right', 'stab', 'sweep', 'pounce'):
        return [f'attack_{name}']
    return [{'knockdown': lambda forward: 'knockdown_' + ('forward' if forward else 'back'),
             'death_start_of': lambda death, frames: death.__name__.replace('death_', 'death_start_'),
             'start': lambda gait: f'{gait}_start', 'stop': lambda gait, k: f'{gait}_stop{tail(k)}',
             'change': lambda a, b, k: f'{a}_to_{b}{tail(k)}'}.get(name, lambda *_: name)(*rest)]


# ---- measurement -------------------------------------------------------------------------------------------------

def legs_inside(clip, G, H):
    """{leg in part: [cm, frame]}: how deep a leg enters the trunk, the rib cage, the head or another leg, beyond what the
    rest pose has, at the worst of all its frames."""
    s, found = clip.skeleton, {}
    for f in range(clip.frames + 1):
        for (leg, part), (d, _) in s.contacts().enter(skin(s, G, H, f)).items():
            if d > found.get(f'{leg} in {part}', (0, 0))[0]:
                found[f'{leg} in {part}'] = (d, f)
    return {k: [round(100 * d, 1), f] for k, (d, f) in sorted(found.items()) if d > 0.001}


def measure(clip, D, G, H):
    """The measured numbers of one clip, read back from the evaluated bones."""
    s, n = clip.skeleton, clip.frames + 1
    out = {'frames': clip.frames, 'seconds': round(clip.frames / FPS, 4), 'loop': clip.loop, 'declared_speed_cm_s': clip.speed}
    turned = np.abs(D - D[:1]).max((0, 2, 3)) > 1e-5
    out['moving_bone_share'] = round(float(turned.mean()), 4)
    out['chains_move'] = bool(all(turned[s.index[b]] for c in s.chains for b in c['bones']))
    out['root_still'] = bool(not turned[s.index['root']])
    out['closure'] = round(float(np.linalg.norm(H[-1] - H[0], axis=1).max() / s.height), 6)
    step = np.linalg.norm(np.diff(H, axis=0), axis=2).max(1)
    out['largest_step_m'] = round(float(step.max()), 4)
    if clip.physics and clip.physics[1] < clip.frames:             # the seam where the authored motion takes the body over
        body = [i for i, n in enumerate(s.names) if not n.startswith('chain_')]
        seam = clip.physics[1]
        out['seam_step_m'] = round(float(np.linalg.norm(H[seam + 1, body] - H[seam, body], axis=1).max()), 4)
    out['feet'], ratios, turns, slip, drag = {}, [], [], 0.0, 0.0
    if clip.turn_rate:
        out['declared_turn_rate_deg_s'] = clip.turn_rate
    # what the game gives the actor: speed toward its front (-Y), the travel curve, and the turn about the vertical
    time, rate = np.arange(n) / FPS, np.radians(clip.turn_rate)
    v = clip.speed / 100.0
    heading = rate * time
    if rate:
        path = np.stack([v / rate * (1 - np.cos(heading)), -v / rate * np.sin(heading)], -1)
        centre = np.array([v / rate, 0.0])
    else:
        path = np.stack([np.zeros(n), -v * time], -1)
    path[:, 1] -= clip.travel / 100.0
    cos_, sin_ = np.cos(heading), np.sin(heading)
    for key, leg in s.legs.items():
        ball = H[:, leg['toe']] * 100
        low = ball[:, 2] <= leg['ball'][2] * 100 + 0.5
        q = ball[:, :2] / 100
        world = np.stack([cos_ * q[:, 0] - sin_ * q[:, 1], sin_ * q[:, 0] + cos_ * q[:, 1]], -1) + path
        both = low[1:] & low[:-1]
        foot = {'duty': round(float(low[:-1].mean()), 4) if clip.loop else round(float(low.mean()), 4)}
        if clip.speed or clip.turn_rate or clip.gait:
            foot['contacts'] = int(np.sum(low[:-1] & ~np.roll(low[:-1], 1)))
        if clip.speed and not rate:
            back = np.diff(ball[:, 1])[both] * FPS
            foot['planted_speed_cm_s'] = round(float(np.median(back)), 2) if both.any() else None
            if both.any():
                ratios.append(float(np.median(back)) / clip.speed)
        if rate and both.any():
            ang = np.degrees(np.unwrap(np.arctan2(q[:, 1] - centre[1], q[:, 0] - centre[0])))
            spin = float(np.median(np.diff(ang)[both] * FPS))
            foot['planted_turn_deg_s'] = round(spin, 2)
            turns.append(spin / -clip.turn_rate)
        held = both & clip.planted[key][1:] & clip.planted[key][:-1]
        if held.any():
            drift = (np.linalg.norm(np.diff(world, axis=0), axis=1) * 100)[held]
            foot['worst_slip_cm_per_frame'] = round(float(drift.max()), 3)
            slip = max(slip, float(drift.max()))
        out['feet']['_'.join(key)] = foot
        near = ball[:, 2] <= (leg['ball'][2] + 0.006 * s.height) * 100     # as good as on the ground
        if clip.physics:                                           # a body that falls slides; a leg that lives does not
            near[clip.physics[0]:clip.physics[1] + 1] = False
        run = 0.0
        for moved, on in zip(np.linalg.norm(np.diff(world, axis=0), axis=1) * 100, near[1:] & near[:-1]):
            run = run + moved if on else 0.0
            drag = max(drag, run)
    # does it flow: jolts that no contact explains, and frames in which nothing lives
    W = H + np.concatenate([path, 0 * path[:, :1]], 1)[:, None] if not rate else H
    meets = {int(f) for on in clip.planted.values() for f in np.flatnonzero(np.diff(np.asarray(on).astype(int)))} | {k['frame'] for k in clip.markers}
    out['jolts'] = [j for j in motion_continuity.jolts(W, s.names, most=12) if all(abs(j[0] - f - 0.5) > 2 for f in meets)]
    out['still_frames'] = int(motion_continuity.freeze(W)[0])
    out['worst_drag_cm'] = round(drag, 2)
    out['worst_slip_cm_per_frame'] = round(slip, 3)
    if ratios:
        out['speed_ratio'] = [round(min(ratios), 4), round(max(ratios), 4)]
    if turns:
        out['turn_ratio'] = [round(min(turns), 4), round(max(turns), 4)]
    if clip.water_line is not None:
        out['water_line_m'] = clip.water_line
        out['back_above_water_m'] = round(clip.facts['back_top_min_m'] - clip.water_line, 3)
        out['head_above_water_m'] = round(clip.facts['head_top_min_m'] - clip.water_line, 3)
    if s.mesh is not None:
        T = s.mesh['T']
        e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
        rest_len = np.maximum(np.linalg.norm(s.mesh['V'][e[:, 0]] - s.mesh['V'][e[:, 1]], axis=1), 1e-9)
        worst, below, where = 0.0, 0.0, 0
        for f in np.unique(np.linspace(0, clip.frames, 13).astype(int)):
            P = skin(s, G, H, f)
            ratio = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / rest_len
            share = float(((ratio > 1.25) | (ratio < 0.75)).mean())
            if share > worst:
                worst, where = share, int(f)
            below = min(below, float(P[:, 2].min()))
        out['edges_over_25pct'] = {'share': round(worst, 4), 'frame': where}
        out['lowest_point_cm'] = round(below * 100, 2)
        out['legs_inside_cm'] = legs_inside(clip, G, H)
    return out


def judge(clip, m):
    """Failures of one clip against the bands of the study."""
    bad = []
    if clip.loop and m['closure'] > 1e-4:
        bad.append(f"loop does not close: {m['closure']}")
    if not m['chains_move']:
        bad.append('a chain bone does not move')
    if not m['root_still']:
        bad.append('the root turns')
    bad += [f'{pair} {cm} cm deep at frame {f}' for pair, (cm, f) in m.get('legs_inside_cm', {}).items()
            if cm > 100 * INSIDE * clip.skeleton.height]
    grounded = clip.gait != 'swim'                             # a swim clip has no ground: no slip, no sinking
    if grounded and m['worst_slip_cm_per_frame'] > 0.3:
        bad.append(f"a planted foot slips {m['worst_slip_cm_per_frame']} cm in one frame")
    if grounded and m['worst_drag_cm'] > 0.025 * clip.skeleton.height * 100:
        bad.append(f"a paw is dragged {m['worst_drag_cm']} cm along the ground instead of stepping")
    if m.get('seam_step_m', 0) > 0.04 * clip.skeleton.height:
        bad.append(f"the body jumps {m['seam_step_m']} m where the simulation hands it back")
    if grounded and m.get('lowest_point_cm', 0) < -4.0:
        bad.append(f"the mesh sinks {-m['lowest_point_cm']} cm into the ground")
    secs = m['seconds']
    gait = clip.gait or clip.name
    if gait in BANDS:
        band = BANDS[gait]
        if not band['cycle_s'][0] <= secs <= band['cycle_s'][1]:
            bad.append(f'cycle {secs} s outside {band["cycle_s"]}')
        for leg, foot in m['feet'].items() if 'duty' in band else ():
            if not band['duty'][0] <= foot['duty'] <= band['duty'][1]:
                bad.append(f'{leg} duty {foot["duty"]} outside {band["duty"]}')
            if foot['contacts'] != 1:
                bad.append(f'{leg} has {foot["contacts"]} contacts in the cycle')
        if grounded and clip.speed and not clip.turn_rate and not (
                'speed_ratio' in m and 0.9 <= m['speed_ratio'][0] and m['speed_ratio'][1] <= 1.1):
            bad.append(f"planted-foot speed ratio {m.get('speed_ratio')}")
        if grounded and clip.turn_rate and not ('turn_ratio' in m and 0.9 <= m['turn_ratio'][0] and m['turn_ratio'][1] <= 1.1):
            bad.append(f"planted-foot turn ratio {m.get('turn_ratio')}")
        if grounded and sum(k['name'].startswith('footstep') for k in clip.markers) != len(m['feet']):
            bad.append('one footstep marker per foot is required')
    if clip.gait == 'swim' and not (m.get('back_above_water_m', 0) > 0 and m.get('head_above_water_m', 0) >= 0.04 * clip.skeleton.height):
        bad.append(f"back or head under the water line: {m.get('back_above_water_m')} / {m.get('head_above_water_m')} m")
    timing = {'attack': (0.8, 2.4), 'flinch': (0.5, 0.5), 'hit': (0.5, 1.0), 'death': (1.0, 4.5), 'knockdown': (2.0, 4.5),
              'idle': (2.0, 6.5),
              'death_start': (0.4, 1.0), 'jump_start': (0.2, 0.5), 'jump_loop': (0.3, 1.5), 'jump_land': (0.3, 0.7),
              'stretch': (2.5, 5.0), 'sleep_enter': (1.5, 5.0), 'sleep_loop': (2.0, 10.0), 'sleep_exit': (1.5, 3.0)}
    kind = next((k for k in sorted(timing, key=len, reverse=True) if f'{clip.name}_'.startswith(f'{k}_')), None)
    if kind in timing and not timing[kind][0] - 1e-6 <= secs <= timing[kind][1] + 1e-6:
        bad.append(f'{secs} s outside {timing[kind]}')
    if kind == 'death_start' and [k['frame'] for k in clip.markers if k['name'] == 'ragdoll'] != [clip.frames]:
        bad.append('death_start needs one ragdoll marker on its last frame')
    if kind in ('jump_land', 'sleep_exit') and {k['name'] for k in clip.markers if k['name'].startswith('footstep')} != {
            f'footstep_{a}_{b}' for a, b in s_legs(clip)}:
        bad.append('a footstep marker per foot is required where the feet land')
    for end, got in m.get('joins', {}).items():
        if got['gap_m'] > 1e-4 * clip.skeleton.height:
            bad.append(f"the {end} pose misses {got['to']} by {got['gap_m']} m")
    if 'passage' in clip.facts:                                    # between two loops nothing may show where one ends
        for end, got in m.get('joins', {}).items():
            if got['excess_m_s'] > 1.0:
                bad.append(f"the {end} breaks the movement of {got['to']}: {got['joint']} changes its speed by {got['excess_m_s']} m/s too much")
        if m['jolts']:
            bad.append(f"jolts away from the contacts: {m['jolts']}")
        if m['still_frames'] > 2:
            bad.append(f"{m['still_frames']} frames in which nothing moves")
    if kind == 'attack':
        hits = [k['frame'] / clip.frames for k in clip.markers if k['name'] == 'contact']
        if len(hits) != 1 or not 0.35 <= hits[0] <= 0.60:
            bad.append(f'contact marker {hits} outside 0.35 to 0.60')
    return bad


def s_legs(clip):
    return list(clip.skeleton.legs)


def from_matrix(R):
    """Unit quaternions (w, x, y, z) of rotation matrices (..., 3, 3), continuous along the first axis."""
    from scipy.spatial.transform import Rotation
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat()[:, [3, 0, 1, 2]].reshape(*R.shape[:-2], 4)
    for f in range(1, len(q)):
        q[f] *= np.where((q[f] * q[f - 1]).sum(-1, keepdims=True) < 0, -1.0, 1.0)
    return q


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    made = part[0](_skeleton, *part[1:])
    out = []
    for clip in made if isinstance(made, list) else [made]:
        result = evaluate(clip)
        m = measure(clip, *result[:3])
        clip.skeleton = None                                       # the caller has it; it is not sent back with every clip
        out.append((clip, result, m))
    return out


def author(s, workers=None, only=None):
    """Build, evaluate, measure and judge the set, the clips side by side in worker processes. only: names of clips or of the
    functions that make them, for a pilot; a name stands for every clip it begins (walk: walk, walk_start, walk_to_run_2 ..).
    Returns (clip records, arrays for the Blender side)."""
    records, arrays = [], {}
    asked = lambda n: not only or any(n == o or n.startswith(o + '_') for o in only)
    todo = [p for p in parts() if asked(p[0].__name__) or any(map(asked, clips_of(p)))]
    with clip_pool(_hold, s, workers) as pool:
        made = [one for part in pool.map(_make, todo) for one in part]
    evaluated = {clip.name: result for clip, result, _ in made}
    loops = {clip.name: clip.loop for clip, _, _ in made}
    if len(evaluated) != len(made):
        raise ValueError('duplicate clip names')
    for clip, (D, G, H, log), m in made:
        clip.skeleton = s
        if clip.joins:
            m['joins'] = {end: {'to': other, 'gap_m': round(gap, 6), 'excess_m_s': round(over, 3), 'joint': s.names[j]}
                          for end, (other, f) in clip.joins.items() if other in evaluated
                          for gap, over, j in [motion_continuity.join(H, end, evaluated[other][2], f, loops[other])]}
        failures = judge(clip, m)
        records.append({'name': clip.name, 'fps': FPS, 'frames': clip.frames, 'loop': clip.loop,
                        'speed_cm_s': clip.speed, 'markers': sorted(clip.markers, key=lambda k: k['frame']),
                        'travel_cm': [round(float(v), 3) for v in clip.travel] if np.any(clip.travel) else None,
                        'gait': clip.gait, 'direction': clip.direction, 'turn_rate_deg_s': clip.turn_rate,
                        'water_line_m': clip.water_line, 'joins': {k: list(v) for k, v in clip.joins.items()} or None,
                        'physics': {k: float(v) for k, v in clip.facts['physics'].items()} if 'physics' in clip.facts else None,
                        'fall': clip.facts.get('fall'), 'passage': clip.facts.get('passage'), 'solve': log, 'measured': m, 'failures': failures})
        shift = np.zeros_like(H)                                   # of every bone, in the rest frame its parent carries: the pelvis alone
        shift[:, s.index['pelvis']] = clip.move
        arrays[f'{clip.name}__turn'], arrays[f'{clip.name}__shift'] = from_matrix(D), shift
        arrays[f'{clip.name}__head'] = H
    return records, arrays
