"""Animation set of a legless creature with a ringed body, a jaw and hooks round the tail (the rig of serpent_rig_stage.py).
System python: numpy + scipy. No Blender; the Blender side is chain_quadruped_anim_blender.py, the stage tool
hexapod_anim_stage.py --body serpent.

Every clip is authored here from the measured skeleton; no outside clip is used. The body is one line of rings on the
ground. A clip says, per sample, how high every groove is lifted off its place (lift), where every ring points (yaw, roll),
how long it is (lam, a share of its rest length: the soft body really shortens and stretches, by moving the joints; nothing
is scaled) and where the hub ring is; the pitch follows from the lift, so what is not lifted lies on the ground. In the air
the pitch is given instead. Creature toward -Y, its left +X, up +Z; yaw positive to its left, pitch positive head up.
  crawl    a wave runs from the tail to the head; a ring is still on the ground until the wave lifts it and sets it down one
           stride ahead. The body arches over the wave as a caterpillar's does.
  slither  the fast gait: the whole body follows the track its head draws, so no ring ever slides sideways.
  swim     the same wave, wider toward the tail, in the water: nothing holds it to the ground.
  falls    the blow is authored, then the body has only weight, momentum, friction and dying muscles (Body), simulated and baked.
Locomotion is in place; travel_cm is the way the game moves the actor in a clip that travels."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.sparse import csr_matrix

try:
    from . import chain_quadruped_clips as q, motion_continuity
    from .clip_pool import clip_pool
except ImportError:
    import chain_quadruped_clips as q
    import motion_continuity
    from clip_pool import clip_pool

FPS = 30
turn, keys, flow, bump, skin, ring_down = q.turn, q.keys, q.flow, q.bump, q.skin, q.ring
TAU = 2 * np.pi
AIR = 0.215                              # metres the hub is raised in the air, so that the lowest point is at the root
WATER = 0.17                             # metres of the water surface over the root: the back and the head break it
STRIDE, CRAWL_S = 0.110, 0.50            # metres and seconds of one crawl wave
WAVE, SWEEP, SLITHER_S = 0.86, 33.0, 0.60  # metres of track, degrees and seconds of one slither wave
TIMES = {'idle': (2.0, 6.5), 'stretch': (2.0, 6.5), 'knockdown': (1.5, 4.0), 'attack': (0.8, 2.6), 'flinch': (0.3, 0.6), 'hit': (0.5, 1.0), 'death': (1.0, 4.5), 'death_start': (0.3, 1.0),
         'spawn': (0.6, 4.0), 'spawn_release': (0.3, 1.5), 'walk': (0.3, 1.5), 'run': (0.3, 1.5), 'turn': (0.4, 1.4), 'jump': (0.4, 1.6),
         'swim': (0.6, 3.0), 'sleep': (1.5, 5.0)}
SPACE = 'space'                          # the clips of one blend space, both going on, the weight passing in 0.25 s
TURN_BLEND_S = 0.4                       # the curled body needs this long to pass between standing and turning on the spot
BLENDS = [*(b for side in ('left', 'right') for b in (                       # changes animbp_graph.py makes between clips that do not join:
              ('idle', f'turn_{side}', TURN_BLEND_S), (f'turn_{side}', 'idle', TURN_BLEND_S),  # from, to, seconds of its Dead Blending
              ('walk', f'walk_turn_{side}', SPACE), (f'walk_turn_{side}', 'walk', SPACE),
              ('run', f'run_turn_{side}', SPACE), (f'run_turn_{side}', 'run', SPACE),
              ('swim_forward', f'swim_turn_{side}', SPACE), (f'swim_turn_{side}', 'swim_forward', SPACE))),
          ('idle', 'walk_backward', 0.3), ('walk_backward', 'idle', 0.3), ('walk_backward', 'walk_start', 0.3),
          ('idle', 'swim_idle', 0.3), ('swim_idle', 'idle', 0.3), ('walk', 'swim_forward', 0.3), ('swim_forward', 'walk', 0.3),
          ('swim_idle', 'swim_forward', SPACE), ('swim_forward', 'swim_idle', SPACE)]


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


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
        g = [self.tail[front[0]], *(self.head[i] for i in front), *(self.tail[i] for i in rear)]
        self.g = np.array(g)                                       # the grooves, head to tail: ring k lies between g[k] and g[k + 1]
        self.d = np.diff(self.g, axis=0)
        self.long = np.linalg.norm(self.d, axis=1)
        self.m = np.r_[0, np.cumsum(self.long)]                    # metres behind the first groove, at the grooves
        self.mc = (self.m[1:] + self.m[:-1]) / 2                   # and at the middle of the rings
        self.s = self.mc / self.m[-1]                              # share of the body, 0 head to 1 tail, per ring
        self.sg = self.m / self.m[-1]
        self.centre = self.head[self.ring[self.hub]]
        self.h, self.j, self.t = self.index['head'], self.index['jaw'], self.index['tail']
        self.hooks = {k: self.index[f'hooks_{k}'] for k in ('top', 'left', 'low', 'right')}
        self.height = float(np.ptp(self.tail[:, 1]))               # the size measures are shares of: the length of the body
        self.mesh = None
        self.radius = np.full(self.n, 0.08)
        if mesh is not None:
            V, T, rows, cols, vals, groups = mesh
            cols = np.array([self.index[g] for g in groups])[cols]
            W = csr_matrix((vals, (rows, cols)), shape=(len(V), len(self.names)))
            V = np.asarray(V, float)
            owner = np.asarray(W.argmax(1)).ravel()
            self.mesh = {'V': V, 'T': np.asarray(T), 'W': W, 'owner': owner}
            self.belly = np.array([V[owner == i, 2].min() for i in self.ring])
            self.radius = np.array([c[2] - b for c, b in zip((self.g[1:] + self.g[:-1]) / 2, self.belly)])
            own = {i: k + 1 for k, i in enumerate(self.ring)}
            own.update({self.h: 0, self.j: 0, self.t: self.n + 1, **{i: self.n + 1 for i in self.hooks.values()}})
            self.seg = np.array([own.get(i, 0) for i in owner])    # 0 the head, 1..n the rings, n + 1 the tail tip
        self.weight = self.radius ** 2 * self.long
        self.weight = self.weight / self.weight.sum()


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
    planted: np.ndarray = None                   # (samples, rings) bool: a crawl holds these still in the world
    pitch: np.ndarray = None                     # (samples, rings + 2) degrees; None: from the lift

    def __post_init__(self):
        s, n = self.skeleton, self.frames + 1
        self.t, self.sec = np.linspace(0, 1, n), np.arange(n) / FPS
        self.yaw, self.roll = np.zeros((n, s.n + 2)), np.zeros((n, s.n + 2))      # 0 the head, 1..n the rings, n + 1 the tail
        self.lift, self.lam = np.zeros((n, s.n + 1)), np.ones((n, s.n))
        self.hub, self.nod = np.zeros((n, 3)), np.zeros(n)                        # hub offset, metres; pitch of the head
        self.wag = np.zeros(n)                                                    # pitch of the tail tip
        self.gape, self.grip = np.zeros(n), np.zeros(n)                           # degrees: the jaw opens, the hooks close
        self.travel = np.zeros(n)                                                 # cm, forward

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame))})


CHANNELS = ('yaw', 'roll', 'lift', 'lam', 'hub', 'nod', 'wag', 'gape', 'grip')


def pitches(c):
    """(samples, rings + 2) pitch in degrees that puts every groove at its lifted height."""
    if c.pitch is not None:
        return c.pitch
    s = c.skeleton
    z = s.g[:, 2] + c.lift
    rise = np.diff(z, axis=1) / (c.lam * np.hypot(s.d[:, 1], s.d[:, 2]))
    ring = -np.degrees(np.arcsin(np.clip(rise, -0.98, 0.98)) - np.arctan2(s.d[:, 2], s.d[:, 1]))
    return np.concatenate([(c.nod + 0.6 * ring[:, 0])[:, None], ring, (c.wag + 0.6 * ring[:, -1])[:, None]], 1)


def frames_of(c):
    p = pitches(c)
    zero = np.zeros_like(p)
    return turn(zero, zero, c.yaw) @ turn(-p, zero, zero) @ turn(zero, c.roll, zero)


def grooves(c, R=None):
    """(samples, rings + 1, 3) grooves, and the hub's centre."""
    s = c.skeleton
    R = frames_of(c) if R is None else R
    step = np.einsum('fkij,kj->fki', R[:, 1:-1], s.d) * c.lam[..., None]
    h = s.hub
    mid = s.centre + c.hub
    if c.pitch is None:
        mid = mid + np.stack([np.zeros(len(mid)), np.zeros(len(mid)), (c.lift[:, h] + c.lift[:, h + 1]) / 2], -1)
    P = np.zeros((len(R), s.n + 1, 3))
    P[:, h] = mid - np.einsum('fij,j->fi', R[:, h + 1], s.centre - s.g[h]) * c.lam[:, h, None]
    for k in range(h - 1, -1, -1):
        P[:, k] = P[:, k + 1] - step[:, k]
    for k in range(h, s.n):
        P[:, k + 1] = P[:, k] + step[:, k]
    return P, mid, R


def evaluate(c):
    """(D, G, H): turns carried by the parent and in the world (samples, bones, 3, 3), joints (samples, bones, 3)."""
    s = c.skeleton
    P, mid, R = grooves(c)
    n, b = len(R), len(s.names)
    G, H = np.broadcast_to(np.eye(3), (n, b, 3, 3)).copy(), np.broadcast_to(s.head, (n, b, 3)).copy()
    for k, i in enumerate(s.ring):
        G[:, i] = R[:, k + 1]
        H[:, i] = mid if k == s.hub else P[:, k + 1] if k < s.hub else P[:, k]
    G[:, s.h] = R[:, 0]
    H[:, s.h] = P[:, 1] + np.einsum('fij,j->fi', R[:, 1], s.head[s.h] - s.g[1]) * c.lam[:, 0, None]
    G[:, s.t], H[:, s.t] = R[:, -1], P[:, -1]
    zero = np.zeros(n)
    G[:, s.j] = G[:, s.h] @ turn(c.gape, zero, zero)
    for name, i in s.hooks.items():
        x, z = {'top': (-1, 0), 'low': (1, 0), 'left': (0, 1), 'right': (0, -1)}[name]
        G[:, i] = G[:, s.t] @ turn(x * c.grip, zero, z * c.grip)
    done = {*s.ring, s.h, s.t}
    for i, p in enumerate(s.parent):
        if p < 0 or i in done:
            continue
        if i != s.j and i not in s.hooks.values():
            G[:, i] = G[:, p]
        H[:, i] = H[:, p] + np.einsum('fij,j->fi', G[:, p], s.head[i] - s.head[p])
    D = G.copy()
    for i, p in enumerate(s.parent):
        if p >= 0:
            D[:, i] = np.swapaxes(G[:, p], -1, -2) @ G[:, i]
    return D, G, H


def place(s, G, H):
    """(samples, bones, 3) translation of every bone in its rest frame carried by the parent: what the keys hold."""
    out = np.zeros_like(H)
    for b, p in enumerate(s.parent):
        if p >= 0:
            out[:, b] = np.einsum('fji,fj->fi', G[:, p], H[:, b] - H[:, p]) - (s.head[b] - s.head[p])
    return np.where(np.abs(out) < 1e-7, 0, out)


def bellies(c, step=1):
    """(samples, rings + 2) the lowest vertex of every part."""
    s = c.skeleton
    _, G, H = evaluate(c)
    at = np.unique(np.r_[np.arange(0, c.frames + 1, step), c.frames])
    low = np.full((len(at), s.n + 2), 9.0)
    for row, f in enumerate(at):
        np.minimum.at(low[row], s.seg, skin(s, G, H, f)[:, 2])
    return np.stack([np.interp(np.arange(c.frames + 1), at, low[:, k]) for k in range(s.n + 2)], 1)


def settle(c, sink=0.004, rounds=4):
    """Raise the grooves wherever the skin of a tilted or rolled ring would go through the ground."""
    wrap = 'wrap' if c.loop else 'nearest'
    for _ in range(rounds):
        need = np.maximum(-sink - bellies(c), 0)
        if need.max() < 0.001:
            break
        up = np.zeros_like(c.lift)
        up[:, 0] = np.maximum(need[:, 0], need[:, 1])
        up[:, 1:-1] = np.maximum(need[:, 1:-2], need[:, 2:-1])
        up[:, -1] = np.maximum(need[:, -2], need[:, -1])
        if 'simulated_from' in c.facts:
            up = gaussian_filter1d(maximum_filter1d(up, 3, axis=1), 1.0, axis=1)       # a groove raised alone would stand the head on end
        k = slice(None, -1) if c.loop else slice(None)
        up[k] = gaussian_filter1d(maximum_filter1d(up[k], 5, axis=0, mode=wrap), 1.2, axis=0, mode=wrap)
        if c.loop:
            up[-1] = up[0]
        if c.facts.get('impact') == 'start':                       # its first pose belongs to the clip before it
            up[0] = 0
        if c.pitch is None:
            c.lift += up
        else:
            c.hub[:, 2] += up.max(1)


def balance(c, x=True, y=True):
    """Put the middle of the weight back over its rest place, once for the whole clip."""
    s = c.skeleton
    P, _, _ = grooves(c)
    mid = ((P[:, 1:] + P[:, :-1]) / 2 * s.weight[:, None]).sum(1)
    rest = ((s.g[1:] + s.g[:-1]) / 2 * s.weight[:, None]).sum(0)
    off = (mid - rest)[:-1 if c.loop else None].mean(0)
    c.hub[:, :2] -= off[:2] * [x, y]


def mix(c, a, b, w):
    """Fill c with a (w = 0) to b (w = 1). w: (samples,), or (samples, rings) to let the change run along the body."""
    s = c.skeleton
    w = np.asarray(w, float)
    ring = w if w.ndim == 2 else np.repeat(w[:, None], s.n, 1)
    seg = np.concatenate([ring[:, :1], ring, ring[:, -1:]], 1)
    groove = np.concatenate([ring[:, :1], (ring[:, 1:] + ring[:, :-1]) / 2, ring[:, -1:]], 1)
    per = {'yaw': seg, 'roll': seg, 'lift': groove, 'lam': ring, 'hub': ring[:, s.hub, None], 'nod': ring[:, 0], 'wag': ring[:, -1], 'gape': ring[:, 0], 'grip': ring[:, -1]}
    for name in CHANNELS:
        x, y = getattr(a, name), getattr(b, name)
        setattr(c, name, x + (y - x) * per[name])
    return c


# ---- the living body ---------------------------------------------------------------------------------------------

def breathe(c, cycles, gain=1.0):
    """Slow waves of the soft body: every ring fattens and thins a little after the one before it."""
    s = c.skeleton
    a = TAU * (cycles * c.t[:, None] - 0.7 * s.s)
    c.lam *= 1 + 0.022 * gain * np.sin(a)
    c.lift += 0.0035 * gain * (1 + np.sin(TAU * (cycles * c.t[:, None] - 0.7 * s.sg))) * soft(1 - s.sg)


def at_ease(c, cycles=2, look=1.0):
    """The idle body: a loose S on the ground, the front third up, the head level, everything a little alive."""
    s = c.skeleton
    seg = np.r_[-0.06, s.s, 1.05]
    w = TAU * c.t[:, None]
    c.yaw += 17 * np.sin(TAU * (0.95 * seg + 0.10)) + 2.2 * np.sin(w - 4.0 * seg) * (0.4 + seg)
    c.yaw[:, 0] = 0.45 * c.yaw[:, 1] + look * 5 * np.sin(w[:, 0] + 0.8)
    front = np.clip(1 - s.sg / 0.34, 0, 1) ** 2
    c.lift += front * (0.060 + 0.007 * np.sin(w + 0.4))
    c.nod += -7 + 2.0 * np.sin(w[:, 0] - 0.5)
    c.roll += 3 * np.sin(w - 3 * seg)
    c.gape += -4.0 + 2.5 * np.sin(cycles * w[:, 0] - 0.6)
    c.grip += 4 + 5 * np.sin(w[:, 0] + 1.7)
    breathe(c, cycles)
    return c


def like(c, frames=None, loop=None, t=None):
    """A scratch clip of the same length."""
    d = Clip('_', c.frames if frames is None else frames, c.loop if loop is None else loop, c.skeleton)
    if t is not None:
        d.t = t
    return d


def resting(c, t=0.0):
    """The idle body through the clip; t: idle time in loops at the samples (the idle goes on under the action)."""
    d = like(c, t=np.broadcast_to(np.asarray(t, float), c.t.shape))
    at_ease(d)
    balance_static(d)
    return d


def balance_static(d):
    """The hub offset of the idle: one constant for every use, measured on the whole idle loop."""
    s = d.skeleton
    if not hasattr(s, 'idle_hub'):
        full = Clip('_', 90, True, s)
        at_ease(full)
        balance(full)
        s.idle_hub = full.hub[0].copy()
    d.hub += s.idle_hub


def idle(s):
    c = Clip('idle', 90, True, s)
    at_ease(c)
    balance_static(c)
    return c


# ---- the crawl ---------------------------------------------------------------------------------------------------

def stepped(p, share):
    """Strides made at phase p: still on the ground, then one stride within the last `share` of the cycle."""
    whole = np.floor(p)
    return whole + soft((p - whole - (1 - share)) / share)


def crawling(c, phase, way=1, rate=0.0, high=0.044, share=0.65):
    """The crawl at phase (samples,), in cycles. way -1: backward, the wave runs from the head to the tail."""
    s = c.skeleton
    lag = 0.94
    lead = s.sg if way > 0 else 1 - s.sg
    p = np.asarray(phase)[:, None] + lag * (lead - 1)
    done = stepped(p, share)
    y = s.g[:, 1] * 1.0 - way * STRIDE * (done - np.asarray(phase)[:, None])
    swing = np.clip((p - np.floor(p) - (1 - share)) / share, 0, 1)
    size = 0.55 + 0.45 * np.sin(np.pi * np.clip(s.sg * 0.86 + 0.10, 0, 1))
    c.lift += high * size * np.sin(np.pi * swing) ** 2
    c.lift += 0.030 * np.clip(1 - s.sg / 0.22, 0, 1) ** 2                    # the head is carried, never dragged
    z = s.g[:, 2] + c.lift
    long = np.hypot(np.diff(y, axis=1), np.diff(z, axis=1)) / np.hypot(s.d[:, 1], s.d[:, 2])
    c.lam *= long
    hub = (y[:, s.hub] + y[:, s.hub + 1]) / 2
    c.hub[:, 1] += hub - s.centre[1]
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += (0.6 if rate else 1.6) * np.sin(TAU * (np.asarray(phase)[:, None] - 0.9 * seg))      # in a turn the arc is the track
    v = STRIDE / CRAWL_S * way
    bend = np.degrees(np.radians(rate) / v) if rate else 0.0                 # the body lies along the arc it crawls
    along = (y[:, 1:] + y[:, :-1]) / 2 - s.centre[1]                         # where every ring is on that arc now, not at rest
    along = np.concatenate([along[:, :1] - s.long[0] / 2 - 0.07, along, along[:, -1:] + 0.03 + s.long[-1] / 2], 1)
    c.yaw -= bend * along
    if rate:
        k, a = np.radians(bend), hub - s.centre[1]
        c.hub[:, 0] += (1 - np.cos(k * a)) / k
        c.hub[:, 1] += np.sin(k * a) / k - a
    c.yaw[:, 0] = 0.6 * c.yaw[:, 0] + 0.4 * c.yaw[:, 1] + 3 * np.sin(TAU * np.asarray(phase) + 1.0) + 0.12 * rate
    c.nod += -5 + 3.5 * np.sin(TAU * np.asarray(phase) + 0.6)
    c.gape += -5 + 2.0 * np.sin(TAU * np.asarray(phase))
    c.grip += 14 * (1 - swing[:, -1]) - 10 * np.sin(np.pi * swing[:, -1]) ** 2     # the hooks hold, let go, hold again
    c.planted = np.repeat((swing[:, 1:] <= 0) & (swing[:, :-1] <= 0), 1, axis=0)
    return c


def crawl(s, name='walk', rate=0.0, way=1, direction='forward'):
    c = Clip(name, int(round(CRAWL_S * FPS)), True, s, speed=way * STRIDE / CRAWL_S * 100, turn_rate=rate, gait='walk', direction=direction)
    crawling(c, c.t, way, rate)
    balance(c)
    return c


# ---- the slither -------------------------------------------------------------------------------------------------

def track(sweep=SWEEP):
    """x, y of the track of one wave over a fine grid of its share, and the share of the way that goes forward."""
    u = np.linspace(-3, 3, 6001)
    a = np.radians(sweep) * np.sin(TAU * u)
    du = u[1] - u[0]
    x = np.r_[0, np.cumsum((np.sin(a)[1:] + np.sin(a)[:-1]) / 2)] * du * WAVE
    y = -np.r_[0, np.cumsum((np.cos(a)[1:] + np.cos(a)[:-1]) / 2)] * du * WAVE
    i = len(u) // 2
    x, y = x - x[i], y - y[i]
    x -= (x[i:i + 1000]).mean()
    return u, x, y, float(np.cos(a)[i:i + 1000].mean())


def slithering(c, phase, rate=0.0, sweep=SWEEP):
    """The slither at phase (samples,), in waves of track the hub has gone through."""
    s = c.skeleton
    phase = np.asarray(phase, float)
    back = np.r_[s.mc[0] - 0.10, s.mc, s.mc[-1] + 0.03] - s.mc[s.hub]       # metres behind the hub
    wave = np.sin(TAU * (phase[:, None] - back / WAVE))
    calm = np.r_[0.30, np.interp(s.s, [0, 0.22], [0.55, 1.0]), 1.12]        # the head looks where it goes
    c.yaw += sweep * calm * wave
    c.roll += -9 * np.cos(TAU * (phase[:, None] - back / WAVE)) * calm
    lift = 0.010 * (1 + np.cos(2 * TAU * (phase[:, None] - (s.m - s.mc[s.hub]) / WAVE)))
    c.lift += lift * (0.4 + 0.6 * soft(s.sg * 3)) + 0.042 * np.clip(1 - s.sg / 0.26, 0, 1) ** 2
    c.lam *= 1 + 0.035 * np.sin(2 * TAU * (phase[:, None] - back[1:-1] / WAVE) + 0.8)
    u, x, y, ahead = track(sweep)
    q_ = phase - np.floor(phase)
    c.hub[:, 0] += np.interp(q_, u, x)
    c.hub[:, 1] += np.interp(q_, u, y) + q_ * WAVE * ahead
    v = WAVE * ahead / SLITHER_S
    if rate:
        bend = np.degrees(np.radians(rate) / v)
        c.yaw += -bend * back
        c.yaw[:, 0] += 0.06 * rate
    c.nod += -9 + 2.5 * np.sin(2 * TAU * phase + 0.3)
    c.gape += 5 + 3 * np.sin(TAU * phase)
    c.grip += -6 + 4 * np.sin(TAU * phase)
    return c


def slither(s, name='run', rate=0.0):
    ahead = track()[3]
    c = Clip(name, int(round(SLITHER_S * FPS)), True, s, speed=WAVE * ahead / SLITHER_S * 100, turn_rate=rate, gait='run',
             direction='forward' if not rate else 'left' if rate > 0 else 'right')
    slithering(c, c.t, rate)
    balance(c)
    return c


def spin(s, side, rate=75.0):
    """turn in place: the front swings ahead and is set down, the middle twists under it, the tail comes round last."""
    sign = 1 if side == 'left' else -1
    c = Clip(f'turn_{side}', 21, True, s, turn_rate=sign * rate, gait='turn', direction=side)
    seg = np.r_[-0.06, s.s, 1.05]
    share, sweep = 0.60, rate * c.frames / FPS
    p = c.t[:, None] - 0.42 * seg
    c.yaw += sign * sweep * (stepped(p, share) - c.t[:, None])
    c.yaw -= c.yaw[:-1].mean(0).mean()
    c.yaw += sign * 26 * (0.42 - seg)                                       # curled toward the turn
    pg = c.t[:, None] - 0.42 * s.sg
    swing = np.clip((pg - np.floor(pg) - (1 - share)) / share, 0, 1)
    ends = np.abs(s.sg - 0.42) / 0.58
    c.lift += 0.050 * soft(ends * 1.3 - 0.15) * np.sin(np.pi * swing) ** 2 + 0.035 * np.clip(1 - s.sg / 0.25, 0, 1) ** 2
    c.lam *= 1 + 0.05 * np.sin(TAU * (c.t[:, None] - s.s))
    c.yaw[:, 0] += sign * 9
    c.roll += sign * 5 * np.sin(TAU * (c.t[:, None] - 0.5 * seg))
    c.nod += -6 + 3 * np.sin(TAU * c.t)
    c.gape += -3 + 3 * np.sin(TAU * c.t + 1)
    c.grip += 8 * np.sin(TAU * c.t + 2)
    balance(c)
    c.facts['blend_s'] = TURN_BLEND_S
    return c


# ---- starts, stops, changes of gait --------------------------------------------------------------------------------

def ramp(sec, T, v0, v1):
    """Phase speed going smoothly from v0 to v1 (cycles per second), integrated: phase at the samples."""
    fine = np.linspace(0, T, 2001)
    v = v0 + (v1 - v0) * soft(fine / T)
    return np.interp(sec, fine, np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2)] * (fine[1] - fine[0]))


GAITS = {'walk': (crawling, CRAWL_S, STRIDE), 'run': (slithering, SLITHER_S, None)}


def passage(s, name, a, b, frames, quarter=0, spread=0.45):
    """A change between two of idle, walk and run. Both motions go on through it, the new one enters at the head and takes
    the body ring by ring; the phase and the speed at both ends are those of the loops it joins. quarter: a gait is left on
    any quarter of its cycle (0 to 3, one clip each: name, name_2 to name_4), so the game never waits for the end of a loop."""
    c = Clip(f'{name}_{quarter + 1}' if quarter else name, frames, False, s)
    T = frames / FPS
    sides, moves, ends = [], [], []
    for kind, other, start in ((a, b, True), (b, a, False)):
        d = like(c)
        if kind == 'idle':
            ends.append(('idle', 0))
            d.t = c.sec / 3.0 if start else (c.sec - T) / 3.0
            at_ease(d)
            balance_static(d)
            moves.append(np.zeros(frames + 1))
        else:
            body, cycle, _ = GAITS[kind]
            full = Clip('_', int(round(cycle * FPS)), True, s)
            body(full, full.t)
            before = full.hub.copy()
            balance(full)
            slow = 0.25 if other == 'idle' else 1.0                         # a gait dies out or wakes up slowly
            rate = ramp(c.sec, T, 1 / cycle, slow / cycle) if start else ramp(c.sec, T, slow / cycle, 1 / cycle)
            entry = round(full.frames * quarter / 4) if start else 0
            phase = rate + entry / full.frames if start else rate - rate[-1]
            body(d, phase)
            d.hub += full.hub[0] - before[0]
            ends.append((kind, entry))
            speed = STRIDE if kind == 'walk' else WAVE * track()[3]
            moves.append(np.gradient(phase, 1 / FPS) * speed)
        sides.append(d)
    w = soft((c.t[:, None] - spread * s.s) / (1 - spread))
    mix(c, sides[0], sides[1], w)
    whole = (w * s.weight).sum(1)
    v = moves[0] * (1 - whole) + moves[1] * whole
    c.travel = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2)] / FPS * 100
    c.facts['speed_ends'] = [round(float(v[0]) * 100, 2), round(float(v[-1]) * 100, 2)]
    c.facts['passage'] = {'from_cm_s': c.facts['speed_ends'][0], 'to_cm_s': c.facts['speed_ends'][1],      # ue_animbp.py: the movement follows it
                          'acceleration_cm_s2': round(abs(float(v[-1] - v[0])) * 100 / T, 1), 'settled_frame': frames}
    c.joins = {'start': ends[0], 'end': ends[1]}
    return c


# ---- idle breaks ---------------------------------------------------------------------------------------------------

def over(c, w):
    """Take what is authored in c as an addition over the idle that goes on under it, faded by w."""
    base = mix(like(c), resting(c, c.sec / 3.0), resting(c, (c.sec - c.sec[-1]) / 3.0), soft(c.t))      # it leaves and meets frame 0
    for name in CHANNELS:
        x, y = getattr(base, name), getattr(c, name)
        shape = (slice(None),) + (None,) * (y.ndim - 1)
        setattr(c, name, x * (1 + (y - 1) * w[shape]) if name == 'lam' else x + y * w[shape])
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


def rear_up(c, amount, high=0.20, back=0.46):
    """The front of the body stands up by `amount` (samples,), up to `high` metres at the neck: it climbs in the middle rings
    and levels out at the neck, so no single joint takes the turn."""
    s = c.skeleton
    k = np.clip(1 - s.sg / back, 0, 1)
    c.lift += np.outer(amount, high * (0.12 * k ** 2 + 0.88 * soft(k)))


def idle_sniff(s):
    c = Clip('idle_sniff', 105, False, s)
    up = flow(c.t, (0, 0), (0.17, 1.08), (0.24, 1.0), (0.70, 0.94), (0.92, 0), (1, 0))
    rear_up(c, up, 0.20)
    look = flow(c.t, (0, 0), (0.22, 0.1), (0.34, 1), (0.47, 0.75), (0.60, -1), (0.72, -0.6), (0.9, 0), (1, 0))
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += 30 * np.stack([np.interp(c.t - 0.02 * j, c.t, look) * max(0, 1 - max(x, 0) / 0.45) for j, x in enumerate(seg)], 1)
    tick = np.sin(TAU * 5.0 * c.sec) * keys(c.t, (0.24, 0), (0.30, 1), (0.42, 0.2), (0.58, 1), (0.70, 0))
    c.nod += -4 * up + 2.2 * tick + 7 * bump(c.t, 0.30, 0.52) - 9 * bump(c.t, 0.55, 0.76)
    c.gape += 2.5 * tick - 3 * up
    c.lam *= 1 + 0.02 * tick[:, None] * np.clip(1 - s.s / 0.3, 0, 1)
    c.grip += 10 * up
    return over(c, np.ones(len(c.t)))


def stretch(s):
    """It rolls itself up, shivers, and lets go into a long stretch with the hooks spread and the mouth wide."""
    c = Clip('stretch', 135, False, s)
    seg = np.r_[-0.06, s.s, 1.05]
    curl = flow(c.t, (0, 0), (0.24, 0.95), (0.40, 1.0), (0.50, 0.86), (0.66, -0.05), (0.80, 0), (1, 0))
    long = flow(c.t, (0, 0), (0.20, -0.7), (0.42, -1.0), (0.66, 1.05), (0.78, 0.95), (0.93, 0), (1, 0))
    c.yaw += np.stack([np.interp(c.t - 0.035 * abs(x - 0.4), c.t, curl) for x in seg], 1) * 215 * (0.42 - seg)
    shiver = np.sin(TAU * 9 * c.sec)[:, None] * np.sin(9 * s.s) * keys(c.t, (0.26, 0), (0.33, 1), (0.42, 0))[:, None]
    c.lam *= 1 + 0.09 * long[:, None] * np.sin(np.pi * np.clip(s.s * 0.8 + 0.15, 0, 1)) + 0.012 * shiver
    c.lift += 0.045 * np.outer(np.maximum(long, 0), np.clip((s.sg - 0.72) / 0.28, 0, 1) ** 2)
    rear_up(c, 0.55 * np.maximum(long, 0) - 0.12 * curl, 0.16)
    c.gape += -5 * np.maximum(curl, 0) + 21 * flow(c.t, (0.52, 0), (0.68, 1), (0.78, 0.9), (0.90, 0))
    c.nod += 12 * np.maximum(long, 0)
    c.grip += 14 * np.maximum(curl, 0) - 26 * np.maximum(long, 0)
    c.hub[:, 1] -= 0.05 * np.maximum(curl, 0)
    return over(c, np.ones(len(c.t)))


def idle_look(s):
    """Something moved: the head goes round low over the ground, stops, listens with the mouth shut, and looks to the other side."""
    c = Clip('idle_look', 96, False, s)
    look = flow(c.t, (0, 0), (0.16, 1), (0.36, 0.86), (0.50, -0.95), (0.72, -0.8), (0.88, 0), (1, 0))
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += 46 * np.stack([np.interp(c.t - 0.012 * j, c.t, look) * max(0, 1 - max(x, 0) / 0.5) for j, x in enumerate(seg)], 1)
    c.roll[:, :6] += np.outer(look, [13, 10, 7, 4, 2, 1])
    rear_up(c, 0.35 * bump(c.t, 0.02, 0.50) + 0.75 * bump(c.t, 0.40, 0.96), 0.13)
    c.nod += -6 * bump(c.t, 0.05, 0.42) + 5 * bump(c.t, 0.48, 0.92)
    c.gape += -3 * bump(c.t, 0.10, 0.45) + 9 * bump(c.t, 0.56, 0.80)
    c.lam *= 1 + 0.05 * np.outer(bump(c.t, 0.42, 0.90), np.clip(1 - s.s / 0.5, 0, 1))
    c.grip += 8 * look
    return over(c, np.ones(len(c.t)))


def idle_roar(s):
    """The threat: up, head back, the mouth opens in two pulls and trembles, the rings beat behind it."""
    c = Clip('idle_roar', 84, False, s)
    up = flow(c.t, (0, 0), (0.16, 0.75), (0.26, 0.62), (0.40, 1.08), (0.70, 1.0), (0.92, 0), (1, 0))
    rear_up(c, up, 0.15)
    wide = flow(c.t, (0.12, 0), (0.24, 0.45), (0.30, 0.35), (0.42, 1.05), (0.70, 0.95), (0.80, -0.25), (0.90, 0))
    shake = np.sin(TAU * 11 * c.sec) * keys(c.t, (0.38, 0), (0.44, 1), (0.66, 0.8), (0.74, 0))
    c.gape += 24 * wide + 1.6 * shake
    c.nod += 15 * wide - 4 * up + 1.2 * shake
    c.yaw[:, :5] += (2.0 * shake)[:, None] * np.array([1, 0.7, 0.45, 0.25, 0.1])
    beat = np.sin(TAU * (3.2 * c.sec[:, None] - 1.3 * s.s)) * keys(c.t, (0.2, 0), (0.42, 1), (0.68, 1), (0.85, 0))[:, None]
    c.lam *= 1 + 0.055 * beat
    c.grip += 12 * up
    c.mark('roar', 0.42 * c.frames)
    return over(c, np.ones(len(c.t)))


# ---- sleep ---------------------------------------------------------------------------------------------------------

def asleep(c, phase):
    """Rolled up on the ground, the mouth shut, the hooks closed; a slow breath goes through it once a cycle."""
    s = c.skeleton
    seg, w = np.r_[-0.06, s.s, 1.05], TAU * np.asarray(phase)[:, None]
    c.yaw += 238 * (0.42 - seg) + 1.6 * np.sin(w - 2.0 * seg)
    c.yaw[:, 0] += 8
    c.lam *= 0.97 + 0.026 * np.sin(w - 1.2 * s.s)
    c.lift += 0.006 * (1 + np.sin(w - 1.2 * s.sg)) * np.sin(np.pi * np.clip(s.sg * 0.8 + 0.1, 0, 1))
    c.nod += -2 + 1.2 * np.sin(w[:, 0] + 0.5)
    c.gape += -6 + 0.8 * np.sin(w[:, 0])
    c.grip += 24 + 2 * np.sin(w[:, 0] + 1)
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
    return asleep(c, c.t)


def sleep_enter(s):
    """It looks round once, rolls up from the tail to the head and lets the head down last, with a sigh."""
    c = Clip('sleep_enter', 96, False, s)
    lead = np.linspace(0.16, 0.0, s.n)                                       # the tail comes in first
    mix(c, resting(c, c.sec / 3.0), asleep(like(c), (c.sec - c.sec[-1]) / 4.0), soft((c.t[:, None] - 0.10 - lead) / 0.62))
    look = flow(c.t, (0, 0), (0.12, 1), (0.26, -0.8), (0.42, 0), (1, 0))
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += 24 * np.outer(look, np.clip(1 - np.maximum(seg, 0) / 0.4, 0, 1))
    c.lift += np.outer(flow(c.t, (0, 0), (0.16, 0.5), (0.44, 0.9), (0.80, 0), (1, 0)), 0.075 * np.clip(1 - s.sg / 0.3, 0, 1) ** 2)
    c.gape += 9 * bump(c.t, 0.70, 0.90)
    c.lam *= 1 + 0.03 * np.outer(bump(c.t, 0.66, 0.94), np.sin(np.pi * s.s))
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return c


def sleep_exit(s):
    """The head comes up, it yawns, and lets go of the coil in one long stretch, the hooks spread."""
    c = Clip('sleep_exit', 84, False, s)
    lead = np.linspace(0.0, 0.20, s.n)
    mix(c, asleep(like(c), c.sec / 4.0), resting(c, (c.sec - c.sec[-1]) / 3.0), soft((c.t[:, None] - 0.12 - lead) / 0.62))
    c.lift += np.outer(flow(c.t, (0, 0), (0.22, 0.9), (0.42, 1), (0.70, 0.3), (0.92, 0), (1, 0)), 0.10 * np.clip(1 - s.sg / 0.34, 0, 1) ** 2)
    c.gape += 24 * flow(c.t, (0.10, 0), (0.30, 1), (0.42, 0.9), (0.54, 0))
    c.nod += 9 * bump(c.t, 0.14, 0.56)
    c.lam *= 1 + 0.07 * np.outer(flow(c.t, (0, 0), (0.30, -0.4), (0.62, 1), (0.92, 0), (1, 0)), np.sin(np.pi * np.clip(s.s * 0.8 + 0.1, 0, 1)))
    c.grip -= 34 * bump(c.t, 0.42, 0.84)
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return c


# ---- in the water ----------------------------------------------------------------------------------------------------

def swim(s, name, frames, speed=0.0, rate=0.0):
    """speed 0: it treads water, the tail hanging, a slow wave from head to tail. Else the wave drives it, wider toward the tail."""
    c = Clip(name, frames, True, s, speed=speed, turn_rate=rate, gait='swim', direction=None if not speed else 'forward' if not rate else 'left' if rate > 0 else 'right')
    c.on_ground = False
    go = float(speed > 0)
    seg, a = np.r_[-0.06, s.s, 1.05], TAU * c.t[:, None]
    wide = (18 + 14 * go) * (0.30 + 0.70 * np.maximum(seg, 0))               # degrees, head to tail
    wave = a - TAU * (0.80 + 0.25 * go) * seg
    c.yaw += wide * np.sin(wave)
    c.roll += (7 + 6 * go) * np.sin(wave + 1.3)
    c.lift += 0.02 * go + 0.050 * np.clip(1 - s.sg / 0.28, 0, 1) ** 2 - (1 - go) * 0.20 * soft((s.sg - 0.15) / 0.95) + 0.012 * np.sin(a - TAU * 0.8 * s.sg)
    c.lam *= 1.02 + 0.02 * np.sin(a - TAU * s.s)
    if rate:
        bend = np.degrees(np.radians(rate) / (speed / 100))
        c.yaw -= bend * (np.r_[s.mc[0] - 0.10, s.mc, s.mc[-1] + 0.03] - s.mc[s.hub])
        c.roll -= 0.25 * rate * np.clip(1.1 - seg, 0, 1)                      # it leans into the turn
        c.yaw[:, 0] += 0.10 * rate
    c.nod += -4 + 3 * np.sin(a[:, 0] + 0.6)
    c.gape += -4 + 3 * np.sin(a[:, 0] + 1.0)
    c.grip += 16 * go + 8 * np.sin(a[:, 0])
    balance(c)
    c.facts['water_line_m'] = WATER
    return c


# ---- attacks -------------------------------------------------------------------------------------------------------

def tighten(c, amount, sweep=30.0, turns=1.15):
    """Fold the body into a tighter S, as a snake does before it strikes."""
    s = c.skeleton
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += np.outer(amount, sweep * np.sin(TAU * turns * seg + 0.25) * np.r_[0.2, np.interp(s.s, [0, 0.2, 1], [0.6, 1, 0.8]), 0.6])


def attack_bite(s):
    c = Clip('attack_bite', 36, False, s)
    hit = 0.44
    load = flow(c.t, (0, 0), (0.28, 1), (0.34, 0.95), (hit, -0.55), (0.58, -0.35), (0.86, 0), (1, 0))
    tighten(c, load, 26)
    c.lam *= 1 - 0.10 * load[:, None] * np.sin(np.pi * np.clip(s.s + 0.12, 0, 1))
    rear_up(c, flow(c.t, (0, 0), (0.30, 1.05), (hit - 0.03, 0.55), (hit + 0.05, -0.18), (0.62, 0.1), (0.9, 0), (1, 0)), 0.15)
    c.nod += flow(c.t, (0, 0), (0.30, 15), (hit - 0.02, 2), (hit + 0.05, -13), (0.62, -4), (0.88, 0), (1, 0))
    c.gape += flow(c.t, (0, 0), (0.20, 5), (0.36, 26), (hit - 0.02, 25), (hit + 0.03, -5), (0.70, -3), (0.9, 0), (1, 0))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.30, 0.045), (hit, -0.115), (0.60, -0.10), (0.90, 0), (1, 0))
    worry = np.sin(TAU * 7 * (c.sec - hit * c.sec[-1])) * keys(c.t, (hit, 0), (hit + 0.05, 1), (0.66, 0.4), (0.78, 0))
    c.yaw[:, :6] += np.outer(worry, [11, 9, 6.5, 4, 2, 0.8])
    c.grip += flow(c.t, (0, 0), (0.28, 22), (0.7, 16), (1, 0))
    c.mark('contact', hit * c.frames)
    return over(c, np.ones(len(c.t)))


def attack_leap(s):
    """It gathers its rings, springs off the ground at full length and closes the mouth on what it meets in the air."""
    c = Clip('attack_leap', 48, False, s)
    off, hit, down = 0.30, 0.46, 0.60
    load = flow(c.t, (0, 0), (0.22, 1), (0.27, 1), (off + 0.05, -0.75), (hit, -0.8), (down + 0.05, 0.40), (0.78, -0.06), (0.92, 0), (1, 0))
    tighten(c, load, 25)
    c.lam *= 1 - 0.13 * load[:, None] * (0.6 + 0.4 * np.sin(np.pi * s.s))
    c.lift += 0.070 * np.outer(np.clip(load, 0, 1), np.sin(np.pi * s.sg) ** 2 * (s.sg > 0))             # it humps before it goes
    u = np.clip((c.t[:, None] - off - 0.05 * s.sg) / (down - off - 0.02), 0, 1)
    c.lift += 0.40 * 4 * u * (1 - u) * (1 - 0.12 * s.sg)
    rear_up(c, flow(c.t, (0, 0), (0.20, 0.7), (0.27, 0.8), (off + 0.04, 0.6), (hit, 0), (0.70, 0), (0.80, 0.25), (1, 0)), 0.13)
    c.nod += flow(c.t, (0, 0), (0.22, 10), (off + 0.04, 16), (hit, -10), (down, -14), (down + 0.08, 9), (0.85, 0), (1, 0))
    c.gape += flow(c.t, (0, 0), (0.24, 4), (0.38, 27), (hit - 0.02, 26), (hit + 0.04, -5), (0.8, -2), (1, 0))
    c.grip += flow(c.t, (0, 0), (0.22, 24), (off, 24), (off + 0.06, -24), (down, -14), (0.8, 6), (1, 0))
    c.roll += np.outer(flow(c.t, (off, 0), (hit, 1), (down + 0.05, 0)), 16 * np.linspace(1, -0.4, s.n + 2))
    c.travel = 150 * flow(c.t, (0, 0), (off - 0.03, 0.0), (off + 0.05, 0.14), (down, 0.88), (down + 0.16, 1.0), (1, 1.0))
    c.mark('leap', off * c.frames)
    c.mark('contact', hit * c.frames)
    c.mark('land', down * c.frames)
    return over(c, np.ones(len(c.t)))


def attack_latch(s):
    """It bites, holds on and throws its whole body round what it holds; then it lets go and drops back."""
    c = Clip('attack_latch', 72, False, s)
    hit, let = 0.36, 0.76
    seg = np.r_[-0.06, s.s, 1.05]
    load = flow(c.t, (0, 0), (0.22, 1), (0.28, 0.95), (hit, -0.6), (0.46, 0), (1, 0))
    tighten(c, load, 26)
    c.lam *= 1 - 0.09 * load[:, None]
    hold = flow(c.t, (hit - 0.05, 0), (hit + 0.03, 1), (let - 0.02, 1), (let + 0.12, 0))
    rear_up(c, flow(c.t, (0, 0), (0.24, 1.0), (hit, 0.75), (0.45, 1.0), (let, 1.05), (0.92, 0), (1, 0)), 0.15)
    clock = c.sec - hit * c.sec[-1]
    whip = np.sin(TAU * (2.1 * clock[:, None] - 0.62 * np.maximum(seg, 0)))
    c.yaw += 40 * hold[:, None] * whip * np.clip(seg / 0.35, 0, 1)
    c.yaw[:, 0] += 5 * hold * np.sin(TAU * 4.2 * clock)
    c.roll += 38 * hold[:, None] * np.sin(TAU * (2.1 * clock[:, None] - 0.5 * seg) + 1.2) * np.clip(1.1 - seg, 0.2, 1)
    beat = np.sin(TAU * (2.1 * clock[:, None] - 0.62 * s.sg) + 0.9)
    c.lift += 0.085 * hold[:, None] * np.maximum(beat, 0) ** 1.5 * np.clip((s.sg - 0.30) / 0.5, 0, 1)
    c.nod += flow(c.t, (0, 0), (0.24, 14), (hit, -2), (0.5, 2), (let, 6), (0.86, -4), (1, 0))
    c.gape += flow(c.t, (0, 0), (0.18, 5), (0.29, 26), (hit - 0.02, 25), (hit + 0.03, -3), (let - 0.02, -3), (let + 0.04, 16), (0.90, 0), (1, 0))
    c.hub[:, 1] += flow(c.t, (0, 0), (0.24, 0.04), (hit, -0.10), (let, -0.10), (0.92, 0), (1, 0))
    c.grip += 10 * hold - 26 * hold * np.maximum(np.sin(TAU * 2.1 * clock), 0)
    c.mark('contact', hit * c.frames)
    c.mark('release', let * c.frames)
    return over(c, np.ones(len(c.t)))


def attack_tail(s):
    """It braces the front on the ground, swings the open hooks of the tail round over the floor and drags them back."""
    c = Clip('attack_tail', 48, False, s)
    hit = 0.46
    seg = np.r_[-0.06, s.s, 1.05]
    swing = np.stack([np.interp(c.t - 0.055 * max(x, 0), c.t, flow(c.t, (0, 0), (0.22, -0.8), (0.27, -0.85), (0.41, 1.0), (0.54, 0.8), (0.86, 0), (1, 0))) for x in seg], 1)
    c.yaw += 128 * swing * np.clip((seg - 0.26) / 0.74, 0, 1) ** 1.25
    c.yaw[:, :7] += np.outer(flow(c.t, (0, 0), (0.24, 1), (0.44, -0.8), (0.60, -0.5), (0.9, 0), (1, 0)), 11 * np.linspace(1, 0.1, 7))
    rise = flow(c.t, (0, 0), (0.22, 1), (0.36, 0.75), (0.50, 0.2), (0.62, 0), (1, 0))
    c.lift += 0.10 * np.outer(rise, soft((s.sg - 0.42) / 0.58))
    c.lam *= 1 + 0.10 * np.outer(flow(c.t, (0, 0), (0.24, -0.8), (hit, 1), (0.66, 0.3), (0.9, 0), (1, 0)), np.clip((s.s - 0.25) / 0.5, 0, 1))
    c.nod += 8 * flow(c.t, (0, 0), (0.24, 1), (hit, 0.6), (0.85, 0), (1, 0))
    c.gape += flow(c.t, (0, 0), (0.22, 9), (hit, 17), (0.68, 4), (0.9, 0), (1, 0))
    c.grip += flow(c.t, (0, 0), (0.22, -28), (0.40, -30), (hit + 0.03, 24), (0.70, 12), (0.92, 0), (1, 0))
    c.mark('contact', hit * c.frames)
    return over(c, np.ones(len(c.t)))


def attack_spit(s):
    """A swelling runs up the body from the tail to the throat and it throws the ember of its throat forward."""
    c = Clip('attack_spit', 54, False, s)
    hit = 0.50
    up = flow(c.t, (0, 0), (0.24, 0.9), (0.42, 1.08), (hit + 0.02, 0.55), (0.62, 0.42), (0.90, 0), (1, 0))
    rear_up(c, up, 0.19)
    front = np.interp(c.t, [0.10, hit - 0.02], [1.15, -0.10])                    # where the swelling is, in shares of the body
    c.lam *= 1 - 0.13 * np.exp(-((s.s - front[:, None]) / 0.13) ** 2) * keys(c.t, (0.08, 0), (0.16, 1), (hit - 0.03, 1), (hit + 0.05, 0))[:, None]
    thrown = flow(c.t, (0, 0), (0.40, -1), (hit, 0.9), (0.58, 1), (0.88, 0), (1, 0))
    c.hub[:, 1] -= 0.055 * np.maximum(thrown, 0)
    c.lam *= 1 + 0.07 * np.outer(thrown, np.clip(1 - s.s / 0.45, 0, 1))
    c.nod += flow(c.t, (0, 0), (0.40, 19), (hit + 0.02, -9), (0.62, -5), (0.88, 0), (1, 0))
    c.gape += flow(c.t, (0, 0), (0.30, -4), (0.43, -4), (hit, 27), (0.64, 22), (0.80, 3), (0.92, 0), (1, 0))
    c.yaw[:, :5] += np.outer(np.sin(TAU * 8 * (c.sec - hit * c.sec[-1])) * keys(c.t, (hit, 0), (hit + 0.05, 1), (0.70, 0)), [2.4, 1.8, 1.2, 0.7, 0.3])
    c.grip += flow(c.t, (0, 0), (0.30, 18), (0.60, 20), (0.92, 0), (1, 0))
    c.mark('contact', hit * c.frames)
    c.mark('projectile', hit * c.frames)
    return over(c, np.ones(len(c.t)))


# ---- hits ------------------------------------------------------------------------------------------------------------

def hit(s, name, frames, side=0.0, push=0.0):
    c = Clip(name, frames, False, s)
    seg = np.r_[-0.06, s.s, 1.05]
    a = ring_down(c, 0.0, 2.6, 5.5) * soft(np.arange(len(c.t)) / 3 + 0.05)       # the blow lands over three samples, not in one
    a[0] = 0
    c.facts['impact'] = 'start'
    lag = np.stack([np.interp(c.t - 0.05 * max(x, 0), c.t, a, left=0) for x in seg], 1)
    c.yaw += side * lag * 26 * (0.45 - seg)
    c.roll += side * 14 * lag
    c.hub[:, 0] += -side * 0.035 * a
    c.hub[:, 1] += push * 0.050 * a
    c.lam *= 1 - 0.10 * np.maximum(lag[:, 1:-1], -0.5)
    rear_up(c, 0.55 * a, 0.12)
    c.nod += 13 * a
    c.gape += 15 * flow(c.t, (0, 0), (0.18, 1), (0.5, 0.3), (0.9, 0))
    c.grip += 18 * a
    return over(c, np.ones(len(c.t)))


# ---- the body without a will ------------------------------------------------------------------------------------------

class Body:
    """The body once the muscles stop obeying, in the three motions a long body on the ground has, each stable by itself:
    joints  every yaw joint goes on with its own speed; the muscle pulls it to `want` with the rate `pull` (1/s), and flesh
            eats its swinging;
    heights the line of grooves is a beam with weight: gravity, the bending muscles (`arch`, metres of second difference),
            a joint limit, and a ground that stops a groove without a bounce;
    slide   the whole keeps its momentum while the shape changes under it; every ring on the ground rubs.
    So a joint never stretches, and nothing turns without a cause."""
    SUB, LIMIT, GRIP, FLESH = 8, 24.0, 0.60, 5.0

    def __init__(self, c, at):
        s = self.s = c.skeleton
        past = max(at - 1, 0)                                                    # at 0 the clip starts here, at rest
        self.rel, was = np.diff(c.yaw[at]), np.diff(c.yaw[past])
        self.rate = (self.rel - was) * FPS
        self.way = c.yaw[at, s.hub + 1]
        self.z, self.vz = c.lift[at].copy(), (c.lift[at] - c.lift[past]) * FPS
        self.lam = c.lam[at].copy()
        self.hub = (s.centre + c.hub[at])[:2]
        m = np.r_[s.weight[0] * 1.6, s.weight, s.weight[-1] * 0.5]              # the skull is stone
        self.m = m / m.sum()
        self.mz = np.r_[self.m[0] + self.m[1] / 2, (self.m[1:-2] + self.m[2:-1]) / 2, self.m[-1] + self.m[-2] / 2]
        k = s.n + 1
        self.D = np.zeros((k - 2, k))
        for i in range(k - 2):
            self.D[i, i:i + 3] = 1, -2, 1
        self.E = np.diff(np.eye(k), axis=0)
        self.floor = np.zeros(k)
        self.most = np.radians(self.LIMIT) * (s.long[1:] + s.long[:-1]) / 2
        self.x = self.line()
        before = self.line(c.yaw[past], c.lift[past], c.lam[past], (s.centre + c.hub[past])[:2])
        self.u = (self.x - before) * FPS                                         # speed on the ground, per part

    def yaws(self):
        h = self.s.hub + 1
        y = np.r_[0, np.cumsum(self.rel)]
        return y - y[h] + self.way

    def line(self, yaw=None, z=None, lam=None, hub=None):
        """(rings + 2, 2) the middle of the head, of every ring and of the tail tip, seen from above."""
        s = self.s
        yaw, z, lam, hub = (self.yaws() if yaw is None else yaw), (self.z if z is None else z), (self.lam if lam is None else lam), (self.hub if hub is None else hub)
        r = np.radians(yaw)
        way = np.stack([-np.sin(r), np.cos(r)], 1)
        L = lam * s.long
        flat = np.sqrt(np.maximum(L ** 2 - np.diff(z + s.g[:, 2]) ** 2, (0.2 * L) ** 2))
        step = way[1:-1] * flat[:, None]
        P = np.vstack([[0, 0], np.cumsum(step, axis=0)])
        h, share = s.hub, (s.centre[1] - s.g[s.hub, 1]) / s.d[s.hub, 1]
        P += hub - (P[h] * (1 - share) + P[h + 1] * share)
        head, end = np.linalg.norm(s.tail[s.h] - s.g[0]) / 2, np.linalg.norm(s.tail[s.t] - s.g[-1]) / 2
        return np.vstack([P[0] - way[0] * head, (P[1:] + P[:-1]) / 2, P[-1] + way[-1] * end])

    def step(self, want, pull, arch, stiff, lam, floor):
        """One frame. want, arch: per joint, degrees and metres; pull: 1/s; stiff: N/m of the beam for a body of 1 kg; floor: how
        high every groove lies when the ring, as it is rolled, rests on the ground."""
        s, dt = self.s, 1 / FPS / self.SUB
        lam0, floor0 = self.lam, self.floor
        for i in range(self.SUB):
            self.rate = (self.rate + dt * pull ** 2 * (want - self.rel)) / (1 + dt * (2 * 0.75 * pull + self.FLESH) + dt * dt * pull ** 2)
            self.rel = self.rel + dt * self.rate
            hard = np.abs(self.rel) > self.LIMIT
            self.rel = np.clip(self.rel, -self.LIMIT, self.LIMIT)
            self.rate[hard] = 0
            self.lam = lam0 + (lam - lam0) * (i + 1) / self.SUB
            low = self.floor = floor0 + (floor - floor0) * (i + 1) / self.SUB
            bent = self.D @ self.z                                               # heights: one implicit step, the ground as an active set
            rise, L = np.diff(self.z), self.lam * s.long
            steep = np.where(np.abs(rise) > 0.85 * L, 9000.0, 0.0)               # no part stands steeper than 58 degrees
            level = np.sqrt(np.maximum(1 - (rise / L) ** 2, 0.15))
            most = self.most * np.minimum(level[1:], level[:-1])                 # on a steep part the same angle is a smaller step
            over_ = np.abs(bent) > most
            K = np.where(over_, 9000.0, stiff)
            aim = np.where(over_, np.sign(bent) * most, np.clip(arch, -0.8 * most, 0.8 * most))
            A = np.diag(self.mz * (1 + 0.4 * dt)) + self.D.T @ (K[:, None] * (dt * dt + 0.02 * dt) * self.D) + self.E.T @ (steep[:, None] * (dt * dt + 0.02 * dt) * self.E)
            rhs = self.mz * (self.vz - 9.81 * dt) - dt * self.D.T @ (K * (bent - aim)) - dt * self.E.T @ (steep * (rise - np.sign(rise) * 0.85 * L))
            held = np.zeros(len(self.z), bool)
            for _ in range(8):
                v = (low - self.z) / dt
                free = ~held
                v[free] = np.linalg.solve(A[np.ix_(free, free)], rhs[free] - A[np.ix_(free, held)] @ v[held])
                load = (A @ v - rhs) / dt                                        # what the ground gives back, newtons
                new = (held & (load > 0)) | (free & (self.z + dt * v < low - 1e-9))
                if (new == held).all():
                    break
                held = new
            self.vz, self.z = v, np.maximum(self.z + dt * v, low)
            load = np.maximum(load, 0) * held
            press = np.r_[load[0], (load[1:] + load[:-1]) / 2, load[-1]]
            y = self.line()                                                      # the slide: momentum of the whole, friction ring by ring
            move, m = y - self.x, self.m
            mid = (m[:, None] * y).sum(0)
            r = y - mid
            spun = np.stack([-r[:, 1], r[:, 0]], 1)
            J = np.concatenate([np.repeat(np.eye(2)[None], len(m), 0), spun[..., None]], 2)     # (parts, 2, 3): how a part moves with the whole
            a = np.zeros(3)
            for _ in range(6):
                v = (move + J @ a) / dt
                rub = self.GRIP * press / np.maximum(np.linalg.norm(v, axis=1), 0.02)
                w = m + dt * rub
                N = np.einsum('pia,p,pib->ab', J, w, J)
                a = np.linalg.solve(N, np.einsum('pia,pi->a', J, m[:, None] * self.u * dt - w[:, None] * move))
            turned = a[2]
            c_, s_ = np.cos(turned), np.sin(turned)
            self.hub = mid + np.array([[c_, -s_], [s_, c_]]) @ (self.hub - mid) + a[:2]
            self.way += np.degrees(turned)
            y = self.line()
            self.u, self.x = (y - self.x) / dt, y


def rolled(s, roll):
    """(samples, rings + 1) metres every groove has to rise so that its rings, turned by `roll` degrees, only touch the ground."""
    grid, V, need = np.arange(-360, 361, 6.0), s.mesh['V'], []
    mid = np.r_[s.head[s.h][2], (s.g[1:, 2] + s.g[:-1, 2]) / 2, s.tail[s.t][2]]
    for k in range(s.n + 2):
        v = V[s.seg == k]
        a = np.radians(grid)[:, None]
        for sign in (1, -1):                                                     # whichever way the roll turns
            low = mid[k] + (np.cos(a) * (v[:, 2] - mid[k]) + sign * np.sin(a) * v[:, 0]).min(1)
            need.append(np.interp(roll[:, k], grid, np.maximum(-0.004 - low, 0)))
    need = np.max([need[::2], need[1::2]], 0).T
    up = np.maximum(need[:, 1:], need[:, :-1])
    return gaussian_filter1d(gaussian_filter1d(up, 1.0, axis=1), 1.0, axis=0)


def let_go(c, at, want, pull, arch=None, stiff=None, lam=None, throw=None):
    """From sample `at` on the body has only weight, the speed of the authored motion and what the dying muscles do.
    want(k), arch(k): per joint; pull(k), stiff(k): numbers; k: samples since then. throw: (vx, vy, vz per groove) m/s, spin deg/s."""
    s, fade = c.skeleton, lambda k: 1 - soft(k / 14)
    body, floor = Body(c, at), rolled(c.skeleton, c.roll)
    floor *= soft((np.arange(len(floor)) - at) / 4)[:, None]
    if throw is not None:
        push, up, spin = throw
        mid = (body.m[:, None] * body.x).sum(0)
        r = body.x - mid
        body.u = body.u + push + np.radians(spin) * np.stack([-r[:, 1], r[:, 0]], 1)
        body.vz = body.vz + up
    nod, wag, lam0, had = c.nod[at], c.wag[at], c.lam[at].copy(), body.rel.copy()
    for k in range(1, c.frames - at + 1):
        aim = had + (np.asarray(want(k)) - had) * soft(k / 6)
        body.step(aim, float(pull(k)), 0.0 if arch is None else np.asarray(arch(k)), 40.0 if stiff is None else float(stiff(k)), 1 + (lam0 - 1) * fade(k) if lam is None else lam(k), floor[at + k])
        f = at + k
        c.yaw[f], c.lift[f], c.lam[f], c.hub[f, :2] = body.yaws(), body.z, body.lam, body.hub - s.centre[:2]
        c.nod[f], c.wag[f] = nod * fade(k), wag * fade(k)
    c.facts['simulated_from'] = at
    return c


def blow(c, at, side=1.0):
    """The first samples of a death: the body jerks away from the blow, the mouth opens. Authored over the idle."""
    s = c.skeleton
    a = keys(c.t, (0, 0), (at * 0.85, 1), (1, 0.8))
    seg = np.r_[-0.06, s.s, 1.05]
    c.yaw += side * np.outer(a, 24 * (0.40 - seg))
    c.lam *= 1 - 0.09 * a[:, None]
    rear_up(c, a, 0.13)
    c.nod += 12 * a
    c.gape += 22 * a
    c.grip += 20 * a


def death(s):
    """It curls up round the wound, shakes, and the coil goes slack."""
    frames, at = 93, 9
    c = Clip('death', frames, False, s)
    blow(c, at / frames)
    over(c, np.ones(len(c.t))).joins = {'start': ('idle', 0)}
    x = np.linspace(0, 1, s.n + 1)

    def want(k):
        sec = k / FPS
        coil = flow(np.array([sec]), (0, 0.1), (0.45, 1), (1.1, 0.95), (1.9, 0.62), (3.2, 0.55))[0]
        shake = np.sin(TAU * 7 * sec - 6 * x) * np.interp(sec, [0.2, 0.5, 1.2, 1.7], [0, 1, 0.7, 0])
        late = np.sin(TAU * 4 * sec) * np.interp(sec, [2.0, 2.1, 2.3, 2.5], [0, 1, 0.6, 0]) * np.clip((x - 0.75) / 0.25, 0, 1)
        return -((12.5 + 7 * x) * coil + 5 * shake + 14 * late)
    sec = np.maximum(c.sec - at / FPS, 0)
    seg = np.r_[-0.06, s.s, 1.05]
    c.roll += 78 * soft((sec[:, None] - 0.15 - 0.35 * seg) / 1.0)
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.3, 1.2, 1.9, 2.5], [11, 14, 10, 4, 2.5]),
           lambda k: 0.004 * np.interp(k / FPS, [0, 0.4, 1.2, 1.9], [0, 1, 0.8, 0]) * np.where(x[1:-1] < 0.25, 1, -0.2), lambda k: np.interp(k / FPS, [0, 1.2, 2.0], [600, 500, 40]))
    c.gape += flow(sec, (0, 0), (0.5, -14), (1.2, -10), (1.9, -13), (2.8, -13))
    c.grip += flow(sec, (0, 0), (0.6, 14), (1.5, 8), (2.2, -14), (2.8, -14))
    return c


def death_right(s):
    """It fights: the body whips from side to side off the ground, slower and lower, and stays on its back."""
    frames, at = 105, 8
    c = Clip('death_right', frames, False, s)
    blow(c, at / frames, -1)
    over(c, np.ones(len(c.t))).joins = {'start': ('idle', 0)}
    x = np.linspace(0, 1, s.n + 1)
    power = lambda sec: np.interp(sec, [0, 0.25, 1.1, 2.0, 2.4], [0.4, 1, 0.8, 0.15, 0])
    sec = np.maximum(c.sec - at / FPS, 0)
    seg = np.r_[-0.06, s.s, 1.05]
    c.roll += 160 * soft((sec[:, None] - 0.5 - 0.30 * seg) / 1.2) + 14 * np.sin(TAU * (2.3 * sec[:, None] - 0.5 * seg)) * np.interp(sec, [0, 0.3, 1.2, 2.0], [0, 1, 0.7, 0])[:, None]
    let_go(c, at, lambda k: power(k / FPS) * 20 * np.sin(TAU * (2.3 * k / FPS - 0.55 * x)) - 9 * soft(k / FPS / 2.0) * np.sin(np.pi * 1.6 * x),
           lambda k: np.interp(k / FPS, [0, 0.2, 1.2, 2.0, 2.5], [14, 24, 20, 5, 2.5]),
           lambda k: power(k / FPS) * 0.012 * np.sin(TAU * (2.3 * k / FPS - 0.4 * x[1:-1]) + 1.4), lambda k: np.interp(k / FPS, [0, 0.2, 1.2, 2.0, 2.4], [500, 1500, 1000, 100, 30]))
    c.gape += flow(sec, (0, 0), (0.4, 4), (1.2, -4), (2.0, -6), (3, -6)) + 5 * np.sin(TAU * 4.6 * sec) * np.interp(sec, [0, 0.3, 1.4, 2.0], [0, 1, 0.6, 0])
    c.grip += -30 * soft(sec / 0.4) + 22 * np.sin(TAU * 2.3 * sec) * np.interp(sec, [0, 0.3, 1.4, 2.0], [0, 1, 0.6, 0]) + 14 * soft((sec - 1.6) / 0.8)
    return c


def death_back(s):
    """The blow takes it off the ground sideways; it falls like a wet rope, rolls and lies still."""
    frames, at = 80, 7
    c = Clip('death_back', frames, False, s)
    blow(c, at / frames)
    over(c, np.ones(len(c.t))).joins = {'start': ('idle', 0)}
    x = np.linspace(0, 1, s.n + 1)

    def want(k):
        sec = k / FPS
        twitch = np.interp(sec, [1.35, 1.42, 1.55, 1.75], [0, 1, 0.5, 0]) * np.sin(TAU * 5 * sec) * np.clip((x - 0.6) / 0.4, 0, 1)
        return np.interp(sec, [0, 0.35, 0.9, 1.4], [1, 0.9, 0.55, 0.45]) * 13 * np.sin(np.pi * 1.4 * x + 0.4) + 15 * twitch
    sec = np.maximum(c.sec - at / FPS, 0)
    seg = np.r_[-0.06, s.s, 1.05]
    c.roll += 205 * flow(np.clip(sec[:, None] / 1.15 - 0.10 * seg, 0, 1), (0, 0), (0.45, 0.62), (1, 1))
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.35, 0.8, 1.3, 1.45, 1.8], [9, 7, 3, 2, 12, 2.5]), None, lambda k: np.interp(k / FPS, [0, 0.4, 0.9], [90, 40, 20]),
           throw=(np.array([-1.5, 0.45]), 2.3 * (1.1 - 0.55 * x), 70.0))
    c.gape += flow(sec, (0, 0), (0.4, -8), (0.9, -14), (2.4, -14))
    c.grip += flow(sec, (0, 0), (0.3, -34), (0.9, -26), (1.5, -20), (2.4, -20))
    return c


def death_collapse(s):
    """The front stands up once more, the strength leaves it, and it falls over to one side ring by ring."""
    frames, at = 90, 14
    c = Clip('death_collapse', frames, False, s)
    a = flow(c.t, (0, 0), (0.7 * at / frames, 1.05), (at / frames, 1), (1, 1))
    rear_up(c, a, 0.17)
    c.nod += 13 * a
    c.gape += 20 * a
    c.lam *= 1 + 0.05 * np.outer(a, np.clip(1 - s.s / 0.5, 0, 1))
    over(c, np.ones(len(c.t))).joins = {'start': ('idle', 0)}
    x = np.linspace(0, 1, s.n + 1)
    seg = np.r_[-0.06, s.s, 1.05]
    sec = np.maximum(c.sec - at / FPS, 0)
    c.roll += -96 * soft((sec[:, None] - 0.10 - 0.55 * seg) / 1.1)
    let_go(c, at, lambda k: 17 * np.interp(k / FPS, [0, 0.6, 1.6], [0, 1, 0.8]) * np.cos(np.pi * 1.5 * x + 0.3) + 12 * np.interp(k / FPS, [1.5, 1.58, 1.75, 1.95], [0, 1, 0.5, 0]) * np.sin(TAU * 5 * k / FPS) * np.clip((x - 0.7) / 0.3, 0, 1),
           lambda k: np.interp(k / FPS, [0, 0.3, 0.9, 1.45, 1.55, 1.95], [11, 9, 6, 3, 11, 2.5]),
           lambda k: 0.006 * np.interp(k / FPS, [0, 0.25, 0.7], [1, 0.6, 0]) * np.where(x[1:-1] < 0.35, 1, 0), lambda k: np.interp(k / FPS, [0, 0.35, 0.9], [420, 130, 25]))
    c.gape += flow(sec, (0, 0), (0.6, -10), (1.2, -13), (3, -13))
    c.grip += flow(sec, (0, 0), (0.5, 10), (1.4, -12), (3, -14))
    return c


def death_forward(s):
    """Struck from behind: the tail is thrown up over it, the head goes into the ground, and it slides to a stop on its side."""
    frames, at = 84, 7
    c = Clip('death_forward', frames, False, s)
    blow(c, at / frames, 0.4)
    over(c, np.ones(len(c.t))).joins = {'start': ('idle', 0)}
    x, seg = np.linspace(0, 1, s.n + 1), np.r_[-0.06, s.s, 1.05]
    sec = np.maximum(c.sec - at / FPS, 0)
    c.roll += -112 * soft((sec[:, None] - 0.25 - 0.25 * (1 - seg)) / 0.9)

    def want(k):
        now = k / FPS
        curl = np.interp(now, [0, 0.4, 1.0, 1.6], [0.2, 1, 0.8, 0.65])
        late = np.sin(TAU * 4.5 * now) * np.interp(now, [1.5, 1.58, 1.8, 2.0], [0, 1, 0.5, 0]) * np.clip((x - 0.7) / 0.3, 0, 1)
        return 11 * curl * np.sin(np.pi * (0.4 + 1.1 * x)) + 14 * late
    let_go(c, at, want, lambda k: np.interp(k / FPS, [0, 0.35, 0.9, 1.45, 1.6, 2.0], [10, 9, 4, 2.5, 11, 2.5]),
           lambda k: 0.008 * np.interp(k / FPS, [0, 0.3, 0.7], [1, 0.8, 0]) * x[1:-1], lambda k: np.interp(k / FPS, [0, 0.4, 0.9], [200, 90, 25]),
           throw=(np.array([0.15, -1.7]), 3.0 * x ** 1.5 - 0.3, 25.0))
    c.gape += flow(sec, (0, 0), (0.25, 6), (0.6, -12), (2.6, -13))
    c.grip += flow(sec, (0, 0), (0.3, -34), (0.9, -16), (1.6, -18), (2.6, -18))
    return c


def knockdown(s, way):
    """way 'back': struck from the front, 'forward': from behind. Thrown on its back, it lies there a moment, rolls on over its side
    and comes up head first. travel_cm: the game moves the actor along with the throw."""
    sign = 1 if way == 'back' else -1
    frames, at, up = 84, 5, 34                                               # `up`: it starts to roll back on its belly
    c = Clip(f'knockdown_{way}', frames, False, s)
    a = like(c)
    blow(a, at / frames, 0.5 * sign)
    over(a, np.ones(len(a.t)))
    x, seg = np.linspace(0, 1, s.n + 1), np.r_[-0.06, s.s, 1.05]
    sec = np.maximum(c.sec - at / FPS, 0)
    a.roll += sign * 176 * soft((sec[:, None] - 0.02 - 0.10 * (seg if sign > 0 else 1 - seg)) / 0.62)
    let_go(a, at, lambda k: 10 * np.sin(np.pi * 1.3 * x + 0.3) + 7 * np.sin(TAU * (2.4 * k / FPS - 0.6 * x)) * np.interp(k / FPS, [0.3, 0.6, 1.0], [0, 1, 1]),
           lambda k: np.interp(k / FPS, [0, 0.4, 0.8], [9, 7, 13]), None, lambda k: np.interp(k / FPS, [0, 0.4, 0.8], [110, 60, 200]),
           throw=(np.array([0.0, 1.25 * sign]), 1.7 * (1.1 - 0.5 * (x if sign > 0 else 1 - x)), 0.0))
    a.gape += flow(sec, (0, 0), (0.3, 6), (0.7, -10), (1.1, -4), (1.6, 0), (2.7, 0))
    a.grip += flow(sec, (0, 0), (0.3, -30), (0.8, 16), (1.4, 0), (2.7, 0))
    b = resting(c, (c.sec - c.sec[-1]) / 3.0)
    b.roll += sign * 360                                                       # it goes on round, it does not turn back
    way_ = a.hub[:, 1] - a.hub[0, 1]
    a.hub[:, 1] -= way_
    c.travel = -100 * way_
    k = np.arange(frames + 1)
    mix(c, a, b, soft((k[:, None] - up - 12 * s.s) / 30))
    raised = flow(c.t, (0, 0), (up / frames, 0), (0.66, 0.85), (0.92, 0), (1, 0))
    rear_up(c, raised, 0.12)
    c.nod += 8 * raised
    c.facts.update(a.facts)
    c.facts['impact'] = 'start'
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    c.mark('down', at + 14)
    c.mark('get_up', up)
    return c


def death_start(s, of=death):
    """The blow and the first turn of the fall `of`, for the physics to take over."""
    whole = of(s)
    c = Clip(whole.name.replace('death', 'death_start'), 16, False, s)
    for name in CHANNELS:
        setattr(c, name, getattr(whole, name)[:17].copy())
    c.joins = {'start': ('idle', 0)}
    c.facts = dict(whole.facts)
    c.mark('ragdoll', 16)
    return c


# ---- birth ------------------------------------------------------------------------------------------------------------

def hanging(c, out, sway=0.0):
    """The body `out` metres (samples,) through the rim of the pit, which is at y = 0 and faces -Y; what is out hangs."""
    s = c.skeleton
    mc = np.r_[s.g[0, 1] - 0.10, (s.g[1:, 1] + s.g[:-1, 1]) / 2, s.g[-1, 1] + 0.03]
    base = s.tail[s.h][1]                                                    # the nose at rest
    free = np.maximum(np.asarray(out)[:, None] - (mc - base), 0)             # metres of body in front of the rim, at this ring
    total = np.maximum(np.asarray(out), 0.02)[:, None]
    depth = np.clip(free / 0.42, 0, 1) * np.clip(total / 0.55, 0, 1)
    c.pitch = -82 * soft(depth) + np.asarray(sway)[..., None] * depth if np.ndim(sway) == 1 else -82 * soft(depth) + sway * depth
    return free


def anchor(c, out):
    """Slide the body so that the ring that is in the rim stays in its middle: the hub follows from there."""
    s = c.skeleton
    R = frames_of(c)
    c.hub[:] = 0
    P, _, _ = grooves(c, R)
    base = s.tail[s.h][1]
    at = np.clip(np.asarray(out) + base, s.g[0, 1], s.g[-1, 1])               # y at rest of the point in the rim
    k = np.clip(np.searchsorted(s.g[:, 1], at) - 1, 0, s.n - 1)
    f = np.arange(len(k))
    u = ((at - s.g[k, 1]) / s.d[k, 1])[:, None]
    point = P[f, k] * (1 - u) + P[f, k + 1] * u
    beyond = np.asarray(out) + base - at                                      # not reached the neck yet, or past the tail
    c.hub -= point
    c.hub[:, 1] -= beyond
    c.hub[:, 2] += np.interp(at, s.g[:, 1], s.g[:, 2]) * 0


def spawn_emerge(s):
    """Out of the pit: the skull pushes through, looks for air, three pulls bring the body out ring by ring, it hangs by the
    hooks on the rim, swings, and lets go. Root: the middle of the rim, the way out is -Y. It ends with the marker
    release; the game drops the actor there and plays jump_loop."""
    c = Clip('spawn_emerge', 84, False, s)
    c.on_ground = False
    whole = s.g[-1, 1] - s.tail[s.h][1]
    out = whole * flow(c.t, (0, 0.02), (0.10, 0.20), (0.17, 0.17), (0.30, 0.45), (0.37, 0.43), (0.50, 0.76), (0.56, 0.75), (0.68, 1.0), (1, 1.0))
    seg = np.r_[-0.06, s.s, 1.05]
    swing = 15 * np.sin(TAU * 1.05 * (c.sec - 1.9)) * keys(c.t, (0.60, 0), (0.72, 1), (1, 0.75))
    free = hanging(c, out)
    c.pitch += swing[:, None] * soft(free / 0.5)
    look = flow(c.t, (0.08, 0), (0.20, 1), (0.30, -0.8), (0.42, 0.5), (0.55, 0))
    live = soft(free / 0.25)
    c.yaw += live * (np.outer(look, 30 * np.clip(1 - seg / 0.5, 0, 1)) + 11 * np.sin(TAU * (1.7 * c.sec[:, None] - 0.9 * seg)) * soft(free / 0.3))
    c.pitch[:, 0] += 26 * bump(c.t, 0.06, 0.36) + 24 * keys(c.t, (0.60, 0), (0.74, 1), (1, 0.8))
    push = np.gradient(out, c.sec)
    squeeze = np.exp(-((free[:, 1:-1] - 0.02) / 0.10) ** 2)
    c.lam *= 1 - 0.12 * squeeze * np.clip(push / 0.8, -0.4, 1)[:, None] + 0.05 * soft((free[:, 1:-1] - 0.1) / 0.4)
    c.gape += -6 + 24 * bump(c.t, 0.10, 0.30) + 15 * bump(c.t, 0.44, 0.60) + 20 * keys(c.t, (0.70, 0), (0.82, 1), (1, 0.4))
    c.grip += flow(c.t, (0, 26), (0.55, 26), (0.66, -26), (0.72, 24), (0.93, 24), (1, -20))
    c.roll += np.outer(flow(c.t, (0, 0), (0.25, 1), (0.5, -0.8), (0.75, 0.5), (1, 0)), 14 * np.clip(1 - seg, 0, 1))
    anchor(c, out)
    c.mark('birth', 0.10 * c.frames)
    c.mark('hold', 0.72 * c.frames)
    c.mark('release', c.frames)
    return c


def falling(c, phase):
    """In the air: a loose arch that writhes."""
    s = c.skeleton
    seg = np.r_[-0.06, s.s, 1.05]
    p = np.asarray(phase)[:, None]
    c.pitch = -46 * (0.45 - seg) + 9 * np.sin(TAU * (p - 0.7 * seg))
    c.pitch[:, 0] += 22
    c.yaw += 24 * np.sin(TAU * (p - 0.85 * seg) + 0.7)
    c.roll += 12 * np.sin(TAU * (p - 0.4 * seg))
    c.lam *= 1.04 + 0.03 * np.sin(TAU * (p - s.s))
    c.gape += 10 + 8 * np.sin(TAU * p[:, 0])
    c.grip += -18 + 10 * np.sin(TAU * p[:, 0] + 1)
    return c


def jump_loop(s):
    c = Clip('jump_loop', 21, True, s)
    c.on_ground = False
    falling(c, c.t)
    c.hub[:, 2] += AIR
    return c


def as_lift(a):
    """What is authored in pitch, as heights over the ground: it can then be mixed with what lies there."""
    s, c = a.skeleton, like(a)
    for name in ('yaw', 'roll', 'lam', 'gape', 'grip'):
        setattr(c, name, getattr(a, name).copy())
    P, _, _ = grooves(a)
    c.lift[:] = P[..., 2] - s.g[:, 2]
    c.hub[:, :2] = a.hub[:, :2]
    c.nod[:], c.wag[:] = a.pitch[:, 0] - pitches(c)[:, 0], a.pitch[:, -1] - pitches(c)[:, -1]
    return c


def jump_start(s):
    """It gathers its rings into a hump, throws the head up and springs: the ends leave the ground last. rise_cm: the actor."""
    c = Clip('jump_start', 18, False, s)
    off = 11
    air = falling(like(c), (c.sec - c.sec[-1]) / 0.7)
    air.hub[:, 2] += AIR
    air = as_lift(air)
    clear = air.lift.min(1)                                                  # its arch hangs over the root: that height comes after the spring
    air.lift -= clear[:, None]
    mix(c, resting(c, c.sec / 3.0), air, soft((c.t - 0.18) / 0.82))
    c.lift += (clear * soft((np.arange(c.frames + 1) - off) / (c.frames - off)))[:, None]
    load = flow(c.t, (0, 0), (0.36, 1), (0.44, 0.95), (0.64, -0.45), (1, 0))
    tighten(c, load, 18)
    c.lam *= 1 - 0.12 * load[:, None] * (0.6 + 0.4 * np.sin(np.pi * s.s))
    c.lift += 0.045 * np.outer(np.maximum(load, 0), np.sin(np.pi * s.sg) ** 2)
    c.nod += 14 * bump(c.t, 0.30, 0.95)
    c.grip += 20 * np.maximum(load, 0)
    up = np.maximum(c.sec - off / FPS, 0)
    c.facts['rise_cm'] = [round(float(v), 3) for v in 100 * (2.2 * up - 4.905 * up ** 2)]
    c.joins = {'start': ('idle', 0), 'end': ('jump_loop', 0)}
    c.mark('leave_ground', off)
    return c


def spawn_release(s):
    """The hooks let go: from the hanging pose of spawn_emerge to the arch of jump_loop. The actor moves to the body at the
    release, by actor_shift_m in the frame of the rim; from there it only falls."""
    birth, c = spawn_emerge(s), Clip('spawn_release', 12, False, s)
    c.on_ground = False
    a = falling(like(c), (c.sec - c.sec[-1]) / 0.7)
    w = soft(c.t)
    for name in ('yaw', 'roll', 'lam', 'gape', 'grip', 'pitch'):
        end, v = getattr(birth, name)[-1], getattr(a, name)
        going = (end - getattr(birth, name)[-2]) * FPS * 0.10 * (1 - np.exp(-c.sec / 0.10)).reshape(-1, *[1] * np.ndim(end))   # what moved goes on moving, and dies out
        k = w.reshape(-1, *[1] * np.ndim(end))
        setattr(c, name, (end + going) * (1 - k) + v * k)
    c.hub[:, 2] = AIR
    c.facts['actor_shift_m'] = [round(float(v), 4) for v in birth.hub[-1] - c.hub[0]]
    c.joins = {'start': ('spawn_emerge', birth.frames), 'end': ('jump_loop', 0)}
    return c


def jump_land(s):
    """It meets the ground belly first, front to back, flattens, shakes along its length, and gathers itself."""
    frames, at = 42, 3
    c = Clip('jump_land', frames, False, s)
    a = like(c)
    falling(a, c.sec / 0.7)
    a.hub[:, 2] += AIR
    b = as_lift(a)
    for name in CHANNELS:
        setattr(c, name, getattr(b, name))
    idle_ = resting(c, (c.sec - c.sec[-1]) / 3.0)
    x, target = np.linspace(0, 1, s.n + 1), np.diff(idle_.yaw, axis=1)
    bow = np.diff(s.g[:, 2] + idle_.lift, 2, axis=1) - np.diff(s.g[:, 2], 2)
    w = lambda k: soft((k / FPS - 0.25) / 0.6)

    def want(k):
        shock = np.interp(k / FPS, [0.05, 0.15, 0.5], [0, 1, 0]) * 7 * np.sin(TAU * (3 * k / FPS - 1.2 * x))
        return target[k] * w(k) + shock + c.facts['had'] * (1 - w(k))
    c.facts['had'] = 0.6 * np.diff(c.yaw[0])
    let_go(c, 0, want, lambda k: 8 + 8 * w(k), lambda k: bow[k] * w(k), lambda k: 60 + 500 * w(k), lambda k: a.lam[k] + (idle_.lam[k] - a.lam[k]) * soft(k / 14), throw=(np.zeros(2), -4.0, 0.0))
    del c.facts['had']
    u, end = soft((c.t - 0.05) / 0.5), soft((c.t - 0.36) / 0.62)
    for name in ('yaw', 'lift', 'lam', 'hub', 'nod', 'wag'):
        v, o = getattr(c, name), getattr(idle_, name)
        setattr(c, name, v + (o - v) * (end[:, None] if v.ndim == 2 else end))
    for name in ('roll', 'gape', 'grip'):
        v, o = getattr(c, name), getattr(idle_, name)
        setattr(c, name, v + (o - v) * (u[:, None] if v.ndim == 2 else u))
    k, over = np.arange(frames + 1)[:, None], lambda a_, b_: np.clip((np.arange(frames + 1)[:, None] - 2.5 * x - a_) / (b_ - a_), 0, 1)
    hop = lambda u_: np.sin(np.pi * u_) ** 1.5                                # soft flesh: the ends meet the ground first, the middle slaps last and comes back up
    c.lift += 0.055 * np.sin(np.pi * x) ** 1.3 * hop(over(1.0, 9.5)) + 0.014 * np.sin(np.pi * x) * hop(over(9.5, 16.0))
    c.lam *= 1 - 0.10 * hop(np.clip((k - 1) / 7, 0, 1)) + 0.04 * hop(np.clip((k - 7) / 9, 0, 1))
    c.nod += (11 * hop(np.clip((k - 1) / 7, 0, 1)) - 6 * hop(np.clip((k - 7) / 10, 0, 1)))[:, 0]
    c.wag -= 16 * hop(np.clip((k - 2) / 9, 0, 1))[:, 0]
    c.gape += 16 * flow(c.t, (0, 0), (0.12, 1), (0.3, 0.1), (0.5, 0))
    c.facts['impact'] = 'start'                                               # the actor falls at 4 m/s and the ground stops it here
    c.joins = {'start': ('jump_loop', 0), 'end': ('idle', 0)}
    c.mark('land', at)
    return c


def spawn_shake(s):
    """New born and wet: the shake runs from the head to the hooks and throws the fluid off, then the first look round."""
    c = Clip('spawn_shake', 66, False, s)
    seg = np.r_[-0.06, s.s, 1.05]
    run = np.exp(-((c.t[:, None] * 2.0 - 0.36 - 0.75 * np.maximum(seg, 0)) / 0.23) ** 2) * soft(c.t / 0.10)[:, None] * soft((1 - c.t) / 0.10)[:, None]
    buzz = np.sin(TAU * (6.5 * c.sec[:, None] - 0.8 * seg))
    c.roll += 30 * run * buzz
    c.yaw += 9 * run * np.cos(TAU * (6.5 * c.sec[:, None] - 0.8 * seg)) + 24 * np.outer(flow(c.t, (0.55, 0), (0.72, 1), (0.92, 0)), np.clip(1 - np.maximum(seg, 0) / 0.4, 0, 1))
    rear_up(c, flow(c.t, (0, 0), (0.10, 0.8), (0.40, 0.3), (0.66, 0.9), (0.94, 0), (1, 0)), 0.13)
    c.lift += 0.022 * ((run[:, 1:] + run[:, :-1]) / 2)
    c.gape += 12 * run[:, 0] + 8 * bump(c.t, 0.6, 0.85)
    c.grip += -26 * run[:, -1] * np.sign(buzz[:, -1]) * 0.6
    c.lam *= 1 + 0.03 * run[:, 1:-1]
    return over(c, np.ones(len(c.t)))


# ---- the set -------------------------------------------------------------------------------------------------------------

def parts():
    return [(idle,), (idle_sniff,), (stretch,), (idle_look,), (idle_roar,),
            (crawl,), (crawl, 'walk_backward', 0.0, -1, 'backward'), (crawl, 'walk_turn_left', 26.0, 1, 'left'), (crawl, 'walk_turn_right', -26.0, 1, 'right'),
            (slither,), (slither, 'run_turn_left', 70.0), (slither, 'run_turn_right', -70.0), (spin, 'left'), (spin, 'right'),
            (passage, 'walk_start', 'idle', 'walk', 21), (passage, 'run_start', 'idle', 'run', 27),
            *((passage, *way, k) for way in (('walk_stop', 'walk', 'idle', 24), ('run_stop', 'run', 'idle', 30), ('walk_to_run', 'walk', 'run', 21),
                                             ('run_to_walk', 'run', 'walk', 24)) for k in range(4)),
            (attack_bite,), (attack_leap,), (attack_latch,), (attack_tail,), (attack_spit,),
            (hit, 'flinch_front', 15, 0.0, 1.0), (hit, 'hit_reaction_left', 24, 1.0, 0.4), (hit, 'hit_reaction_right', 24, -1.0, 0.4),
            (death,), (death_right,), (death_forward,), (death_back,), (death_collapse,),
            (death_start,), (death_start, death_right), (death_start, death_forward), (death_start, death_back), (knockdown, 'back'), (knockdown, 'forward'),
            (sleep_enter,), (sleep_loop,), (sleep_exit,),
            (swim, 'swim_idle', 60), (swim, 'swim_forward', 24, 80.0), (swim, 'swim_turn_left', 24, 80.0, 60.0), (swim, 'swim_turn_right', 24, 80.0, -60.0),
            (spawn_emerge,), (spawn_release,), (jump_start,), (jump_loop,), (jump_land,), (spawn_shake,)]


def measure(c, D, G, H):
    s, n = c.skeleton, c.frames + 1
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 4), 'loop': c.loop, 'declared_speed_cm_s': round(c.speed, 3)}
    out['root_still'] = bool(np.abs(D[:, 0] - np.eye(3)).max() < 1e-9 and np.abs(H[:, 0] - s.head[0]).max() < 1e-9)
    out['closure'] = round(float(np.linalg.norm(H[-1] - H[0], axis=1).max() / s.height), 6)
    out['ring_length'] = [round(float(c.lam.min()), 3), round(float(c.lam.max()), 3)]
    used = [s.h, *s.ring, s.t]
    bend = [np.degrees(np.arccos(np.clip((np.trace(np.swapaxes(G[:, a], -1, -2) @ G[:, b], axis1=1, axis2=2) - 1) / 2, -1, 1))).max() for a, b in zip(used, used[1:])]
    out['largest_joint_deg'] = [round(float(max(bend)), 1), s.names[used[int(np.argmax(bend))]]]
    P, _, _ = grooves(c)
    mid = (P[:, 1:] + P[:, :-1]) / 2
    low = bellies(c)
    out['lowest_point_cm'] = round(float(low.min()) * 100, 2)
    leaves = next((k['frame'] for k in c.markers if k['name'] == 'leave_ground'), c.frames)
    out['nearest_ring_cm'] = round(float(low[:leaves + 1].min(1).max()) * 100, 2)      # how far the whole body is off the ground at most, until it springs
    gap = 9.0
    for i in range(s.n):                                                       # rings of one body that lie in each other
        for j in range(i + 5, s.n):
            gap = min(gap, float((np.linalg.norm(mid[:, i] - mid[:, j], axis=1) / (s.radius[i] + s.radius[j])).min()))
    out['coil_gap'] = round(gap, 3)
    if c.planted is not None:
        v, w = c.speed / 100, np.radians(c.turn_rate)
        a = w * c.sec
        way = np.stack([v / w * (1 - np.cos(a)), -v / w * np.sin(a)], -1) if w else np.stack([0 * a, -v * c.sec], -1)
        x = np.stack([np.cos(a)[:, None] * mid[..., 0] - np.sin(a)[:, None] * mid[..., 1], np.sin(a)[:, None] * mid[..., 0] + np.cos(a)[:, None] * mid[..., 1]], -1) + way[:, None]
        on = c.planted[1:] & c.planted[:-1]
        out['planted_slip_cm_per_frame'] = round(float((np.linalg.norm(np.diff(x, axis=0), axis=2) * on).max() * 100), 3)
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
    bad = []
    fall = 'simulated_from' in c.facts
    if c.loop and m['closure'] > 1e-4:
        bad.append(f"loop does not close: {m['closure']}")
    if not m['root_still']:
        bad.append('the root moves')
    if c.on_ground and m['lowest_point_cm'] < (-2.5 if fall else -1.5):
        bad.append(f"the mesh sinks {-m['lowest_point_cm']} cm into the ground")
    if c.on_ground and not fall and 'leap' not in c.name and m['nearest_ring_cm'] > 2.0:
        bad.append(f"the whole body floats {m['nearest_ring_cm']} cm over the ground")
    if m['largest_joint_deg'][0] > 40:
        bad.append(f"a joint bends {m['largest_joint_deg']}")
    if not 0.72 <= m['ring_length'][0] or m['ring_length'][1] > 1.28:
        bad.append(f"ring length {m['ring_length']}")
    if m['coil_gap'] < 0.74:
        bad.append(f"the coil passes through itself: {m['coil_gap']} of the two radii")
    if m.get('planted_slip_cm_per_frame', 0) > 0.6:
        bad.append(f"a ring on the ground slips {m['planted_slip_cm_per_frame']} cm in one frame")
    if m['edges_over_50pct']['share'] > 0.03:
        bad.append(f"skin stretch {m['edges_over_50pct']}")
    if m['freeze_frames'][0] > 8 and not c.name.startswith('death'):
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


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    c = part[0](_skeleton, *part[1:])
    if c.on_ground and c.pitch is None:
        settle(c)
    D, G, H = evaluate(c)
    m = measure(c, D, G, H)
    s, c.skeleton = c.skeleton, None
    return c, (D, H, place(s, G, H)), m


def author(s, workers=None, only=None):
    """Build, evaluate, measure and judge the set, the clips side by side. Returns (records, arrays for the Blender side)."""
    records, arrays = [], {}
    names = lambda p: (p[0].__name__, *(getattr(x, '__name__', x) for x in p[1:2]))
    todo = [p for p in parts() if not only or any(str(x) == o or str(x).startswith(o + '_') for o in only for x in names(p))]
    resting(Clip('_', 1, False, s))                                             # the hub offset of the idle, measured once
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    done = {c.name: result for c, result, _ in made}
    if len(done) != len(made):
        raise ValueError('duplicate clip names')
    loops = {c.name: c for c, _, _ in made}
    for c, (D, H, shift), m in made:
        c.skeleton = s
        travel = lambda k: (loops[k].travel, loops[k].speed / 100, loops[k].frames)
        m['joins'] = {}
        for end, (other, f) in c.joins.items():
            if other not in done:
                continue
            mine, theirs = H.copy(), done[other][1].copy()
            mine[..., 1] -= c.travel[:, None] / 100
            if end == 'start' and 'actor_shift_m' in c.facts:
                still = [k for k, n in enumerate(s.names) if n in ('root', 'position_marker')]
                mine += c.facts['actor_shift_m']                               # the game moves the actor at this change; the body stays where it is
                mine[:, still] -= c.facts['actor_shift_m']
            tr, v, k = travel(other)
            theirs[..., 1] -= (v * np.arange(k + 1) / FPS)[:, None]             # in the world: a loop moves on with its speed
            if loops[other].loop:
                lead = -v * k / FPS
                long = np.concatenate([theirs[:-1] - [0, lead, 0], theirs])     # the cycle before it, so frame 0 has a past
                at = f + k
                a, b = (mine[1] - mine[0], long[at + 1] - long[at]) if end == 'start' else (mine[-1] - mine[-2], long[at] - long[at - 1])
                usual = np.linalg.norm(np.diff(long, 2, axis=0), axis=2).max(0)
            elif end == 'start' and f > 1:                                      # it goes on where a clip that plays once ends
                a, b = mine[1] - mine[0], theirs[f] - theirs[f - 1]
                usual = np.linalg.norm(np.diff(theirs, 2, axis=0), axis=2).max(0)
            else:
                a, b, usual = 0 * H[0], 0 * H[0], np.zeros(len(H[0]))
            over_ = (np.linalg.norm(a - b, axis=1) - usual) * FPS
            gap = np.linalg.norm((mine[0] if end == 'start' else H[-1]) - done[other][1][f], axis=1).max()
            m['joins'][end] = {'to': other, 'gap_m': round(float(gap), 5), 'excess_m_s': round(float(max(0, over_.max())), 3), 'joint': s.names[int(over_.argmax())]}
        failures = judge(c, m)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': round(float(c.speed), 4),
                        'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': [round(float(v), 3) for v in c.travel] if np.any(c.travel) else None, 'gait': c.gait, 'direction': c.direction,
                        'turn_rate_deg_s': c.turn_rate, 'water_line_m': c.facts.get('water_line_m'), 'rise_cm': c.facts.get('rise_cm'), 'blend_s': c.facts.get('blend_s'), 'passage': c.facts.get('passage'), 'joins': {k: list(v) for k, v in c.joins.items()} or None,
                        'physics': None, 'solve': {k: v for k, v in c.facts.items()}, 'measured': m, 'failures': failures})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__head'] = q.from_matrix(D), shift, H
    return records, arrays
