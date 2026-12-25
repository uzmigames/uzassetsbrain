"""The passages between standing, walking and running of a hexapod with a pressure sac. Added to the set by hexapod_clips.parts; same conventions.

walk_start, run_start                from the idle to the first frame of the loop.
walk_stop, _2, _3, _4 and run_stop.. from the loop to the idle, one for each quarter of the loop.
walk_to_run.. and run_to_walk..      the change of gait. Both gaits are the same alternating tripod, so the legs only change
                                     their beat, their stride and the share of it they stand.

The method is that of chain_quadruped_passages.py (its ride, beat and footfalls are used as they are): the actor gains or
loses speed at a constant rate from the first frame, one phase runs through the clip, every claw stands on its place in the
world from its landing to its next lift, and the body passes from one movement to the other over its own weight. Two things
are this body's own: a leg is as long as from the root of its femur to the tip of its claw, and the sac is a bag of fluid,
so it is run as such from two seconds before the passage to two seconds after it (fluid): it stays behind when the body
goes and swings forward when the body stops. Where a passage meets a loop it has that loop's pose and speed."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import CubicSpline

try:
    from . import chain_quadruped_passages as ps, hexapod_clips as hc
except ImportError:
    import chain_quadruped_passages as ps
    import hexapod_clips as hc

FPS, quintic, smooth = hc.FPS, ps.quintic, ps.smooth
WALK_PUSH, RUN_PUSH = 1.80, 3.60                                     # m/s2 the actor gains and loses, to and from each gait
PAST = 50                                                            # frames of the loops around a passage in which the sac is run
SPENT = 0.97                                                         # of the reach a leg has in the two gaits: one that trails farther lifts
AROUND = 0.030                                                       # metres
LANDING = 2.0                                                        # frames: a claw this near to its landing lands where the loop has it
PLAIN, SIDED = ('move', 'shift', 'lift', 'bag'), ('tip', 'claw', 'knee')


class Loop:
    """A loop as a passage reads it: its curves over the clock 0..1. order: the start of each contact; step: its lift, m."""

    def __init__(self, clip, duty=1.0, step=0.0):
        s = clip.skeleton
        self.clip, self.name, self.frames = clip, clip.name, clip.frames
        self.seconds, self.speed, self.stands = clip.frames / FPS, clip.speed / 100, clip.gait is None
        self.order, self.duty, self.step = None if self.stands else hc.TRIPOD, duty, step
        at = np.arange(clip.frames + 1) / clip.frames
        curve = lambda v: CubicSpline(at, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic')
        self.rot = {b: curve(r) for b, r in clip.rot.items()}
        self.plain = {k: curve(getattr(clip, k)) for k in PLAIN}
        self.leg = {(k, key): curve(getattr(clip, k).get(key, np.zeros(clip.frames + 1))) for k in SIDED for key in s.legs}
        own = hc.Clip('_', clip.frames, True, s, rot=clip.rot)         # what the bag does in the steady loop
        own.move = clip.move.copy()
        hc.jelly(own)
        self.fluid = {k: curve(getattr(own, k)) for k in ('bag', 'shift', 'lift')}

    def under(self, key):
        """Where the claw stands at the middle of its contact, metres from its rest place (left, back)."""
        return self.leg['tip', key]((self.order[key] + self.duty / 2) % 1.0)[:2]


_loops = {}


def loop(s, name):
    """The loop as the set delivers it: with the legs clear of the head and the sac."""
    if (id(s), name) not in _loops:
        c = getattr(hc, name)(s)
        hc.cleared(c)
        _loops[id(s), name] = Loop(c, *hc.GAITS[name][1:]) if name in hc.GAITS else Loop(c)
    return _loops[id(s), name]


# ---- the feet ----------------------------------------------------------------------------------------------------

def far(s, key, spot, gone, drop):
    """Metres from the root of the femur to a claw at spot under a body that has gone so far and stands lower by drop."""
    leg = s.legs[key]
    return np.linalg.norm(leg['tip'] + [spot[0], spot[1] + gone, drop] - s.head[leg['ids'][1]])


_reach = {}


def reached(s, key, spot, gone, drop):
    """That, as a share of the farthest the leg goes in the walk and the run (its hip turns with it, so a rear leg goes farther
    than it is long), or of its own length where neither gait stretches it."""
    if (id(s), key) not in _reach:
        most = [0.985 * s.legs[key]['length']]
        for g in (loop(s, 'walk'), loop(s, 'run')):
            half = g.speed * g.seconds * g.duty / 2
            most += [far(s, key, g.under(key), way, -g.plain['move'](0.0)[2]) for way in (-half, half)]
        _reach[id(s), key] = max(most)
    return far(s, key, spot, gone, drop) / _reach[id(s), key]


def places(s, a, b, contacts, way, n, entry):
    """Where each contact stands: metres from the rest place of the claw, on the ground of frame 0 (toward -Y as it goes)."""
    out, walkers = {}, [g for g in (a, b) if not g.stands]
    for key, pairs in contacts.items():
        spots = []
        for on, off in pairs:
            if a.stands and on == -np.inf:
                spot = a.leg['tip', key](0.0)[:2]
            elif b.stands and off == np.inf:
                spot = b.leg['tip', key](0.0)[:2] - [0.0, way(n / FPS)]
            elif not a.stands and on <= LANDING and off > 0:
                on = max(on, 0.0)
                spot = a.leg['tip', key](((entry + on) / a.frames + 1e-6) % 1.0)[:2] - [0.0, a.speed * on / FPS]
            elif not b.stands and on <= n < off:
                spot = b.leg['tip', key](0.0)[:2] - [0.0, way(n / FPS)]
            else:
                middle = 0.5 * (on + off)
                w = quintic(middle / n)
                spot = walkers[0].under(key) * (1 - w) + walkers[-1].under(key) * w - [0.0, way(middle / FPS)]
            spots.append(np.asarray(spot, float))
        out[key] = spots
    return out


def spent(s, contacts, spots, way, drop, n, least=3.0):
    """Lift a claw as soon as its leg is spent: a body that gains speed leaves it behind before the beat says so."""
    out = {key: list(pairs) for key, pairs in contacts.items()}
    for key, pairs in contacts.items():
        for i, ((on, off), spot) in enumerate(zip(pairs, spots[key])):
            if off <= 1.5 or on >= n or off > n:
                continue
            at = np.arange(max(on + least, 1.5), min(off, n - 1.0), 0.05)
            late = [k for k in at if spot[1] + way(k / FPS) > 0 and reached(s, key, spot, way(k / FPS), drop) > SPENT]
            if late:
                out[key][i] = (on, late[0])
    return out


def strain(s, contacts, spots, way, drop, n):
    """The largest share of its length a leg needs, at both ends of each contact."""
    if any(on <= LANDING and off >= n for pairs in contacts.values() for on, off in pairs):
        return np.inf                                                  # a claw that never steps cannot stand where both loops have it
    return max(reached(s, key, spot, way(at / FPS), drop) for key, pairs in contacts.items()
               for pair, spot in zip(pairs, spots[key]) for at in pair if 0 <= at <= n)


def tracks(contacts, spots, n):
    """leg -> (samples, 2) metres from its rest place on the ground of frame 0, every half frame."""
    f, out = np.arange(0, n + 0.25, 0.5), {}
    for key, pairs in contacts.items():
        at = np.zeros((len(f), 2))
        for (on, off), spot in zip(pairs, spots[key]):
            at[(f >= on) & (f < off)] = spot
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[key], spots[key][1:]):
            air = (f >= off) & (f < on)
            at[air] = p + np.outer(ps.fade((f[air] - off) / (on - off)), r - p)
        out[key] = at
    return out


def apart(s, tips):
    """(front or middle leg, side) -> the least distance of its claw to the one behind it, metres."""
    place = lambda w, side: s.legs[w, side]['tip'][:2] + tips[w, side][:, :2]
    return {(w, side): np.linalg.norm(place(w, side) - place(v, side), axis=1).min() for w, v in (('front', 'middle'), ('middle', 'rear')) for side in 'lr'}


def crowded(s, contacts, spots, n):
    """How near two legs of a side come to each other, as a share of the least distance they have in the walk and the run."""
    if (id(s), 'apart') not in _reach:
        loops = [apart(s, loop(s, g).clip.tip) for g in ('walk', 'run')]
        _reach[id(s), 'apart'] = {k: min(x[k] for x in loops) for k in loops[0]}
    least = _reach[id(s), 'apart']
    return min(v / least[k] for k, v in apart(s, tracks(contacts, spots, n)).items())


def passage(s, name, a, b, push, frames, entry=0, quick=(0.0,), wake=3.0):
    """One passage from loop a, left at its frame entry, to frame 0 of loop b. push: m/s2; frames: the lengths tried; quick:
    how much faster than the gait the first steps may be. Of all lengths and beats the best one is built: no leg at its end,
    no hurried beat, no short swing, no step longer than the stride, no leg in the way of its
    neighbour, then the shortest."""
    way, ramp = ps.ride(a, b, push)
    steady = [1 / g.seconds / FPS for g in (a, b) if not g.stands]
    stride = max(g.speed * g.seconds for g in (a, b))
    drop, floor = max(-g.plain['move'](0.0)[2] for g in (a, b)), 1 if 'run' in (a.name, b.name) else 3
    best = None
    for n in frames:
        if ramp * FPS > n - (12 if b.stands else 3):
            continue
        for more, fast_first in [(m, 0.0) for m in (0, 1, -1)] if not (a.stands or b.stands) else [(0, v) for v in quick]:
            first = None if a.stands else entry / a.frames
            last = None if b.stands else 0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)) + more
            f, phase, rate = ps.beat(a, b, n, first, last, fast_first)
            slow, fast = rate.min() / min(steady), rate.max() / max(steady) - max(fast_first, 0)
            if slow < 0.80 or fast > 1.25:
                continue
            for quiet in np.arange(0.5, 1.75, 0.05) if b.stands else (None,):
                contacts = asked = ps.footfalls(a, b, f, phase, n, None if quiet is None else first + quiet, wake)
                spots = places(s, a, b, contacts, way, n, entry)
                for _ in range(4 if b.speed > a.speed else 0):         # a shorter contact has its middle, and its place, earlier
                    contacts = spent(s, asked, spots, way, drop, n)
                    spots = places(s, a, b, contacts, way, n, entry)
                worst = strain(s, contacts, spots, way, drop, n)
                swing = min([on - off for p in contacts.values() for (_, off), (on, _) in zip(p, p[1:]) if on > 0 and off < n], default=9)
                if worst > 1.0 or swing < 3.6 or ps.support(contacts, n) < floor or b.stands and max(p[-1][0] for p in contacts.values()) > n - 7:
                    continue
                near = crowded(s, contacts, spots, n)
                if near < 0.90:
                    continue
                longest = max(np.linalg.norm(r - p) for key, pairs in contacts.items() for (_, off), p, r in zip(pairs, spots[key], spots[key][1:]) if 0 < off < n)
                first_lift = min(off for pairs in contacts.values() for _, off in pairs if off > 0) if a.stands else 0
                cost = (n + 300 * max(0, worst - 0.97) + 60 * max(0, fast - 1.10) + 60 * max(0, 0.92 - slow) + 6 * max(0, 4.6 - swing) + 8 * abs(fast_first)
                        + 80 * max(0, 1.0 - near) + 60 * max(0, longest / stride - 1.02) + 3 * max(0, first_lift - wake - 1))
                if best is None or cost < best[0]:
                    best = cost, n, f, phase, contacts, spots
    if best is None:
        raise ValueError(f'{name}: no footfalls let the legs follow {push} m/s2 in {frames}')
    return build(s, name, a, b, push, *best[1:], way, entry)


# ---- the clip ----------------------------------------------------------------------------------------------------

def trunk(c, f, n, a, b, clock, w, only=None):
    """Body and sac of the two movements, the first one passing into the second by w (0..1 per sample)."""
    for g, share in ((a, 1 - w), (b, w)):
        at = clock(g, f) % 1.0
        for bone, r in g.rot.items():
            c.add(bone, *(r(at) * share[:, None]).T)
        for k in only or PLAIN:
            getattr(c, k)[:] += g.plain[k](at) * share.reshape(-1, *[1] * (getattr(c, k).ndim - 1))


def build(s, name, a, b, push, n, fine, phase, contacts, spots, way, entry):
    c = hc.Clip(name, n, False, s)
    f, settled = c.f, abs(b.speed - a.speed) / push * FPS
    c.travel = 100 * way(f / FPS)

    def clock(g, f):
        beat = np.interp(f, fine, phase)
        return beat if not g.stands else f / g.frames if g is a else (f - n) / g.frames
    over = lambda f: quintic((f - 1) / (n - 4))                         # the body passes from one movement to the other
    trunk(c, f, n, a, b, clock, over(f))
    for key in s.legs:
        c.knee[key] = sum(g.leg['knee', key](clock(g, f) % 1.0) * w for g, w in ((a, 1 - over(f)), (b, over(f))))
    swings = feet(c, a, b, contacts, spots, entry)
    c.joins = {'start': (a.name, entry), 'end': (b.name, 0)}
    c.facts['passage'] = {'from_cm_s': a.clip.speed, 'to_cm_s': b.clip.speed, 'acceleration_cm_s2': round(100 * push, 1),
                          'settled_frame': round(settled, 2)}
    weight(c, a, b, swings, settled)
    lower(c)
    fluid(c, a, b, clock, over, way)
    hc.clear_ground(c)
    return c


def feet(c, a, b, contacts, spots, entry):
    """The claws from place to place, as gait() of hexapod_clips swings them. Returns the swings (leg, off, on, size)."""
    s, f, n = c.skeleton, c.f, c.frames
    walkers, swings = [g for g in (a, b) if not g.stands], []
    for key, pairs in contacts.items():
        tip, claw, down, stays = np.zeros((n + 1, 3)), np.zeros(n + 1), np.zeros(n + 1, bool), []
        for (on, off), spot in zip(pairs, spots[key]):
            here = (f >= on - 1e-6) & (f < off - 1e-6)
            down |= here
            tip[here, :2] = spot
        for (_, off), (on, _), p, r in zip(pairs, pairs[1:], spots[key], spots[key][1:]):
            if on <= 0 or off >= n + 9:
                continue
            stays.append((off, on))
            u, middle = np.clip((f - off) / (on - off), 0, 1), np.clip(0.5 * (off + on) / n, 0, 1)
            lift, g = walkers[0].step + (walkers[-1].step - walkers[0].step) * middle, walkers[-1] if middle > 0.5 else walkers[0]
            size = 1.0 if off < 0 or on > n else float(np.clip(0.28 + 0.85 * np.linalg.norm(r - p) / (g.speed * g.seconds), 0.30, 1.0))
            air = (f >= off - 1e-6) & (f < on - 1e-6)
            tip[air, :2] = (p + np.outer(ps.fade(u), r - p))[air]
            if key[0] == 'rear' and a.stands and off > 0 and on < n:   # the bag hangs over this knee: a step from the stand goes round it
                tip[air, :2] += np.outer(AROUND * np.sin(np.pi * u[air]) ** 2, s.legs[key]['out'][:2])
            tip[:, 2] += np.where(air, size * lift * np.sin(np.pi * u ** 0.8) ** 1.3, 0)
            claw += np.where(air, size * (-22 * np.sin(np.pi * u) * (1 - u) + 16 * np.sin(np.pi * u) * u), 0)
            if on <= n:
                c.mark(f'footstep_{key[0]}_{key[1]}', np.ceil(on - 1e-6))
            if off > 0:
                swings.append((key, off, on, size))
        tip[:, 1] += c.travel / 100
        for off, on in stays:                                          # a claw in the air when the clip begins or ends is the loop's
            for g, at, w in ((a, (entry + f) / a.frames, 1 - quintic(f / on)), (b, (f - n) / b.frames, quintic((f - off) / max(n - off, 1e-6)))):
                if g.stands or not (off <= 0 < on if g is a else off <= n < on):
                    continue
                here = (f >= off - 1e-6) & (f < on - 1e-6)
                tip[here] += ((g.leg['tip', key](at % 1.0) - tip) * w[:, None])[here]
                claw[here] += ((g.leg['claw', key](at % 1.0) - claw) * w)[here]
        c.tip[key], c.claw[key], c.planted[key] = tip, claw, down
    return swings


def weight(c, a, b, swings, settled):
    """What the body does with its mass on top of the two movements; nothing of it is left on the first and last frame. A
    tick is low and wide: it sinks and pitches, it hardly sways."""
    n, f = c.frames, c.f
    hard = min(1.2, c.facts['passage']['acceleration_cm_s2'] / 100 / RUN_PUSH) ** 0.6
    F = lambda *p: ps.bends(f, (0, 0), *p, (n, 0))
    inside = np.sin(0.5 * np.pi * np.clip(np.minimum(f, n - f) / 6, 0, 1)) ** 2
    late = lambda v, k: np.interp(f - k, f, v)
    if a.stands or b.stands:                                           # off the tripod that lifts, onto the one that stands
        side = np.zeros(n + 1)
        for key, off, on, size in swings:
            side -= c.skeleton.legs[key]['side'] * size * np.sin(np.pi * np.clip((f - off + 5) / (on - off + 8), 0, 1)) ** 2
        side = np.clip(smooth(side, 2), -1.2, 1.2) * inside
        c.move[:, 0] += 0.006 * side
        c.add('pelvis', y=1.6 * side, z=1.2 * side)
        c.add('head', y=-1.8 * late(side, 2) * inside)
    if a.stands:                                                       # it gathers over the rear legs, then throws itself forward
        first = min(off for _, off, _, _ in swings)
        load = F((0.9 * first + 1, 1), (first + 0.5 * settled, 0.15), (first + 0.8 * settled, 0))
        drive = F((0.7 * first, 0), (first + 0.45 * settled, 1), (settled + 2, 0.5), (0.5 * (settled + n), 0.1))
        c.move += hard * np.stack([0 * f, 0.013 * load - 0.010 * drive, -0.010 * load - 0.003 * drive], -1)
        c.add('pelvis', x=hard * (-4.0 * load + 3.0 * drive))
        c.add('chest', x=hard * (-2.0 * load + 1.0 * drive))
        c.add('neck', x=hard * (-7.0 * load - 2.0 * drive))
        c.add('head', x=hard * (-5.0 * load + 1.0 * drive))
        hc.hooks(c, hard * (12.0 * load + 5.0 * drive))
    elif b.stands:                                                     # the front legs catch it, it dips, comes back past the middle, rests
        brake = F((0.45 * settled, 1), (0.95 * settled, 0.85), (settled + 6, -0.40), (settled + 13, 0.10))
        after = late(brake, 2) * inside
        c.move += hard * np.stack([0 * f, -0.014 * brake, -0.013 * np.maximum(brake, 0)], -1)
        c.add('pelvis', x=hard * 4.5 * brake)
        c.add('chest', x=hard * 1.5 * brake)
        c.add('neck', x=hard * -9.0 * after)
        c.add('head', x=hard * -4.0 * late(brake, 3) * inside)
        hc.hooks(c, hard * 10.0 * np.maximum(after, 0))
    else:
        lean = F((0.5 * settled, 1), (settled, 0.5)) * (1 if b.speed > a.speed else -1)
        c.move += hard * np.stack([0 * f, -0.008 * lean, -0.008 * np.abs(lean)], -1)
        c.add('pelvis', x=hard * (2.0 if b.speed > a.speed else 3.5) * lean)
        c.add('neck', x=hard * -5.0 * late(lean, 2) * inside)
        c.add('head', x=hard * -2.5 * late(lean, 3) * inside)
        hc.hooks(c, hard * 8.0 * np.abs(lean))


def lower(c, wide=4, rounds=5):
    """Bring the body down where a standing claw is out of the reach of its leg, in one slow bend around the place."""
    f, s = c.f, c.skeleton
    inside = np.sin(0.5 * np.pi * np.clip(np.minimum(f, c.frames - f) / 4, 0, 1)) ** 2
    for _ in range(rounds):
        _, G, H, _ = hc.evaluate(c)
        lack = np.max([np.linalg.norm(s.legs[k]['tip'] + c.tip[k] - tip, axis=1) * c.planted[k] for k, tip in hc.tips_of(s, G, H).items()], axis=0)
        if lack.max() < 3e-4:
            break
        c.move[:, 2] -= 1.6 * smooth((np.exp(-0.5 * ((f[:, None] - f[None]) / wide) ** 2) * lack[None]).max(1), 2) * inside


def fluid(c, a, b, clock, over, way):
    """The sac of the passage: the two loops' own, passing over, and on top what the change of speed throws into it. The bag
    is run through the loop before, the passage and the loop after it in one piece."""
    s, n = c.skeleton, c.frames
    x = hc.Clip('_', n + 2 * PAST, False, s)
    f = x.f - PAST
    trunk(x, f, n, a, b, clock, over(f), only=('move',))
    here = slice(PAST, PAST + n + 1)
    for bone, r in c.rot.items():
        x.rot.setdefault(bone, np.zeros((n + 2 * PAST + 1, 3)))[here] = r
    x.move[here] = c.move
    x.travel = 100 * way(f / FPS)
    hc.jelly(x, ends=(0.0, 0.0))
    env = 1 - quintic((c.f - (n - 9)) / 9)
    for k in ('bag', 'shift', 'lift'):
        steady = sum(g.fluid[k](clock(g, c.f) % 1.0) * w.reshape(-1, *[1] * (getattr(c, k).ndim - 1)) for g, w in ((a, 1 - over(c.f)), (b, over(c.f))))
        extra = getattr(x, k)[here] - steady
        extra = extra - np.multiply.outer(1 - quintic(c.f / 6), extra[0])  # the loop as the set has it was run until it repeats
        getattr(c, k)[:] += extra * env.reshape(-1, *[1] * (extra.ndim - 1))
    c.lift = np.maximum(c.lift, 0)


# ---- the set -----------------------------------------------------------------------------------------------------

PUSH = {'walk': WALK_PUSH, 'run': RUN_PUSH}


def start(s, name, kind):
    return passage(s, name, loop(s, 'idle'), loop(s, kind), PUSH[kind], range(16, 40), quick=(0.0, 0.1, 0.2, 0.3, 0.4), wake=3.0 if kind == 'walk' else 2.0)


def stop(s, name, kind, k):
    g = loop(s, kind)
    return passage(s, name, g, loop(s, 'idle'), PUSH[kind], range(22, 48), ps.entries(g.frames)[k], quick=(0.0, -0.1, 0.1))


def change(s, name, a, b, k):
    a, b = loop(s, a), loop(s, b)
    return passage(s, name, a, b, RUN_PUSH, range(14, 36), ps.entries(a.frames)[k])


PASSAGES = [(start, 'walk_start', 'walk'), (start, 'run_start', 'run'),
            *((stop, f'{kind}_stop{ps.suffix(k)}', kind, k) for kind in ('walk', 'run') for k in range(ps.ENTRIES)),
            *((change, f'{a}_to_{b}{ps.suffix(k)}', a, b, k) for a, b in (('walk', 'run'), ('run', 'walk')) for k in range(ps.ENTRIES))]
