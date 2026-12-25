"""Ragdoll bodies of a creature rig: one capsule per main bone fitted to the skinned mesh, limited joints, no overlap
between bodies that are not joined. Our own standard;
the engine side (Unreal: Pipeline/engine/ue_ragdoll.py) builds the physics asset from the JSON this writes.

  python Pipeline/engine/ragdoll_bodies.py --rig RIG.blend --out bodies.json      (dumps the rig through Blender)
  python Pipeline/engine/ragdoll_bodies.py --dump DIR --out bodies.json           (rig.npz + bones.json already dumped)

Bodies: the trunk (pelvis, spine, chest, neck, head), the four legs from the upper bone to the toes (the toes give the paw its ground contact), every bone of every
appendage chain. A hexapod (Pipeline/rig/hexapod_skeleton.py) has the trunk, the pressure sac and coxa, femur, tibia and
claw of its six legs. A biped with wings or a tail (Pipeline/rig/winged_biped_skeleton.py) has every neck and tail bone, its
barb, the leg down to the foot, and a wing of upper arm, forearm, hand and struts; the membrane bones between the struts
follow the hand. The toes are more capsules (`more`) of the foot's own body: as bodies of their own, light and on short
hinges, they shook on the floor at 30 to 70 cm/s for good and the ragdoll never slept. A bone without a body (root, jaw, scapula) follows the body of its nearest ancestor.
A legless ringed body (Pipeline/rig/serpent_skeleton.py) has every ring, the head and the tail; the hooks and the jaw follow
the tail and the head. A ring is wider than it is long: its capsule may be, and rings up to four joints apart may overlap
(their pairs go to disable_collision), because shrinking them apart would leave a wire inside a fat body.
A legless body that stands on rows of rib hooks (Pipeline/rig/hooked_serpent_skeleton.py) has every body bone, the head, the
mandibles and the tail; each hook is one more capsule (`more`) of the body bone that carries it. Not a body of its own: light bodies on
short joints are what shook on the winged biped, and here there would be 55. Not left out either: the body's capsules end 10 cm above the hook
tips, so the dead body would lie that deep in the floor; on its hooks it lies 4 cm above it, as it lives. Its joints bend sideways
as far as rig-report.json beside the rig says (measurement.bend_limit_deg: further, and two hooks meet).
A head that is mostly mouth (jaw muscles, bones masseter_*: Pipeline/rig/tailed_biped_skeleton.py) gives the jaw a body of its
own on a hinge that shuts and opens a little, and skull and jaw one more capsule on each side: with one capsule along the
skull the dead head lay with its jaw 15 cm inside the floor.
A creature under a dome (Pipeline/rig/dome_quadruped_skeleton.py): the trunk's capsules end up to 1 m inside the dome, so the
dead body would sink that deep in the floor. The body that carries dome_01 gets a shell of balls (`more`) that touch the
skin of the trunk from inside, and the weight of half a ball of flesh; no joint of its own, as with the hooks. Its flat head
gets the two flanks too, and the toes of its four feet are capsules of the hand and the foot. Its joints have their own limits
(UNDER_DOME, UNDER_DOME_HINGE): the trunk hardly bends, because the dome is one shell and its skin tore over a bent chest, and
the legs go as far as the dead legs of the baked falls (dome_quadruped_clips.py, DEAD_*): with a knee that opened 10 degrees the
dead body crouched. It comes to rest on its belly; no side of that shape is a place to lie on.
Capsule: along the bone from its head to its tail; radius = the median distance of the bone's own vertices (strongest
weight) to that segment, so the capsule sits inside the skin; a paw never reaches below its sole. A sac (BAGS) is a ball
about its centre, the tail of its bone, with the skin of all the bones under it; it never shrinks to clear a leg, the pair
goes to disable_collision. Two bodies more than
two joints apart never overlap: both radii shrink until they clear (never below MIN_SHARE of the fitted radius); every
pair still touching that is not a joint (grandparent pairs in the trunk, for one) is listed in disable_collision.
Joint limits (swing1, swing2, twist in degrees) by bone class, measured as rest-relative ranges a living animal of
that build reaches, written by us: LIMITS. Leg joints are hinges (HINGE): their bend axis is the cross product of the
parent and child directions at rest (rotating the child about it bends the joint further), a straight joint takes its
parent's axis, and the joint gets a wide flexion and a small extension about that axis.
Coordinates: metres, the rig's world rest space (Blender, creature toward -Y, up +Z)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TRUNK = ('pelvis', 'spine_01', 'spine_02', 'chest', 'neck', 'head')
HEX_LEGS = ('coxa', 'femur', 'tibia', 'claw')     # <part>_<front|middle|rear>_<l|r>
BAGS = ('sac',)
LEG_BONES = ('upperarm', 'forearm', 'wrist', 'hand', 'toe_front', 'thigh', 'shin', 'hock', 'foot', 'toe_back')
WING = ('upperarm', 'forearm', 'hand')             # with struts beside them these are a wing, not a foreleg
LIMITS = {'pelvis': None, 'spine': (20, 20, 10), 'chest': (20, 20, 10), 'neck': (35, 35, 15), 'head': (30, 30, 15),
          'upperarm': (25, 25, 10), 'thigh': (25, 25, 10), 'forearm': (8, 8, 5), 'shin': (8, 8, 5),
          'wrist': (8, 8, 5), 'hock': (8, 8, 5), 'hand': (10, 10, 5), 'foot': (10, 10, 5),
          'toe_front': (8, 8, 5), 'toe_back': (8, 8, 5), 'chain': (35, 35, 10),
          'barb': (20, 20, 10), 'jaw': (3, 3, 3),
          'wing_upperarm': (35, 60, 20), 'wing_forearm': (12, 12, 10), 'wing_hand': (12, 12, 10), 'strut': (14, 14, 6),
          'ring': (24, 24, 12),                       # the joint limit of the baked falls (serpent_clips.Body.LIMIT)
          'mandible': (9, 13, 5),                     # as far as the ROM pose gape opens the two joints
          'coxa': (8, 8, 8), 'femur': (8, 8, 20), 'tibia': (5, 5, 5), 'claw': (5, 5, 5), 'sac': (12, 12, 6)}
# leg joints are hinges: (extension, flexion) in degrees from the rest pose about the joint's bend axis; the LIMITS of
# these classes are the side swing and the twist. Symmetric limits let a leg lock as a column at its limits, and the
# dead body stood crouched like a table; a knee folds far one way and barely the other.
HINGE = {'thigh': (45, 45), 'upperarm': (45, 45), 'shin': (10, 90), 'forearm': (10, 90), 'hock': (10, 70),
         'wrist': (10, 90), 'foot': (30, 50), 'hand': (30, 50), 'toe_back': (30, 45), 'toe_front': (30, 45),
         'wing_forearm': (15, 70), 'wing_hand': (15, 45),
         'jaw': (14, 10),                                # shuts 14 (the teeth meet at 16), opens 10 more
         'coxa': (20, 20), 'femur': (55, 50), 'tibia': (32, 85), 'claw': (28, 52)}
UNDER_DOME = {'spine': (4, 4, 3), 'chest': (4, 4, 3), 'neck': (10, 8, 5), 'head': (12, 8, 6), 'upperarm': (38, 38, 26), 'thigh': (38, 38, 26),
              'forearm': (6, 6, 6), 'shin': (6, 6, 6), 'hand': (22, 22, 24), 'foot': (22, 22, 24)}
UNDER_DOME_HINGE = {'upperarm': (46, 46), 'thigh': (46, 46), 'forearm': (42, 48), 'shin': (42, 48), 'hand': (46, 50), 'foot': (46, 50)}
MIN_BEND_DEG = 5.0
BIPED = re.compile(r'(neck|tail)_\d+|barb|strut\d_\d+_[lr]')
MOUTH = 'masseter'
TOE = re.compile(r'toe(\d_\d+|_(front|rear)_\d)_[lr]')
DOME = 'dome_01'
DOME_BALL = 0.6                                  # radius of a ball of the shell, share of the distance from the dome's middle to the skin
RING = re.compile(r'body_\d+|tail')               # a serpent: its tail is one bone without a number
RING_REACH = 4                                   # joints
HOOK = re.compile(r'hook_\d+_[lr]')
ROOFED = (18, 6)                                 # up/down (the ROM pose raised bends a joint 17.8) and twist of a body with bend limits
DENSITY = 1000.0      # kg/m3, flesh is about water
MAX_MASS_RATIO = 8.0  # heavier to lighter body across one joint. At 336:1 (a tentacle root on the spine) the solver
                      # overshot and kicked: the resting ragdoll hopped and its wrists (32:1) broke their limits
                      #
# a biped falls onto its folded legs. With the ground's full friction the feet and wings stuck where they landed, the rump
# stayed 45 cm up and the tail sank in a standing hoop for ten seconds; same cure as in the baked falls
LIMB_FRICTION = 0.2
TAIL_DAMPING = 1.0
MIN_SHARE = 0.45
SOLE_GAP = 0.005


def body_bones(names):
    mouth = any(n.startswith(MOUTH) for n in names)
    return [n for n in names if n in TRUNK or (mouth and n == 'jaw') or n in BAGS or n.split('_')[0] in HEX_LEGS or n.rsplit('_', 1)[0] in LEG_BONES
            or (n.startswith('chain_') and n[-2:].isdigit()) or BIPED.fullmatch(n) or RING.fullmatch(n) or n.startswith('mandible_')]


def limit_class(name, winged=False):
    stem = name.rsplit('_', 1)[0]
    if RING.fullmatch(name):
        return 'ring'
    if BIPED.fullmatch(name):
        kind = name.split('_')[0].rstrip('0123456789')
        return 'chain' if kind == 'tail' else kind
    if winged and stem in WING:
        return 'wing_' + stem
    if name.startswith('chain_'):
        return 'chain'
    if name in ('spine_01', 'spine_02'):
        return 'spine'
    if name.split('_')[0] in (*HEX_LEGS, 'mandible'):
        return name.split('_')[0]
    return name if name in LIMITS else stem


def segment_distance(p, a, b):
    """Distance of points p (n, 3) to the segment a-b."""
    d = b - a
    t = np.clip(((p - a) @ d) / max(float(d @ d), 1e-12), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * d), axis=1)


def segments_distance(a0, a1, b0, b1, samples=24):
    """Closest distance between two segments (sampled on the first, exact on the second)."""
    t = np.linspace(0, 1, samples)[:, None]
    return float(segment_distance(a0 + t * (a1 - a0), b0, b1).min())


def lineage(bones, name):
    """The bone and its ancestors, nearest first."""
    while name:
        yield name
        name = bones[name]['parent']


def fit(bones, V, owner, names, bend=()):
    """bones: {name: {'head','tail','parent'}}; V vertices (n, 3); owner: strongest bone index per vertex; bend: {bone: degrees
    its joint may bend sideways}, measured by the rig."""
    index = {n: i for i, n in enumerate(names)}
    chosen = body_bones(names)
    winged = any(n.startswith('strut') for n in names)
    biped = any(BIPED.fullmatch(n) for n in names)
    limits, hinges = ({**LIMITS, **UNDER_DOME}, {**HINGE, **UNDER_DOME_HINGE}) if DOME in names else (LIMITS, HINGE)
    sole = float(V[:, 2].min())
    out = {}
    carrier = np.array([next((index[u] for u in lineage(bones, n) if u in BAGS), i) for i, n in enumerate(names)])
    owner = carrier[owner]                                       # the skin of a sac's own bones belongs to the sac

    def capsule(n):
        a, b = np.array(bones[n]['head'], float), np.array(bones[n]['tail'], float)
        mine = V[owner == index[n]]
        if n in BAGS:
            a = b + 0.02 * (a - b) / np.linalg.norm(a - b)
        length = float(np.linalg.norm(b - a))
        r = float(np.median(segment_distance(mine, a, b))) if len(mine) >= 8 else 0.25 * length
        if n not in BAGS:
            r = min(max(r, 0.08 * length), 2.5 * length if RING.fullmatch(n) else 0.6 * length if n not in TRUNK else 1.2 * length)
        if HOOK.fullmatch(n) or n.startswith('mandible_'):       # it stands on its tip: the capsule ends a radius above the ground
            b = a + (b - a) * min(1.0, (a[2] - sole - SOLE_GAP - r) / max(a[2] - b[2], 1e-9))
        low = min(a[2], b[2]) - r                                # a paw rests on its sole, never below it
        if low < sole + SOLE_GAP:
            r = max(min(a[2], b[2]) - sole - SOLE_GAP, 0.004)
        return a, b, r

    def flanks(n):
        """Two capsules along the left and the right half of a wide bone, from the middle of its near end to the middle of its far end."""
        a, d = np.array(bones[n]['head'], float), np.subtract(bones[n]['tail'], bones[n]['head'])
        for side in (1, -1):
            mine = V[(owner == index[n]) & (side * V[:, 0] > 0)]
            t = mine @ d
            u, v = (mine[pick].mean(0) for pick in (t < np.quantile(t, 0.35), t > np.quantile(t, 0.65)))
            yield u, v, float(np.quantile(segment_distance(mine, u, v), 0.7))    # a flat jaw lies on its underside

    def shell():
        """Balls inside the skin of the trunk: two rounds of eight and one on top, as seen from the middle of the dome's floor."""
        limbs = [i for i, n in enumerate(names) if any(u in ('neck', 'head') or u.rsplit('_', 1)[0] in LEG_BONES for u in lineage(bones, n))]
        skin, middle = V[~np.isin(owner, limbs)], np.array(bones[DOME]['head'], float)
        out_ = skin - middle
        far = np.linalg.norm(out_, axis=1)
        for up, turns in ((15, np.arange(8)), (45, np.arange(8) + 0.5), (90, [0])):
            for t in np.radians(45) * np.array(turns):
                way = np.array([np.cos(np.radians(up)) * np.sin(t), np.cos(np.radians(up)) * np.cos(t), np.sin(np.radians(up))])
                near = far[out_ @ way > np.cos(np.radians(14)) * far]
                if len(near):
                    reach = float(np.median(near))
                    ball = middle + (1 - DOME_BALL) * reach * way
                    yield reach, ball, min(DOME_BALL * reach, ball[2] - float(skin[:, 2].min()))

    for n in chosen:
        a, b, r = capsule(n)
        wide = list(flanks(n)) if n in ('head', 'jaw') and ('jaw' in chosen or 'mandible_01_l' in chosen or (DOME in names and n == 'head')) else []
        r = min([r, *(q for _, _, q in wide)])                   # between its flanks, never out through the chin
        toes = [t for t in names if TOE.fullmatch(t) and n in lineage(bones, t)] if n.startswith(('foot', 'hand')) else [h for h in names if HOOK.fullmatch(h) and bones[h]['parent'] == n]
        parent = bones[n]['parent']
        while parent and parent not in chosen:
            parent = bones[parent]['parent']
        cls = limit_class(n, winged)
        out[n] = {**({'origin': np.round(bones[n]['head'], 5).tolist()} if n in BAGS else {}),
                  **({'more': [{'head': u.round(5).tolist(), 'tail': v.round(5).tolist(), 'radius': round(q, 5)} for u, v, q in [*map(capsule, toes), *wide]]} if toes or wide else {}),
                  'head': a.round(5).tolist(), 'tail': b.round(5).tolist(), 'radius': round(r, 5), 'fitted_radius': round(r, 5),
                  'parent': parent, 'class': cls, 'limits': (ROOFED[0], bend[n], ROOFED[1]) if n in bend else limits.get(cls),
                  **({'friction': LIMB_FRICTION} if (biped or DOME in names) and n not in TRUNK and n != 'jaw' else {}),
                  **({'angular_damping': TAIL_DAMPING} if n.startswith('tail_') else {})}
    domed = next((u for u in lineage(bones, DOME) if u in out), None) if DOME in names else None
    if domed:
        balls = list(shell())
        out[domed]['more'] = [{'head': (c - (0, 0, 0.01)).round(5).tolist(), 'tail': (c + (0, 0, 0.01)).round(5).tolist(), 'radius': round(r, 5)} for _, c, r in balls]
    for n, b in out.items():
        b['volume_mass_kg'] = b['mass_kg'] = DENSITY * 2 / 3 * np.pi * float(np.mean([k[0] for k in balls])) ** 3 if n == domed else sum(DENSITY * np.pi * c['radius'] ** 2 * (float(np.linalg.norm(np.subtract(c['tail'], c['head']))) + 4.0 / 3.0 * c['radius'])
                                                 for c in (b, *(b.get('more', ()) if n in ('head', 'jaw') else ())))
    for up, b in [(True, b) for b in reversed(out.values())] + [(False, b) for b in out.values()]:    # the light one is raised: a thin neck
        if b['parent']:                                                                              # under a heavy head, then the limbs
            low, high = (out[b['parent']], b) if up else (b, out[b['parent']])
            low['mass_kg'] = max(low['mass_kg'], high['mass_kg'] / MAX_MASS_RATIO)
    for n, b in out.items():
        b['volume_mass_kg'], b['mass_kg'] = round(b['volume_mass_kg'], 4), round(b['mass_kg'], 4)
    for n, b in out.items():                                    # parents come first: a straight joint borrows its axis
        if b['class'] not in hinges:
            continue
        p = out[b['parent']]
        pd, cd = np.subtract(p['tail'], p['head']), np.subtract(b['tail'], b['head'])
        axis = np.cross(pd / np.linalg.norm(pd), cd / np.linalg.norm(cd))
        if np.degrees(np.arcsin(min(np.linalg.norm(axis), 1.0))) < MIN_BEND_DEG and p.get('hinge'):
            axis = np.array(p['hinge']['axis'])
        extend, flex = hinges[b['class']]
        b['hinge'] = {'axis': (axis / np.linalg.norm(axis)).round(5).tolist(), 'extend': extend, 'flex': flex}
    # bodies more than two joints apart never overlap; closer ones may, and their collision is disabled
    def up(x, k):
        for _ in range(k):
            x = out[x]['parent'] if x else None
        return x
    def joined(x, y):
        near = range(1, 1 + (RING_REACH if any(RING.fullmatch(n) for n in (x, y)) else 2))
        side = range(1, RING_REACH)                             # two rings on both sides of the one that hangs from the root
        return y in [up(x, k) for k in near] or x in [up(y, k) for k in near] or (
            all(RING.fullmatch(n) or n == 'head' for n in (x, y)) and any(up(x, k) and up(x, k) == up(y, j) for k in side for j in side if k + j <= RING_REACH))
    touching = []
    names_ = list(out)
    for _ in range(12):
        changed = False
        for i, x in enumerate(names_):
            for y in names_[i + 1:]:
                if joined(x, y) or x in BAGS or y in BAGS:
                    continue
                X, Y = out[x], out[y]
                gap = segments_distance(*(np.array(X[k]) for k in ('head', 'tail')), *(np.array(Y[k]) for k in ('head', 'tail')))
                over = X['radius'] + Y['radius'] - gap
                if over <= 1e-4:
                    continue
                for B in (X, Y):
                    share = B['radius'] / (X['radius'] + Y['radius'])
                    B['radius'] = round(max(B['radius'] - over * share - 1e-4, MIN_SHARE * B['fitted_radius']), 5)
                changed = True
        if not changed:
            break
    shapes = lambda n: (out[n], *(out[n].get('more', ()) if RING.fullmatch(n) or n == domed else ()))       # a ring with its hooks, the dome
    for i, x in enumerate(names_):
        for y in names_[i + 1:]:
            if out[x]['parent'] == y or out[y]['parent'] == x:
                continue                                       # a joint disables its own pair
            if any(X['radius'] + Y['radius'] - segments_distance(*(np.array(X[k]) for k in ('head', 'tail')), *(np.array(Y[k]) for k in ('head', 'tail'))) > 1e-4
                   for X in shapes(x) for Y in shapes(y)):
                touching.append([x, y])
    return {'schema': 'ragdoll-bodies-v1', 'units': 'm', 'space': 'rig world rest (Blender, -Y forward, +Z up)',
            'sole_z': round(sole, 5), 'bodies': out, 'disable_collision': touching}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--rig', help='rig.blend (dumped through Blender into the out folder)')
    src.add_argument('--dump', help='folder holding rig.npz and bones.json')
    p.add_argument('--out', required=True)
    a = p.parse_args(argv)
    out = Path(a.out).resolve()
    work = Path(a.dump) if a.dump else out.parent / 'ragdoll-dump'
    if a.rig:
        sys.path.insert(0, str(HERE.parent / 'rig'))
        import rig_stage as common  # noqa: E402
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, HERE.parent / 'rig' / 'chain_quadruped_anim_blender.py',
                       ['dump', '--rig', Path(a.rig).resolve(), '--out', work], work / 'dump.log', 10)
    with np.load(work / 'rig.npz') as d:
        V, rows, cols, vals, groups = d['V'], d['rows'], d['cols'], d['vals'], [str(g) for g in d['groups']]
    bones = json.loads((work / 'bones.json').read_text(encoding='utf8'))
    names = list(bones)
    from scipy.sparse import csr_matrix
    idx = {n: i for i, n in enumerate(names)}
    W = csr_matrix((vals, (rows, np.array([idx[g] for g in groups])[cols])), shape=(len(V), len(names)))
    owner = np.asarray(W.argmax(1)).ravel()
    report = (Path(a.rig).parent if a.rig else work) / 'rig-report.json'
    measured = json.loads(report.read_text(encoding='utf8')).get('measurement') if report.is_file() else None
    result = fit(bones, np.asarray(V, float), owner, names, (measured or {}).get('bend_limit_deg', {}))
    out.write_text(json.dumps(result, indent=1), encoding='utf8')
    b = result['bodies']
    print(json.dumps({'bodies': len(b), 'still_touching': len(result['disable_collision']),
                      'radius_cm': {k: round(v['radius'] * 100, 1) for k, v in b.items() if not k.startswith('chain_')}}))


if __name__ == '__main__':
    main()
