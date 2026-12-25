"""Animation set of a hexapod with a pressure sac and a plated crust (the rig of hexapod_rig_stage.py).
System python: numpy + scipy. No Blender; the Blender side is hexapod_anim_blender.py, the stage tool hexapod_anim_stage.py.

Every clip is authored here from the measured skeleton; no outside clip is used. The curve helpers (turn, keys, flow, bump,
skin) are those of chain_quadruped_clips.py, the falls are limp_body.py with the joints of this body (TickBody).

Turns are right-handed degrees about the world axes of the rest pose, carried by the parent bone (creature toward -Y, its
left +X, up +Z): X positive pitches the head down, Y positive leans to its left, Z positive turns the head left. A clip holds
per sample the turn of every bone, the pelvis translation, and the translation of the sac's shell. Nothing is scaled.
  legs    the claw tip of every leg follows its path exactly. A leg works in its own upright plane: coxa and femur turn it
          about the vertical, femur, tibia and claw raise and bend it; the solve starts from the rest pose on every sample.
  sac     a bag of fluid: the sac bone hangs on the waist as a damped pendulum, the six pressure bones are springs that lag
          behind it (jelly), swell in throbs (press) and keep the volume; the crust plates ride on the skin between them.
  gait    alternating tripods with a small wave from the rear to the front leg of a side. A planted tip holds still in the
          world, in a turn too.
  falls   the blow is authored, then the body is dead weight; its legs curl in as a dead arachnid's do.
  changes starts, stops and changes of gait are clips of their own (hexapod_passages.py); BLENDS are the changes the game makes.
Locomotion is in place; travel_cm is the way the game moves the actor in a clip that travels."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree

try:
    from . import chain_quadruped_clips as q, limp_body, motion_continuity
    from .clip_pool import clip_pool
except ImportError:
    import chain_quadruped_clips as q
    import limp_body
    import motion_continuity
    from clip_pool import clip_pool

FPS = 30
turn, keys, flow, bump, skin, unit, exp_map, log_map = q.turn, q.keys, q.flow, q.bump, q.skin, q.unit, limp_body.exp_map, limp_body.log_map
WHERE = ('front', 'middle', 'rear')
LEGS = [(w, s) for w in WHERE for s in 'lr']
TRUNK = ('pelvis', 'chest', 'neck', 'head', 'sac')
PRESSURE = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0), 'right': (-1, 0, 0), 'top': (0, 0, 1), 'low': (0, 0, -1)}
SHELL = 0.85                       # share of the pressure bones on the free skin (hexapod_skeleton.weights)
REACH = 0.985
WALK, RUN, BACK = 45.0, 130.0, -30.0                              # cm/s, for a creature 0.6 m high
GAITS = {'walk': (19, 0.62, 0.042), 'run': (10, 0.50, 0.050)}     # frames of the cycle, share of it a claw stands, metres it lifts
SPACE = 'space'                    # the clips of one blend space, both going on in step, the weight passing in 0.25 s
TURN_BLEND_S = 0.3
BLENDS = [*(b for side in ('left', 'right') for b in (            # the changes animbp_graph.py makes between clips that do not join:
              ('idle', f'turn_{side}', TURN_BLEND_S), (f'turn_{side}', 'idle', TURN_BLEND_S),  # from, to, seconds of its Dead Blending
              ('walk', f'walk_turn_{side}', SPACE), (f'walk_turn_{side}', 'walk', SPACE),
              ('run', f'run_turn_{side}', SPACE), (f'run_turn_{side}', 'run', SPACE),
              ('swim_forward', f'swim_turn_{side}', SPACE), (f'swim_turn_{side}', 'swim_forward', SPACE))),
          ('idle', 'walk_backward', 0.3), ('walk_backward', 'idle', 0.3), ('walk_backward', 'walk_start', 0.3),
          ('idle', 'swim_idle', 0.3), ('swim_idle', 'idle', 0.3), ('walk', 'swim_forward', 0.3), ('swim_forward', 'walk', 0.3),
          ('swim_idle', 'swim_forward', SPACE), ('swim_forward', 'swim_idle', SPACE)]
TRIPOD = {('rear', 'l'): 0.0, ('middle', 'r'): 0.04, ('front', 'l'): 0.08,
          ('rear', 'r'): 0.5, ('middle', 'l'): 0.54, ('front', 'r'): 0.58}
CLEAR = {'front': 0.0, 'middle': 0.006, 'rear': 0.022}      # metres a gait sets the tips wider: the sac hangs over those knees
BANDS = {'walk': {'cycle_s': (0.4, 1.2), 'duty': (0.52, 0.72)}, 'run': {'cycle_s': (0.2, 0.8), 'duty': (0.38, 0.6)},
         'turn': {'cycle_s': (0.4, 1.4), 'duty': (0.5, 0.8)}, 'swim': {'cycle_s': (0.8, 2.5)}}
TIMES = {'idle': (2.0, 6.5), 'stretch': (2.5, 5.0), 'attack': (0.8, 2.6), 'flinch': (0.5, 0.5), 'hit': (0.5, 1.0), 'death': (1.0, 4.5),
         'knockdown': (2.0, 4.5), 'death_start': (0.4, 1.0), 'jump_start': (0.2, 0.5), 'jump_loop': (0.3, 1.5), 'jump_land': (0.3, 0.7),
         'sleep_enter': (1.5, 5.0), 'sleep_loop': (2.0, 10.0), 'sleep_exit': (1.5, 3.0)}


class Skeleton:
    """bones: {name: {'head', 'tail', 'parent', 'deform'}} in parent-first order, metres; mesh as in chain_quadruped_clips."""

    def __init__(self, bones, mesh=None):
        self.names = list(bones)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.parent = [self.index[b['parent']] if b['parent'] else -1 for b in bones.values()]
        if any(p >= i for i, p in enumerate(self.parent)):
            raise ValueError('bones must be listed parent first')
        self.head = np.array([b['head'] for b in bones.values()], float)
        self.tail = np.array([b['tail'] for b in bones.values()], float)
        self.chains = []                                           # limp_body asks for them; a hexapod has none
        self.legs = {}
        for w, s in LEGS:
            ids = [self.index[f'{part}_{w}_{s}'] for part in ('coxa', 'femur', 'tibia', 'claw')]
            points = np.vstack([self.head[ids], self.tail[ids[3]]])
            out = unit((points[4] - points[1]) * [1, 1, 0])
            self.legs[(w, s)] = {'ids': ids, 'solved': ids[:2], 'foot': ids[2], 'toe': ids[3], 'tip': points[4], 'v': np.diff(points, axis=0),
                                 'out': out, 'n': np.cross(out, [0, 0, 1.0]), 'side': 1 if s == 'l' else -1,
                                 'length': float(np.linalg.norm(np.diff(points[1:], axis=0), axis=1).sum())}
        self.sac = self.index['sac']
        self.mid = self.tail[self.sac]
        self.shell = [self.index[f'sac_{k}'] for k in PRESSURE]
        self.axes = np.array(list(PRESSURE.values()), float)
        self.radius = 2 * float(np.linalg.norm(self.head[self.shell[0]] - self.mid))
        self.plates = [i for i, n in enumerate(self.names) if n.startswith('plate_')]
        self.share = np.maximum(unit(self.head[self.plates] - self.mid) @ self.axes.T, 0) ** 2
        self.normal = unit(self.tail[self.plates] - self.head[self.plates])
        self.height = float(self.tail[:, 2].max())
        self.mesh = None
        if mesh is not None:
            V, T, rows, cols, vals, groups = mesh
            cols = np.array([self.index[g] for g in groups])[cols]
            W = csr_matrix((vals, (rows, cols)), shape=(len(V), len(self.names)))
            self.mesh = {'V': np.asarray(V, float), 'T': np.asarray(T), 'W': W, 'owner': np.asarray(W.argmax(1)).ravel()}
            self.height = float(np.ptp(self.mesh['V'][:, 2]))

    def verts(self, *stems):
        """Vertices whose strongest bone starts with one of the stems."""
        return np.flatnonzero(np.isin(self.mesh['owner'], [i for i, n in enumerate(self.names) if n.startswith(stems)]))


@dataclass
class Clip:
    name: str
    frames: int
    loop: bool
    skeleton: Skeleton
    rot: dict = field(default_factory=dict)      # bone -> (samples, 3) degrees
    move: np.ndarray = None                      # pelvis translation, metres
    shift: np.ndarray = None                     # (samples, 6, 3) translation of the pressure bones, rest axes, metres
    lift: np.ndarray = None                      # (samples, plates) metres a plate stands off the skin
    tip: dict = field(default_factory=dict)      # leg -> (samples, 3) offset of the claw tip from rest, metres
    claw: dict = field(default_factory=dict)     # leg -> (samples,) degrees the claw leans out of its rest slant
    knee: dict = field(default_factory=dict)     # leg -> (samples,) degrees of claw slant that keep the knee out of the sac
    given: dict = field(default_factory=dict)    # leg -> ((samples,) share, (samples, 4, 3, 3) turns) in place of the solve
    planted: dict = field(default_factory=dict)  # leg -> (samples,) bool
    speed: float = 0.0                           # cm/s, negative backward
    travel: np.ndarray = None                    # cm per sample
    markers: list = field(default_factory=list)
    gait: str = None
    turn_rate: float = 0.0                       # deg/s, positive to its left
    direction: str = None
    water_line: float = None
    joins: dict = field(default_factory=dict)    # 'start'/'end' -> (clip, sample)
    facts: dict = field(default_factory=dict)
    physics: tuple = None                        # (first, last sample, {bone id: world turns})
    bag: np.ndarray = None                       # (samples, 3) turn of the sac by its own weight, degrees; set by jelly

    def __post_init__(self):
        n = self.frames + 1
        self.t, self.f = np.linspace(0, 1, n), np.arange(n, dtype=float)
        self.move, self.travel, self.bag = np.zeros((n, 3)), np.zeros(n), np.zeros((n, 3))
        self.shift, self.lift = np.zeros((n, 6, 3)), np.zeros((n, len(self.skeleton.plates)))
        for leg in self.skeleton.legs:
            self.tip[leg], self.claw[leg], self.planted[leg] = np.zeros((n, 3)), np.zeros(n), np.ones(n, bool)

    def add(self, bone, x=0.0, y=0.0, z=0.0):
        r = self.rot.setdefault(bone, np.zeros((self.frames + 1, 3)))
        for axis, value in enumerate((x, y, z)):
            r[:, axis] += value

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame))})


# ---- the legs ----------------------------------------------------------------------------------------------------

def joint_turns(leg, a):
    """(samples, 4, 3, 3) turns of coxa, femur, tibia and claw from the angles a (samples, 5), radians: coxa and femur about
    the vertical, then femur, tibia and claw about the leg's own axis (positive raises the outer end)."""
    z, n = np.array([0, 0, 1.0]), leg['n']
    r = lambda k, axis: exp_map(a[:, k, None] * axis)
    return np.stack([r(0, z), r(1, z) @ r(2, n), r(3, n), r(4, n)], 1)


def solve_leg(leg, parent_rot, base, target, lean):
    """Turns (samples, 4, 3, 3) that bring the claw tip to target, the claw keeping its rest slant plus lean (degrees)."""
    v, n = leg['v'], leg['n']
    u = np.einsum('fji,fj->fi', parent_rot, target - base)
    a, lean = np.zeros((len(u), 5)), np.radians(lean)
    mobility = np.array([0.35, 1.0, 1.0, 1.0, 0.7])
    for _ in range(70):
        ca, sa = np.cos(a[:, 0]), np.sin(a[:, 0])
        hip = np.stack([ca * v[0, 0] - sa * v[0, 1], sa * v[0, 0] + ca * v[0, 1], np.full(len(u), v[0, 2])], -1)
        both = a[:, 0] + a[:, 1]
        cb, sb = np.cos(both), np.sin(both)
        axis = np.stack([cb * n[0] - sb * n[1], sb * n[0] + cb * n[1], np.zeros(len(u))], -1)
        yaw = exp_map(both[:, None] * np.array([0, 0, 1.0]))
        s2, s3 = a[:, 2] + a[:, 3], a[:, 2] + a[:, 3] + a[:, 4]
        seg = [np.einsum('fij,fj->fi', yaw, np.einsum('fij,j->fi', exp_map(w[:, None] * n), v[k + 1])) for k, w in enumerate((a[:, 2], s2, s3))]
        knee, ankle = hip + seg[0], hip + seg[0] + seg[1]
        p = ankle + seg[2]
        up = np.broadcast_to([0, 0, 1.0], p.shape)
        J = np.stack([np.cross(up, p), np.cross(up, p - hip), np.cross(axis, p - hip), np.cross(axis, p - knee), np.cross(axis, p - ankle)], -1)
        miss = u - p
        far = np.linalg.norm(miss, axis=1)
        want = np.zeros_like(a)
        want[:, 4] = lean - s2
        back = 0.35 * (want - a)
        JW = J * mobility
        A = np.einsum('fik,fjk->fij', JW, J) + 1e-7 * np.eye(3)
        pinv = np.einsum('k,fik,fij->fkj', mobility, J, np.linalg.inv(A))
        da = np.einsum('fkj,fj->fk', pinv, miss - np.einsum('fik,fk->fi', J, back)) + back
        a = a + da * np.minimum(1.0, 0.3 / np.maximum(np.abs(da).max(1, keepdims=True), 1e-9))
    return joint_turns(leg, a), far, a


def evaluate(clip, solve=True, slant=0.0):
    """Forward pass with the leg solve; slant: degrees added to clip.knee. Returns turns D (samples, bones, 3, 3), world turns G, heads H, log."""
    s = clip.skeleton
    n, nb = clip.frames + 1, len(s.names)
    D = np.tile(np.eye(3), (n, nb, 1, 1))
    for bone, r in clip.rot.items():
        D[:, s.index[bone]] = turn(r[:, 0], r[:, 1], r[:, 2])
    if np.any(clip.bag):
        D[:, s.sac] = exp_map(np.radians(clip.bag)) @ D[:, s.sac]
    offset = np.zeros((n, nb, 3))
    offset[:, s.shell] = clip.shift
    offset[:, s.plates] = SHELL * np.einsum('pk,fkj->fpj', s.share, clip.shift) + clip.lift[..., None] * s.normal
    G, H = np.empty((n, nb, 3, 3)), np.empty((n, nb, 3))
    leg_of = {leg['ids'][0]: key for key, leg in s.legs.items()}
    log = {'reach_clamped_frames': {}, 'leg_error_mm': 0.0}
    body = {s.index[b] for b in TRUNK}
    for b in range(nb):
        p = s.parent[b]
        if p < 0:
            G[:, b], H[:, b] = D[:, b], s.head[b]
            continue
        H[:, b] = H[:, p] + np.einsum('fij,fj->fi', G[:, p], s.head[b] - s.head[p] + offset[:, b])
        if s.names[b] == 'pelvis':
            H[:, b] += clip.move
        if b in leg_of and solve:
            key = leg_of[b]
            leg = s.legs[key]
            share, turns = clip.given.get(key, (np.zeros(n), None))
            knee = clip.knee.get(key, np.zeros(n)) + slant
            solved, miss, _ = solve_leg(leg, G[:, p], H[:, b], leg['tip'] + clip.tip[key], clip.claw[key] + knee)
            if turns is not None:
                turns = turns @ joint_turns(leg, np.radians(np.outer(knee, [0, 0, 0.5, -0.4, 0])))
                solved = q.between(solved, turns, np.broadcast_to(share, (n, 4) if np.ndim(share) == 2 else (n,))[..., None] if np.ndim(share) == 1 else share)
            D[:, leg['ids']] = solved
            live = share <= 0 if np.ndim(share) == 1 else share.max(1) <= 0
            if clip.physics:
                live[clip.physics[0]:clip.physics[1] + 1] = False
            miss = np.where(live, miss, 0)
            if (miss > 5e-4).any():
                log['reach_clamped_frames']['_'.join(key)] = int((miss > 5e-4).sum())
            log['leg_error_mm'] = max(log['leg_error_mm'], float(miss.max() * 1000))
        G[:, b] = np.einsum('fij,fjk->fik', G[:, p], D[:, b])
        if clip.physics and b in clip.physics[2]:
            first, last, given = clip.physics
            G[first:last + 1, b] = given[b][first:last + 1]
            for k in range(1, 5):                                  # four samples from the simulated bend to the solved one
                if last + k < n and b not in body:
                    G[last + k, b] = q.between(given[b][last], G[last + k, b], k / 5)
            D[first:last + 5, b] = np.einsum('fji,fjk->fik', G[first:last + 5, p], G[first:last + 5, b])
    log['leg_error_mm'] = round(log['leg_error_mm'], 3)
    return D, G, H, log


def tips_of(s, G, H):
    return {key: H[:, leg['toe']] + np.einsum('fij,j->fi', G[:, leg['toe']], leg['v'][3]) for key, leg in s.legs.items()}


def bent(leg, *deg):
    """Turns (samples, 4, 3, 3) of a leg from angles in degrees: coxa yaw, femur yaw, femur, tibia, claw. The yaws are mirrored:
    positive swings the leg toward the head on both sides."""
    a = np.radians(np.stack(np.broadcast_arrays(*(np.atleast_1d(np.asarray(d, float)) for d in deg)), -1))
    a[:, :2] *= -leg['side']
    return joint_turns(leg, a)


def carry(c, key, share, *deg):
    """Hold a leg by its joints instead of the ground: share 0..1 per sample."""
    n = c.frames + 1
    turns = np.broadcast_to(bent(c.skeleton.legs[key], *deg), (n, 4, 3, 3))
    share = np.broadcast_to(np.asarray(share, float), (n,))
    if key in c.given:
        old, before = c.given[key]
        turns, share = np.where((share >= old)[:, None, None, None], turns, before), np.maximum(old, share)
    c.given[key] = (share.copy(), turns.copy())
    c.planted[key] = c.planted[key] & (share <= 0)


def step(c, key, a, b, to, lift=0.045, lean=-10.0):
    """One step between the samples a and b: the tip leaves its place, swings over the ground and lands at offset to."""
    u = np.clip((c.f - a) / (b - a), 0, 1)
    go = u * u * (3 - 2 * u)
    start = c.tip[key].copy()
    c.tip[key] = start + (np.asarray(to, float) - start) * go[:, None]
    c.tip[key][:, 2] += lift * np.sin(np.pi * u ** 0.85) ** 1.2
    c.claw[key] += lean * np.sin(np.pi * u)
    c.planted[key] &= (c.f <= a) | (c.f >= b)
    c.mark(f'footstep_{key[0]}_{key[1]}', b)


# ---- the sac -----------------------------------------------------------------------------------------------------

def radial(s):
    return s.axes


def press(c, amount, wave=0.0, plates=0.35):
    """The sac swells by amount (metres, per sample), the crust plates stand off by a share of it. wave: samples the back of
    the sac is late behind the front."""
    s = c.skeleton
    amount = np.broadcast_to(np.asarray(amount, float), (c.frames + 1,))
    for k in range(6):
        late = wave * (0.5 + 0.5 * s.axes[k, 1])
        c.shift[:, k] += np.outer(np.interp(c.f - late, c.f, amount, period=c.frames if c.loop else None), s.axes[k])
    c.lift += np.maximum(amount, 0)[:, None] * plates


def heave(c, amount):
    """The volume moves up and down inside the bag: amount > 0 stands it up, the sides draw in."""
    amount = np.asarray(amount, float)
    for k, d in enumerate(c.skeleton.axes):
        c.shift[:, k] += np.outer(amount * (1.0 if d[2] else -0.5), d)


def jelly(c, bag_hz=2.3, shell_hz=(3.4, 4.3), damp=0.24, gain=1.0, ends=(0.0, 0.22), most=(9.0, 0.016)):
    """The sac gets mass. Its middle hangs on the waist as a damped pendulum, thrown by the way the body moves and pulled by
    gravity when the body leans; the shell lags behind that with six quicker springs. A loop is run until it repeats. ends:
    shares of the clip over which this is blended in and out (a clip that joins another starts and ends without it)."""
    s, n = c.skeleton, c.frames + 1
    c.bag[:] = 0
    _, G, H, _ = evaluate(c, solve=False)
    offset = np.zeros((n, 3))
    offset[:, 1] -= c.travel / 100
    loops, steps = (5, 10) if c.loop else (1, 10)
    span = np.arange(c.frames * loops + 1)
    tile = lambda x: x if loops == 1 else np.concatenate([x[:-1]] * loops + [x[-1:]])
    at = np.arange(c.frames * loops * steps + 1) / steps
    dt = 1 / FPS / steps
    G0 = G[:, s.sac]
    points = H[:, s.sac][:, None] + np.einsum('fij,kj->fki', G0, np.vstack([s.mid - s.head[s.sac], s.head[s.shell] - s.head[s.sac]])) + offset[:, None]
    if c.loop:
        points[-1] = points[0]
    curve = CubicSpline(span, tile(points), axis=0, bc_type='periodic' if c.loop else 'clamped')
    acc = np.clip(curve(at, 2) * FPS ** 2, -45, 45)
    g = np.array([0, 0, -9.81])
    lean = tile(g - np.einsum('fij,j->fi', G0, g))
    lean = np.stack([np.interp(at, span, lean[:, k]) for k in range(3)], -1)
    hz = np.r_[bag_hz, np.linspace(*shell_hz, 6)]
    om = (2 * np.pi * hz)[:, None]
    x, v, out = np.zeros((7, 3)), np.zeros((7, 3)), np.empty((len(at), 7, 3))
    for k in range(len(at)):
        out[k] = x
        pull = -om ** 2 * x - 2 * damp * om * v - acc[k] + 0.6 * lean[k]
        v = v + dt * pull
        x = x + dt * v
    got = out[::steps][-n:] * gain
    if c.loop:
        got = got + np.linspace(0, 1, n)[:, None, None] * (got[0] - got[-1])
    env = np.ones(n) if c.loop else keys(c.t, (0, 0 if ends[0] else 1), (max(ends[0], 1e-6), 1), (max(1 - ends[1], ends[0] + 2e-6), 1), (1 + 1e-6, 0 if ends[1] else 1))
    if ends[1] and not c.loop:
        env[-1] = 0
    got = np.einsum('fji,fkj->fki', G0, got) * env[:, None, None]
    r = s.mid - s.head[s.sac]
    swing = np.degrees(np.cross(np.broadcast_to(r, (n, 3)), got[:, 0]) / (r @ r))
    size = np.linalg.norm(swing, axis=1, keepdims=True)
    c.bag[:] = swing * np.tanh(size / most[0]) * most[0] / np.maximum(size, 1e-9)
    shell = got[:, 1:] - 0.35 * got[:, :1]
    out_ = np.einsum('fkj,kj->fk', shell, s.axes)
    shell = shell - out_.mean(1)[:, None, None] * s.axes           # the volume stays: no swelling by shaking
    size = np.linalg.norm(shell, axis=-1, keepdims=True)
    c.shift += shell * np.tanh(size / most[1]) * most[1] / np.maximum(size, 1e-9)
    rattle = np.abs(np.gradient(out_.mean(1))) + 0.15 * size[..., 0].max(1)
    if ends[1] and not c.loop:
        rattle = rattle * np.clip((c.frames - c.f) / 4, 0, 1)
    c.lift += np.minimum(0.25 * rattle, 0.004)[:, None] * (0.5 + 0.5 * np.sin(1.7 * np.arange(len(s.plates))))
    return c


# ---- shared poses ------------------------------------------------------------------------------------------------

def stance(c):
    """The pose every clip starts from: a little lower on bent legs than the rest pose, the head up, the hooks open."""
    c.move[:, 2] -= 0.008
    c.add('neck', x=-5)
    c.add('head', x=-3)
    for s, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{s}', z=6 * d)


def snapshot(c, f=0):
    return {'rot': {b: r[f].copy() for b, r in c.rot.items()}, 'move': c.move[f].copy(), 'shift': c.shift[f].copy(), 'lift': c.lift[f].copy(),
            'bag': c.bag[f].copy(), 'tip': {k: v[f].copy() for k, v in c.tip.items()}, 'claw': {k: v[f] for k, v in c.claw.items()}}


def lay(c, pose, env=1.0):
    env = np.broadcast_to(np.asarray(env, float), c.t.shape)
    for bone, r in pose['rot'].items():
        c.add(bone, *np.outer(env, r).T)
    c.move += np.outer(env, pose['move'])
    c.shift += env[:, None, None] * pose['shift']
    c.lift += np.outer(env, pose['lift'])
    c.add('sac', *np.outer(env, pose['bag']).T)
    for k in c.skeleton.legs:
        c.tip[k] += np.outer(env, pose['tip'][k])
        c.claw[k] += env * pose['claw'][k]


def opened(s, name, frames, breaths=1, env=1.0):
    """A clip on the first pose of the idle that keeps breathing."""
    c = Clip(name, frames, False, s)
    lay(c, idle_start(s))
    breathe(c, breaths, env)
    return c


def closed(c):
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


def breathe(c, cycles, env=1.0, deep=0.0055):
    """Slow breaths with the double throb of a heart in them, as a change from the first sample of the loop."""
    w = 2 * np.pi * cycles * c.t
    throb = np.maximum(0, np.sin(3 * w)) ** 6 + 0.6 * np.maximum(0, np.sin(3 * w - 1.0)) ** 6
    curve = deep * (1 - np.cos(w)) / 2 + 0.0022 * throb
    press(c, (curve - curve[0]) * env, wave=2.5)


_pose = {}


def idle_start(s):
    if 'idle' not in _pose:
        _pose['idle'] = snapshot(idle(s), 0)
    return _pose['idle']


def body_verts(s):
    if 'body' not in _pose:
        _pose['body'] = s.verts('pelvis', 'chest', 'neck', 'head', 'jaw', 'sac', 'plate')
    return _pose['body']


def lowest(c, verts, frames=None, G=None, H=None):
    s = c.skeleton
    if G is None:
        _, G, H, _ = evaluate(c)
    return np.array([float(skin(s, G, H, int(f), verts)[:, 2].min()) for f in (c.f if frames is None else frames)])


def rest_on(c, down, sink=0.006, rounds=3):
    """Lower the body by the envelope down until its belly lies on the ground where down is 1."""
    belly = c.skeleton.verts('pelvis', 'chest', 'sac')
    lying = np.flatnonzero(down > 0.999)
    probe = sorted({int(lying[0]), int(lying[len(lying) // 2]), int(lying[-1])})
    for _ in range(rounds):
        c.move[:, 2] -= (lowest(c, belly, probe).min() + sink) * down


def clear_ground(c, sink=0.008, rounds=3):
    """Lift the frames where the body or a leg that is not planted would pass through the ground."""
    f = c.f
    for _ in range(rounds):
        lack = np.maximum(0, -sink - lowest(c, body_verts(c.skeleton)))
        if lack.max() < 0.001:
            return
        c.move[:, 2] += (np.exp(-0.5 * ((f[:, None] - f[None]) / 1.5) ** 2) * lack[None]).max(1)


def chin_up(c, sink=0.002, rounds=5):
    """Raise the neck and the head on the frames where the face would go into the ground."""
    s = c.skeleton
    if 'face' not in _pose:
        _pose['face'] = s.verts('head', 'jaw')
    near = np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.5) ** 2)
    for _ in range(rounds):
        lack = np.maximum(0, -sink - lowest(c, _pose['face']))
        if lack.max() < 0.001:
            return
        up = (near * lack[None]).max(1) / 0.0035                   # degrees: the face is 0.2 m in front of the neck
        c.add('neck', x=-0.6 * up)
        c.add('head', x=-0.4 * up)


def keep_feet(c, rounds=6):
    """Bring the body nearer to the planted tips on the frames where a leg would be pulled off the ground."""
    s = c.skeleton
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        push = np.zeros((c.frames + 1, 3))
        for key, tip in tips_of(s, G, H).items():
            hold = c.planted[key] & (c.given[key][0] <= 0 if key in c.given else True)
            gap = (s.legs[key]['tip'] + c.tip[key] - tip) * hold[:, None]
            push += np.where(np.linalg.norm(gap, axis=1, keepdims=True) > 3e-4, gap, 0)
        if np.abs(push).max() < 4e-4:
            return
        near = np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.5) ** 2)
        c.move += 1.2 * near @ push / near.sum(1)[:, None] * np.minimum(1, 6 * np.minimum(c.t, 1 - c.t) if not c.loop else 1)[:, None]


def leg_skin(s, key):
    """Vertices that show whether a leg is in the sac: every third one of its outer skin."""
    if key not in _pose:
        ids = s.legs[key]['ids'][1:]
        own = np.flatnonzero(np.isin(s.mesh['owner'], ids))
        tree, radius = sac_map(s)
        x = s.mesh['V'][own] - s.mid
        r = np.linalg.norm(x, axis=1)
        _pose[key] = own[r > radius[tree.query(x / r[:, None])[1]] + 0.004][::3]
    return _pose[key]


KNEES = np.arange(-60.0, 61.0, 12.0)      # degrees of claw slant tried to take a knee out of the sac


def clear_sac(c, free=0.004):
    """The sac hangs over the knees. Where a leg would stand in it the claw is slanted about its planted tip, so the knee goes
    down and out (a leg held by its joints lowers its femur and straightens): per leg the least slant, smooth in time, that
    clears the skin, on top of the slant the clip has already. The ends of a clip keep their pose unless it is a gait."""
    s, n = c.skeleton, c.frames + 1
    if c.physics:
        return
    held_end = c.loop or 'end' in c.joins
    keys_ = list(s.legs)
    cost = np.zeros((len(KNEES), len(keys_), n))
    for i, slant in enumerate(KNEES):
        _, G, H, _ = evaluate(c, slant=slant)
        tips = tips_of(s, G, H)
        for k, key in enumerate(keys_):
            deep = np.array([leg_depth(s, G, H, f, leg_skin(s, key), slice(None)) for f in range(n)])
            miss = np.linalg.norm(tips[key] - s.legs[key]['tip'] - c.tip[key], axis=1) * (c.given[key][0] <= 0 if key in c.given else 1.0)
            cost[i, k] = (np.maximum(deep - free, 0) * 1000) ** 2 + 0.02 * slant ** 2 + (np.maximum(miss - 3e-4, 0) * 3000) ** 2
    if not c.gait:
        cost[:, :, [0, -1] if held_end else [0]] += 1e6 * (KNEES != 0)[:, None, None]
    change = 0.05 * (KNEES[:, None] - KNEES[None]) ** 2
    for k, key in enumerate(keys_):
        run = np.tile(cost[:, k, :-1], 3) if c.loop else cost[:, k]
        best, back = run[:, 0], []
        for f in range(1, run.shape[1]):
            way = best[None] + change
            back.append(way.argmin(1))
            best = way.min(1) + run[:, f]
        path = [int(best.argmin())]
        for b in reversed(back):
            path.append(int(b[path[-1]]))
        got = KNEES[path[::-1]]
        near = np.exp(-0.5 * (np.arange(-3, 4) / 1.2) ** 2)
        got = np.convolve(np.pad(got, 3, mode='edge'), near / near.sum(), 'valid')
        if c.loop:
            got = np.append(got[n - 1:2 * n - 2], got[n - 1])
        if not c.gait:
            got = got * np.clip(np.minimum(c.f, c.frames - c.f if held_end else c.f) / 3, 0, 1)
        c.knee[key] = c.knee.get(key, 0.0) + got


# ---- idle and its breaks -----------------------------------------------------------------------------------------

def idle(s):
    """The weight rolls over six legs once per loop, the bag swings after it, two breaths with a heartbeat in them, the head
    feels from side to side with a twitch, the hooks work."""
    c = Clip('idle', 108, True, s)
    stance(c)
    w = 2 * np.pi * c.t
    c.move += np.stack([0.011 * np.sin(w), 0.007 * np.sin(w + 1.1), -0.004 * (1 - np.cos(2 * w)) / 2], -1)
    c.add('pelvis', x=1.6 * np.sin(w + 1.9), y=2.6 * np.sin(w + 0.5), z=2.2 * np.sin(w - 0.4))
    c.add('chest', y=-1.2 * np.sin(w - 0.2), z=1.4 * np.sin(w - 0.9))
    twitch = bump(c.t, 0.30, 0.36) - 0.7 * bump(c.t, 0.37, 0.43) + 0.8 * bump(c.t, 0.78, 0.83)
    c.add('neck', x=2.2 * np.sin(2 * w - 0.8), z=6.5 * np.sin(w - 1.3))
    c.add('head', x=-1.5 * np.sin(2 * w - 1.6) - 2 * twitch, y=4 * np.sin(w - 1.9) + 5 * twitch, z=6.5 * np.sin(w - 1.9) + 3 * twitch)
    chew = np.maximum(0, np.sin(4 * w)) ** 3
    c.add('jaw_l', z=5 * chew + 3 * np.sin(2 * w))
    c.add('jaw_r', z=-5 * np.maximum(0, np.sin(4 * w - 0.6)) ** 3 - 3 * np.sin(2 * w))
    breathe(c, 2)
    return jelly(c)


def stretch(s):
    """It stretches front, then rear: the front legs reach far out and press, the chest sinks and the bag is pushed up; then it
    draws itself forward, the rear legs drag long behind, and a shudder runs through the sac."""
    c = opened(s, 'stretch', 126, 2, env=0.6)
    f = c.f
    bow = flow(f, (0, 0), (20, 0), (46, 1), (62, 1), (80, 0), (126, 0))
    pull = flow(f, (0, 0), (66, 0), (86, 1), (96, 1), (112, 0), (126, 0))
    for key, a, d in ((('front', 'l'), 6, 1), (('front', 'r'), 14, -1)):
        home = c.tip[key][0].copy()
        step(c, key, a, a + 9, home + [0.018 * d, -0.052, 0])
        step(c, key, a + 74, a + 83, home)
    tremble = np.sin(2 * np.pi * 8 * f / FPS) * np.maximum(bump(f, 46, 64), 0.7 * bump(f, 84, 98))
    c.move += np.outer(bow, [0, 0.030, -0.006]) + np.outer(pull, [0, -0.042, 0.004])
    c.add('pelvis', x=10 * bow - 6 * pull + 0.4 * tremble)
    c.add('chest', x=5 * bow - 4 * pull)
    c.add('neck', x=-16 * bow - 6 * pull)
    c.add('head', x=-12 * bow - 4 * pull + 1.2 * tremble)
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * (22 * bow + 3 * tremble * bow))
    press(c, 0.010 * bow - 0.004 * pull)
    heave(c, 0.012 * bow)
    shake = np.sin(2 * np.pi * (f - 98) / 6) * bump(f, 97, 124)
    c.add('pelvis', y=3.5 * shake, z=2 * shake)
    c.add('head', y=-7 * shake)
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.12)))


def idle_look(s):
    """Something moved: the body rises on its legs, the head snaps to its left, tilts, then swings over to the right; a front
    leg lifts off and feels into the air after it."""
    c = opened(s, 'idle_look', 120, 2, env=0.8)
    f = c.f
    gaze = lambda late: flow(f - late, (-9, 0), (8, 0), (14, 1), (44, 0.9), (54, -1), (92, -0.85), (108, 0), (120, 0))
    up = flow(f, (0, 0), (6, 0), (14, 1), (44, 0.8), (54, 1), (92, 0.8), (112, 0), (120, 0))
    tilt = flow(f, (0, 0), (20, 0), (25, 1), (38, 1), (44, 0), (66, 0), (71, -1), (84, -0.9), (92, 0), (120, 0))
    c.add('head', x=-6 * up, y=13 * tilt, z=16 * gaze(0))
    c.add('neck', x=-9 * up, y=4 * tilt, z=17 * gaze(2))
    c.add('chest', z=6 * gaze(4))
    c.add('pelvis', x=-5 * up, z=5 * gaze(5), y=-2 * gaze(6))
    c.move += np.stack([0.010 * gaze(6), 0 * f, 0.012 * up], -1)
    feel = flow(f, (0, 0), (56, 0), (66, 1), (86, 1), (98, 0), (120, 0))
    key = ('front', 'r')
    c.tip[key] += np.outer(feel, [-0.080, -0.055, 0.10]) + np.stack([0.018 * np.sin(2 * np.pi * f / 13), 0.012 * np.sin(2 * np.pi * f / 9), 0.016 * np.sin(2 * np.pi * f / 11)], -1) * (feel ** 2)[:, None]
    c.claw[key] += 28 * feel
    c.planted[key] &= feel <= 0
    c.mark('footstep_front_r', 98)
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * 14 * bump(f, 66, 92) * (0.7 + 0.3 * np.sin(2 * np.pi * f / 5)))
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.12)))


def idle_groom(s):
    """The spider's habit: it leans back on four legs, brings both front claws to the hooks and rubs them against each other."""
    c = opened(s, 'idle_groom', 132, 2, env=0.8)
    f = c.f
    back = flow(f, (0, 0), (6, 0), (26, 1), (104, 1), (124, 0), (132, 0))
    c.add('pelvis', x=-11 * back)
    c.move += np.outer(back, [0, 0.030, 0.004])
    rub = np.sin(2 * np.pi * f / 11) * bump(f, 26, 106) ** 0.4
    for key, d, a in ((('front', 'l'), 1, 10), (('front', 'r'), -1, 16)):
        go = flow(f, (0, 0), (a, 0), (a + 14, 1), (94 + a / 2, 1), (110 + a / 2, 0), (132, 0))
        mouth = np.array([0.030 * d, -0.375, 0.125]) - s.legs[key]['tip']
        c.tip[key] += (mouth - c.tip[key][0]) * go[:, None] + np.stack([0.006 * d * np.sin(2 * np.pi * f / 5.5), 0.016 * d * rub, 0.024 * d * rub], -1) * go[:, None]
        c.claw[key] += -46 * go
        c.planted[key] &= go <= 0
        c.mark(f'footstep_front_{key[1]}', 110 + a / 2)
    c.add('neck', x=8 * back + 3 * rub)
    c.add('head', x=10 * back, y=6 * rub, z=4 * rub)
    c.add('jaw_l', z=9 * np.maximum(rub, 0) * back)
    c.add('jaw_r', z=-9 * np.maximum(-rub, 0) * back)
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.1)))


def idle_pulse(s):
    """The furnace acts up: three throbs, each stronger, lift the crust plates; it braces on wide legs and shudders, then the
    pressure falls and it breathes out."""
    c = opened(s, 'idle_pulse', 114, 1, env=0.4)
    f = c.f
    swell = 0.007 * bump(f, 10, 28) + 0.013 * bump(f, 26, 48) + 0.021 * bump(f, 44, 76) - 0.006 * bump(f, 78, 104)
    brace = flow(f, (0, 0), (8, 0), (40, 0.6), (58, 1), (70, 0.9), (92, 0), (114, 0))
    tremble = np.sin(2 * np.pi * 10 * f / FPS) * bump(f, 40, 76) ** 2
    press(c, swell + 0.0012 * tremble, wave=3, plates=0.42)
    c.move[:, 2] += -0.014 * brace + 0.0015 * tremble
    c.add('pelvis', x=4 * brace + 0.5 * tremble, y=0.8 * tremble)
    c.add('neck', x=-9 * brace, z=6 * bump(f, 80, 106))
    c.add('head', x=-12 * brace + 1.5 * tremble, z=6 * bump(f, 82, 108))
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * (20 * brace + 3 * tremble))
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.12)))


# ---- locomotion --------------------------------------------------------------------------------------------------

def gait(c, duty, lift, speed, rate=0.0, order=None, wide=0.0, clear=1.0, ahead=None, front=0.0):
    """Tip paths of a tripod cycle while the game moves the actor at speed (cm/s) and turns it at rate (deg/s, left positive).
    wide, ahead: metres the contact lies outside and in front of the rest place (ahead by leg row); clear: share of CLEAR; front:
    the same for the front tips alone, to the side (a turn swings them past the head)."""
    s = c.skeleton
    cycle_s, v, w = c.frames / FPS, speed / 100, np.radians(rate)
    down_s, air_s = duty * cycle_s, (1 - duty) * cycle_s
    for key, start in (order or TRIPOD).items():
        leg = s.legs[key]
        x0 = leg['tip'][:2] + (wide + clear * CLEAR[key[0]]) * leg['out'][:2] + [front * leg['side'] * (key[0] == 'front'), -(ahead or {}).get(key[0], 0.0)]

        def at(tau):
            tau = np.asarray(tau, float)
            if not w:
                return x0 + np.stack([0 * tau, v * tau], -1)
            centre, a = np.array([v / w, 0]), -w * tau
            d = x0 - centre
            return centre + np.stack([np.cos(a) * d[0] - np.sin(a) * d[1], np.sin(a) * d[0] + np.cos(a) * d[1]], -1)
        speed_at = lambda tau: (at(tau + 1e-4) - at(tau - 1e-4)) / 2e-4
        ph = (c.t - start) % 1.0
        ph[np.isclose(ph, 1.0)] = 0.0
        down = ph < duty - 1e-9
        u = np.clip((ph - duty) / (1 - duty), 0, 1)[:, None]
        a, b, va, vb = at(down_s / 2), at(-down_s / 2), speed_at(down_s / 2) * air_s, speed_at(-down_s / 2) * air_s
        swing = (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * va + (3 * u ** 2 - 2 * u ** 3) * b + (u ** 3 - u ** 2) * vb
        path = np.where(down[:, None], at((ph - duty / 2) * cycle_s), swing)
        c.tip[key][:, :2] += path - leg['tip'][:2]
        u = u[:, 0]
        c.tip[key][:, 2] += np.where(down, 0, lift * np.sin(np.pi * u ** 0.8) ** 1.3)
        c.claw[key] += np.where(down, 0, -22 * np.sin(np.pi * u) * (1 - u) + 16 * np.sin(np.pi * u) * u)
        c.planted[key] = down
        c.mark(f'footstep_{key[0]}_{key[1]}', round(start * c.frames) % c.frames)


def scuttle(c, bob, sway, nod, lean=0.0, look=0.0):
    """The body over the tripods: two small bounces and one roll per cycle, the head steadier than the chest."""
    w = 2 * np.pi * c.t
    c.move += np.stack([0.8 * sway * np.sin(w + 0.3), 0.35 * bob * np.sin(2 * w + 0.9), bob * np.sin(2 * w - 0.7)], -1)
    c.add('pelvis', x=nod * np.sin(2 * w + 0.4), y=lean + 230 * sway * np.sin(w + 0.1), z=300 * sway * np.sin(w - 0.6) + 0.35 * look)
    c.add('chest', y=-120 * sway * np.sin(w - 0.4), z=0.5 * look - 160 * sway * np.sin(w - 0.8))
    c.add('neck', x=-0.8 * nod * np.sin(2 * w + 0.1), z=1.1 * look - 160 * sway * np.sin(w - 0.9), y=-0.4 * lean)
    c.add('head', x=-0.8 * nod * np.sin(2 * w - 0.5), z=1.1 * look, y=-0.5 * lean - 110 * sway * np.sin(w - 0.9))
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * 4 * np.sin(2 * w + 0.7 * d))


def locomotion(s, name, frames, duty, lift, speed, rate=0.0, family='walk', direction=None, **body):
    c = Clip(name, frames, True, s, speed=speed, gait=family, turn_rate=rate, direction=direction)
    stance(c)
    fast = family == 'run'
    c.move[:, 2] -= 0.012 if fast else 0.004
    c.add('pelvis', x=2.5 if fast else 0)
    c.add('neck', x=-6 if fast else 0)
    order = TRIPOD if speed >= 0 else {k: (1 - v + 0.58) % 1.0 for k, v in TRIPOD.items()}
    gait(c, duty, lift, speed, rate, order, wide=0.006 if fast else 0.0, clear=0.4 if fast else 0.8, ahead={'rear': 0.024 if fast else 0.006}, front=0.012 if rate else 0.0)
    scuttle(c, look=np.sign(rate) * (9 if fast else 11) if rate else 0.0, lean=np.sign(rate) * (3.5 if fast else 1.5) if rate else 0.0, **body)
    throb = 0.0035 * np.sin(2 * np.pi * c.t - 0.5)
    press(c, throb, wave=1.5)
    return jelly(c, gain=0.8 if fast else 1.0)


def walk(s, name='walk', rate=0.0, direction='forward'):
    return locomotion(s, name, *GAITS['walk'], WALK, rate, 'walk', direction, bob=0.0045, sway=0.0085, nod=1.3)


def run(s, name='run', rate=0.0, direction='forward'):
    return locomotion(s, name, *GAITS['run'], RUN, rate, 'run', direction, bob=0.0070, sway=0.0065, nod=1.8)


def walk_backward(s):
    return locomotion(s, 'walk_backward', 21, 0.64, 0.036, BACK, 0.0, 'walk', 'backward', bob=0.0040, sway=0.0085, nod=1.1)


def turn_in_place(s, side, rate=70.0):
    sign = 1 if side == 'left' else -1
    c = Clip(f'turn_{side}', 20, True, s, gait='turn', turn_rate=sign * rate, direction=side)
    stance(c)
    c.move[:, 2] -= 0.004
    gait(c, 0.62, 0.038, 0.0, sign * rate, front=0.050)
    scuttle(c, 0.0035, 0.0080, 1.0, lean=sign * 1.5, look=sign * 9)
    press(c, 0.003 * np.sin(2 * np.pi * c.t), wave=1.5)
    c.facts['blend_s'] = TURN_BLEND_S
    return jelly(c)


# ---- jump --------------------------------------------------------------------------------------------------------

AIR = {'front': (6, 14, 20, 22, 6), 'middle': (0, 0, 20, 20, 8), 'rear': (-4, -10, 4, 30, 14)}      # spread and trailing


def airborne(c, share, flutter=0.0):
    for key in c.skeleton.legs:
        a = AIR[key[0]]
        ph = {'front': 0, 'middle': 1.4, 'rear': 2.7}[key[0]] + (0 if key[1] == 'l' else 0.8)
        wave = np.sin(2 * np.pi * c.t * (1 if c.loop else 2) - ph) + np.sin(ph)
        carry(c, key, share, a[0], a[1] + 3 * flutter * wave, a[2] + 5 * flutter * wave, a[3] + 6 * flutter * wave, a[4])


def jump_start(s):
    """It drops into its legs, the bag squashed, and all six throw it up; the legs trail as it leaves the ground."""
    c = opened(s, 'jump_start', 15, 0)
    f = c.f
    load = flow(f, (0, 0), (5, 1), (9, 0), (15, 0))
    leave = flow(f, (0, 0), (5.5, 0), (9, 0.75), (13, 1), (15, 1))
    c.move[:, 2] += -0.045 * load + 0.075 * leave
    c.move[:, 1] += 0.012 * load
    c.add('pelvis', x=3 * load - 7 * leave)
    c.add('neck', x=-6 * load)
    c.add('head', x=-4 * load)
    u = np.clip((f - 7) / 8, 0, 1)                                 # the legs come to rest in the air: the loop begins there
    airborne(c, u ** 3 * (10 - 15 * u + 6 * u * u))
    heave(c, -0.014 * load + 0.010 * leave)
    c.mark('take_off', 8)
    c.joins = {'start': ('idle', 0), 'end': ('jump_loop', 0)}
    jelly(c, gain=0.8, ends=(0.0, 0.3))
    return c


def air_pose(c):
    """What the jump clips share while the ground is gone."""
    lay(c, idle_start(c.skeleton))
    c.move[:, 2] += 0.075
    c.add('pelvis', x=-7)
    heave(c, np.full(c.frames + 1, 0.010))


def jump_loop(s):
    c = Clip('jump_loop', 24, True, s)
    air_pose(c)
    w = 2 * np.pi * c.t
    airborne(c, 1.0, flutter=1.0)
    c.add('pelvis', x=1.2 * np.sin(w), y=1.5 * (np.cos(w) - 1))
    c.add('head', x=2 * np.sin(w), z=3 * np.sin(w))
    heave(c, 0.004 * np.sin(w))
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * 6 * (1 - np.cos(w)) / 2)
    return c


def jump_land(s):
    """Six tips meet the ground, the legs give, the bag goes flat and wide, then stands up again and quivers."""
    c = opened(s, 'jump_land', 20, 0)
    f = c.f
    air = keys(f, (0, 1), (3, 0), (20, 0))
    airborne(c, air)
    sunk = flow(f, (0, 0), (2, 0), (6, 1), (11, 0.15), (15, -0.12), (20, 0))
    c.move[:, 2] += 0.075 * keys(f, (0, 1), (3, 0), (20, 0)) - 0.055 * sunk
    c.add('pelvis', x=-7 * keys(f, (0, 1), (5, 0), (20, 0)) + 4 * sunk)
    c.add('neck', x=-9 * sunk)
    c.add('head', x=-7 * sunk)
    heave(c, 0.010 * keys(f, (0, 1), (3, 0), (20, 0)) - 0.024 * flow(f, (0, 0), (3, 0), (7, 1), (12, -0.45), (16, 0.15), (20, 0)))
    for key in s.legs:
        c.mark(f'footstep_{key[0]}_{key[1]}', 3)
    chin_up(c)
    keep_feet(c)
    c.joins = {'start': ('jump_loop', 0), 'end': ('idle', 0)}
    c.facts['impact'] = 'start'                                    # the ground stops the actor here, the body falls on into its legs
    return c


# ---- swim --------------------------------------------------------------------------------------------------------

def swim(s, name, frames, cycles, power, speed=0.0, rate=0.0, direction=None):
    """The bag floats it: the body hangs under the sac, the head held out of the water, the six legs row in two tripods."""
    c = Clip(name, frames, True, s, speed=speed, gait='swim', turn_rate=rate, direction=direction, water_line=0.105)
    w = 2 * np.pi * c.t
    c.add('pelvis', x=-9 + 1.5 * np.sin(2 * w), y=2.5 * np.sin(w) + np.sign(rate) * 5, z=np.sign(rate) * 4)
    c.add('neck', x=-13 + 1.5 * np.sin(2 * w - 0.8), z=3 * np.sin(w - 0.6) + np.sign(rate) * 11)
    c.add('head', x=2 - 1.5 * np.sin(2 * w - 1.2), z=3 * np.sin(w - 1.1) + np.sign(rate) * 11)
    c.move += np.stack([0.006 * np.sin(w), 0.008 * np.sin(2 * cycles * w), 0.010 * np.sin(2 * w - 0.5) - 0.004], -1)
    for key, start in TRIPOD.items():
        leg = s.legs[key]
        inner = 1.0 if not rate else (0.55 if np.sign(rate) * leg['side'] > 0 else 1.25)
        ph = 2 * np.pi * (cycles * c.t - start)
        sweep, feather = np.cos(ph), np.sin(ph)                    # sweep +1 ahead; feather > 0: the stroke back under water
        base = {'front': 8, 'middle': 0, 'rear': -10}[key[0]]
        carry(c, key, 1.0, 3 * sweep * power * inner, base + 19 * sweep * power * inner, -8 - 11 * feather * power, -14 + 15 * feather * power - 6 * sweep, -8 + 12 * feather * power)
        c.planted[key][:] = False
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * (8 + 4 * np.sin(2 * w)))
    press(c, 0.006 + 0.004 * np.sin(w), wave=3)
    return jelly(c)


# ---- sleep -------------------------------------------------------------------------------------------------------

TUCK = {'front': (-0.065, 0.030, -10), 'middle': (-0.050, 0.0, -30), 'rear': (-0.020, 0.0, -45)}   # tips drawn in: along the leg, along y; slant of the claw


def tucked(s):
    """Belly on the ground, the six legs folded close with the knees up, the bag sagging over it."""
    if 'sleep' in _pose:
        return _pose['sleep']
    c = Clip('_sleep', 4, False, s)
    stance(c)
    for key, leg in s.legs.items():
        c.tip[key] += leg['out'] * TUCK[key[0]][0] + [0, TUCK[key[0]][1], 0]
        c.claw[key] += TUCK[key[0]][2]
    c.add('pelvis', x=2)
    c.add('neck', x=6)
    c.add('head', x=5)
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=-8 * d)
    heave(c, np.full(5, -0.014))
    rest_on(c, np.ones(5))
    chin_up(c)
    _pose['sleep'] = snapshot(c, 0)
    return _pose['sleep']


def between_poses(c, a, b, w, head=None):
    """Body of a clip from pose a (w 0) to pose b (w 1); the legs are left to their steps."""
    for pose, k, h in ((a, 1 - w, 1 - (w if head is None else head)), (b, w, w if head is None else head)):
        bare = {**pose, 'tip': {k_: 0 * v for k_, v in pose['tip'].items()}, 'claw': {k_: 0.0 for k_ in pose['claw']},
                'rot': {n: r for n, r in pose['rot'].items() if not n.startswith(('neck', 'head', 'jaw'))}}
        lay(c, bare, k)
        for n, r in pose['rot'].items():
            if n.startswith(('neck', 'head', 'jaw')):
                c.add(n, *np.outer(h, r).T)


def sleep_enter(s):
    """Leg by leg it draws its feet in, sinks onto its belly, nods twice and lets the head down."""
    c = Clip('sleep_enter', 90, False, s)
    f = c.f
    home, low = idle_start(s), tucked(s)
    w = flow(f, (0, 0), (14, 0.12), (44, 0.78), (58, 1), (90, 1))
    head = flow(f, (0, 0), (40, 0.25), (50, 0.75), (55, 0.45), (68, 0.95), (72, 0.85), (82, 1), (90, 1))
    between_poses(c, home, low, w, head)
    for key in s.legs:
        c.tip[key] += home['tip'][key]
        c.claw[key] += home['claw'][key]
    for n, key in enumerate((('front', 'l'), ('middle', 'r'), ('rear', 'l'), ('front', 'r'), ('middle', 'l'), ('rear', 'r'))):
        step(c, key, 4 + 6 * n, 13 + 6 * n, low['tip'][key], lift=0.030)
        c.claw[key] += (low['claw'][key] - home['claw'][key]) * flow(f, (0, 0), (4 + 6 * n, 0), (50, 1), (90, 1))
    press(c, 0.005 * bump(f, 8, 40) - 0.007 * bump(f, 44, 74))
    clear_ground(c)
    jelly(c, ends=(0.0, 0.2))
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    return c


def sleep_loop(s):
    """Deep slow breaths, a glow of a throb in them, a leg twitches in a dream."""
    c = Clip('sleep_loop', 132, True, s)
    lay(c, tucked(s))
    w = 2 * np.pi * c.t
    breath = (1 - np.cos(2 * w)) / 2
    press(c, 0.010 * breath + 0.002 * np.maximum(0, np.sin(6 * w)) ** 6, wave=5)
    heave(c, 0.005 * breath)
    c.add('neck', x=-2.2 * breath)
    c.add('head', x=-1.2 * breath, y=1.5 * np.sin(w))
    c.add('pelvis', x=-0.8 * breath)
    dream = np.sin(2 * np.pi * 7 * c.f / FPS) * bump(c.f, 78, 96) ** 2
    c.claw[('front', 'r')] += 9 * dream
    c.add('jaw_l', z=6 * np.abs(dream))
    c.add('jaw_r', z=-5 * np.abs(dream))
    return c


def sleep_exit(s):
    """The head comes up, it pushes off the ground, sets its feet out one after the other and shakes the bag awake."""
    c = Clip('sleep_exit', 72, False, s)
    f = c.f
    home, low = idle_start(s), tucked(s)
    w = flow(f, (0, 1), (10, 1), (30, 0.35), (44, 0), (72, 0))
    head = flow(f, (0, 1), (4, 1), (16, -0.1), (30, 0), (72, 0))
    between_poses(c, home, low, w, head)
    for key in s.legs:
        c.tip[key] += low['tip'][key]
        c.claw[key] += low['claw'][key]
    for n, key in enumerate((('rear', 'r'), ('middle', 'l'), ('front', 'r'), ('rear', 'l'), ('middle', 'r'), ('front', 'l'))):
        step(c, key, 12 + 4 * n, 20 + 4 * n, home['tip'][key], lift=0.036)
        c.claw[key] += (home['claw'][key] - low['claw'][key]) * flow(f, (0, 0), (8, 0), (20 + 4 * n, 1), (72, 1))
    shake = np.sin(2 * np.pi * (f - 46) / 6) * bump(f, 45, 68)
    c.add('pelvis', y=4 * shake, z=2.5 * shake)
    c.add('head', y=-8 * shake)
    press(c, 0.008 * bump(f, 18, 46))
    clear_ground(c)
    keep_feet(c)
    jelly(c, ends=(0.0, 0.16))
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    return c


# ---- attacks -----------------------------------------------------------------------------------------------------

def hooks(c, wide):
    for side, d in (('l', 1), ('r', -1)):
        c.add(f'jaw_{side}', z=d * wide)


def attack_bite(s):
    """The quick one: it draws back with the hooks spread, lunges low over its planted legs and snaps them shut, then wrenches."""
    c = opened(s, 'attack_bite', 34, 1, env=0.3)
    f = c.f
    back = flow(f, (0, 0), (9, 1), (14, 0), (34, 0))
    out = flow(f, (0, 0), (10, 0), (15, 1), (21, 0.8), (31, 0), (34, 0))
    c.move += np.outer(back, [0, 0.040, -0.012]) + np.outer(out, [0, -0.058, 0.002])
    c.add('pelvis', x=-5 * back + 3 * out)
    c.add('chest', x=-4 * back + 3 * out)
    c.add('neck', x=-20 * back + 11 * out)
    c.add('head', x=-10 * back - 3 * out)
    hooks(c, 34 * flow(f, (0, 0), (9, 0.8), (13.5, 1), (15.5, -0.35), (23, -0.35), (31, 0), (34, 0)))
    wrench = np.sin(2 * np.pi * (f - 16) / 6) * bump(f, 16, 27)
    c.add('neck', z=9 * wrench)
    c.add('head', z=8 * wrench, y=-10 * wrench)
    press(c, 0.008 * back - 0.005 * out)
    c.mark('contact', 15)
    chin_up(c)
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.25)))


def attack_stab(s):
    """Both front legs go up over the head like picks and come down one after the other in front of it."""
    c = opened(s, 'attack_stab', 44, 1, env=0.3)
    f = c.f
    rear = flow(f, (0, 0), (13, 1), (21, 0.1), (28, 0), (44, 0))
    c.add('pelvis', x=-17 * rear + 4 * bump(f, 18, 30))
    c.move += np.outer(rear, [0, 0.026, 0.008]) + np.outer(bump(f, 17, 34), [0, -0.034, -0.012])
    c.add('neck', x=8 * rear - 6 * bump(f, 18, 32))
    c.add('head', x=8 * rear)
    hooks(c, 22 * flow(f, (0, 0), (14, 1), (22, 0.5), (34, 0), (44, 0)))
    for key, d, late in ((('front', 'l'), 1, 0), (('front', 'r'), -1, 3)):
        home = c.tip[key][0].copy()
        a = f - late
        up = flow(a, (-3, 0), (2, 0), (13, 1), (15.5, 0.92), (18, 0), (44, 0))
        ahead = flow(a, (-3, 0), (2, 0), (13, 0.55), (18, 1), (27, 1), (35, 0), (44, 0))
        c.tip[key] += np.outer(up, [0.012 * d, 0.02, 0.27]) + np.outer(ahead, [-0.050 * d, -0.066, 0]) + np.outer(bump(a, 27, 35), [0, 0, 0.035])
        c.claw[key] += 32 * flow(a, (-3, 0), (2, 0), (13, 1), (18, -0.4), (27, -0.3), (35, 0), (44, 0))
        c.planted[key] &= (a <= 2) | ((a >= 18) & (a <= 27)) | (a >= 35)
        c.mark(f'footstep_front_{key[1]}', 35 + late)
        c.tip[key][0] = home
    c.mark('contact', 18)
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.2)))


def attack_slam(s):
    """The heavy one: it heaves itself up on the rear legs with the bag swung back, hangs there, and throws all its weight down;
    the sac goes flat and rebounds."""
    c = opened(s, 'attack_slam', 58, 1, env=0.3)
    f = c.f
    crouch = flow(f, (0, 0), (8, 1), (15, 0), (58, 0))
    rear = flow(f, (0, 0), (7, 0), (20, 1), (25, 0.96), (30, 0), (58, 0))
    hit = flow(f, (0, 0), (28.5, 0), (32, 1), (41, 0.25), (52, 0), (58, 0))
    c.add('pelvis', x=6 * crouch - 25 * rear + 5 * hit)
    c.move += np.outer(crouch, [0, 0.012, -0.026]) + np.outer(rear, [0, 0.030, 0.016]) + np.outer(hit, [0, -0.026, -0.044])
    c.add('neck', x=-8 * crouch - 8 * rear + 6 * hit)
    c.add('head', x=-6 * rear + 8 * hit)
    hooks(c, 26 * np.maximum(rear, 0.6 * hit))
    for key, d in ((('front', 'l'), 1), (('front', 'r'), -1)):
        wave = 0.018 * np.sin(2 * np.pi * f / 8 + d) * rear
        c.tip[key] += np.outer(rear, [0.020 * d, -0.030, 0.215]) + np.stack([0 * f, wave, -wave], -1)
        c.claw[key] += 26 * rear
        c.planted[key] &= (rear <= 1e-4) & (hit <= 1e-4) | (f >= 52)
        c.mark(f'footstep_front_{key[1]}', 30)
    heave(c, 0.012 * rear - 0.028 * flow(f, (0, 0), (28, 0), (32, 1), (38, -0.4), (44, 0.15), (50, 0), (58, 0)))
    press(c, 0.010 * rear)
    c.mark('contact', 30)
    keep_feet(c)
    clear_ground(c)
    return closed(jelly(c, ends=(0.0, 0.16)))


def attack_spit(s):
    """It pumps the bag full, braces, and the sac clenches from behind: a gout of embers through the open hooks."""
    c = opened(s, 'attack_spit', 48, 0)
    f = c.f
    fill = flow(f, (0, 0), (8, 0.55), (11, 0.42), (19, 1), (23, 0), (48, 0))
    shot = flow(f, (0, 0), (19, 0), (23, 1), (31, 0.7), (42, 0), (48, 0))
    press(c, 0.019 * fill)
    for k, d in enumerate(s.axes):                                 # clenched from behind and from the sides
        c.shift[:, k] += np.outer(shot, d * {'back': -0.026, 'front': 0.008, 'top': -0.010, 'low': -0.004}.get(list(PRESSURE)[k], -0.014))
    c.move += np.outer(fill, [0, 0.026, -0.010]) + np.outer(shot, [0, -0.022, 0.004])
    c.add('pelvis', x=-7 * fill + 5 * shot)
    c.add('neck', x=-13 * fill + 4 * shot)
    c.add('head', x=-9 * fill - 4 * shot)
    hooks(c, 10 * fill + 36 * shot)
    jet = np.sin(2 * np.pi * 9 * f / FPS) * bump(f, 22, 36)
    c.add('head', x=1.8 * jet, z=1.2 * jet)
    c.mark('contact', 22)
    c.mark('projectile', 22)
    keep_feet(c)
    return closed(jelly(c, ends=(0.0, 0.2)))


def attack_pounce(s):
    """A leap onto the target: crouch, all six legs throw it forward, the front claws land first. It travels."""
    c = opened(s, 'attack_pounce', 52, 0)
    f = c.f
    load = flow(f, (0, 0), (11, 1), (15, 0), (52, 0))
    arc = np.where((f > 14) & (f < 26), 4 * (f - 14) * (26 - f) / 144, 0.0)
    fly = keys(f, (14, 0), (17, 1), (22, 1), (26, 0))
    sunk = flow(f, (0, 0), (25, 0), (30, 1), (39, 0.1), (46, 0), (52, 0))
    c.travel = np.convolve(np.pad(95.0 * np.clip((f - 16) / 7, 0, 1), 1, mode='edge'), [0.25, 0.5, 0.25], 'valid')
    c.move += np.outer(load, [0, 0.036, -0.046]) + np.stack([0 * f, 0 * f, 0.125 * arc], -1) + np.outer(sunk, [0, -0.010, -0.046])
    c.add('pelvis', x=-5 * load - 13 * bump(f, 13, 21) + 9 * bump(f, 19, 34))
    c.add('neck', x=-10 * load - 6 * fly + 8 * sunk)
    c.add('head', x=-6 * load)
    hooks(c, 30 * flow(f, (0, 0), (12, 0.7), (24, 1), (27, -0.3), (36, -0.2), (46, 0), (52, 0)))
    for key, leg in s.legs.items():
        a = AIR[key[0]]
        early = -1.5 if key[0] == 'front' else 0.0
        share = keys(f, (14 if key[0] == 'rear' else 13, 0), (16, 1), (21 + early, 1), (26 + early, 0))
        reach = {'front': 26, 'middle': 0, 'rear': -18}[key[0]]
        carry(c, key, share, a[0], reach, a[2] + {'front': 14, 'middle': 0, 'rear': -10}[key[0]], a[3], a[4])
        c.planted[key] = (f <= 13) | (f >= 27)
        c.mark(f'footstep_{key[0]}_{key[1]}', 26 + early)
    heave(c, -0.012 * load + 0.012 * fly - 0.024 * flow(f, (0, 0), (26, 0), (30, 1), (36, -0.4), (42, 0.1), (48, 0), (52, 0)))
    c.mark('contact', 25)
    keep_feet(c)
    clear_ground(c)
    return closed(jelly(c, gain=0.7, ends=(0.0, 0.2)))


def attack_explode(s):
    """The bomb goes off: it plants its legs wide, the furnace throbs harder and harder, the plates gape; at `explode` the bag
    bursts, what is left of it collapses, and the body drops with the legs curling in. It does not get up."""
    c = opened(s, 'attack_explode', 78, 0)
    f = c.f
    boom = 40
    brace = flow(f, (0, 0), (10, 1), (boom, 1), (78, 1))
    rise = 0.008 * bump(f, 4, 14) + 0.016 * bump(f, 12, 25) + 0.052 * flow(f, (0, 0), (22, 0), (boom - 3, 1), (boom, 1.0), (78, 1.0)) * (f <= boom)
    tremble = np.sin(2 * np.pi * 11 * f / FPS) * np.clip((f - 12) / 26, 0, 1) * (f <= boom)
    c.move += np.outer(brace, [0, 0, -0.012]) + np.outer(0.0022 * tremble, [0.6, 0, 1])
    c.add('pelvis', x=-3 * brace + 0.7 * tremble, y=1.1 * tremble)
    c.add('neck', x=-14 * brace)
    c.add('head', x=-14 * brace + 2 * tremble, z=9 * np.sin(2 * np.pi * f / 17) * (f <= boom))
    hooks(c, 28 * brace + 4 * tremble)
    burst = np.where(f <= boom, 0, np.interp(f, [boom, boom + 1.5, boom + 5, boom + 10, 78], [0, 0.022, -0.060, -0.098, -0.108]))
    gone = np.interp(f, [boom, boom + 1.5, boom + 4], [1, 1, 0])
    press(c, rise * np.where(f <= boom, 1, 0) + 0.052 * gone * (f > boom) + burst + 0.0016 * tremble, wave=0, plates=0.5)
    c.lift[:] = np.where(f[:, None] <= boom + 2, c.lift, c.lift[boom] * np.clip(1 - (f[:, None] - boom - 2) / 6, 0, 1))
    for k, d in enumerate(s.axes):                                 # the empty bag falls in from the top
        c.shift[:, k] += np.outer(np.clip((f - boom - 2) / 12, 0, 1), {'top': (0, 0, -0.120), 'low': (0, 0, 0.030), 'left': (0.030, 0, -0.050), 'right': (-0.030, 0, -0.050)}.get(list(PRESSURE)[k], (0, 0, -0.050)))
    keep_feet(c)
    let_go(c, boom, lambda name, k: (7.0 if name in TRUNK else 5.0) * np.exp(-np.maximum(k, 0) / 2.0), kick=((0, 0, -0.9), (0.6, 0.2, 0)), slack_hz=0.35)
    c.mark('contact', boom)
    c.mark('explode', boom)
    c.joins = {'start': ('idle', 0)}
    return c


# ---- reactions ---------------------------------------------------------------------------------------------------

def jolt(s, name, push, pitch=0.0, lean=0.0, yaw=0.0, sink=0.012, frames=15):
    """A blow: the body is off at once and swings back, the head whips behind it, the bag keeps going."""
    c = opened(s, name, frames, 0)
    c.facts['impact'] = 'start'
    f = c.f
    hit = flow(f, (0, 0), (3, 1), (8, 0.15), (11, -0.12), (frames, 0))
    whip = flow(f, (0, 0), (1, 0), (4.5, 1), (9, -0.25), (12, 0.08), (frames, 0))
    c.move += np.outer(hit, [push[0], push[1], -sink])
    c.add('pelvis', x=pitch * hit, y=lean * hit, z=yaw * hit)
    c.add('chest', x=0.5 * pitch * hit, z=0.5 * yaw * hit)
    c.add('neck', x=-1.6 * pitch * whip, y=-0.8 * lean * whip, z=1.5 * yaw * whip)
    c.add('head', x=-1.6 * pitch * whip - 5 * whip, y=-1.2 * lean * whip, z=1.2 * yaw * whip)
    hooks(c, 24 * whip)
    if frames > 18:                                                # a hard one: the rear legs stagger back and come home
        for side, a in (('l', 1), ('r', 3)):
            home = c.tip[('rear', side)][0].copy()
            step(c, ('rear', side), a, a + 5, home + [0.036 * s.legs[('rear', side)]['side'], 0.012, 0], lift=0.03)
            step(c, ('rear', side), a + 11, a + 17, home, lift=0.03)
    keep_feet(c)
    return closed(jelly(c, gain=1.2, ends=(0.0, 0.35)))


def reactions(s):
    return [jolt(s, 'flinch_front', (0, 0.026), pitch=-7), jolt(s, 'flinch_back', (0, -0.030), pitch=6),
            jolt(s, 'flinch_left', (-0.018, 0), lean=-4, yaw=-6), jolt(s, 'flinch_right', (0.018, 0), lean=4, yaw=6),
            jolt(s, 'hit_reaction', (0, 0.026), pitch=-8, lean=-2, yaw=0, sink=0.0, frames=18)]


# ---- falls -------------------------------------------------------------------------------------------------------

# about the leg's own axis (low, high), about the leg, about the vertical; degrees
JOINTS = {'coxa': ((-7, 9), 5, 20), 'femur': ((-50, 62), 8, 30), 'tibia': ((-88, 34), 4, 4), 'claw': ((-55, 30), 4, 4)}
BODY = {'chest': ((-7, 7), 6, 7), 'neck': ((-34, 30), 14, 26), 'head': ((-34, 30), 16, 22), 'sac': ((-12, 12), 12, 6)}
CURL = {'coxa': 0.0, 'femur': 34.0, 'tibia': -72.0, 'claw': -34.0}    # a dead arachnid's legs fold in under it


FACE = 2.1             # contact radius of the head and the neck over their half width: they are wedges, broad and flat


class TickBody(limp_body.Body):
    """The simulated bones of the hexapod: trunk, sac and six legs. The sac is a ball."""

    def __init__(self, s, trunk):
        super().__init__(s, trunk)
        self.radius[self.at[s.sac]] = 1.05 * s.radius
        self.begin[self.at[s.sac]] = 0.3
        self.flat[self.at[s.sac]] = 0.5 * s.radius
        for name in ('head', 'neck'):
            self.radius[self.at[s.index[name]]] *= FACE
        for leg in s.legs.values():                                 # the root of a femur lies in the belly fold at rest
            self.begin[self.at[leg['ids'][1]]] = 0.6

    def joint_rules(self):
        s, low, high, slack = self.s, [], [], []
        axis = {s.names[i]: leg['n'] for leg in s.legs.values() for i in leg['ids']}
        for i in self.joints:
            name = self.names[i]
            part = name.split('_')[0]
            (a, b), side, about = JOINTS.get(part) or BODY[name]
            n = axis.get(name, np.array([1.0, 0, 0]))
            d = np.abs(np.cross([0, 0, 1.0], n)) * side + np.array([0, 0, 1.0]) * about
            low.append(np.minimum(n * a, n * b) - d)
            high.append(np.maximum(n * a, n * b) + d)
            slack.append(n * CURL.get(part, 0.0))
        return np.radians(low), np.radians(high), exp_map(np.radians(np.array(slack)))


def let_go(c, at, muscle, until=None, travels=False, **how):
    """From sample at the body is dead weight (limp_body.fall): it takes the state and the speed the clip has there. muscle:
    (bone name, samples since at) -> Hz of the pull toward the authored pose."""
    s = c.skeleton
    end = c.frames if until is None else until
    if at > 2:                                                     # the fall starts with the legs outside the head and the bag
        clear_face(c)
        clear_sac(c)
    _, G, H, _ = evaluate(c)
    names = TickBody(s, TRUNK).names
    since = c.f - at
    tone = np.stack([np.broadcast_to(np.asarray(muscle(n, since), float), since.shape) for n in names], 1)
    turns, pelvis, body, facts = limp_body.fall(s, TRUNK, G, H, at, tone, until=end, make=TickBody, **how)
    c.facts['physics'] = facts
    c.physics = (at, end, {b: turns[:, i] for i, b in enumerate(body.bones)})
    c.move[at:end + 1] = (pelvis - s.head[s.index['pelvis']])[at:end + 1]
    for r in (c.rot.get('sac'),):
        if r is not None:
            r[at:end + 1] = 0
    f = c.f
    if travels:                                                    # the slide of the body becomes the way of the actor
        way = np.interp(f, f[at:end + 1], c.move[at:end + 1, 1] - c.move[at, 1])
        near = np.exp(-0.5 * ((f[:, None] - f[None]) / 1.5) ** 2) * (f[None] >= at)
        way = near @ way / np.maximum(near.sum(1), 1e-9)
        way = np.where(f <= at, 0.0, way - way[at] * np.clip(1 - (f - at) / 6, 0, 1))
        way[end:] = way[end]
        c.travel = -100.0 * way
        c.move[at:end + 1, 1] -= way[at:end + 1]
    for key in s.legs:
        c.planted[key][at:end + 1] = False
    everything = np.arange(len(s.mesh['V']))
    bag = lowest(c, s.verts('sac'), np.arange(at, end + 1))
    facts['impact'] = at + int(np.argmax(bag < max(0.010, bag.min() + 0.004)))      # the bag meets the ground
    sunk = np.zeros(c.frames + 1)
    _, G, H, _ = evaluate(c)
    span = np.arange(at, end + 1)
    sunk[at:end + 1] = np.maximum(0, -0.006 - lowest(c, everything, span, G, H))
    lift = (np.exp(-0.5 * ((f[:, None] - f[None]) / 2.0) ** 2) * sunk[None]).max(1) * np.clip(since / 3.0, 0, 1)
    c.move[at:end + 1, 2] += lift[at:end + 1]
    facts['lifted_cm'] = round(float(sunk.max()) * 100, 2)


def sag(c, w, flat=0.016, empty=0.010):
    """The life goes out of the bag: it flattens where it lies and loses pressure. w: 0..1 per sample. The direction of the
    ground is that of the simulated body."""
    s = c.skeleton
    _, G, _, _ = evaluate(c, solve=False)
    down = -G[:, s.sac, 2]                                         # world down in the axes of the sac
    side = np.einsum('fj,kj->fk', down, s.axes)
    c.shift += w[:, None, None] * (-flat * (np.maximum(side, 0) + 0.8 * np.maximum(-side, 0) - 0.5 * (1 - np.abs(side)))[..., None] * s.axes - empty * s.axes)


def fade(rate, last=0.0):
    return lambda name, k: (8.0 if name in TRUNK else 10.0) * np.exp(-np.maximum(k, 0) / rate) + last


def death(s, name='death', side=1, start_only=False):
    """Struck from the side: thrown up on the far legs, it topples, rolls on its bag and the legs curl in."""
    c = opened(s, name, 17 if start_only else 84, 0)
    c.facts['impact'] = 'start'
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (10, 0.6), (17, 0.5), (c.frames, 0.5)) if not start_only else flow(f, (0, 0), (4, 1), (10, 0.6), (17, 0.5))
    lean = flow(f, (0, 0), (3, 0.1), (14, 1), (c.frames, 1.3))
    c.move += np.stack([side * 0.036 * lean, 0.022 * hit, 0.010 * hit - 0.014 * lean], -1)
    c.add('pelvis', x=-9 * hit, y=side * 17 * lean, z=side * 6 * hit)
    c.add('neck', x=-20 * hit, z=-side * 12 * hit)
    c.add('head', x=-14 * hit, y=-side * 14 * hit)
    hooks(c, 34 * hit)
    far = 'r' if side > 0 else 'l'                                 # the legs on the far side leave the ground and paw the air
    for w, late in (('front', 2), ('middle', 4), ('rear', 6)):
        go = keys(f, (late, 0), (late + 7, 1))
        up = {'front': 26, 'middle': 8, 'rear': 0}[w]              # the sac hangs over the two knees behind
        carry(c, (w, far), go, 0, 5 * np.sin(1.1 * f + late), up + 8 * np.sin(0.9 * f + late), 26 - up + 14 * np.sin(1.2 * f), 6)
    press(c, 0.008 * hit)
    if start_only:
        keep_feet(c)
        return handed(jelly(c, gain=1.1, ends=(0.0, 0.0)))
    jelly(c, gain=1.0, ends=(0.0, 0.0))
    # the nose goes down as it rolls (4.5): without that the bag lands first and the head stays up in the air
    let_go(c, 11, fade(7.0), kick=((side * 0.75, 0.0, 1.1), (4.5, side * 11.0, side * 0.4)), slack_hz=0.5, flesh=4.0, limp_after=(8, 22))
    return fallen(c)


def handed(c):
    c.mark('remove_collidability', 5)
    c.mark('ragdoll', c.frames)
    c.joins = {'start': ('idle', 0)}
    return c


def fallen(c):
    sag(c, keys(c.f, (0, 0), (18, 0), (60, 1), (c.frames, 1)))
    c.mark('remove_collidability', 5)
    c.mark('land', c.facts['physics']['impact'])
    c.joins = {'start': ('idle', 0)}
    return c


def death_forward(s, name='death_forward', start_only=False):
    """Cut down in its run: the front legs are swept away, the face goes in and it goes head over heels onto its back."""
    c = opened(s, name, 17 if start_only else 84, 0)
    f = c.f
    c.move += np.outer(flow(f, (0, 0), (4, -0.3), (15, 1), (c.frames, 1.1)), [0, -0.045, -0.020])
    drop = flow(f, (0, 0), (4, -0.25), (15, 1), (c.frames, 1.1))
    c.add('pelvis', x=15 * drop)
    c.add('neck', x=-16 * drop, z=8 * drop)
    c.add('head', x=-14 * drop)
    hooks(c, 30 * np.abs(drop))
    for side, late in (('l', 2), ('r', 5)):                        # cut from under it: the tips fly back, off the ground
        back = keys(f, (late, 0), (late + 9, 1))
        c.tip[('front', side)] += np.outer(keys(f, (late + 1.5, 0), (late + 9, 1)), [0.012 * s.legs[('front', side)]['side'], 0.105, 0])
        c.tip[('front', side)][:, 2] += 0.030 * keys(f, (late, 0), (late + 3, 1))
        c.planted[('front', side)] &= back <= 0
    press(c, 0.006 * bump(f, 0, 14))
    chin_up(c)
    clear_ground(c)
    if start_only:
        keep_feet(c)
        return handed(jelly(c, gain=1.1, ends=(0.0, 0.0)))
    jelly(c, ends=(0.0, 0.0))
    let_go(c, 11, fade(8.0), kick=((0.10, -0.60, 1.2), (7.5, 1.2, 0.3)), slack_hz=1.5, flesh=4.0, limp_after=(8, 20))
    return fallen(c)


def death_back(s, name='death_back', start_only=False):
    """Struck in the face: it rears up with the front legs flailing, falls back on its bag and lies with the legs in the air."""
    c = opened(s, name, 17 if start_only else 90, 0)
    f = c.f
    up = flow(f, (0, 0), (4, 0.35), (15, 1), (c.frames, 1.15))
    c.add('pelvis', x=-27 * up)
    c.move += np.outer(up, [0, 0.034, 0.012])
    c.add('neck', x=-18 * up)
    c.add('head', x=-16 * up, y=9 * np.sin(0.8 * f) * up)
    hooks(c, 36 * up)
    for side, d in (('l', 0.0), ('r', 1.7)):
        carry(c, ('front', side), keys(f, (1, 0), (7, 1)), 0, 10 * np.sin(1.0 * f + d), 38 + 14 * np.sin(1.1 * f + d), -14 + 22 * np.sin(1.3 * f + d), 10)
    press(c, 0.009 * up)
    if start_only:
        keep_feet(c)
        return handed(jelly(c, gain=1.0, ends=(0.0, 0.0)))
    jelly(c, ends=(0.0, 0.0))
    let_go(c, 12, fade(9.0), kick=((0.08, 0.60, 1.5), (-11.0, 0.35, 0.0)), slack_hz=2.5, flesh=3.5, limp_after=(8, 20))
    return fallen(c)


def death_collapse(s):
    """Bled out: the legs tremble, one gives, it catches itself, the furnace flickers, and it sinks under its own bag."""
    c = opened(s, 'death_collapse', 120, 0)
    f = c.f
    weak = flow(f, (0, 0), (12, 0.45), (22, 0.25), (34, 0.85), (44, 0.6), (56, 1.15), (120, 1.2))
    tremble = np.sin(2 * np.pi * 8 * f / FPS) * np.clip(f / 14, 0, 1) * (f < 58)
    c.move += np.outer(weak, [0.012, 0.004, -0.042]) + np.outer(0.0016 * tremble, [1, 0, 1])
    c.add('pelvis', x=5 * weak + 0.5 * tremble, y=8 * flow(f, (0, 0), (12, 0.8), (24, 0), (34, -0.7), (46, 0), (120, 0.4)))
    c.add('neck', x=14 * weak - 22 * bump(f, 20, 34) - 14 * bump(f, 40, 54))
    c.add('head', x=8 * weak, z=8 * np.sin(2 * np.pi * f / 38) * (f < 58), y=2 * tremble)
    hooks(c, 14 * bump(f, 18, 36) + 10 * weak)
    press(c, 0.010 * bump(f, 6, 20) + 0.008 * bump(f, 24, 38) + 0.005 * bump(f, 42, 54) - 0.010 * keys(f, (30, 0), (60, 1)))
    chin_up(c)
    keep_feet(c)
    jelly(c, ends=(0.0, 0.0))
    let_go(c, 56, fade(9.0), kick=((0.10, 0.0, -0.1), (0.4, 0.9, 0.0)), slack_hz=0.35, flesh=4.0)
    c.mark('remove_collidability', 50)
    c.mark('land', c.facts['physics']['impact'])
    c.joins = {'start': ('idle', 0)}
    return c


def knockdown(s, forward):
    """Thrown over and up again: the blow is a speed and a spin of the simulated body with the muscles half alive; then the legs
    find the ground one after the other and lift it."""
    c = opened(s, 'knockdown_forward' if forward else 'knockdown_back', 96, 0)
    f = c.f
    down = 40
    blow = ((0.05, -1.0, 0.75), (2.6, 0.3, 0.3)) if forward else ((0.10, 1.0, 0.85), (-3.0, 0.5, 0.0))
    let_go(c, 1, lambda name, k: 2.4 if name in TRUNK else 1.6 + 5.0 * np.exp(-np.maximum(k, 0) / 3.0), kick=blow, until=down, travels=True, slack_hz=1.0, flesh=6.0)
    s_ = c.skeleton
    D, G, H, _ = evaluate(c)
    home = idle_start(s)
    roll = flow(f, (0, 1), (down, 1), (down + 24, 0), (c.frames, 0))   # 1 as it fell .. 0 upright
    after = f > down
    for bone in TRUNK:
        want = turn(*(home['rot'].get(bone, np.zeros(3)) + (home['bag'] if bone == 'sac' else 0))[:, None])[0]
        left = log_map(want.T @ D[down, s_.index[bone]])
        path = want @ exp_map(left * (roll ** (1.5 if bone in ('neck', 'head') else 1.0))[:, None])
        r = c.rot.setdefault(bone, np.zeros((c.frames + 1, 3)))
        r[after] = q.euler_of(path)[after]
    c.move[after] = (home['move'] + np.outer(roll, c.move[down] - home['move']))[after]
    order = {('rear', 'l'): 8, ('rear', 'r'): 12, ('middle', 'l'): 13, ('middle', 'r'): 17, ('front', 'l'): 19, ('front', 'r'): 23}
    for key, a in order.items():                                   # in the joints until its own landing, then on the ground
        a, b = down + a, down + a + 12
        ids = s_.legs[key]['ids']
        w = np.where(f > down, 1 - keys(f, (a, 0), (b, 1)), 0.0)
        paw = np.sin(2 * np.pi * f / 9 + a) * bump(f, down, b)       # it kicks for a hold on the way
        held = np.repeat(D[down, ids][None], c.frames + 1, 0)
        away = np.broadcast_to(bent(s_.legs[key], *AIR[key[0]]), held.shape)      # folds up off the ground, clear of the bag
        held = q.between(held, away, np.broadcast_to(flow(f, (0, 0), (down, 0), (down + 0.6 * (a - down) + 2, 1), (c.frames, 1)), (c.frames + 1,))[..., None])
        held = held @ bent(s_.legs[key], 0, 5 * paw, 6 * paw, -9 * paw, 0)
        c.given[key] = (w, held)
        c.tip[key][:, 2] += 0.045 * bump(f, a, b)
        c.planted[key][:] = (f <= 1) | (f >= b)
        c.mark(f'footstep_{key[0]}_{key[1]}', b)
    height = flow(f, (0, 1), (down + 26, 1), (down + 44, 0), (c.frames, 0))
    c.move[after, 2] -= (0.050 * height * np.clip((f - down) / 14, 0, 1))[after]
    fold_up(c, down)
    clear_all(c, down)
    shake = np.sin(2 * np.pi * (f - 82) / 6) * bump(f, 80, 95)
    c.add('pelvis', y=3 * shake)
    c.add('head', y=-7 * shake, x=-8 * bump(f, down + 4, down + 34))
    hooks(c, 12 * bump(f, down + 4, down + 40))
    keep_after(c, down + 36)
    jelly(c, gain=0.8, ends=(0.0, 0.14))
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    c.mark('land', c.facts['physics']['impact'])
    return c


def fold_up(c, start, over=0.012, most=40, by=5):
    """While the body rolls level again, a leg held by its joints that would reach into the ground opens its knee and
    raises its femur, by the least that keeps it over the ground: without it clear_all carries the whole body on that leg,
    through the air. More of it in the knee than in the femur: the sac hangs over the knees."""
    s, f = c.skeleton, c.f
    span = np.arange(start + 1, c.frames)
    raised = np.arange(0, most + 1, by)
    held = {key: c.given[key] for key in s.legs}
    low = np.zeros((len(raised), len(s.legs), len(span)))
    for i, up in enumerate(raised):
        for key, (w, turns) in held.items():
            c.given[key] = (w, turns @ bent(s.legs[key], 0, 0, 0.5 * up, 0.8 * up, 0))
        _, G, H, _ = evaluate(c)
        for k, key in enumerate(s.legs):
            low[i, k] = lowest(c, np.flatnonzero(np.isin(s.mesh['owner'], s.legs[key]['ids'][1:])), span, G, H)
    for k, (key, (w, turns)) in enumerate(held.items()):
        need = np.zeros(c.frames + 1)
        free = low[:, k] >= over
        need[span] = np.where(free.any(0), raised[free.argmax(0)], raised[low[:, k].argmax(0)]) * (w[span] > 0)
        near = (np.exp(-0.5 * ((f[:, None] - f[None]) / 2.0) ** 2) * need[None]).max(1) * np.clip((f - start) / 4, 0, 1)
        c.given[key] = (w, turns @ bent(s.legs[key], 0, 0, 0.5 * near, 0.8 * near, 0))


def clear_all(c, start, sink=0.004, over=0.012):
    """Lift the samples after start where the skin would pass through the ground, and a leg that moves would scrape over it."""
    s = c.skeleton
    everything, legs = np.arange(len(s.mesh['V'])), s.verts('femur', 'tibia', 'claw')
    span = np.arange(start + 1, c.frames)
    for _ in range(3):
        lack = np.zeros(c.frames + 1)
        free = np.all([~c.planted[k][span] for k in s.legs], 0)      # no claw stands on the ground yet
        lack[span] = np.maximum(np.maximum(0, -sink - lowest(c, everything, span)), np.where(free, over - lowest(c, legs, span), 0))
        if lack.max() < 0.001:
            return
        near = (np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.6) ** 2) * lack[None]).max(1)
        c.move[:, 2] += near * np.clip((c.f - start) / 3, 0, 1) * np.clip((c.frames - c.f) / 4, 0, 1)


def keep_after(c, start):
    """keep_feet for the samples from start on."""
    before = c.move.copy()
    keep_feet(c)
    w = np.clip((c.f - start) / 6, 0, 1)[:, None]
    c.move = before + (c.move - before) * w


# ---- the set -----------------------------------------------------------------------------------------------------

def parts():
    try:
        from .hexapod_passages import PASSAGES                     # it builds on this module
    except ImportError:
        from hexapod_passages import PASSAGES
    return [*PASSAGES, (idle,), (stretch,), (idle_look,), (idle_groom,), (idle_pulse,), (walk,), (walk_backward,), (walk, 'walk_turn_left', 45.0, 'left'),
            (walk, 'walk_turn_right', -45.0, 'right'), (run,), (run, 'run_turn_left', 70.0, 'left'), (run, 'run_turn_right', -70.0, 'right'),
            (turn_in_place, 'left'), (turn_in_place, 'right'), (jump_start,), (jump_loop,), (jump_land,),
            (swim, 'swim_idle', 48, 1, 0.55), (swim, 'swim_forward', 36, 1, 1.0, 40.0, 0.0, 'forward'),
            (swim, 'swim_turn_left', 36, 1, 1.0, 40.0, 45.0, 'left'), (swim, 'swim_turn_right', 36, 1, 1.0, 40.0, -45.0, 'right'),
            (sleep_enter,), (sleep_loop,), (sleep_exit,), (attack_bite,), (attack_stab,), (attack_slam,), (attack_spit,), (attack_pounce,),
            (attack_explode,), (reactions,), (knockdown, True), (knockdown, False), (death,), (death, 'death_right', -1), (death_forward,), (death_back,),
            (death_collapse,), (death, 'death_start', 1, True), (death, 'death_start_right', -1, True), (death_forward, 'death_start_forward', True),
            (death_back, 'death_start_back', True)]


# ---- measurement -------------------------------------------------------------------------------------------------

def sac_map(s):
    """Rest directions and radii of the sac skin about its middle, with its share of the pressure bones."""
    if 'sac' not in _pose:
        own = s.verts('sac')
        d = s.mesh['V'][own] - s.mid
        r = np.linalg.norm(d, axis=1)
        _pose['sac'] = (cKDTree(d / r[:, None]), r, d / r[:, None], np.asarray(s.mesh['W'][own][:, s.shell].todense()))
    return _pose['sac'][:2]


def leg_in_sac(s, G, H, f, verts):
    """(metres inside the skin as it is deformed at sample f, direction in the axes of the sac) of the vertices."""
    tree, radius = sac_map(s)
    _, _, way, held = _pose['sac']
    x = (skin(s, G, H, f, verts) - H[f, s.sac]) @ G[f, s.sac] + s.head[s.sac] - s.mid
    r = np.linalg.norm(x, axis=1)
    u = x / np.maximum(r, 1e-9)[:, None]
    near, i = tree.query(u)
    moved = (H[f, s.shell] - H[f, s.sac]) @ G[f, s.sac] - (s.head[s.shell] - s.head[s.sac])
    return np.where(near < 0.06, radius[i] + ((held[i] @ moved) * way[i]).sum(1) - r, -1.0), u


def leg_depth(s, G, H, f, verts, rest_out):
    """Metres the leg is inside the sac at sample f: its fifth deepest vertex, of those that are outside it at rest."""
    return float(np.partition(leg_in_sac(s, G, H, f, verts[rest_out])[0], -5)[-5])


def skin_part(s, name, bones):
    """(vertices, rest normals, strongest bone) of the skin of some bones."""
    if ('part', name) not in _pose:
        if 'normal' not in _pose:
            V, T = s.mesh['V'], s.mesh['T']
            n = np.zeros_like(V)
            flat = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
            for k in range(3):
                np.add.at(n, T[:, k], flat)
            _pose['normal'] = unit(n)
        own = np.flatnonzero(np.isin(s.mesh['owner'], bones))
        _pose['part', name] = own, _pose['normal'][own], s.mesh['owner'][own]
    return _pose['part', name]


def inside(s, G, H, f, key, name, bones, deepest=5):
    """Metres the leg key stands in another part at sample f: its fifth deepest vertex, negative when clear. Vertices that
    touch the part at rest (the root of a femur) do not count."""
    own, normal, bone = skin_part(s, name, bones)
    if (key, name) not in _pose:
        legs = skin_part(s, key, s.legs[key]['ids'][1:])[0]
        _pose[key, name] = legs[cKDTree(s.mesh['V'][own]).query(s.mesh['V'][legs])[0] > 0.012]
    P, F = skin(s, G, H, f, _pose[key, name]), skin(s, G, H, f, own)
    near, i = cKDTree(F).query(P, k=8, distance_upper_bound=0.05)
    hit = np.isfinite(near).all(1)                                  # in a fold the nearest normals disagree: all must say inside
    if hit.sum() < deepest:
        return -0.05
    k = i[hit]
    deep = np.einsum('ikj,ikj->ik', F[k] - P[hit][:, None], np.einsum('ikjl,ikl->ikj', G[f][bone[k]], normal[k])).min(1)
    return float(np.partition(deep, -deepest)[-deepest])


def in_part(s, G, H, f, key, part):
    """Metres a leg stands in the 'head' (with the eyes and the hooks) or the 'neck' (the skin fold at its root)."""
    stems = {'head': ('head', 'jaw'), 'neck': ('neck',)}[part]
    return inside(s, G, H, f, key, part, [i for i, n in enumerate(s.names) if n.startswith(stems)])


def in_face(s, G, H, f, key, gap=0.0):
    """The worst of both; gap: air asked for round the head."""
    return max(in_part(s, G, H, f, key, 'head') + gap, in_part(s, G, H, f, key, 'neck'))


def in_leg(s, G, H, f):
    """Metres two legs stand in each other, the worst pair."""
    rows = [(a, b) for a in s.legs for b in s.legs if a < b and abs(WHERE.index(a[0]) - WHERE.index(b[0])) + (a[1] != b[1]) == 1]
    return max(inside(s, G, H, f, a, b, s.legs[b]['ids'][1:]) for a, b in rows)


def clear_face(c, gap=0.007, rounds=9):
    """No leg stands in the head, an eye or the hooks (owner on idle_look: "a pata entrou pra dentro do olho", the leg went into
    the eye; on the turns: "a paga ta passandoi por dentro da cabeca", the leg passes through the head): a leg in the air swings out to its side, and the head turns and tilts less over a leg that stands on the
    ground."""
    s, n = c.skeleton, c.frames + 1
    if c.physics:
        return
    held_end = c.loop or 'end' in c.joins
    env = np.ones(n) if c.gait else np.clip(c.f / 3, 0, 1) * (np.clip((c.frames - c.f) / 3, 0, 1) if held_end else 1)
    apart = np.abs(c.f[:, None] - c.f[None])
    if c.loop:
        apart = np.minimum(apart, np.abs(apart - c.frames))
    near = np.exp(-0.5 * (apart / 1.8) ** 2)
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        worst = 0.0
        for key in s.legs:
            if key[0] == 'rear':
                continue
            lack = np.array([max(0.0, in_face(s, G, H, f, key, gap)) for f in range(n)])
            worst = max(worst, lack.max())
            if lack.max() < 0.001:
                continue
            side = s.legs[key]['side']
            push = (near * lack[None]).max(1) * env
            air = ~c.planted[key]
            if key in c.given:                                      # held by its joints: the leg swings back about the vertical
                share, turns = c.given[key]
                c.given[key] = (share, turns @ bent(s.legs[key], 0, -420 * push, 0, 0, 0))
            else:
                c.tip[key][:, 0] += 1.6 * side * push * np.clip(c.tip[key][:, 2] / 0.02, 0, 1) * air      # never along the ground
            calm = 1 - np.clip(push / 0.02, 0, 0.5) * np.where(air, 0.5, 1.0)
            for bone in ('neck', 'head'):                           # less of the turn and the tilt that brought the head there
                r = c.rot[bone][:, 1:]
                base = r[:-1].mean(0) if c.loop else r[0].copy()
                c.rot[bone][:, 1:] = base + (r - base) * calm[:, None]
        if worst < 0.001:
            return


def dent(c, free=0.004, most=0.034, rounds=5):
    """The bag is soft: where a knee still presses into it, it gives way, the pressure bones on that side move in."""
    s, n = c.skeleton, c.frames + 1
    env = np.ones(n)
    if not c.gait:
        env = np.clip(c.f / 3, 0, 1) * (np.clip((c.frames - c.f) / 3, 0, 1) if c.loop or 'end' in c.joins else 1)
    near = np.exp(-0.5 * ((c.f[:, None] - c.f[None]) / 1.3) ** 2)
    if c.loop:
        near = np.maximum(near, np.exp(-0.5 * ((np.abs(c.f[:, None] - c.f[None]) - c.frames) / 1.3) ** 2))
    done = np.zeros((n, 6))
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        push = np.zeros((n, 6))
        for key in s.legs:
            for f in range(n):
                deep, u = leg_in_sac(s, G, H, f, leg_skin(s, key))
                k = int(deep.argmax())
                if deep[k] > free:
                    push[f] = np.maximum(push[f], 1.3 * (deep[k] - free) * np.maximum(s.axes @ u[k], 0))
        if push.max() < 0.001:
            return
        push = (near[..., None] * push[None]).max(1) * env[:, None]
        push = np.minimum(done + push, most) - done
        done += push
        c.shift -= push[..., None] * s.axes


def cleared(c):
    """What every clip gets at the end: no leg in the head or in the bag."""
    clear_face(c)
    clear_sac(c)
    dent(c)
    return c


def measure(c, D, G, H):
    s, n = c.skeleton, c.frames + 1
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 4), 'loop': c.loop, 'declared_speed_cm_s': c.speed}
    moved = np.abs(D - D[:1]).max((0, 2, 3)) > 1e-5
    out['moving_bone_share'] = round(float(moved.mean()), 4)
    out['sac_moves'] = bool(np.ptp(c.shift, axis=0).max() > 5e-4)
    out['root_still'] = bool(not moved[s.index['root']])
    tips = tips_of(s, G, H)
    every = np.concatenate([H, np.stack(list(tips.values()), 1)], 1)
    out['closure'] = round(float(np.linalg.norm(every[-1] - every[0], axis=1).max() / s.height), 6)
    out['largest_step_m'] = round(float(np.linalg.norm(np.diff(every, axis=0), axis=2).max()), 4)
    if c.physics and c.physics[1] < c.frames:
        out['seam_step_m'] = round(float(np.linalg.norm(every[c.physics[1] + 1] - every[c.physics[1]], axis=1).max()), 4)
    time, rate, v = np.arange(n) / FPS, np.radians(c.turn_rate), c.speed / 100
    heading = rate * time
    path = np.stack([v / rate * (1 - np.cos(heading)), -v / rate * np.sin(heading)], -1) if rate else np.stack([0 * time, -v * time], -1)
    path[:, 1] -= c.travel / 100
    cos_, sin_ = np.cos(heading), np.sin(heading)
    if not rate:                                                  # does it flow: jolts that no contact explains, frames in which nothing lives
        world = every + np.concatenate([path, 0 * path[:, :1]], 1)[:, None]
        meets = {int(f) for on in c.planted.values() for f in np.flatnonzero(np.diff(np.asarray(on).astype(int)))} | {k['frame'] for k in c.markers}
        names = s.names + ['tip_' + '_'.join(k) for k in s.legs]
        out['jolts'] = [j for j in motion_continuity.jolts(world, names, most=12) if all(abs(j[0] - f - 0.5) > 2 for f in meets)]
        out['still_frames'] = int(motion_continuity.freeze(world)[0])
    out['feet'], ratios, turns, slip, drag = {}, [], [], 0.0, 0.0
    for key, leg in s.legs.items():
        tip = tips[key]
        low = tip[:, 2] <= leg['tip'][2] + 0.002
        world = np.stack([cos_ * tip[:, 0] - sin_ * tip[:, 1], sin_ * tip[:, 0] + cos_ * tip[:, 1]], -1) + path
        both = low[1:] & low[:-1]
        foot = {'duty': round(float((low[:-1] if c.loop else low).mean()), 4)}
        if c.speed or c.turn_rate or c.gait:
            foot['contacts'] = int(np.sum(low[:-1] & ~np.roll(low[:-1], 1)))
        held = both & c.planted[key][1:] & c.planted[key][:-1]
        way = np.linalg.norm(np.diff(world, axis=0), axis=1) * 100
        if held.any():
            foot['worst_slip_cm_per_frame'] = round(float(way[held].max()), 3)
            slip = max(slip, float(way[held].max()))
            if c.speed and not rate:
                foot['planted_speed_cm_s'] = round(float(np.median(np.diff(tip[:, 1])[held]) * 100 * FPS), 2)
                ratios.append(foot['planted_speed_cm_s'] / c.speed)
            if rate:
                q_ = tip[:, :2] - [v / rate, 0]
                spin = float(np.median(np.degrees(np.diff(np.unwrap(np.arctan2(q_[:, 1], q_[:, 0]))))[held]) * FPS)
                foot['planted_turn_deg_s'] = round(spin, 2)
                turns.append(spin / -c.turn_rate)
        out['feet']['_'.join(key)] = foot
        near = tip[:, 2] <= leg['tip'][2] + 0.004
        if c.physics:
            near[c.physics[0]:c.physics[1] + 1] = False
        run_ = 0.0
        for m, on in zip(way, near[1:] & near[:-1]):
            run_ = run_ + m if on else 0.0
            drag = max(drag, run_)
    out['worst_drag_cm'], out['worst_slip_cm_per_frame'] = round(drag, 2), round(slip, 3)
    if ratios:
        out['speed_ratio'] = [round(min(ratios), 4), round(max(ratios), 4)]
    if turns:
        out['turn_ratio'] = [round(min(turns), 4), round(max(turns), 4)]
    T = s.mesh['T']
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    rest_len = np.maximum(np.linalg.norm(s.mesh['V'][e[:, 0]] - s.mesh['V'][e[:, 1]], axis=1), 1e-9)
    legs = s.verts('femur', 'tibia', 'claw')
    tree, radius = sac_map(s)
    x = s.mesh['V'][legs] - s.mid
    r = np.linalg.norm(x, axis=1)
    rest_out = r > radius[tree.query(x / r[:, None])[1]] + 0.004
    worst, below, where, deep, head_top, face, fold, crossed = 0.0, 1.0, 0, -1.0, 9.0, -1.0, -1.0, -1.0
    skull = s.verts('head')
    for f in np.unique(np.linspace(0, c.frames, 15).astype(int)):
        P = skin(s, G, H, f)
        ratio = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / rest_len
        share = float(((ratio > 1.25) | (ratio < 0.75)).mean())
        if share > worst:
            worst, where = share, int(f)
        below = min(below, float(P[:, 2].min()))
        head_top = min(head_top, float(P[skull, 2].max()))
        deep = max(deep, leg_depth(s, G, H, f, legs, rest_out))
    for f in range(0, n, max(1, c.frames // 40)):
        face = max(face, max(in_part(s, G, H, f, key, 'head') for key in s.legs if key[0] != 'rear'))
        fold = max(fold, max(in_part(s, G, H, f, key, 'neck') for key in s.legs if key[0] != 'rear'))
        crossed = max(crossed, in_leg(s, G, H, f))
    out['edges_over_25pct'] = {'share': round(worst, 4), 'frame': where}
    out['lowest_point_cm'] = round(below * 100, 2)
    out['leg_in_sac_mm'] = round(max(deep, 0) * 1000, 1)
    out['leg_in_head_mm'] = round(max(face, 0) * 1000, 1)
    out['leg_in_neck_mm'] = round(max(fold, 0) * 1000, 1)
    out['leg_in_leg_mm'] = round(max(crossed, 0) * 1000, 1)
    if c.water_line is not None:
        out['water_line_m'], out['head_above_water_m'] = c.water_line, round(head_top - c.water_line, 3)
    return out


def judge(c, m, log):
    bad = []
    dead = c.name.startswith(('death', 'attack_explode'))
    if c.loop and m['closure'] > 1e-4:
        bad.append(f"loop does not close: {m['closure']}")
    if not m['sac_moves']:
        bad.append('the sac does not move')
    if not m['root_still']:
        bad.append('the root turns')
    if log['reach_clamped_frames']:
        bad.append(f"a tip misses its place: {log['reach_clamped_frames']}, {log['leg_error_mm']} mm")
    grounded = c.gait != 'swim'
    if grounded and m['worst_slip_cm_per_frame'] > 0.15:
        bad.append(f"a planted tip slips {m['worst_slip_cm_per_frame']} cm in one frame")
    if grounded and m['worst_drag_cm'] > 2.0:
        bad.append(f"a tip is dragged {m['worst_drag_cm']} cm along the ground instead of stepping")
    if m.get('seam_step_m', 0) > 0.05 * c.skeleton.height:
        bad.append(f"the body jumps {m['seam_step_m']} m where the simulation hands it back")
    if grounded and m['lowest_point_cm'] < -1.5:
        bad.append(f"the mesh sinks {-m['lowest_point_cm']} cm into the ground")
    limp = bool(dead or c.physics)
    for part, most in (('sac', (14, 40)), ('head', (1.5, 18)), ('neck', (6, 22)), ('leg', (6, 18))):      # a limp leg may lie pinned under the bag
        if m[f'leg_in_{part}_mm'] > most[limp]:
            bad.append(f"a leg is {m[f'leg_in_{part}_mm']} mm inside {'another leg' if part == 'leg' else 'the ' + part}")
    if m['edges_over_25pct']['share'] > (0.20 if any(k['name'] == 'explode' for k in c.markers) else 0.12 if dead else 0.05):   # a burst bag is an empty one
        bad.append(f"skin stretch: {m['edges_over_25pct']}")
    secs, kind = m['seconds'], c.gait
    if kind in BANDS:
        band = BANDS[kind]
        if not band['cycle_s'][0] <= secs <= band['cycle_s'][1]:
            bad.append(f"cycle {secs} s outside {band['cycle_s']}")
        for leg, foot in m['feet'].items() if 'duty' in band else ():
            if not band['duty'][0] <= foot['duty'] <= band['duty'][1]:
                bad.append(f"{leg} duty {foot['duty']} outside {band['duty']}")
            if foot['contacts'] != 1:
                bad.append(f"{leg} has {foot['contacts']} contacts in the cycle")
        for name in ('speed_ratio', 'turn_ratio'):
            if grounded and name in m and not (0.95 <= m[name][0] and m[name][1] <= 1.05):
                bad.append(f'{name} {m[name]}')
        if grounded and sum(k['name'].startswith('footstep') for k in c.markers) != 6:
            bad.append('one footstep marker per foot is required')
    else:
        family = next((k for k in sorted(TIMES, key=len, reverse=True) if f'{c.name}_'.startswith(f'{k}_')), None)
        if family and not TIMES[family][0] - 1e-6 <= secs <= TIMES[family][1] + 1e-6:
            bad.append(f'{secs} s outside {TIMES[family]}')
        if family == 'death_start' and [k['frame'] for k in c.markers if k['name'] == 'ragdoll'] != [c.frames]:
            bad.append('death_start needs one ragdoll marker on its last frame')
        if family == 'attack':
            hits = [k['frame'] / c.frames for k in c.markers if k['name'] == 'contact']
            if len(hits) != 1 or not 0.35 <= hits[0] <= 0.60:
                bad.append(f'contact marker {hits} outside 0.35 to 0.60')
    if c.water_line is not None and m['head_above_water_m'] < 0.02:
        bad.append(f"head {m['head_above_water_m']} m over the water line")
    for end, got in m.get('joins', {}).items():
        if got['gap_m'] > 0.002:
            bad.append(f"the {end} pose misses {c.joins[end][0]} by {got['gap_m']} m")
        if got['excess_m_s'] > 0.6 and c.facts.get('impact') != end:
            bad.append(f"the {end} changes the speed of {got['joint']} by {got['excess_m_s']} m/s")
    if 'passage' in c.facts and m['jolts']:
        bad.append(f"jolts away from the contacts: {m['jolts']}")
    if 'passage' in c.facts and m['still_frames'] > 2:
        bad.append(f"nothing moves for {m['still_frames']} frames")
    return bad


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    made = part[0](_skeleton, *part[1:])
    out = []
    for c in made if isinstance(made, list) else [made]:
        cleared(c)
        D, G, H, log = evaluate(c)
        if 'impact' in c.facts:
            log['impact'] = c.facts['impact']
        m = measure(c, D, G, H)
        s, c.skeleton = c.skeleton, None
        rest = np.array(s.head)
        every = np.concatenate([H, np.stack(list(tips_of(s, G, H).values()), 1)], 1)
        out.append((c, (D, H, place(s, D, G, H, rest), log, every), m))
    return out


def place(s, D, G, H, rest):
    """(samples, bones, 3) translation of every bone in its rest frame carried by the parent: what the keys hold."""
    out = np.zeros_like(H)
    for b, p in enumerate(s.parent):
        if p >= 0:
            out[:, b] = np.einsum('fji,fj->fi', G[:, p], H[:, b] - H[:, p]) - (rest[b] - rest[p])
    return np.where(np.abs(out) < 1e-7, 0, out)


def meet(c, end, other, theirs, mine, names):
    """How a clip meets the one it joins there, in the world: the gap of the poses and the change of speed of the worst joint
    beyond the largest one it has inside the other clip anyway. theirs, mine: (samples, joints, 3) of both."""
    f, n = c.joins[end][1], other.frames
    way = lambda k: np.stack([0 * k, -k * other.speed / 100 / FPS, 0 * k], -1)[:, None]
    gap = np.linalg.norm((mine[0] if end == 'start' else mine[-1]) - theirs[f], axis=1).max()
    mine = mine - np.stack([0 * c.travel, c.travel / 100, 0 * c.travel], -1)[:, None]
    theirs = theirs + way(np.arange(n + 1.0))
    long = np.concatenate([theirs[:-1] - way(np.array([float(n)])), theirs])      # the cycle before it, so frame 0 has a past
    at = f + n
    a, b = (mine[1] - mine[0], long[at + 1] - long[at]) if end == 'start' else (mine[-1] - mine[-2], long[at] - long[at - 1])
    over = (np.linalg.norm(a - b, axis=1) - np.linalg.norm(np.diff(long, 2, axis=0), axis=2).max(0)) * FPS
    return {'to': other.name, 'gap_m': round(float(gap), 5), 'excess_m_s': round(float(max(0, over.max())), 3), 'joint': names[int(over.argmax())]}


def author(s, workers=None, only=None):
    """Build, evaluate, measure and judge the set, the clips side by side. Returns (records, arrays for the Blender side)."""
    records, arrays = [], {}
    todo = [p for p in parts() if not only or any(x in only for x in (p[0].__name__, *p[1:2]))]
    with clip_pool(_hold, s, workers) as pool:
        made = [one for part in pool.map(_make, todo) for one in part]
    done = {c.name: result for c, result, _ in made}
    if len(done) != len(made):
        raise ValueError('duplicate clip names')
    joints, by = s.names + ['tip_' + '_'.join(k) for k in s.legs], {c.name: c for c, _, _ in made}
    for c, (D, H, shift, log, every), m in made:
        c.skeleton = s
        if c.joins:
            m['joins'] = {end: meet(c, end, by[other], done[other][4], every, joints) for end, (other, _) in c.joins.items() if other in done}
        failures = judge(c, m, log)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': c.speed,
                        'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': [round(float(v), 3) for v in c.travel] if np.any(c.travel) else None, 'gait': c.gait, 'direction': c.direction,
                        'turn_rate_deg_s': c.turn_rate, 'water_line_m': c.water_line, 'joins': {k: list(v) for k, v in c.joins.items()} or None,
                        'blend_s': c.facts.get('blend_s'), 'passage': c.facts.get('passage'),
                        'physics': {k: float(v) for k, v in c.facts['physics'].items()} if 'physics' in c.facts else None,
                        'solve': log, 'measured': m, 'failures': failures})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__head'] = q.from_matrix(D), shift, H
    return records, arrays
