"""The power grip from measured hands: the fingers get their angles, and the axis of the item is fitted to the closed hand, not
the hand to the item. Plain numpy; it knows no rig file, only 4 x 4 matrices and points.

Angles: CT of hands that hold cylinders of 10, 60 and 120 mm (Shimawaki et al. 2019, doi:10.1155/2019/2839648, table 2:
MP, PIP, DIP per finger), between them on a straight line. Thumb: MP and IP of the same group (2020, doi:10.1155/2020/8883866).
A hand of flesh round a diameter D has its bones on a circle of about D + 2 x 8 mm (soft tissue; an assumption), so a hand of bare
bones on an item of diameter Db grips like a hand of flesh on Db - 16 mm.

A joint matrix has X as the axis of flexion (+ closes the finger) and Y along the bone, as in the skeletons of this pipeline.

  angles, d = angles_for(diameter)            degrees per finger, and the diameter in mm that was looked up
  turn = local_turns(rest, side, angles)      the local rotation (4 x 4) of every phalanx: target less the flexion at rest
  centre, miss = fit_axis(sets, direction, radius, guess)
"""
import math

import numpy as np

CT = {10: {'index': (65.6, 105.5, 48.2), 'middle': (75.9, 104.8, 64.8), 'ring': (76.6, 110.5, 57.2), 'pinky': (64.1, 93.0, 65.8)},
      60: {'index': (39.7, 48.0, 35.2), 'middle': (46.3, 48.1, 34.5), 'ring': (38.7, 48.7, 27.1), 'pinky': (35.2, 32.8, 30.0)},
      120: {'index': (32.2, 24.2, 18.9), 'middle': (22.9, 25.9, 20.0), 'ring': (15.1, 24.7, 16.1), 'pinky': (12.6, 15.2, 11.9)}}
SOFT = .016
THUMB_MP_IP = (13.9, 46.8)
FINGERS = ('index', 'middle', 'ring', 'pinky')


def angles_at(mm):
    d = max(10., min(120., mm))
    lo, hi = (10, 60) if d <= 60 else (60, 120)
    t = (d - lo) / (hi - lo)
    return {f: tuple(a + t * (b - a) for a, b in zip(CT[lo][f], CT[hi][f])) for f in FINGERS}


def angles_for(diameter, bare_bone=True):
    """Of an item in metres. A hand that has its flesh on takes the diameter as it is."""
    d = max(10., min(120., (diameter - (SOFT if bare_bone else 0)) * 1000))
    return angles_at(d), d


def rest_flexion(child, parent):
    """Degrees of the joint at the head of the child at rest, about its own X (+ closes)."""
    x, y, along = np.asarray(child)[:3, 0], np.asarray(child)[:3, 1], np.asarray(parent)[:3, 1]
    return math.degrees(math.atan2(np.cross(along, y) @ x, along @ y))


def turn_x(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.]])


def local_turns(rest, side, angles):
    """{joint: 4 x 4}, to be put behind the rest of the joint: posed = posed parent @ inverse(rest parent) @ rest @ turn.
    `rest` holds the matrices of the joints <finger>_metacarpal_<side> and <finger>_01/02/03_<side> in one space."""
    out = {}
    for finger, wanted in angles.items():
        chain = [f'{finger}_metacarpal_{side}'] + [f'{finger}_{k}_{side}' for k in ('01', '02', '03')]
        for parent, child, target in zip(chain, chain[1:], wanted):
            out[child] = turn_x(target - rest_flexion(rest[child], rest[parent]))
    return out


def fit_axis(sets, direction, radius, guess, span=.05, step=.001):
    """The axis of an item of this radius, along `direction`, in the closed hand. `sets`: the points of every phalanx and
    metacarpal in the pose, one array per bone; no point may lie inside the item, and the nearest 30 % of every bone should lie
    on it. Gives a point of the axis and the root mean square miss in metres."""
    u = np.asarray(direction, float) / np.linalg.norm(direction)
    e1 = np.cross(u, np.eye(3)[np.abs(u).argmin()])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    flat = [np.stack([(np.asarray(s) - guess) @ e1, (np.asarray(s) - guess) @ e2], 1) for s in sets if len(s)]
    ways = np.arange(-span, span + step / 2, step)
    best = None
    for a in ways:
        for b in ways:
            near = [np.hypot(*(s - (a, b)).T) for s in flat]
            if min(d.min() for d in near) < radius:
                continue
            cost = sum((np.partition(d, k - 1)[:k].mean() - radius) ** 2 for d in near for k in [max(1, int(.3 * len(d)))])
            if best is None or cost < best[0]:
                best = cost, a, b
    if best is None:
        raise ValueError('no place in the search is free for this radius: open the hand, or start from another guess')
    return np.asarray(guess) + best[1] * e1 + best[2] * e2, math.sqrt(best[0] / len(flat))
