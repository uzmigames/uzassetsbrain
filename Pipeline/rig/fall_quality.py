"""Does a baked fall read as a heavy animal with bones, or as rubber? Numbers of a fall from limp_body.fall; numpy only.

  What "rubber" means in numbers:
  trunk_bend_deg         largest turn of the chest against the pelvis after the main impact, from the rest pose
  landed                 sample from which the trunk lies as it ends: both its ends down, rolled over
  reversals              joint turns that go back on themselves by more than 3 degrees after the main impact, per joint
  rebound_m_s            fastest upward speed of a body that lay on the ground: the trunk after the main impact, the
                         limbs once the trunk lies
  rebound_cm             the highest such a body comes up again from where it lay
  rest_s                 seconds from the main impact until nothing moves faster than 0.1 m/s
  energy_rise            energy (motion and height) the dead body wins after the impact, share of what the fall gave it
  limb_mass_share        mass of head and limbs over the mass of the trunk, beside the same from the volumes of the mesh
Limits (judge): the seven falls of the chain quadruped and the seven of the winged biped pass them since the solver was changed
; of the same fourteen before it twelve do not. They do not replace looking at the frames: a creature that stops
on its knees with the rump and the tail in the air passes every one of them."""
from __future__ import annotations

import numpy as np

try:
    from .limp_body import dot, log_map, mul, solid
except ImportError:
    from limp_body import dot, log_map, mul, solid

LIMITS = {'trunk_bend_deg': 30.0, 'reversals': 4.0, 'rebound_m_s': 1.0, 'rebound_cm': 10.0, 'rest_s': 1.7, 'energy_rise': 0.01}


def turning_points(x, least):
    """How often a curve goes back on itself by more than least."""
    count, way, edge = 0, 0, x[0]
    for v in x[1:]:
        if way >= 0 and v > edge or way <= 0 and v < edge:
            way = way or (1 if v > edge + least else -1 if v < edge - least else 0)
            if way or abs(v - edge) > least:
                edge = v
        elif way and abs(v - edge) > least:
            count, way, edge = count + 1, -way, v
    return count


def measure(b, turns, pelvis, start, end, impact, fps=30, trunk=('pelvis', 'chest'), arms=None):
    """b: the Body the fall was made with; turns (samples, bones, 3, 3), pelvis (samples, 3): what fall returned."""
    s, ids, J, U = b.s, np.array(b.bones), b.joints, b.up
    n = len(ids)
    root = b.names.index(trunk[0])
    heads = np.zeros((len(turns), n, 3))
    heads[:, root] = pelvis
    for j, p in zip(J, U):                                         # parents come first
        arm = s.head[ids[j]] - s.head[ids[p]]
        heads[:, j] = heads[:, p] + np.einsum('fij,j->fi', turns[:, p], arm)
    com = heads + np.einsum('fbij,bj->fbi', turns, b.com - s.head[ids])
    v = np.diff(com, axis=0) * fps
    w = log_map(turns[1:] @ np.swapaxes(turns[:-1], -1, -2)) * fps
    real, _, inertia = volumes(b)
    mass = 1000.0 * real
    span = slice(impact, end)
    out = {}
    chest = b.names.index(trunk[1])
    bend = log_map(np.swapaxes(turns[:, root], -1, -2) @ turns[:, chest])
    # the trunk lies when both its ends are down and it has rolled over: until then a paw that goes up only rides on it
    drop = com[start:end + 1, [root, chest], 2]
    roll = np.linalg.norm(log_map(turns[start:end + 1, [root, chest]] @ np.swapaxes(turns[end, [root, chest]], -1, -2)), axis=-1)
    away = (drop > drop[-1] + 0.12 * np.maximum(drop[0] - drop[-1], 0) + 0.01).any(1) | (roll > np.radians(12)).any(1)
    lies = start + int(np.flatnonzero(away)[-1]) + 1 if away.any() else start
    out['landed'] = lies = min(max(lies, impact), end - 1)
    out['trunk_bend_deg'] = round(float(np.degrees(np.linalg.norm(bend[impact:end + 1], axis=1)).max()), 1)
    rel = np.degrees(log_map(np.swapaxes(turns[impact:end + 1, U], -1, -2) @ turns[impact:end + 1, J]))
    out['reversals'] = round(sum(turning_points(rel[:, j, k], 3.0) for j in range(len(J)) for k in range(3)) / len(J), 2)
    low = heads[..., 2].copy()
    for i in range(n):
        low[:, i] = com[:, i, 2] + np.einsum('fj,kj->fk', turns[:, i, 2], b.points[i]).min(1)
    down = np.maximum.accumulate(low < 0.02, axis=0)               # it has been on the ground
    counts = np.arange(len(com))[:, None] >= np.where(np.isin(np.arange(n), [root, chest]), impact, lies)
    up = np.where(down[:-1] & counts[:-1], v[..., 2], 0.0)[span]
    out['rebound_m_s'] = round(float(up.max(initial=0.0)), 2)
    out['rebound_of'] = b.names[int(up.max(0).argmax())] if up.size else ''
    lay = np.where(down & counts, com[..., 2], 1e6)[impact:end + 1]        # the lowest it lay, then how far it came up
    out['rebound_cm'] = round(100 * float(np.where(lay < 1e5, lay - np.minimum.accumulate(lay, axis=0), 0.0).max()), 1)
    speed = np.linalg.norm(v, axis=-1).max(1)
    moving = np.flatnonzero(speed[impact:end] > 0.1)
    out['rest_s'] = round((moving[-1] + 1) / fps, 2) if len(moving) else 0.0
    I = np.einsum('fbij,bjk,fblk->fbil', turns[1:], inertia * 1000.0, turns[1:])
    energy = 0.5 * (mass * dot(v, v)).sum(1) + 0.5 * dot(w, mul(I, w)).sum(1) + 9.81 * (mass * (com[1:, :, 2] + com[:-1, :, 2]) / 2).sum(1)
    given = energy[start:impact].max(initial=energy[impact - 1]) - energy[end - 1]
    out['energy_rise'] = round(float(np.maximum(np.diff(energy[span]), 0).sum() / max(given, 1e-6)), 3)
    body = np.zeros(n, bool)
    body[[b.names.index(k) for k in b.names if k in ('pelvis', 'spine_01', 'spine_02', 'chest')]] = True
    out['limb_mass_share'] = [round(float(m[~body].sum() / m[body].sum()), 2) for m in (b.mass, mass)]
    return out


def volumes(b):
    """(volume, middle, inertia for density 1 about the middle) of every part, from the skin."""
    s = b.s if getattr(b.s, 'mesh', None) is not None else b.s.s
    held = b.carrier[s.mesh['owner']]
    held[np.isin(s.mesh['owner'], [s.at[k] for k in getattr(s, 'web', ())])] = -1
    return solid(s.mesh, held, len(b.bones), s.height)


def judge(m):
    return [f'{k} {m[k]} over {v}' for k, v in LIMITS.items() if m[k] > v]
