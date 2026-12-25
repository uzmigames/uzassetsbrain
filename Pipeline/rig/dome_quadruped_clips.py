"""Animation set of a heavy low quadruped that carries a dome of brood pits (the rig of dome_quadruped_rig_stage.py).
System python: numpy + scipy. No Blender; the stage tool is hexapod_anim_stage.py --body dome_quadruped.

Every clip is authored here from the measured skeleton; no outside clip is used. The curve helpers (turn, keys, flow, bump,
skin) are those of chain_quadruped_clips.py, the ride of the passages is that of chain_quadruped_passages.py, the falls are
limp_body.py with the joints of this body (DomeBody).

Turns are right-handed degrees about the world axes of the rest pose, carried by the parent bone (creature toward -Y, its
left +X, up +Z): X positive pitches the head down, Y positive leans to its left, Z positive turns the head left. Nothing is
scaled; five things are moved: the pelvis, the neck (the head comes forward to turn, or the wings of its plate go into the side
plates), the belly, the pits (the floor of an open pit and the skin of a sealed one go out along the pit's normal) and, in a dead
body, the dome, which sags on its two joints.
  legs    the sole of every foot follows its path exactly and stays flat while it carries; the heel leaves the ground first.
          Shoulder or hip and elbow or knee are solved for it, from the bend of the rest pose.
  dome    a soft mass on a stiff back: two pendulums, one on the other, thrown by the way the body moves; the belly and the
          skins of the pits are springs beside it (jelly). A clip that joins another takes over the swing the other one has.
  gait    walk and run have one footfall order (hind foot, then the fore foot of that side), as the heaviest animals do; the
          run only brings the beat nearer to the diagonal. No gait leaves the ground.
  falls   the legs give, then the body is dead weight. Knocked down it drops on its belly and gets up again. A death is a corpse:
          it topples over the leg that gave onto the side of its dome, or empties flat on its belly; its limp legs lie or hang
          (DeadBody), then the dome sags and the skins of the sealed pits sink in one after another. looks_dead() asks for it.
Locomotion is in place; travel_cm is the way the game moves the actor in a clip that travels."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.sparse import csr_matrix

try:
    from . import chain_quadruped_clips as q, chain_quadruped_passages as way_of, limb_contacts, limp_body, motion_continuity
    from .clip_pool import clip_pool
except ImportError:
    import chain_quadruped_clips as q
    import chain_quadruped_passages as way_of
    import limb_contacts
    import limp_body
    import motion_continuity
    from clip_pool import clip_pool

FPS, TAU = 30, 2 * np.pi
turn, keys, flow, bump, skin, unit, exp_map, log_map = q.turn, q.keys, q.flow, q.bump, q.skin, q.unit, limp_body.exp_map, limp_body.log_map
LEGS = [(w, s) for w in ('front', 'rear') for s in 'lr']
STEMS = {'front': ('upperarm', 'forearm', 'hand'), 'rear': ('thigh', 'shin', 'foot')}
SPINE = ('pelvis', 'spine_01', 'chest', 'neck', 'head')
CURVES = ('ball', 'pitch', 'roll', 'yaw', 'toe')
REACH, STRAIGHT = 0.965, 0.955                                       # shares of its length a leg may reach, and may in a gait
WALK, RUN, BACK = 45.0, 130.0, -30.0                                 # cm/s, for a body 4.2 m long on legs 0.8 m long
WALK_TURN, RUN_TURN, SPOT_TURN = 12.0, 18.0, 24.0                     # deg/s; on the spot the hind feet, 2 m from the middle, set the limit
WALK_ORDER = {('rear', 'l'): 0.0, ('front', 'l'): 0.25, ('rear', 'r'): 0.5, ('front', 'r'): 0.75}
RUN_ORDER = {('rear', 'l'): 0.0, ('front', 'l'): 0.38, ('rear', 'r'): 0.5, ('front', 'r'): 0.88}
ASIDE, HEEL = 0.03, {'front': 0.45, 'rear': 1.0}                      # metres the feet go wider than at rest; how far each heel comes up
WALK_PUSH, RUN_PUSH = 0.75, 1.30                                     # m/s2: what the character movement is given, to and from each
SLIDE = 0.13                                                         # metres the neck goes forward for a full turn of the head
SEALED, OPEN = (-0.10, 0.22), (-0.14, 0.35)                          # shares of its radius a pit's skin, a pit's floor may move
SPACE = 'space'
BLENDS = [*(b for side in ('left', 'right') for b in (               # changes animbp_graph.py makes between clips that do not join
              ('idle', f'turn_{side}', 0.35), (f'turn_{side}', 'idle', 0.35),
              ('walk', f'walk_turn_{side}', SPACE), (f'walk_turn_{side}', 'walk', SPACE),
              ('run', f'run_turn_{side}', SPACE), (f'run_turn_{side}', 'run', SPACE),
              ('swim_forward', f'swim_turn_{side}', SPACE), (f'swim_turn_{side}', 'swim_forward', SPACE))),
          ('idle', 'walk_backward', 0.3), ('walk_backward', 'idle', 0.3), ('walk_backward', 'walk_start', 0.3),
          ('idle', 'swim_idle', 0.3), ('swim_idle', 'idle', 0.3), ('walk', 'swim_forward', 0.3), ('swim_forward', 'walk', 0.3),
          ('swim_idle', 'swim_forward', SPACE), ('swim_forward', 'swim_idle', SPACE)]
BANDS = {'walk': {'cycle_s': (0.9, 2.0), 'duty': (0.60, 0.80)}, 'run': {'cycle_s': (0.6, 1.1), 'duty': (0.48, 0.62)},
         'turn': {'cycle_s': (0.7, 1.6), 'duty': (0.55, 0.80)}, 'swim': {'cycle_s': (1.2, 4.0)}}
TIMES = {'idle': (2.0, 7.0), 'stretch': (2.5, 6.5), 'attack': (1.2, 4.0), 'attack_spawn': (5.0, 10.0), 'flinch': (0.5, 0.7), 'hit': (0.7, 1.4),
         'death': (1.5, 6.5), 'knockdown': (2.5, 6.0), 'death_start': (0.4, 1.4), 'jump_start': (0.3, 0.8), 'jump_loop': (0.5, 2.0), 'jump_land': (0.6, 1.5),
         'sleep_enter': (2.5, 6.0), 'sleep_loop': (4.0, 10.0), 'sleep_exit': (2.5, 6.0)}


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
        self.legs = {}
        for key in LEGS:
            ids = [self.index[f'{stem}_{key[1]}'] for stem in STEMS[key[0]]]
            toes = [i for i, p in enumerate(self.parent) if p == ids[2]]
            v = np.diff(self.head[ids], axis=0)
            self.legs[key] = {'ids': ids, 'solved': ids[:2], 'foot': ids[2], 'toes': toes, 'ball': self.tail[ids[2]].copy(), 'v': v,
                              'n': unit(np.cross(v[0], v[1])), 'bend': float(np.arccos(np.clip(unit(v[0]) @ unit(v[1]), -1, 1))),
                              'side': 1 if key[1] == 'l' else -1, 'length': float(np.linalg.norm(v, axis=1).sum()),
                              'toe_length': float(np.median(np.linalg.norm(self.tail[toes] - self.head[toes], axis=1)))}
        self.pits = [i for i, n in enumerate(self.names) if n.startswith('pit_')]
        way = self.tail[self.pits] - self.head[self.pits]
        self.normal, self.radius = unit(way), np.linalg.norm(way, axis=1) / 0.35                 # dome_quadruped_skeleton.py makes them so
        self.open = [k for k, i in enumerate(self.pits) if not self.names[i][4:].isdigit()]
        self.sealed = [k for k in range(len(self.pits)) if k not in self.open]
        y = self.head[self.pits][:, 1]
        self.back = (y - y.min()) / np.ptp(y)                        # 0 the foremost pit .. 1 the rearmost one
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

    def rim(self, *stems):
        """Of those the ones that can be the lowest in a pose near the rest pose: the farthest of every bone downward."""
        if not hasattr(self, '_rim'):
            self._rim = {}
        if stems not in self._rim:
            way = unit(np.random.default_rng(2).normal(size=(160, 3)) * [1, 1, 0.8] - [0, 0, 0.7])
            V, own = self.mesh['V'], self.verts(*stems)
            low = [own[self.mesh['owner'][own] == b] for b in np.unique(self.mesh['owner'][own])]
            self._rim[stems] = np.unique(np.concatenate([p[np.argmax(V[p] @ way.T, 0)] for p in low]))
        return self._rim[stems]

    def contacts(self):
        """How deep a leg is in the body, in the head or in another leg, and the head in the body, beyond the rest pose."""
        if not hasattr(self, '_contacts'):
            limbs = {'_'.join(k): [self.names[i] for i in (*leg['ids'][1:], *leg['toes'])] for k, leg in self.legs.items()}
            limbs['head'] = ['head']
            body = [n for n in self.names if n in ('pelvis', 'spine_01', 'chest', 'neck', 'belly') or n.startswith(('dome', 'pit_'))]
            self._contacts = limb_contacts.Contacts(self.mesh['V'], self.mesh['T'], np.array(self.names)[self.mesh['owner']], limbs, {'body': body})
        return self._contacts


@dataclass
class Clip:
    name: str
    frames: int
    loop: bool
    skeleton: Skeleton
    rot: dict = field(default_factory=dict)      # bone -> (samples, 3) degrees
    move: np.ndarray = None                      # pelvis translation, metres
    slide: np.ndarray = None                     # (samples,) metres the neck goes forward, beside what the turn of the head asks
    push: np.ndarray = None                      # (samples, pits) shares of the radius a pit goes out along its normal
    empty: np.ndarray = None                     # (samples, pits) the same inward and past the limits of life: a dead pit
    sag: np.ndarray = None                       # (samples, 3) metres the top of a dead dome is off its place, in the axes of the back
    press: np.ndarray = None                     # (samples,) metres the ground presses a dead belly in
    ball: dict = field(default_factory=dict)     # leg -> (samples, 3) offset of the sole from rest, metres
    pitch: dict = field(default_factory=dict)    # leg -> (samples,) degrees the heel is up
    roll: dict = field(default_factory=dict)     # leg -> (samples,) side turn of the foot
    yaw: dict = field(default_factory=dict)      # leg -> (samples,) turn of the foot about the vertical
    toe: dict = field(default_factory=dict)      # leg -> (samples,) degrees the toes bend down, beside what the foot asks
    given: dict = field(default_factory=dict)    # leg -> ((samples,) share, (samples, 3, 3, 3) turns) in place of the solve
    limp: dict = field(default_factory=dict)     # leg -> (samples,) degrees its toes are bent down while the body is simulated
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
    swing: np.ndarray = None                     # (samples, 9 + pits) state of the soft masses, set by jelly
    pace: np.ndarray = None                      # its speed, per second

    def __post_init__(self):
        n = self.frames + 1
        self.t, self.f = np.linspace(0, 1, n), np.arange(n, dtype=float)
        self.move, self.travel, self.slide = np.zeros((n, 3)), np.zeros(n), np.zeros(n)
        self.push, self.empty = np.zeros((n, len(self.skeleton.pits))), np.zeros((n, len(self.skeleton.pits)))
        self.sag, self.press = np.zeros((n, 3)), np.zeros(n)
        self.swing, self.pace = np.zeros((n, 9 + len(self.skeleton.pits))), np.zeros((n, 9 + len(self.skeleton.pits)))
        for leg in self.skeleton.legs:
            self.ball[leg], self.planted[leg] = np.zeros((n, 3)), np.ones(n, bool)
            for k in CURVES[1:]:
                getattr(self, k)[leg] = np.zeros(n)

    def add(self, bone, x=0.0, y=0.0, z=0.0):
        r = self.rot.setdefault(bone, np.zeros((self.frames + 1, 3)))
        for axis, value in enumerate((x, y, z)):
            r[:, axis] += value

    def mark(self, name, frame):
        self.markers.append({'name': name, 'frame': int(round(frame))})


# ---- the pose ----------------------------------------------------------------------------------------------------

def solve_leg(leg, parent_rot, base, target):
    """Turns (samples, 2, 3, 3) of the two long bones that bring the wrist or ankle to target, and what is missing, metres."""
    v, n = leg['v'], leg['n']
    u = np.einsum('fji,fj->fi', parent_rot, target - base)
    a, b = np.linalg.norm(v, axis=1)
    far = np.linalg.norm(u, axis=1)
    reach = np.clip(far, 1.15 * abs(a - b), REACH * (a + b))
    fold = np.arccos(np.clip((reach ** 2 - a * a - b * b) / (2 * a * b), -1, 1)) - leg['bend']
    lower = exp_map(fold[:, None] * n)
    end = v[0] + np.einsum('fij,j->fi', lower, v[1])
    return np.stack([q.swing_between(unit(end), unit(u)), lower], 1), np.abs(far - reach)


def limited(share, low, high):
    """Shares inside their range; the last fifth on both sides is reached softly."""
    a, b = 0.8 * low, 0.8 * high
    over = np.maximum(share - b, 0) / (high - b)
    under = np.maximum(a - share, 0) / (a - low)
    return np.clip(share, a, b) + (high - b) * np.tanh(over) - (a - low) * np.tanh(under)


def pushed(c):
    """Shares of the radius every pit is out, the throw of the body included."""
    s = c.skeleton
    out = c.push + 0.07 * np.tanh(c.swing[:, 9:] / 0.07)
    out[:, s.sealed], out[:, s.open] = limited(out[:, s.sealed], *SEALED), limited(out[:, s.open], *OPEN)
    return out - c.empty


DOME_ARM, TOP_ARM = 0.80, 0.55                                       # metres from the joints of the dome to the masses on them
MOST = (4.6, 5.2)                                                    # degrees the lower and the upper joint give at most
BELLY = np.array([0.035, 0.03, 0.045])


def soft_parts(c):
    """(turns of dome_01 and dome_02 in degrees (samples, 2, 3), shift of the belly in metres) from the state of the masses."""
    x = c.swing
    turns = [np.degrees(np.cross([0, 0, 1.0], x[:, k:k + 3]) / arm) for k, arm in ((0, DOME_ARM), (3, TOP_ARM))]
    size = [np.linalg.norm(t, axis=1, keepdims=True) for t in turns]
    turns = [t * most * np.tanh(z / most) / np.maximum(z, 1e-9) for t, z, most in zip(turns, size, MOST)]
    return np.stack(turns, 1), BELLY * np.tanh(x[:, 6:9] / BELLY)


def evaluate(clip, solve=True):
    """Forward pass with the leg solve. Returns turns D (samples, bones, 3, 3), world turns G, heads H, log."""
    s = clip.skeleton
    n, nb = clip.frames + 1, len(s.names)
    D = np.tile(np.eye(3), (n, nb, 1, 1))
    for bone, r in clip.rot.items():
        D[:, s.index[bone]] = turn(r[:, 0], r[:, 1], r[:, 2])
    sway, belly = soft_parts(clip)
    for k, bone in enumerate(('dome_01', 'dome_02')):
        D[:, s.index[bone]] = exp_map(np.radians(sway[:, k])) @ D[:, s.index[bone]]
    offset = np.zeros((n, nb, 3))
    offset[:, s.pits] = (pushed(clip) * s.radius)[..., None] * s.normal
    offset[:, s.index['belly']] = belly + clip.press[:, None] * [0, 0, 1]
    for bone in ('dome_01', 'dome_02'):
        offset[:, s.index[bone]] += 0.5 * clip.sag
    looks = sum(np.abs(clip.rot[b][:, 2]) for b in ('neck', 'head') if b in clip.rot)
    offset[:, s.index['neck'], 1] = -clip.slide - SLIDE * (1 - np.exp(-(looks / 4.0) ** 2))
    G, H = np.empty((n, nb, 3, 3)), np.empty((n, nb, 3))
    leg_of = {leg['ids'][0]: key for key, leg in s.legs.items()}
    log = {'short': {}, 'reach_clamped_frames': {}, 'leg_error_mm': 0.0}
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
            foot = turn(clip.pitch[key], clip.roll[key], clip.yaw[key])
            target = leg['ball'] + clip.ball[key] + np.einsum('fij,j->fi', foot, s.head[leg['foot']] - leg['ball'])
            solved, miss = solve_leg(leg, G[:, p], H[:, b], target)
            top = G[:, p] @ solved[:, 0] @ solved[:, 1]
            D[:, leg['ids']] = np.stack([solved[:, 0], solved[:, 1], np.swapaxes(top, -1, -2) @ foot], 1)
            # the toes lie flat while the foot carries and hang as far as there is room under it in the air
            room = np.degrees(np.arcsin(np.clip(clip.ball[key][:, 2] / leg['toe_length'], 0, 0.9)))
            hang = turn(np.clip(0.6 * clip.pitch[key] + clip.toe[key], -30, room), 0, clip.yaw[key])
            D[:, leg['toes']] = (np.swapaxes(foot, -1, -2) @ hang)[:, None]
            if key in clip.given:
                share, turns = clip.given[key]
                D[:, leg['ids']] = q.between(D[:, leg['ids']], turns, share[:, None])
                miss = np.where(share > 0, 0, miss)
            if clip.physics:
                first, last = clip.physics[:2]
                miss[first:last + 1] = 0
                if key in clip.limp:                                # from the way they were held to the way they hang
                    slip = np.clip((clip.f[first:last + 1] - first) / 8, 0, 1)[:, None]
                    hung = turn(clip.limp[key][first:last + 1], 0, 0)[:, None]
                    D[first:last + 1, leg['toes']] = q.between(np.repeat(D[first:first + 1, leg['toes']], last + 1 - first, 0), np.repeat(hung, len(leg['toes']), 1), slip)
            log['short'][key] = miss
            if (miss > 5e-4).any():
                log['reach_clamped_frames']['_'.join(key)] = int((miss > 5e-4).sum())
            log['leg_error_mm'] = max(log['leg_error_mm'], float(miss.max() * 1000))
        G[:, b] = np.einsum('fij,fjk->fik', G[:, p], D[:, b])
        if clip.physics and b in clip.physics[2]:
            first, last, given = clip.physics
            G[first:last + 1, b] = given[b][first:last + 1]
            D[first:last + 1, b] = np.einsum('fji,fjk->fik', G[first:last + 1, p], G[first:last + 1, b])
    log['leg_error_mm'] = round(log['leg_error_mm'], 3)
    return D, G, H, log


def balls_of(s, G, H):
    """leg -> (samples, 3) the middle of the sole in the world."""
    return {key: H[:, leg['foot']] + np.einsum('fij,j->fi', G[:, leg['foot']], leg['ball'] - s.head[leg['foot']]) for key, leg in s.legs.items()}


def near(c, wide):
    """(samples, samples) bell weights around every frame, round the end of a loop."""
    d = np.abs(c.f[:, None] - c.f[None])
    return np.exp(-0.5 * ((np.minimum(d, c.frames - d) if c.loop else d) / wide) ** 2)


def lowest(c, verts, frames=None, G=None, H=None):
    if G is None:
        _, G, H, _ = evaluate(c)
    return np.array([float(skin(c.skeleton, G, H, int(f), verts)[:, 2].min()) for f in (c.f if frames is None else frames)])


def held_ends(c, wide=5):
    """0 on a first or last frame that joins another clip, 1 from `wide` frames on."""
    far = np.minimum(c.f if 'start' in c.joins else c.f + np.inf, c.frames - c.f if 'end' in c.joins else c.f + np.inf)
    return np.sin(0.5 * np.pi * np.clip(far / wide, 0, 1)) ** 2


def spread(c, lack, wide):
    """The largest lack around every frame, falling off on both sides without a corner; round the end of a loop."""
    bell = near(c, 1.0)
    if c.loop:
        bell[:, -1] = 0
    return bell @ (near(c, wide) * lack[None]).max(1) / bell.sum(1)


def keep_feet(c, rounds=8, wide=3.0):
    """Bring the body down on the frames where a standing foot is out of the reach of its leg, in one slow bend; a foot in the
    air that its leg cannot bring where its path goes follows the leg."""
    for _ in range(rounds):
        _, G, H, log = evaluate(c)
        lack = np.max([np.where(c.planted[k], log['short'][k], 0) for k in c.skeleton.legs], axis=0)
        if lack.max() > 1e-4:
            c.move[:, 2] -= 1.5 * spread(c, lack, wide) * held_ends(c)
        loose, soles = 0.0, balls_of(c.skeleton, G, H)
        for key, leg in c.skeleton.legs.items():
            air = ~c.planted[key] & (log['short'][key] > 0)
            if not air.any():
                continue
            miss = np.where(air[:, None], soles[key] - leg['ball'] - c.ball[key], 0)
            bell = near(c, 1.2) * ~c.planted[key][:, None]
            most = (bell * np.linalg.norm(miss, axis=1)[None]).argmax(1)
            c.ball[key] += 1.1 * bell[np.arange(c.frames + 1), most][:, None] * miss[most] * held_ends(c, 2)[:, None]
            loose = max(loose, float(np.linalg.norm(miss, axis=1).max()))
        if max(lack.max(), loose) < 1e-4:
            return


def clear_ground(c, sink=0.006, rounds=4, wide=2.0):
    """Lift the frames where the body would pass through the ground, the belly where it hangs then."""
    jelly(c)
    body = c.skeleton.rim('pelvis', 'spine', 'chest', 'neck', 'dome', 'belly')
    for _ in range(rounds):
        lack = np.maximum(0, -sink - lowest(c, body))
        if lack.max() < 0.0005:
            return
        c.move[:, 2] += (near(c, wide) * lack[None]).max(1) * (held_ends(c, 2) if not c.physics else 1)


def chin_up(c, sink=0.006, rounds=5):
    """Raise the head on the frames where the shovel would go into the ground."""
    face = c.skeleton.rim('head')
    for _ in range(rounds):
        lack = np.maximum(0, -sink - lowest(c, face))
        if lack.max() < 0.0005:
            return
        up = np.degrees((near(c, 2.0) * lack[None]).max(1) / 0.95) * held_ends(c, 2)
        c.add('neck', x=-0.4 * up)
        c.add('head', x=-0.7 * up)


# ---- the soft masses ---------------------------------------------------------------------------------------------

def jelly(c, loose=None):
    """The dome, the belly and the skins of the pits get mass. State per sample: the way of the middle of the dome from its
    place on the back (3), of its upper half from there (3), of the belly (3), each in metres in the axes of the back, and of
    every pit along its normal in shares of its radius. A loop is run until it repeats; a clip that joins another begins with
    the swing the other one has there and passes over to it at its end. loose: (samples,) 0..1, the life goes out of it."""
    s, n = c.skeleton, c.frames + 1
    c.swing[:] = 0
    _, G, H, _ = evaluate(c, solve=False)
    back = s.index['spine_01']
    G0 = G[:, back]
    middle = s.head[s.index['dome_01']] + [0, 0, DOME_ARM]
    P = H[:, back] + np.einsum('fij,j->fi', G0, middle - s.head[back])
    P[:, 1] -= c.travel / 100
    loops, steps = (6, 8) if c.loop else (1, 8)
    span = np.arange(c.frames * loops + 1)
    tile = lambda x: x if loops == 1 else np.concatenate([x[:-1]] * loops + [x[-1:]])
    if c.loop:
        P[-1] = P[0]
    at = np.arange(c.frames * loops * steps + 1) / steps
    acc = CubicSpline(span, tile(P), axis=0, bc_type='periodic' if c.loop else 'not-a-knot')(at, 2) * FPS ** 2
    size = np.linalg.norm(acc, axis=1, keepdims=True)
    acc *= 25 * np.tanh(size / 25) / np.maximum(size, 1e-9)
    turns = tile(G0)[np.minimum(np.round(at).astype(int), len(span) - 1)]
    acc = np.einsum('fji,fj->fi', turns, acc)
    lean = np.einsum('fji,j->fi', turns, [0, 0, -9.81]) - [0, 0, -9.81]
    limp = np.zeros(len(at)) if loose is None else np.interp(at, c.f, loose)
    pits = len(s.pits)
    rng = np.random.default_rng(5)
    om = TAU * np.r_[np.repeat([1.20, 1.70, 1.90], 3), rng.uniform(2.3, 3.4, pits)]
    damp = np.r_[np.repeat([0.24, 0.26, 0.26], 3), np.full(pits, 0.22)]
    x, v = np.zeros(9 + pits), np.zeros(9 + pits)
    before = c.joins.get('start') if not c.loop else None
    if before:
        other = loop_of(s, before[0])
        x, v = other.swing[before[1] % other.frames].copy(), other.pace[before[1] % other.frames].copy()
    X, Y, dt = np.empty((len(at), 9 + pits)), np.empty((len(at), 9 + pits)), 1 / FPS / steps
    for k in range(len(at)):
        X[k], Y[k] = x, v
        a, g = acc[k], lean[k] * (0.6 + 0.9 * limp[k])
        pull = -om ** 2 * (1 - 0.45 * limp[k]) * x - 2 * damp * om * v
        pull[:3] += g - a
        pull[3:6] += g - a - 0.5 * pull[:3]
        pull[6:9] += 0.5 * g - a
        pull[9:] -= (s.normal @ a) / s.radius
        v = v + dt * pull
        x = x + dt * v
    X, Y = X[::steps][-n:], Y[::steps][-n:]
    if c.loop:
        ramp = np.linspace(0, 1, n)[:, None]
        X, Y = X + ramp * (X[0] - X[-1]), Y + ramp * (Y[0] - Y[-1])
    elif 'end' in c.joins:
        name, f = c.joins['end']
        other = loop_of(s, name)
        long = min(26, int(0.45 * c.frames))
        w = way_of.quintic((c.f - (c.frames - long)) / long)[:, None]
        k = (f + c.f.astype(int) - c.frames) % other.frames
        X, Y = X * (1 - w) + other.swing[k] * w, Y * (1 - w) + other.pace[k] * w
    c.swing[:], c.pace[:] = X, Y
    return c


_loop = {}


def loop_of(s, name):
    """A loop the others join, built once in every process."""
    if (id(s), name) not in _loop:
        _loop[id(s), name] = {'idle': idle, 'walk': walk, 'run': run, 'jump_loop': jump_loop, 'sleep_loop': sleep_loop}[name](s)
    return _loop[id(s), name]


# ---- shared poses ------------------------------------------------------------------------------------------------

def throb(c, amount, wave=0.0, pits=None):
    """The skins of the sealed pits swell by amount (shares of the radius, per sample). wave: samples the last pits are late
    behind the first ones; pits: a weight for each one instead of all alike."""
    s = c.skeleton
    amount = np.broadcast_to(np.asarray(amount, float), c.f.shape)
    for k in s.sealed:
        got = np.interp(c.f - wave * s.back[k], c.f, amount, period=c.frames if c.loop else None) if wave else amount
        c.push[:, k] += got * (1.0 if pits is None else pits[k])


def pump(c, amount, cycles):
    """The floors of the open pits work slowly, each in its own time."""
    for n, k in enumerate(c.skeleton.open):
        c.push[:, k] += amount * np.sin(TAU * (cycles * c.t + 0.21 * n)) if c.loop else amount


def breathe(c, cycles, deep=0.07):
    """Slow breaths that go through the dome from the front to the back, with a double throb in the skins of the pits."""
    w = TAU * cycles * c.t
    beat = np.maximum(0, np.sin(3 * w)) ** 6 + 0.6 * np.maximum(0, np.sin(3 * w - 1.0)) ** 6
    throb(c, deep * (1 - np.cos(w)) / 2 + 0.035 * beat, wave=9)
    c.add('dome_01', x=0.5 * np.sin(w))
    c.add('dome_02', x=0.6 * np.sin(w - 0.5))


def stance(c):
    """The pose every clip starts from: a little lower on its legs than the rest pose, the shovel carried off the ground."""
    c.move[:, 2] -= 0.03
    c.slide += 0.02
    c.add('neck', x=-2.0)
    c.add('head', x=-2.5)


def curves(c):
    """What a clip hands to another one: name -> (samples, ...) of everything that is authored but the feet."""
    return {**{('rot', b): r for b, r in c.rot.items()}, 'move': c.move, 'slide': c.slide, 'push': c.push}


def lay(c, pose, env=1.0):
    """Add env times what curves() gave, sampled for this clip or as one pose."""
    env = np.broadcast_to(np.asarray(env, float), c.t.shape)
    part = lambda v, ndim: env.reshape(-1, *[1] * (ndim - 1)) * v
    for key, v in pose.items():
        if key == 'slide':
            c.slide += env * v
        elif isinstance(key, tuple):
            c.add(key[1], *part(v, 2).T)
        else:
            setattr(c, key, getattr(c, key) + part(v, 2))


def playing(loop, clock):
    """curves() of a loop at the frames clock (any numbers)."""
    at = np.asarray(clock, float) % loop.frames
    f = np.arange(loop.frames + 1)
    return {k: CubicSpline(f, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic')(at) for k, v in curves(loop).items()}


def opened(s, name, frames, ends=True, first=('idle', 0)):
    """A clip that goes on with the idle: it leaves its first frame with the speed the idle has there and, with ends, comes back
    to it in the same way; between them the breath goes on or, in a short clip, back."""
    c = Clip(name, frames, False, s)
    rest = loop_of(s, first[0])
    c.joins = {'start': first}
    if ends:
        c.joins['end'] = first
        turns = round(frames / rest.frames)
        clock = c.f + (turns * rest.frames - frames) * way_of.quintic(c.t)
    else:
        clock = 14 * (1 - np.exp(-c.f / 14))
    lay(c, playing(rest, first[1] + clock))
    return c


def step(c, key, a, b, to, lift=0.12, roll=8.0, mark=True):
    """One step between the samples a and b: the heel comes up, the foot swings over the ground and lands flat at offset to."""
    u = np.clip((c.f - a) / (b - a), 0, 1)
    go = u * u * (3 - 2 * u)
    start = c.ball[key].copy()
    c.ball[key] = start + (np.asarray(to, float) - start) * go[:, None]
    c.ball[key][:, 2] += np.where((u > 0) & (u < 1), lift * np.sin(np.pi * u ** 0.85) ** 1.5, 0)
    c.pitch[key] += heel(c.f, a, b, 0.3 * (b - a), roll)
    c.planted[key] &= (c.f <= a) | (c.f >= b)
    if mark:
        c.mark(f'footstep_{key[0]}_{key[1]}', b)


def heel(f, off, on, before, roll):
    """Pitch of a foot around one swing: up before it leaves, more in the air, flat when it lands."""
    u = np.clip((f - off) / (on - off), 0, 1)
    air = (f >= off) & (f < on)
    return np.where(air, roll * keys(u, (0.0, 1.0), (0.3, 1.9), (0.85, -0.2), (1.0, 0.0)), np.where((f < off) & (f >= off - before), roll * keys((f - off + before) / before, (0, 0), (1, 1)), 0))


def idle(s):
    """The weight goes slowly over the four legs, the dome swings after it and breathes, the pits throb from front to back, the
    shovel feels along the ground."""
    c = Clip('idle', 132, True, s)
    stance(c)
    w = TAU * c.t
    c.move += np.stack([0.028 * np.sin(w), 0.014 * np.sin(w + 1.1), -0.010 * (1 - np.cos(2 * w)) / 2], -1)
    c.add('pelvis', x=0.6 * np.sin(w + 1.9), y=1.3 * np.sin(w + 0.3), z=0.9 * np.sin(w - 0.4))
    c.add('spine_01', y=-0.4 * np.sin(w), z=-0.5 * np.sin(w - 0.6))
    c.add('chest', y=-0.6 * np.sin(w - 0.2), z=0.7 * np.sin(w - 0.9))
    sniff = bump(c.t, 0.34, 0.41) - 0.6 * bump(c.t, 0.42, 0.49) + 0.7 * bump(c.t, 0.80, 0.87)
    c.add('neck', x=1.0 * np.sin(2 * w - 0.8), z=1.2 * np.sin(w - 1.2))
    c.add('head', x=1.6 * np.sin(2 * w - 1.5) - 1.4 * sniff, y=1.1 * np.sin(w - 1.6), z=2.6 * np.sin(w - 1.7))
    breathe(c, 2)
    pump(c, 0.06, 1)
    return jelly(c)


# ---- idle breaks -------------------------------------------------------------------------------------------------

def stretch(s):
    """The fore feet go out one after the other, the chest sinks between them with the rump up and the shovel along the ground;
    then it draws itself forward over them, the hind legs long, and shakes the dome."""
    c = opened(s, 'stretch', 162)
    f = c.f
    bow = flow(f, (0, 0), (26, 0.1), (56, 1), (76, 0.95), (100, 0), (162, 0))
    pull = flow(f, (0, 0), (78, 0), (106, 1), (116, 0.95), (138, 0), (162, 0))
    for side, a in (('l', 6), ('r', 20)):
        d = s.legs[('front', side)]['side']
        step(c, ('front', side), a, a + 13, [0.05 * d, -0.16, 0])
        step(c, ('front', side), a + 114, a + 127, [0, 0, 0])
    tremble = np.sin(TAU * 7 * f / FPS) * np.maximum(bump(f, 54, 80), 0.7 * bump(f, 100, 120))
    c.move += np.outer(bow, [0, 0.10, -0.03]) + np.outer(pull, [0, -0.17, 0.01])
    c.add('pelvis', x=5.0 * bow - 2.5 * pull + 0.25 * tremble)
    c.add('spine_01', x=1.5 * bow - 1.0 * pull)
    c.add('chest', x=1.5 * bow - 2.0 * pull)
    c.add('neck', x=-5.0 * bow - 4.0 * pull)
    c.add('head', x=-3.0 * bow - 6.0 * pull + 0.6 * tremble)
    c.slide += 0.08 * bow + 0.06 * pull
    throb(c, 0.10 * bow + 0.05 * tremble * bow, wave=8)
    shake = np.sin(TAU * (f - 126) / 9) * bump(f, 124, 158) ** 1.2
    c.add('spine_01', y=1.6 * shake)
    c.add('dome_01', y=1.6 * shake)
    c.add('head', y=-3.0 * shake)
    return settled(c)


def settled(c):
    """The last pass of a clip on its feet: legs in reach, nothing in the ground, the soft masses."""
    keep_feet(c)
    clear_ground(c)
    chin_up(c)
    keep_feet(c, 3)
    return jelly(c)


def idle_look(s):
    """Something moved: it stops, lifts the shovel, comes forward and turns it slowly to the left, then to the right with the
    whole front of the body; one fore foot steps to follow and goes home."""
    c = opened(s, 'idle_look', 156)
    f = c.f
    gaze = lambda late: flow(f - late, (-9, 0), (12, 0), (32, 1), (58, 0.92), (84, -1), (116, -0.9), (140, 0), (156, 0))
    up = flow(f, (0, 0), (8, 0), (26, 1), (60, 0.7), (78, 1), (114, 0.8), (142, 0), (156, 0))
    c.add('head', x=-6.0 * up, y=2.5 * gaze(3), z=4.2 * gaze(0))
    c.add('neck', x=-4.0 * up, z=2.6 * gaze(3))
    c.add('chest', z=1.8 * gaze(5))
    c.add('spine_01', z=1.4 * gaze(7))
    c.add('pelvis', x=-1.0 * up, y=-1.0 * gaze(8), z=1.6 * gaze(8))
    c.move += np.stack([0.055 * gaze(8), -0.03 * up, 0.02 * up], -1)
    c.slide += 0.05 * up
    step(c, ('front', 'r'), 70, 84, [-0.13, -0.04, 0])
    step(c, ('front', 'r'), 126, 140, [0, 0, 0])
    throb(c, 0.05 * bump(f, 24, 50) + 0.06 * bump(f, 80, 108), wave=6)
    return settled(c)


def idle_sniff(s):
    """The shovel goes down and ploughs along the ground in two short pushes, side to side, then snorts the dust away."""
    c = opened(s, 'idle_sniff', 144)
    f = c.f
    down = flow(f, (0, 0), (8, 0), (30, 1), (92, 1), (112, 0), (144, 0))
    plough = flow(f, (0, 0), (30, 0), (44, 1), (54, 0.55), (70, 1.25), (92, 0.6), (116, 0), (144, 0))
    side = np.sin(TAU * (f - 30) / 40) * bump(f, 28, 96) ** 0.5
    snort = bump(f, 98, 106) - 0.7 * bump(f, 104, 114) + 0.8 * bump(f, 113, 121)
    c.add('pelvis', x=2.4 * down, z=0.8 * side)
    c.add('spine_01', x=0.8 * down)
    c.add('chest', x=1.2 * down, z=1.2 * side)
    c.add('neck', x=3.0 * down - 2.0 * snort, z=1.8 * side)
    c.add('head', x=4.5 * down - 5.5 * snort + 0.6 * np.sin(TAU * f / 9) * bump(f, 32, 92), y=1.6 * side, z=3.0 * side)
    c.move += np.outer(plough, [0, -0.06, 0]) + np.outer(down, [0, 0, -0.035])
    c.slide += 0.05 * plough
    throb(c, 0.05 * bump(f, 40, 58) + 0.06 * bump(f, 66, 86) + 0.08 * bump(f, 97, 112), wave=5)
    return settled(c)


def idle_roar(s):
    """It gathers itself low, throws the shovel up and the whole dome shakes while the pits throb out of step; the front of the
    body rocks from one fore leg to the other, then the weight comes down again."""
    c = opened(s, 'idle_roar', 138)
    f = c.f
    load = flow(f, (0, 0), (20, 1), (32, 0), (138, 0))
    up = flow(f, (0, 0), (18, 0), (36, 1), (84, 0.92), (106, -0.12), (118, 0.04), (138, 0))
    rage = bump(f, 28, 96) ** 0.7
    quake = np.sin(TAU * 4.3 * f / FPS)
    c.move += np.outer(load, [0, 0.05, -0.055]) + np.outer(up, [0, 0.05, 0.045])
    c.add('pelvis', x=1.8 * load - 3.6 * up + 0.25 * quake * rage, y=1.1 * np.sin(TAU * (f - 30) / 34) * rage)
    c.add('spine_01', x=-1.0 * up)
    c.add('chest', x=1.0 * load - 1.8 * up, y=0.5 * quake * rage)
    c.add('neck', x=4.0 * load - 8.0 * up, z=1.0 * np.sin(TAU * (f - 34) / 21) * rage)
    c.add('head', x=5.0 * load - 9.0 * up + 1.1 * np.sin(TAU * 6.5 * f / FPS) * rage, z=2.6 * np.sin(TAU * (f - 34) / 21) * rage)
    c.slide += 0.09 * up
    c.add('dome_01', y=1.9 * quake * rage, x=0.9 * np.sin(TAU * 4.3 * f / FPS + 1.2) * rage)
    c.add('dome_02', y=2.4 * np.sin(TAU * 4.3 * f / FPS - 0.8) * rage, x=1.0 * np.sin(TAU * 4.3 * f / FPS + 0.4) * rage)
    for k in range(len(s.pits)):
        own = 0.5 + 0.5 * np.sin(TAU * (f * 2.4 / FPS + 0.37 * k))
        c.push[:, k] += rage * ((0.05 + 0.13 * own) if k in s.sealed else (0.02 + 0.16 * own))
    c.mark('roar', 34)
    return settled(c)


# ---- locomotion --------------------------------------------------------------------------------------------------

def centre(s, key):
    """Where the middle of a contact lies, metres from the rest place of the foot: a little outward and toward the hip or the
    shoulder, no farther, or the heel of a fore foot and the ankle of a hind foot come up into the plates."""
    leg = s.legs[key]
    return np.array([ASIDE * leg['side'], (0.30 if key[0] == 'front' else 0.45) * float(s.head[leg['ids'][0]][1] - s.head[leg['foot']][1])])


def gait(c, order, duty, lift, roll, speed, rate=0.0):
    """Paths of the feet while the game moves the actor at speed (cm/s) and turns it at rate (deg/s, left positive): a foot that
    carries holds still in the world, and turns with it."""
    s = c.skeleton
    cycle_s, v, w = c.frames / FPS, speed / 100, np.radians(rate)
    down_s, air_s = duty * cycle_s, (1 - duty) * cycle_s
    for key, start in order.items():
        leg = s.legs[key]
        x0 = leg['ball'][:2] + centre(s, key)
        if rate and key[0] == 'rear':                               # the turn swings the hind feet out as it is
            x0[0] -= 2.5 * ASIDE * leg['side']

        def at(tau):
            tau = np.asarray(tau, float)
            if not w:
                return x0 + np.stack([0 * tau, v * tau], -1)
            middle, a = np.array([v / w, 0]), -w * tau
            d = x0 - middle
            return middle + np.stack([np.cos(a) * d[0] - np.sin(a) * d[1], np.sin(a) * d[0] + np.cos(a) * d[1]], -1)
        speed_at = lambda tau: (at(tau + 1e-4) - at(tau - 1e-4)) / 2e-4
        ph = (c.t - start) % 1.0
        ph[np.isclose(ph, 1.0)] = 0.0
        down = ph < duty - 1e-9
        u = np.clip((ph - duty) / (1 - duty), 0, 1)
        k = u[:, None]
        a, b, va, vb = at(down_s / 2), at(-down_s / 2), speed_at(down_s / 2) * air_s, speed_at(-down_s / 2) * air_s
        swing = (2 * k ** 3 - 3 * k ** 2 + 1) * a + (k ** 3 - 2 * k ** 2 + k) * va + (3 * k ** 2 - 2 * k ** 3) * b + (k ** 3 - k ** 2) * vb
        stand = (ph - duty / 2) * cycle_s
        c.ball[key][:, :2] += np.where(down[:, None], at(stand), swing) - leg['ball'][:2]
        c.ball[key][:, 2] += np.where(down, 0, lift * np.sin(np.pi * u ** 0.85) ** 1.5)
        c.pitch[key] += heel(ph * c.frames, duty * c.frames, c.frames, 0.38 * duty * c.frames, HEEL[key[0]] * roll)
        c.yaw[key] += -rate * np.where(down, stand, down_s / 2 - down_s * way_of.fade(u))
        c.planted[key] = down
        c.mark(f'footstep_{key[0]}_{key[1]}', round(start * c.frames) % c.frames)


def lumber(c, sway, tilt, yaw, bob, nod, front=0.25, bounce=False, look=0.0, lean=0.0):
    """The trunk over the feet. It goes over the legs that carry, the hip and the shoulder of a swinging leg come forward with it
    and drop a little; the hind and the fore end rise and fall by turns, which rocks it along its length. bounce: it sinks into
    its legs in the middle of a contact (run) instead of going over them (walk)."""
    p = TAU * c.t
    rear, fore = np.cos(2 * (p - TAU * 0.37)), np.cos(2 * (p - TAU * (0.37 + front)))      # 1 where that end is highest in a walk
    if bounce:
        rear, fore = -np.cos(2 * (p - TAU * 0.27)), -np.cos(2 * (p - TAU * (0.27 + front)))
    c.move += np.stack([-sway * np.cos(p - 0.3), 0.3 * sway * np.sin(2 * p), bob * 0.5 * (rear + fore)], -1)
    c.add('pelvis', x=nod * 0.5 * (rear - fore), y=0.6 * lean + tilt * np.cos(p - 0.1), z=0.35 * look - yaw * np.cos(p))
    late = TAU * front
    c.add('spine_01', y=0.4 * lean - 0.4 * tilt * np.cos(p - 0.5), z=0.2 * look + 0.5 * yaw * np.cos(p))
    c.add('chest', x=-0.3 * nod * (rear - fore), y=-0.4 * tilt * np.cos(p - late), z=0.2 * look - 0.6 * yaw * np.cos(p - late))
    c.add('neck', x=-0.8 * nod * np.sin(2 * p + 0.6), y=-0.5 * lean, z=0.4 * look + 0.35 * yaw * np.cos(p - late - 0.4))
    c.add('head', x=-1.0 * nod * np.sin(2 * p - 0.1), y=-0.5 * lean - 0.3 * tilt * np.cos(p - late - 0.6), z=0.7 * look + 0.5 * yaw * np.cos(p - late - 0.8))


def locomotion(s, name, frames, order, duty, lift, roll, speed, rate=0.0, family='walk', direction='forward', drop=0.03, **body):
    c = Clip(name, frames, True, s, speed=speed, gait=family, turn_rate=rate, direction=direction)
    stance(c)
    c.move[:, 2] -= drop
    if family == 'run':
        c.add('pelvis', x=0.8)
        c.add('neck', x=-1.5)
        c.slide += 0.03
    gait(c, order, duty, lift, roll, speed, rate)
    lumber(c, look=np.sign(rate) * (4.2 if family == 'run' else 5.0), lean=np.sign(rate) * (1.0 if family == 'run' else 0.8), **body)
    throb(c, 0.045 + (0.05 if family == 'run' else 0.035) * np.sin(2 * TAU * c.t), wave=0.25 * frames)
    pump(c, 0.07 if family == 'run' else 0.05, 1)
    keep_feet(c)
    clear_ground(c)
    return jelly(c)


def walk(s, name='walk', rate=0.0, direction='forward'):
    frames, duty = (34, 0.68) if rate else (42, 0.74)
    return locomotion(s, name, frames, WALK_ORDER, duty, 0.13, 9.0, WALK, rate, 'walk', direction, sway=0.045, tilt=1.5, yaw=2.2, bob=0.012, nod=1.0)


def run(s, name='run', rate=0.0, direction='forward'):
    frames, duty = (20, 0.52) if rate else (25, 0.53)
    return locomotion(s, name, frames, RUN_ORDER, duty, 0.17, 12.0, RUN, rate, 'run', direction, drop=0.05, sway=0.034, tilt=1.9, yaw=2.4, bob=0.030, nod=1.8, front=0.38, bounce=True)


def walk_backward(s):
    """The order of the feet turned round in time: it feels its way back, the fore foot before the hind foot of that side."""
    order = {k: (1 - v) % 1.0 for k, v in WALK_ORDER.items()}
    return locomotion(s, 'walk_backward', 48, order, 0.74, 0.10, 5.0, BACK, 0.0, 'walk', 'backward', sway=0.045, tilt=1.4, yaw=-1.6, bob=0.010, nod=0.9)


def turn_in_place(s, side):
    sign = 1 if side == 'left' else -1
    c = Clip(f'turn_{side}', 28, True, s, gait='turn', turn_rate=sign * SPOT_TURN, direction=side)
    stance(c)
    c.move[:, 2] -= 0.03
    gait(c, WALK_ORDER, 0.62, 0.11, 5.0, 0.0, sign * SPOT_TURN)
    lumber(c, sway=0.030, tilt=1.2, yaw=1.0, bob=0.012, nod=0.8, look=sign * 6.0, lean=sign * 0.8)
    throb(c, 0.045 + 0.035 * np.sin(2 * TAU * c.t), wave=7)
    pump(c, 0.05, 1)
    keep_feet(c)
    clear_ground(c)
    c.facts['blend_s'] = 0.35
    return jelly(c)


# ---- the passages between standing, walking and running ----------------------------------------------------------

LATE = 3                                                             # frames before the end in which a contact is already that of the loop

@dataclass
class Gait:
    """A loop as a passage reads it. order: start of each contact; lift in metres; speed in m/s."""
    clip: Clip
    order: dict = None
    duty: float = 1.0
    lift: float = 0.0
    roll: float = 0.0

    def __post_init__(self):
        n = self.clip.frames
        self.seconds, self.speed, self.stands = n / FPS, self.clip.speed / 100, self.order is None
        at = np.arange(n + 1) / n
        self.curve = lambda v: CubicSpline(at, np.concatenate([v[:-1], v[:1]]), axis=0, bc_type='periodic')
        self.all = {k: self.curve(v) for k, v in curves(self.clip).items()}
        self.move = self.all['move']
        self.leg = {(k, key): self.curve(getattr(self.clip, k)[key]) for k in CURVES for key in self.clip.skeleton.legs}


def gaits(s):
    return {'idle': Gait(loop_of(s, 'idle')), 'walk': Gait(loop_of(s, 'walk'), WALK_ORDER, 0.74, 0.13, 9.0),
            'run': Gait(loop_of(s, 'run'), RUN_ORDER, 0.53, 0.17, 12.0)}


def places(s, a, b, contacts, way, frames, entry):
    """Where each contact stands: metres from the rest place of the foot on the ground of frame 0. A foot that stands when the
    clip begins or ends stands where the loop has it."""
    out = {}
    for key, pairs in contacts.items():
        spots = []
        for on, off in pairs:
            if a.stands and on == -np.inf:
                spot = np.zeros(2)
            elif b.stands and off == np.inf:
                spot = np.array([0.0, -way(frames / FPS)])
            elif not a.stands and on <= 0 < off:
                spot = a.leg[('ball', key)](entry / a.clip.frames)[:2]
            elif not b.stands and on <= frames and off > frames - LATE:                         # also one that has just been lifted
                f = min(frames, off - 1)
                spot = b.leg[('ball', key)](((f - frames) / b.clip.frames) % 1.0)[:2] - [0.0, way(f / FPS)]
            else:
                spot = centre(s, key) - [0.0, way(0.5 * (on + off) / FPS)]
            spots.append(spot)
        out[key] = spots
    return out


def passage(s, name, a, b, push, frames, entry=0, quick=0.0, wake=2.5, swing=(7, 9.0)):
    """One passage from gait a to gait b, as chain_quadruped_passages.passage: the actor gains or loses speed at push m/s2 from
    the first frame, one beat bends from that of a to that of b, every foot stands on its place in the world from its footfall
    to the next lift. swing: the fewest frames a foot may be in the air, and the number it should have. Of all lengths and beats the
    best is built: no leg at its end, no hurried beat, no short swing, then the shortest."""
    way, ramp = way_of.ride(a, b, push)
    steady = [1 / g.seconds / FPS for g in (a, b) if not g.stands]
    drop, floor, best = max(-g.move(0)[2] for g in (a, b)), 1 if 'run' in (a.clip.name, b.clip.name) else 2, None
    for n in frames:
        if ramp * FPS > n - (16 if b.stands else 3):
            continue
        span = None if a.stands or b.stands else min(ramp * FPS + 4, n - 4)
        for more in (0, 1, -1) if not (a.stands or b.stands) else (0,):
            first = None if a.stands else entry / a.clip.frames
            last = None if b.stands else (0.0 if a.stands else round(first + n / FPS * 0.5 * (1 / a.seconds + 1 / b.seconds)) + more)
            f, phase, rate = way_of.beat(a, b, n, first, last, quick, span)
            slow, fast = rate.min() / min(steady), rate.max() / max(steady) - max(quick, 0)
            if slow < 0.80 or fast > 1.30:
                continue
            for quiet in np.arange(0.40, 1.45, 0.05) if b.stands else (None,):
                contacts = asked = way_of.footfalls(a, b, f, phase, n, None if quiet is None else first + quiet, wake, span)
                if not b.stands and any(on <= 0 and off > n - LATE for pairs in contacts.values() for on, off in pairs):
                    continue                                        # a foot that never steps cannot stand where both loops have it
                spots = places(s, a, b, contacts, way, n, entry)
                for _ in range(4 if b.speed > a.speed else 0):
                    contacts = way_of.spent(s, asked, spots, way, drop, n)
                    spots = places(s, a, b, contacts, way, n, entry)
                worst = way_of.strain(s, contacts, spots, way, drop, n)
                air = min([on - off for p in contacts.values() for (_, off), (on, _) in zip(p, p[1:]) if on > 0 and off < n], default=12)
                if worst > 1.02 or air < swing[0] or way_of.support(contacts, n) < floor or b.stands and max(p[-1][0] for p in contacts.values()) > n - 10:
                    continue
                cost = n + 1000 * max(0, worst - 0.96) + 60 * max(0, fast - 1.12) + 60 * max(0, 0.92 - slow) + 6 * max(0, swing[1] - air)
                if best is None or cost < best[0]:
                    best = cost, n, f, phase, contacts, spots
    if best is None:
        raise ValueError(f'{name}: no footfalls let the legs follow {push} m/s2 in {frames}')
    return build(s, name, a, b, push, *best[1:], way, entry)


def build(s, name, a, b, push, n, fine, phase, contacts, spots, way, entry):
    c = Clip(name, n, False, s)
    f = c.f
    c.travel = 100 * way(f / FPS)
    beat_at = np.interp(f, fine, phase)
    clock = {id(a): f / a.clip.frames if a.stands else beat_at, id(b): (f - n) / b.clip.frames if b.stands else beat_at}
    over = way_of.quintic((f - 1) / (n - 4))                        # the trunk passes from one movement to the other
    for g, w in ((a, 1 - over), (b, over)):
        lay(c, {k: v(clock[id(g)] % 1.0) for k, v in g.all.items()}, w)
    walkers, swings = [g for g in (a, b) if not g.stands], []
    for key, pairs in contacts.items():
        now = {'ball': np.zeros((n + 1, 3)), 'pitch': np.zeros(n + 1), 'yaw': np.zeros(n + 1)}
        down, stays = np.zeros(n + 1, bool), []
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
            amp = 1.0 if off < 0 or on > n else float(np.clip(0.35 + 0.80 * np.linalg.norm(r - p) / (g.speed * g.seconds), 0.50, 1.0))
            air = (f >= off - 1e-6) & (f < on - 1e-6)
            now['ball'][air, :2] = (p + np.outer(way_of.fade(u), r - p))[air]
            now['ball'][:, 2] += np.where(air, amp * lift * np.sin(np.pi * u ** 0.85) ** 1.5, 0)
            before = 0.38 * g.duty * g.seconds * FPS
            now['pitch'] += heel(f, off, on, min(before, 0.9 * off) if a.stands and off > 0 else before, amp * HEEL[key[0]] * roll)
            if on <= n:
                c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': int(np.ceil(on - 1e-6))})
            if off > 0:
                swings.append((key, off, on, amp))
        now['ball'][:, 1] += c.travel / 100
        for on, off, ground in stays:                               # what a foot is doing when the clip begins or ends, the loop does
            for g, at, w in ((a, (entry + f) / a.clip.frames, 1 - way_of.quintic(f / off if 0 < off < np.inf else f * 0)),
                             (b, (f - n) / b.clip.frames, way_of.quintic((f - max(on, 0)) / (n - max(on, 0))) if on < n else f * 0 + 1)):
                if g.stands or not (on <= 0 < off if g is a else on <= n and off > (n - LATE if ground else n)):
                    continue
                here = (f >= on - 1e-6) & (f < off - 1e-6)
                for k in now if not ground else ('pitch',):
                    gap = (g.leg[(k, key)](at % 1.0) - now[k]) * (w[:, None] if k == 'ball' else w)
                    now[k][here] += gap[here]
        c.ball[key], c.pitch[key], c.yaw[key], c.planted[key] = now['ball'], now['pitch'], now['yaw'], down
    c.joins = {'start': (a.clip.name, entry), 'end': (b.clip.name, 0)}
    settle = abs(b.speed - a.speed) / push * FPS
    c.facts['passage'] = {'from_cm_s': a.clip.speed, 'to_cm_s': b.clip.speed, 'acceleration_cm_s2': round(100 * push, 1), 'settled_frame': round(settle, 2)}
    weight(c, f, a, b, swings, settle)
    keep_feet(c)
    clear_ground(c)
    chin_up(c)
    keep_feet(c, 3)
    return jelly(c)


def weight(c, f, a, b, swings, settle):
    """What the trunk does with its mass, on top of the two movements; nothing of it is left on the first and last frame."""
    s, n = c.skeleton, c.frames
    hard = c.facts['passage']['acceleration_cm_s2'] / 100 / RUN_PUSH
    F = lambda *p: way_of.bends(f, (0, 0), *p, (n, 0))
    inside = held_ends(c, 8)
    slow = np.clip(1.4 - 0.8 * max(a.speed, b.speed), 0.35, 1)
    side = np.zeros(n + 1)
    for key, off, on, amp in swings:                                # off the foot that is about to lift, onto the ones that stand
        side -= s.legs[key]['side'] * np.sin(np.pi * np.clip((f - off + 9) / (on - off + 14), 0, 1)) ** 2 * (1 if key[0] == 'front' else 0.8)
    side = np.clip(way_of.smooth(side, 3), -1.2, 1.2) * inside * slow
    if not (a.stands or b.stands):
        side *= 0.3
    c.move[:, 0] += 0.045 * side
    c.add('pelvis', y=-1.3 * side)
    c.add('chest', y=0.6 * side)
    c.add('head', y=1.0 * way_of.smooth(side, 3) * inside)
    if a.stands:                                                    # back over the hind legs, then the mass is thrown forward
        first = min(off for _, off, _, _ in swings)
        load = F((0.9 * first, 1), (first + 0.45 * settle, 0.10), (first + 0.75 * settle, 0))
        drive = F((0.6 * first, 0), (first + 0.45 * settle, 1), (first + settle, 0.5), (0.5 * (first + settle + n), 0.1))
        c.move += hard * np.stack([0 * f, 0.075 * load - 0.020 * drive, -0.055 * load], -1)
        c.add('pelvis', x=hard * (-2.2 * load + 0.9 * drive))
        c.add('chest', x=hard * (1.0 * load + 0.5 * drive))
        c.add('neck', x=hard * (4.0 * load - 2.0 * drive))
        c.add('head', x=hard * (5.0 * load - 3.0 * drive))
    elif b.stands:                                                  # the front dips over the fore legs, comes back past the middle, rests
        brake = F((0.45 * settle, 1), (0.95 * settle, 0.90), (settle + 11, -0.40), (settle + 22, 0.10))
        after = np.interp(f - 3.5, f, brake)
        c.move += hard * np.stack([0 * f, -0.065 * brake, -0.035 * np.maximum(brake, 0)], -1)
        c.add('pelvis', x=hard * 2.6 * brake)
        c.add('chest', x=hard * 1.2 * brake)
        c.add('neck', x=hard * -3.0 * after * inside)
        c.add('head', x=hard * 5.0 * np.interp(f - 5, f, brake) * inside)
    else:
        lean = F((0.45 * settle, 1), (0.95 * settle, 0.5)) * (1 if b.speed > a.speed else -1)
        c.move += hard * np.stack([0 * f, -0.030 * lean, -0.020 * np.abs(lean)], -1)
        c.add('pelvis', x=hard * 1.4 * lean)
        c.add('head', x=hard * -2.2 * np.interp(f - 3, f, lean) * inside)


def start(s, kind):
    g = gaits(s)
    push, frames = {'walk': (WALK_PUSH, range(44, 92)), 'run': (RUN_PUSH, range(40, 84))}[kind]
    for quick, wake in ((0.0, 9), (0.1, 8), (0.2, 7), (0.3, 6), (0.45, 5)):
        try:
            return passage(s, f'{kind}_start', g['idle'], g[kind], push, frames, quick=quick, wake=wake)
        except ValueError as exc:
            last = exc
    raise last


def stop(s, kind, k):
    g = gaits(s)
    entry = way_of.entries(g[kind].clip.frames)[k]
    return passage(s, f'{kind}_stop{way_of.suffix(k)}', g[kind], g['idle'], {'walk': WALK_PUSH, 'run': RUN_PUSH}[kind], range(40, 92), entry)


def change(s, a, b, k):
    g = gaits(s)
    entry = way_of.entries(g[a].clip.frames)[k]
    return passage(s, f'{a}_to_{b}{way_of.suffix(k)}', g[a], g[b], RUN_PUSH, range(24, 74), entry)


PASSAGES = [(start, 'walk'), (start, 'run'), *((stop, kind, k) for kind in ('walk', 'run') for k in range(way_of.ENTRIES)),
            *((change, a, b, k) for a, b in (('walk', 'run'), ('run', 'walk')) for k in range(way_of.ENTRIES))]


# ---- jump --------------------------------------------------------------------------------------------------------

AIR = 0.12                                                           # metres the body is higher on its legs while the ground is gone


def dangle(c, share, wave=0.0):
    """The feet leave the ground and hang under the body: up with it, drawn in, the toes down."""
    for n, (key, leg) in enumerate(c.skeleton.legs.items()):
        beat = wave * (np.sin(TAU * c.t - 1.4 * n) + np.sin(1.4 * n))
        c.ball[key] += np.outer(share, [-0.05 * leg['side'], 0.10 if key[0] == 'front' else 0.06, 0.13]) + np.outer(beat, [0, 0.03, 0.02])
        c.pitch[key] += 20 * share + 5 * beat
        c.toe[key] += 6 * share
        c.planted[key] &= share <= 0


def jump_start(s):
    """It sinks deep into its legs with the dome pressed on them, and throws the mass up: just enough to leave the ground."""
    c = opened(s, 'jump_start', 20, ends=False)
    f = c.f
    load = flow(f, (0, 0), (11, 1), (16, 0), (20, 0))
    leave = flow(f, (0, 0), (11, 0), (16, 0.72), (20, 1))
    c.move += np.outer(load, [0, 0.03, -0.12]) + np.outer(leave, [0, -0.01, AIR])
    c.add('pelvis', x=1.0 * load - 2.0 * leave)
    c.add('neck', x=3.0 * load - 2.0 * leave)
    c.add('head', x=4.0 * load - 4.0 * leave)
    dangle(c, keys(f, (0, 0), (14, 0), (20, 1)))
    throb(c, 0.10 * load)
    c.mark('take_off', 15)
    c.joins['end'] = ('jump_loop', 0)
    keep_feet(c)
    chin_up(c)
    toward(c, 'jump_loop', 9)
    return jelly(c)


def toward(c, name, long):
    """The last `long` samples pass over to the loop that follows, its pose and its speed."""
    other = loop_of(c.skeleton, name)
    w = way_of.quintic((c.f - (c.frames - long)) / long)
    mine, theirs = curves(c), playing(other, c.f - c.frames)
    for key in {*mine, *theirs}:
        have = mine.get(key, 0 * theirs.get(key, 0))
        want = theirs.get(key, 0 * have)
        got = have + (want - have) * w.reshape(-1, *[1] * (np.ndim(want) - 1))
        if isinstance(key, tuple):
            c.rot[key[1]] = got
        else:
            setattr(c, key, got)
    for k in CURVES:
        for leg in c.skeleton.legs:
            v, o = getattr(c, k), getattr(other, k)[leg]
            loose = ~c.planted[leg] | (w >= 1)
            want = o[(c.f.astype(int) - c.frames) % other.frames]
            v[leg] = np.where(loose.reshape(-1, *[1] * (o.ndim - 1)), v[leg] + (want - v[leg]) * w.reshape(-1, *[1] * (o.ndim - 1)), v[leg])


def jump_loop(s):
    """In the air: the legs hang and tread slowly, the shovel is held up, the dome swings free."""
    c = Clip('jump_loop', 30, True, s)
    stance(c)
    w = TAU * c.t
    c.move += [0, -0.01, AIR]
    c.move[:, 2] += 0.008 * np.sin(w)
    dangle(c, np.ones(c.frames + 1), wave=1.0)
    c.add('pelvis', x=-2.0 + 0.8 * np.sin(w), y=0.9 * np.sin(w + 0.8))
    c.add('chest', y=-0.5 * np.sin(w + 0.4))
    c.add('neck', x=-2.0 + 0.8 * np.sin(w - 0.5))
    c.add('head', x=-4.0 + 1.4 * np.sin(w - 0.9), y=1.2 * np.sin(w))
    throb(c, 0.04 + 0.05 * np.sin(w), wave=6)
    pump(c, 0.06, 1)
    return jelly(c)


def jump_land(s):
    """Four feet meet the ground, the legs give under the mass, belly almost down, the dome drops after it; it pushes itself up."""
    c = opened(s, 'jump_land', 36)
    c.joins['start'] = ('jump_loop', 0)
    f = c.f
    air = keys(f, (0, 1), (4, 0), (36, 0))
    other = loop_of(s, 'jump_loop')
    home, there = {k: np.array(v) for k, v in curves(c).items()}, playing(other, f)
    for key in {*home, *there}:                                     # from the pose in the air to the idle that waits at the end
        have = home.get(key, 0 * there.get(key, 0))
        want = there.get(key, 0 * have)
        got = have + (want - have) * keys(f, (0, 1), (7, 0), (36, 0)).reshape(-1, *[1] * (np.ndim(want) - 1))
        if isinstance(key, tuple):
            c.rot[key[1]] = got
        else:
            setattr(c, key, got)
    for k in CURVES:
        for leg in s.legs:
            v = getattr(other, k)[leg][np.minimum(f.astype(int), other.frames)]
            getattr(c, k)[leg] += v * air.reshape(-1, *[1] * (v.ndim - 1))
            c.planted[leg] = f >= 4
    for key in s.legs:
        c.mark(f'footstep_{key[0]}_{key[1]}', 4)
    sunk = flow(f, (0, 0), (3, 0.05), (9, 1), (17, 0.35), (24, -0.08), (36, 0))
    c.move += np.outer(sunk, [0, -0.02, -0.115])
    c.add('pelvis', x=1.4 * sunk)
    c.add('neck', x=2.0 * sunk)
    c.add('head', x=5.0 * np.interp(f - 2, f, sunk))
    throb(c, 0.16 * bump(f, 5, 20), wave=3)
    for k in s.open:
        c.push[:, k] -= 0.12 * bump(f, 4, 13) - 0.10 * bump(f, 12, 26)
    c.mark('land', 4)
    return settled(c)


# ---- swim --------------------------------------------------------------------------------------------------------

def swim(s, name, frames, power, speed=0.0, rate=0.0, direction=None):
    """The dome floats it like a hull: the body rolls and pitches under it, the shovel is held out of the water, the legs row
    in two diagonal pairs, long back strokes and quick recoveries."""
    c = Clip(name, frames, True, s, speed=speed, gait='swim', turn_rate=rate, direction=direction, water_line=1.0)
    w, sign = TAU * c.t, np.sign(rate)
    stance(c)
    c.move += np.stack([0.02 * np.sin(w), 0.03 * power * np.sin(2 * w - 0.4), 0.035 * np.sin(w - 0.5) + 0.05], -1)
    c.add('pelvis', x=-3.0 + 1.0 * np.sin(w + 0.6), y=1.8 * np.sin(w) + 1.0 * sign, z=1.2 * np.sin(w - 0.3) + 0.8 * sign)
    c.add('spine_01', z=0.8 * sign)
    c.add('chest', y=-0.6 * np.sin(w - 0.4), z=0.8 * sign - 0.8 * np.sin(w - 0.5))
    c.add('neck', x=-4.0 + 1.0 * np.sin(w - 0.6), z=1.0 * np.sin(w - 0.9) + 1.4 * sign)
    c.add('head', x=-5.0 + 1.4 * np.sin(w - 1.1), y=-1.0 * np.sin(w - 0.7), z=1.4 * np.sin(w - 1.3) + 3.2 * sign)
    c.slide += 0.01
    for key, leg in s.legs.items():
        inner = 1.0 if not rate else (0.6 if sign * leg['side'] > 0 else 1.0)
        ph = w - TAU * {'front': 0.0, 'rear': 0.5}[key[0]] - (0 if leg['side'] > 0 else np.pi)
        ph = ph + 0.35 * np.sin(ph)                                 # slow back, quick forward
        back, up = -np.cos(ph), np.maximum(0, -np.sin(ph)) ** 1.6          # back +1: behind; up: the way forward, the foot folded under
        reach = (0.17 if key[0] == 'front' else 0.14) * (0.45 + 0.55 * power) * inner
        c.ball[key] += np.stack([0 * w - 0.04 * leg['side'], centre(s, key)[1] + reach * back, 0.10 + 0.13 * up * (0.5 + 0.5 * power) * inner], -1)
        c.pitch[key] += 13 + 15 * back * power * inner + 10 * up
        c.toe[key] += 12 * up - 6
        c.planted[key][:] = False
    breathe(c, 1, 0.09)
    pump(c, 0.06, 1)
    keep_feet(c)
    return jelly(c)


# ---- sleep -------------------------------------------------------------------------------------------------------

_pose = {}
TUCK = {'front': (-0.10, 0.10), 'rear': (-0.06, -0.05)}              # where the feet lie: drawn in to the side, along y


def tucked(s):
    """Belly and plates on the ground, the feet drawn in beside it, the shovel laid down."""
    if id(s) not in _pose:
        c = Clip('_sleep', 4, False, s)
        stance(c)
        for key, leg in s.legs.items():
            c.ball[key] += [TUCK[key[0]][0] * leg['side'], TUCK[key[0]][1], 0]
        c.add('neck', x=5.0)
        c.add('head', x=2.5)
        c.slide += 0.03
        throb(c, 0.02)
        for k in s.open:
            c.push[:, k] -= 0.05
        lie(c, np.ones(5))
        chin_down(c)
        _pose[id(s)] = {k: np.array(v[2]) for k, v in curves(c).items()}
    return _pose[id(s)]


def lie(c, down, sink=0.004, rounds=4):
    """Lower the body by the envelope down until it lies on the ground where down is 1."""
    body = c.skeleton.rim('pelvis', 'spine', 'chest', 'belly')
    probe = [int(k) for k in np.unique(np.flatnonzero(down > 0.999)[[0, -1]])]
    for _ in range(rounds):
        c.move[:, 2] -= (lowest(c, body, probe).min() + sink) * down


def chin_down(c, sink=0.004, rounds=6):
    """Lay the shovel on the ground."""
    for _ in range(rounds):
        c.add('head', x=np.degrees((lowest(c, c.skeleton.rim('head')) + sink) / 0.95))


def sleep_enter(s):
    """It draws its feet in one after the other, the hind end goes down, then the front; it rocks itself into place and lets the
    head sink in two nods."""
    c = Clip('sleep_enter', 132, False, s)
    f = c.f
    c.joins = {'start': ('idle', 0), 'end': ('sleep_loop', 0)}
    low = flow(f, (0, 0), (20, 0.05), (52, 0.45), (66, 0.55), (92, 1), (132, 1))
    head = flow(f, (0, 0), (50, 0.10), (84, 0.6), (92, 0.42), (108, 1.0), (114, 0.93), (122, 1), (132, 1))
    lay(c, playing(loop_of(s, 'idle'), 14 * (1 - np.exp(-f / 14))), 1 - low)
    rest = playing(loop_of(s, 'sleep_loop'), f - c.frames)
    lay(c, rest, low)
    for bone in ('neck', 'head'):
        a, b = (loop_of(s, k).rot[bone][0] for k in ('idle', 'sleep_loop'))
        c.add(bone, *np.outer(head - low, b - a).T)
    for n, key in enumerate((('rear', 'l'), ('front', 'r'), ('rear', 'r'), ('front', 'l'))):
        leg = s.legs[key]
        step(c, key, 6 + 11 * n, 18 + 11 * n, [TUCK[key[0]][0] * leg['side'], TUCK[key[0]][1], 0], lift=0.09, roll=5)
    hind = bump(f, 28, 88)
    c.add('pelvis', x=-3.0 * hind, y=1.4 * np.sin(TAU * (f - 88) / 26) * bump(f, 86, 120))
    c.add('chest', x=1.0 * hind)
    throb(c, 0.10 * bump(f, 60, 100), wave=10)
    keep_feet(c)
    clear_ground(c)
    chin_up(c)
    return jelly(c)


def sleep_loop(s):
    """Very slow breaths lift the dome and let it sink; a wave goes through the pits; something moves in the open ones."""
    c = Clip('sleep_loop', 180, True, s)
    lay(c, tucked(s))
    for key, leg in s.legs.items():
        c.ball[key] += [TUCK[key[0]][0] * leg['side'], TUCK[key[0]][1], 0]
    w = TAU * c.t
    breath = (1 - np.cos(2 * w)) / 2
    throb(c, 0.10 * breath + 0.03 * np.maximum(0, np.sin(6 * w)) ** 6, wave=16)
    pump(c, 0.07, 2)
    c.add('dome_01', x=-0.7 * breath, y=0.5 * np.sin(w))
    c.add('dome_02', x=-0.9 * breath, y=0.6 * np.sin(w - 0.6))
    c.move[:, 2] += 0.012 * breath
    c.add('neck', x=-0.8 * breath)
    c.add('head', x=0.4 * breath, y=0.5 * np.sin(w), z=0.5 * np.sin(w + 0.7))
    dream = np.sin(TAU * 6 * c.f / FPS) * bump(c.f, 104, 124) ** 2
    c.toe[('front', 'r')] += 3 * np.abs(dream)
    return jelly(c)


def sleep_exit(s):
    """The head comes up first, the fore legs push, then the hind end; the feet go home one by one and it shakes the dome."""
    c = Clip('sleep_exit', 126, False, s)
    f = c.f
    c.joins = {'start': ('sleep_loop', 0), 'end': ('idle', 0)}
    low = flow(f, (0, 1), (14, 1), (34, 0.72), (44, 0.62), (68, 0), (126, 0))
    head = flow(f, (0, 1), (4, 1), (26, -0.15), (52, 0.12), (74, 0), (126, 0))
    lay(c, playing(loop_of(s, 'sleep_loop'), 14 * (1 - np.exp(-f / 14))), low)
    lay(c, playing(loop_of(s, 'idle'), f - c.frames), 1 - low)
    for bone in ('neck', 'head'):
        a, b = (loop_of(s, k).rot[bone][0] for k in ('idle', 'sleep_loop'))
        c.add(bone, *np.outer(head - low, b - a).T)
    for key, leg in s.legs.items():
        c.ball[key] += [TUCK[key[0]][0] * leg['side'], TUCK[key[0]][1], 0]
    for n, key in enumerate((('front', 'l'), ('front', 'r'), ('rear', 'l'), ('rear', 'r'))):
        step(c, key, 58 + 9 * n, 70 + 9 * n, [0, 0, 0], lift=0.10, roll=6)
    fore = bump(f, 14, 66)
    c.add('pelvis', x=-3.2 * fore)
    c.add('chest', x=-0.8 * fore)
    shake = np.sin(TAU * (f - 90) / 9) * bump(f, 88, 120)
    c.add('spine_01', y=1.6 * shake)
    c.add('dome_01', y=1.7 * shake)
    c.add('head', y=-2.6 * shake)
    throb(c, 0.09 * bump(f, 20, 70), wave=8)
    keep_feet(c)
    clear_ground(c)
    chin_up(c)
    keep_feet(c, 3)
    return jelly(c)


# ---- attacks -----------------------------------------------------------------------------------------------------

def attack_shovel(s):
    """The shovel goes under the target, digs in with the weight of the chest behind it, and the whole front heaves it up."""
    c = opened(s, 'attack_shovel', 78)
    f = c.f
    load = flow(f, (0, 0), (16, 1), (25, 0.2), (32, 0), (78, 0))
    dig = flow(f, (0, 0), (14, 0.15), (26, 1), (31, 0.7), (37, 0), (78, 0))
    heave = flow(f, (0, 0), (27, 0), (37, 1), (44, 0.92), (60, -0.12), (68, 0.03), (78, 0))
    c.move += np.outer(load, [0, 0.12, -0.03]) + np.outer(dig, [0, -0.10, -0.075]) + np.outer(heave, [0, -0.07, 0.05])
    c.add('pelvis', x=-0.8 * load + 3.0 * dig - 4.6 * heave)
    c.add('spine_01', x=0.8 * dig - 1.2 * heave)
    c.add('chest', x=1.5 * dig - 2.4 * heave, y=0.6 * heave)
    c.add('neck', x=1.0 * load + 4.0 * dig - 7.0 * heave)
    c.add('head', x=2.0 * load + 6.0 * dig - 11.0 * np.interp(f - 1, f, heave), y=2.0 * heave, z=1.6 * heave)
    c.slide += 0.07 * dig + 0.05 * heave
    throb(c, 0.10 * bump(f, 6, 26) + 0.14 * bump(f, 30, 50), wave=4)
    c.mark('contact', 32)
    return settled(c)


def attack_slam(s):
    """It climbs with the front of the body onto its hind legs, hangs there for a moment with the fore feet off the ground, and
    lets everything fall: feet, chest and shovel together; the dome comes down after it and the ground sends it back."""
    c = opened(s, 'attack_slam', 96)
    f = c.f
    load = flow(f, (0, 0), (13, 1), (23, 0), (96, 0))
    up = flow(f, (0, 0), (12, 0), (31, 0.93), (38, 1), (46, 0), (96, 0))
    squash = flow(f, (0, 0), (43, 0), (49, 1), (57, 0.35), (64, 0.55), (78, 0), (96, 0))
    c.move += np.outer(load, [0, 0.06, -0.06]) + np.outer(up, [0, 0.16, 0.03]) + np.outer(squash, [0, -0.04, -0.105])
    c.add('pelvis', x=1.0 * load - 9.5 * up + 1.8 * squash)
    c.add('spine_01', x=-2.0 * up + 0.4 * squash)
    c.add('chest', x=1.0 * load - 3.0 * up + 0.8 * squash)
    c.add('neck', x=3.0 * load - 5.0 * up + 2.0 * squash)
    c.add('head', x=4.0 * load - 6.0 * up + 7.0 * np.interp(f - 1, f, squash))
    c.slide += 0.07 * up + 0.06 * squash
    for key in (('front', 'l'), ('front', 'r')):                    # carried up with the chest, the claws ready
        side = s.legs[key]['side']
        off = 17 if side > 0 else 19
        lift = flow(f, (0, 0), (off, 0), (32, 0.93), (38, 1), (45, 0), (96, 0))
        c.ball[key] += np.outer(lift, [0.03 * side, -0.12, 0.42]) + np.outer(np.sin(TAU * (f - off) / 17 + side) * bump(f, off, 45), [0, 0.03, 0.03])
        c.pitch[key] += 26 * lift - 20 * bump(f, 38, 45)
        c.toe[key] += -14 * bump(f, 34, 46)
        c.planted[key] &= lift <= 0
        c.mark(f'footstep_front_{key[1]}', 45)
    for k in range(len(s.pits)):
        c.push[:, k] += (0.17 if k in s.sealed else 0.22) * bump(f - 3 * s.back[k], 46, 62) - 0.06 * bump(f, 30, 47)
    c.mark('contact', 45)
    return settled(c)


def attack_swipe(s):
    """The weight goes over to the left fore leg, the right one is drawn back and out and rakes across the front with spread
    toes, the body turning behind it; the foot lands inside and steps home."""
    c = opened(s, 'attack_swipe', 72)
    f, key = c.f, ('front', 'r')
    load = flow(f, (0, 0), (18, 1), (27, 0.1), (34, 0), (72, 0))
    hit = flow(f, (0, 0), (18, 0), (31, 1), (42, 0.75), (60, 0), (72, 0))
    c.move += np.outer(load, [0.10, 0.05, -0.02]) + np.outer(hit, [0.09, -0.07, -0.02])
    c.add('pelvis', x=-1.0 * load, y=1.8 * load + 0.6 * hit, z=-1.8 * load + 2.2 * hit)
    c.add('spine_01', y=0.6 * load, z=-1.0 * load + 1.2 * hit)
    c.add('chest', x=-1.2 * load + 0.8 * hit, y=1.4 * load - 0.8 * hit, z=-1.2 * load + 1.8 * hit)
    c.add('neck', x=-1.5 * load + 2.0 * hit, z=-1.4 * load + 1.6 * hit)
    c.add('head', x=-2.0 * load + 4.0 * hit, y=-1.6 * hit, z=-3.0 * load + 3.6 * hit)
    out = flow(f, (0, 0), (7, 0), (19, 1), (32, 0), (72, 0))
    across = flow(f, (0, 0), (19, 0), (33, 1), (40, 1), (72, 1))
    height = flow(f, (0, 0), (7, 0), (18, 1), (27, 0.75), (33, 0.55), (41, 0), (72, 0))
    c.ball[key] += np.outer(out, [-0.20, 0.10, 0]) + np.outer(across, [0.30, -0.26, 0]) + np.outer(height, [0, 0, 0.32])
    c.pitch[key] += 22 * out - 24 * bump(f, 22, 40)
    c.yaw[key] += -10 * out + 22 * bump(f, 24, 48)
    c.toe[key] += -16 * bump(f, 10, 30) + 14 * bump(f, 28, 41)
    c.planted[key] &= (f <= 7) | (f >= 41)
    c.mark('footstep_front_r', 41)
    step(c, key, 49, 61, [0, 0, 0], lift=0.09, roll=6)
    throb(c, 0.10 * bump(f, 8, 24) + 0.10 * bump(f, 30, 46), wave=4)
    c.mark('contact', 30)
    return settled(c)


def march(c, key, steps, lift=0.15, roll=10.0):
    """Steps on the ground of the game: [(lifts, lands, metres forward of the last place)]; after it the travel is added."""
    for a, b, far in steps:
        u = np.clip((c.f - a) / (b - a), 0, 1)
        c.ball[key][:, 1] -= far * way_of.fade(u)
        c.ball[key][:, 2] += np.where((u > 0) & (u < 1), lift * np.sin(np.pi * u ** 0.85) ** 1.5, 0)
        c.pitch[key] += heel(c.f, a, b, 0.35 * (b - a), HEEL[key[0]] * roll)
        c.planted[key] &= (c.f <= a) | (c.f >= b)
        c.mark(f'footstep_{key[0]}_{key[1]}', b)


def attack_charge(s):
    """It sinks back on its hind legs, then the whole mass comes: five beats of heavy steps with the shovel low, the ram, and
    the brake with the dome running on over the shoulders."""
    c = opened(s, 'attack_charge', 111)
    f = c.f
    load = flow(f, (0, 0), (19, 1), (31, 0), (111, 0))
    ram = flow(f, (0, 0), (18, 0), (36, 0.7), (55, 1), (63, 0.2), (72, -0.35), (86, 0), (111, 0))
    speed = flow(f, (0, 0), (17, 0), (40, 1), (55, 1.12), (60, 0.55), (74, 0), (111, 0))       # shares of 1.40 m/s
    c.travel = 140.0 * np.r_[0, np.cumsum((speed[1:] + speed[:-1]) / 2)] / FPS
    total = c.travel[-1] / 100
    beats = {('rear', 'l'): ((21, 31), (43, 53), (62, 73)), ('front', 'l'): ((25, 36), (47, 57), (66, 77)),
             ('rear', 'r'): ((30, 41), (52, 62), (72, 84)), ('front', 'r'): ((18, 27), (36, 46), (56, 67))}
    at = lambda k: np.interp(k, f, c.travel) / 100
    for key, pairs in beats.items():
        stand, steps = 0.0, []
        for k, (a, b) in enumerate(pairs):
            until = pairs[k + 1][0] if k + 1 < len(pairs) else None
            spot = total if until is None else at(0.5 * (b + until)) - centre(s, key)[1]        # under the hip in the middle of the contact
            steps.append((a, b, spot - stand))
            stand = spot
        march(c, key, steps)
        c.ball[key][:, 1] += c.travel / 100
    c.move += np.outer(load, [0, 0.13, -0.06]) + np.outer(ram, [0, -0.07, -0.03])
    rock = np.sin(TAU * (f - 21) / 22) * bump(f, 18, 74) ** 0.6
    c.move[:, 0] += 0.03 * rock
    c.move[:, 2] += 0.018 * np.sin(TAU * (f - 26) / 11) * bump(f, 22, 66)
    c.add('pelvis', x=-2.0 * load + 1.6 * ram, y=1.6 * rock, z=1.6 * rock)
    c.add('chest', x=0.8 * load + 0.5 * ram, y=-0.8 * rock, z=-1.4 * rock)
    jab = flow(f, (0, 0), (48, 0), (54, 0.4), (60, 1), (70, 0), (111, 0))
    c.add('neck', x=2.0 * load + 2.0 * ram - 5.0 * jab)
    c.add('head', x=3.0 * load + 4.0 * ram - 10.0 * jab)
    c.slide += 0.05 * bump(f, 24, 72)
    throb(c, 0.10 * bump(f, 6, 30) + 0.12 * bump(f, 54, 80), wave=4)
    for k in s.open:
        c.push[:, k] += 0.16 * bump(f, 56, 80)
    c.mark('contact', 56)
    return settled(c)


SPAWN_ORDER = ('pit_front', 'pit_left_top', 'pit_right_top', 'pit_left', 'pit_right')
SPAWN = 84                                                           # frames of the small serpent's spawn_emerge
SPAWN_FIRST, SPAWN_NEXT = 40, 21                                     # frame of the first birth, frames between two of them


def birth(k):
    """Share of its radius the floor of a pit is out, k frames after the game started spawn_emerge there: it bears down from
    0.10 of that clip, gives three pushes with the three pulls of the worm (0.30, 0.50, 0.68), follows it out, and falls back
    when it lets go."""
    n = SPAWN
    return flow(k, (0, 0), (0.07 * n, 0.01), (0.16 * n, 0.11), (0.21 * n, 0.09), (0.30 * n, 0.21), (0.37 * n, 0.14), (0.50 * n, 0.27), (0.57 * n, 0.19),
                (0.68 * n, 0.32), (0.80 * n, 0.24), (0.96 * n, 0.33), (n, 0.32), (n + 5, -0.12), (n + 12, 0.07), (n + 20, -0.03), (n + 30, 0))


def attack_spawn(s):
    """The main one. It sets its feet wide, the dome heaves, the sealed pits throb, and the five open pits push out one after the
    other; every push of a pit pulls the dome toward it and bears the whole body down, every release throws it back."""
    c = opened(s, 'attack_spawn', 246)
    f, n = c.f, c.frames
    starts = {name: SPAWN_FIRST + SPAWN_NEXT * k for k, name in enumerate(SPAWN_ORDER)}
    last = max(starts.values()) + SPAWN
    for k, key in enumerate((('front', 'l'), ('rear', 'r'), ('front', 'r'), ('rear', 'l'))):    # wide feet, and home when it is over
        side = s.legs[key]['side']
        step(c, key, 5 + 7 * k, 17 + 7 * k, [0.09 * side, -0.05 if key[0] == 'front' else 0.04, 0], lift=0.10, roll=5)
        step(c, key, last - 3 + 8 * k, last + 9 + 8 * k, [0, 0, 0], lift=0.09, roll=5)
    brace = flow(f, (0, 0), (10, 0), (38, 1), (last - 8, 0.95), (last + 26, 0), (n, 0))
    bear, tremble, lean, jerk = np.zeros(n + 1), np.zeros(n + 1), np.zeros((n + 1, 2)), np.zeros((n + 1, 2))
    for name, a in starts.items():
        k = f - a
        i = s.pits.index(s.index[name])
        c.push[:, i] += birth(k)
        pulls = sum(h * bump(k, m * SPAWN - 7, m * SPAWN + 8) for m, h in ((0.17, 0.5), (0.30, 0.8), (0.50, 0.9), (0.68, 1.0), (0.93, 1.0)))
        bear += pulls
        tremble += bump(k, 0.10 * SPAWN, SPAWN)
        lean += np.outer(pulls, s.normal[i, :2])
        jerk += np.outer(bump(k, SPAWN - 1, SPAWN + 12), s.normal[i, :2])
        close = np.exp(-(np.linalg.norm(s.head[s.pits] - s.head[s.pits[i]], axis=1) / 0.75) ** 2)
        for j in s.sealed:                                          # the skins around it are pressed out with it
            c.push[:, j] += 0.15 * close[j] * pulls
        c.mark(f'spawn_{name[4:]}', a)
    bear = 1.3 * np.tanh(way_of.smooth(bear, 1) / 1.3)
    lean, jerk = 1.2 * np.tanh(lean / 1.2), np.tanh(jerk)
    quake = np.sin(TAU * 6.1 * f / FPS) * np.clip(tremble, 0, 1)
    before = flow(f, (0, 0), (18, 0.4), (30, 1), (41, 0.2), (56, 0), (n, 0))                   # the first heave, before anything opens
    c.move += np.outer(brace, [0, 0.01, -0.030]) + np.outer(bear, [0, 0.016, -0.045]) + np.outer(before, [0, 0.05, 0.045])
    c.move[:, :2] += 0.028 * lean - 0.040 * jerk
    c.add('pelvis', x=0.8 * brace + 1.1 * bear - 2.6 * before + 0.15 * quake, y=1.7 * lean[:, 0] - 2.0 * jerk[:, 0])
    c.add('chest', x=0.6 * bear)
    c.add('dome_01', x=1.6 * before + 1.1 * lean[:, 1] - 1.4 * jerk[:, 1], y=1.6 * lean[:, 0] - 2.0 * jerk[:, 0] + 0.35 * quake)
    c.add('dome_02', x=2.0 * before + 1.4 * lean[:, 1] - 1.6 * jerk[:, 1], y=1.9 * lean[:, 0] - 2.2 * jerk[:, 0] + 0.5 * np.sin(TAU * 6.1 * f / FPS - 1.0) * np.clip(tremble, 0, 1))
    toss = np.sin(TAU * (f - 34) / 37) * brace
    c.add('neck', x=-4.5 * brace + 4.0 * bear - 3.0 * before, z=1.4 * toss)
    c.add('head', x=-5.0 * brace + 8.0 * np.interp(f - 2, f, bear) - 5.5 * before + 0.5 * quake, y=-1.4 * toss, z=2.6 * toss)
    c.slide += 0.08 * brace
    wild = np.clip(flow(f, (0, 0), (14, 0), (36, 1), (last - 4, 0.8), (last + 20, 0), (n, 0)), 0, 1)
    for k in s.sealed:                                              # each one throbs in its own beat
        c.push[:, k] += wild * (0.025 + 0.055 * np.maximum(0, np.sin(TAU * (f * 1.5 / FPS - 0.5 * s.back[k] + 0.13 * (k % 5)))) ** 2)
    c.mark('contact', starts[SPAWN_ORDER[0]] + SPAWN)               # the first worm lets go
    c.facts['spawn'] = {'clip': 'spawn_emerge', 'frames': SPAWN, 'sockets': [f'socket_{p[4:]}' for p in SPAWN_ORDER]}
    return settled(c)


# ---- reactions ---------------------------------------------------------------------------------------------------

def flinch_front(s):
    """Struck on the shovel: the head is thrown back into the plates, the mass behind it hardly gives, the dome shivers."""
    c = opened(s, 'flinch_front', 18)
    f = c.f
    hit = flow(f, (0, 0), (4, 1), (9, 0.25), (13, -0.10), (18, 0))
    whip = flow(f, (0, 0), (1, 0), (5, 1), (10, -0.15), (18, 0))
    c.move += np.outer(hit, [0, 0.055, -0.018])
    c.add('pelvis', x=-1.4 * hit)
    c.add('chest', x=-1.4 * hit)
    c.add('neck', x=-4.0 * whip)
    c.add('head', x=-6.5 * whip, y=2.0 * whip)
    throb(c, 0.12 * bump(f, 2, 13), wave=3)
    return settled(c)


def hit_reaction(s, side):
    """Struck hard on that side: the body is pushed over the legs of the other side, they catch it with a wide step, the head
    swings back toward the blow and the dome goes on over."""
    d = -1 if side == 'left' else 1                                 # the way it goes: struck on its left it goes to its right (-X)
    c = opened(s, f'hit_reaction_{side}', 36)
    f = c.f
    hit = flow(f, (0, 0), (6, 1), (15, 0.75), (25, 0), (36, 0))
    back = flow(f, (0, 0), (2, 0), (8, 1), (17, -0.35), (26, 0.08), (36, 0))
    c.move += np.outer(hit, [0.13 * d, 0.015, -0.040])
    c.add('pelvis', x=0.8 * hit, y=3.0 * d * hit, z=-1.6 * d * hit)
    c.add('spine_01', y=0.8 * d * hit)
    c.add('chest', y=-1.0 * d * back, z=-1.4 * d * back)
    c.add('neck', x=-3.0 * back, z=-1.8 * d * back)
    c.add('head', x=-4.0 * back, y=-3.0 * d * back, z=-3.6 * d * back)
    foot = 'l' if d > 0 else 'r'
    for where, a in (('front', 3), ('rear', 5)):
        step(c, (where, foot), a, a + 8, [0.12 * d, 0.02, 0], lift=0.10, roll=4)
        step(c, (where, foot), a + 17, a + 27, [0, 0, 0], lift=0.08, roll=4)
    throb(c, 0.15 * bump(f, 3, 18), wave=4)
    for k in s.open:
        c.push[:, k] += 0.14 * bump(f, 4, 18)
    return settled(c)


# ---- falls -------------------------------------------------------------------------------------------------------

BODY = {'spine_01': ((-4, 5), 3, 3), 'chest': ((-4, 6), 3, 3), 'neck': ((-9, 12), 4, 4), 'head': ((-14, 18), 5, 6)}   # pitch, lean, turn
ROOT = {'upperarm': ((-38, 38), 46, 26), 'thigh': ((-34, 34), 44, 24)}                        # about the rest axes
HINGE = {'forearm': (-22, 62, 6), 'shin': (-20, 62, 6)}              # about the hinge (positive folds it), and the play beside it
FOOT = ((-34, 34), 28, 14)
SPLAY = {'upperarm': (-10, -36, 0), 'thigh': (14, -36, 0),            # where a dead left leg goes: out from under the mass
         'hand': (18, 4, 0), 'foot': (14, 4, 0),                      # on the outer edge of its sole, the toes hanging
         'neck': (5, 0, 0), 'head': (11, 0, 0)}                      # and the shovel: down
OPENS = -8.0                                                         # its hinge lets go
WIDE = {'pelvis': 0.62, 'spine_01': 0.85, 'chest': 0.62, 'neck': 0.45, 'head': 0.50}          # metres no leg comes nearer to the bone than


class DomeBody(limp_body.Body):
    """The simulated bones: the stiff trunk, the neck, the head and three bones of every leg. Dome, belly and pits go with the
    trunk here; they swing in jelly()."""

    def __init__(self, s, trunk):
        super().__init__(s, trunk)
        for name, wide in WIDE.items():
            self.radius[self.at[s.index[name]]] = wide

    def joint_rules(self):
        s, low, high, slack, self.axes = self.s, [], [], [], []
        hinge = {leg['ids'][1]: leg for leg in s.legs.values()}
        for i in self.joints:
            b, part = self.bones[i], limp_body.stem(self.names[i])
            axes, rest = np.eye(3), np.zeros(3)
            if b in hinge:
                leg = hinge[b]
                along = unit(leg['v'][1])
                axes = np.stack([leg['n'], np.cross(along, leg['n']), along], 1)
                a, z, side = HINGE[part]
                (a, z), side, about, rest = (a, z), side, side, axes[:, 0] * OPENS
            else:
                (a, z), side, about = BODY.get(part) or ROOT.get(part) or FOOT
                if part in SPLAY:
                    rest = np.array(SPLAY[part]) * ([1, -1, -1] if self.names[i].endswith('_r') else [1, 1, 1])
            low.append([a, -side, -about])
            high.append([z, side, about])
            slack.append(rest)
            self.axes.append(axes)
        self.axes = np.array(self.axes)
        return np.radians(low), np.radians(high), exp_map(np.radians(np.array(slack)))


def limp(s):
    """(the skeleton as limp_body reads it, three bones to a leg and no chains; its DomeBody, weighed once in every process)."""
    if not hasattr(s, '_limp'):
        view = copy.copy(s)
        view.chains = []
        view.legs = {k: {**leg, 'solved': leg['ids'][:1], 'foot': leg['ids'][1], 'toe': leg['ids'][2]} for k, leg in s.legs.items()}
        s._limp = view, DomeBody(view, SPINE)
    return s._limp


DEAD_ROOT = (46, 38, 26)                                             # a dead shoulder or hip gives further than a living one: pitch, lean, turn
DEAD_HINGE = (-42, 48, 6)                                            # and a dead elbow opens until the leg is straight; the play beside it
DEAD_FOOT = ((-46, 50), 22, 24)
EMPTY, PRESSED = 0.34, 0.06                                          # share of its radius a dead skin sinks, metres a dead belly gives
DEAD_WIDE = {'pelvis': 0.82, 'spine_01': 1.02, 'chest': 0.80}        # as WIDE: rolled over, a leg meets the flank and not only the belly
SPOT = 0.55                                                          # metres the ground's push can shift under the flat spot of the dome, which sags 10 cm there
TOPPLE = {'death': (0.35, 0.95), 'death_right': (0.30, 0.9), 'death_back': (0.30, 1.75)}        # m/s and rad/s that the giving legs add to the fall


class DeadBody(DomeBody):
    """The body of the deaths: it lies on the rims of its empty pits and on a belly that gives, touches the ground with many
    more points (a dome that rolls must not rest on the corners of a coarse hull) and every fall says how its limp legs lie."""

    def __init__(self, s, trunk):
        self.lies, self.nose, self.room = {}, (5, 11), DEAD_ROOT
        super().__init__(s, trunk)
        for name, wide in DEAD_WIDE.items():
            self.radius[self.at[s.index[name]]] = wide
        W, own = s.mesh['W'], self.carrier[s.mesh['owner']]
        V = s.mesh['V'] + W[:, [s.index['belly']]].toarray() * [0, 0, PRESSED]
        for k in s.sealed:
            V = V - EMPTY * s.radius[k] * W[:, [s.pits[k]]].toarray() * s.normal[k]
        way = np.random.default_rng(1).normal(size=(700, 3))
        for name in ('pelvis', 'spine_01', 'chest', 'neck', 'head'):
            i = self.at[s.index[name]]
            P = V[own == i]
            self.points[i] = np.unique(P[np.argmax(P @ way.T, 0)], axis=0) - self.com[i]

    def lay(self, lies, flat, grip, nose=(5, 11), room=DEAD_ROOT):
        """lies: leg -> (direction of its upper bone, x outward; degrees its hinge folds, or the direction of its lower bone; turn
        of the foot from the rest pose: pitch, outward lean, outward turn), all in the axes of the trunk. flat: metres the ground's
        push can shift under the sagging dome. grip: friction of the legs beside the body's. nose: degrees the limp neck and head
        hang (a head that hangs under a body on its belly props the chest up). room: the limits of its shoulders and hips."""
        self.lies, self.nose, self.room = lies, nose, room
        self.low, self.high, self.slack = self.joint_rules()
        self.flat[:] = [flat if n == 'spine_01' else 0.0 for n in self.names]
        self.grip[:] = [1.0 if n in SPINE else grip for n in self.names]
        return self

    def joint_rules(self):
        low, high, slack = super().joint_rules()
        for name, hang in zip(('neck', 'head'), self.nose):
            slack[int(np.flatnonzero(self.joints == self.at[self.s.index[name]])[0])] = turn(np.array([float(hang)]), 0, 0)[0]
        for key, (way, fold, foot) in self.lies.items():
            leg, m = self.s.legs[key], np.array([self.s.legs[key]['side'], 1, 1])
            at = [int(np.flatnonzero(self.joints == self.at[b])[0]) for b in leg['ids']]
            far, lean, about = self.room
            limits = ((-far, far), lean, about), ((DEAD_HINGE[0], DEAD_HINGE[1]), DEAD_HINGE[2], DEAD_HINGE[2]), DEAD_FOOT
            for j, (a, side, spin) in zip(at, limits):
                low[j], high[j] = np.radians([a[0], -side, -spin]), np.radians([a[1], side, spin])
            upper, lower = unit(leg['v'])
            way = unit(np.array(way, float) * m)
            if np.ndim(fold):
                fold = unit(np.array(fold, float) * m)
                slack[at[0]] = plane(way, fold) @ plane(upper, lower).T
                fold = np.degrees(np.arccos(way @ fold) - leg['bend'])
            else:
                slack[at[0]] = q.swing_between(upper[None], way[None])[0]
            slack[at[1]] = exp_map(np.radians(fold) * leg['n'])
            slack[at[2]] = (slack[at[0]] @ slack[at[1]]).T @ turn(*(np.array([v], float) for v in np.array(foot) * [1, m[0], m[0]]))[0]
        return low, high, slack


def plane(a, b):
    """Axes of a limb bent in the plane of the directions a and b."""
    n = unit(np.cross(a, b))
    return np.stack([a, n, np.cross(a, n)], 1)


def dead(s):
    if not hasattr(s, '_dead'):
        s._dead = DeadBody(limp(s)[0], SPINE)
    return s._dead


def let_go(c, at, muscle, until=None, travels=False, body=None, **how):
    """From sample at the body is dead weight (limp_body.fall): it takes the state and the speed the clip has there. muscle:
    (bone name, samples since at) -> Hz of the pull toward the authored pose; body: a DeadBody in place of the living one."""
    s, f = c.skeleton, c.f
    end = c.frames if until is None else until
    _, G, H, _ = evaluate(c)
    view, alive = limp(s)
    body = body or alive
    since = f - at
    tone = np.stack([np.broadcast_to(np.asarray(muscle(n, since), float), since.shape) for n in body.names], 1)
    turns, pelvis, body, facts = limp_body.fall(view, SPINE, G, H, at, tone, until=end, make=lambda *_: body, **how)
    c.facts['physics'] = facts
    c.physics = (at, end, {b: turns[:, i] for i, b in enumerate(body.bones)})
    c.move[at:end + 1] = (pelvis - s.head[s.index['pelvis']])[at:end + 1]
    if travels:                                                     # the slide of the body becomes the way of the actor
        way = np.interp(f, f[at:end + 1], c.move[at:end + 1, 1] - c.move[at, 1])
        bell = near(c, 1.5) * (f[None] >= at)
        way = bell @ way / np.maximum(bell.sum(1), 1e-9)
        way = np.where(f <= at, 0.0, way - way[at] * np.clip(1 - (f - at) / 6, 0, 1))
        way[end:] = way[end]
        c.travel = -100.0 * way
        c.move[at:end + 1, 1] -= way[at:end + 1]
    for key in s.legs:
        c.planted[key][at:end + 1] = False
    span = np.arange(at, end + 1)
    if body is not alive:
        eased(c, at)
    trunk = lowest(c, s.rim('pelvis', 'spine', 'chest', 'belly'), span)
    facts['impact'] = at + int(np.argmax(trunk < max(0.012, trunk.min() + 0.006)))              # belly or plates meet the ground
    rise(c, span, everything=True, limbs=body is alive)


def eased(c, at, wide=1.6, reach=5):
    """The push that throws the body over is given in one sample, and every foot would change its speed there: the samples round
    the hand-over are averaged with their neighbours (a bell of `wide` samples), so the clip runs into the fall."""
    _, G, H, _ = evaluate(c)
    first, end = at - reach, c.physics[1]
    ask = np.arange(first, at + reach + 1)
    beside = np.arange(-2 * reach, 2 * reach + 1)
    bell = np.exp(-0.5 * (beside / wide) ** 2)
    bell /= bell.sum()
    much = np.clip((reach + 1 - np.abs(ask - at)) / 3, 0, 1)
    near_ = np.clip(ask[:, None] + beside, 0, c.frames)
    turns = {b: G[:, b].copy() for b in c.physics[2]}
    for b, R in turns.items():
        off = log_map(np.swapaxes(G[ask, b], -1, -2)[:, None] @ G[near_, b])
        R[ask] = G[ask, b] @ exp_map(much[:, None] * np.einsum('k,fkj->fj', bell, off))
    c.move[ask] += much[:, None] * (np.einsum('k,fkj->fj', bell, c.move[near_]) - c.move[ask])
    c.physics = (first, end, turns)
    for key in c.planted:
        c.planted[key][first:] = False


LIMBS = tuple(b for part in STEMS.values() for b in part) + ('toe',)


def rise(c, span, everything=False, sink=0.006, limbs=True):
    """Lift the samples of the span where the skin would pass through the ground; limbs False: only for the body, the legs see
    to themselves (limbs_up)."""
    s = c.skeleton
    skin_ = np.arange(len(s.mesh['V'])) if everything else s.rim('')
    if not limbs:
        skin_ = np.setdiff1d(skin_, s.verts(*LIMBS))
    _, G, H, _ = evaluate(c)
    sunk = np.zeros(c.frames + 1)
    sunk[span] = np.maximum(0, -sink - lowest(c, skin_, span, G, H))
    lift = (near(c, 2.0) * sunk[None]).max(1) * np.clip((c.f - span[0]) / 3, 0, 1)
    c.move[span, 2] += lift[span]
    c.facts['physics']['lifted_cm'] = max(c.facts['physics'].get('lifted_cm', 0), round(float(sunk.max()) * 100, 2))


def lying(c, last):
    """After jelly: on the simulated samples up to last the ground presses the hanging belly in; what is still under it is lifted."""
    span = np.arange(c.physics[0], last + 1)
    lack = np.zeros(c.frames + 1)
    lack[span] = np.maximum(0, -0.006 - lowest(c, c.skeleton.rim('belly'), span))
    most = BELLY[2]
    now = most * np.tanh(c.swing[:, 8] / most) + (near(c, 1.5) * lack[None]).max(1)
    c.swing[:, 8] = np.where(lack.max() > 0, most * np.arctanh(np.clip(now / most, -0.98, 0.98)), c.swing[:, 8])
    rise(c, span, everything=True)
    return c


def fade(legs, trunk=6.0):
    """Muscle that goes out: legs, frames for each of them (key -> frames, or one number)."""
    def hz(name, k):
        if name in SPINE:
            return 7.0 * np.exp(-np.maximum(k, 0) / trunk)
        key = next(key for key in LEGS if name in [f'{stem}_{key[1]}' for stem in STEMS[key[0]]])
        return 9.0 * np.exp(-np.maximum(k, 0) / (legs[key] if isinstance(legs, dict) else legs))
    return hz


def emptied(c, since, long=62, sink=0.12, slump=(0.0, 0.0)):
    """The life goes out of a body that has fallen, from frame since on: the dome comes down by sink metres on its two joints and
    leans a little (degrees at each of them); the skins of the pits fall in one after the other, those nearest the ground
    first; the floors of the open ones go slack. It swings on, softer, until it rests."""
    s = c.skeleton
    out = keys(c.f, (0, 0), (since, 0), (since + long, 1), (c.frames + long + 1, 1))
    for bone, share in (('dome_01', 1.0), ('dome_02', 1.3)):
        c.add(bone, x=share * slump[1] * out, y=share * slump[0] * out)
    _, G, H, _ = evaluate(c, solve=False)
    back = G[:, s.index['spine_01']]
    down = -back[:, 2]                                              # the way to the ground, in the axes of the back
    side = 1 - np.clip(back[:, 2, 2], 0, 1) ** 2                    # 0 upright .. 1 on its side: there the ground holds the flank
    way = np.array([0, 0, -1.0]) + (0.3 * side * down[:, 2])[:, None] * down
    c.sag[:] = sink * out[:, None] * way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    c.push *= (1 - out)[:, None]
    rng = np.random.default_rng(3)
    order = np.argsort(np.argsort(H[-1, s.pits][:, 2])) / (len(s.pits) - 1)
    for k in range(len(s.pits)):
        late = since + (0.62 * order[k] + 0.12 * rng.uniform()) * long
        give = keys(c.f, (0, 0), (late, 0), (late + 0.34 * long, 1), (c.frames + 2 * long + 1, 1))
        c.empty[:, k] = (EMPTY * rng.uniform(0.85, 1.1) if k in s.sealed else 0.10) * give
    jelly(c, loose=out)
    c.swing[:, :6] *= np.clip(1 - 1.4 * side, 0.15, 1)[:, None]                     # and there the dome cannot swing
    return c


def pressed(c, sink=0.006):
    """What the ground does to the soft parts of a fallen body: it presses the belly in, and every skin that reaches it."""
    s = c.skeleton
    span = np.arange(c.physics[0], c.frames + 1)
    ring = {k: np.flatnonzero(s.mesh['W'][:, s.pits[k]].toarray().ravel() > 0.35) for k in s.sealed}
    for _ in range(2):
        _, G, H, _ = evaluate(c)
        lack = np.zeros((c.frames + 1, 1 + len(s.sealed)))
        lack[span, 0] = np.maximum(0, -sink - lowest(c, s.rim('belly'), span, G, H)) * (G[span, s.index['spine_01'], 2, 2] > 0.8)
        down = -np.einsum('fj,kj->fk', G[:, s.index['spine_01'], 2], s.normal[s.sealed])         # how squarely each skin faces the ground
        for n, k in enumerate(s.sealed):
            on = span[(down[span, n] > 0.35) & (H[span, s.pits[k], 2] < 0.5)]
            if len(on) and len(ring[k]):
                lack[on, n + 1] = np.maximum(0, -sink - lowest(c, ring[k], on, G, H)) / (down[on, n] * s.radius[k])
        lack = np.stack([(near(c, 1.5) * x[None]).max(1) for x in lack.T], 1)
        c.press = np.minimum(c.press + lack[:, 0], PRESSED + 0.02)
        c.empty[:, s.sealed] = np.minimum(c.empty[:, s.sealed] + lack[:, 1:], 0.42)
    return c


def seated(c, sink=0.006):
    """As the skins and the dome go slack the body comes down with them: after the impact its lowest point stays on the ground."""
    span = np.arange(c.physics[0], c.frames + 1)
    body = c.skeleton.rim('pelvis', 'spine', 'chest', 'neck', 'head', 'dome', 'belly', 'pit')
    _, G, H, _ = evaluate(c)
    gap = np.zeros(c.frames + 1)
    gap[span] = -sink - lowest(c, body, span, G, H)
    on = np.clip((c.f - c.facts['physics']['impact']) / 12, 0, 1)
    c.move[:, 2] += spread_mean(c, np.minimum(gap, 0) * on, 4.0)
    rise(c, span, everything=True, limbs=False)
    return c


def limbs_up(c, sink=0.006, rounds=4):
    """A limp leg that would go into the ground turns up about its shoulder or hip until it lies on it."""
    s = c.skeleton
    first, last, turns = c.physics
    span = np.arange(first, last + 1)
    for _ in range(rounds):
        _, G, H, _ = evaluate(c)
        deepest = 0.0
        for leg in s.legs.values():
            on = s.verts(*(s.names[i] for i in (*leg['ids'][1:], *leg['toes'])))
            angle, axis = np.zeros(c.frames + 1), np.tile([1.0, 0, 0], (c.frames + 1, 1))
            for f in span:
                P = skin(s, G, H, int(f), on)
                k = P[:, 2].argmin()
                arm = P[k, :2] - H[f, leg['ids'][0], :2]
                far = max(np.linalg.norm(arm), 0.25)
                angle[f], axis[f] = max(0.0, -sink - P[k, 2]) / far, [arm[1] / far, -arm[0] / far, 0]
            deepest = max(deepest, angle.max())
            angle = (near(c, 1.5) * angle[None]).max(1) * np.clip((c.f - first) / 3, 0, 1)
            up = exp_map(np.minimum(angle, 0.3)[:, None] * axis)
            for b in leg['ids']:
                turns[b] = np.concatenate([turns[b][:first], up[span] @ turns[b][span], turns[b][last + 1:]])
        if deepest < 1e-3:
            break
    return c


def spread_mean(c, x, wide):
    bell = near(c, wide)
    return bell @ x / bell.sum(1)


def handed(c):
    """The start of a death that the game's ragdoll goes on with: the same clip up to the sample where let_go takes the whole one."""
    c.mark('remove_collidability', 5)
    c.mark('ragdoll', c.frames)
    keep_feet(c)
    clear_ground(c)
    chin_up(c)
    return jelly(c)


def toes_down(c, sink=0.004):
    """The toes of a limp foot lie on the ground where they reach it and hang a little where they do not."""
    s = c.skeleton
    first, last = c.physics[:2]
    for leg in s.legs:
        c.limp[leg] = np.full(c.frames + 1, 16.0)
    tried, low = np.arange(-30.0, 56.0, 9.0), {k: [] for k in s.legs}
    skins = {k: s.rim(*(s.names[i] for i in leg['toes'])) for k, leg in s.legs.items()}
    span = np.arange(first, last + 1)
    for bend in tried:
        for k in s.legs:
            c.limp[k][:] = bend
        _, G, H, _ = evaluate(c)
        for k in s.legs:
            low[k].append(lowest(c, skins[k], span, G, H))
    for k in s.legs:
        z = np.array(low[k])                                        # (bends, samples): the lowest point of the toes
        over = z > -sink
        best = np.where(over.any(0), np.where(over, tried[:, None], -99).max(0), tried[z.argmax(0)])
        rest = c.facts['physics']['impact'] + 30 - first             # from there on nothing makes a dead toe move
        best[rest:] = best[rest:].min()
        bend = np.full(c.frames + 1, 16.0)
        bend[span] = np.minimum(best, np.where(z.max(0) > 0.30, 24.0, 46.0))
        bell = near(c, 2.5)
        c.limp[k] = bell @ bend / bell.sum(1)
    return c


def fallen(c, since=None, long=62, sink=0.12, slump=(0.0, 0.0)):
    """What follows on every fall: the marks, the life that goes out (from the impact on), the ground under it all."""
    _, G, _, _ = evaluate(c, solve=False)
    up = G[:, c.skeleton.index['spine_01'], 2, 2]
    if up[-1] < 0.85:                                               # it went over: the impact is that of the flank
        c.facts['physics']['impact'] = c.physics[0] + int(np.argmax(np.arccos(up[c.physics[0]:]) > 0.9 * np.arccos(up.min())))
    c.mark('remove_collidability', 5)
    c.mark('land', c.facts['physics']['impact'])
    emptied(c, c.facts['physics']['impact'] + 4 if since is None else since, long, sink, slump)
    return limbs_up(toes_down(seated(pressed(c))))


def prepared(c):
    """What the legs and the ground ask of a clip before the body is let go."""
    keep_feet(c)
    clear_ground(c)
    chin_up(c)


def death(s, name='death', side=1, start_only=False):
    """Struck from the side: the near legs throw it over, the far ones buckle under the mass, it topples over them onto its
    flank, rocks back and lies there on the side of its dome, the upper legs hanging."""
    c = opened(s, name, 16 if start_only else 138, ends=False)
    f = c.f
    hit = flow(f, (0, 0), (6, 1), (14, 0.9), (22, 0.8), (140, 0.8))
    over = np.clip((f - 2) / 14, 0, 1.08) ** 2.2                     # it goes faster and faster: a tower that tips
    c.move += np.stack([side * (0.07 * hit + 0.27 * over), 0.03 * hit, 0.015 * hit + 0.02 * over], -1)
    c.add('pelvis', x=-1.5 * hit, y=side * 21.0 * over, z=-side * 2.0 * hit)
    c.add('spine_01', y=side * 1.0 * over)
    c.add('chest', x=-1.5 * hit, z=-side * 1.5 * hit)
    c.add('neck', x=-5.0 * hit, z=-side * 2.0 * hit)
    c.add('head', x=-7.0 * hit, y=-side * 4.0 * hit, z=-side * 3.0 * hit)
    raised, under = ('r', 'l') if side > 0 else ('l', 'r')          # the legs on the side of the blow leave the ground
    for where, a in (('front', 3), ('rear', 5)):
        key = (where, raised)
        up = flow(f, (0, 0), (a, 0), (a + 11, 1), (a + 20, 1.2), (140, 1.2))
        c.ball[key] += np.outer(up, [side * 0.26, -0.04, 0.34]) + np.outer(np.sin(TAU * (f - a) / 13) * bump(f, a, a + 40), [0, 0.05, 0.03])
        c.pitch[key] += 20 * up
        c.planted[key] &= up <= 0
    for where, a, to, heel_up in (('front', 6, [0.02, -0.34, 0.10], 6), ('rear', 3, [0.18, 0.50, 0.28], 66)):
        key = (where, under)                                        # the far ones are swept out from under it, one forward, one back
        off = flow(f, (0, 0), (a, 0), (a + 12, 1), (140, 1.1))
        c.ball[key] += np.outer(off, np.array(to) * [side, 1, 1])
        c.pitch[key] += heel_up * off
        c.planted[key] &= off <= 0
    throb(c, 0.16 * bump(f, 2, 18), wave=4)
    for k in s.open:
        c.push[:, k] += 0.18 * bump(f, 3, 20)
    if start_only:
        return handed(c)
    prepared(c)
    lies = {('front', under): ((0.46, -0.80, -0.38), -30, (-20, 0, 0)), ('rear', under): ((0.46, 0.80, -0.38), -30, (84, 0, 0)),
            ('front', raised): ((0.42, -0.36, -0.83), 10, (16, 0, 0)), ('rear', raised): ((0.50, 0.22, -0.84), 8, (14, 0, 0))}
    let_go(c, 16, fade({k: 2.0 if k[1] != raised else 9.0 for k in LEGS}), body=dead(s).lay(lies, SPOT, 0.35), kick=((side * TOPPLE[name][0], 0.05, 0.0), (0.0, side * TOPPLE[name][1], -side * 0.15)),
           slack_hz=0.9, flesh=7.0, friction=0.6, limp_after=(22, 44))
    return fallen(c, slump=(side * 0.3, 0.2))


def death_forward(s, name='death_forward', start_only=False):
    """Cut down as it goes: the fore legs fold under the mass, it ploughs into the ground with the edge of the shovel, the rump
    comes up over it and drops, and the hind legs trail out behind."""
    c = opened(s, name, 21 if start_only else 135, ends=False)
    f = c.f
    down = flow(f, (0, 0), (5, -0.22), (18, 0.85), (23, 1.15), (136, 1.15))
    go = np.clip((f - 4) / 14, 0, 1.4) ** 1.8                       # the body goes on, its hind feet stay behind
    c.move += np.outer(down, [0, 0, -0.04]) + np.outer(go, [0.01, -0.30, 0.0])
    c.add('pelvis', x=12.0 * down)
    c.add('spine_01', x=1.0 * down)
    c.add('chest', x=1.0 * down)
    c.add('neck', x=-4.0 * down)
    c.add('head', x=-7.0 * down + 5.0 * bump(f, 4, 18), y=3.0 * down)
    for side, a in (('l', 4), ('r', 8)):                            # they stumble: one short step each that does not hold
        step(c, ('front', side), a, a + 9, [0.10 * s.legs[('front', side)]['side'], -0.20, 0], lift=0.06, roll=14)
    for side, a in (('l', 8), ('r', 10)):                           # torn off the ground, the toes last
        key = ('rear', side)
        off = flow(f, (0, 0), (a, 0), (a + 12, 1), (136, 1.2))
        c.ball[key] += np.outer(off, [0.02 * s.legs[key]['side'], 0.10, 0.22])
        c.pitch[key] += 74 * off
        c.planted[key] &= off <= 0
    throb(c, 0.14 * bump(f, 8, 26), wave=6)
    if start_only:
        return handed(c)
    prepared(c)
    lies = {('front', 'l'): ((0.34, -0.46, -0.82), -40, (-20, 0, 14)), ('front', 'r'): ((0.50, -0.10, -0.86), -40, (-34, 0, 40)),
            ('rear', 'l'): ((0.30, 0.56, -0.77), -26, (108, 0, 0)), ('rear', 'r'): ((0.24, 0.58, -0.78), -20, (104, 0, 0))}
    let_go(c, 21, fade({k: 2.0 if k[0] == 'front' else 5.0 for k in LEGS}, trunk=9.0), body=dead(s).lay(lies, 0.1, 0.25, nose=(2, 4)), kick=((0.03, -0.35, 0.0), (0.55, 0.10, 0.0)),
           slack_hz=1.6, flesh=4.0, friction=0.35)
    return fallen(c, slump=(1.2, 0.8))


def death_back(s, name='death_back', start_only=False):
    """Struck in the face: it rears with the fore legs flailing, the hind legs give way, it sits down on its rump and falls from
    there to its right side."""
    c = opened(s, name, 27 if start_only else 150, ends=False)
    f = c.f
    up = flow(f, (0, 0), (5, 0.20), (23, 1), (30, 1.03), (151, 1.03))
    sit = flow(f, (0, 0), (16, 0), (34, 1), (151, 1.0))
    over = np.clip((f - 11) / 16, 0, 1.08) ** 2.2
    c.move += np.outer(up, [0.02, 0.17, 0.035]) + np.outer(sit, [0, 0.05, -0.05]) + np.outer(over, [-0.24, 0, 0.02])
    c.add('pelvis', x=-9.5 * up - 1.5 * sit, y=1.5 * up - 18.0 * over)
    c.add('spine_01', x=-2.0 * up)
    c.add('chest', x=-3.0 * up)
    c.add('neck', x=-6.0 * up)
    c.add('head', x=-9.0 * up, y=4.0 * np.sin(TAU * f / 19) * up)
    for side, a in (('l', 4), ('r', 6)):
        key, d = ('front', side), s.legs[('front', side)]['side']
        lift = flow(f, (0, 0), (a, 0), (24, 1), (151, 1.05))
        paw = np.sin(TAU * (f - a) / 15 + (0.0 if d > 0 else 2.4)) * bump(f, a, 60)
        c.ball[key] += np.outer(lift, [0.04 * d, -0.06, 0.46]) + np.outer(paw, [0, 0.09, 0.06])
        c.pitch[key] += 24 * lift - 14 * paw
        c.planted[key] &= lift <= 0
    for side, a, to, heel_up in (('r', 7, [-0.28, 0.80, 0.30], 64), ('l', 18, [0.10, 0.0, 0.34], 16)):
        key = ('rear', side)                                        # the hind leg that gives shoots out behind, the other leaves the ground with the hip
        off = flow(f, (0, 0), (a, 0), (a + 13, 1), (151, 1.05))
        c.ball[key] += np.outer(off, to)
        c.pitch[key] += heel_up * off
        c.planted[key] &= off <= 0
    throb(c, 0.17 * bump(f, 5, 34), wave=6)
    if start_only:
        return handed(c)
    prepared(c)
    lies = {('front', 'r'): ((0.46, -0.80, -0.38), -24, (-20, 0, 0)), ('rear', 'r'): ((0.46, 0.80, -0.38), -26, (76, 0, 0)),
            ('front', 'l'): ((0.44, -0.20, -0.88), 16, (18, 0, 0)), ('rear', 'l'): ((0.56, -0.12, -0.82), 4, (6, 0, 0))}
    let_go(c, 27, fade({k: 8.0 if k[0] == 'front' else 2.0 for k in LEGS}, trunk=8.0), body=dead(s).lay(lies, SPOT, 0.35), kick=((-TOPPLE[name][0], 0.10, 0.0), (0.0, -TOPPLE[name][1], -0.15)),
           slack_hz=0.9, flesh=7.0, friction=0.6, limp_after=(24, 44))
    return fallen(c, slump=(-0.3, -0.2))


def death_collapse(s):
    """Bled out: it trembles, one fore leg gives and catches itself, then a hind leg on the other side; the head sinks, the pits
    push one last time, and the four legs slide out flat from under it. It does not fall; it empties."""
    c = opened(s, 'death_collapse', 180, ends=False)
    f = c.f
    weak = flow(f, (0, 0), (18, 0.35), (30, 0.20), (50, 0.65), (62, 0.45), (84, 1.0), (92, 1.25), (181, 1.25))
    lean = flow(f, (0, 0), (18, -0.8), (32, 0.1), (50, 0.9), (64, 0.1), (84, -0.5), (92, -0.8), (181, -0.8))
    nose = flow(f, (0, 0), (18, 0.9), (32, 0.2), (50, -0.5), (64, 0.1), (84, 0.6), (92, 0.8), (181, 0.8))
    tremble = np.sin(TAU * 6.5 * f / FPS) * np.clip(f / 14, 0, 1) * np.clip((96 - f) / 10, 0, 1)
    c.move += np.stack([0.06 * lean + 0.002 * tremble, 0.02 * nose, -0.105 * weak + 0.0015 * tremble], -1)
    c.add('pelvis', x=2.0 * nose + 0.12 * tremble, y=2.8 * lean + 0.15 * tremble)
    c.add('chest', x=1.5 * nose, y=1.0 * lean)
    c.add('neck', x=5.0 * weak - 7.0 * bump(f, 24, 44) - 6.0 * bump(f, 54, 74))
    c.add('head', x=4.0 * weak - 5.0 * bump(f, 26, 46) + 0.6 * tremble, y=-2.0 * lean, z=2.4 * np.sin(TAU * f / 47) * np.clip((90 - f) / 20, 0, 1))
    step(c, ('front', 'r'), 20, 31, [-0.11, -0.05, 0], lift=0.06, roll=5)
    step(c, ('rear', 'l'), 52, 63, [0.09, -0.06, 0], lift=0.06, roll=5)
    throb(c, 0.10 * bump(f, 6, 26) + 0.12 * bump(f, 36, 58) + 0.15 * bump(f, 66, 90), wave=8)
    for n, k in enumerate(s.open):
        c.push[:, k] += 0.20 * bump(f, 40 + 7 * n, 60 + 7 * n)
    prepared(c)
    lies = {('front', 'l'): ((0.52, 0.06, -0.85), (0.16, -0.94, -0.30), (-34, 0, 12)), ('front', 'r'): ((0.62, -0.10, -0.78), (0.34, -0.88, -0.34), (-30, 0, 30)),
            ('rear', 'l'): ((0.42, 0.50, -0.76), -28, (104, 0, 0)), ('rear', 'r'): ((0.60, 0.10, -0.79), (0.88, -0.10, -0.46), (-20, 0, 60))}
    let_go(c, 84, fade({('front', 'r'): 3.0, ('rear', 'r'): 6.0, ('front', 'l'): 9.0, ('rear', 'l'): 12.0}, trunk=12.0), body=dead(s).lay(lies, 0.1, 0.5, nose=(0, 0), room=(50, 44, 52)),
           kick=((-0.05, 0.0, 0.0), (0.05, -0.10, 0.0)), slack_hz=1.6, flesh=4.0, friction=0.12)
    return fallen(c, since=92, long=70, sink=0.13, slump=(-1.8, 0.8))


def knockdown(s, forward):
    """Thrown off its feet: the blow is a speed and a spin of the simulated body with the muscles half alive; it slides on its belly,
    lies there, draws its feet under it one after the other and pushes itself up, the front first."""
    c = opened(s, 'knockdown_forward' if forward else 'knockdown_back', 144)
    s_, f, down = c.skeleton, c.f, 46
    toss = flow(f, (0, 0), (9, 1), (18, 1.3), (144, 0))
    d = -1 if forward else 1
    c.move += np.outer(toss * (f < 40), [0.02, 0.10 * d, 0.03])
    c.add('pelvis', x=(3.5 if forward else -6.5) * toss * (f < 40), y=1.5 * toss * (f < 40))
    c.add('chest', x=(1.0 if forward else -2.0) * toss * (f < 40))
    c.add('head', x=(4.0 if forward else -7.0) * toss * (f < 40))
    lifted = ('rear', 'front')[0 if forward else 1]
    for side, a in (('l', 2), ('r', 4)):
        key = (lifted, side)
        up = flow(f, (0, 0), (a, 0), (12, 1), (144, 1)) * (f < 40)
        c.ball[key] += np.outer(up, [0.03 * s.legs[key]['side'], 0.08 * d, 0.22])
        c.pitch[key] += 16 * up
        c.planted[key] &= up <= 0
    keep_feet(c)
    let_go(c, 9, lambda name, k: 2.4 if name in SPINE else 1.4 + 6.0 * np.exp(-np.maximum(k, 0) / 4.0), kick=((0.05, (1.15 if forward else 1.0) * d, 0.25), (-0.15 * d, 0.12, 0.05)), until=down,
           travels=True, slack_hz=1.8, flesh=6.0, friction=0.35)
    D, G, H, _ = evaluate(c)
    home, low = playing(loop_of(s, 'idle'), f - c.frames), tucked(s)
    lie_ = flow(f, (0, 1), (down, 1), (down + 22, 0), (144, 0))    # 1 as it fell .. 0 as it lies
    body = flow(f, (0, 0), (down + 40, 0), (down + 62, 0.35), (down + 70, 0.45), (down + 88, 1), (144, 1))    # 0 on the ground .. 1 standing
    head = flow(f, (0, 0), (down + 12, 0), (down + 34, 1.15), (down + 50, 0.8), (down + 80, 1), (144, 1))
    after = f > down
    for bone in SPINE:
        i, up = s_.index[bone], head if bone in ('neck', 'head') else body
        zero = np.zeros((c.frames + 1, 3))
        want = low.get(('rot', bone), np.zeros(3)) + ((home[('rot', bone)] if ('rot', bone) in home else zero) - low.get(('rot', bone), np.zeros(3))) * up[:, None]
        base = turn(*want.T)
        left = log_map(base[down].T @ D[down, i])
        r = c.rot.setdefault(bone, np.zeros((c.frames + 1, 3)))
        r[after] = q.euler_of(base @ exp_map(left * lie_[:, None]))[after]
    there = c.move[down] - low['move']
    c.move[after] = (low['move'] + (home['move'] - low['move']) * body[:, None] + np.outer(np.where(f < down + 40, 1, 1 - body), there * [1, 1, 0]) + np.outer(lie_, there * [0, 0, 1]))[after]
    sole = balls_of(s_, G, H)
    order = (('front', 'l'), ('front', 'r'), ('rear', 'l'), ('rear', 'r'))
    for n, key in enumerate(order):
        leg = s_.legs[key]
        a, b = down + 16 + 8 * n, down + 29 + 8 * n
        c.ball[key][after] = sole[key][down] - leg['ball']
        flat = q.euler_of(np.repeat(G[down:down + 1, leg['foot']], 2, 0))[0]
        for k, v in zip(('pitch', 'roll', 'yaw'), flat):
            getattr(c, k)[key][after] = (v * keys(f, (0, 1), (a, 1), (b, 0), (145, 0)))[after]
        c.given[key] = (np.where(f > down, 1 - way_of.quintic((f - down) / 14), 0.0), np.repeat(D[down, leg['ids']][None], c.frames + 1, 0))
        u = np.clip((f - a) / (b - a), 0, 1)
        path = c.ball[key][down + 1] * (1 - way_of.fade(u))[:, None]
        path[:, 2] += 0.09 * np.sin(np.pi * u ** 0.85) ** 1.5
        c.ball[key][after] = path[after]
        c.planted[key][:] = np.where(f <= down, c.planted[key], f >= b)
        c.mark(f'footstep_{key[0]}_{key[1]}', b)
    fore = bump(f, down + 40, down + 86)
    c.add('pelvis', x=-3.0 * fore)
    c.add('chest', x=-0.8 * fore)
    shake = np.sin(TAU * (f - down - 78) / 9) * bump(f, down + 76, 142)
    c.add('spine_01', y=1.3 * shake)
    c.add('dome_01', y=1.4 * shake)
    c.add('head', y=-2.4 * shake)
    hurt = np.maximum(bump(f, 3, 26), 0.6 * bump(f, down + 30, down + 80))
    throb(c, 0.14 * hurt, wave=5)
    standing = np.clip((f - down) / 6, 0, 1)
    before = c.move.copy()
    keep_feet(c)
    clear_after(c, down)
    c.move = before + (c.move - before) * standing[:, None]
    c.mark('land', c.facts['physics']['impact'])
    jelly(c)
    return lying(c, down)


def clear_after(c, start, sink=0.006, rounds=4):
    """clear_ground and chin_up for the samples after start."""
    s = c.skeleton
    on = np.clip((c.f - start) / 4, 0, 1) * held_ends(c, 3)
    for _ in range(rounds):
        lack = np.maximum(0, -sink - lowest(c, s.rim('pelvis', 'spine', 'chest', 'neck', 'dome'))) * (c.f > start)
        c.move[:, 2] += (near(c, 2.0) * lack[None]).max(1) * on
        face = np.maximum(0, -sink - lowest(c, s.rim('head'))) * (c.f > start)
        up = np.degrees((near(c, 2.0) * face[None]).max(1) / 0.95) * on
        c.add('neck', x=-0.4 * up)
        c.add('head', x=-0.7 * up)


# ---- the set -----------------------------------------------------------------------------------------------------

def parts():
    return [(idle,), (stretch,), (idle_look,), (idle_sniff,), (idle_roar,), (walk,), (walk_backward,), (walk, 'walk_turn_left', WALK_TURN, 'left'),
            (walk, 'walk_turn_right', -WALK_TURN, 'right'), (run,), (run, 'run_turn_left', RUN_TURN, 'left'), (run, 'run_turn_right', -RUN_TURN, 'right'),
            (turn_in_place, 'left'), (turn_in_place, 'right'), (jump_start,), (jump_loop,), (jump_land,),
            (swim, 'swim_idle', 90, 0.45), (swim, 'swim_forward', 60, 1.0, 40.0, 0.0, 'forward'),
            (swim, 'swim_turn_left', 60, 0.85, 40.0, WALK_TURN, 'left'), (swim, 'swim_turn_right', 60, 0.85, 40.0, -WALK_TURN, 'right'),
            (sleep_enter,), (sleep_loop,), (sleep_exit,), (attack_shovel,), (attack_slam,), (attack_swipe,), (attack_charge,), (attack_spawn,),
            (flinch_front,), (hit_reaction, 'left'), (hit_reaction, 'right'), (knockdown, True), (knockdown, False), (death,), (death, 'death_right', -1),
            (death_forward,), (death_back,), (death_collapse,), (death, 'death_start', 1, True), (death, 'death_start_right', -1, True),
            (death_forward, 'death_start_forward', True), (death_back, 'death_start_back', True), *PASSAGES]


# ---- measurement -------------------------------------------------------------------------------------------------

DEATHS = ('death', 'death_right', 'death_forward', 'death_back', 'death_collapse')
KNEE, EMPTIED, SUNK = 0.235, -0.25, 0.08                             # of a dead body: height of its highest knee or elbow in shares of its own (standing, the
                                                                     # lowest is at 0.24); how far its skins are in, shares of the radius; metres its dome is down
ON_ITS_SIDE = (45, 72)                                               # degrees; the round dome has no rest beyond it but on its back


def lies(c, G, H):
    """How the body lies on the last sample. A corpse whose numbers are those of a standing animal looks like one: the roll of
    the trunk (positive to its left), the heights of knees, elbows and soles, the skins of the sealed pits, the dome."""
    s = c.skeleton
    up = G[-1, s.index['spine_01']][2]
    soles = balls_of(s, G, H)
    back = s.index['spine_01']
    top = G[-1, back].T @ (H[-1, s.index['dome_02']] - H[-1, back]) - (s.head[s.index['dome_02']] - s.head[back])
    return {'roll_deg': round(float(np.degrees(np.arctan2(-up[0], up[2]))), 1), 'pitch_deg': round(float(np.degrees(np.arcsin(np.clip(up[1], -1, 1)))), 1),
            'knees_cm': {'_'.join(k): round(100 * float(H[-1, leg['ids'][1], 2]), 1) for k, leg in s.legs.items()},
            'soles_cm': {'_'.join(k): round(100 * float(soles[k][-1, 2]), 1) for k in s.legs},
            'sealed_out': round(float(np.median(pushed(c)[-1, s.sealed])), 3), 'dome_down_cm': round(-100 * float(top[2]), 1)}


def looks_dead(name, m, height):
    """What is wrong with the way a dead body lies (lies())."""
    bad, roll = [], m['roll_deg'] * (-1 if name in ('death_right', 'death_back') else 1)
    if name in ('death', 'death_right', 'death_back'):
        if not ON_ITS_SIDE[0] <= roll <= ON_ITS_SIDE[1]:
            bad.append(f"it does not lie on its side: {m['roll_deg']} degrees")
        under = ('l', 'r')[name != 'death']
        knees = {k: v for k, v in m['knees_cm'].items() if k.endswith(under)}
        if min(v for k, v in m['soles_cm'].items() if not k.endswith(under)) < 20 * height:
            bad.append(f"an upper leg still stands on the ground: soles at {m['soles_cm']} cm")
    else:
        knees = m['knees_cm']
    if max(knees.values()) > 100 * KNEE * height:
        bad.append(f'it stands on bent legs: knees and elbows at {knees} cm')
    if m['sealed_out'] > EMPTIED:
        bad.append(f"the sealed pits are still full: {m['sealed_out']} of their radius")
    if m['dome_down_cm'] < 100 * SUNK:
        bad.append(f"the dome does not sag: {m['dome_down_cm']} cm")
    return bad


DEAD_STRETCH = 0.06                                                  # share of the skin's edges: a body on its side, its skins sunk, hangs in its own folds
INSIDE = {'leg': 4.0, 'head': 6.0, 'limp': 9.0}                      # cm a leg may be in the body, the head in the plates, a dead leg anywhere


def insides(c, G, H):
    """{limb in part: [cm, frame]} beyond what the rest pose has."""
    s, n, found, seen = c.skeleton, c.frames, {}, set()
    ask = {*range(0, n + 1, max(2, n // 22)), n}
    while ask:
        close = set()
        for f in ask:
            for (limb, part), (d, _) in s.contacts().enter(skin(s, G, H, f)).items():
                name = f'{limb} in {part}'
                if d > found.get(name, (0, 0))[0]:
                    found[name] = (d, f)
                if d > 0.03:
                    close |= {f - 1, f + 1}
        seen |= ask
        ask = {f for f in close if 0 <= f <= n} - seen if len(seen) < 60 else set()
    return {k: [round(100 * d, 1), int(f)] for k, (d, f) in sorted(found.items()) if d > 0.001}


def measure(c, D, G, H):
    s, n = c.skeleton, c.frames + 1
    out = {'frames': c.frames, 'seconds': round(c.frames / FPS, 4), 'loop': c.loop, 'declared_speed_cm_s': c.speed}
    moved = np.abs(D - D[:1]).max((0, 2, 3)) > 1e-5
    out['moving_bone_share'] = round(float(moved.mean()), 4)
    out['root_still'] = bool(not moved[s.index['root']])
    soles = balls_of(s, G, H)
    every = np.concatenate([H, np.stack(list(soles.values()), 1)], 1)
    out['closure'] = round(float(np.linalg.norm(every[-1] - every[0], axis=1).max() / s.height), 6)
    out['largest_step_m'] = round(float(np.linalg.norm(np.diff(every, axis=0), axis=2).max()), 4)
    if c.physics and c.physics[1] < c.frames:
        out['seam_step_m'] = round(float(np.linalg.norm(every[c.physics[1] + 1] - every[c.physics[1]], axis=1).max()), 4)
    lean = np.linalg.norm(log_map(np.swapaxes(G[:, s.index['spine_01']], -1, -2) @ G[:, s.index['dome_02']]), axis=1)
    out['dome_sway_deg'] = round(float(np.degrees(lean).max()), 2)
    share = pushed(c)
    out['pits_out'] = {k: [round(float(share[:, i].min()), 3), round(float(share[:, i].max()), 3)] for k, i in (('sealed', s.sealed), ('open', s.open))}
    time, rate, v = np.arange(n) / FPS, np.radians(c.turn_rate), c.speed / 100
    heading = rate * time
    path = np.stack([v / rate * (1 - np.cos(heading)), -v / rate * np.sin(heading)], -1) if rate else np.stack([0 * time, -v * time], -1)
    path[:, 1] -= c.travel / 100
    cos_, sin_ = np.cos(heading), np.sin(heading)
    out['feet'], ratios, turns, slip, drag = {}, [], [], 0.0, 0.0
    for key, leg in s.legs.items():
        sole = soles[key]
        low = sole[:, 2] <= leg['ball'][2] + 0.003
        world = np.stack([cos_ * sole[:, 0] - sin_ * sole[:, 1], sin_ * sole[:, 0] + cos_ * sole[:, 1]], -1) + path
        foot = {'duty': round(float((low[:-1] if c.loop else low).mean()), 4),
                'reach': round(float((np.linalg.norm(H[:, leg['foot']] - H[:, leg['ids'][0]], axis=1) / leg['length'])[c.planted[key]].max(initial=0)), 3)}
        if c.speed or c.turn_rate or c.gait:
            foot['contacts'] = int(np.sum(low[:-1] & ~np.roll(low[:-1], 1)))
        held = low[1:] & low[:-1] & c.planted[key][1:] & c.planted[key][:-1]
        way = np.linalg.norm(np.diff(world, axis=0), axis=1) * 100
        if held.any():
            foot['worst_slip_cm_per_frame'] = round(float(way[held].max()), 3)
            slip = max(slip, float(way[held].max()))
            if c.speed and not rate:
                foot['planted_speed_cm_s'] = round(float(np.median(np.diff(sole[:, 1])[held]) * 100 * FPS), 2)
                ratios.append(foot['planted_speed_cm_s'] / c.speed)
            if rate:
                arm = sole[:, :2] - [v / rate, 0]
                spin = float(np.median(np.degrees(np.diff(np.unwrap(np.arctan2(arm[:, 1], arm[:, 0]))))[held]) * FPS)
                foot['planted_turn_deg_s'] = round(spin, 2)
                turns.append(spin / -c.turn_rate)
        out['feet']['_'.join(key)] = foot
        close = sole[:, 2] <= leg['ball'][2] + 0.008
        if c.physics:
            close[c.physics[0]:c.physics[1] + 1] = False
        run_ = 0.0
        for m, on in zip(way, close[1:] & close[:-1]):
            run_ = run_ + m if on else 0.0
            drag = max(drag, run_)
    out['worst_drag_cm'], out['worst_slip_cm_per_frame'] = round(drag, 2), round(slip, 3)
    if ratios:
        out['speed_ratio'] = [round(min(ratios), 4), round(max(ratios), 4)]
    if turns:
        out['turn_ratio'] = [round(min(turns), 4), round(max(turns), 4)]
    W = H + np.concatenate([path, 0 * path[:, :1]], 1)[:, None] if not rate else H
    meets = {int(f) for on in c.planted.values() for f in np.flatnonzero(np.diff(np.asarray(on).astype(int)))} | {k['frame'] for k in c.markers}
    out['jolts'] = [j for j in motion_continuity.jolts(W, s.names, most=12) if all(abs(j[0] - f - 0.5) > 2 for f in meets)]
    out['still_frames'] = int(motion_continuity.freeze(W)[0])
    if c.name in DEATHS:
        out['lies'] = lies(c, G, H)
    if s.mesh is None:
        return out
    T = s.mesh['T']
    e = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    rest_len = np.maximum(np.linalg.norm(s.mesh['V'][e[:, 0]] - s.mesh['V'][e[:, 1]], axis=1), 1e-9)
    worst, below, where, head_top = 0.0, 9.0, 0, 9.0
    skull = s.verts('head')
    for f in np.unique(np.linspace(0, c.frames, 25).astype(int)):
        P = skin(s, G, H, f)
        ratio = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / rest_len
        share = float(((ratio > 1.25) | (ratio < 0.75)).mean())
        if share > worst:
            worst, where = share, int(f)
        below, head_top = min(below, float(P[:, 2].min())), min(head_top, float(P[skull, 2].max()))
    out['edges_over_25pct'] = {'share': round(worst, 4), 'frame': where}
    out['lowest_point_cm'] = round(below * 100, 2)
    out['inside_cm'] = insides(c, G, H)
    if c.water_line is not None:
        out['water_line_m'], out['head_above_water_m'] = c.water_line, round(head_top - c.water_line, 3)
    return out


def judge(c, m, log):
    bad = []
    if c.loop and m['closure'] > 1e-4:
        bad.append(f"loop does not close: {m['closure']}")
    if not m['root_still']:
        bad.append('the root turns')
    if log['reach_clamped_frames']:
        bad.append(f"a foot misses its place: {log['reach_clamped_frames']}, {log['leg_error_mm']} mm")
    grounded = c.gait != 'swim' and c.name != 'jump_loop'
    limp_ = c.physics or c.name.startswith('death')                  # the start of a death is judged as the death it is the start of
    if grounded and m['worst_slip_cm_per_frame'] > 0.3:
        bad.append(f"a planted foot slips {m['worst_slip_cm_per_frame']} cm in one frame")
    if grounded and m['worst_drag_cm'] > 5.0:
        bad.append(f"a foot is dragged {m['worst_drag_cm']} cm along the ground instead of stepping")
    if m.get('seam_step_m', 0) > 0.03 * c.skeleton.height:
        bad.append(f"the body jumps {m['seam_step_m']} m where the simulation hands it back")
    if grounded and m.get('lowest_point_cm', 0) < -3.0:
        bad.append(f"the mesh sinks {-m['lowest_point_cm']} cm into the ground")
    for pair, (cm, f) in m.get('inside_cm', {}).items():
        most = INSIDE['limp'] if limp_ else INSIDE['head' if pair.startswith('head') else 'leg']
        if cm > most:
            bad.append(f'{pair} {cm} cm deep at frame {f}')
    if m.get('edges_over_25pct', {}).get('share', 0) > (DEAD_STRETCH if c.name in DEATHS else 0.05 if limp_ else 0.03):
        bad.append(f"skin stretch: {m['edges_over_25pct']}")
    if 'lies' in m:
        bad += looks_dead(c.name, m['lies'], c.skeleton.height)
    if m['dome_sway_deg'] > 12.5:
        bad.append(f"the dome leans {m['dome_sway_deg']} degrees off the back")
    if m['still_frames'] > (6 if c.physics else 2) and not c.name.startswith('death'):
        bad.append(f"{m['still_frames']} frames in which nothing moves")
    secs = m['seconds']
    if c.gait in BANDS:
        band = BANDS[c.gait]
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
        for leg, foot in m['feet'].items() if grounded else ():
            if foot['reach'] > STRAIGHT:
                bad.append(f"{leg} is pulled straight in its contact, its knee snaps: {foot['reach']} of its length")
        if grounded and sum(k['name'].startswith('footstep') for k in c.markers) != len(LEGS):
            bad.append('one footstep marker per foot is required')
    else:
        family = next((k for k in sorted(TIMES, key=len, reverse=True) if f'{c.name}_'.startswith(f'{k}_')), None)
        if family and not TIMES[family][0] - 1e-6 <= secs <= TIMES[family][1] + 1e-6:
            bad.append(f'{secs} s outside {TIMES[family]}')
        if family == 'death_start' and [k['frame'] for k in c.markers if k['name'] == 'ragdoll'] != [c.frames]:
            bad.append('death_start needs one ragdoll marker on its last frame')
        if family in ('attack', 'attack_spawn'):
            hits = [k['frame'] / c.frames for k in c.markers if k['name'] == 'contact']
            if len(hits) != 1 or not 0.35 <= hits[0] <= 0.60:
                bad.append(f'contact marker {hits} outside 0.35 to 0.60')
        if family == 'attack_spawn':
            births = [k['name'] for k in sorted(c.markers, key=lambda k: k['frame']) if k['name'].startswith('spawn_')]
            if births != [f'spawn_{p[4:]}' for p in SPAWN_ORDER]:
                bad.append(f'one birth marker per open pit is required: {births}')
            if m['pits_out']['open'][1] < 0.25:
                bad.append(f"the floors of the open pits hardly move: {m['pits_out']['open']}")
    if c.water_line is not None and m.get('head_above_water_m', 1) < 0.02 * c.skeleton.height:
        bad.append(f"head {m['head_above_water_m']} m over the water line")
    for end, got in m.get('joins', {}).items():
        if got['gap_m'] > 0.002:
            bad.append(f"the {end} pose misses {c.joins[end][0]} by {got['gap_m']} m")
        if got['excess_m_s'] > 1.0 and c.facts.get('impact') != end:
            bad.append(f"the {end} changes the speed of {got['joint']} by {got['excess_m_s']} m/s")
    if 'passage' in c.facts and m['jolts']:
        bad.append(f"jolts away from the contacts: {m['jolts']}")
    return bad


def _hold(s):
    global _skeleton
    _skeleton = s


def _make(part):
    c = part[0](_skeleton, *part[1:])
    D, G, H, log = evaluate(c)
    m = measure(c, D, G, H)
    s, c.skeleton = c.skeleton, None
    log.pop('short')
    out = np.zeros_like(H)                                          # translation of every bone in its rest frame carried by the parent
    for b, p in enumerate(s.parent):
        if p >= 0:
            out[:, b] = np.einsum('fji,fj->fi', G[:, p], H[:, b] - H[:, p]) - (s.head[b] - s.head[p])
    return c, (D, H, np.where(np.abs(out) < 1e-7, 0, out), log), m


def meet(c, end, other, theirs, H, names):
    """How a clip meets the one it joins there, in the world: the gap of the poses and the change of speed of the worst joint
    beyond the largest one it has inside the other clip."""
    f = c.joins[end][1]
    way = lambda k: np.stack([0 * k, -k * other.speed / 100 / FPS, 0 * k], -1)[:, None]
    mine = H.copy()
    mine[..., 1] -= c.travel[:, None] / 100
    n = other.frames
    theirs = theirs + way(np.arange(n + 1.0))
    if other.loop:
        lead = way(np.array([float(n)]))
        long = np.concatenate([theirs[:-1] - lead, theirs])         # the cycle before it, so frame 0 has a past
        at = f + n
        a, b = (mine[1] - mine[0], long[at + 1] - long[at]) if end == 'start' else (mine[-1] - mine[-2], long[at] - long[at - 1])
        usual = np.linalg.norm(np.diff(long, 2, axis=0), axis=2).max(0)
        pose = theirs[f] - way(np.array([float(f)]))[0]
    else:
        a, b, usual, pose = mine[1] - mine[0], theirs[f] - theirs[f - 1], 0.0, theirs[f]
    over = (np.linalg.norm(a - b, axis=1) - usual) * FPS
    gap = np.linalg.norm((H[0] if end == 'start' else H[-1]) - pose, axis=1).max()
    return {'to': other.name, 'gap_m': round(float(gap), 5), 'excess_m_s': round(float(max(0, over.max())), 3), 'joint': names[int(over.argmax())]}


def author(s, workers=None, only=None):
    """Build, evaluate, measure and judge the set, the clips side by side. Returns (records, arrays for the Blender side)."""
    records, arrays = [], {}
    names = lambda p: (p[0].__name__, *(str(x) for x in p[1:2]))
    todo = [p for p in parts() if not only or any(x == o or x.startswith(o + '_') for o in only for x in names(p))]
    with clip_pool(_hold, s, workers) as pool:
        made = list(pool.map(_make, todo))
    done = {c.name: (c, result) for c, result, _ in made}
    if len(done) != len(made):
        raise ValueError('duplicate clip names')
    for c, (D, H, shift, log), m in made:
        c.skeleton = s
        if c.joins:
            m['joins'] = {end: meet(c, end, done[other][0], done[other][1][1], H, s.names) for end, (other, _) in c.joins.items() if other in done}
        failures = judge(c, m, log)
        records.append({'name': c.name, 'fps': FPS, 'frames': c.frames, 'loop': c.loop, 'speed_cm_s': c.speed,
                        'markers': sorted(c.markers, key=lambda k: k['frame']),
                        'travel_cm': [round(float(v), 3) for v in c.travel] if np.any(c.travel) else None, 'gait': c.gait, 'direction': c.direction,
                        'turn_rate_deg_s': c.turn_rate, 'water_line_m': c.water_line, 'joins': {k: list(v) for k, v in c.joins.items()} or None,
                        'blend_s': c.facts.get('blend_s'), 'passage': c.facts.get('passage'), 'spawn': c.facts.get('spawn'),
                        'physics': {k: float(v) for k, v in c.facts['physics'].items()} if 'physics' in c.facts else None,
                        'solve': log, 'measured': m, 'failures': failures})
        arrays[f'{c.name}__turn'], arrays[f'{c.name}__shift'], arrays[f'{c.name}__head'] = q.from_matrix(D), shift, H
    return records, arrays
