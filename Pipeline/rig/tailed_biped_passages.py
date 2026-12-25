"""The passages between standing, walking and running of a biped without arms, its head as long as the rest of the body
. Added to the set by tailed_biped_clips.parts; same conventions.

walk_start, run_start                                  from the idle to the first frame of the loop
walk_stop[_2..], run_stop[_2..]                        from the loop to the idle, one for each quarter of the stride
walk_to_run[_2..], run_to_walk[_2..]                   the change of gait, from the PLACES of the stride

The method is that of chain_quadruped_passages.py and of the ground part of winged_biped_passages.py: the actor gains or
loses its speed at a constant rate from the first frame, one beat runs through the whole clip, a foot stands on its place
in the world from its landing to its next lift, and the clip is solved together with the frames of the loops around it.
What is of this body: the mass sits in the skull, so it is the skull that starts a walk (it falls forward, the feet catch
it) and the skull that has to be caught when it stops, with the tail swinging against it; the knees pass beside the
cheeks, so a plan of steps counts only when no leg goes through the face."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from scipy.interpolate import CubicSpline

try:
    from . import chain_quadruped_passages as ps, tailed_biped_clips as tc, winged_biped_passages as wb
except ImportError:
    import chain_quadruped_passages as ps
    import tailed_biped_clips as tc
    import winged_biped_passages as wb

FPS, quintic = tc.FPS, ps.quintic
PAD = 24                                                             # frames of the loops around a passage that are solved with it
WALK_PUSH, RUN_PUSH = 1.86, 4.44                                     # m/s2 the actor gains and loses, to and from each gait
ENTRIES = ps.ENTRIES                                                 # places of a loop a passage can take over from
TRIES = 8                                                            # step plans built before the one that is least wrong is taken
FRAMES = {'walk': 22, 'run': 16}
# where in the loop a passage takes over: one each quarter of the stride; out of the run into the walk also between them, for a
# foot that has just landed as the order comes would be torn off the ground
PLACES = {'run_to_walk': (0, 2, 6, 8, 10, 14)}
SOFT = 0.962                                                         # of its length: a leg on the ground is never straighter (the walk has 0.955)


# ---------------------------------------------------------------- the loops

def controls(c):
    """{key: samples} of everything a clip is made of."""
    return {**{(k,): getattr(c, k) for k in tc.PLAIN}, **{(k, q): getattr(c, k)[q] for k in tc.SIDED for q in 'lr'}}


def put(c, key, value):
    if len(key) == 1:
        setattr(c, key[0], value)
    else:
        getattr(c, key[0])[key[1]] = value


class Loop:
    """A loop as a passage reads it: its controls as curves of its clock (0..1) and its solved pose."""

    def __init__(self, clip):
        self.clip, self.name, self.frames = clip, clip.name, clip.frames
        self.stands, self.speed, self.seconds = clip.gait is None, clip.speed / 100, clip.frames / FPS
        self.order = None if self.stands else {'l': 0.0, 'r': 0.5}
        self.duty = clip.facts.get('duty', 1.0)
        at = np.arange(clip.n) / clip.frames
        self.curve = {k: CubicSpline(at, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic') for k, v in controls(clip).items()}
        G, H, _ = tc.evaluate(clip)
        self.turn, self.shift = clip.skeleton.keys(G, H)
        self.tail = tc.hanging(clip, G, H)
        self.jerk = np.linalg.norm(np.diff(H, 2, axis=0), axis=2).max()

    def hanging(self, frame):
        """(points, speed) of the tail at a frame."""
        k = int(frame) % self.frames
        return self.tail[k], (self.tail[k + 1] - self.tail[k]) * FPS

    def foot(self, key, q, own):
        """A foot control at the foot's own phase: 0 it lands, duty it lifts."""
        return self.curve[(key, q)]((np.asarray(own) + self.order[q]) % 1.0)

    def swung(self, q, u):
        """How far along its way over the ground the foot is at the share u of its swing: 0 to 1."""
        way = lambda x: (self.foot('ball', q, self.duty + (1 - self.duty) * np.clip(x, 0, 1 - 1e-9))[..., 1]
                         - self.speed * self.seconds * (1 - self.duty) * np.asarray(x))
        a, b = way(0.0), way(1.0)
        return (way(u) - a) / (b - a)


_loops = {}


def loop(s, name):
    if (id(s), name) not in _loops:
        _loops[id(s), name] = Loop(getattr(tc, name)(s))
    return _loops[id(s), name]


# ---------------------------------------------------------------- the feet

def places(a, b, contacts, way, n, entry):
    """Metres from the rest place (left, back), on the ground of frame 0 (toward -Y as it goes), of every contact: where the
    gait has the foot at its middle, and where the loop has it when the clip begins or ends on it."""
    out, walkers = {}, [g for g in (a, b) if not g.stands]
    for q, pairs in contacts.items():
        spots = []
        for on, off in pairs:
            if a.stands and on == -np.inf:
                spot = a.curve['ball', q](0.0)[:2]
            elif b.stands and off == np.inf:
                spot = b.curve['ball', q](0.0)[:2] - [0, way(n / FPS)]
            elif not a.stands and on <= 0 < off:
                spot = a.curve['ball', q](entry / a.frames)[:2]
            elif not b.stands and on <= n < off:
                spot = b.curve['ball', q](0.0)[:2] - [0, way(n / FPS)]
            else:
                middle = 0.5 * (on + off)
                g = walkers[-1] if middle > n / 2 else walkers[0]
                spot = g.foot('ball', q, g.duty / 2)[:2] - [0, way(middle / FPS)]
            spots.append(np.asarray(spot, float))
        out[q] = spots
    return out


def step_plans(s, a, b, push, lengths, entry, quick, wake):
    """[(cost, length, beat, contacts ...)], the best first and one of each length: no leg at its end, no hurried beat, no
    short swing, then the shortest."""
    way, ramp = ps.ride(a, b, push)
    drop = min(g.curve['move',](0.0)[2] for g in (a, b)) - 0.03 * s.height
    steady = [1 / g.seconds / FPS for g in (a, b) if not g.stands]
    slowest, fastest = loop(s, 'walk'), loop(s, 'run')
    plans = {}
    for n in lengths:
        if ramp * FPS > n - (10 if b.stands else 2):
            continue
        first = None if a.stands else entry / a.frames
        for more in (0, 1, -1) if not (a.stands or b.stands) else (0,):
            last = None if b.stands else 0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)) + more
            fine, phase, rate = ps.beat(a, b, n, first, last, quick)
            slow, fast = rate.min() / min(steady), rate.max() / max(steady) - max(quick, 0)
            if slow < 0.80 or fast > 1.30:
                continue
            speed = np.gradient(way(fine / FPS), fine / FPS)
            duty = np.interp(speed, (0.0, slowest.speed, fastest.speed), (0.70, slowest.duty, fastest.duty))
            of = lambda g: SimpleNamespace(stands=g.stands, order=g.order, duty=duty)
            for quiet in np.arange(0.55, 1.80, 0.05) if b.stands else (None,):
                contacts = ps.footfalls(of(a), of(b), fine, phase, n, None if quiet is None else first + quiet, wake)
                spots = places(a, b, contacts, way, n, entry)
                need = wb.strain(s, contacts, {q: [p[1] for p in v] for q, v in spots.items()}, way, drop, n)
                swings = [on - off for p in contacts.values() for (_, off), (on, _) in zip(p, p[1:]) if on > 0 and off < n]
                first_lift = min(off for p in contacts.values() for _, off in p if off > 0)
                calm = n - max(p[-1][0] for p in contacts.values()) if b.stands else 99
                stuck = any(on <= 0 and off >= n for p in contacts.values() for on, off in p)      # it never steps
                if stuck or need > 1.03 or min(swings, default=9) < 4.5 or calm < 9:
                    continue
                cost = (n + 400 * max(0, need - 0.97) + 60 * max(0, fast - 1.10) + 60 * max(0, 0.92 - slow) + 5 * max(0, 6.5 - min(swings, default=9))
                        + (4 * abs(first_lift - wake - 1.5) if a.stands else 0))
                if n not in plans or cost < plans[n][0]:
                    plans[n] = cost, n, fine, phase, contacts, spots
    if not plans:
        raise ValueError(f'{a.name} to {b.name} from {entry}: no steps let the legs follow {push} m/s2 in {lengths}')
    return sorted(plans.values(), key=lambda p: p[0])


def stepping(c, f, a, b, n, contacts, spots, way, entry, over):
    """The feet: on their places in the world, through the air as the loops swing them, and the loops' own at the ends.
    Returns [(side, lift, landing, share of a full step)] of the swings in the clip."""
    walkers, swings = [g for g in (a, b) if not g.stands], []
    w = over(f)
    share = {id(a): np.zeros(len(f)) if a.stands else 1 - w if not b.stands else np.ones(len(f)),
             id(b): np.zeros(len(f)) if b.stands else w if not a.stands else np.ones(len(f))}
    wide = lambda v, like: v.reshape(-1, *[1] * (like.ndim - 1))
    for q, pairs in contacts.items():
        own = {k: np.zeros_like(getattr(c, k)[q]) for k in ('ball', 'foot', 'grip')}
        down, stays = np.zeros(len(f), bool), []                     # stays: (from, to, on the ground)
        read = lambda k, at: sum(wide(share[id(g)], own[k]) * g.foot(k, q, at(g)) for g in walkers)
        for (on, off), spot in zip(pairs, spots[q]):
            here = (f >= on - 1e-6) & (f < off - 1e-6)
            down |= here
            stays.append((on, off, True))
            g = walkers[0] if on == -np.inf else walkers[-1]
            stand = g.seconds * FPS * g.duty
            if on <= 0 and a.stands and np.isfinite(off):            # the heel comes up after the clip has begun
                stand = min(stand, 2.2 * off)
            part = (f - on) / max(off - on, 1e-6) if np.isfinite(on) and np.isfinite(off) else np.clip(1 - (off - f) / stand, 0.6, 1) if np.isfinite(off) \
                else np.clip((f - on) / stand, 0, 0.4) if np.isfinite(on) else 0 * f + 0.5
            part = np.clip(part, 0, 1 - 1e-6)
            for k in ('foot', 'grip'):
                own[k][here] = read(k, lambda g: g.duty * part)[here]
            own['ball'][here, :2] = spot
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[q], spots[q][1:]):
            stays.append((off, on, False))
            here = (f >= off - 1e-6) & (f < on - 1e-6)
            if here.any():                                           # a swing wholly outside goes with the loops, below
                u = np.clip((f - off) / (on - off), 0, 1 - 1e-6)
                stride = sum(g.speed * g.seconds for g in walkers) / len(walkers)
                amp = float(np.clip(0.35 + 0.8 * abs(r[1] - p[1]) / stride, 0.45, 1.0))
                air = lambda g: g.duty + (1 - g.duty) * u
                for k in ('foot', 'grip'):
                    own[k][here] = (amp * read(k, air))[here]
                along = sum(share[id(g)] * g.swung(q, u) for g in walkers)
                own['ball'][here, :2] = (p + along[:, None] * (r - p))[here]
                own['ball'][here, 2] = (amp * read('ball', air)[:, 2])[here]
                if 0 < off and on <= n:
                    swings.append((q, off, on, amp))
            if 0 < on <= n:
                c.markers.append({'name': f'footstep_{q}', 'frame': int(np.ceil(on - 1e-6))})
        own['ball'][:, 1] += way(f / FPS)
        for g, start, still in ((a, entry / a.frames, True), (b, -n / b.frames, False)):
            for k in own:                                            # what a foot does at the ends, the loop does
                theirs = g.curve[k, q]((start + f / g.frames) % 1.0)
                for on, off, ground in stays:
                    if not (on <= 0 < off if still else on <= n < off) or ground and (g.stands or k == 'ball'):
                        continue
                    here = (f >= max(on, 0) - 1e-6) & (f < min(off, n) - 1e-6)
                    e = (1 - quintic((f - 1) / max(off - 1, 1)) if np.isfinite(off) else 0 * f) if still else quintic((f - max(on, 0)) / max(n - 1 - max(on, 0), 1))
                    own[k][here] += ((theirs - own[k]) * wide(e, own[k]))[here]
                out = f <= 0 if still else f >= n
                own[k][out] = theirs[out]
        for g, out in ((a, f < 0), (b, f > n)):
            down[out] = True if g.stands else ((entry + f if g is a else f - n)[out] / g.frames - g.order[q]) % 1.0 < g.duty - 1e-6
        c.ball[q], c.foot[q], c.grip[q], c.planted[q] = own['ball'], own['foot'], own['grip'], down
    return swings


# ---------------------------------------------------------------- the body

def weight(c, f, a, b, swings, n, push, settled):
    """What the body does with its mass, on top of the two movements; nothing of it is left at the ends."""
    hard = push / RUN_PUSH
    F = lambda *p: ps.bends(np.clip(f, 0, n), (0, 0), *p, (n, 0)) * quintic(np.minimum(f, n - f) / 5)
    late = lambda v, by: np.interp(f - by, f, v)                     # what follows the trunk
    inside = quintic(np.minimum(f, n - f) / 6)
    slow = float(np.clip(1.2 - max(a.speed, b.speed) / 2.6, 0.25, 1))
    side = np.zeros(len(f))                                          # over the foot that stands, off the one about to lift
    for q, off, on, amp in swings:
        side += (-1 if q == 'l' else 1) * np.sin(np.pi * np.clip((f - off + 6) / (on - off + 9), 0, 1)) ** 2
    side = np.clip(ps.smooth(side, 2), -1.1, 1.1) * inside * slow
    c.go(left=1.8 * side)
    c.roll += 1.8 * side
    c.neck[:, 1] -= 1.6 * late(side, 2) * inside
    c.wag(side=-0.5 * late(side, 3) * inside)
    if a.stands:                                                     # it sinks on its legs, the skull falls forward, the feet go after it
        first = min(off for _, off, _, _ in swings)
        load = F((0.8 * first, 1), (first + 0.40 * settled, 0.15), (first + 0.75 * settled, 0))
        drive = F((0.5 * first, 0), (first + 0.38 * settled, 1), (settled, 0.6), (0.5 * (settled + n), 0.12))
        c.go(back=1.6 * load - 2.6 * hard * drive, up=-(1.6 + 3.4 * hard) * load - 0.8 * drive)
        c.pitch += (1 + 2 * hard) * load - (2 + 4 * hard) * drive
        c.neck[:, 0] += -(2 + 4 * hard) * load + (1 + 3 * hard) * late(drive, 2) * inside
        c.wag(up=(0.5 + 0.8 * hard) * late(load, 2) * inside - (0.6 + 1.2 * hard) * late(drive, 3) * inside)
        c.jaw -= 0.35 * hard * F((first, 1), (first + 0.6 * settled, 0.4))
    elif b.stands:                                                   # it leans back against its speed, the skull runs on and is caught
        brake = F((0.40 * settled, 1), (0.90 * settled, 0.85), (settled + 6, -0.34), (settled + 13, 0.08))
        c.pitch += (2.5 + 6 * hard) * brake
        c.go(back=2.6 * hard * brake, up=-(1.0 + 2.6 * hard) * np.maximum(brake, 0))
        c.neck[:, 0] += -(3 + 5 * hard) * late(brake, 3) * inside
        c.wag(up=(0.8 + 1.8 * hard) * late(brake, 3) * inside)       # the tail comes up over the braking body
        c.jaw += 0.12 * hard * late(np.maximum(brake, 0), 4) * inside
    else:
        lean = F((0.45 * settled, 1), (0.95 * settled, 0.5)) * (1 if b.speed > a.speed else -1)
        c.pitch += -3.5 * lean
        c.go(back=-1.4 * lean, up=-0.8 * np.abs(lean))
        c.neck[:, 0] += 2.5 * late(lean, 2) * inside
        c.wag(up=-0.8 * late(lean, 3) * inside)


def legs_of(s, H, q):
    """(joints of the leg, hip to foot in each sample, longest it may be) of one leg."""
    chain = [s.at[f'{b}_{q}'] for b in tc.LEG]
    return chain, H[:, chain[-1]] - H[:, chain[0]], SOFT * np.linalg.norm(np.diff(s.heads[chain], axis=0), axis=1).sum()


def footed(s, D, S, ball, planted):
    """The feet on their places again after the seams, no leg straighter than SOFT: the body sinks a little into a long step, a
    foot in the air comes nearer to its hip, and a knee the sinking brings into the cheek goes outward. The first and the last
    sample stay those of the loops."""
    D, S, hip, f = D.copy(), S.copy(), s.at['pelvis'], np.arange(len(D))
    legs = [s.at[b + '_' + q] for q in 'lr' for b in tc.LEG]
    free = quintic(np.clip(np.minimum(f, len(D) - 1 - f) / 3, 0, 1))

    def place(ball):
        turns, shifts = wb.placed(s, *wb.assembled(s, D, S), ball)
        D[:, legs], S[:, legs] = turns[:, legs], shifts[:, legs]
        return wb.assembled(s, D, S)

    for _ in range(8):
        H, down = place(ball)[1], np.zeros(len(D))
        for q in 'lr':
            _, way, full = legs_of(s, H, q)
            down = np.maximum(down, planted[q] * (-way[:, 2] - np.sqrt(np.maximum(full ** 2 - way[:, 0] ** 2 - way[:, 1] ** 2, 0))))
        down *= free
        if down.max() < 5e-4 * s.height:
            break
        S[:, hip, 2] -= (tc.SMOOTH(f, 1.8) * down[None]).max(1) * free
    near = {}
    for q in 'lr':
        _, way, full = legs_of(s, H, q)
        near[q] = ball[q] + (np.minimum(1, full / np.linalg.norm(way, axis=1)) - 1)[:, None] * way * (~planted[q] & (free > 0))[:, None]
    G, H = place(near)
    for _ in range(8 if s.skin else 0):
        met = [s.skin.crossings(s.skin.pose(G[k], H[k]), tc.body.Skin.BODY) for k in f]
        deep = {q: np.array([m.get(f'leg_{q}>face', (0, 0))[1] for m in met]) * (free > 0) for q in 'lr'}
        if max(d.max() for d in deep.values()) < 400 * tc.DEEP * s.height:
            break
        for q, d in deep.items():
            chain, way, _ = legs_of(s, H, q)
            out = np.radians(3) * (tc.SMOOTH(f, 1.8) * (d > 200 * tc.DEEP * s.height)[None]).max(1) * free
            turn = wb.wp.exp_map(way / np.linalg.norm(way, axis=1)[:, None] * (-out if q == 'l' else out)[:, None])
            for i, below in zip(chain, chain[1:]):
                G[:, i] = turn @ G[:, i]
                H[:, below] = H[:, i] + tc.mul(G[:, i], s.heads[below] - s.heads[i])
        turns, shifts = s.keys(G, H)
        D[:, legs], S[:, legs] = turns[:, legs], shifts[:, legs]
    return D, S


# ---------------------------------------------------------------- from two loops to a clip

def stepped(s, name, a, b, push, entry, n, fine, phase, contacts, spots):
    """The passage of one plan of steps. It is made with PAD frames of the loops on both sides, every control on its way from
    a to b; c.posed holds its bones, (G, H, metres a foot misses its place)."""
    way, _ = ps.ride(a, b, push)
    c = tc.Clip(s, name, n + 2 * PAD)
    f, over = c.f - PAD, lambda f: np.where(f >= n, 1.0, quintic((f - 1) / (n - 4)))
    beat, (first, last), w = np.interp(f, fine, phase), np.interp([0, n], fine, phase), over(f)
    clock = [entry / a.frames + (f / a.frames if a.stands else beat - first), (f - n) / b.frames if b.stands else beat - last]
    for key in a.curve:
        va, vb = (g.curve[key](t % 1.0) for g, t in zip((a, b), clock))
        v = w.reshape(-1, *[1] * (va.ndim - 1))
        put(c, key, va * (1 - v) + vb * v)
    swings = stepping(c, f, a, b, n, contacts, spots, way, entry, over)
    weight(c, f, a, b, swings, n, push, abs(b.speed - a.speed) / push * FPS)
    c.tail_ends = a.hanging(entry - PAD), b.hanging(PAD)
    tc.clear_legs(tc.low_hip(c))
    G, H, _ = tc.evaluate(c)
    mine = slice(PAD, PAD + n + 1)
    D, S = s.keys(G[mine], H[mine])
    D, S = wb.seam(D, S, a, entry, False)
    D, S = wb.seam(D, S, b, 0, True)
    out = tc.Clip(s, name, n)
    for key, v in controls(c).items():
        put(out, key, v[mine])
    out.planted = {q: v[mine] for q, v in c.planted.items()}
    out.markers = [m for m in c.markers if 0 <= m['frame'] <= n]
    out.travel[:, 1] = -way(out.f / FPS)
    D, S = footed(s, D, S, out.ball, out.planted)
    G, H = s.bow(*wb.assembled(s, D, S))
    ball = {q: (H + tc.mul(G, s.tails - s.heads))[:, s.at['foot_' + q]] for q in 'lr'}
    out.posed = G, H, {q: np.where(out.planted[q], np.linalg.norm(ball[q] - s.ball[q] - out.ball[q], axis=1), 0) for q in 'lr'}
    out.joins = {'start': (a.name, entry), 'end': (b.name, 0)}
    out.facts['passage'] = {'from_cm_s': 100 * a.speed, 'to_cm_s': 100 * b.speed, 'acceleration_cm_s2': round(100 * push, 1),
                            'settled_frame': round(abs(b.speed - a.speed) / push * FPS, 2)}
    return out


def passage(s, name, a, b, push, lengths, entry=0, quick=0.0, wake=3.0):
    """Of all plans of steps the first one is taken whose joints move no wilder than the loops do and whose legs pass the
    face; the least wrong of them when there is none, and judge says what is wrong with it."""
    a, b = loop(s, a), loop(s, b)
    smooth, best = 1.25 * max(a.jerk, b.jerk), None
    for cost, *plan in step_plans(s, a, b, push, lengths, entry, quick, wake)[:TRIES]:
        c = stepped(s, name, a, b, push, entry, *plan)
        G, H, miss = c.posed
        jerk = max(0.0, np.linalg.norm(np.diff(H, 2, axis=0), axis=2).max() / smooth - 1)
        deep = max([d for f in range(0, c.n, 2) for _, d in s.skin.crossings(s.skin.pose(G[f], H[f]), tc.body.Skin.BODY).values()], default=0.0) if s.skin else 0.0
        far = 1000 * max(v.max() for v in miss.values())
        cost += 40 * jerk + 10 * max(0, deep - 600 * tc.DEEP * s.height) + 20 * max(0, far - 1)
        if best is None or cost < best[0]:
            best = cost, c
        if not jerk and deep < 600 * tc.DEEP * s.height and far < 1:
            break
    return best[1]


def start(s, name, kind):
    return passage(s, name, 'idle', kind, *((WALK_PUSH, range(18, 40)) if kind == 'walk' else (RUN_PUSH, range(20, 42))),
                   quick=0.10 if kind == 'walk' else 0.0, wake=4.0)


def stop(s, name, kind, k):
    return passage(s, name, kind, 'idle', *((WALK_PUSH, range(24, 52)) if kind == 'walk' else (RUN_PUSH, range(28, 58))), ps.entries(FRAMES[kind])[k])


def places_of(a, b):
    return PLACES.get(f'{a}_to_{b}') or ps.entries(FRAMES[a])


def change(s, name, a, b, k):
    return passage(s, name, a, b, RUN_PUSH, range(14, 40), places_of(a, b)[k])


PASSAGES = [(start, 'walk_start', 'walk'), (start, 'run_start', 'run'),
            *((stop, f'{kind}_stop{ps.suffix(k)}', kind, k) for kind in ('walk', 'run') for k in range(ENTRIES)),
            *((change, f'{a}_to_{b}{ps.suffix(k)}', a, b, k) for a, b in (('walk', 'run'), ('run', 'walk')) for k in range(len(places_of(a, b))))]
