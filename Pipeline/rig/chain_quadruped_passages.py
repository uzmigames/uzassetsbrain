"""The passages between standing, walking and running of a quadruped with back chains. Added to the set by chain_quadruped_clips.parts; same conventions.

walk_start, run_start                from the idle to the first frame of the loop.
walk_stop, _2, _3, _4 and run_stop.. from the loop to the idle; one for each quarter of the loop, so the paws that stand
                                     when the order comes are the paws of the clip.
walk_to_run.. and run_to_walk..      the change of gait: the two have opposite footfall orders (the walk lands the paws of
                                     one side one after the other, the run lands them crosswise), so no blend of the two
                                     loops can be right; here the forelegs change their beat over one stride.

A passage is made on the ground of the game: the actor gains or loses speed at a constant rate from the first frame (what
the character movement of Unreal does with acceleration_cm_s2 and no braking friction), one phase runs through the whole
clip from the beat of one gait to the beat of the other, each paw stands on its place in the world from its footfall to
the next lift, and the trunk passes from one movement to the other over its own weight: it leans back into the push, dips
into the brake, comes through and settles. Where a passage meets a loop it has that loop's pose and speed."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline

try:
    from . import chain_quadruped_clips as q
except ImportError:
    import chain_quadruped_clips as q

FPS = q.FPS
ENTRIES = 4                                                         # places of a loop a passage can take over from
FINE = 20                                                           # steps per frame in which the footfalls are found


@dataclass
class Gait:
    """A loop as a passage reads it. order: start of each contact; lift in metres; speed in m/s."""
    clip: q.Clip
    order: dict = None
    duty: float = 1.0
    lift: float = 0.0
    roll: float = 0.0

    def __post_init__(self):
        n = self.clip.frames
        self.seconds, self.speed, self.stands = n / FPS, self.clip.speed / 100, self.order is None
        at = np.arange(n + 1) / n
        self.curve = lambda v: CubicSpline(at, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic')
        self.rot = {b: self.curve(r) for b, r in self.clip.rot.items()}
        self.move = self.curve(self.clip.move)
        self.leg = {(k, key): self.curve(getattr(self.clip, k)[key]) for k in q.LEG_CURVES for key in self.clip.skeleton.legs}


def gaits(s):
    h = s.height
    return {'idle': Gait(q.idle(s)), 'walk': Gait(q.walk(s), q.WALK_ORDER, 0.60, 0.075 * h, 24.0),
            'run': Gait(q.run(s), q.RUN_ORDER, 0.46, 0.11 * h, 34.0)}


quintic = lambda u: (v := np.clip(u, 0, 1)) ** 3 * (10 - 15 * v + 6 * v * v)
fade = lambda u: u * u * (3 - 2 * u)
smooth = lambda v, w: np.convolve(np.pad(v, 4 * w, mode='edge'), (k := np.exp(-0.5 * (np.arange(-4 * w, 4 * w + 1) / w) ** 2)) / k.sum(), 'valid')


def ride(a, b, push):
    """(way, seconds): metres the actor has gone at any time, and when it has its new speed; push: its constant acceleration,
    m/s2."""
    T = abs(b.speed - a.speed) / push
    sign = np.sign(b.speed - a.speed)

    def way(t):
        u = np.clip(t, 0, T)
        return a.speed * np.minimum(t, T) + 0.5 * sign * push * u * u + b.speed * np.maximum(t - T, 0)
    return way, T


def beat(a, b, frames, first, last, quick=0.0, span=None):
    """The phase at every fine step from one loop before the clip to one loop after it: at the beat of a before frame 0, of
    b after the last frame, bending in between so that it goes from first to last. Standing has no beat of its own: it takes
    the other's, times 1 + quick (short quick steps while the speed is low). span: frames in which the beat changes; it goes
    with the speed, or the legs stay behind a body that is already fast."""
    n = frames * FINE
    pad = int(2 * FPS * FINE)
    f = np.arange(-pad, n + pad + 1) / FINE
    own = lambda g, o: (1 + quick) / o.seconds if g.stands else 1 / g.seconds
    ca, cb = own(a, b) / FPS, own(b, a) / FPS
    base = ca + (cb - ca) * quintic((f - 1) / (span or frames - 4))
    bow = np.sin(np.pi * np.clip((f - 2) / (frames - 5), 0, 1)) ** 2
    step = 1 / FINE
    inside = (f > 0) & (f <= frames)
    if last is not None and first is not None:
        base = base + bow * (last - first - base[inside].sum() * step) / (bow[inside].sum() * step)
    phase = np.cumsum(base) * step
    zero = phase[np.searchsorted(f, 0.0)]
    end = phase[np.searchsorted(f, frames)]
    return f, phase + (first - zero if first is not None else last - end), base


def footfalls(a, b, f, phase, frames, quiet, wake=2.5, span=None):
    """leg -> [(landing, lift)] in frames, -inf and inf where it stands: the contacts of the clip and of one loop around it.
    quiet: after this phase no paw is lifted any more (the clip ends standing). wake: frames before the first lift."""
    go, soon = quintic((f - 2) / (frames - 5)), quintic((f - 1) / (span or frames - 4))
    order = {key: ((b if a.stands else a).order[key], (a if b.stands else b).order[key]) for key in (a.order or b.order)}
    out = {}
    for key, (oa, ob) in order.items():
        ob = oa + (ob - oa + 0.5) % 1.0 - 0.5                        # the shorter way round
        own = phase - (oa + (ob - oa) * go) + 1e-7
        duty = (b if a.stands else a).duty + ((a if b.stands else b).duty - (b if a.stands else a).duty) * soon
        down = own % 1.0 < duty
        if a.stands:                                               # it stands until a lift that comes after the clip has begun
            lifts = np.flatnonzero(down[:-1] & ~down[1:] & (f[1:] > wake))
            down[:lifts[0] + 1] = True
        if b.stands:                                               # the last landing after the quiet phase is for good
            on = np.flatnonzero(down & (phase >= quiet) & (f > 0))
            down[on[0]:] = True
        edge = np.flatnonzero(np.diff(down.astype(int)))
        lands, leaves = list(f[edge + 1][down[edge + 1]]), list(f[edge + 1][~down[edge + 1]])
        if down[0]:
            lands.insert(0, -np.inf)
        if down[-1]:
            leaves.append(np.inf)
        if leaves[0] < lands[0]:
            leaves.pop(0)
        out[key] = list(zip(lands, leaves))
    return out


def reached(s, spot, hip, drop, leg):
    """The share of its length a leg needs for a paw at spot (metres from its rest place) under a body moved by hip."""
    p = s.head[leg['foot']] + [spot[0], spot[1] - hip, drop]
    return np.linalg.norm(p - s.head[leg['solved'][0]]) / leg['length']


def places(s, a, b, contacts, way, frames, entry):
    """Where each contact stands: metres from the rest place of the paw on the ground of frame 0 (toward -Y as it goes). A
    paw that stands when the clip begins or ends stands where the loop has it."""
    out = {}
    for key, pairs in contacts.items():
        leg = s.legs[key]
        under = np.array([0.0, q.under_hip(s, leg)])
        spots = []
        for on, off in pairs:
            if a.stands and on == -np.inf:
                spot = np.zeros(2)
            elif b.stands and off == np.inf:
                spot = np.array([0.0, -way(frames / FPS)])
            elif not a.stands and on <= 0 < off:
                spot = a.leg[('ball', key)](entry / a.clip.frames)[:2]
            elif not b.stands and on <= frames < off:
                spot = b.leg[('ball', key)](0.0)[:2] - [0.0, way(frames / FPS)]
            else:
                spot = under - [0.0, way(0.5 * (on + off) / FPS)]   # under the hip at the middle of the contact
            spots.append(spot)
        out[key] = spots
    return out


def spent(s, contacts, spots, way, drop, frames, most=0.92, least=3.5):
    """Lift a paw as soon as its leg is spent: a body that gains speed leaves the paw behind before the beat says so."""
    out = {key: list(pairs) for key, pairs in contacts.items()}
    for key, pairs in contacts.items():
        for i, ((on, off), spot) in enumerate(zip(pairs, spots[key])):
            if off <= 1.5 or on >= frames or off > frames:
                continue
            at = np.arange(max(on + least, 1.5), min(off, frames - 1.0), 0.05)
            far = [k for k in at if reached(s, spot, -way(k / FPS), drop, s.legs[key]) > most and spot[1] + way(k / FPS) > 0]
            if far:
                out[key][i] = (on, far[0])
    return out


def strain(s, contacts, spots, way, drop, frames):
    """The largest share of its length a leg needs: at both ends of each contact, and in the air one frame around them."""
    if any(on <= 0 and off >= frames for pairs in contacts.values() for on, off in pairs):
        return np.inf                                              # a paw that never steps cannot stand where both loops have it
    worst = 0.0
    for key, pairs in contacts.items():
        ask = [(at, spot) for (on, off), spot in zip(pairs, spots[key]) for at in (on, off)]
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[key], spots[key][1:]):
            if on > 0 and off < frames:
                ask += [(at, p + (r - p) * fade((at - off) / (on - off))) for at in (off + 1, off + 2, on - 2, on - 1)]
        worst = max([worst, *(reached(s, spot, -way(at / FPS), drop, s.legs[key]) for at, spot in ask if 0 <= at <= frames)])
    return worst


def support(contacts, frames):
    """The fewest paws on the ground at any time of the clip."""
    at = np.arange(0, frames, 0.25)
    return sum(np.any([(at >= on) & (at < off) for on, off in pairs], axis=0).astype(int) for pairs in contacts.values()).min()


def passage(s, name, a, b, push, frames, entry=0, quick=0.0, layers=None, wake=2.5):
    """One passage from gait a to gait b. push: the acceleration of the actor, m/s2; frames: the lengths tried; entry: the
    frame of loop a it takes over from; it ends on frame 0 of b, a beat of its own when b is the idle. wake: frames the
    weight has to move in before the first paw lifts. layers: what the trunk does with its weight.
    Of all lengths and beats the best one is built: no leg at its end, no hurried beat, no short swing, then the shortest."""
    way, ramp = ride(a, b, push)
    steady = [1 / g.seconds / FPS for g in (a, b) if not g.stands]
    drop, floor = max(-g.move(0)[2] for g in (a, b)), 0 if 'run' in (a.clip.name, b.clip.name) else 2
    best = None
    for n in frames:
        if ramp * FPS > n - (14 if b.stands else 3):
            continue
        span = None if a.stands or b.stands else min(ramp * FPS + 4, n - 4)
        for more in (0, 1, -1) if not (a.stands or b.stands) else (0,):
            first = None if a.stands else entry / a.clip.frames
            last = None if b.stands else (0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)) + more)
            f, phase, rate = beat(a, b, n, first, last, quick, span)
            slow, fast = rate.min() / min(steady), rate.max() / max(steady) - max(quick, 0)
            if slow < 0.85 or fast > 1.30:                         # a beat that hurries or drags is seen
                continue
            for quiet in np.arange(0.70, 1.45, 0.05) if b.stands else (None,):
                contacts = asked = footfalls(a, b, f, phase, n, None if quiet is None else first + quiet, wake, span)
                spots = places(s, a, b, contacts, way, n, entry)
                for _ in range(4 if b.speed > a.speed else 0):     # a shorter contact has its middle, and its place, earlier
                    contacts = spent(s, asked, spots, way, drop, n)
                    spots = places(s, a, b, contacts, way, n, entry)
                worst = strain(s, contacts, spots, way, drop, n)
                swing = min([on - off for p in contacts.values() for (_, off), (on, _) in zip(p, p[1:]) if on > 0 and off < n], default=9)
                if worst > 0.985 or swing < 4 or support(contacts, n) < floor or b.stands and max(p[-1][0] for p in contacts.values()) > n - 7:
                    continue
                cost = n + 1000 * max(0, worst - 0.96) + 60 * max(0, fast - 1.12) + 60 * max(0, 0.92 - slow) + 6 * max(0, 5.5 - swing)
                if best is None or cost < best[0]:
                    best = cost, n, f, phase, contacts, spots
    if best is None:
        raise ValueError(f'{name}: no footfalls let the legs follow {push} m/s2 in {frames}')
    return build(s, name, a, b, push, *best[1:], way, entry, layers)


def build(s, name, a, b, push, n, fine, phase, contacts, spots, way, entry, layers):
    h, c = s.height, q.Clip(name, n, False, s)
    f = c.t * n
    c.travel = 100 * way(f / FPS)
    beat_at = np.interp(f, fine, phase)
    clock = {id(a): f / a.clip.frames if a.stands else beat_at, id(b): (f - n) / b.clip.frames if b.stands else beat_at}
    turn_over = quintic((f - 1) / (n - 4))                          # the trunk passes from one movement to the other
    for g, w in ((a, 1 - turn_over), (b, turn_over)):
        at = clock[id(g)] % 1.0
        for bone, r in g.rot.items():
            c.add(bone, *(r(at) * w[:, None]).T)
        c.move += g.move(at) * w[:, None]
    walkers = [g for g in (a, b) if not g.stands]
    swings = []
    for key, pairs in contacts.items():
        now = {'ball': np.zeros((n + 1, 3)), 'pitch': np.zeros(n + 1), 'fold': np.zeros(n + 1)}
        down, stays = np.zeros(n + 1, bool), []                     # stays: (from, to, on the ground)
        for (on, off), spot in zip(pairs, spots[key]):
            here = (f >= on - 1e-6) & (f < off - 1e-6)
            down |= here
            now['ball'][here, :2] = spot
            stays.append((on, off, True))
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[key], spots[key][1:]):
            stays.append((off, on, False))
            if on <= 0 or off >= n + 9:
                continue
            u, mid = np.clip((f - off) / (on - off), 0, 1), np.clip(0.5 * (off + on) / n, 0, 1)
            lift, roll = (walkers[0].lift + (walkers[-1].lift - walkers[0].lift) * mid, walkers[0].roll + (walkers[-1].roll - walkers[0].roll) * mid)
            g = walkers[-1] if mid > 0.5 else walkers[0]
            amp = 1.0 if off < 0 or on > n else float(np.clip(0.30 + 0.85 * np.linalg.norm(r - p) / (g.speed * g.seconds), 0.42, 1.0))
            air = (f >= off - 1e-6) & (f < on - 1e-6)
            now['ball'][air, :2] = (p + np.outer(fade(u), r - p))[air]
            now['ball'][:, 2] += np.where(air, amp * lift * np.sin(np.pi * u ** 0.85) ** 1.5, 0)
            before = 0.38 * g.duty * g.seconds * FPS                 # the paw rolls off before it lifts
            before = min(before, 0.9 * off) if a.stands and off > 0 else before
            now['pitch'] += np.where(air, amp * roll * q.keys(u, (0.0, 1.0), (0.3, 1.9), (0.85, -0.2), (1.0, 0.0)),
                                     np.where((f < off) & (f >= off - before), amp * roll * q.keys((f - off + before) / before, (0, 0), (1, 1)), 0))
            now['fold'] += np.where(air, amp * np.sin(np.pi * u) ** 2, 0)
            if on <= n:
                c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(np.ceil(on - 1e-6))})
            if off > 0:
                swings.append((key, off, on, amp))
        now['ball'][:, 1] += c.travel / 100
        for on, off, ground in stays:                              # what a paw is doing when the clip begins or ends, the loop does
            for g, at, w in ((a, (entry + f) / a.clip.frames, 1 - quintic(f / off if 0 < off < np.inf else f * 0)),
                             (b, (f - n) / b.clip.frames, quintic((f - max(on, 0)) / (n - max(on, 0))) if on < n else f * 0 + 1)):
                if g.stands or not (on <= 0 < off if g is a else on <= n < off):
                    continue
                here = (f >= on - 1e-6) & (f < off - 1e-6)
                for k in now if not ground else ('pitch',):
                    gap = (g.leg[(k, key)](at % 1.0) - now[k]) * (w[:, None] if k == 'ball' else w)
                    now[k][here] += gap[here]
        c.ball[key], c.pitch[key], c.fold[key], c.planted[key] = now['ball'], now['pitch'], now['fold'], down
    c.joins = {'start': (a.clip.name, entry), 'end': (b.clip.name, 0)}
    c.facts['passage'] = {'from_cm_s': a.clip.speed, 'to_cm_s': b.clip.speed, 'acceleration_cm_s2': round(100 * push, 1),
                          'settled_frame': round(abs(b.speed - a.speed) / push * FPS, 2)}
    if layers:
        layers(c, f, a, b, swings, abs(b.speed - a.speed) / push * FPS)
    lower(c)
    q.follow_through(c, ends=(0.22, 0.30))
    return c


def bends(f, *points):
    """q.flow through the points that come after one another and before the last one: a short clip loses the late ones."""
    kept = [points[0]]
    for p in points[1:-1]:
        if kept[-1][0] + 1 < p[0] < points[-1][0] - 2:
            kept.append(p)
    return q.flow(f, *kept, points[-1])


def weight(c, f, a, b, swings, settled):
    """What the trunk does with its mass, on top of the two movements; nothing of it is left on the first and last frame."""
    s, h, n = c.skeleton, c.skeleton.height, c.frames
    push = min(1.3, c.facts['passage']['acceleration_cm_s2'] / 444.0)
    F = lambda *p: bends(f, (0, 0), *p, (n, 0))
    gains = b.speed > a.speed
    inside = np.sin(0.5 * np.pi * np.clip(np.minimum(f, n - f) / 6, 0, 1)) ** 2
    slow = np.clip(1.5 - 0.9 * max(a.speed, b.speed) / 1.3, 0, 1) if not (a.stands or b.stands) else 1.0 if max(a.speed, b.speed) < 2 else 0.35
    side = np.zeros(n + 1)
    for key, off, on, amp in swings:                               # off the paw that is about to lift, onto the ones that stand
        w = np.sin(np.pi * np.clip((f - off + 8) / (on - off + 12), 0, 1)) ** 2
        side -= s.legs[key]['side'] * w * (1 if key[0] == 'front' else 0.8)
        if key[0] == 'front':
            c.add('scapula_' + key[1], x=-5 * amp * w * inside)
    side = np.clip(smooth(side, 2), -1.2, 1.2) * inside * slow
    c.move[:, 0] += 0.017 * h * side
    c.add('pelvis', y=1.8 * side, z=1.0 * side)
    c.add('chest', y=-1.4 * side)
    c.add('head', y=-1.6 * smooth(side, 3) * inside)
    if a.stands:                                                   # gathered over the hind legs, then thrown forward
        first = min(off for _, off, _, _ in swings)
        load = F((0.9 * first, 1), (first + 0.45 * settled, 0.10), (first + 0.75 * settled, 0))
        drive = F((0.6 * first, 0), (first + 0.40 * settled, 1), (settled, 0.55), (0.5 * (settled + n), 0.1))
        c.move += h * push * np.stack([0 * f, 0.022 * load - 0.012 * drive, -0.026 * load - 0.006 * drive], -1)
        c.add('pelvis', x=push * (3.0 * load - 4.0 * drive))
        c.add('spine_01', x=push * (2.0 * load - 1.5 * drive))
        c.add('spine_02', x=push * (-2.0 * load + 1.0 * drive))
        c.add('neck', x=push * (6.0 * load + 5.0 * drive))
        c.add('head', x=push * (-7.0 * load + 0.5 * drive))
        c.add('jaw', x=push * 5.0 * load)
    elif b.stands:                                                 # the chest dips over the forelegs, comes back past the middle, rests
        brake = F((0.40 * settled, 1), (0.92 * settled, 0.90), (settled + 7, -0.42), (settled + 15, 0.10))
        after = np.interp(f - 2.5, f, brake)                       # the head follows the trunk
        c.move += h * push * np.stack([0 * f, -0.020 * brake, -0.017 * np.maximum(brake, 0)], -1)
        c.add('pelvis', x=push * 5.0 * brake)
        c.add('spine_02', x=push * -2.0 * brake)
        c.add('chest', x=push * 1.5 * brake)
        c.add('neck', x=push * -8.0 * after * inside)
        c.add('head', x=push * (5.0 * np.interp(f - 4, f, brake) - 1.0 * brake) * inside)
        c.add('jaw', x=push * 3.0 * np.maximum(after, 0) * inside)
    else:
        lean = F((0.45 * settled, 1), (0.95 * settled, 0.5)) * (1 if gains else -1)
        c.move += h * push * np.stack([0 * f, -0.010 * lean, -0.012 * np.abs(lean)], -1)
        c.add('pelvis', x=push * -3.0 * lean)
        c.add('spine_02', x=push * 1.5 * lean)
        c.add('neck', x=push * (4.0 * np.interp(f - 2, f, lean)) * inside)
        c.add('head', x=push * -1.5 * lean)


def lower(c, wide=4, rounds=5):
    """Bring the body down where a standing paw is out of the reach of its leg, in one slow bend around the place."""
    f = np.arange(c.frames + 1)
    inside = np.sin(0.5 * np.pi * np.clip(np.minimum(f, c.frames - f) / 4, 0, 1)) ** 2
    for _ in range(rounds):
        q.evaluate(c)
        lack = np.max([np.where(c.planted[k], c.short[k], 0) for k in c.skeleton.legs], axis=0)
        if lack.max() < 1e-4:
            break
        c.move[:, 2] -= 1.4 * smooth((np.exp(-0.5 * ((f[:, None] - f[None]) / wide) ** 2) * lack[None]).max(1), 2) * inside


WALK_PUSH, RUN_PUSH = 1.86, 4.44                                   # m/s2: what the character movement is given, to and from each


def start(s, kind):
    """From the idle into a gait. Longer legs keep two paws on the ground only with quicker first steps, lifted sooner."""
    g = gaits(s)
    push = {'walk': WALK_PUSH, 'run': RUN_PUSH}[kind]
    tried = ((0.3, 5), (0.4, 4), (0.5, 4), (0.5, 3)) if kind == 'walk' else ((0.10, 5),)
    for quick, wake in tried:
        try:
            return passage(s, f'{kind}_start', g['idle'], g[kind], push, range(26, 48), quick=quick, layers=weight, wake=wake)
        except ValueError:
            if (quick, wake) == tried[-1]:
                raise


def entries(frames):
    """The frames of a loop a passage can take over from: one each quarter, a frame after the footfalls."""
    return [int(round(frames * k / ENTRIES)) + 1 for k in range(ENTRIES)]


def suffix(k):
    return f'_{k + 1}' if k else ''


def stop(s, kind, k):
    g = gaits(s)
    push = {'walk': WALK_PUSH, 'run': RUN_PUSH}[kind]
    entry = entries(g[kind].clip.frames)[k]
    return passage(s, f'{kind}_stop{suffix(k)}', g[kind], g['idle'], push, range(28, 60), entry, quick=0.0 if kind == 'walk' else -0.10, layers=weight)


def change(s, a, b, k):
    g = gaits(s)
    entry = entries(g[a].clip.frames)[k]
    return passage(s, f'{a}_to_{b}{suffix(k)}', g[a], g[b], RUN_PUSH, range(22, 46), entry, layers=weight)


PASSAGES = [(start, 'walk'), (start, 'run'), *((stop, kind, k) for kind in ('walk', 'run') for k in range(ENTRIES)),
            *((change, a, b, k) for a, b in (('walk', 'run'), ('run', 'walk')) for k in range(ENTRIES))]
