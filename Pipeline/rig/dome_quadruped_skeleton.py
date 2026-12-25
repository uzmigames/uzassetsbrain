"""Skeleton and weights of a heavy quadruped that carries a dome of brood pits and a skirt of rigid plates.
System python: numpy + scipy. No Blender; the Blender side is hexapod_rig_blender.py --skeleton dome_quadruped_skeleton.py.

  python Pipeline/rig/dome_quadruped_skeleton.py IN.npz OUT_DIR --plan PLAN.json [--influences 8]

IN.npz: V (n, 3), T (m, 3), part (m,), names and move: the low in metres, ground z = 0, head toward -Y, the creature's left
toward +X, moved by move from its file. Parts: dome, pit_<name> (the bowl of an open pit), plate_head, plate_left, plate_right, plate_rear
(each with an optional _under), belly, tusk_*, and for each leg <front|rear>_<left|right>: leg_, foot_, sole_, claw_<leg>_<n>.
PLAN.json, sealed_pits: the membranes of the sealed pits, which the low carries as one part with the dome: centre, normal, up
and the radius of the border in equal sectors from -180 degrees, in the frame of the low's file.
The rest is measured on the mesh:
  legs    wrist or ankle: the ring between the leg and the foot; shoulder or hip: the ring where the leg leaves the body,
          pushed inside; elbow or knee: the point of the column of sections farthest from the line between them. One bone
          per toe, from the knuckle to the tip of its claw.
  trunk   pelvis, spine_01, chest over the legs, neck to the back edge of the head plate, head to the lip. No jaw: the shovel is shut.
  dome    dome_01 and dome_02, one over the other, sway late; belly hangs under the spine.
  pits    pit_<nn>, one per sealed membrane, along its normal; pit_<name>, the floor of an open one, and socket_<name> at its
          mouth, where an small serpent leaves. Both hang on the bone that carries most of the flesh round them.
Weights: every plate, tusk and claw is stiff on one bone. The rest takes the bone of its part, diffused over the surface
(blend_labels), narrow in the feet; dome and belly are shares of what lies under them, by distance; relax_folds smooths what
would turn over in the ROM poses. The pits come last, over that: it would smooth the small ones away. Writes OUT_DIR/skeleton.json and OUT_DIR/weights.npz (rows, cols, vals, label)."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree

try:
    from .chain_quadruped_skeleton import blend_labels, relax_folds, seg_dist
    from .dome_quadruped_rig_stage import poses
except ImportError:
    from chain_quadruped_skeleton import blend_labels, relax_folds, seg_dist
    from dome_quadruped_rig_stage import poses

LEG, TOE = 0.055, 0.016        # blend width at the joints of the legs and of the toes, as shares of the height
STEMS = {'front': ('upperarm', 'forearm', 'hand'), 'rear': ('thigh', 'shin', 'foot')}
CORNERS = [(e, s) for e in ('front', 'rear') for s in ('left', 'right')]


def ramp(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def measure(V, T, part, names, sealed):
    index = {n: i for i, n in enumerate(names)}
    of = lambda *own: np.unique(T[np.isin(part, [index[n] for n in own if n in index])])
    like = lambda stem: [n for n in names if n.startswith(stem)]
    H = float(V[:, 2].max())
    bones, info = [], {'legs': {}, 'pits': {}}
    add = lambda name, head, tail, parent, deform=True: bones.append(
        {'name': name, 'head': [float(c) for c in head], 'tail': [float(c) for c in tail], 'parent': parent, 'deform': deform})
    joints = {}
    for end, side in CORNERS:
        key = f'{end}_{side}'
        leg, foot = of(f'leg_{key}'), of(f'foot_{key}', f'sole_{key}')
        ring = np.intersect1d(leg, foot)
        rest = np.setdiff1d(np.arange(len(names)), [index[n] for n in names if key in n and not n.startswith(('plate', 'pit'))])
        root = np.intersect1d(leg, np.unique(T[np.isin(part, rest)]))
        if len(ring) < 8 or len(root) < 8:
            raise SystemExit(f'the {key} leg has no ring at the foot or at the body')
        wrist, top = V[ring].mean(0), V[root].mean(0)
        P, axis = V[leg], unit(wrist - top)
        t = (P - top) @ axis
        cuts = np.linspace(0.1, 0.9, 17) * float((wrist - top) @ axis)
        column = np.array([P[np.abs(t - c) < 0.02 * H].mean(0) for c in cuts])
        off = column - top - ((column - top) @ axis)[:, None] * axis
        bend = column[int(np.argmax(np.linalg.norm(off, axis=1)))]
        inside = top + 0.45 * (top - bend) * [1, 0.4, 0.5]
        toes = []
        for name in like(f'claw_{key}_'):
            claw = of(name)
            base = V[np.intersect1d(claw, foot)].mean(0)
            tip = V[claw[np.argmax(np.linalg.norm(V[claw] - base, axis=1))]]
            flat = np.array([wrist[0], wrist[1], base[2]])
            toes.append((name, base + 0.45 * (flat - base) + [0, 0, 0.012 * H], base, tip))
        ball = np.mean([k for _, k, _, _ in toes], 0)
        joints[key] = {'points': [inside, bend, wrist, ball], 'toes': toes, 'width': float(np.linalg.norm(V[ring] - wrist, axis=1).mean())}
        info['legs'][key] = {'joints': np.round([inside, bend, wrist, ball], 4).tolist(), 'toes': len(toes)}
    shoulder, hip = (np.mean([joints[f'{e}_{s}']['points'][0] for s in ('left', 'right')], 0) for e in ('front', 'rear'))
    head, under, dome = V[of('plate_head', 'plate_head_under')], V[of('belly')], V[of('dome')]
    level = float(max(shoulder[2], hip[2]))
    at = lambda y, z=level: np.array([0.0, float(y), float(z)])
    span = hip[1] - shoulder[1]
    collar, lip = np.percentile(head[:, 1], 88), head[head[:, 1] < head[:, 1].min() + 0.03 * H].mean(0)
    add('root', (0, 0, 0), (0, -0.1 * H, 0), None, False)
    add('pelvis', at(hip[1] + 0.12 * span), at(hip[1] - 0.2 * span), 'root')
    add('spine_01', at(hip[1] - 0.2 * span), at(shoulder[1] + 0.25 * span), 'pelvis')
    add('chest', at(shoulder[1] + 0.25 * span), at(shoulder[1] - 0.05 * span), 'spine_01')
    neck = at(collar, np.median(head[np.abs(head[:, 1] - collar) < 0.03 * H][:, 2]))
    add('neck', at(shoulder[1] - 0.05 * span), neck, 'chest')
    add('head', neck, (0, lip[1], lip[2]), 'neck')
    middle = float((dome[:, 1].min() + dome[:, 1].max()) / 2)
    base, crown = level, float(dome[:, 2].max())
    add('dome_01', at(middle, base), at(middle, (base + crown) / 2), 'spine_01')
    add('dome_02', at(middle, (base + crown) / 2), at(middle, crown), 'dome_01')
    low = under[np.abs(under[:, 1] - middle) < 0.3 * span]
    add('belly', at(middle, level), at(middle, low[:, 2].min()), 'spine_01')
    for key, j in joints.items():
        s, stems = key.split('_')[1][0], STEMS[key.split('_')[0]]
        parent = 'chest' if key.startswith('front') else 'pelvis'
        for k, stem in enumerate(stems):
            add(f'{stem}_{s}', j['points'][k], j['points'][k + 1], parent if k == 0 else f'{stems[k - 1]}_{s}')
        for k, (_, knuckle, _, tip) in enumerate(j['toes'], 1):
            add(f'toe_{key.split("_")[0]}_{k}_{s}', knuckle, tip, f'{stems[2]}_{s}')

    # the pits: the open ones are parts of the low, the sealed ones come from the plan
    pits = {f'pit_{k:02d}': p for k, p in enumerate(sealed, 1)}
    pits.update({name: None for name in like('pit_')})
    dome_faces = T[part == index['dome']]
    for name, p in pits.items():
        opened = p is None
        if opened:                                                  # the mouth of a bowl: its ring with the dome
            v = np.intersect1d(T[part == index[name]], dome_faces)
            centre = V[v].mean(0)
            normal = np.linalg.svd(V[v] - centre, full_matrices=False)[2][2]
            normal = normal if normal @ (centre - at(middle, base)) > 0 else -normal
            radius = float(np.linalg.norm(V[v] - centre, axis=1).mean())
        else:
            centre, normal, radius = np.array(p['centre'], float), unit(np.array(p['normal'], float)), float(np.mean(p['radius']))
        floor = centre
        if opened:
            deep = (centre - V[np.unique(T[part == index[name]])]) @ normal
            floor = centre - float(np.percentile(deep, 95)) * normal
        add(name, floor, floor + 0.35 * radius * normal, 'dome_01')
        if opened:
            add(f'socket_{name[4:]}', centre, centre + 0.1 * H * normal, 'dome_01', False)
        info['pits'][name] = {'open': opened, 'centre': np.round(centre, 4).tolist(), 'normal': np.round(normal, 4).tolist(), 'radius': round(radius, 4),
                              'depth': round(float((centre - floor) @ normal), 4)}
    add('mouth_socket', (0, lip[1], lip[2]), (0, lip[1] - 0.03 * H, lip[2]), 'head', False)
    add('mount_socket', at(middle, crown), at(middle, crown + 0.05 * H), 'dome_02', False)
    add('position_marker', (0, 0, 0), (0, 0, 0.05 * H), 'root', False)
    info.update(height=H, level=level, open_pits=sum(p['open'] for p in info['pits'].values()), sealed_pits=len(sealed))
    return bones, info, of, like, joints, pits


def weights(V, T, part, names, bones, info, of, like, joints, pits, influences):
    deform = [b['name'] for b in bones if b['deform']]
    col, joint = {n: i for i, n in enumerate(deform)}, {b['name']: b for b in bones}
    seg = lambda b, P: seg_dist(P, np.array(joint[b]['head']), np.array(joint[b]['tail']))
    n, H = len(V), info['height']
    label = np.full(n, col['spine_01'])
    trunk = [col[b] for b in ('pelvis', 'spine_01', 'chest', 'neck')]
    v = of('belly', 'dome', *like('pit_'))
    label[v] = np.array(trunk)[np.argmin(np.stack([np.abs(V[v, 1] - (joint[b]['head'][1] + joint[b]['tail'][1]) / 2) for b in ('pelvis', 'spine_01', 'chest', 'neck')], 1), 1)]
    foot_zone = np.zeros(n)
    for key, j in joints.items():
        end, s = key.split('_')[0], key.split('_')[1][0]
        own = [f'{b}_{s}' for b in STEMS[end]]
        v = of(f'leg_{key}')
        label[v] = np.array([col[b] for b in own[:2]])[np.argmin(np.stack([seg(b, V[v]) for b in own[:2]], 1), 1)]
        v = of(f'foot_{key}', f'sole_{key}')
        label[v] = col[own[2]]
        far, past = [], []
        for _, knuckle, base, tip in j['toes']:
            d = unit(base - knuckle)
            far.append(np.linalg.norm(np.cross(V[v] - knuckle, d), axis=1))
            past.append((V[v] - knuckle) @ d > 0)
        far, past = np.array(far), np.array(past)
        near = far.argmin(0)
        on = past[near, np.arange(len(v))]
        label[v[on]] = np.array([col[f'toe_{end}_{k + 1}_{s}'] for k in range(len(j['toes']))])[near[on]]
        wrist = j['points'][2]
        own_v = of(f'leg_{key}', f'foot_{key}', f'sole_{key}', *like(f'claw_{key}_'))
        foot_zone[own_v] = 1 - ramp(V[own_v, 2], wrist[2] - 0.03 * H, wrist[2] + 0.03 * H)
    stiff = np.full(n, -1)                                              # plates, tusks and claws do not bend
    for bone, own in (('spine_01', ('plate_left', 'plate_left_under', 'plate_right', 'plate_right_under')), ('pelvis', ('plate_rear', 'plate_rear_under')),
                      ('head', ('plate_head', 'plate_head_under', *like('tusk_')))):
        stiff[of(*own)] = col[bone]
    for key, j in joints.items():
        for k, (name, *_rest) in enumerate(j['toes'], 1):
            stiff[of(name)] = col[f'toe_{key.split("_")[0]}_{k}_{key.split("_")[1][0]}']
    held = np.flatnonzero(stiff >= 0)
    label[held] = stiff[held]

    def hold(W):
        W[held] = 0
        W[held, stiff[held]] = 1
        return W
    W0 = np.zeros((n, len(deform)))
    W0[np.arange(n), label] = 1
    wide, narrow = (blend_labels(V, T, W0.copy(), w * H, 10, hold) for w in (LEG, TOE))
    W = foot_zone[:, None] * narrow + (1 - foot_zone[:, None]) * wide
    d1, d2, sag = (col[b] for b in ('dome_01', 'dome_02', 'belly'))

    # what sways takes its share from the trunk under it, more of it the farther from what holds it
    flesh = np.setdiff1d(of('dome', *like('pit_')), held)
    away = cKDTree(V[np.setdiff1d(np.arange(n), of('dome', *like('pit_')))]).query(V[flesh])[0]
    a = ramp(away, 0.0, 0.17 * H)
    split = np.array(joint['dome_02']['head'])[2]
    b = ramp(V[flesh, 2], split - 0.12 * H, split + 0.16 * H)
    held_by = W[np.ix_(flesh, trunk)]
    share = held_by.sum(1) * a
    W[np.ix_(flesh, trunk)] = held_by * (1 - a)[:, None]
    W[flesh, d1] += share * (1 - b)
    W[flesh, d2] += share * b
    skin = np.setdiff1d(of('belly'), held)
    c, half = np.array(joint['belly']['tail']), np.ptp(V[skin][:, :2], axis=0) / 2
    r = np.linalg.norm((V[skin][:, :2] - c[:2]) / half, axis=1)
    w = (1 - ramp(r, 0.15, 0.85)) * (1 - ramp(V[skin, 2], c[2] + 0.02 * H, c[2] + 0.16 * H))
    W[skin] *= (1 - w)[:, None]
    W[skin, sag] += w

    def finish(W):
        W = np.where(W >= np.sort(W, 1)[:, -influences][:, None], W, 0) if W.shape[1] > influences else W
        W = np.where(W > 0.004, W, 0)
        return W / W.sum(1, keepdims=True)
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    A.data[:] = 1
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    turned = {k: v for k, v in poses({b_['name']: b_ for b_ in bones}, info).items() if k != 'pits_swell'}
    tree = {b_['name']: (np.array(b_['head']), np.array(b_['tail']), b_['parent'], b_['deform']) for b_ in bones}
    W, before, after = relax_folds(V, T, A, hold(W), tree, deform, turned, finish, stiff=(stiff >= 0).astype(float), hold=hold)
    info['folds'] = [before, after]

    # a sealed membrane swells from its rim to its middle; the floor of an open pit heaves and its mouth stays on the dome
    carrying, bowls = [*trunk, d1, d2], of(*like('pit_'))
    over, by = np.zeros((n, len(pits))), {b_['name']: b_ for b_ in bones}
    for k, (name, plan) in enumerate(pits.items()):
        p = info['pits'][name]
        centre, normal, radius = np.array(p['centre']), np.array(p['normal']), p['radius']
        v = of(name) if p['open'] else flesh[~np.isin(flesh, bowls)]
        q = V[v] - centre
        deep = -(q @ normal)
        if p['open']:
            ring = V[np.intersect1d(v, of('dome'))]                                  # it is not flat: what is deep near it stays too
            over[v, k] = np.clip(np.minimum(deep / p['depth'], cKDTree(ring).query(V[v])[0] / (0.6 * radius)), 0, 1)
            near = v
        else:
            flat = q + deep[:, None] * normal
            up, sectors = np.array(plan['up'], float), np.array(plan['radius'], float)
            turned_by = (np.arctan2(flat @ up, flat @ np.cross(up, normal)) / (2 * np.pi) + 0.5) * len(sectors) - 0.5
            out = np.linalg.norm(flat, axis=1) / np.interp(turned_by, np.arange(len(sectors)), sectors, period=len(sectors))
            free = np.clip(cKDTree(V[held]).query(V[v])[0] / (0.4 * radius), 0, 1)          # some lie half behind a plate
            over[v, k] = np.where(np.abs(deep) < 0.8 * radius, 1 - ramp(out, 0.1, 0.98), 0) * free
            near = v[over[v, k] > 0]
        if len(near):
            by[name]['parent'] = deform[carrying[int(W[np.ix_(near, carrying)].sum(0).argmax())]]
        if p['open']:
            by[f'socket_{name[4:]}']['parent'] = by[name]['parent']
    over[held] = 0
    over /= np.maximum(over.sum(1), 1)[:, None]
    W = W * (1 - over.sum(1))[:, None]
    W[:, [col[name] for name in pits]] += over
    W = finish(W)
    return deform, W, W.argmax(1)


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mesh')
    p.add_argument('out')
    p.add_argument('--plan', required=True)
    p.add_argument('--influences', type=int, default=8)
    a = p.parse_args()
    z = np.load(a.mesh)
    V, T, part, names = z['V'].astype(float), z['T'].astype(np.int64), z['part'].astype(np.int64), [str(x) for x in z['names']]
    sealed = json.loads(Path(a.plan).read_text(encoding='utf8'))['sealed_pits']
    sealed = [{**p, 'centre': (np.array(p['centre']) + z['move']).tolist()} for p in sealed]
    bones, info, of, like, joints, pits = measure(V, T, part, names, sealed)
    deform, W, label = weights(V, T, part, names, bones, info, of, like, joints, pits, a.influences)
    r, c = np.nonzero(W)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / 'weights.npz', rows=r, cols=c, vals=W[r, c], label=label)
    (out / 'skeleton.json').write_text(json.dumps({'bones': bones, 'bone_count': len(bones), 'deform_bones': deform, 'measurement': info}, indent=1), encoding='utf8')
    print('SKELETON', len(bones), 'bones', len(deform), 'deform', info['sealed_pits'], 'sealed', info['open_pits'], 'open pits', 'folds', info['folds'])


if __name__ == '__main__':
    main()
