"""Variations of the idle, the death and the attacks of a quadruped with back chains. Added to the set by chain_quadruped_clips.parts;
same conventions, same measurement.

idle_look, idle_sniff, idle_roar   breaks of the idle: they leave from its first pose and end on it.
attack_claw_left                   a hook of the left forepaw across the front.
attack_claw_right                  an overhead chop of the right forepaw that lands a stride ahead.
attack_stab                        the front chains strike like two snakes, one after the other; the quick one.
attack_sweep                       all chains swing flat around the front from its right to its left, over a ducked head.
attack_pounce                      a leap onto the target; the only attack that travels.
death_right                        the hindquarters give first, it sits down and topples to its right.
death_forward                      cut down in its stride: the forelegs give, the face hits the ground, the rear follows.
death_back                         struck in the chest: it rears up screaming and is thrown on its back and side.
death_collapse                     wounded, slow: it kneels, tries to rise once more, and gives up.
death_start_right/_forward/_back   the first part of those deaths, still moving, for the ragdoll to take over.

Every attack starts and ends on the first pose of the idle. Falls are the authored blow plus limp_body (let_go)."""
from __future__ import annotations

import numpy as np

try:
    from . import chain_quadruped_clips as q, limp_body
except ImportError:
    import chain_quadruped_clips as q
    import limp_body

FPS = q.FPS


def opened(s, name, frames, cycles=1, env=1.0):
    """A clip on the first pose of the idle with its chains alive."""
    c = q.Clip(name, frames, False, s)
    q.lay(c, q.idle_start(s))
    q.alive(c, cycles, env=env)
    return c


def closed(c):
    c.joins = {'start': ('idle', 0), 'end': ('idle', 0)}
    return c


def lean(c, ch, x, y, share):
    """Bend a chain by x (forward) and y (to its left) degrees in all, spread over its bones by share."""
    part = np.interp(np.linspace(0, 1, len(ch['bones'])), np.linspace(0, 1, len(share)), share)
    part = part / part.sum()
    c.chain(ch, x=lambda u, k: x * part[k], y=lambda u, k: y * part[k])


ROOTED = (0.34, 0.27, 0.18, 0.11, 0.06, 0.03, 0.01, 0.0)          # bent at the root, the rest stretched out
EVEN = (1.0,) * 8
TIPPED = (0.0, 0.02, 0.06, 0.12, 0.18, 0.22, 0.22, 0.18)          # bent toward the tip


# ---- idle breaks -------------------------------------------------------------------------------------------------

def idle_look(s):
    """Something moved: the head comes up, looks to its left, tilts, then swings over to its right and stays with a low
    growl; the gaze starts in the head and pulls the neck, the chest and the hips after it, a forepaw steps out for it,
    and the front chains feel into the same direction."""
    c = opened(s, 'idle_look', 156, 2)
    f, h = c.t * c.frames, s.height
    gaze = lambda late: q.flow(f - late, (-12, 0), (8, 0), (26, 1), (54, 0.92), (80, -1), (118, -0.9), (142, 0), (156, 0))
    up = q.flow(f, (0, 0), (6, 0), (24, 1), (58, 0.75), (78, 1), (116, 0.85), (146, 0), (156, 0))
    tilt = q.flow(f, (0, 0), (32, 0), (40, 1), (52, 1), (62, 0), (92, 0), (100, -0.8), (112, -0.7), (126, 0), (156, 0))
    growl = q.flow(f, (0, 0), (88, 0), (98, 1), (112, 0.9), (124, 0), (156, 0))
    rattle = np.sin(2 * np.pi * 9 * f / FPS) * growl
    c.add('head', z=20 * gaze(0), y=13 * tilt, x=5 * up + 5 * growl + 0.7 * rattle)
    c.add('neck', z=19 * gaze(3), y=5 * tilt, x=-17 * up + 9 * growl)
    c.add('chest', z=8 * gaze(6), y=-2 * gaze(6), x=-3 * up)
    c.add('spine_02', z=4 * gaze(9))
    c.add('spine_01', z=2 * gaze(11))
    c.add('pelvis', z=-3 * gaze(12), y=2.5 * gaze(8))
    c.add('jaw', x=10 * growl + 1.2 * rattle - 4 * up * (1 - growl))
    c.move[:, 0] += 0.022 * h * gaze(10)
    c.move[:, 2] += 0.010 * h * up
    home = q.idle_start(s)
    wide = {k: dict(home[k]) for k in ('ball', 'yaw')}
    wide['ball'][('front', 'r')] = home['ball'][('front', 'r')] + h * np.array([-0.045, -0.035, 0.0])
    wide['yaw'][('front', 'r')] = home['yaw'][('front', 'r')] - 14.0
    q.step_to(c, ('front', 'r'), [(66, 77), (130, 141)], [home, wide, home], 0.035)
    for ch in s.chains:
        row = min(ch['row'], 2)
        feel = (1.0, 0.45, 0.2)[row]
        lean(c, ch, 26 * feel * up, 46 * feel * gaze(5 + 4 * row), TIPPED if row == 0 else EVEN)
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(3.6, 1.5), damp=0.45)
    return closed(c)


def idle_sniff(s):
    """It finds a scent: the forequarters sink, the nose runs along the ground from side to side with short sniffs, the
    right forepaw rakes the spot twice, and it snorts and comes up."""
    c = opened(s, 'idle_sniff', 172, 2)
    f, h = c.t * c.frames, s.height
    down = q.flow(f, (0, 0), (6, 0), (32, 1), (118, 1), (142, 0), (172, 0))
    scan = q.flow(f, (0, 0), (24, 0), (42, 1), (64, -1), (82, -0.15), (118, -0.1), (142, 0), (172, 0))
    sniffs = np.sin(2 * np.pi * 4.2 * f / FPS) * np.maximum(q.bump(f, 26, 80), 0.6 * q.bump(f, 100, 122))
    snort = q.flow(f, (0, 0), (124, 0), (129, 1), (136, 0.2), (144, 0), (172, 0))
    c.move[:, 2] -= 0.062 * h * down
    c.move[:, 1] -= 0.035 * h * down
    c.move[:, 0] += 0.012 * h * scan
    c.add('pelvis', x=5 * down, z=-2 * scan)
    c.add('chest', x=4 * down, z=4 * scan)
    c.add('neck', z=11 * scan, x=1.6 * sniffs - 16 * snort)
    c.add('head', z=10 * scan, y=-5 * scan, x=1.8 * sniffs - 12 * snort)
    c.add('jaw', x=-5 * down + 15 * snort + 1.5 * np.abs(sniffs))
    q.head_down(c, down, gap=0.03 * h)
    rake = ('front', 'r')
    home = s.legs[rake]
    for a in (80, 97):                                             # out and up, down on the claws, pulled back, lifted
        u = f - a
        lift = q.keys(u, (0, 0), (5, 0.075), (8, 0.020), (13, 0.020), (17, 0.0)) * h
        ahead = q.keys(u, (0, 0), (6, -0.115), (8, -0.115), (13, 0.035), (17, 0.0)) * h
        on = (u > 0) & (u < 17)
        c.ball[rake] += np.stack([0 * u, ahead, lift], -1) * on[:, None]
        c.pitch[rake] += q.keys(u, (0, 0), (5, 34), (8, 16), (13, 30), (17, 0)) * on
        c.fold[rake] += 0.6 * q.bump(u, 0, 8)
        c.planted[rake] &= ~on
        c.markers.append({'name': 'footstep_front_r', 'frame': a + 17})
        c.add('chest', y=2.5 * q.bump(u, 0, 17))
        c.add('scapula_r', x=7 * q.bump(u, 0, 9) - 6 * q.bump(u, 7, 16))
    for ch in s.chains:
        row = min(ch['row'], 2)
        lean(c, ch, (34, 14, -10)[row] * down, 14 * scan, TIPPED if row == 0 else EVEN)
    q.keep_feet(c)
    q.clear_head(c, gap=0.004)
    q.follow_through(c, hz=(3.6, 1.5), damp=0.45)
    return closed(c)


def idle_roar(s):
    """A threat: it breathes in with the head pulled back and the chains drawn together, then throws the head forward and
    up and roars, shaking, every chain spread open like a fan with trembling tips; the last breath ends in a snap."""
    c = opened(s, 'idle_roar', 120, 1, env=0.6)
    f, h = c.t * c.frames, s.height
    draw = q.flow(f, (0, 0), (4, 0), (20, 1), (25, 1), (34, 0), (120, 0))
    roar = q.flow(f, (0, 0), (24, 0), (34, 1), (70, 0.92), (82, 0.1), (100, 0), (120, 0))
    fan = q.flow(f, (0, 0), (25, 0), (38, 1.05), (46, 1), (72, 0.95), (100, 0), (120, 0))
    shiver = np.sin(2 * np.pi * 11 * f / FPS)
    wag = np.sin(2 * np.pi * 2.6 * f / FPS)
    c.move[:, 1] += h * (0.050 * draw - 0.060 * roar)
    c.move[:, 2] += h * (-0.050 * draw - 0.012 * roar + 0.0014 * shiver * roar)
    c.add('pelvis', x=3 * draw - 7 * roar)
    c.add('spine_02', x=-3 * draw - 3 * roar)
    c.add('chest', x=6 * draw - 7 * roar + 0.6 * shiver * roar, z=2 * wag * roar)
    c.add('neck', x=-14 * draw - 14 * roar, z=5 * wag * roar)
    c.add('head', x=10 * draw - 9 * roar + 1.1 * shiver * roar, z=5 * wag * roar)
    snap = q.flow(f, (0, 0), (74, 0), (80, 1), (86, 0), (120, 0))
    c.add('jaw', x=-6 * draw + 43 * roar + 2.0 * shiver * roar - 10 * snap)
    for ch in s.chains:
        row, sd = min(ch['row'], 2), ch['side'] or 1
        lean(c, ch, -44 * draw + (26, -2, -22)[row] * fan, sd * (-14 * draw + (34, 46, 42)[row] * fan), ROOTED)
        c.chain(ch, x=lambda u, k, p=1.7 * row + sd: 3.4 * u * fan * np.sin(2 * np.pi * 7 * f / FPS - 0.9 * k + p),
                y=lambda u, k, p=1.1 * row - sd: 3.4 * u * fan * np.sin(2 * np.pi * 7 * f / FPS - 0.9 * k + p))
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(5.0, 2.4), damp=0.45)
    return closed(c)


# ---- attacks -----------------------------------------------------------------------------------------------------

def claw_left(s):
    """A hook: the weight goes back over the right side, the chest opens to its left with the paw high and wide, and the
    whole trunk unwinds behind the paw as it rips across the front from left to right; the eyes stay on the target. The
    paw comes home the way it went, in front of the chest and the other foreleg, never under the body."""
    c = opened(s, 'attack_claw_left', 48, 1, env=0.7)
    f, h, key = c.t * c.frames, s.height, ('front', 'l')
    leg = s.legs[key]
    wind = q.flow(f, (0, 0), (2, 0), (12, 1), (15, 1), (21, 0), (48, 0))
    rip = q.flow(f, (0, 0), (14, 0), (23, 1), (28, 1), (43, 0), (48, 0))
    c.move += h * np.stack([-0.035 * wind - 0.030 * rip, 0.050 * wind - 0.105 * rip, -0.040 * wind - 0.055 * rip], -1)
    c.add('pelvis', z=7 * wind - 9 * rip, y=-5 * wind - 3 * rip, x=-4 * wind + 3 * rip)
    c.add('spine_01', z=4 * wind - 4 * rip)
    c.add('spine_02', z=7 * wind - 8 * rip, y=-3 * wind)
    c.add('chest', z=11 * wind - 15 * rip, y=-8 * wind + 9 * rip, x=-6 * wind + 5 * rip)
    c.add('neck', z=-14 * wind + 17 * rip, x=-6 * wind - 17 * rip)          # the head stays above the paw's path
    c.add('head', z=-13 * wind + 15 * rip, y=8 * wind - 9 * rip, x=5 * rip)
    c.add('jaw', x=q.flow(f, (0, 0), (10, 20), (15, 24), (20, 8), (28, 22), (40, 0), (48, 0)))
    c.add('scapula_l', x=-10 * wind + 12 * rip, z=8 * wind - 12 * rip)
    path = np.stack([q.flow(f, (0, 0.05), (5, 0.12), (13, 0.50), (18, 0.34), (22, -0.16), (26, -0.40), (33, -0.06), (39, 0.10), (48, 0.0)),
                     q.flow(f, (0, -0.1), (5, -0.18), (13, -0.28), (18, -0.82), (22, -0.86), (26, -0.74), (33, -0.60), (39, -0.30), (48, 0.0)),
                     q.flow(f, (0, -0.9), (5, -0.62), (13, -0.16), (18, -0.38), (22, -0.50), (26, -0.50), (33, -0.60), (39, -0.78), (48, -0.8))], -1)
    off = q.flow(f, (0, 0), (3, 0), (8, 1), (31, 1), (39, 0), (48, 0))
    q.hang(c, key, off, path * leg['length'], q.flow(f, (0, 0), (9, 52), (15, 46), (20, -8), (26, 22), (34, 30), (39, 0), (48, 0)))
    c.roll[key] += 26 * q.flow(f, (0, 0), (14, 0), (20, 1), (27, 0.8), (36, 0), (48, 0))
    c.markers.append({'name': 'footstep_front_l', 'frame': 39})
    for ch in s.chains:
        lean(c, ch, -16 * wind + 14 * rip, -34 * wind + 40 * rip, EVEN)
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(4.6, 1.9), damp=0.4)
    c.mark('contact', 21 / c.frames)
    return closed(c)


def claw_right(s):
    """An overhead chop: it heaves its front up with the right paw above its shoulder and drops with all its weight; the
    paw lands claws first a stride ahead, holds the ground while the head follows, and steps back."""
    c = opened(s, 'attack_claw_right', 54, 1, env=0.7)
    f, h, key = c.t * c.frames, s.height, ('front', 'r')
    leg = s.legs[key]
    dip = q.flow(f, (0, 0), (5, 1), (10, 0), (54, 0))
    heave = q.flow(f, (0, 0), (4, 0), (15, 1), (18, 1), (25, 0), (54, 0))
    drop = q.flow(f, (0, 0), (17, 0), (25, 1), (29, 0.86), (34, 0.9), (48, 0), (54, 0))
    c.move += h * np.stack([0.020 * heave - 0.012 * drop, 0.030 * dip + 0.020 * heave - 0.120 * drop,
                            -0.050 * dip - 0.010 * heave - 0.085 * drop], -1)
    c.add('pelvis', x=3 * dip - 17 * heave + 6 * drop, z=-4 * heave + 5 * drop)
    c.add('spine_02', x=-5 * heave + 3 * drop, z=-5 * heave + 5 * drop)
    c.add('chest', x=-6 * heave + 6 * drop, z=-7 * heave + 9 * drop, y=6 * heave - 6 * drop)
    c.add('neck', x=8 * dip + 5 * heave + 7 * drop, z=8 * heave - 9 * drop)
    c.add('head', x=6 * heave - 7 * drop, z=6 * heave - 6 * drop)
    c.add('jaw', x=q.flow(f, (0, 0), (8, 0), (18, 34), (26, 30), (32, 8), (44, 0), (54, 0)))
    c.add('scapula_r', x=-16 * heave + 10 * drop)
    ahead = -0.20 * h * q.keys(f, (0, 0), (17, 0), (25, 1), (36, 1), (46, 0), (54, 0))
    back = q.bump(f, 36, 46)
    c.ball[key][:, 1] += ahead
    c.ball[key][:, 2] += 0.05 * h * back
    c.pitch[key] += 24 * back
    c.fold[key] += 0.5 * back
    c.planted[key] &= ((f <= 6) | (f >= 25)) & (back <= 0)
    path = np.stack([q.flow(f, (0, 0), (15, -0.14), (20, -0.05), (54, 0.0)),
                     q.flow(f, (0, -0.1), (8, -0.35), (15, -0.52), (20, -0.90), (25, -0.8), (54, -0.8)),
                     q.flow(f, (0, -0.9), (8, -0.50), (15, 0.10), (20, 0.02), (25, -0.55), (54, -0.55))], -1)
    q.hang(c, key, q.flow(f, (0, 0), (6, 0), (12, 1), (20, 1), (25, 0), (54, 0)), path * leg['length'],
           q.flow(f, (0, 0), (10, 60), (16, 40), (21, -26), (25, 0), (54, 0)))
    c.markers += [{'name': 'footstep_front_r', 'frame': k} for k in (25, 46)]
    support = ('front', 'l')                                       # the other paw is carried up a little and stamps
    q.hang(c, support, 0.8 * q.flow(f, (0, 0), (9, 0), (15, 1), (18, 1), (24, 0), (54, 0)),
           np.array([0.0, -0.22, -0.78]) * leg['length'], 30.0)
    c.markers.append({'name': 'footstep_front_l', 'frame': 24})
    for ch in s.chains:
        row = min(ch['row'], 2)
        late = 1.5 * row
        lean(c, ch, -40 * np.interp(f - late, f, heave) + (46, 34, 22)[row] * np.interp(f - late, f, drop), 0.0, ROOTED)
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(4.8, 2.0), damp=0.4)
    c.mark('contact', 25 / c.frames)
    return closed(c)


def stab(s):
    """The quick one: the head ducks, the two front chains draw back into an S like snakes and strike straight ahead over
    the shoulders, the left one first, the right one four frames later; the body leans into it and the rest trail."""
    c = opened(s, 'attack_stab', 36, 1, env=0.5)
    f, h = c.t * c.frames, s.height
    load = q.flow(f, (0, 0), (9, 1), (11, 1), (16, 0), (36, 0))
    into = q.flow(f, (0, 0), (10, 0), (16, 1), (21, 0.9), (31, 0), (36, 0))
    c.move[:, 1] += h * (0.040 * load - 0.100 * into)
    c.move[:, 2] += h * (-0.050 * load - 0.045 * into)
    c.add('pelvis', x=2 * load + 2 * into)
    c.add('chest', x=3 * load + 5 * into, z=5 * q.bump(f, 10, 18) - 6 * q.bump(f, 14, 24))
    c.add('neck', x=10 * load + 14 * into)
    c.add('head', x=-10 * load - 14 * into)
    c.add('jaw', x=16 * into - 4 * load)
    for ch in s.chains:
        row, sd = min(ch['row'], 2), ch['side'] or 1
        if row == 0:
            late = 0 if sd > 0 else 4
            coil = q.flow(f, (0, 0), (2, 0), (9 + 0.6 * late, 1), (11 + late, 1.08), (15 + late, 0), (40, 0))
            hit = q.flow(f, (0, 0), (10 + late, 0), (15 + late, 1), (18 + late, 0.97), (30 + 0.5 * late, 0), (40, 0))
            lean(c, ch, -74 * coil + 92 * hit, sd * (16 * coil - 50 * hit), ROOTED)
            lean(c, ch, 118 * coil + 6 * hit, 0.0, TIPPED)
        else:
            lean(c, ch, -(22, 34)[row - 1] * load - (30, 38)[row - 1] * into, sd * 16 * into, EVEN)
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(9.0, 6.0), damp=0.6, bend=48.0)
    c.mark('contact', 17 / c.frames)
    return closed(c)


def sweep(s):
    """Clears the ground in front of it: the chains gather low on its right, the head ducks, and trunk and chains swing
    round to the left, row after row, flat over the head; the turn carries the body and is caught by the forelegs."""
    c = opened(s, 'attack_sweep', 62, 1, env=0.5)
    f, h = c.t * c.frames, s.height
    wind = q.flow(f, (0, 0), (3, 0), (18, 1), (22, 1), (31, 0), (62, 0))
    round_ = q.flow(f, (0, 0), (21, 0), (36, 1), (41, 1), (57, 0), (62, 0))
    duck = q.flow(f, (0, 0), (10, 0.3), (22, 1), (36, 1), (50, 0), (62, 0))
    c.move += h * np.stack([-0.040 * wind + 0.040 * round_, 0.020 * wind - 0.040 * round_, -0.095 * duck], -1)
    c.add('pelvis', z=-8 * wind + 8 * round_, y=-4 * wind + 5 * round_)
    c.add('spine_01', z=-5 * wind + 5 * round_)
    c.add('spine_02', z=-8 * wind + 8 * round_, y=-3 * wind + 4 * round_)
    c.add('chest', z=-12 * wind + 12 * round_, y=-4 * wind + 6 * round_, x=4 * duck)
    c.add('neck', z=12 * wind - 9 * round_, x=17 * duck)
    c.add('head', z=12 * wind - 8 * round_, x=-13 * duck)
    c.add('jaw', x=q.flow(f, (0, 0), (18, 4), (28, 30), (38, 24), (50, 0), (62, 0)))
    for ch in s.chains:
        row = min(ch['row'], 2)
        g = f - 2.2 * row
        low = q.flow(g, (-6, 0), (3, 0), (19, 1), (24, 1.05), (37, 1.05), (43, 0.8), (57, 0), (62, 0))
        angle = np.radians(q.flow(g, (-6, -80), (19, -118), (22, -118), (36, 104), (42, 112), (62, 80)))   # 0 ahead, + its left
        lean(c, ch, (84, 92, 98)[row] * low * np.cos(angle), (84, 92, 98)[row] * low * np.sin(angle), ROOTED)
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(6.5, 3.4), damp=0.5, bend=44.0)
    c.mark('contact', 29 / c.frames)
    return closed(c)


def pounce(s, far=1.05):
    """The leap: it sinks deep over loaded hind legs with the eyes on the target, drives up and forward, flies stretched
    with the paws reaching and the jaws open, takes the ground - and what stands there - with both forepaws, the hind
    legs swing in under it, the jaws clamp and tear once. far: the leap in heights; it is the travel of the clip."""
    c = opened(s, 'attack_pounce', 68, 1, env=0.5)
    f, h = c.t * c.frames, s.height
    leave, front, hind = 20, 34, 37                                # last hind paw off, forepaws down, hind paws down
    load = q.flow(f, (0, 0), (2, 0), (12, 1), (14, 1), (20, 0), (68, 0))
    push = q.flow(f, (0, 0), (13, 0), (21, 1), (31, 0.55), (36, 0), (68, 0))
    air = q.flow(f, (0, 0), (15, 0), (22, 1), (30, 0.8), (35, 0), (68, 0))
    hit = q.flow(f, (0, 0), (33, 0), (39, 1), (45, 0.72), (62, 0), (68, 0))
    late = q.flow(f, (0, 0), (35, 0), (41, 1), (47, 0.7), (60, 0), (68, 0))
    clamp = q.flow(f, (0, 0), (35, 0), (39, 1), (52, 0.8), (60, 0), (68, 0))
    tear = np.sin(2 * np.pi * (f - 42) / 8.0) * q.bump(f, 41, 55)
    c.travel = 100 * far * h * np.clip((f - leave) / (front - leave), 0, 1)
    up = np.clip((f - 17) / (front - 17), 0, 1)
    c.move[:, 2] += h * (-0.150 * load - 0.150 * hit) + 0.24 * h * 4 * up * (1 - up)
    c.move[:, 1] += h * (0.075 * load - 0.110 * push - 0.075 * hit)
    c.add('pelvis', x=5 * load - 15 * push + 12 * q.bump(f, 25, 38) - 2 * hit)
    c.add('spine_02', x=-4 * load - 3 * air - 3 * hit)
    c.add('chest', x=5 * load - 3 * air + 6 * hit, z=5 * tear, y=4 * tear)
    c.add('neck', x=-7 * load + 6 * q.bump(f, 24, 37) + 17 * late, z=12 * tear)
    c.add('head', x=-7 * load - 5 * air - 5 * late, z=13 * tear, y=-12 * tear)
    c.add('jaw', x=q.flow(f, (0, 0), (12, -8), (24, 40), (35, 44), (38, -12), (52, -11), (60, 4), (68, 0)))
    for ch in s.chains:
        row, sd = min(ch['row'], 2), ch['side'] or 1
        lean(c, ch, -34 * load - (52, 40, 28)[row] * air + (56, 40, 24)[row] * hit, sd * (12 * load + 16 * hit), EVEN)
    reach = lambda key: np.array([0.0, -0.74, -0.52]) if key[0] == 'front' else np.array([0.0, 0.42, -0.74])
    for key, leg in s.legs.items():
        if key[0] == 'front':
            lead = 1 if key[1] == 'r' else 0
            off = q.flow(f, (0, 0), (14 + lead, 0), (20 + lead, 1), (28, 1), (front + lead, 0), (68, 0))
            down = front + lead
        else:
            lead = 1 if key[1] == 'l' else 0
            off = q.flow(f, (0, 0), (leave - lead, 0), (25, 1), (30, 1), (hind + lead, 0), (68, 0))
            down = hind + lead
        q.hang(c, key, off, reach(key) * leg['length'], 34.0 if key[0] == 'front' else 48.0)
        gone = (f > (14 + lead if key[0] == 'front' else leave - lead)) & (f < down)
        c.planted[key] = ~gone
        c.markers.append({'name': f'footstep_{key[0]}_{key[1]}', 'frame': down})
    q.keep_feet(c)
    q.clear_head(c)
    q.follow_through(c, hz=(4.6, 2.0), damp=0.42)
    c.mark('takeoff', leave / c.frames)
    c.mark('contact', front / c.frames)
    return closed(c)


# ---- deaths ------------------------------------------------------------------------------------------------------

def perish(c, at, gone, trunk=9.0, head=7.0, spasm=None, chains=(8, 30, 40), hold=1.0, **how):
    """From sample at the body dies: every leg lets go gone[leg] frames later, the trunk and the head within trunk and
    head frames (time constants); spasm: (leg key, frame) of a last kick; hold: share of the strength the muscles have
    left. Then the chains fall limp (chains: samples at which they begin to, nearly are, and are)."""
    s = c.skeleton
    kicking, when = spasm if spasm else (None, 0)

    def mine(name, key):
        return name[-1] == key[1] and limp_body.stem(name) in q.LEGS[(key[0], 'l')][0] if key else False

    def muscle(name, k):
        part = limp_body.stem(name)
        if part in ('jaw', 'neck', 'head'):
            return hold * 5.0 * np.exp(-np.maximum(k, 0) / head)
        if part in q.TRUNK:
            return hold * (6.0 * np.exp(-np.maximum(k, 0) / trunk) + 0.5)
        row = 'front' if part in q.LEGS[('front', 'l')][0] else 'back'
        fade = 9.0 * np.exp(-np.maximum(k - gone[(row, name[-1])], 0) / 2.5)
        return hold * (fade + (2.0 * np.exp(-0.5 * ((k + at - when) / 2.5) ** 2) if mine(name, kicking) else 0.0))

    def twitch(name, k):
        if not mine(name, kicking):
            return 0.0
        jerk = np.exp(-0.5 * ((k + at - when) / 1.8) ** 2) - 0.6 * np.exp(-0.5 * ((k + at - when - 5) / 2.0) ** 2)
        return {'thigh': -9.0, 'shin': 13.0, 'hock': -8.0, 'upperarm': 8.0, 'forearm': -13.0}.get(limp_body.stem(name), 0.0) * jerk

    q.let_go(c, at, muscle, twitch if spasm else None, **how)
    f = c.t * c.frames
    a, b, d = chains
    q.loosen(c, q.flow(f, (0, 0), (a + 2, 0), (b + 4, 1), (c.frames, 1)), lead=0.0)
    q.drape(c, q.flow(f, (0, 0), (a, 0), (b, 0.95), (d, 1), (c.frames, 1)), hz=(3.6, 1.4), ends=(0.0, 0.0))
    q.over_roots(c)
    c.joins = {'start': ('idle', 0)}
    c.mark('remove_collidability', 7 / c.frames)
    c.mark('land', c.facts['physics']['impact'] / c.frames)
    return c


def death_right(s):
    """Struck in the hip: a yelp over the shoulder, the hindquarters fold first and it sits down; the forelegs hold it for
    a moment longer, then it topples to its right."""
    c = opened(s, 'death_right', 84, 1, env=0.4)
    f, h = c.t * c.frames, s.height
    hit = q.flow(f, (0, 0), (7, 1), (11, 0.85), (22, 0.2), (32, 0), (84, 0))
    sit = q.flow(f, (0, 0), (4, 0), (20, 1), (84, 1))
    c.move += h * np.stack([-0.045 * sit, 0.045 * sit, -0.16 * sit], -1)
    c.add('pelvis', x=-15 * sit, y=-29 * sit, z=5 * hit)
    c.add('spine_01', y=-3 * sit, x=-3 * hit)
    c.add('spine_02', z=-6 * hit, x=-4 * hit)
    c.add('chest', z=-9 * hit, x=-5 * hit + 6 * sit, y=-8 * sit)
    c.add('neck', z=-26 * hit, x=-20 * hit + 6 * sit)
    c.add('head', z=-22 * hit, x=-12 * hit, y=-8 * hit)
    c.add('jaw', x=34 * hit + 7 * sit)
    q.keep_feet(c)
    return perish(c, 12, {('back', 'r'): 0.0, ('back', 'l'): 2.0, ('front', 'r'): 3.0, ('front', 'l'): 14.0}, trunk=13.0,
                  head=12.0, spasm=(('front', 'l'), 58), chains=(10, 36, 46), kick=((-1.68, 0.36, 0.0), (0.0, -3.84, 0.0)), flesh=12.0)


def death_forward(s):
    """Cut down in its stride: the forelegs give under it at once, the jaw and the chest plough into the ground, the
    hindquarters ride up behind and slump to the side."""
    c = opened(s, 'death_forward', 78, 1, env=0.4)
    f, h = c.t * c.frames, s.height
    hit = q.flow(f, (0, 0), (6, 1), (16, 0.4), (26, 0), (78, 0))
    give = q.flow(f, (0, 0), (3, 0), (14, 1), (78, 1))
    c.move += h * np.stack([0.02 * give, -0.10 * give, -0.10 * give], -1)
    c.add('pelvis', x=9 * give, z=3 * give)
    c.add('spine_02', x=4 * give)
    c.add('chest', x=6 * give - 4 * hit, y=4 * give)
    c.add('neck', x=-16 * hit + 10 * give)
    c.add('head', x=-14 * hit + 4 * give, z=8 * hit)
    c.add('jaw', x=30 * hit + 8 * give)
    q.keep_feet(c)
    return perish(c, 8, {('front', 'l'): 0.0, ('front', 'r'): 1.5, ('back', 'l'): 9.0, ('back', 'r'): 6.0}, trunk=8.0,
                  spasm=(('back', 'l'), 54), chains=(6, 28, 38), kick=((0.35, -1.7, 0.5), (1.5, 0.5, 0.0)), flesh=12.0)


def death_back(s):
    """Struck in the chest: it is lifted off its forepaws screaming, claws at the air, goes over backwards onto its hip
    and its side, the legs folding after it."""
    c = opened(s, 'death_back', 104, 1, env=0.4)
    f, h = c.t * c.frames, s.height
    hit = q.flow(f, (0, 0), (7, 1), (18, 0.8), (30, 0), (104, 0))
    rear = q.flow(f, (0, 0), (2, 0), (16, 1), (104, 1))
    c.move += h * np.stack([0.02 * rear, 0.07 * rear, -0.03 * rear], -1)
    c.add('pelvis', x=-34 * rear, y=5 * rear)
    c.add('spine_01', x=-5 * rear)
    c.add('spine_02', x=-6 * rear, z=5 * hit)
    c.add('chest', x=-6 * rear, z=6 * hit)
    c.add('neck', x=-16 * hit, z=10 * hit)
    c.add('head', x=-12 * hit, z=8 * hit)
    c.add('jaw', x=38 * hit + 8 * rear)
    for key, late in ((('front', 'l'), 0), (('front', 'r'), 2)):
        claw_ = 0.12 * np.sin(2 * np.pi * (f - late) / 9)
        q.hang(c, key, q.flow(f, (0, 0), (3 + late, 0), (11 + late, 1), (104, 1)),
               np.stack([0 * f, -0.50 + claw_, -0.50 + 0.8 * claw_], -1) * s.legs[key]['length'], 38.0)
    q.keep_feet(c)
    return perish(c, 14, {('front', 'l'): 5.0, ('front', 'r'): 3.0, ('back', 'l'): 2.0, ('back', 'r'): 5.0}, trunk=11.0,
                  head=9.0, spasm=(('back', 'r'), 62), chains=(8, 34, 46), hold=0.5, kick=((0.5, 1.5, 0.3), (-1.2, 1.7, 0.0)), flesh=12.0)


def death_collapse(s):
    """Bled out: the head hangs, the breath comes hard, a foreleg misses its step and it goes down on its forearms; it
    heaves itself half up once more, trembling, the head rises - and everything lets go."""
    c = opened(s, 'death_collapse', 128, 2, env=0.45)
    f, h = c.t * c.frames, s.height
    home, prone = q.idle_start(s), q.prone_pose(s)
    kneel = q.flow(f, (0, 0), (12, 0), (34, 0.78), (42, 0.82), (58, 0.42), (64, 0.44), (76, 0.8), (128, 0.8))
    rear = q.flow(f, (0, 0), (20, 0), (40, 0.12), (58, 0.08), (74, 0.4), (128, 0.4))
    c.rot, c.move = {}, np.zeros_like(c.move)                      # lie_down lays the start pose itself
    for name in q.LEG_CURVES:
        for key in s.legs:
            getattr(c, name)[key] = np.zeros_like(getattr(c, name)[key])
    q.lie_down(c, kneel, rear, home, prone)
    q.alive(c, 2, env=0.45)
    hang_ = q.flow(f, (0, 0), (14, 1), (40, 1), (58, 0.2), (64, 0.1), (74, 1), (128, 1))
    pant = np.sin(2 * np.pi * f / 13) * q.flow(f, (0, 0), (8, 1), (60, 1), (70, 0), (128, 0))
    shake = np.sin(2 * np.pi * 10 * f / FPS) * q.bump(f, 44, 68)
    c.add('neck', x=13 * hang_ - 9 * (1 - hang_) * q.bump(f, 46, 74), z=6 * q.bump(f, 14, 46) - 5 * q.bump(f, 46, 74))
    c.add('head', x=6 * hang_, y=7 * q.bump(f, 10, 44))
    c.add('chest', x=1.8 * pant + 0.5 * shake, y=-4 * q.bump(f, 14, 44))
    c.add('spine_02', x=-1.8 * pant)
    c.add('jaw', x=9 * hang_ + 4 * pant + 12 * q.bump(f, 48, 74))
    c.move[:, 0] += 0.022 * h * q.bump(f, 10, 44) + 0.0012 * h * shake
    c.add('pelvis', y=9 * q.flow(f, (0, 0), (56, 0), (74, 1), (128, 1)))
    q.keep_feet(c)
    q.clear_trunk(c)
    q.lift_legs(c, last=False, elbows=False)
    q.clear_head(c)
    return perish(c, 66, {('front', 'l'): 0.0, ('front', 'r'): 3.0, ('back', 'l'): 5.0, ('back', 'r'): 9.0}, trunk=12.0,
                  head=9.0, spasm=(('back', 'r'), 104), chains=(30, 84, 96), kick=((0.7, 0.0, 0.0), (0.0, 1.3, 0.0)))


def start_of(death, name, frames):
    """The first frames of a death as a clip of their own that ends, still moving, where the ragdoll takes over."""
    s, n = death.skeleton, frames + 1
    c = q.Clip(name, frames, False, s)
    c.rot = {bone: r[:n].copy() for bone, r in death.rot.items()}
    c.move = death.move[:n].copy()
    for curve in (*q.LEG_CURVES, 'planted'):
        for key in s.legs:
            getattr(c, curve)[key] = getattr(death, curve)[key][:n].copy()
    first, _, turns = death.physics
    c.physics = (first, frames, {b: r[:n] for b, r in turns.items()})
    c.facts = dict(death.facts)
    c.joins = dict(death.joins)
    c.mark('remove_collidability', 0.25)
    c.mark('ragdoll', 1.0)
    return c


def death_start_of(s, death, frames):
    c = death(s)
    return start_of(c, c.name.replace('death_', 'death_start_'), frames)


VARIANTS = [(idle_look,), (idle_sniff,), (idle_roar,),
            (claw_left,), (claw_right,), (stab,), (sweep,), (pounce,),
            (death_right,), (death_forward,), (death_back,), (death_collapse,),
            (death_start_of, death_right, 24), (death_start_of, death_forward, 18), (death_start_of, death_back, 24)]
