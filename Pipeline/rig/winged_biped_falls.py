"""Deaths, shot-down falls and knockdowns of a winged biped: the blow is authored with the controls of
winged_biped_clips.py, the fall is physics (limp_body.fall) and is baked into the clip. System python, numpy only.

The simulated bones: trunk, neck, skull, both legs, both wings (arm, hand and the four struts as fingers) and the tail.
Every other bone keeps what the clip gives it relative to the nearest simulated bone above it; the skin follows the
struts. A knocked down creature gets up with the same controls: feet that lift, step and stand, never slide."""
from __future__ import annotations

import numpy as np

try:
    from . import limp_body
    from . import winged_biped_clips as wc
    from . import winged_biped_pose as wp
except ImportError:
    import limp_body
    import winged_biped_clips as wc
    import winged_biped_pose as wp

flow, keys, X, Y, Z = wc.flow, wc.keys, wc.X, wc.Y, wc.Z
TRUNK = ['pelvis', 'spine_01', 'spine_02', 'chest']
NECK = [f'neck_{k + 1:02d}' for k in range(5)] + ['head']
PITCH = np.array([[-1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]).T                 # columns: pitch, roll, yaw of the clips
# joint limits in degrees about those axes: pitch from to, roll, yaw
ROOM = {'spine': ((-7, 6), 4, 5), 'chest': ((-3, 3), 3, 3), 'neck': ((-26, 26), 22, 24), 'head': ((-45, 40), 22, 32),
        'thigh': ((-70, 72), 38, 20), 'shin': ((-116, 32), 6, 6), 'hock': ((-52, 100), 6, 6), 'foot': ((-58, 52), 12, 10),
        'tail': ((-26, 26), 8, 22), 'barb': ((-26, 26), 8, 22)}
# share of the weight on a joint that its dry friction holds: a long thin neck or tail that is held lies in a hoop in the air
DRY = {'neck': 0.05, 'head': 0.05, 'tail': 0.04, 'barb': 0.04}
# share of the ground's friction outside the trunk: bare bone slides. A leg that sticks where it kneels props the rump up in
# the air, a tail or a neck that sticks stands in a hoop
GRIP = 0.35
# where a limp joint comes to rest, degrees of pitch
SLACK = {'thigh': 16, 'shin': -44, 'hock': 40, 'foot': -16, 'neck': -5, 'head': -8}


def part(name):
    return name.split('_')[0]


class Frame:
    """What limp_body reads of a skeleton. A strut is one bone from hand to claw, a foot reaches to the tips of its toes."""

    def __init__(self, s):
        self.s, self.index, self.head, self.tail, self.names = s, s.at, s.heads, s.tails.copy(), s.order
        for q in 'lr':
            for k in range(1, s.struts + 1):
                bones = s.names(f'strut{k}_', q)
                self.tail[s.at[bones[0]]] = s.tail[bones[-1]]
            tips = np.array([s.tail[b] for b in s.toes[q]])
            self.tail[s.at['foot_' + q]] = tips[tips[:, 1] < s.ball[q][1]].mean(0)


class WingedBody(limp_body.Body):
    def __init__(self, frame, trunk):
        s = frame.s
        self.s = frame
        self.names = list(trunk) + NECK + s.tails_ + ['barb']
        for q in 'lr':
            self.names += [f'{b}_{q}' for b in (*wp.LEG, 'foot', 'upperarm', 'forearm', 'hand')]
            self.names += [f'strut{k}_01_{q}' for k in range(1, s.struts + 1)]
        self.names.sort(key=s.at.get)
        self.bones = [s.at[n] for n in self.names]
        self.at = {b: i for i, b in enumerate(self.bones)}
        n = len(self.bones)
        carrier = np.full(len(s.order), -1)
        for b, p in enumerate(s.parent):
            carrier[b] = self.at.get(b, carrier[p] if p >= 0 else -1)
        self.carrier = carrier
        self.parent = [carrier[s.parent[b]] if s.parent[b] >= 0 else -1 for b in self.bones]
        held = carrier[s.mesh['owner']]
        held[np.isin(s.mesh['owner'], [s.at[b] for b in s.web])] = -1                # the skin has no body
        V, height = s.mesh['V'], s.height
        way = np.random.default_rng(1).normal(size=(60, 3))
        self.points, self.radius, self.begin, self.flat = [], np.zeros(n), np.zeros(n), np.zeros(n)
        for i, b in enumerate(self.bones):
            a, z = frame.head[b], frame.tail[b]
            P = V[held == i]
            if len(P) < 12:
                P = np.vstack([P, a + np.linspace(0, 1, 9)[:, None] * (z - a)])
            axis = (z - a) / max(np.linalg.norm(z - a), 1e-9)
            off = P - a
            self.radius[i] = np.clip(np.percentile(np.linalg.norm(off - np.outer(off @ axis, axis), axis=1), 75 if self.names[i] in TRUNK else 50), 0.008 * height, 0.13 * height)
            self.points.append(np.unique(P[np.argmax(P @ way.T, 0)], axis=0))
        self.grip = np.array([1.0 if k in TRUNK else GRIP for k in self.names])
        self.weigh(s.mesh, held, height)
        self.points = [p - c for p, c in zip(self.points, self.com)]
        self.joints = np.array([i for i in range(n) if self.parent[i] >= 0])
        self.up = np.array([self.parent[i] for i in self.joints])
        self.low, self.high, self.slack = self.joint_rules()
        self.ties = self.tendons()
        group = [self.group(n) for n in self.names]
        near = {frozenset(('trunk', 'neck')), frozenset(('trunk', 'tail'))}
        roots = ('thigh', 'upperarm', 'hand')                                        # these start inside the trunk's own outline
        self.pairs = [(i, j) for i in range(n) for j in range(i + 1, n)
                      if group[i] != group[j] and frozenset((group[i], group[j])) not in near and part(self.names[i]) not in roots
                      and part(self.names[j]) not in roots and not (group[i][:4] == group[j][:4] == 'wing')]

    @staticmethod
    def group(name):
        p = part(name)
        if name in TRUNK:
            return 'trunk'
        if p in ('neck', 'head'):
            return 'neck'
        if p in ('tail', 'barb'):
            return 'tail'
        return ('leg' if p in (*wp.LEG, 'foot') else 'wing') + name[-2:]

    def dryness(self):
        return np.array([DRY.get(part(self.names[i]), own) for i, own in zip(self.joints, super().dryness())])

    def joint_rules(self):
        s = self.s.s
        folded = {q: s.wing(q, fold=1.0) for q in 'lr'}
        limp = {q: s.wing(q, fold=0.55, flap=-6.0, lag=4.0) for q in 'lr'}
        low, high, slack, self.axes = [], [], [], np.zeros((len(self.joints), 3, 3))
        for j, (i, p) in enumerate(zip(self.joints, self.up)):
            name, above, q = self.names[i], self.names[p], self.names[i][-1]
            kind = part(name)
            if kind in ROOM:
                (a, b), roll, yaw = ROOM[kind]
                self.axes[j] = PITCH
                low.append((a, -roll, -yaw)), high.append((b, roll, yaw)), slack.append(X(SLACK.get(kind, 0.0)))
                continue
            out, _, normal = s.plane[q]
            lift = np.cross(out, normal)
            self.axes[j] = np.stack([normal, lift, np.cross(normal, lift)], 1)       # fold, lift, twist
            rel = lambda pose: pose.get(above, np.eye(3)).T @ pose[name]
            fold = float(np.degrees(wp.log_map(rel(folded[q])) @ normal))
            up, twist, give = {'upperarm': (72, 40, 22), 'forearm': (9, 14, 10), 'hand': (16, 10, 10)}.get(kind, (22, 8, 9))
            low.append((min(fold, 0) - give, -up, -twist)), high.append((max(fold, 0) + give, up, twist))
            slack.append(rel(limp[q]))
        return np.radians(np.array(low, float)), np.radians(np.array(high, float)), np.array(slack)


# ---------------------------------------------------------------- the clip and the body

def let_go(c, at, muscle, until=None, blend=None, **how):
    """From sample at (to until, or the end) the creature is dead weight: it takes the state and the speed the clip has
    there. muscle: (bone name, samples since at) -> Hz of the pull toward the authored pose. blend: 1..0 per sample after
    until, how much of the pose it fell into is left."""
    s = c.skeleton
    end = c.frames if until is None else until
    G, H, _ = wc.evaluate(c)
    H = H + c.travel[:, None]
    frame = Frame(s)
    since = c.f - at
    names = WingedBody(frame, TRUNK).names
    tone = np.stack([np.broadcast_to(np.asarray(muscle(n, since), float), since.shape) for n in names], 1)
    turns, pelvis, body, facts = limp_body.fall(frame, TRUNK, G, H, at, tone, until=end, make=WingedBody, **how)
    c.facts['physics'] = facts
    sim = {n: turns[:, i] for i, n in enumerate(body.names)}
    inside = (c.f >= at) & (c.f <= end)
    left = np.where(c.f > end, 0.0, 1.0) if blend is None else np.where(c.f > end, blend, 1.0)
    full = {}
    for b, n in enumerate(s.order):
        i = body.carrier[b]
        if i < 0 or n in s.web:
            continue
        carried = sim[body.names[i]] @ np.swapaxes(G[:, body.bones[i]], -1, -2) @ G[:, b]
        full[n] = np.where(inside[:, None, None], carried, G[:, b])
    c.whole.update(full)
    c.facts['lies'] = {n: R[end] for n, R in full.items()}
    c.move[inside] = (pelvis - s.head['pelvis'] - c.travel)[inside]
    for q in 'lr':
        c.planted[q][inside] = False
    rise(c, at, end)
    return c


def rise(c, at, end, deep=0.008):
    """The mesh never sinks into the ground: what the points of the bodies missed lifts the whole body, smoothly."""
    s = c.skeleton
    G, H, _ = wc.evaluate(c)
    sunk = np.zeros(c.n)
    for f in range(at, end + 1):
        sunk[f] = max(0.0, -deep - (s.skin(G, H, f)[:, 2].min() + c.travel[f, 2]))
    lift = (np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 2.0) ** 2) * sunk[None]).max(1) * np.clip((c.f - at) / 3, 0, 1)
    c.move[:, 2] += np.where((c.f >= at) & (c.f <= end), lift, 0)
    c.facts['physics']['lifted_cm'] = round(100 * float(sunk.max()), 1)


def fade(trunk=9.0, limbs=6.0, neck=7.0, wings=5.0, tail=4.0, hold=0.0, late=None):
    """Muscles that lose their strength: samples to a third of it, by part. hold: samples before it starts; late: {bone
    start: extra samples}, the leg or the wing that gives way last."""
    rate = {'trunk': (6.5, trunk), 'neck': (5.0, neck), 'tail': (4.0, tail), 'leg': (9.0, limbs), 'wing': (6.0, wings)}

    def muscle(name, k):
        hz, r = rate[WingedBody.group(name).split('_')[0]]
        wait = hold + sum(v for n, v in (late or {}).items() if name.startswith(n[:-2]) and name.endswith(n[-2:]))
        return hz * np.exp(-np.maximum(k - wait, 0) / r) + (0.35 if name in TRUNK else 0.0)
    return muscle


def finish(c, at, start, muscle, **how):
    """The death goes on as physics from sample at; start: only the authored beginning, for an engine that lets its own
    ragdoll take over from here."""
    if start:
        return cut(c, wc.Clip(c.skeleton, c.name, at + 4))
    return end_dead(let_go(c, at, muscle, **how))


def end_dead(c, start='idle'):
    c.joins = {'start': (start, 0)}
    c.mark('remove_collidability', 3)
    c.mark('body_fall', c.facts['physics']['impact'])
    return c


# ---------------------------------------------------------------- deaths on the ground

def death(s, name='death', side=1, start=False):
    """Struck in the flank: thrown against its far leg, the beak wide open, the wings start to open and it goes over on its
    side, one wing under it."""
    c = wc.held(s, name, 80)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (9, 0.7), (18, 0.4), (80, 0.4))
    lean = flow(f, (0, 0), (3, 0.05), (14, 1), (80, 1.1))
    near = 'r' if side < 0 else 'l'
    c.move += np.stack([side * (0.05 * hit + 0.11 * lean), 0.03 * hit, 0.02 * hit - 0.09 * lean], -1)
    c.roll += side * 13 * lean
    c.yaw += -side * 8 * hit
    c.pitch += 9 * hit
    c.bend += np.stack([7 * hit, side * 7 * hit, -side * 12 * hit], -1)
    c.neck += np.stack([14 * hit, -side * 12 * hit, -side * 26 * hit], -1)
    c.nod[:, 0] += 12 * hit
    c.jaw += -(s.shut + 8) * keys(f, (0, 0), (4, 1), (16, 0.9), (34, 0.45))
    wc.open_wings(c, {near: 0.75 * keys(f, (1, 0), (12, 1)), 'l' if near == 'r' else 'r': 0.55 * keys(f, (3, 0), (14, 1))}, fold=0.30, flap=24, sweep=6)
    c.wag(up=2.4 * hit, side=side * 2.2 * hit)
    wc.step(c, near, 4, 12, (side * 0.16, 0.04), 0.09)
    return finish(c, 13, start, fade(hold=1.0, late={'thigh_' + near: -1.0}), kick=((side * 0.5, 0.3, 0), (-1.2, side * 1.8, 0)))


def death_forward(s, name='death_forward', start=False):
    """Hit from behind on the run in: both knees give, the chest and the beak plough the ground, the wings fall open."""
    c = wc.held(s, name, 78)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (12, 0.8), (78, 0.8))
    c.move += np.stack([0.02 * hit, -0.16 * hit, -0.07 * keys(f, (3, 0), (13, 1))], -1)
    c.pitch += -11 * hit
    c.bend[:, 0] += 8 * keys(f, (0, 0), (4, 1), (12, -0.6), (78, -0.6))
    c.neck[:, 0] += 18 * keys(f, (0, 0), (5, 1), (13, 0.2))
    c.neck[:, 2] += 8 * hit
    c.jaw += -(s.shut + 6) * keys(f, (0, 0), (5, 1), (18, 0.8), (40, 0.5))
    wc.open_wings(c, 0.9 * keys(f, (1, 0), (12, 1)), fold=0.28, flap=40, sweep=4)
    c.wag(up=3.2 * hit, side=0.8 * hit)
    wc.step(c, 'r', 4, 12, (0.0, -0.34), 0.08)
    return finish(c, 12, start, fade(limbs=3.0, neck=9.0, wings=8.0), kick=((0.1, -1.1, 0.0), (-0.9, 0.0, 0.25)))


def death_back(s, name='death_back', start=False):
    """Thrown over backwards by a blow in the chest: the wings fly forward, it lands on its tail and its wings."""
    c = wc.held(s, name, 86)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (12, 1.2), (86, 1.2))
    c.move += np.stack([-0.02 * hit, 0.12 * hit, 0.03 * hit - 0.05 * keys(f, (4, 0), (12, 1))], -1)
    c.pitch += 21 * hit
    c.bend[:, 0] += -9 * hit
    c.bend[:, 2] += 7 * hit
    c.neck[:, 0] += -12 * keys(f, (0, 0), (4, 1), (12, -1.4))
    c.curl += 14 * hit
    c.jaw += -(s.shut + 9) * keys(f, (0, 0), (4, 1), (22, 0.9), (44, 0.5))
    wc.open_wings(c, keys(f, (1, 0), (11, 1)), fold=0.12, flap=-26, sweep=-14, lag=10)
    c.wag(up=2.0 * hit)
    wc.step(c, 'l', 3, 11, (0.02, 0.24), 0.08)
    return finish(c, 12, start, fade(limbs=4.0, wings=9.0, neck=5.0), kick=((0.0, 1.5, 0.5), (-2.6, -1.0, 0.3)))


def death_collapse(s, name='death_collapse', start=False):
    """Bled out: it sways, a wing drops and props it, the head sinks, comes up once more, and everything lets go."""
    c = wc.held(s, name, 116)
    f = c.f
    weak = flow(f, (0, 0), (20, 0.4), (46, 1), (116, 1))
    sway = np.sin(2 * np.pi * f / 27.0) * keys(f, (0, 0), (12, 1), (48, 1), (60, 0))
    c.move += np.stack([0.035 * sway, 0.0 * f, -0.13 * weak], -1)
    c.roll += 5 * sway + 5 * weak
    c.pitch += -9 * weak
    c.bend[:, 0] += -7 * weak
    c.bend[:, 1] += 4 * sway
    c.neck[:, 0] += -26 * weak + 24 * keys(f, (30, 0), (39, 1), (50, 0))
    c.neck[:, 2] += 9 * sway - 10 * weak
    c.nod[:, 0] += -8 * weak
    c.jaw += -(s.shut * 0.8) * keys(f, (6, 0), (20, 0.6), (38, 1), (60, 0.7), (80, 0.45))
    droop = keys(f, (4, 0), (34, 1))
    wc.open_wings(c, {'l': 0.55 * droop, 'r': 0.4 * keys(f, (12, 0), (42, 1))}, fold=0.42, flap=-10, sweep=12)
    c.wag(up=-2.4 * weak)
    wc.step(c, 'l', 14, 23, (0.10, -0.10), 0.10, heel=-18.0)
    return finish(c, 48, start, fade(trunk=12, limbs=7, neck=12, wings=8, tail=6, late={'thigh_l': 4, 'shin_l': 4}))


# ---------------------------------------------------------------- deaths in the air

def shot(s, name='death_air_loop'):
    """Falling limp: the wings are dragged up and flutter, the neck and the tail trail upward, the legs hang."""
    c = wc.Clip(s, name, 30, True, 0.0, 'fly')
    t = c.t
    c.pitch += -34 + 5 * wc.wave(t, 1)
    c.roll += 16 + 7 * wc.wave(t, 1, 0.3)
    c.bend[:, 0] += 5 + 4 * wc.wave(t, 1, 0.1)
    c.bend[:, 2] += 5 * wc.wave(t, 1, 0.5)
    c.level *= 0
    c.neck[:, 0] += 26 + 8 * wc.wave(t, 1, 0.7)
    c.neck[:, 2] += 14 * wc.wave(t, 1, 0.45)
    c.curl += -8 + 6 * wc.wave(t, 1, 0.2)
    c.jaw += -4 + 3 * wc.wave(t, 2, 0.2)
    for q, late in (('l', 0.0), ('r', 0.17)):
        w = c.wing[q]
        w['fold'][:] = (0.34 if q == 'l' else 0.52) + 0.05 * wc.wave(t, 2, late)
        w['flap'][:] = 58 + 7 * wc.wave(t, 2, late)
        w['lag'][:] = -13 + 6 * wc.wave(t, 3, late)
        w['sweep'][:] = 8 + 5 * wc.wave(t, 1, late)
        w['twist'][:] = 8 * wc.wave(t, 2, late + 0.2)
        w['billow'][:] = 0.05 + 0.02 * wc.wave(t, 3, late)
        c.air[q][:] = 1
        c.planted[q][:] = False
        c.hang[q][:] = [14, -30, 24, -8]
        c.hang[q] += 9 * wc.wave(t, 1, late + 0.4)[:, None] * [1, -1.4, 1, 1]
        c.grip[q][:] = 16
    c.wag(up=5.0 + 1.5 * wc.wave(t, 1, 0.3))
    c.swish(4.0, 1, up=1.0)
    return c


def death_air_start(s):
    """Shot in flight: the stroke breaks off, a wing folds, the body rolls over and drops."""
    sky, limp = wc.start_of(wc.hover, s), wc.start_of(shot, s)
    c = wc.Clip(s, 'death_air_start', 24)
    f = c.f
    wc.mix(c, sky, limp, keys(f, (2, 0), (22, 1)))
    jerk = keys(f, (0, 0), (4, 1), (16, 0))
    c.pitch += 22 * jerk
    c.yaw += 14 * jerk
    c.neck[:, 0] += 18 * jerk
    c.neck[:, 2] += -24 * jerk
    c.jaw += -(s.shut + 9) * keys(f, (0, 0), (4, 1), (12, 0.8), (22, 0))
    c.add_wings(lag=-10 * jerk)
    c.wing['r']['fold'] += 0.4 * keys(f, (0, 0), (6, 1), (20, 0))
    for q in 'lr':
        c.planted[q][:] = False
    wc.going_on(c, shot, 'end')
    c.gait = 'fly'
    c.joins = {'start': ('hover', 0), 'end': ('death_air_loop', 0)}
    return c


def death_air_land(s):
    """The fall ends: it strikes the ground at speed, the wings slap down after the body, it slides and lies still."""
    c = wc.Clip(s, 'death_air_land', 66)
    pose = wc.start_of(shot, s)
    wc.mix(c, pose, pose, 0.0)
    c.tail_ends = None
    c.gait = 'fly'
    G, H, _ = wc.evaluate(c)
    c.move[:, 2] += 0.55 - s.skin(G, H, 0)[:, 2].min()
    for q in 'lr':
        c.planted[q][:] = False
    let_go(c, 0, lambda n, k: 2.2 * np.exp(-np.maximum(k, 0) / 5.0) + 0.0, kick=((0.3, -1.4, -6.2), (-2.0, 0.9, 0.3)))
    end_dead(c)
    c.joins = {}                                                    # the engine starts it at the height of the fall
    return c


# ---------------------------------------------------------------- knocked down, and up again

def euler(R):
    """(pitch, roll, yaw) in degrees with R = Z(yaw) @ Y(roll) @ X(pitch)."""
    roll = np.arcsin(np.clip(-R[..., 2, 0], -1, 1))
    return np.degrees(np.stack([-np.arctan2(R[..., 2, 1], R[..., 2, 2]), roll, np.arctan2(R[..., 1, 0], R[..., 0, 0])], -1))


def get_up(c, at, end, trunk, neck, wings, tail, feet):
    """From where the body lies at sample end into the authored pose of the clip. trunk, neck, wings, tail: 0..1 per sample,
    how much of the authored pose is reached; feet: side -> (lift, stand), the samples of the step that brings a foot from
    where it fell to where it stands. The way the fall carried the body backward or forward becomes the clip's travel."""
    s, f = c.skeleton, c.f
    after = f > end
    G, H, _ = wc.evaluate(c)
    i = {q: s.at['foot_' + q] for q in 'lr'}
    fell = {q: H[end, i[q]] + G[end, i[q]] @ (s.tails[i[q]] - s.heads[i[q]]) for q in 'lr'}
    lies = {n: R[end] for n, R in c.whole.items()}
    way = (c.move[end, 1] - c.move[-1, 1]) * keys(f, (at, 0), (end, 1))
    c.travel[:, 1] += way
    share = {'trunk': trunk, 'neck': neck, 'tail': tail, 'wing': wings}

    def group(n):
        p = part(n)
        return 'neck' if p == 'jaw' else 'leg' if p.startswith('toe') else 'trunk' if p in ('root', 'mount') else 'neck' if p == 'mouth' else WingedBody.group(n).split('_')[0]
    legs = [n for n in c.whole if group(n) == 'leg']
    held = {n: c.whole[n].copy() for n in legs}
    for n, R in c.whole.items():
        if n not in legs:
            R[after] = wp.slerp(lies[n], G[:, s.at[n]], share[group(n)])[after]
    c.move[~after, 1] -= way[~after]
    start = c.move[end] + 0.0
    c.move[after] = (start + trunk[:, None] * (c.move - start))[after]
    for q in 'lr':
        a, b = feet[q]
        w = keys(f, (a, 0), (b, 1))
        u = np.clip((f - a) / (b - a), 0, 1)
        home, angle = c.ball[q].copy(), euler(lies['foot_' + q])
        lying = fell[q] - s.ball[q] - [0, way[end], 0]
        c.ball[q][after] = (lying + w[:, None] * (home - lying) + np.outer(0.10 * np.sin(np.pi * u) ** 1.2, [0, 0, 1]))[after]
        c.foot[q][after] = (angle + w[:, None] * (c.foot[q] - angle))[after]
        c.planted[q] = np.where(after, f >= b, c.planted[q])
        c.air[q][after] = 0
        c.mark(f'footstep_{q}', b)
    quick = keys(f, (end, 0), (end + 9, 1))
    for _ in range(3):
        for n in legs:
            c.whole.pop(n, None)
        G, _, _ = wc.evaluate(c)
        c.whole.update({n: np.where(after[:, None, None], wp.slerp(lies[n], G[:, s.at[n]], quick), held[n]) for n in legs})
        if not lift_body(c, end):
            break
    return clear_wings(c, end)


def lift_body(c, end, deep=0.006):
    """While it gets up the trunk, the neck and the legs stay out of the ground: the whole body is carried higher, smoothly.
    True when it had to move."""
    s = c.skeleton
    G, H, _ = wc.evaluate(c)
    mine = np.array([WingedBody.group(n).split('_')[0] in ('trunk', 'leg', 'neck') if not n.startswith(('root', 'mount', 'mouth', 'toe'))
                     and n not in s.web else False for n in s.order])[s.mesh['owner']]
    sunk = np.zeros(c.n)
    for f in range(end + 1, c.n):
        sunk[f] = max(0.0, -deep - (s.skin(G, H, f)[mine, 2].min() + c.travel[f, 2]))
    if sunk.max() < 0.002:
        return False
    c.move[:, 2] += (np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 3.0) ** 2) * sunk[None]).max(1) * np.clip((c.f - end) / 3, 0, 1)
    return True


def hull(s, bones):
    """(bone index, offset from the bone's head) of the mesh points that stick out the most of each bone, 26 directions."""
    way = wp.unit(np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float))
    which, offset = [], []
    for b in bones:
        v = s.mesh['V'][s.mesh['owner'] == b]
        if len(v):
            far = np.unique((v @ way.T).argmax(0))
            which += [b] * len(far)
            offset.append(v[far] - s.heads[b])
    return np.array(which), np.concatenate(offset)


def clear_wings(c, end, gap=0.004):
    """While it gets up a wing that would pass through the ground turns up about its shoulder until its lowest claw stands
    on it."""
    s = c.skeleton
    points = {q: hull(s, [s.at[n] for n in c.whole if n.endswith('_' + q) and part(n).startswith(('upperarm', 'forearm', 'hand', 'strut'))])
              for q in 'lr'}
    after = c.f > end
    ramp = np.clip((c.f - end) / 4, 0, 1)
    for _ in range(12):
        G, H, _ = wc.evaluate(c)
        worst = 0.0
        for q in 'lr':
            arm = [n for n in c.whole if n.endswith('_' + q) and part(n).startswith(('upperarm', 'forearm', 'hand', 'strut'))]
            ids, offset = points[q]
            tips = H[:, ids] + wp.mul(G[:, ids], offset)
            shoulder = H[:, s.at['upperarm_' + q]]
            k = tips[..., 2].argmin(1)
            lever = tips[np.arange(c.n), k] - shoulder
            deep = np.maximum(gap - tips[..., 2].min(1), 0) * after * ramp
            worst = max(worst, float(deep.max()))
            long = np.maximum(np.linalg.norm(lever, axis=1), 0.2)
            angle = np.arcsin(np.clip((lever[:, 2] + deep) / long, -1, 1)) - np.arcsin(np.clip(lever[:, 2] / long, -1, 1))
            angle = (np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.5) ** 2) * angle[None]).max(1) * after
            axis = np.cross(lever, [0, 0, 1.0])
            lift = wp.exp_map(wp.unit(axis) * angle[:, None])
            for n in arm:
                c.whole[n] = lift @ c.whole[n]
        if worst < 0.004:
            break
    return c


def knocked(c, at, end, muscle, **how):
    c.markers = [m for m in c.markers if m['frame'] <= at]
    let_go(c, at, muscle, until=end, **how)
    c.mark('body_fall', c.facts['physics']['impact'])
    return c


def pushed_up(c, a, b):
    """The authored way up between samples a and b: from a crouch with the wings propped on the ground to the stand."""
    f = c.f
    low = 1 - keys(f, (a, 0), (b, 1))
    c.move[:, 2] += -0.42 * low
    c.pitch += -17 * low
    c.bend[:, 0] += -5 * low
    c.neck[:, 0] += 12 * low
    c.curl += 10 * low
    prop = 1 - keys(f, (a + 0.45 * (b - a), 0), (b + 5, 1))
    wc.open_wings(c, prop, fold=0.62, flap=-22, sweep=-4, lag=6)
    return c


def knockdown_forward(s):
    """Struck from behind: down on its chest with a slide; it props itself on its wings, brings the feet under and rises."""
    c = wc.held(s, 'knockdown_forward', 104)
    f, at, end = c.f, 7, 36
    pushed_up(c, 58, 84)
    hit = keys(f, (0, 0), (4, 1), (at + 1, 1), (at + 2, 0))
    stand = wc.idle_start(s)
    for k in ('move', 'pitch', 'bend', 'neck', 'curl'):
        v = getattr(c, k)
        v[:at + 2] = stand[k]
    for q in 'lr':
        for k in wc.WING:
            c.wing[q][k][:at + 2] = stand['wing'][q][k]
    c.pitch += -10 * hit
    c.move[:, 1] += -0.10 * hit
    c.neck[:, 0] += 16 * hit
    c.jaw += -(s.shut + 4) * keys(f, (0, 0), (4, 1), (30, 0.6), (48, 0))
    wc.open_wings(c, 0.5 * hit, fold=0.4, flap=30)
    knocked(c, at, end, fade(trunk=16, limbs=4, neck=12, wings=10, tail=6), kick=((0.0, -1.6, 0.0), (-1.2, 0, 0)))
    get_up(c, at, end, trunk=flow(f, (end, 0), (58, 1), (104, 1)), neck=flow(f, (end - 1, 0), (52, 1), (104, 1)), wings=flow(f, (end, 0), (54, 1), (104, 1)),
           tail=flow(f, (end, 0), (70, 1), (104, 1)), feet={'l': (44, 56), 'r': (56, 67)})
    return c


def knockdown_back(s):
    """Struck in the chest: over on its haunches and its tail, wings thrown out to catch it; it rolls forward and rises."""
    c = wc.held(s, 'knockdown_back', 108)
    f, at, end = c.f, 7, 36
    pushed_up(c, 62, 88)
    hit = keys(f, (0, 0), (4, 1), (at + 1, 1), (at + 2, 0))
    stand = wc.idle_start(s)
    for k in ('move', 'pitch', 'bend', 'neck', 'curl'):
        getattr(c, k)[:at + 2] = stand[k]
    for q in 'lr':
        for k in wc.WING:
            c.wing[q][k][:at + 2] = stand['wing'][q][k]
    c.pitch += 14 * hit
    c.move[:, 1] += 0.12 * hit
    c.curl += 14 * hit
    c.neck[:, 0] += -10 * hit
    c.jaw += -(s.shut + 6) * keys(f, (0, 0), (4, 1), (28, 0.6), (50, 0))
    wc.open_wings(c, 0.7 * hit, fold=0.25, flap=-8)
    knocked(c, at, end, fade(trunk=26, limbs=4, neck=11, wings=12, tail=8), kick=((0.1, 1.5, 0.3), (-0.9, 0.5, 0.2)))
    get_up(c, at, end, trunk=flow(f, (end, 0), (62, 1), (108, 1)), neck=flow(f, (end - 1, 0), (54, 1), (108, 1)), wings=flow(f, (end, 0), (58, 1), (108, 1)),
           tail=flow(f, (end, 0), (72, 1), (108, 1)), feet={'r': (46, 58), 'l': (58, 70)})
    return c


# ---------------------------------------------------------------- the set

def cut(full, c):
    for k in wc.PLAIN + ('travel',):
        setattr(c, k, getattr(full, k)[:c.n].copy())
    for k in wc.SIDED:
        setattr(c, k, {q: getattr(full, k)[q][:c.n].copy() for q in 'lr'})
    c.wing = {q: {k: v[:c.n].copy() for k, v in full.wing[q].items()} for q in 'lr'}
    c.planted = {q: full.planted[q][:c.n].copy() for q in 'lr'}
    c.whole = {b: R[:c.n].copy() for b, R in full.whole.items()}
    c.markers = [m for m in full.markers if m['frame'] <= c.frames and m['name'] != 'remove_collidability']
    c.joins, c.gait = {'start': full.joins['start']}, full.gait          # it ends in the middle of the fall
    c.tail_ends = full.tail_ends and (full.tail_ends[0], None)
    return c


def parts():
    return [(death,), (death, 'death_right', -1), (death_forward,), (death_back,), (death_collapse,),
            (death, 'death_start', 1, True), (death, 'death_start_right', -1, True), (death_forward, 'death_start_forward', True),
            (death_back, 'death_start_back', True), (death_collapse, 'death_start_collapse', True),
            (shot, 'death_air_loop'), (death_air_start,), (death_air_land,), (knockdown_forward,), (knockdown_back,)]
