"""Animation set of a winged biped (the rig of winged_biped_rig_stage.py): on the ground, in the air, and the ways between.
System python: numpy + scipy. No Blender; the stage tool is winged_biped_anim_stage.py. Every clip is authored here from
the measured skeleton; no outside clip is used.

A clip is a set of controls per sample, not bone keys (class Clip): where the body is and how it leans, how the neck and
the head look, how each wing folds, beats, sweeps and twists, where the ball of each foot stands. `evaluate` turns them
into the world pose of every bone: the legs are solved to the ground, the tail is a chain with mass that trails what the
body does, the skin of the wings is gathered by the pleat bones. Clips are in place: a planted foot moves back at exactly
the declared speed, `travel` holds the way of a clip that goes somewhere (metres per sample: left, back, up).

Signs: pitch lifts the head, roll leans to the creature's left, yaw looks to its left; degrees and metres."""
from __future__ import annotations


import numpy as np

try:
    from . import winged_biped_pose as wp
    from .chain_quadruped_clips import flow, keys
    from .clip_pool import clip_pool
except ImportError:
    import winged_biped_pose as wp
    from chain_quadruped_clips import flow, keys
    from clip_pool import clip_pool

FPS = 30
X, Y, Z = wp.X, wp.Y, wp.Z
WING = ('fold', 'flap', 'sweep', 'twist', 'lag', 'spread', 'hug', 'billow')
TAIL = 10
BEND = np.cos(np.radians(19)), np.sin(np.radians(19))    # most a tail joint bends
CURL = np.array([1.0, 0.75, 0.1, -0.75, -1.1])           # the S of the neck: base up, top down pulls the head back
TRAIL = np.array([-26.0, -34.0, -38.0, -42.0])           # a leg in the air behind the body: thigh, shin, hock, foot
TUCK = np.array([24.0, -62.0, 58.0, -30.0])              # a leg drawn up under the belly
REACHING = np.array([46.0, -6.0, 26.0, 26.0])            # a leg thrown forward, talons first

SPACE = 'space'                                          # the clips of one blend space, both going on, the weight passing in 0.25 s
# What a clip asks of the Dead Blending into it, in seconds (blend_s of its record, read by animbp_graph.py): a wing of two metres
# that has to be elsewhere in a third of a second is thrown there
BLEND_S = {'turn_left': 0.4, 'turn_right': 0.4, **dict.fromkeys(('hover', 'fly', 'fly_fast', 'fly_up', 'glide', 'dive'), 0.55), 'land': 0.45,
           'swim_idle': 0.55, 'death_air_start': 0.6}
BLENDS = [*(b for side in ('left', 'right') for b in (   # changes animbp_graph.py makes between clips that do not join: from, to, seconds
              ('idle', f'turn_{side}', BLEND_S[f'turn_{side}']), (f'turn_{side}', 'idle', BLEND_S[f'turn_{side}']),
              *((a, b, SPACE) for loop, turn in (('walk', 'walk_turn'), ('run', 'run_turn'), ('swim_forward', 'swim_turn'), ('fly', 'fly_turn'), ('glide', 'glide_turn'))
                for a, b in ((loop, f'{turn}_{side}'), (f'{turn}_{side}', loop))))),
          ('idle', 'walk_backward', 0.3), ('walk_backward', 'idle', 0.3), ('walk_backward', 'walk_start', 0.3),
          *((a, b, BLEND_S['swim_idle']) for a, b in (('idle', 'swim_idle'), ('swim_idle', 'idle'), ('walk', 'swim_forward'), ('swim_forward', 'walk'))),
          ('swim_idle', 'swim_forward', SPACE), ('swim_forward', 'swim_idle', SPACE),
          *((a, b, BLEND_S[b]) for a, b in (('fly', 'fly_fast'), ('fly_fast', 'fly'), ('fly', 'fly_up'), ('fly_up', 'fly'), ('hover', 'fly_up'), ('fly_up', 'hover'),
                                            ('fly', 'dive'), ('glide', 'dive'), ('dive', 'glide'), ('dive', 'fly'), ('fly_fast', 'glide'), ('glide', 'hover'),
                                            ('jump_loop', 'hover'), ('fly', 'land'), ('glide', 'land'))),
          ('hover', 'jump_loop', 0.35), ('swim_idle', 'takeoff', 0.3),
          *((a, 'death_air_start', BLEND_S['death_air_start']) for a in ('fly', 'fly_fast', 'fly_up', 'glide', 'dive')), ('death_air_loop', 'death_air_land', 0.1)]


def wave(t, cycles=1.0, phase=0.0):
    return np.sin(2 * np.pi * (cycles * np.asarray(t, float) + phase))


class Skeleton(wp.Rig):
    """The rig with its mesh and what the clips need of it."""

    def __init__(self, bones, measurement, mesh=None):
        super().__init__({'bones': [{'name': n, **b} for n, b in bones.items()], 'measurement': measurement})
        self.shut = wp.BITE * self.gape                              # degrees that close the beak from its open rest
        self.height = float(self.heads[:, 2].max())
        self.ball = {q: self.tail['foot_' + q] for q in 'lr'}
        self.toes = {q: sorted(self.names('toe', q)) for q in 'lr'}
        self.tails_ = [f'tail_{k + 1:02d}' for k in range(TAIL)]
        self.mesh = None
        if mesh is not None:
            V, T, rows, cols, vals, groups = mesh
            ids = np.array([self.at[g] for g in groups])
            self.mesh = {'V': np.asarray(V, float), 'T': np.asarray(T), 'rows': rows, 'cols': cols, 'vals': vals, 'ids': ids}
            owner = np.zeros(len(V), int)
            order = np.argsort(vals, kind='stable')
            owner[np.asarray(rows)[order]] = ids[np.asarray(cols)[order]]
            self.mesh['owner'] = owner

    def skin(self, G, H, f):
        m = self.mesh
        return wp.skin(m['V'], G[f][m['ids']], H[f][m['ids']], self.heads[m['ids']], m['rows'], m['cols'], m['vals'])

    def verts(self, *starts):
        ids = [i for n, i in self.at.items() if n.startswith(starts)]
        return np.flatnonzero(np.isin(self.mesh['owner'], ids))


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
        self.bend = z(3)                                             # trunk: pitch, roll, yaw over three joints
        self.neck, self.nod = z(3), z(3)                             # neck and head together; the head alone
        self.curl, self.jaw, self.level = z(), z(), z()              # S of the neck; beak (+ closes); head kept level 0-1
        self.tail, self.tail_level = z(TAIL, 2), z()                 # per bone: up, to its left
        self.whip = 1.0                                              # how much the tail is a chain with mass (0: keyed)
        self.wing = {q: {k: z() for k in WING} for q in 'lr'}
        self.wrist = {q: None for q in 'lr'}
        self.ball, self.foot = {q: z(3) for q in 'lr'}, {q: z(3) for q in 'lr'}      # offset from rest; pitch, roll, yaw
        self.air, self.hang = {q: z() for q in 'lr'}, {q: np.tile(TRAIL, (n, 1)) for q in 'lr'}
        self.splay, self.grip = {q: z() for q in 'lr'}, {q: z() for q in 'lr'}
        self.planted = {q: np.ones(n, bool) for q in 'lr'}
        self.whole = {}                                              # bone -> (samples, 3, 3) of a simulated body, over all
        self.markers, self.joins, self.facts, self.free = [], {}, {}, None
        self.water_line = None
        self.tail_ends = None                                        # ((points, speed) of the tail before the clip, after it)

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame)) % self.frames if self.loop else int(round(frame))})

    def wings(self, **controls):
        """Sets controls on both wings (a value or an array)."""
        for q in 'lr':
            for k, v in controls.items():
                self.wing[q][k][:] = v

    def add_wings(self, **controls):
        for q in 'lr':
            for k, v in controls.items():
                self.wing[q][k] += v

    def wag(self, up=0.0, side=0.0, first=0, last=TAIL):
        """Adds a turn to every tail bone from first to last."""
        self.tail[:, first:last, 0] += np.asarray(up, float)[..., None] if np.ndim(up) == 1 else up
        self.tail[:, first:last, 1] += np.asarray(side, float)[..., None] if np.ndim(side) == 1 else side

    def swish(self, amp, cycles, lag=0.075, up=0.0, phase=0.0, env=1.0):
        """A wave that runs down the tail, growing toward the barb: amp degrees a bone to the side, up degrees a bone."""
        for k in range(TAIL):
            grow = 0.35 + 0.65 * k / (TAIL - 1)
            self.tail[:, k, 1] += env * amp * grow * wave(self.t, cycles, phase - lag * k)
            self.tail[:, k, 0] += env * up * grow * wave(self.t, 2 * cycles, phase - 2 * lag * k + 0.1)


# ---------------------------------------------------------------- from controls to bones

def whip(c, G, H):
    """The tail as a chain with mass: its joints are pulled to the authored pose, firmly at the root, softly at the barb,
    and trail what the body does. A loop runs until it repeats."""
    s = c.skeleton
    ids = [s.at[n] for n in s.tails_] + [s.at['barb']]
    want = np.concatenate([H[:, ids], (H[:, ids[-1]] + wp.mul(G[:, ids[-1]], s.tails[ids[-1]] - s.heads[ids[-1]]))[:, None]], 1)
    want = want + (c.travel - c.travel[:1])[:, None] * 0.6
    length = np.linalg.norm(np.diff(want[0], axis=0), axis=1)
    k = np.linspace(0, 1, want.shape[1])
    hz = 7.5 * (1 - k) + 1.5 * k
    rate, damp = (2 * np.pi * hz[:, None]) ** 2, 2 * 0.42 * 2 * np.pi * hz[:, None]
    steps, dt = 6, 1 / FPS / 6
    rounds = 4 if c.loop else 1
    p, v = want[0].copy(), np.zeros_like(want[0])
    if c.tail_ends:                                                  # taken over from the clip before, with its speed
        p, v = c.tail_ends[0][0].copy(), c.tail_ends[0][1].copy()
    elif not c.loop:
        v = (want[1] - want[0]) * FPS
    out = np.zeros_like(want)
    for r in range(rounds):
        out[0] = p
        for f in range(c.frames):
            for i in range(steps):
                goal = want[f] + (want[f + 1] - want[f]) * (i + 1) / steps
                drift = (want[f + 1] - want[f]) * FPS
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
    elif c.tail_ends and c.tail_ends[1]:                             # and handed to the next one where it wants it, with its speed
        over = 16
        off = c.tail_ends[1][0] + (c.travel[-1] - c.travel[0]) * 0.6 - out[-1]
        fast = (c.tail_ends[1][1] / FPS - (out[-1] - out[-2])) * over
        u = np.clip((c.f - (c.frames - over)) / over, 0, 1)[:, None, None]
        out += off * u * u * (3 - 2 * u) + fast * (u - 1) * u * u
    out = want + np.reshape(c.whip, (-1, 1, 1)) * (out - want)
    whole = {}
    for j, b in enumerate(ids):
        have = wp.mul(G[:, b], s.tails[b] - s.heads[b]) if j == len(ids) - 1 else want[:, j + 1] - want[:, j]
        whole[s.order[b]] = wp.between(have, out[:, j + 1] - out[:, j]) @ G[:, b]
    return whole


def legs_of(c, P, pelvis):
    """World rotations of the leg bones and toes, and how far a foot is from its place, metres."""
    s, whole, miss, c.hock = c.skeleton, {}, {}, {}
    poses = [_poses.get(tuple(c.joins.get(end, ()))) for end in ('start', 'end')]
    for q in 'lr':
        a = c.air[q]
        hip = pelvis + wp.mul(P, s.head['thigh_' + q] - s.head['pelvis'])
        turn = Z(c.foot[q][:, 2])
        foot = turn @ Y(c.foot[q][:, 1]) @ X(c.foot[q][:, 0])
        ankle = s.ball[q] + c.ball[q] + wp.mul(foot, s.head['foot_' + q] - s.ball[q])
        stand, far, c.hock[q] = s.bent_leg(q, P, hip, ankle, foot, c.loop, [p and p['hock'][q] for p in poses])
        miss[q] = np.where(a < 1e-3, far, 0)
        up = P @ Y(c.splay[q] * (1 if q == 'r' else -1))
        for i, b in enumerate((*wp.LEG, 'foot')):
            up = up @ X(c.hang[q][:, i])
            whole[f'{b}_{q}'] = wp.slerp(stand[f'{b}_{q}'] if b != 'foot' else foot, up, a)
        flat = np.clip(1 - 3 * a, 0, 1) * (c.foot[q][:, 0] < 0)      # the heel rises over toes that stay on the ground
        for b in s.toes[q]:
            d = s.tail[b] - s.head[b]
            curl = wp.rot(np.cross(d, (0, 0, -1.0)), c.grip[q])
            if b.split('_')[1] == '01':
                front = d[1] < -0.02
                root = wp.slerp(whole['foot_' + q], turn, flat) if front else whole['foot_' + q]
                last = whole[b] = root @ curl
            else:
                whole[b] = last @ curl
    return whole, miss


def evaluate(c):
    """(G, H) of every bone and the metres a planted foot misses its place."""
    s = c.skeleton
    P = Z(c.yaw) @ Y(c.roll) @ X(c.pitch)
    heading = Z(c.yaw)
    third = c.bend / 3
    joint = Z(third[:, 2]) @ Y(third[:, 1]) @ X(third[:, 0])
    whole = {'pelvis': P, 'spine_01': P @ joint, 'spine_02': P @ joint @ joint}
    C = whole['chest'] = whole['spine_02'] @ joint
    N = wp.slerp(C, heading, c.level) @ Z(c.neck[:, 2]) @ X(c.neck[:, 0]) @ Y(c.neck[:, 1])
    for k in range(5):
        whole[f'neck_{k + 1:02d}'] = wp.slerp(C, N, np.full(c.n, 0.18 * (k + 1))) @ X(c.curl * CURL[k])
    whole['head'] = N @ Z(c.nod[:, 2]) @ X(c.nod[:, 0]) @ Y(c.nod[:, 1])
    whole['jaw'] = whole['head'] @ X(c.jaw)
    flat, run = wp.slerp(P, heading, c.tail_level), np.eye(3)
    for k, b in enumerate(s.tails_):
        run = run @ Z(-c.tail[:, k, 1]) @ X(-c.tail[:, k, 0])
        whole[b] = wp.slerp(P, flat, np.full(c.n, min(1, (k + 1) / 4))) @ run
    for q in 'lr':
        w = c.wing[q]
        whole.update(s.wing(q, C, **{k: w[k] for k in WING if k != 'billow'}, wrist=c.wrist[q]))
    pelvis = s.head['pelvis'] + c.move
    legs, miss = legs_of(c, c.whole.get('pelvis', P), pelvis)
    whole.update(legs)
    whole.update(c.whole)
    move = {'pelvis': c.move}
    G, H = s.world(whole, move=move, samples=c.n)
    if np.any(c.whip):
        whole.update({b: R for b, R in whip(c, G, H).items() if b not in c.whole})
        G, H = s.world(whole, move=move, samples=c.n)
    s.webs(G, H, {q: c.wing[q]['billow'] for q in 'lr'})
    if c.whole:                                                      # the skin of a fallen wing lies on the ground, not in it
        ids = [s.at[b] for b in s.web]
        low = np.minimum(H[:, ids, 2], (H[:, ids] + wp.mul(G[:, ids], (s.tails - s.heads)[ids]))[..., 2])
        H[:, ids, 2] += np.maximum(0.012 - c.travel[:, 2:3] - low, 0)
    for q in 'lr':
        i = s.at['foot_' + q]
        ball = H[:, i] + wp.mul(G[:, i], s.tails[i] - s.heads[i])
        if 'foot_' + q not in c.whole:
            miss[q] = np.where(c.air[q] < 1e-3, np.linalg.norm(ball - s.ball[q] - c.ball[q], axis=1), 0)
    return G, H, miss


# ---------------------------------------------------------------- standing

def stance(c):
    """On the ground between two actions: wings folded, beak almost shut, the body a little lower and longer than at rest."""
    c.wings(fold=1.0, hug=30.0)
    c.jaw += 0.86 * c.skeleton.shut
    c.pitch -= 7.0
    c.move[:, 2] -= 0.035
    c.level += 0.55
    c.curl += 5.0
    c.tail_level += 0.8
    c.wag(up=-1.0)
    return c


def alive(c, breaths, env=1.0, sway=1.0):
    """Breath, the weight that never stands still, the tail that thinks for itself."""
    t = c.t
    breath = wave(t, breaths)
    c.bend[:, 0] += env * 1.3 * breath
    c.move[:, 2] += env * 0.006 * wave(t, breaths, -0.08)
    c.add_wings(hug=env * 1.8 * wave(t, breaths, -0.12))
    c.move[:, 0] += env * sway * 0.018 * wave(t, 1, 0.1)
    c.roll += env * sway * 1.2 * wave(t, 1, 0.05)
    c.neck[:, 2] += env * sway * 5.0 * wave(t, 1, 0.32)
    c.neck[:, 0] += env * 1.5 * wave(t, breaths, -0.2)
    c.curl += env * 2.5 * wave(t, 1, 0.55)
    c.jaw += env * 1.6 * wave(t, breaths, 0.1)
    c.swish(2.3 * sway, 1, up=0.5, env=env)
    return c


def idle(s):
    c = alive(stance(Clip(s, 'idle', 90, True)), 2)
    c.wing['l']['fold'] -= 0.02 * (1 + wave(c.t, 1, 0.2)) / 2
    c.wing['r']['fold'] -= 0.02 * (1 + wave(c.t, 1, 0.7)) / 2
    return c


# ---------------------------------------------------------------- steps

def gait(c, duty, lift, wide=0.0, push=34.0, ahead=0.0, order=None, reach=0.0):
    """Feet of a cycle: planted they go back with the ground (straight, or round the turn), in the air they swing through.
    order: leg -> share of the cycle at which it lands. ahead: metres the middle of the step lies in front of the rest."""
    s, period = c.skeleton, c.frames / FPS
    v, w = c.speed / 100, np.radians(c.turn_rate)
    order = order or {'l': 0.0, 'r': 0.5}
    for q, start in order.items():
        side = 1 if q == 'l' else -1
        mid = s.ball[q] + [side * wide, -ahead, 0]
        centre = np.array([v / w, 0, 0]) if abs(w) > 1e-6 else None

        def at(tau):
            if centre is None:
                return mid + np.stack([0 * tau, v * tau, 0 * tau], -1)
            return centre + wp.mul(Z(np.degrees(-w * tau)), mid - centre)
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
        swing[:, 2] = s.ball[q][2] + lift * np.sin(np.pi * u ** 0.85) ** 1.15
        c.ball[q] = np.where(down[:, None], at(tau), swing) - s.ball[q]
        c.planted[q] = down
        turn = np.degrees(w) * hold / 2
        c.foot[q][:, 2] = np.where(down, -np.degrees(w) * tau, -turn + 2 * turn * keys(u, (0, 0), (1, 1)))
        heel = keys(p, (0, 10), (0.10, 0), (duty * 0.62, 0), (duty, -push), (duty + 0.3 * (1 - duty), -push * 1.3),
                    (duty + 0.82 * (1 - duty), 10), (1, 10))
        c.foot[q][:, 0] = heel
        c.grip[q] = 26 * keys(u, (0, 0), (0.35, 1), (0.8, 0), (1, 0)) - 8 * keys(u, (0.6, 0), (0.9, 1), (1, 0.3)) * ~down
        c.mark(f'footstep_{q}', start * c.frames)
    return order


def under_hip(c, below=0.11):
    """A foot in the air goes in the plane its leg swings in and stays below the hip: under a leaning body a folded leg would
    turn out at the hip and back within a frame."""
    s = c.skeleton
    G, H, _ = evaluate(c)
    P = G[:, s.at['pelvis']]
    for q in 'lr':
        d = wp.mul(np.swapaxes(P, -1, -2), H[:, s.at['foot_' + q]] - H[:, s.at['thigh_' + q]])
        out = s.head['foot_' + q][0] - s.head['thigh_' + q][0] - d[:, 0]
        up = np.clip(c.ball[q][:, 2] / max(c.ball[q][:, 2].max(), 1e-6), 0, 1) * ~c.planted[q]
        high = np.logaddexp(0, (d[:, 2] + below) / 0.02) * 0.02
        c.ball[q] += P[:, :, 0] * (out * up)[:, None] - P[:, :, 2] * (high * up)[:, None]
    return c


def low_hip(c):
    """Lowers the body until both legs reach their steps."""
    for _ in range(8):
        _, _, miss = evaluate(c)
        far = max(m.max() for m in miss.values())
        if far < 1e-4 or c.facts.get('lowered', 0) > 0.16:
            break
        down = min(1.2 * far + 0.002, 0.04)
        c.move[:, 2] -= down
        c.facts['lowered'] = c.facts.get('lowered', 0) + down
    return c


def walk_body(c, bob=0.022, sway=0.030, lean=2.4, duty=0.62):
    t = c.t
    c.move[:, 2] += bob * wave(t, 2, -0.28)
    c.move[:, 0] += sway * np.cos(2 * np.pi * (t - duty / 2))
    c.roll += lean * np.cos(2 * np.pi * (t - duty / 2 - 0.04))
    c.yaw -= 5.0 * np.cos(2 * np.pi * (t - 0.02))
    c.bend[:, 2] += 7.0 * np.cos(2 * np.pi * (t - 0.06))
    c.bend[:, 0] += 1.4 * wave(t, 2, -0.1)
    c.neck[:, 0] += 2.2 * wave(t, 2, 0.05)                            # the head pushes forward with every step and waits
    c.curl += 5.0 * wave(t, 2, 0.22)
    c.add_wings(hug=1.6 * wave(t, 2, -0.35), fold=-0.02)
    c.swish(3.0, 1, lag=0.07, up=0.7, phase=0.3)


def walk(s, name='walk', speed=130.0, rate=0.0, frames=33):
    c = stance(Clip(s, name, frames, True, speed, 'walk', rate))
    duty = 0.62
    gait(c, duty, 0.13, ahead=0.05 if speed > 0 else -0.02)
    walk_body(c, duty=duty)
    if rate:
        side = np.sign(rate)
        c.roll += side * 3.0
        c.bend[:, 2] += side * 9
        c.neck[:, 2] += side * 15
        c.wag(side=side * 2.2)
    if speed < 0:
        c.pitch += 5
        c.neck[:, 0] -= 5
    return low_hip(c)


def run(s, name='run', speed=440.0, rate=0.0, frames=18):
    c = stance(Clip(s, name, frames, True, speed, 'run', rate))
    t, duty = c.t, 0.40
    gait(c, duty, 0.27, push=48, ahead=0.07)
    c.pitch -= 9
    c.move[:, 2] += 0.035 * wave(t, 2, -0.42)                         # highest while both feet are off the ground
    c.move[:, 0] += 0.018 * np.cos(2 * np.pi * (t - duty / 2))
    c.roll += 3.0 * np.cos(2 * np.pi * (t - duty / 2))
    c.yaw -= 6.0 * np.cos(2 * np.pi * t)
    c.bend[:, 2] += 9.0 * np.cos(2 * np.pi * (t - 0.05))
    c.bend[:, 0] += 3.0 * wave(t, 2, -0.2)
    c.curl += -9 + 5 * wave(t, 2, 0.1)
    c.neck[:, 0] += 2 * wave(t, 2, 0.0)
    c.jaw -= 0.35 * s.shut
    # half open wings balance the body
    c.wings(fold=0.80 + 0.03 * wave(t, 2, 0.1), hug=16.0, flap=8 + 7 * wave(t, 2, -0.2), lag=5 * wave(t, 2, 0.05), sweep=6)
    c.wag(up=0.8)
    c.swish(3.4, 1, lag=0.06, up=1.4, phase=0.3)
    if rate:
        side = np.sign(rate)
        c.roll += side * 10
        c.bend[:, 2] += side * 8
        c.neck[:, 2] += side * 14
        c.wing['l' if side > 0 else 'r']['fold'] -= 0.16               # the inner wing opens and drags
        c.wing['l' if side > 0 else 'r']['flap'] -= 8
        c.wag(side=side * 2.6)
        return under_hip(low_hip(c))
    return low_hip(c)


def turn_in_place(s, name, rate):
    c = stance(Clip(s, name, 30, True, 0.0, 'turn', rate))
    t, side = c.t, np.sign(rate)
    order = {'l': 0.0, 'r': 0.5} if side > 0 else {'r': 0.0, 'l': 0.5}
    gait(c, 0.66, 0.10, push=16, order=order)
    c.move[:, 2] += 0.012 * wave(t, 2, -0.3)
    c.move[:, 0] += 0.022 * side * np.cos(2 * np.pi * (t - 0.33))
    c.roll += 1.5 * side + 1.5 * side * np.cos(2 * np.pi * (t - 0.33))
    c.bend[:, 2] += side * 9
    c.neck[:, 2] += side * (18 + 3 * wave(t, 2, 0.1))
    c.wag(side=side * 3.0)
    c.swish(2.0, 1, up=0.5)
    return low_hip(c)


def over_ground(c, gap=0.0):
    """Lifts the way of the clip where the mesh would be in the ground while no foot stands on it."""
    s = c.skeleton
    if s.mesh is None:
        return c
    G, H, _ = evaluate(c)
    low = np.array([s.skin(G, H, f)[:, 2].min() for f in range(c.n)]) + c.travel[:, 2]
    need = np.maximum(gap - 0.005 - low, 0) * ~(c.planted['l'] | c.planted['r'])
    near = np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.6) ** 2)
    c.travel[:, 2] += (near * need[None]).max(1) * ~(c.planted['l'] | c.planted['r'])
    return c


# ---------------------------------------------------------------- in the air

def beat(c, cycles, up, down, fold=0.40, sweep=10.0, twist=12.0, lag=16.0, billow=0.05, heave=0.05, phase=0.0, env=1.0, nod=2.5, warp=0.30):
    """Wing beats. The down stroke is slower than the way up, wide open, leading edge down and swinging forward; on the way
    up the wing folds and the leading edge rises. Tips trail the arm, the skin fills against the stroke, the body rises on
    the stroke and sinks between. env scales the stroke per sample. Returns the stroke's phase (0 = wings highest)."""
    a = 2 * np.pi * (cycles * c.t + phase)
    b = a - warp * np.sin(a)                                          # longer way down
    height, speed = np.cos(b), -np.sin(b)                             # speed: + on the way up
    mid, half = (up + down) / 2, (up - down) / 2
    c.add_wings(flap=env * (mid + half * height), sweep=env * sweep * (height * 0.8 + 0.2), lag=env * lag * np.sin(b + 0.35) * -1,
                twist=env * twist * np.where(speed > 0, 0.6 * speed, speed), billow=-env * billow * speed,
                fold=env * fold * np.clip(speed, 0, 1) ** 1.4)
    c.move[:, 2] += env * heave * -np.sin(b - 0.25)
    c.pitch += env * nod * np.cos(b + 0.6)
    return b


def flying(c, pitch=-40.0, legs=TRAIL, level=0.92, splay=5.0):
    """The body along its way, the head and the tail level, the legs behind."""
    c.pitch += pitch
    c.level += level
    c.tail_level += 0.9
    c.jaw += 0.8 * c.skeleton.shut
    for q in 'lr':
        c.air[q][:] = 1
        c.planted[q][:] = False
        c.hang[q][:] = legs
        c.splay[q][:] = splay
        c.grip[q][:] = 22
    c.wag(up=0.4)
    return c


def air_life(c, cycles, legs=2.5):
    """What the beats do to the rest of the body: neck, tail and legs answer late."""
    a = c.t * cycles
    c.neck[:, 0] += 2.0 * wave(a, 1, 0.12)
    c.curl += 4.0 * wave(a, 1, 0.32)
    for k in range(TAIL):
        c.tail[:, k, 0] += 1.5 * (0.4 + 0.6 * k / 9) * wave(a, 1, 0.45 - 0.07 * k)
    for q, late in (('l', 0.0), ('r', 0.12)):
        for i, share in enumerate((1.0, 1.5, 1.2, 2.0)):
            c.hang[q][:, i] += legs * share * wave(a, 1, 0.3 - 0.05 * i - late)


def fly(s, name='fly', speed=900.0, rate=0.0, frames=24):
    c = flying(Clip(s, name, frames, True, speed, 'fly', rate))
    beat(c, 1, 46, -34)
    air_life(c, 1)
    c.swish(1.6, 1, lag=0.09)
    if rate:
        bank(c, np.sign(rate), 26)
    return c


def bank(c, side, angle):
    """Into the turn: the body leans, the inner wing is lower and a little folded, the head looks round the bend."""
    c.roll += side * angle
    inner, outer = ('l', 'r') if side > 0 else ('r', 'l')
    c.wing[inner]['fold'] += 0.10
    c.wing[inner]['twist'] -= 4
    c.wing[outer]['twist'] += 5
    c.wing[outer]['flap'] += 4
    c.bend[:, 2] += side * 10
    c.neck[:, 2] += side * 20
    c.wag(side=side * 2.4)


def fly_fast(s):
    c = flying(Clip(s, 'fly_fast', 18, True, 1500.0, 'fly'), pitch=-48, legs=TRAIL + [-6, -8, -4, -6])
    beat(c, 1, 40, -40, fold=0.5, sweep=14, twist=15, lag=20, heave=0.04, billow=0.06)
    c.add_wings(sweep=10, fold=0.10)
    c.curl -= 12
    air_life(c, 1, 1.5)
    return c


def fly_up(s):
    c = flying(Clip(s, 'fly_up', 22, True, 500.0, 'fly'), pitch=-10, legs=TRAIL * 0.7)
    beat(c, 1, 56, -44, fold=0.55, sweep=16, twist=14, lag=22, heave=0.075, billow=0.07, nod=4)
    c.neck[:, 0] += 10
    air_life(c, 1, 4)
    return c


def hover(s, name='hover', frames=44):
    c = flying(Clip(s, name, frames, True, 0.0, 'hover'), pitch=4, legs=TRAIL * [0.35, 0.5, 0.35, 0.8], level=0.8, splay=8)
    beat(c, 2, 50, -38, fold=0.50, sweep=20, twist=20, lag=20, heave=0.085, billow=0.07, nod=4)
    air_life(c, 2, 5)
    c.neck[:, 2] += 4 * wave(c.t, 1, 0.2)
    c.move[:, 0] += 0.03 * wave(c.t, 1)
    c.roll += 2.0 * wave(c.t, 1, 0.2)
    c.swish(2.2, 1, lag=0.06)
    return c


def glide(s, name='glide', speed=1000.0, rate=0.0):
    c = flying(Clip(s, name, 90, True, speed, 'glide', rate), pitch=-43)
    t = c.t
    c.add_wings(flap=9 + 2.0 * wave(t, 1), twist=2.0 * wave(t, 2, 0.1), lag=-5 + 1.5 * wave(t, 3, 0.2), billow=0.045 + 0.006 * wave(t, 6), fold=0.04)
    for q, sign in (('l', 1), ('r', -1)):
        c.wing[q]['twist'] += sign * 3 * wave(t, 1, 0.3)
    c.roll += 3.5 * wave(t, 1)
    c.move[:, 2] += 0.03 * wave(t, 1, 0.25)
    c.pitch += 1.5 * wave(t, 1, 0.1)
    c.neck[:, 2] += 7 * wave(t, 1, 0.6)
    air_life(c, 2, 1.2)
    c.swish(2.0, 1, lag=0.08)
    if rate:
        bank(c, np.sign(rate), 30)
    return c


def dive(s):
    c = flying(Clip(s, 'dive', 30, True, 2200.0, 'glide'), pitch=-86, legs=TRAIL + [-6, -14, -10, -10], level=0.38, splay=2)
    t = c.t
    c.add_wings(fold=0.56, sweep=16, flap=8 + 1.5 * wave(t, 2), lag=3.0 * wave(t, 5) + 1.5 * wave(t, 7, 0.3), billow=0.012 * wave(t, 6), hug=6)
    c.curl -= 16
    c.tail_level[:] = 0.15
    c.neck[:, 0] += 1.2 * wave(t, 3)
    c.roll += 2 * wave(t, 1)
    for k in range(TAIL):
        c.tail[:, k, 0] += 1.4 * wave(t, 3, -0.11 * k)
    return c


def takeoff(s):
    """Crouch with the wings thrown up, leap on the first down stroke, two strokes more to a hover."""
    c = Clip(s, 'takeoff', 60)
    f = c.f
    jump = 17.0
    stand, sky = idle_start(s), start_of(hover, s)
    go = keys(f, (jump - 2, 0), (jump + 13, 1))
    mix(c, stand, sky, go)
    # wings: open and up during the crouch, then the strokes; the hover begins with the wings highest
    open_ = keys(f, (1, 1), (12, 0))
    flap = flow(f, (0, 0), (12, 50), (16, 58), (27, -46), (38, 52), (49, -38), (60, sky['wing']['l']['flap']))
    speed = np.gradient(flap) * FPS / 300
    for q in 'lr':
        w, late = c.wing[q], 0.0 if q == 'l' else 1.0
        w['fold'] = np.maximum(open_ * stand['wing'][q]['fold'], 0.52 * np.clip(speed, 0, 1) ** 1.3 * (f > 26) * keys(f, (53, 1), (60, 0))) + sky['wing'][q]['fold'] * keys(f, (53, 0), (60, 1))
        w['hug'] = stand['wing'][q]['hug'] * open_
        w['flap'] = flap + 2 * late * np.sin(np.pi * c.t)
        w['lag'] = 17 * np.clip(speed, -1.4, 1.4) * keys(f, (0, 0), (6, 1), (53, 1), (60, 0)) + sky['wing'][q]['lag'] * keys(f, (53, 0), (60, 1))
        w['twist'] = 14 * np.clip(speed, -1.2, 0.7) * keys(f, (0, 0), (10, 1), (53, 1), (60, 0)) + sky['wing'][q]['twist'] * keys(f, (53, 0), (60, 1))
        w['sweep'] = 16 * np.clip(flap / 50, -1, 1) * keys(f, (0, 0), (10, 1), (53, 1), (60, 0)) + sky['wing'][q]['sweep'] * keys(f, (53, 0), (60, 1))
        w['billow'] = -0.07 * np.clip(speed, -1.2, 1) * keys(f, (0, 0), (12, 1), (53, 1), (60, 0)) + sky['wing'][q]['billow'] * keys(f, (53, 0), (60, 1))
    sink = flow(f, (0, 0), (12, -0.26), (14, -0.27), (jump + 1, 0.10), (jump + 5, 0.06), (30, 0), (60, 0))
    c.move[:, 2] += sink
    c.pitch += flow(f, (0, 0), (12, -14), (jump, 12), (24, 6), (36, 0), (60, 0))
    c.curl += flow(f, (0, 0), (12, 16), (jump, -12), (30, 0), (60, 0))
    c.neck[:, 0] += flow(f, (0, 0), (12, 6), (jump, 14), (34, 0), (60, 0))
    c.jaw -= 10 * keys(f, (10, 0), (jump, 1), (34, 0))
    c.wag(up=flow(f, (0, 0), (12, 1.5), (jump + 2, -3.4), (32, 0), (60, 0)))
    for q, late in (('l', 0.0), ('r', 0.6)):
        c.air[q] = keys(f, (jump + 0.5 + late, 0), (jump + 7 + late, 1))
        c.foot[q][:, 0] = keys(f, (13, 0), (jump + 1, -52))
        c.ball[q][:, 2] += 0.55 * keys(f, (jump + 0.5 + late, 0), (jump + 9, 1))
        c.planted[q] = f <= jump
        c.grip[q] += 20 * keys(f, (jump, 0), (jump + 5, 1), (40, 0))
    c.travel[:, 2] = 2.6 * (1 - np.clip(1 - (f - jump) / (c.frames - jump), 0, 1) ** 1.6) * (f > jump)
    going_on(c, hover, 'end')
    over_ground(c)
    c.mark('leave_ground', jump)
    for k in (17, 39):
        c.mark('wing_beat', k)
    c.joins = {'start': ('idle', 0), 'end': ('hover', 0)}
    return c


def land(s):
    """Out of the hover: two braking strokes, talons first, the legs take the weight, the wings fold."""
    c = Clip(s, 'land', 66)
    f = c.f
    touch = 30.0
    stand, sky = idle_start(s), start_of(hover, s)
    mix(c, sky, stand, keys(f, (touch - 6, 0), (touch + 18, 1)))
    flap = flow(f, (0, sky['wing']['l']['flap']), (11, -34), (21, 48), (31, -26), (40, 22), (50, 6), (62, 0), (66, 0))
    speed = np.gradient(flap) * FPS / 300
    early = keys(f, (0, 1), (6, 0))
    late_ = keys(f, (3, 0), (8, 1), (40, 1), (54, 0))
    close = keys(f, (40, 0), (61, 1))
    for q in 'lr':
        w = c.wing[q]
        shut = keys(f, (40 + (2 if q == 'r' else 0), 0), (61 + (2 if q == 'r' else 0), 1))
        w['fold'] = np.maximum(shut * stand['wing'][q]['fold'], 0.5 * np.clip(speed, 0, 1) ** 1.3 * (f > 6)) + sky['wing'][q]['fold'] * early
        w['hug'] = stand['wing'][q]['hug'] * close
        w['flap'] = flap
        for k, v in (('lag', 17 * np.clip(speed, -1.4, 1.4)), ('twist', 16 * np.clip(speed, -1.2, 0.7) + 8), ('sweep', 14 * np.clip(flap / 50, -1, 1) - 6),
                     ('billow', -0.07 * np.clip(speed, -1.2, 1))):
            w[k] = v * late_ + sky['wing'][q][k] * early
    c.pitch += flow(f, (0, 0), (12, 14), (24, 20), (35, -4), (43, -6), (56, 0), (66, 0))
    c.move[:, 2] += flow(f, (0, 0), (10, 0.03), (touch - 2, 0.10), (touch + 8, -0.22), (touch + 20, 0.02), (56, 0), (66, 0))
    c.neck[:, 0] += flow(f, (0, 0), (16, -14), (touch, -10), (38, 5), (56, 0), (66, 0))
    c.curl += flow(f, (0, 0), (18, 10), (34, -6), (50, 0), (66, 0))
    c.jaw -= 9 * keys(f, (12, 0), (24, 1), (44, 0))
    c.wag(up=flow(f, (0, 0), (18, -3), (32, 3), (46, -0.6), (66, 0)))
    for q, lag in (('l', 0.0), ('r', 1.5)):
        c.air[q] = keys(f, (touch - 7 + lag, 1), (touch + lag, 0))
        reach = keys(f, (6, 0), (touch - 6, 1))[:, None]
        c.hang[q] = c.hang[q] * (1 - reach) + reach * (REACHING * 0.55)
        c.ball[q][:, 2] += 0.12 * keys(f, (touch - 7 + lag, 1), (touch + lag, 0))
        c.foot[q][:, 0] += keys(f, (0, 0), (touch - 8, 24), (touch + lag, 14), (touch + 4 + lag, 0))
        c.grip[q] = c.grip[q] * keys(f, (touch - 10, 1), (touch - 1, 0)) - 14 * keys(f, (8, 0), (touch - 3, 1), (touch + 4, 0))
        c.planted[q] = f >= touch + lag
        c.mark(f'footstep_{q}', touch + lag)
    u = np.clip(f / touch, 0, 1)                                                      # above the ground: out of the hover without a jolt, 0.8 m/s at the touch
    c.travel[:, 2] = 2.6 * (1 - u * u * (3 - 2 * u) - 0.3 * (u - 1) * u * u)
    going_on(c, hover, 'start')
    over_ground(c)
    c.mark('touch_ground', touch)
    for k in (1, 22):
        c.mark('wing_beat', k)
    c.joins = {'start': ('hover', 0), 'end': ('idle', 0)}
    return c


# ---------------------------------------------------------------- poses handed from clip to clip

PLAIN = ('move', 'pitch', 'roll', 'yaw', 'bend', 'neck', 'nod', 'curl', 'jaw', 'level', 'tail', 'tail_level')
SIDED = ('ball', 'foot', 'air', 'hang', 'splay', 'grip')


def snapshot(c, f=0):
    """The controls of one sample. The tail is taken as it hangs, after the chain's own motion."""
    out = {k: np.array(getattr(c, k)[f]) for k in PLAIN}
    out.update({k: {q: np.array(getattr(c, k)[q][f]) for q in 'lr'} for k in SIDED})
    out['wing'] = {q: {k: float(v[f]) for k, v in c.wing[q].items()} for q in 'lr'}
    s = c.skeleton
    G, H, _ = evaluate(c)
    out['hock'] = {q: float(c.hock[q][f]) for q in 'lr'}
    ids = [s.at[n] for n in s.tails_] + [s.at['barb']]
    points = np.concatenate([H[:, ids], (H[:, ids[-1]] + wp.mul(G[:, ids[-1]], s.tails[ids[-1]] - s.heads[ids[-1]]))[:, None]], 1)
    after = f + 1 if f < c.frames else 1 if c.loop else f
    out['tail_points'] = points[f], (points[after] - points[f]) * FPS
    return out


_poses = {}


def start_of(make, s, f=0):
    key = (make.__name__, f)
    if key not in _poses:
        _poses[key] = snapshot(make(s), f)
    return _poses[key]


def idle_start(s):
    return start_of(idle, s)


def mix(c, a, b, w):
    """Fills every control with the way from pose a to pose b; w is 0..1 per sample."""
    w = np.broadcast_to(np.asarray(w, float), (c.n,))
    blend = lambda x, y: np.multiply.outer(1 - w, x) + np.multiply.outer(w, y)
    for k in PLAIN:
        setattr(c, k, blend(a[k], b[k]))
    for k in SIDED:
        setattr(c, k, {q: blend(a[k][q], b[k][q]) for q in 'lr'})
    c.wing = {q: {k: blend(a['wing'][q][k], b['wing'][q][k]) for k in WING} for q in 'lr'}
    c.tail_ends = a['tail_points'], b['tail_points']
    return c


def going_on(c, make, end, over=12):
    """The loop make does not stop where the clip starts from its first frame (or ends on it): what the loop does there
    goes on under the clip and fades within so many frames, so no control changes its speed at the cut."""
    g = make(c.skeleton)
    at = (c.f if end == 'start' else c.f - c.frames).astype(int) % g.frames
    w = keys(c.f, (0, 1), (over, 0)) if end == 'start' else keys(c.f, (c.frames - over, 0), (c.frames, 1))
    more = lambda v: (v[at] - v[0]) * w.reshape(-1, *[1] * (v.ndim - 1))
    for k in PLAIN:
        setattr(c, k, getattr(c, k) + more(getattr(g, k)))
    for q in 'lr':
        for k in SIDED:
            getattr(c, k)[q] = getattr(c, k)[q] + more(getattr(g, k)[q])
        for k in WING:
            c.wing[q][k] = c.wing[q][k] + more(g.wing[q][k])
    return c


def held(s, name, frames, pose=None):
    """A clip that starts and ends in the idle's first pose (or another one)."""
    c = Clip(s, name, frames)
    pose = pose or idle_start(s)
    mix(c, pose, pose, 0.0)
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


# ---------------------------------------------------------------- idle breaks

def step(c, q, a, b, to, lift=0.10, heel=-28.0):
    """A foot lifts at frame a and stands at frame b on `to` (offset from rest: left, back[, yaw])."""
    f, i = c.f, int(a)
    w, u = keys(f, (a, 0), (b, 1)), np.clip((f - a) / (b - a), 0, 1)
    for k in (0, 1):
        c.ball[q][:, k] += w * (to[k] - c.ball[q][i, k])
    c.ball[q][:, 2] += lift * np.sin(np.pi * u ** 0.85) ** 1.2
    c.foot[q][:, 0] += keys(u, (0, 0), (0.25, heel), (0.8, 8), (1, 0))
    c.grip[q] += 20 * keys(u, (0, 0), (0.35, 1), (0.8, 0))
    if len(to) > 2:
        c.foot[q][:, 2] += w * (to[2] - c.foot[q][i, 2])
    c.planted[q] &= ~((f > a) & (f < b))
    c.mark(f'footstep_{q}', b)
    return c


def open_wings(c, w, fold=0.0, **controls):
    """Both wings from folded (w = 0) to the given controls (w = 1); w (samples,) or {side: w}."""
    for q in 'lr':
        k = w[q] if isinstance(w, dict) else w
        aim = {**{n: 0.0 for n in WING}, 'fold': fold, **controls}
        for n in WING:
            c.wing[q][n] = c.wing[q][n] * (1 - k) + k * aim[n]
    return c


def tremble(c, hz, seed=0):
    """Small fast unrest, -1 to 1, never the same twice."""
    t = c.f / FPS
    return 0.5 * np.sin(2 * np.pi * hz * t + seed) + 0.3 * np.sin(2 * np.pi * hz * 1.73 * t + 2 * seed + 1) + 0.2 * np.sin(2 * np.pi * hz * 0.61 * t + 5 * seed)


def shake_off(c, at, hz, decay):
    """What a blow or a jerk leaves behind: starts at frame `at`, swings and dies; peak about 1."""
    s = np.maximum(c.f - at, 0) / FPS
    return np.sin(2 * np.pi * hz * s) * np.exp(-decay * s) * 1.35


def idle_look(s):
    """Something moved: the head snaps round, waits, tilts; then the other side."""
    c = held(s, 'idle_look', 104)
    f = c.f
    side = flow(f, (0, 0), (6, 3), (13, -42), (17, -39), (40, -44), (48, -30), (57, 46), (61, 42), (84, 47), (98, 2), (104, 0))
    c.neck[:, 2] += side
    c.nod[:, 2] += flow(f, (0, 0), (13, -14), (42, -8), (57, 16), (84, 10), (104, 0))
    c.nod[:, 1] += flow(f, (0, 0), (20, 0), (27, 17), (40, 15), (50, 0), (64, 0), (71, -20), (84, -17), (98, 0), (104, 0))
    c.bend[:, 2] += 0.22 * flow(f, (0, 0), (18, -40), (44, -42), (62, 44), (86, 42), (104, 0))
    c.curl += flow(f, (0, 0), (14, 12), (42, 4), (58, 13), (86, 3), (104, 0))
    c.neck[:, 0] += flow(f, (0, 0), (14, 8), (30, 2), (58, 8), (88, 0), (104, 0))
    c.move[:, 0] += 0.02 * flow(f, (0, 0), (18, -1), (44, -1), (64, 1), (86, 1), (104, 0))
    c.roll += 1.6 * flow(f, (0, 0), (18, -1), (44, -1), (64, 1), (86, 1), (104, 0))
    c.move[:, 2] += 0.012 * flow(f, (0, 0), (14, 1), (44, 0.3), (58, 1), (88, 0), (104, 0))
    c.add_wings(hug=flow(f, (0, 0), (13, -4), (22, 0), (56, -4), (66, 0), (104, 0)), fold=flow(f, (0, 0), (13, -0.05), (24, 0), (56, -0.05), (68, 0), (104, 0)))
    c.jaw += flow(f, (0, 0), (68, 0), (74, -7), (78, 0), (82, -5), (88, 0), (104, 0))
    env = keys(f, (0, 0), (12, 1), (90, 1), (104, 0))
    c.swish(3.4, 3, lag=0.10, up=0.8, env=env)
    return c


def idle_preen(s):
    """The left wing opens a little, the head goes round and works along the arm."""
    c = held(s, 'idle_preen', 128)
    f = c.f
    w = keys(f, (4, 0), (26, 1), (100, 1), (120, 0))
    c.wing['l']['fold'] += w * -0.34
    c.wing['l']['hug'] += w * -16
    c.wing['l']['flap'] += w * (4 + 1.2 * tremble(c, 1.6))
    c.wing['l']['sweep'] += w * -12
    c.wing['r']['hug'] += w * 3
    look = keys(f, (8, 0), (32, 1), (94, 1), (116, 0))
    c.neck[:, 2] += 96 * look
    c.nod[:, 2] += 46 * look
    c.neck[:, 0] += -10 * look
    c.curl += 20 * look
    c.nod[:, 0] += -20 * look
    work = keys(f, (34, 0), (40, 1), (88, 1), (94, 0))
    along = flow(f, (32, 0), (52, 1), (60, 0.2), (80, 1), (92, 0))
    c.neck[:, 2] += -14 * along * look
    c.neck[:, 0] += work * (-5 * along + 2.0 * np.sin(2 * np.pi * 3.2 * f / FPS))
    c.nod[:, 0] += work * 4.5 * np.sin(2 * np.pi * 3.2 * f / FPS + 0.9)
    c.jaw += work * 6 * np.sin(2 * np.pi * 3.2 * f / FPS + 1.8) - 4 * work
    c.bend[:, 2] += 20 * look
    c.roll += 2.5 * look
    c.move[:, 0] += -0.022 * look
    env = keys(f, (0, 0), (20, 1), (110, 1), (128, 0))
    c.swish(2.6, 2, up=0.5, env=env)
    c.add_wings(hug=1.5 * wave(c.t, 4) * env)
    c.bend[:, 0] += 1.2 * wave(c.t, 3) * env
    return c


def idle_shake(s):
    """A shiver that starts at the head and runs to the barb, wings rustling."""
    c = held(s, 'idle_shake', 72)
    f = c.f
    turn = lambda late, up, down: keys(f, (8 + late, 0), (14 + late, 1), (up + late, 1), (down + late, 0))
    swing = lambda late: np.sin(2 * np.pi * 5.2 * (f - late) / FPS)
    c.nod[:, 1] += 24 * turn(0, 30, 44) * swing(0)
    c.neck[:, 1] += 15 * turn(1, 32, 46) * swing(1.2)
    c.neck[:, 2] += 5 * turn(1, 32, 46) * swing(2.0)
    c.bend[:, 1] += 11 * turn(3, 34, 48) * swing(2.4)
    c.roll += 3.5 * turn(4, 35, 50) * swing(3.2)
    for q, sign in (('l', 1), ('r', -1)):
        r = turn(4, 38, 54)
        c.wing[q]['hug'] += r * (-9 + sign * 6 * swing(3.4))
        c.wing[q]['fold'] += r * (-0.10 + sign * 0.03 * swing(3.4))
        c.wing[q]['lag'] += r * sign * 5 * swing(4.4)
    for k in range(TAIL):
        c.tail[:, k, 1] += 5.0 * (0.4 + 0.06 * k) * turn(8 + 1.2 * k, 34, 46) * swing(6 + 1.1 * k)
    low = keys(f, (0, 0), (9, 1), (36, 1), (56, 0))
    c.move[:, 2] -= 0.045 * low
    c.neck[:, 0] += -14 * low
    c.curl += 8 * low
    c.jaw += -5 * turn(0, 30, 42)
    c.neck[:, 0] += 5 * keys(f, (52, 0), (60, 1), (72, 0))
    return c


def idle_roar(s):
    """The body rises, the wings stand up, the beak opens to the sky and the furnace is seen between the ribs."""
    c = held(s, 'idle_roar', 92)
    f = c.f
    dip = keys(f, (0, 0), (12, 1), (22, 0))
    up = flow(f, (0, 0), (12, 0), (25, 1.06), (30, 1), (62, 1), (84, 0), (92, 0))
    shiver = keys(f, (24, 0), (30, 1), (56, 1), (64, 0))
    c.move[:, 2] += -0.07 * dip + 0.05 * up
    c.pitch += -7 * dip + 13 * up
    c.bend[:, 0] += -5 * dip + 9 * up + 0.7 * shiver * tremble(c, 8)
    c.curl += 20 * dip - 10 * up
    c.neck[:, 0] += -9 * dip + 17 * up
    c.nod[:, 0] += 6 * dip + 7 * up + 1.4 * shiver * tremble(c, 9, 1)
    c.nod[:, 2] += 7 * shiver * np.sin(2 * np.pi * (f - 26) / 38)
    c.jaw += 3 * dip - (c.skeleton.shut + 7) * flow(f, (0, 0), (17, 0), (27, 1), (58, 0.96), (68, 0), (92, 0)) + 1.2 * shiver * tremble(c, 11, 2)
    w = flow(f, (0, 0), (10, 0.04), (27, 1.04), (32, 1), (62, 0.96), (86, 0), (92, 0))
    open_wings(c, np.clip(w, 0, 1), fold=0.20, flap=36, sweep=-10, lag=-4, billow=0.03, hug=0)
    c.add_wings(lag=1.8 * shiver * tremble(c, 7, 3), flap=4 * (w - np.clip(w, 0, 1)))
    c.wag(up=flow(f, (0, 0), (12, -0.6), (28, 1.8), (60, 1.6), (84, 0), (92, 0)))
    c.swish(1.6, 4, env=shiver)
    c.mark('roar', 26)
    return c


def stretch(s):
    """One wing long back and down with the leg of the same side, then both wings up over the back, a yawn, and folded away."""
    c = held(s, 'stretch', 150)
    f = c.f
    one = keys(f, (6, 0), (30, 1), (48, 1), (64, 0))
    c.move[:, 0] += -0.075 * one
    c.roll += -5 * one
    w = c.wing['l']
    for n, v in (('fold', 0.06), ('flap', -8), ('sweep', 26), ('hug', 0), ('lag', 4), ('billow', 0.015), ('spread', 6)):
        w[n] = w[n] * (1 - one) + v * one
    c.air['l'] = np.clip(1.6 * keys(f, (8, 0), (30, 1), (48, 1), (62, 0)) - 0.0, 0, 1)
    c.hang['l'][:] = np.array([-52, -14, -10, -30])
    c.ball['l'][:, 2] += 0.30 * keys(f, (7, 0), (15, 1), (55, 1), (63, 0))
    c.ball['l'][:, 1] += 0.22 * keys(f, (7, 0), (16, 1), (54, 1), (63, 0))
    c.planted['l'] &= ~((f > 7) & (f < 63))
    c.mark('footstep_l', 63)
    c.grip['l'] += -12 * one
    c.neck[:, 2] += 14 * one
    c.curl += -6 * one
    both = keys(f, (66, 0), (90, 1), (108, 1), (134, 0))
    quiver = keys(f, (88, 0), (93, 1), (104, 1), (110, 0))
    open_wings(c, both, fold=0.02, flap=50, sweep=4, spread=8, lag=-6, billow=0.02)
    c.add_wings(lag=1.5 * quiver * tremble(c, 7))
    c.pitch += -13 * both
    c.move[:, 2] += -0.05 * both
    c.move[:, 1] += 0.03 * both
    c.curl += -18 * both
    c.neck[:, 0] += 9 * both
    c.jaw += -(s.shut + 5) * keys(f, (84, 0), (95, 1), (103, 1), (112, 0))
    c.nod[:, 0] += 8 * keys(f, (84, 0), (95, 1), (103, 1), (114, 0))
    c.nod[:, 1] += 9 * quiver * np.sin(2 * np.pi * (f - 88) / 22)
    c.wag(up=2.0 * both + 0.8 * one)
    c.swish(1.8, 3, env=keys(f, (0, 0), (20, 1), (130, 1), (150, 0)))
    return c


# ---------------------------------------------------------------- blows

def attack_bite(s):
    """Neck drawn back in an S, a long step and the whole body behind the beak; it tears once and steps back."""
    c = held(s, 'attack_bite', 46)
    f, hit = c.f, 18
    back = keys(f, (0, 0), (11, 1), (hit - 1, 0))
    out = flow(f, (0, 0), (10, 0), (hit, 1), (hit + 3, 1.04), (28, 0.8), (42, 0), (46, 0))
    tear = keys(f, (hit, 0), (hit + 3, 1), (27, 1), (33, 0))
    c.move[:, 1] += 0.09 * back - 0.34 * out
    c.move[:, 2] += -0.05 * back - 0.06 * out
    c.pitch += 5 * back - 11 * out
    c.bend[:, 0] += 5 * back - 6 * out
    c.curl += 26 * back - 30 * out
    c.neck[:, 0] += 8 * back - 9 * out
    c.nod[:, 0] += -10 * back + 7 * out
    c.jaw += -(s.shut + 6) * flow(f, (0, 0), (7, 0), (14, 1), (16, 1), (hit + 1, -0.10), (30, 0), (46, 0))
    c.neck[:, 2] += tear * 15 * np.sin(2 * np.pi * (f - hit) / 9.0)
    c.nod[:, 1] += tear * 20 * np.sin(2 * np.pi * (f - hit) / 9.0 + 0.7)
    c.bend[:, 2] += tear * 4 * np.sin(2 * np.pi * (f - hit) / 9.0 - 0.5)
    step(c, 'l', 9, hit, (0.0, -0.46), 0.13)
    step(c, 'l', 32, 42, (0.0, 0.0), 0.09)
    c.foot['r'][:, 0] += -26 * keys(f, (12, 0), (hit, 1), (27, 1), (36, 0))
    w = flow(f, (0, 0), (10, 0.30), (hit, 0.62), (24, 0.5), (42, 0), (46, 0))
    open_wings(c, np.clip(w, 0, 1), fold=0.25, flap=34, sweep=14, lag=5)
    c.wag(up=flow(f, (0, 0), (10, -1.6), (hit + 1, 2.4), (30, 0.6), (46, 0)))
    c.mark('contact', hit)
    return c


def attack_claw(s):
    """A leap off both feet, wings out, the talons thrown forward and raked down."""
    c = held(s, 'attack_claw', 58)
    f, up, hit, down = c.f, 14.0, 25, 35.0
    crouch = keys(f, (0, 0), (11, 1), (up, 0))
    fly_ = keys(f, (up - 1, 0), (up + 6, 1), (down - 5, 1), (down, 0))
    land_ = flow(f, (down - 1, 0), (down + 4, 1), (down + 17, 0), (58, 0))
    rise = np.where((f > up) & (f < down), np.sin(np.pi * np.clip((f - up) / (down - up), 0, 1)) * 0.62, 0)
    c.travel[:, 2] = rise
    c.travel[:, 1] = -1.5 * keys(f, (up, 0), (down, 1)) * 0.5 - 1.5 * 0.5 * np.clip((f - up) / (down - up), 0, 1)
    c.move[:, 2] += -0.23 * crouch + 0.06 * keys(f, (up - 3, 0), (up, 1), (up + 6, 0)) - 0.20 * land_
    c.pitch += -12 * crouch + 26 * keys(f, (up - 2, 0), (hit - 3, 1), (down + 2, 0)) - 8 * land_
    c.curl += 16 * crouch + 14 * fly_
    c.neck[:, 0] += -12 * fly_ + 4 * land_
    c.jaw += -(s.shut + 4) * keys(f, (12, 0), (20, 1), (30, 1), (40, 0))
    for q, late in (('l', 0.0), ('r', 1.6)):
        c.planted[q] = (f <= up) | (f >= down)
        c.foot[q][:, 0] += keys(f, (10, 0), (up, -44), (up + 5, 0))
        c.air[q] = keys(f, (up, 0), (up + 5, 1), (down - 5, 1), (down, 0))
        rake = keys(f, (hit - 7 + late, 0), (hit + late, 1))[:, None]
        c.hang[q] = (1 - rake) * (REACHING * [1.35, 0.5, 1.2, 1.2]) + rake * (REACHING * [0.85, 2.0, 0.4, -0.2])
        c.grip[q] += -20 * keys(f, (up, 0), (hit - 3 + late, 1), (hit + late, 0)) + 34 * keys(f, (hit - 2 + late, 0), (hit + 2 + late, 1), (down - 2, 0))
        c.mark(f'footstep_{q}', down)
    flap = flow(f, (0, 0), (9, 44), (up, 52), (hit - 4, -20), (hit + 2, 34), (down, 40), (down + 6, 8), (52, 0), (58, 0)) * keys(f, (0, 0), (7, 1))
    open_wings(c, keys(f, (1, 0), (11, 1), (down + 3, 1), (54, 0)), fold=0.06, sweep=-4)
    speed = np.gradient(flap) / 10 * keys(f, (0, 0), (3, 1))          # the skin starts to trail once the wing moves
    c.add_wings(flap=flap, lag=16 * np.clip(speed, -1.2, 1.2), billow=-0.06 * np.clip(speed, -1, 1), fold=0.3 * np.clip(speed, 0, 1))
    c.wag(up=flow(f, (0, 0), (10, 1), (up + 3, -2.5), (hit, 2.2), (down + 4, 1.4), (58, 0)))
    c.mark('contact', hit)
    over_ground(c)
    return c


def attack_wing(s):
    """Rears up with both wings thrown high and beats them down on what stands before it: a gust and two arms of bone."""
    c = held(s, 'attack_wing', 58)
    f, hit = c.f, 27
    rear = flow(f, (0, 0), (17, 1), (20, 1), (hit + 1, -0.55), (hit + 6, -0.5), (48, 0), (58, 0))
    c.pitch += 17 * rear
    c.bend[:, 0] += 9 * rear
    c.move[:, 2] += flow(f, (0, 0), (8, -0.06), (18, 0.07), (hit + 1, -0.17), (hit + 7, -0.15), (48, 0), (58, 0))
    c.move[:, 1] += flow(f, (0, 0), (17, 0.10), (hit + 1, -0.17), (hit + 7, -0.14), (48, 0), (58, 0))
    c.curl += flow(f, (0, 0), (17, 18), (hit, -8), (40, 0), (58, 0))
    c.neck[:, 0] += flow(f, (0, 0), (17, 7), (hit, -8), (44, 0), (58, 0))
    c.jaw += -(s.shut + 6) * keys(f, (10, 0), (18, 1), (34, 1), (44, 0))
    w = keys(f, (2, 0), (15, 1), (hit + 9, 1), (54, 0))
    open_wings(c, w, fold=0.02)
    flap = flow(f, (0, 0), (17, 60), (19, 62), (hit + 1, -30), (hit + 5, -26), (44, 14), (56, 0), (58, 0))
    speed = np.gradient(flap) / 12
    c.add_wings(flap=flap * w, lag=17 * np.clip(speed, -1.4, 1.2) * w, billow=-0.075 * np.clip(speed, -1.2, 1) * w,
                sweep=w * flow(f, (0, 0), (18, 16), (hit + 1, -26), (hit + 6, -22), (46, 0), (58, 0)), twist=w * -12 * np.clip(-speed, 0, 1.2),
                fold=0.35 * np.clip(speed, 0, 1) * w)
    for q in 'lr':
        c.foot[q][:, 0] += -12 * keys(f, (12, 0), (18, 1), (hit, 0))
    c.wag(up=flow(f, (0, 0), (17, -0.2), (hit + 2, 2.6), (42, 0.5), (58, 0)))
    c.tail_level += (1 - c.tail_level) * keys(f, (4, 0), (14, 1), (hit + 8, 1), (50, 0))
    c.mark('contact', hit)
    return c


def attack_tail(s):
    """The barb comes over the back like a sting: the body dives under it, the tail coils up and stabs down in front."""
    c = held(s, 'attack_tail', 52)
    f, hit = c.f, 23
    coil = keys(f, (0, 0), (14, 1), (hit, 0))
    stab = flow(f, (0, 0), (13, 0), (hit, 1), (hit + 4, 0.96), (40, 0.08), (48, 0), (52, 0))
    c.pitch += -9 * coil - 31 * stab
    c.bend[:, 0] += -5 * coil - 7 * stab
    c.move[:, 2] += -0.07 * coil - 0.10 * stab
    c.move[:, 1] += 0.07 * coil - 0.36 * stab
    c.level += (0.9 - c.level) * stab
    c.neck[:, 0] += 8 * stab
    step(c, 'l', 12, hit, (0.0, -0.50), 0.12)
    step(c, 'l', 36, 47, (0.0, 0.0), 0.09)
    c.foot['r'][:, 0] += -24 * keys(f, (15, 0), (hit, 1), (28, 1), (40, 0))
    c.curl += 14 * coil - 6 * stab
    c.jaw += -9 * stab
    c.tail_level *= 1 - stab
    rise = np.array([13, 15, 16, 16, 15, 12, 8, 3, -4, -8], float)
    thrust = np.array([24, 27, 27, 25, 21, 14, 6, -2, -9, -12], float)
    c.tail[:, :, 0] += coil[:, None] * rise + stab[:, None] * thrust
    c.whip = 1 - 0.45 * keys(f, (0, 0), (6, 1), (44, 1), (52, 0))     # it begins and ends as the idle's tail hangs
    w = flow(f, (0, 0), (14, 0.5), (hit, 0.75), (34, 0.5), (48, 0), (52, 0))
    open_wings(c, np.clip(w, 0, 1), fold=0.35, flap=-6, sweep=10)
    c.mark('contact', hit)
    return c


def attack_sweep(s):
    """The hips wind up and whip round, the tail follows a moment later across everything beside and behind."""
    c = held(s, 'attack_sweep', 60)
    f, hit = c.f, 24
    wind = flow(f, (0, 0), (13, 1), (15, 1), (hit + 4, -1.25), (34, -1.1), (52, 0), (60, 0))
    late = flow(f, (0, 0), (14, 1), (17, 1), (hit + 7, -1.3), (38, -1.0), (55, 0), (60, 0))
    c.yaw += 30 * wind
    c.bend[:, 2] += -24 * wind
    c.neck[:, 2] += -34 * wind
    c.move[:, 2] += -0.07 * np.abs(wind) + 0.03 * np.maximum(wind, 0)
    c.move[:, 0] += 0.05 * wind
    c.pitch += -7 * np.abs(wind)
    c.roll += -5 * wind
    c.tail[:, :, 1] += -late[:, None] * np.linspace(5, 9, TAIL)
    c.tail[:, :, 0] += np.abs(late)[:, None] * -0.8
    for q, sign in (('l', 1), ('r', -1)):
        c.foot[q][:, 2] += 15 * wind
        w = flow(f, (0, 0), (13, 0.45), (hit, 0.72), (36, 0.6), (53, 0), (60, 0))
        k = np.clip(w, 0, 1)
        for n, v in (('fold', 0.28), ('flap', 18), ('sweep', 0), ('hug', 0)):
            c.wing[q][n] = c.wing[q][n] * (1 - k) + v * k
        c.wing[q]['flap'] += -12 * sign * wind
    c.jaw += -10 * keys(f, (14, 0), (hit, 1), (38, 0))
    c.mark('contact', hit)
    return c


def attack_breath(s):
    """The furnace: a long breath in with the chest up, then the neck goes low and long and pours fire from side to side."""
    c = held(s, 'attack_breath', 92)
    f, a, b = c.f, 34, 68
    fill = flow(f, (0, 0), (24, 1), (29, 1.05), (a, 0), (92, 0))
    pour = flow(f, (0, 0), (28, 0), (a, 1), (b, 1), (80, 0), (92, 0))
    c.move[:, 2] += 0.03 * fill - 0.10 * pour
    c.move[:, 1] += 0.07 * fill - 0.10 * pour
    c.pitch += 9 * fill - 11 * pour
    c.bend[:, 0] += 10 * fill - 4 * pour + 0.8 * pour * tremble(c, 8)
    c.curl += 26 * fill - 20 * pour
    c.neck[:, 0] += 5 * fill - 8 * pour
    c.nod[:, 0] += -14 * fill + 9 * pour + 1.0 * pour * tremble(c, 10, 2)
    side = flow(f, (a - 3, 0), (42, -1), (58, 1), (b + 3, 0.5), (82, 0))
    c.neck[:, 2] += 26 * side * pour
    c.bend[:, 2] += 9 * side * pour
    c.jaw += 2.5 * fill - (s.shut + 8) * pour + 1.4 * pour * tremble(c, 12, 4)
    w = flow(f, (0, 0), (26, 0.55), (a, 0.9), (b, 0.8), (84, 0), (92, 0))
    open_wings(c, np.clip(w, 0, 1), fold=0.32, flap=26, sweep=-6, lag=-3)
    c.add_wings(lag=1.6 * pour * tremble(c, 7, 6), hug=0)
    step(c, 'r', 25, a + 1, (-0.03, -0.26), 0.08)
    step(c, 'r', 74, 85, (0.0, 0.0), 0.07)
    c.wag(up=flow(f, (0, 0), (26, -1.5), (a + 2, 2.2), (b, 1.6), (86, 0), (92, 0)))
    c.swish(2.0, 3, env=pour)
    c.mark('contact', a)
    c.mark('breath_end', b)
    return c


# ---------------------------------------------------------------- blows from the air (all from the hover back to it)

def in_hover(s, name):
    """A clip that lays something over one round of the hover."""
    c = hover(s, name)
    c.loop = False
    c.gait = 'hover'
    c.joins = {'start': ('hover', 0), 'end': ('hover', 0)}
    c.tail_ends = (start_of(hover, s)['tail_points'],) * 2
    return c


def attack_air_talon(s):
    """Between two beats the legs come up and the body falls on its talons."""
    c = in_hover(s, 'attack_air_talon')
    f, hit = c.f, 20
    reach = keys(f, (4, 0), (13, 1), (hit + 3, 1), (36, 0))
    c.pitch += flow(f, (0, 0), (9, -10), (hit, 27), (30, 12), (44, 0))
    c.move[:, 1] += flow(f, (0, 0), (9, 0.16), (hit, -0.42), (28, -0.30), (44, 0))
    c.move[:, 2] += flow(f, (0, 0), (9, 0.12), (hit, -0.20), (30, 0.03), (44, 0))
    for q, late in (('l', 0), ('r', 1.5)):
        r = keys(f, (hit - 6 + late, 0), (hit + late, 1))[:, None]
        aim = (1 - r) * (REACHING * [1.25, 0.6, 1.1, 1.0]) + r * (REACHING * [0.7, 2.2, 0.3, -0.4])
        c.hang[q] = c.hang[q] * (1 - reach[:, None]) + aim * reach[:, None]
        c.grip[q] += reach * (-34 * (1 - r[:, 0]) + 22 * r[:, 0])
    c.curl += 16 * reach
    c.neck[:, 0] += -10 * reach
    c.jaw += -(s.shut + 5) * keys(f, (9, 0), (17, 1), (27, 1), (36, 0))
    c.mark('contact', hit)
    return c


def attack_air_breath(s):
    c = in_hover(s, 'attack_air_breath')
    f, a, b = c.f, 16, 34
    fill, pour = flow(f, (0, 0), (11, 1), (a, 0), (44, 0)), flow(f, (0, 0), (11, 0), (a, 1), (b, 1), (42, 0), (44, 0))
    c.curl += 24 * fill - 16 * pour
    c.neck[:, 0] += 6 * fill - 22 * pour
    c.nod[:, 0] += -10 * fill - 6 * pour + 1.2 * pour * tremble(c, 10, 2)
    c.neck[:, 2] += 20 * pour * flow(f, (a, 0), (22, -1), (31, 1), (40, 0))
    c.bend[:, 0] += 8 * fill - 7 * pour
    c.pitch += 8 * pour
    c.jaw += -(s.shut + 8) * pour + 1.4 * pour * tremble(c, 12, 4)
    c.mark('contact', a)
    c.mark('breath_end', b)
    return c


# ---------------------------------------------------------------- being hit

def flinch(s, name, push, pitch=0.0, roll=0.0, yaw=0.0, frames=18, deep=1.0):
    """A blow from one side: the body goes with it at once, the neck and the tail a moment later, the wings start open."""
    c = held(s, name, frames)
    f = c.f
    end = keys(f, (0, 1), (frames - 6, 1), (frames, 0))
    hit, late, last = (shake_off(c, k, 1.7, 5.2) * end for k in (0.5, 1.6, 2.8))
    c.move[:, 0] += push[0] * hit
    c.move[:, 1] += push[1] * hit
    c.move[:, 2] += -0.05 * deep * np.abs(hit)
    c.pitch += pitch * hit
    c.roll += roll * hit
    c.yaw += 0.4 * yaw * hit
    c.bend += np.stack([0.7 * pitch * late, roll * late, yaw * late], -1)
    c.neck += np.stack([-0.9 * pitch * last, -0.8 * roll * last, 1.5 * yaw * late], -1)
    c.curl += 16 * deep * np.abs(late)
    c.nod[:, 0] += -8 * deep * last
    c.jaw += -(s.shut * 0.9) * keys(f, (0, 0), (3, 1), (8, 0.8), (frames - 3, 0))
    k = keys(f, (0, 0), (4, 1), (frames, 0)) * 0.42 * deep
    open_wings(c, k, fold=0.35, flap=16, sweep=4)
    c.wag(up=-2.2 * deep * last, side=2.0 * np.sign(push[0]) * last if push[0] else 0.0)
    return c


def flinches(s, which):
    how = {'flinch_front': ((0, 0.13), 12, 0, 0), 'flinch_back': ((0, -0.13), -11, 0, 5), 'flinch_left': ((-0.12, 0.02), 2, -9, -13),
           'flinch_right': ((0.12, 0.02), 2, 9, 13)}[which]
    return flinch(s, which, *how)


def hit_reaction(s):
    """A heavy blow from the front: thrown on its back foot, wings out, a step to stand again."""
    c = flinch(s, 'hit_reaction', (0.03, 0.19), 17, 4, 9, frames=30, deep=1.5)
    step(c, 'r', 3, 10, (-0.02, 0.24), 0.10)
    step(c, 'r', 19, 28, (0.0, 0.0), 0.07)
    return c


def air_hit(s, name, side):
    """Struck in the hover: a wing gives way, the body drops and rolls, two hard beats bring it back."""
    c = in_hover(s, name)
    f = c.f
    hit = shake_off(c, 1, 1.2, 3.2) * keys(f, (0, 1), (34, 1), (44, 0))
    c.roll += -side * 30 * hit
    c.yaw += -side * 12 * hit
    c.move[:, 0] += -side * 0.20 * hit
    c.move[:, 2] += flow(f, (0, 0), (9, -0.30), (24, 0.04), (44, 0))
    c.pitch += 12 * hit
    c.neck[:, 2] += side * 20 * hit
    c.curl += 14 * np.abs(hit)
    inner = 'l' if side > 0 else 'r'
    c.wing[inner]['fold'] += 0.45 * keys(f, (0, 0), (5, 1), (18, 0))
    c.jaw += -(s.shut + 3) * keys(f, (1, 0), (5, 1), (14, 0.8), (24, 0))
    for q in 'lr':
        c.hang[q] += keys(f, (0, 0), (6, 1), (28, 0))[:, None] * [18, -26, 14, 10]
    return c


# ---------------------------------------------------------------- jump, water, sleep

def falling(s, name='jump_loop'):
    """Dropping on open wings, tips trembling, legs ready for the ground."""
    c = Clip(s, name, 24, True, 0.0, 'glide')
    c.pitch -= 4
    c.level += 0.7
    c.tail_level += 0.5
    c.curl += 6
    c.jaw += 0.5 * s.shut
    t = c.t
    c.wings(fold=0.16, flap=36 + 2.0 * wave(t, 2), sweep=-4, lag=-9 + 2.5 * wave(t, 3, 0.2), billow=0.06 + 0.01 * wave(t, 4), twist=4 + 2 * wave(t, 2, 0.3))
    for q, late in (('l', 0.0), ('r', 0.5)):
        c.air[q][:] = 1
        c.planted[q][:] = False
        c.hang[q][:] = [6, -16, 12, 4]
        c.hang[q] += 4 * wave(t, 1, late)[:, None] * [1, -1, 1, 0.5]
        c.grip[q][:] = -8
        c.splay[q][:] = 4
    c.wag(up=1.6)
    for k in range(TAIL):
        c.tail[:, k, 0] += 1.3 * wave(t, 2, -0.09 * k)
    return c


def jump_start(s):
    c = Clip(s, 'jump_start', 20)
    f, up = c.f, 9.0
    air = start_of(falling, s)
    mix(c, idle_start(s), air, keys(f, (up - 3, 0), (up + 9, 1)))
    sinks = np.where(f < 5, 5 * (f / 5) ** 1.6, f)                   # the weight goes down fast, but not from one frame to the next
    c.move[:, 2] += flow(sinks, (0, 0), (5, -0.20), (6, -0.20), (up + 0.5, 0.10), (20, 0))
    c.pitch += flow(sinks, (0, 0), (5, -10), (up, 10), (20, 0))
    c.curl += flow(sinks, (0, 0), (5, 14), (up, -8), (20, 0))
    c.add_wings(flap=flow(f, (0, 0), (6, 26), (up + 3, -30), (18, 0), (20, 0)), lag=flow(f, (0, 0), (up, -12), (up + 6, 8), (20, 0)))
    for q in 'lr':
        c.wing[q]['fold'] = np.minimum(c.wing[q]['fold'], 1 - (1 - air['wing'][q]['fold']) * keys(f, (1, 0), (8, 1))) * keys(f, (0, 1), (1, 1))
        c.wing[q]['fold'][0] = idle_start(s)['wing'][q]['fold']
        c.air[q] = keys(f, (up + 0.5, 0), (up + 7, 1))
        c.foot[q][:, 0] = keys(f, (6, 0), (up, -50))
        c.ball[q][:, 2] += 0.3 * keys(f, (up + 0.5, 0), (up + 6, 1))
        c.planted[q] = f <= up
    c.wag(up=flow(f, (0, 0), (6, 1.4), (up + 2, -2.4), (20, 0)))
    c.travel[:, 2] = np.where(f > up, 0.75 * (1 - np.clip(1 - (f - up) / (c.frames - up), 0, 1) ** 2), 0)
    going_on(c, falling, 'end', 8)
    over_ground(c)
    c.mark('leave_ground', up)
    c.joins = {'start': ('idle', 0), 'end': ('jump_loop', 0)}
    return c


def jump_land(s):
    c = Clip(s, 'jump_land', 34)
    f, touch = c.f, 4.0
    air = start_of(falling, s)
    mix(c, air, idle_start(s), keys(f, (0, 0), (24, 1)))
    c.move[:, 2] += flow(f, (0, 0), (touch, 0.02), (touch + 6, -0.27), (touch + 18, 0.012), (34, 0))
    c.pitch += flow(f, (0, 0), (touch + 6, -12), (touch + 18, 2), (34, 0))
    c.curl += flow(f, (0, 0), (touch + 6, 14), (touch + 16, -3), (34, 0))
    c.neck[:, 0] += flow(f, (0, 0), (touch + 7, -9), (touch + 18, 2), (34, 0))
    shut = keys(f, (touch + 4, 0), (30, 1))
    for q in 'lr':
        w, a, b = c.wing[q], air['wing'][q], idle_start(s)['wing'][q]
        for k in WING:
            w[k] = a[k] * (1 - shut) + b[k] * shut
        w['flap'] += flow(f, (0, 0), (touch + 5, -30), (touch + 14, 10), (30, 0), (34, 0))
        w['lag'] += flow(f, (0, 0), (touch + 2, -9), (touch + 9, 8), (24, 0), (34, 0))
        c.air[q] = keys(f, (0, 1), (touch + (0 if q == 'l' else 1), 0))
        c.ball[q][:, 2] += 0.05 * keys(f, (0, 1), (touch, 0))
        c.planted[q] = f >= touch + (0 if q == 'l' else 1)
        c.mark(f'footstep_{q}', touch + (0 if q == 'l' else 1))
    c.travel[:, 2] = 0.55 * np.clip(1 - f / touch, 0, 1)
    c.wag(up=flow(f, (0, 0), (touch + 4, 2.4), (touch + 14, -0.8), (34, 0)))
    over_ground(c)
    c.joins = {'start': ('jump_loop', 0), 'end': ('idle', 0)}
    return c


def swim(s, name, frames, speed=0.0, rate=0.0):
    """Afloat: the trunk lies in the water, the neck stands out of it, half open wings row on the surface, the feet paddle."""
    c = Clip(s, name, frames, True, speed, 'swim', rate)
    t, side, go = c.t, np.sign(rate), speed > 0
    c.water_line = 1.0
    c.pitch -= 36
    c.level += 0.9
    c.tail_level += 0.75
    c.jaw += 0.9 * s.shut
    c.neck[:, 0] += 9 if go else 16
    c.curl += -2 if go else 12
    c.move[:, 2] += 0.03 * wave(t, 1, 0.1)
    c.pitch += 2.0 * wave(t, 1, 0.3)
    c.roll += 2.0 * wave(t, 1, 0.55)
    c.neck[:, 0] += 2.0 * wave(t, 1, 0.75)
    a = 2 * np.pi * t
    row = 24 if go else 9
    c.wings(fold=0.42 + (0.16 if go else 0.05) * np.clip(-np.sin(a), 0, 1), flap=5 + (9 if go else 4) * np.cos(a + 0.9), sweep=4 - row * np.cos(a),
            twist=(10 if go else 5) * np.sin(a), lag=(8 if go else 4) * np.sin(a + 0.3), billow=0.015 * np.sin(a))
    for q, late in (('l', 0.0), ('r', 0.5)):
        c.air[q][:] = 1
        c.planted[q][:] = False
        k = 1.0 if go else 0.55
        kick = wave(t, 2 if go else 1, late)
        c.hang[q][:] = [18, -34, 22, -14]
        c.hang[q] += k * np.stack([28 * kick, 16 * wave(t, 2 if go else 1, late - 0.12), 14 * wave(t, 2 if go else 1, late - 0.2),
                                   30 * wave(t, 2 if go else 1, late - 0.28)], -1)
        c.grip[q] = -10 + 18 * np.clip(wave(t, 2 if go else 1, late + 0.25), 0, 1)
    c.swish(4.6 if go else 2.6, 1, lag=0.10)
    if side:
        c.roll += side * 8
        c.bend[:, 2] += side * 12
        c.neck[:, 2] += side * 24
        c.wag(side=side * 3.2)
        c.wing['l' if side > 0 else 'r']['fold'] += 0.12
    return c


def roost(s):
    """Asleep: sunk on folded legs, the trunk along the ground, the neck laid round to its left, the tail round the other way."""
    c = Clip(s, 'roost', 2, True)
    mix(c, idle_start(s), idle_start(s), 0.0)
    c.tail_ends = None
    c.move[:, 2] -= 0.40
    c.move[:, 1] += 0.05
    c.pitch -= 27
    c.bend[:, 0] -= 6
    c.bend[:, 2] += 16
    c.level *= 0
    c.level += 0.75
    c.neck[:, 2] += 118
    c.neck[:, 0] -= 31
    c.neck[:, 1] += 10
    c.curl += 14
    c.nod[:, 2] += 30
    c.nod[:, 0] -= 6
    c.jaw[:] = s.shut
    c.tail_level[:] = 0.95
    c.wag(up=-9.0, last=4)                                          # down to the ground and along it
    c.wag(up=6.5, first=5, last=9)
    c.wag(side=np.full(c.n, -11.0))
    c.wings(fold=1.0, hug=27.0, flap=5)
    for q in 'lr':
        c.ball[q][:, 1] += -0.05
    return c


def sleep_loop(s):
    c = Clip(s, 'sleep_loop', 120, True)
    pose = start_of(roost, s)
    mix(c, pose, pose, 0.0)
    c.tail_ends = None
    slow = 0.5 - 0.5 * np.cos(2 * np.pi * c.t ** 0.85)                # in quicker than out
    c.move[:, 2] += 0.016 * slow
    c.bend[:, 0] += 2.6 * slow
    c.add_wings(hug=-3.0 * slow, flap=1.0 * slow)
    c.neck[:, 0] += -1.0 * slow
    c.jaw += -1.5 * keys(c.t, (0.45, 0), (0.6, 1), (0.8, 0))
    c.tail[:, 6:, 1] += -2.5 * keys(c.t, (0.62, 0), (0.66, 1), (0.74, 0))[:, None]
    return c


def sleep_enter(s):
    """Treads its place, sinks in two halts, folds the wings close, lays the neck round, and breathes out."""
    c = Clip(s, 'sleep_enter', 118)
    f = c.f
    a, b = idle_start(s), start_of(sleep_loop, s)
    mix(c, a, b, 0.0)
    down = flow(f, (14, 0), (34, 0.42), (42, 0.46), (66, 1.04), (74, 1), (118, 1))
    neck = keys(f, (52, 0), (98, 1))
    tail = keys(f, (30, 0), (92, 1))
    for k in ('move', 'pitch', 'bend'):
        x, y = a[k], b[k]
        setattr(c, k, x + np.multiply.outer(down, y - x))
    for k in ('neck', 'nod', 'curl', 'level', 'jaw'):
        setattr(c, k, a[k] + np.multiply.outer(neck, b[k] - a[k]))
    c.tail = a['tail'] + np.multiply.outer(tail, b['tail'] - a['tail'])
    c.tail_level = a['tail_level'] + tail * (b['tail_level'] - a['tail_level'])
    for q in 'lr':
        c.wing[q] = {k: a['wing'][q][k] + keys(f, (30, 0), (80, 1)) * (b['wing'][q][k] - a['wing'][q][k]) for k in WING}
    rustle = keys(f, (20, 0), (30, 1), (52, 1), (66, 0))
    c.add_wings(hug=-7 * rustle, fold=-0.08 * rustle)
    for q, at in (('l', 3), ('r', 16)):
        step(c, q, at, at + 11, b['ball'][q], 0.12, heel=-20.0)
    c.neck[:, 2] += flow(f, (0, 0), (14, 16), (32, -20), (52, 0))
    c.neck[:, 0] += flow(f, (0, 0), (18, -16), (40, -12), (60, 0))
    c.move[:, 0] += 0.03 * flow(f, (0, 0), (8, -1), (21, 1), (32, 0))
    yawn = keys(f, (62, 0), (74, 1), (80, 1), (92, 0))
    c.jaw += -(s.shut * 0.9) * yawn
    c.nod[:, 0] += 13 * yawn
    c.neck[:, 0] += 5 * yawn
    c.bend[:, 0] += 3 * keys(f, (92, 0), (100, 1), (114, 0))
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return c


def sleep_exit(s):
    """The head comes up first and looks, then the legs push the body up and a shiver runs off it."""
    c = Clip(s, 'sleep_exit', 92)
    f = c.f
    a, b = start_of(sleep_loop, s), idle_start(s)
    mix(c, a, b, 0.0)
    neck = flow(f, (4, 0), (26, 0.8), (40, 0.86), (58, 1), (92, 1))
    up = flow(f, (30, 0), (36, -0.05), (58, 1.06), (66, 1), (92, 1))
    for k in ('move', 'pitch', 'bend'):
        setattr(c, k, a[k] + np.multiply.outer(up, b[k] - a[k]))
    for k in ('neck', 'nod', 'curl', 'level', 'jaw'):
        setattr(c, k, a[k] + np.multiply.outer(neck, b[k] - a[k]))
    tail = keys(f, (22, 0), (66, 1))
    c.tail = a['tail'] + np.multiply.outer(tail, b['tail'] - a['tail'])
    c.tail_level = a['tail_level'] + tail * (b['tail_level'] - a['tail_level'])
    for q in 'lr':
        c.wing[q] = {k: a['wing'][q][k] + keys(f, (34, 0), (62, 1)) * (b['wing'][q][k] - a['wing'][q][k]) for k in WING}
    open_wings(c, 0.35 * keys(f, (34, 0), (48, 1), (64, 0)), fold=0.4, flap=24)
    for q, at in (('l', 58), ('r', 69)):
        c.ball[q] = np.tile(a['ball'][q], (c.n, 1))
        step(c, q, at, at + 10, (0.0, 0.0), 0.11, heel=-18.0)
    c.nod[:, 1] += 12 * keys(f, (20, 0), (28, 1), (38, 0))
    turn = keys(f, (66, 0), (70, 1), (76, 1), (86, 0))
    c.neck[:, 1] += 9 * turn * np.sin(2 * np.pi * 5 * f / FPS)
    c.bend[:, 1] += 6 * turn * np.sin(2 * np.pi * 5 * f / FPS - 1)
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return c


# ---------------------------------------------------------------- the set

def parts():
    """(author, arguments): one entry per clip."""
    try:
        from . import winged_biped_falls as falls
    except ImportError:
        import winged_biped_falls as falls
    return [(idle,), (walk,), (walk, 'walk_backward', -70.0, 0.0, 36), (walk, 'walk_turn_left', 130.0, 60.0), (walk, 'walk_turn_right', 130.0, -60.0),
            (run,), (run, 'run_turn_left', 440.0, 75.0), (run, 'run_turn_right', 440.0, -75.0),
            (turn_in_place, 'turn_left', 70.0), (turn_in_place, 'turn_right', -70.0),
            (takeoff,), (land,), (hover,), (fly,), (fly, 'fly_turn_left', 900.0, 45.0), (fly, 'fly_turn_right', 900.0, -45.0), (fly_fast,), (fly_up,),
            (idle_look,), (idle_preen,), (idle_shake,), (idle_roar,), (stretch,),
            (attack_bite,), (attack_claw,), (attack_wing,), (attack_tail,), (attack_sweep,), (attack_breath,), (attack_air_talon,), (attack_air_breath,),
            *[(flinches, f'flinch_{k}') for k in ('front', 'back', 'left', 'right')], (hit_reaction,), (air_hit, 'air_hit_left', 1), (air_hit, 'air_hit_right', -1),
            (jump_start,), (falling, 'jump_loop'), (jump_land,), (swim, 'swim_idle', 60), (swim, 'swim_forward', 36, 160.0),
            (swim, 'swim_turn_left', 36, 160.0, 50.0), (swim, 'swim_turn_right', 36, 160.0, -50.0), (sleep_enter,), (sleep_loop,), (sleep_exit,),
            (glide,), (glide, 'glide_turn_left', 1000.0, 35.0), (glide, 'glide_turn_right', 1000.0, -35.0), (dive,), *falls.parts()]


def measure(c, G, H, miss):
    s = c.skeleton
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 3), 'loop': c.loop}
    tips = H + wp.mul(G, s.tails - s.heads)
    every = np.concatenate([H, tips], 1)
    out['closure_m'] = round(float(np.linalg.norm(every[-1] - every[0], axis=1).max()), 5)
    steps = np.linalg.norm(np.diff(every, axis=0), axis=2)
    out['largest_step_m'] = round(float(steps.max()), 3)
    jerk = np.linalg.norm(np.diff(every, 2, axis=0), axis=2)
    k = np.unravel_index(jerk.argmax(), jerk.shape)
    out['sharpest'] = [round(float(jerk.max()), 3), int(k[0]) + 1, s.order[k[1] % len(s.order)]]
    out['foot_miss_mm'] = round(max(float((m * c.planted[q]).max()) for q, m in miss.items()) * 1000, 1)
    v, w = c.speed / 100, np.radians(c.turn_rate)
    slip = 0.0
    for q in 'lr':
        i = s.at['foot_' + q]
        ball = tips[:, i] + c.travel
        on = c.planted[q][1:] & c.planted[q][:-1]
        centre = np.array([v / w, 0, 0]) if w else None
        ground = ball[:-1] + [0, v / FPS, 0] if centre is None else centre + wp.mul(Z(np.degrees(-w / FPS)), ball[:-1] - centre)
        if on.any() and c.gait not in ('fly', 'glide', 'hover', 'swim'):
            slip = max(slip, float(np.linalg.norm((ball[1:] - ground)[on, :2], axis=1).max()))
    out['slip_mm_per_frame'] = round(slip * 1000, 2)
    if s.mesh is not None:
        low = []
        for f in np.unique(np.linspace(0, c.frames, 13).astype(int)):
            low.append(float((s.skin(G, H, f)[:, 2]).min() + c.travel[f, 2]))
        out['lowest_cm'] = round(100 * min(low), 1)
    return out


def judge(c, m):
    bad = []
    if c.loop and m['closure_m'] > 0.002:
        bad.append(f"the loop does not close: {m['closure_m']} m")
    if m['foot_miss_mm'] > 3:
        bad.append(f"a foot misses its place by {m['foot_miss_mm']} mm")
    if m['slip_mm_per_frame'] > 2:
        bad.append(f"a planted foot slips {m['slip_mm_per_frame']} mm a frame")
    if c.gait not in ('fly', 'glide', 'hover', 'swim') and m.get('lowest_cm', 0) < -3:
        bad.append(f"the mesh is {-m['lowest_cm']} cm in the ground")
    if c.gait in ('walk', 'run', 'turn') and m['sharpest'][0] > 0.20:
        bad.append(f"{m['sharpest'][2]} jerks {m['sharpest'][0]} m within a frame at frame {m['sharpest'][1]}")
    for end, gap in m.get('joins_m', {}).items():
        if gap > 0.004:
            bad.append(f'the {end} misses {c.joins[end][0]} by {gap} m')
    return bad


def quaternions(R):
    """(..., 4) w x y z of rotation matrices."""
    w = wp.log_map(R)
    a = np.linalg.norm(w, axis=-1, keepdims=True)
    return np.concatenate([np.cos(a / 2), w * np.sinc(a / (2 * np.pi)) / 2], -1)


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    c = part[0](_skeleton, *part[1:])
    G, H, miss = evaluate(c)
    m = measure(c, G, H, miss)
    D, shift = _skeleton.keys(G, H)
    c.skeleton = None
    return c, H, quaternions(D), shift, m


def author(s, workers=None, only=None):
    """Builds, evaluates, measures and judges the set, the clips side by side. Returns (records, arrays for the Blender side)."""
    records, arrays = [], {}
    name = lambda p: p[1] if len(p) > 1 and isinstance(p[1], str) else p[0].__name__
    todo = [p for p in parts() if not only or any(name(p).startswith(o) for o in only)]
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    heads = {c.name: H for c, H, *_ in made}
    if len(heads) != len(made):
        raise ValueError('duplicate clip names')
    for c, H, turn, shift, m in made:
        c.skeleton = s
        gaps = {end: round(float(np.linalg.norm(H[0 if end == 'start' else -1] - heads[other][f], axis=1).max()), 4)
                for end, (other, f) in c.joins.items() if other in heads}
        if gaps:
            m['joins_m'] = gaps
        travel = np.round(100 * c.travel, 2)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': c.speed, 'gait': c.gait,
                        'turn_rate_deg_s': c.turn_rate, 'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': (-travel[:, 1]).tolist() if np.any(travel[:, 1]) else None,
                        'rise_cm': travel[:, 2].tolist() if np.any(travel[:, 2]) else None, 'water_line_m': c.water_line,
                        'joins': {k: list(v) for k, v in c.joins.items()} or None, 'blend_s': BLEND_S.get(c.name), 'physics': c.facts.get('physics'),
                        'measured': m, 'failures': judge(c, m)})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__head'] = turn, shift, H
        arrays[f'{c.name}__travel'] = c.travel
    return records, arrays
