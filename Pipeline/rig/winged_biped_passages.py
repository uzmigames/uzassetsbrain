"""The passages between the loops of a winged biped, on the ground and in the air. System python: numpy + scipy; the clips are those of winged_biped_clips.py.

ground  walk_start, run_start, walk_stop[_2..], run_stop[_2..], walk_to_run[_2..], run_to_walk[_2..]
air     fly_start[_2..] (out of the hover), fly_stop[_2..] (into it: the body rears, the wings brake), glide_start[_2..]
        (the last beat opens into the held wing), glide_stop (the first strokes out of the glide)

How one is made (the ground part follows chain_quadruped_passages.py): the actor gains or loses its speed at a constant
rate from the first frame; one beat runs through the whole clip, from the place of the one loop to the place of the
other; both loops play on that beat while the body passes from one to the other. A foot stands on its place in the world
from its landing to its next lift, longer the slower the body is. On top of it the body does what its mass asks for:
it gathers, throws itself forward, rears against its speed, opens the wings to brake, comes through and settles.
Where a passage meets a loop it has the loop's pose and speed in every bone: it is solved together with the frames of
the loop around it, and what is left is taken out over a few frames (seam)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from scipy.interpolate import CubicSpline

try:
    from . import chain_quadruped_passages as ps
    from . import motion_continuity as mc
    from . import winged_biped_clips as wc
    from . import winged_biped_pose as wp
    from .clip_pool import clip_pool
except ImportError:
    import chain_quadruped_passages as ps
    import motion_continuity as mc
    import winged_biped_clips as wc
    import winged_biped_pose as wp
    from clip_pool import clip_pool

FPS, flow, keys, quintic = wc.FPS, wc.flow, wc.keys, ps.quintic
PAD = 24                                                 # frames of the loops around a passage that are solved with it
WALK_PUSH, RUN_PUSH = 1.86, 4.44                         # m/s2 the actor gains and loses on the ground
FLY_PUSH, GLIDE_PUSH = 7.5, 1.5                          # and in the air
DUTY = (0.0, 1.3, 4.4), (0.70, 0.62, 0.40)               # share of a step a foot stands, by speed: m/s, share
TRIES, SMOOTH = 14, 0.16                                 # step plans built until one has no joint that jerks more than this, m
STRAIGHT = 84.0, 82.0                                    # degrees from rest at which knee and hock are straight, and would invert
ENTRIES = 4                                              # places of a beat a passage can take over from


# ---------------------------------------------------------------- the loops

def controls(c):
    """{key: samples} of everything a clip is made of."""
    out = {(k,): getattr(c, k) for k in wc.PLAIN}
    out.update({(k, q): getattr(c, k)[q] for k in wc.SIDED for q in 'lr'})
    out.update({('wing', q, k): v for q in 'lr' for k, v in c.wing[q].items()})
    return out


def put(c, key, value):
    if len(key) == 1:
        setattr(c, key[0], value)
    elif key[0] == 'wing':
        c.wing[key[1]][key[2]] = value
    else:
        getattr(c, key[0])[key[1]] = value


class Loop:
    """A loop as a passage reads it: its controls as curves of its clock (0..1), its solved pose. beats: steps cycles or
    wing beats in it, 0 when it has none and simply goes on (standing, gliding)."""

    def __init__(self, clip, beats):
        self.clip, self.name, self.frames, self.beats = clip, clip.name, clip.frames, beats
        self.stands, self.speed, self.seconds = not beats, clip.speed / 100, clip.frames / FPS / max(beats, 1)
        self.order = {'l': 0.0, 'r': 0.5} if clip.gait in ('walk', 'run') else None
        self.duty = float(np.interp(self.speed, *DUTY))
        at = np.arange(clip.n) / clip.frames
        self.curve = {k: CubicSpline(at, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic') for k, v in controls(clip).items()}
        s = clip.skeleton
        G, H, _ = wc.evaluate(clip)
        self.turn, self.shift = s.keys(G, H)
        ids = [s.at[n] for n in s.tails_] + [s.at['barb']]
        self.tail = np.concatenate([H[:, ids], (H[:, ids[-1]] + wp.mul(G[:, ids[-1]], s.tails[ids[-1]] - s.heads[ids[-1]]))[:, None]], 1)

    def hanging(self, frame):
        """(points, speed) of the tail at a frame."""
        k = int(frame) % self.frames
        return self.tail[k], (self.tail[k + 1] - self.tail[k]) * FPS

    def foot(self, key, q, own):
        """A foot control at the foot's own phase: 0 it lands, duty it lifts."""
        return self.curve[(key, q)]((np.asarray(own) + self.order[q]) % 1.0)

    def swung(self, q, u):
        """How far along its way over the ground the foot is at the share u of its swing: 0 to 1."""
        way = lambda x: self.foot('ball', q, self.duty + (1 - self.duty) * np.clip(x, 0, 1 - 1e-9))[..., 1] - self.speed * self.seconds * (1 - self.duty) * np.asarray(x)
        a, b = way(0.0), way(1.0)
        return (way(u) - a) / (b - a)


MADE = {'idle': (wc.idle, 0), 'walk': (wc.walk, 1), 'run': (wc.run, 1), 'hover': (wc.hover, 2), 'fly': (wc.fly, 1), 'glide': (wc.glide, 0)}
_loops = {}


def loop(s, name):
    if (id(s), name) not in _loops:
        make, beats = MADE[name]
        _loops[id(s), name] = Loop(make(s), beats)
    return _loops[id(s), name]


# ---------------------------------------------------------------- from two loops to a clip

def crossed(s, name, a, b, entry, n, fine, phase, over):
    """The clip with PAD frames of the loops on both sides, every control on its way from a to b. over(key, f): share of
    b. Returns (clip, its frames as numbers, the beat at each)."""
    c = wc.Clip(s, name, n + 2 * PAD)
    f = c.f - PAD
    beat = np.interp(f, fine, phase)
    first, last = np.interp([0, n], fine, phase)
    clock = [entry / a.frames + f / a.frames if a.stands else entry / a.frames + (beat - first) / a.beats,
             (f - n) / b.frames if b.stands else (beat - last) / b.beats]
    for key in a.curve:
        w = np.where(f >= n, 1.0, np.where(f <= 0, 0.0, over(key, f)))
        va, vb = (g.curve[key](t % 1.0) for g, t in zip((a, b), clock))
        w = w.reshape(-1, *[1] * (va.ndim - 1))
        put(c, key, va * (1 - w) + vb * w)
    c.pad, c.span = f, n
    return c, f, beat


def assembled(s, D, S):
    """(G, H) of turns and shifts in the rest frame carried by the parent."""
    G, H = np.empty_like(D), np.empty_like(S)
    for i, p in enumerate(s.parent):
        G[:, i] = D[:, i] if p < 0 else G[:, p] @ D[:, i]
        H[:, i] = s.heads[i] + S[:, i] if p < 0 else H[:, p] + wp.mul(G[:, p], s.heads[i] - s.heads[p] + S[:, i])
    return G, H


def seam(D, S, g, frame, last):
    """Gives the first (or last) two samples the pose of loop g around that frame, bone by bone, and takes the
    difference out over the samples next to them."""
    n = len(D) - 1
    reach = min(12, n // 3)
    k = np.arange(n + 1)[::-1] if last else np.arange(n + 1)
    i0, i1, j0, j1 = (n, n - 1, frame, frame - 1) if last else (0, 1, frame, frame + 1)
    u = np.clip(k / reach, 0, 1)[:, None, None]
    back = lambda R: np.swapaxes(R, -1, -2)
    for kind in ('turn', 'shift'):
        theirs = getattr(g, kind)
        if kind == 'turn':
            e0, e1 = (wp.log_map(back(D[i]) @ theirs[j % g.frames]) for i, j in ((i0, j0), (i1, j1)))
        else:
            e0, e1 = theirs[j0 % g.frames] - S[i0], theirs[j1 % g.frames] - S[i1]
        more = reach * (e1 / (1 - 1 / reach) ** 2 - e0)
        left = (1 - u) ** 2 * (e0 + u * more)
        if kind == 'turn':
            D = D @ wp.exp_map(left)
        else:
            S = S + left
    return D, S


def placed(s, G, H, ball):
    """The feet back on their places after a seam: the smallest turns of thigh, shin and hock that bring each one there."""
    G, H = G.copy(), H.copy()
    for q in 'lr':
        ids = [s.at[b + '_' + q] for b in wp.LEG]
        foot = s.at['foot_' + q]
        goal = s.ball[q] + ball[q] - wp.mul(G[:, foot], s.tails[foot] - s.heads[foot])
        for _ in range(4):
            r = H[:, foot][:, None] - H[:, ids]
            A = ((r ** 2).sum(-1)[..., None, None] * np.eye(3) - r[..., None] * r[..., None, :]).sum(1)
            turn = wp.exp_map(np.cross(r, np.linalg.solve(A, (goal - H[:, foot])[..., None])[..., 0][:, None]))
            lap = np.eye(3)
            for k, i in enumerate(ids):
                old, lap = G[:, i], turn[:, k] @ lap
                G[:, i] = lap @ old
                below = ids[k + 1] if k + 1 < len(ids) else foot
                H[:, below] = H[:, i] + wp.mul(G[:, i], s.heads[below] - s.heads[i])
    return s.keys(G, H)


def solved(c, a, b, entry, push, way):
    """The passage without the frames around it: c.posed holds its bones, (G, H, metres a foot misses its place)."""
    s, n = c.skeleton, c.span
    c.tail_ends = a.hanging(entry - PAD), b.hanging(PAD)
    G, H, miss = wc.evaluate(c)
    mine = slice(PAD, PAD + n + 1)
    D, S = s.keys(G[mine], H[mine])
    D, S = seam(D, S, a, entry, False)
    D, S = seam(D, S, b, 0, True)
    out = wc.Clip(s, c.name, n)
    for key, v in controls(c).items():
        put(out, key, v[mine])
    out.planted = {q: v[mine] for q, v in c.planted.items()}
    out.markers = [m for m in c.markers if 0 <= m['frame'] <= n]
    if out.planted['l'].any() or out.planted['r'].any():
        out.travel[:, 1] = -way(out.f / FPS)
    if out.planted['l'].any() or out.planted['r'].any():
        turns, shifts = placed(s, *assembled(s, D, S), out.ball)
        legs = [s.at[b + '_' + q] for q in 'lr' for b in (*wp.LEG, 'foot')]
        D[:, legs], S[:, legs] = turns[:, legs], shifts[:, legs]
    G, H = assembled(s, D, S)
    tips = H + wp.mul(G, s.tails - s.heads)
    out.posed = G, H, {q: np.where(out.planted[q], np.linalg.norm(tips[:, s.at['foot_' + q]] - s.ball[q] - out.ball[q], axis=1), 0) for q in 'lr'}
    out.joins = {'start': (a.name, entry), 'end': (b.name, 0)}
    out.facts['passage'] = {'from_cm_s': 100 * a.speed, 'to_cm_s': 100 * b.speed, 'acceleration_cm_s2': round(100 * push, 1),
                            'settled_frame': round(abs(b.speed - a.speed) / push * FPS, 2)}
    if a.beats > 1:
        out.facts['passage']['repeats'] = a.beats              # it leaves each of the beats of its loop as well as the first
    return out


# ---------------------------------------------------------------- the feet

def places(a, b, contacts, way, n, entry):
    """Metres from the rest place, on the ground of frame 0 (toward -Y as it goes), of every contact: under the hip at
    its middle, and where the loop has the foot when the clip begins or ends on it."""
    out = {}
    walkers = [g for g in (a, b) if not g.stands]
    for q, pairs in contacts.items():
        spots = []
        for on, off in pairs:
            if a.stands and on == -np.inf:
                spot = 0.0
            elif b.stands and off == np.inf:
                spot = -way(n / FPS)
            elif not a.stands and on <= 0 < off:
                spot = a.curve['ball', q](entry / a.frames)[1]
            elif not b.stands and on <= n < off:
                spot = b.curve['ball', q](0.0)[1] - way(n / FPS)
            else:
                middle = 0.5 * (on + off)
                g = walkers[-1] if middle > n / 2 else walkers[0]
                spot = g.foot('ball', q, g.duty / 2)[1] - way(middle / FPS)
            spots.append(float(spot))
        out[q] = spots
    return out


def strain(s, contacts, spots, way, drop, n):
    """The largest share of its length a leg needs, at both ends of each contact inside the clip."""
    worst = 0.0
    for q, pairs in contacts.items():
        joints = [s.head[b + '_' + q] for b in (*wp.LEG, 'foot')]
        full = np.linalg.norm(np.diff(joints, axis=0), axis=1).sum() * wp.REACH
        for (on, off), spot in zip(pairs, spots[q]):
            for at, heel in ((on, 10.0), (off, -34.0)):
                if 0 <= at <= n:
                    ankle = s.ball[q] + [0, spot + way(at / FPS), 0] + wp.X(heel) @ (joints[-1] - s.ball[q])
                    worst = max(worst, np.linalg.norm(ankle - joints[0] - [0, 0, drop]) / full)
    return worst


def step_plans(s, a, b, push, lengths, entry, quick, wake):
    """[(cost, length, beat, contacts ...)], the best first and one of each length: no leg at its end, no hurried beat, no
    short swing, then the shortest."""
    way, ramp = ps.ride(a, b, push)
    drop = min(g.curve['move',](0.0)[2] for g in (a, b)) - 0.05
    steady = [1 / g.seconds / FPS for g in (a, b) if not g.stands]
    plans = {}
    for n in lengths:
        if ramp * FPS > n - (12 if b.stands else 2):
            continue
        first = None if a.stands else entry / a.frames
        for more in (0, 1, -1) if not (a.stands or b.stands) else (0,):
            last = None if b.stands else 0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)) + more
            fine, phase, rate = ps.beat(a, b, n, first, last, quick)
            slow, fast = rate.min() / min(steady), rate.max() / max(steady) - max(quick, 0)
            if slow < 0.80 or fast > 1.30:
                continue
            speed = np.gradient(way(fine / FPS), fine / FPS)
            of = lambda g: SimpleNamespace(stands=g.stands, order=g.order, duty=np.interp(speed, *DUTY))
            for quiet in np.arange(0.55, 1.80, 0.05) if b.stands else (None,):
                contacts = ps.footfalls(of(a), of(b), fine, phase, n, None if quiet is None else first + quiet, wake)
                spots = places(a, b, contacts, way, n, entry)
                need = strain(s, contacts, spots, way, drop, n)
                swings = [on - off for p in contacts.values() for (_, off), (on, _) in zip(p, p[1:]) if on > 0 and off < n]
                first_lift = min(off for p in contacts.values() for _, off in p if off > 0)
                calm = n - max(p[-1][0] for p in contacts.values()) if b.stands else 99
                stuck = any(on <= 0 and off >= n for p in contacts.values() for on, off in p)      # it never steps
                if stuck or need > 1.03 or min(swings, default=9) < 5 or calm < 12:
                    continue
                cost = (n + 400 * max(0, need - 0.97) + 60 * max(0, fast - 1.10) + 60 * max(0, 0.92 - slow) + 5 * max(0, 7 - min(swings, default=9))
                        + (4 * abs(first_lift - wake - 1.5) if a.stands else 0))
                if n not in plans or cost < plans[n][0]:
                    plans[n] = cost, n, fine, phase, contacts, spots, way
    if not plans:
        raise ValueError(f'{a.name} to {b.name} from {entry}: no steps let the legs follow {push} m/s2 in {lengths}')
    return sorted(plans.values(), key=lambda p: p[0])


def stepping(c, f, a, b, n, contacts, spots, way, entry, over):
    """The feet: on their places in the world, through the air as the loops swing them, and the loops' own at the ends.
    Returns [(side, lift, landing, share of a full step)] of the swings in the clip."""
    walkers, swings = [g for g in (a, b) if not g.stands], []
    w = over(('move',), f)
    share = {id(a): np.zeros(len(f)) if a.stands else 1 - w if not b.stands else np.ones(len(f)), id(b): np.zeros(len(f)) if b.stands else w if not a.stands else np.ones(len(f))}
    for q, pairs in contacts.items():
        own = {k: np.zeros_like(getattr(c, k)[q]) for k in ('ball', 'foot', 'grip')}
        down = np.zeros(len(f), bool)
        read = lambda k, on, at: sum(share[id(g)].reshape(-1, *[1] * (own[k].ndim - 1)) * g.foot(k, q, at(g)) for g in walkers)
        stays = []
        for (on, off), spot in zip(pairs, spots[q]):
            here = (f >= on - 1e-6) & (f < off - 1e-6)
            down |= here
            stays.append((on, off, True))
            stand = walkers[0].seconds * FPS * walkers[0].duty if on == -np.inf else walkers[-1].seconds * FPS * walkers[-1].duty
            if on <= 0 and a.stands and np.isfinite(off):             # the heel comes up after the clip has begun
                stand = min(stand, 2.2 * off)
            part = (f - on) / max(off - on, 1e-6) if np.isfinite(on) and np.isfinite(off) else np.clip(1 - (off - f) / stand, 0.6, 1) if np.isfinite(off) else np.clip((f - on) / stand, 0, 0.4) if np.isfinite(on) else 0 * f + 0.5
            part = np.clip(part, 0, 1 - 1e-6)
            for k in ('foot', 'grip'):
                own[k][here] = read(k, on, lambda g: g.duty * part)[here]
            own['ball'][here, 1] = spot
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[q], spots[q][1:]):
            stays.append((off, on, False))
            here = (f >= off - 1e-6) & (f < on - 1e-6)
            u = np.clip((f - off) / (on - off), 0, 1 - 1e-6)
            stride = sum(g.speed * g.seconds for g in walkers) / len(walkers)
            amp = float(np.clip(0.35 + 0.8 * abs(r - p) / stride, 0.45, 1.0))
            for k in ('foot', 'grip'):
                full = read(k, off, lambda g: g.duty + (1 - g.duty) * u)
                own[k][here] = (amp * full)[here]
            high = read('ball', off, lambda g: g.duty + (1 - g.duty) * u)[:, 2]
            along = sum(share[id(g)] * g.swung(q, u) for g in walkers)
            if here.any():                                           # a swing wholly outside goes with the loops, below
                own['ball'][here, 1], own['ball'][here, 2] = (p + along * (r - p))[here], (amp * high)[here]
            if 0 < off and on <= n:
                swings.append((q, off, on, amp))
            if 0 < on <= n:
                c.markers.append({'name': f'footstep_{q}', 'frame': int(np.ceil(on - 1e-6))})
        own['ball'][:, 1] += way(f / FPS)
        for g, start, still in ((a, entry / a.frames, True), (b, -n / b.frames, False)):
            for k in own:                                            # what a foot does at the ends, the loop does
                theirs = g.curve[k, q]((start + f / g.frames) % 1.0)
                for on, off, ground in stays:
                    if not (on <= 0 < off if still else on <= n < off):
                        continue
                    here = (f >= max(on, 0) - 1e-6) & (f < min(off, n) - 1e-6)
                    e = 1 - quintic((f - 1) / max(off - 1, 1)) if still and np.isfinite(off) else 0 * f if still else quintic((f - max(on, 0)) / max(n - 1 - max(on, 0), 1))
                    if g.stands and ground or k == 'ball' and ground:
                        continue
                    e = e.reshape(-1, *[1] * (own[k].ndim - 1))
                    own[k][here] += ((theirs - own[k]) * e)[here]
                out = f <= 0 if still else f >= n
                own[k][out] = theirs[out]
        for g, out in ((a, f < 0), (b, f > n)):
            if not g.stands:
                down[out] = ((entry + f if g is a else f - n)[out] / g.frames - g.order[q]) % 1.0 < g.duty - 1e-6
            else:
                down[out] = True
        c.ball[q], c.foot[q], c.grip[q], c.planted[q] = own['ball'], own['foot'], own['grip'], down
    return swings


def lower(c, wide=4.0, rounds=6):
    """Bring the body down where a standing foot is out of the reach of its leg, in one slow bend around the place."""
    f, inside = c.pad, quintic(np.minimum(c.pad, c.span - c.pad) / 5)
    for _ in range(rounds):
        miss = wc.evaluate(c)[2]
        lack = np.max([miss[q] * c.planted[q] for q in 'lr'], axis=0) * (inside > 0)
        if lack.max() < 5e-4:
            break
        near = np.exp(-0.5 * ((f[:, None] - f[None]) / wide) ** 2)
        c.move[:, 2] -= 1.5 * ps.smooth((near * lack[None]).max(1), 2) * inside
    return c


# ---------------------------------------------------------------- on the ground

def passage(s, name, a, b, push, lengths, entry=0, quick=0.0, wake=3.0):
    a, b = loop(s, a), loop(s, b)
    best = None
    for cost, *plan in step_plans(s, a, b, push, lengths, entry, quick, wake)[:TRIES]:
        c = stepped(s, name, a, b, push, entry, *plan)
        H = c.posed[1]
        jerk = np.linalg.norm(np.diff(H, 2, axis=0), axis=2).max()   # a leg that flips over, above all
        if best is None or cost + 250 * jerk < best[0]:
            best = cost + 250 * jerk, c
        if jerk < SMOOTH:
            break
    return best[1]


def stepped(s, name, a, b, push, entry, n, fine, phase, contacts, spots, way):
    over = lambda key, f: quintic((f - 1) / (n - 4))
    c, f, _ = crossed(s, name, a, b, entry, n, fine, phase, over)
    swings = stepping(c, f, a, b, n, contacts, spots, way, entry, over)
    weight(c, f, a, b, swings, n, push, abs(b.speed - a.speed) / push * FPS)
    keep = {q: v.copy() for q, v in c.ball.items()}
    wc.under_hip(lower(c))                                           # a foot that swings stays under its hip
    for q in 'lr':
        c.ball[q] = keep[q] + (c.ball[q] - keep[q]) * quintic(np.minimum(f, n - f) / 5)[:, None]
    return solved(c, a, b, entry, push, way)


def bends(f, n, *points):
    """ps.bends with nothing left at both ends of the clip."""
    return ps.bends(np.clip(f, 0, n), (0, 0), *points, (n, 0)) * quintic(np.minimum(f, n - f) / 5)


def weight(c, f, a, b, swings, n, push, settled):
    """What the body does with its mass, on top of the two movements; nothing of it is left at the ends."""
    hard = push / RUN_PUSH
    F = lambda *p: bends(f, n, *p)
    inside = quintic(np.minimum(f, n - f) / 6)
    slow = float(np.clip(1.2 - max(a.speed, b.speed) / 4, 0.25, 1))
    side = np.zeros(len(f))                                          # over the foot that stands, off the one about to lift
    for q, off, on, amp in swings:
        side += (-1 if q == 'l' else 1) * np.sin(np.pi * np.clip((f - off + 7) / (on - off + 11), 0, 1)) ** 2
    side = np.clip(ps.smooth(side, 2), -1.1, 1.1) * inside * slow
    c.move[:, 0] += 0.050 * side
    c.roll += 2.0 * side
    c.bend[:, 1] -= 2.6 * side
    if a.stands:                                                     # gathered over both legs, then thrown forward
        first = min(off for _, off, _, _ in swings)
        load = F((0.9 * first, 1), (first + 0.40 * settled, 0.10), (first + 0.70 * settled, 0))
        drive = F((0.6 * first, 0), (first + 0.38 * settled, 1), (settled, 0.6), (0.5 * (settled + n), 0.12))
        c.move += np.stack([0 * f, 0.035 * load - 0.05 * drive, -(0.05 + 0.07 * hard) * load - 0.01 * drive], -1)
        c.pitch += -(3 + 5 * hard) * load - (4 + 8 * hard) * drive
        c.curl += (6 + 10 * hard) * load - (3 + 8 * hard) * drive
        c.neck[:, 0] += -(2 + 4 * hard) * load + 3 * drive
        c.wag(up=0.9 * load - 1.0 * drive)
        c.add_wings(hug=-4 * load, fold=-(0.03 + 0.20 * hard ** 2) * np.maximum(F((first, 0.8), (first + 8, 1), (first + 20, 0.1)), 0),
                    flap=hard ** 2 * F((first, 26), (first + 9, -12), (first + 19, 3)), lag=hard ** 2 * F((first - 1, -6), (first + 5, 9), (first + 15, -2)))
    elif b.stands:                                                   # it leans back against its speed, comes through, and rests
        brake = F((0.40 * settled, 1), (0.90 * settled, 0.85), (settled + 8, -0.34), (settled + 17, 0.08))
        after = np.interp(f - 3, f, brake)                           # neck and tail follow the trunk
        c.pitch += (4 + 10 * hard) * brake
        c.move += np.stack([0 * f, 0.05 * brake, -0.02 * np.maximum(brake, 0)], -1)
        c.curl += (4 + 9 * hard) * after * inside
        c.neck[:, 0] += -(2 + 4 * hard) * after * inside
        c.wag(up=(2.2 * hard ** 2 - 0.6) * after * inside)            # the tail goes up against the braking body
        open_ = np.maximum(F((0.36 * settled, 1), (0.80 * settled, 0.85), (settled + 10, 0.0)), 0) * hard ** 2
        c.add_wings(fold=-0.38 * open_, flap=26 * open_ + 9 * hard ** 2 * F((0.2 * settled, -0.4), (0.45 * settled, 1), (0.75 * settled, -0.8), (settled + 4, 0)),
                    sweep=-10 * open_, twist=9 * open_, hug=-8 * open_, billow=0.03 * open_)
        c.jaw -= 6 * open_
    else:
        lean = F((0.45 * settled, 1), (0.95 * settled, 0.5)) * (1 if b.speed > a.speed else -1)
        c.pitch += -6 * lean
        c.move += np.stack([0 * f, -0.03 * lean, -0.01 * np.abs(lean)], -1)
        c.curl += -5 * np.interp(f - 2, f, lean) * inside
        c.wag(up=-0.8 * np.interp(f - 3, f, lean) * inside)
        flare = np.abs(np.minimum(lean, 0)) + 0.4 * np.maximum(lean, 0)
        c.add_wings(fold=-0.16 * flare, flap=14 * flare, sweep=-5 * np.minimum(lean, 0) * -1)


# ---------------------------------------------------------------- in the air

def flown(s, name, a, b, push, lengths, entry, layers, wings=(1.0, 4.0), beats=None):
    """One passage in the air. wings: the frames before the first and after the last between which the wings pass from
    the one movement to the other. beats: how many it takes (None: what the length asks for)."""
    a, b = loop(s, a), loop(s, b)
    way, ramp = ps.ride(a, b, push)
    first = None if a.stands else (entry / a.frames * a.beats)
    best = None
    for n in lengths:
        if ramp * FPS > n:
            continue
        last = None if b.stands else (0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)))
        fine, phase, rate = ps.beat(a, b, n, first, last)
        off = max(1 - rate.min() / min(1 / g.seconds / FPS for g in (a, b) if not g.stands), rate.max() / max(1 / g.seconds / FPS for g in (a, b) if not g.stands) - 1, 0)
        cost = n + 200 * max(0, off - 0.04)
        if best is None or cost < best[0]:
            best = cost, n, fine, phase
    _, n, fine, phase = best
    body, wing = (lambda f: quintic((f - 1) / (n - 4))), (lambda f: quintic((f - wings[0]) / (n - wings[0] - wings[1])))
    c, f, beat = crossed(s, name, a, b, entry, n, fine, phase, lambda key, f: wing(f) if key[0] == 'wing' else body(f))
    for q in 'lr':
        c.planted[q][:] = False
    layers(c, f, n, beat, lambda *p: bends(f, n, *p))
    c = solved(c, a, b, entry, push, way)
    c.gait = 'fly'
    return c


def nose_over(c, f, n, beat, F):
    """Out of the hover: the head goes first, the body drops its nose, and strong strokes pull it forward."""
    go = F((0.30 * n, 1), (0.62 * n, 0.55))
    height = np.cos(2 * np.pi * beat)
    c.add_wings(flap=4 * go * height, sweep=3 * go * height, twist=-5 * go, fold=-0.03 * go)
    c.neck[:, 0] += 7 * F((0.18 * n, 1), (0.5 * n, 0.2))
    c.curl += -12 * F((0.22 * n, 1), (0.6 * n, 0.4))
    c.pitch += -7 * F((0.40 * n, 1), (0.75 * n, 0.2))
    c.move[:, 2] += -0.10 * F((0.35 * n, 1), (0.70 * n, -0.25))
    c.wag(up=2.0 * F((0.25 * n, 1), (0.6 * n, -0.4)))


def rear(c, f, n, beat, F):
    """Into the hover: the body swings up past the upright, the wings beat against the speed, the legs come forward."""
    up = F((0.52 * n, 1), (0.76 * n, 0.32))
    height = np.cos(2 * np.pi * beat)
    c.pitch += 30 * up
    c.add_wings(flap=5 * up + 4 * up * height, sweep=-10 * up, twist=12 * up, billow=0.035 * up, fold=-0.06 * up)
    c.curl += 12 * F((0.45 * n, 1), (0.8 * n, 0.1))
    c.neck[:, 0] += -9 * F((0.45 * n, 1), (0.8 * n, 0.15))
    c.move[:, 2] += 0.12 * F((0.45 * n, 1), (0.75 * n, 0.2))
    c.wag(up=-2.6 * F((0.38 * n, 1), (0.70 * n, 0.1)))
    for q, late in (('l', 0.0), ('r', 0.03)):
        c.hang[q] += np.multiply.outer(F(((0.46 + late) * n, 1), ((0.78 + late) * n, 0.15)), (34.0, 2.0, 10.0, 16.0))
        c.grip[q] += -20 * F((0.45 * n, 1), (0.8 * n, 0.1))


def spread(c, f, n, beat, F):
    """Into the glide: the stroke runs out, the wings come up a little past their place and the air carries them."""
    c.add_wings(flap=5 * F((0.66 * n, 1), (0.86 * n, -0.15)), lag=-3 * F((0.66 * n, 1), (0.88 * n, 0)), billow=0.02 * F((0.62 * n, 1), (0.85 * n, 0.2)))
    c.move[:, 2] += 0.04 * F((0.60 * n, 1), (0.85 * n, 0.2))
    c.pitch += 3 * F((0.55 * n, 1), (0.8 * n, 0))


def pull(c, f, n, beat, F):
    """Out of the glide: the wings are drawn up, then a stroke with the whole chest behind it."""
    c.move[:, 2] += 0.06 * F((0.30 * n, -0.6), (0.52 * n, 1), (0.8 * n, 0.1))
    c.pitch += 4 * F((0.32 * n, 1), (0.55 * n, -0.8), (0.8 * n, 0))
    c.curl += -6 * F((0.5 * n, 1), (0.8 * n, 0.1))


# ---------------------------------------------------------------- the set

def entries(frames, count=ENTRIES):
    """The frames of a loop (or of its first beat) a passage can take over from, a frame after the footfalls."""
    return [int(frames * k / count) + 1 for k in range(count)]


def start(s, kind):
    push, lengths, quick, wake = (WALK_PUSH, range(24, 46), 0.10, 5.0) if kind == 'walk' else (RUN_PUSH, range(33, 50), 0.0, 5.0)
    return passage(s, f'{kind}_start', 'idle', kind, push, lengths, quick=quick, wake=wake)


def stop(s, kind, k):
    push, lengths = (WALK_PUSH, range(34, 60)) if kind == 'walk' else (RUN_PUSH, range(44, 70))
    return passage(s, f'{kind}_stop{ps.suffix(k)}', kind, 'idle', push, lengths, entries(MADE_FRAMES[kind])[k])


def change(s, a, b, k):
    return passage(s, f'{a}_to_{b}{ps.suffix(k)}', a, b, RUN_PUSH, range(24, 46), entries(MADE_FRAMES[a])[k])


def fly_start(s, k):
    return flown(s, f'fly_start{ps.suffix(k)}', 'hover', 'fly', FLY_PUSH, range(38, 58), entries(MADE_FRAMES['hover'] // 2)[k], nose_over)


def fly_stop(s, k):
    return flown(s, f'fly_stop{ps.suffix(k)}', 'fly', 'hover', FLY_PUSH, range(40, 62), entries(MADE_FRAMES['fly'])[k], rear)


def glide_start(s, k):
    entry = entries(MADE_FRAMES['fly'])[k]
    return flown(s, f'glide_start{ps.suffix(k)}', 'fly', 'glide', GLIDE_PUSH, (36 - entry // 2,), entry, spread)


def glide_stop(s):
    return flown(s, 'glide_stop', 'glide', 'fly', GLIDE_PUSH, (38,), 0, pull, wings=(1.0, 20.0))


MADE_FRAMES = {'walk': 33, 'run': 18, 'hover': 44, 'fly': 24}
GROUND = [(start, 'walk'), (start, 'run'), *((stop, kind, k) for kind in ('walk', 'run') for k in range(ENTRIES)),
          *((change, a, b, k) for a, b in (('walk', 'run'), ('run', 'walk')) for k in range(ENTRIES))]
AIR = [*((fly_start, k) for k in range(ENTRIES)), *((fly_stop, k) for k in range(ENTRIES)), *((glide_start, k) for k in range(ENTRIES)), (glide_stop,)]
PASSAGES = GROUND + AIR


def name_of(part):
    make, *rest = part
    k = rest[-1] if rest and isinstance(rest[-1], int) else 0
    words = [r for r in rest if isinstance(r, str)]
    base = '_to_'.join(words) if make is change else f'{words[0]}_{make.__name__}' if words else make.__name__
    return base + ps.suffix(k)


def measure(c):
    """The numbers of wc.measure and what a passage has to answer for besides: the joins in pose and speed, the jolts."""
    s, (G, H, miss) = c.skeleton, c.posed
    m = wc.measure(c, G, H, miss)
    tips = H + wp.mul(G, s.tails - s.heads)
    every, names = np.concatenate([H, tips], 1), s.order + [n + '.tip' for n in s.order]
    m['joins_m'], m['joins_m_s'] = {}, {}
    for end, (other, frame) in c.joins.items():
        g = loop(s, other)
        G2, H2 = assembled(s, g.turn, g.shift)
        gap, excess, joint = mc.join(every, end, np.concatenate([H2, H2 + wp.mul(G2, s.tails - s.heads)], 1), frame)
        m['joins_m'][end], m['joins_m_s'][end] = round(gap, 5), [round(excess, 3), names[joint]]
    m['still_frames'] = mc.freeze(every)[0]
    legs = [i for i, n in enumerate(s.order) if n.startswith((*wp.LEG, 'foot'))]
    m['leg_jerk_m'] = round(float(np.linalg.norm(np.diff(H[:, legs], 2, axis=0), axis=2).max()), 3)
    knee = [s.order.index(b + '_' + q) for q in 'lr' for b in ('shin', 'hock')]
    D, _ = s.keys(G, H)
    turn = -np.degrees(wp.log_map(D[:, knee])[..., 0])
    m['knee_hock_deg'] = [round(float(turn[:, ::2].min()), 1), round(float(turn[:, ::2].max()), 1), round(float(turn[:, 1::2].min()), 1), round(float(turn[:, 1::2].max()), 1)]
    return m


def judge(c, m):
    """What wc.judge refuses, and a passage that is seen as one: a jump of speed where it meets a loop, a leg that flips or
    folds the other way, a moment in which nothing moves."""
    bad = wc.judge(c, m)
    for end, (excess, joint) in m['joins_m_s'].items():
        if excess > 0.5:
            bad.append(f'{joint} changes its speed by {excess} m/s where the {end} meets {c.joins[end][0]}')
    if c.travel.any():
        if m['leg_jerk_m'] > 0.20:
            bad.append(f"a leg jerks {m['leg_jerk_m']} m within a frame")
        if m['knee_hock_deg'][1] > STRAIGHT[0] or m['knee_hock_deg'][2] < -STRAIGHT[1]:
            bad.append(f"a knee or a hock bends the other way: {m['knee_hock_deg']}")
    if m['still_frames'] > 2:
        bad.append(f"nothing moves for {m['still_frames']} frames")
    return bad


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    c = part[0](_skeleton, *part[1:])
    m = measure(c)
    G, H, _ = c.posed
    D, shift = _skeleton.keys(G, H)
    travel = np.round(100 * c.travel, 2)
    return {'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': False, 'speed_cm_s': 0.0, 'gait': c.gait, 'turn_rate_deg_s': 0.0,
            'markers': sorted(c.markers, key=lambda k: k['frame']), 'travel_cm': (-travel[:, 1]).tolist() if travel.any() else None,
            'rise_cm': None, 'water_line_m': None, 'joins': {k: list(v) for k, v in c.joins.items()}, 'passage': c.facts['passage'],
            'physics': None, 'measured': m, 'failures': judge(c, m)}, {'turn': wc.quaternions(D), 'shift': shift, 'head': H, 'travel': c.travel}


def author(s, workers=None, only=None):
    """The passages as winged_biped_clips.author gives its clips: (records, arrays for the Blender side)."""
    todo = [p for p in PASSAGES if not only or any(name_of(p).startswith(o) for o in only)]
    if not todo:
        return [], {}
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    return [r for r, _ in made], {f"{r['name']}__{k}": v for r, arrays in made for k, v in arrays.items()}
