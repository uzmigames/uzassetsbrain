"""The rig of a body from its low and the script that measures it, without Blender: the same files as hexapod_, chain_quadruped_, winged_biped_ and tailed_biped_rig_blender.py, and the second step of a
creature (rolls, deform flags). A stage starts it through body_rig_stage.py.

  python Pipeline/rig/body_rig.py --low LOW.uzsource --out DIR [--body hexapod] [--skeleton SKELETON.py] [--plan PLAN.json] [--influences 8] [--rules RULES.json]
         [--chains 6 --chain-bones 8] [--parts PARTS.npz]

--body: whose directions, measuring script and report (BODIES): hexapod (also the dome quadruped, the serpents and the two-legged ones, each with its own --skeleton), chain_quadruped (--chains,
--chain-bones; its ribs become the point attribute `rib_cage`), winged_biped (Z of a wing bone: out of the skin of that wing), tailed_biped (--parts; a low without a part map is taken).
LOW: one mesh <Name>_Low of triangles, metres, Z up, head toward -Y, with the face attribute UV_region and the text part_names: the .uzsource of Pipeline/creature/low_from_packed.py. A .blend is
taken too; Blender then opens it once to write it down. A low has no normals of its own, only smooth faces; corner normals are kept. The low is moved so that the centre of its feet stands on the origin; SKELETON.py (its own process, system python, `mesh.npz OUT_DIR
--influences N [--plan PLAN]`) measures joints and weights; this script gives every bone its rest frame and puts all of it into one document.
Rest frame: Y along the bone, Z as near as possible to a direction. RULES: {"up": [[["root", "foot"], [0, 0, 1]], [[""], [0, -1, 0]]], "deform": ["mane_"]}: the direction of the first entry with a
prefix of the bone's name (a bone that carries its own `up` in skeleton.json keeps that one: cloth, hooks, the edge of a weapon), and the prefixes of bones that count as deforming although they hold no skin of the body (hair, a weapon in the hand). Without RULES: those of the body.
Writes DIR/rig.uzsource, DIR/rig.blend (export.blend of UzToolbox), DIR/rig-report.json and DIR/work/ (mesh.npz, skeleton.json, weights.npz). What no body can have is refused: a parent that is
missing or comes later, a name twice, a bone without length, a vertex without weight. Limits and measures: Docs/analysis/blender-free/12-rigs.md."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

sys.path.insert(0, str(HERE))
from winged_biped_pose import Rig as Wings  # noqa: E402

LIMB = ('coxa_', 'femur_', 'tibia_', 'claw_', 'jaw_', 'upperarm_', 'forearm_', 'thigh_', 'shin_', 'dome_', 'belly')
LEG = ('thigh_', 'shin_', 'hock_', 'foot_', 'toe')
CHAINED = ('scapula', 'upperarm', 'forearm', 'wrist', 'hand', 'toe_', 'thigh', 'shin', 'hock', 'foot', 'chain_')
WING = ('clavicle_', 'upperarm_', 'forearm_', 'hand_', 'strut', 'web')


def forward(stems):
    """Z to the front on these bones, up on all others."""
    return {'up': [[stems, (0, -1, 0)], [('',), (0, 0, 1)]], 'deform': []}


RULES = forward(LIMB)
# per body: its measuring script, its directions, whether the low must carry a part map, and what mesh.npz holds beside points and triangles
BODIES = {'hexapod': ('hexapod_skeleton.py', RULES, True, ('part', 'names', 'move')), 'chain_quadruped': ('chain_quadruped_skeleton.py', forward(CHAINED), False, ('rigid',)),
          'winged_biped': ('winged_biped_skeleton.py', forward(LEG), True, ('part', 'names')), 'tailed_biped': ('tailed_biped_skeleton.py', forward(LEG), False, ())}
CHAIN_MEASURES = ('chain_cut_z', 'mean_edge_m', 'blend_width_m', 'folds', 'mouth_z', 'chains', 'legs', 'plan_joints', 'ratios')


class Refused(Exception):
    pass


def on_faces(low, name):
    return next((np.asarray(a['values'], np.int32) for a in low.get('attributes', ()) if a['name'] == name and a['domain'] == 'face'), None)


def the_low(scene, mapped=True):
    """The one mesh of the document, its triangles, the part of each and the names of the parts (None, None where a body needs no part map and has none)."""
    if len(scene['meshes']) != 1 or not scene['meshes'][0].get('node', scene['meshes'][0]['name']).endswith('_Low'):
        raise Refused(f"the low must hold one mesh named <Name>_Low, found {[m.get('node', m['name']) for m in scene['meshes']]}")
    low = scene['meshes'][0]
    part, names = on_faces(low, 'UV_region'), low.get('properties', {}).get('part_names')
    if mapped and (part is None or names is None):
        raise Refused('the low carries no part map (face attribute UV_region, text part_names)')
    if (low.get('face_sizes', np.array([3])) != 3).any():
        raise Refused('the low must be triangles')
    return low, np.asarray(low['corners'], np.int32).reshape(-1, 3), part, json.loads(names) if names else None


def over_the_origin(V):
    """What moves the centre of the feet onto the origin and the lowest point onto the ground."""
    feet = V[V[:, 2] < V[:, 2].min() + .04 * np.ptp(V[:, 2])]
    return -np.array([(feet[:, 0].min() + feet[:, 0].max()) / 2, (feet[:, 1].min() + feet[:, 1].max()) / 2, V[:, 2].min()])


def rigid_points(low, T, plan):
    """The points of the faces that the region ID paints as bone, {} where the plan names no `rigid_layers`; and those layers."""
    layers = json.loads(Path(plan).read_text(encoding='utf8')).get('rigid_layers') if plan else None
    if not layers:
        return {}, layers
    value = on_faces(low, 'id_layer')
    if value is None:
        raise Refused('the plan names rigid_layers and the low has no face layer id_layer')
    rigid = np.zeros(len(low['positions']), bool)
    rigid[T[np.isin(value, layers)]] = True
    return {'rigid': rigid}, layers


def lengthened(bones, least):
    """The bones, those shorter than `least` standing up with that length; and the names of these."""
    short = [b['name'] for b in bones if np.linalg.norm(np.subtract(b['tail'], b['head'])) < least]
    return [{**b, 'tail': [b['head'][0], b['head'][1], b['head'][2] + least]} if b['name'] in short else b for b in bones], short


def wing_directions(measured):
    """The rules of the bones of both wings: Z out of the back of the skin of that wing."""
    plane = Wings(measured).plane
    return [[(b['name'],), plane[b['name'][-1]][2]] for b in measured['bones'] if b['name'].startswith(WING)]


def shortest_turn(y):
    """The frame of the shortest turn that takes world Y to `y`; a half turn about Z for the opposite."""
    if y[1] < -1 + 3.1e-8:
        return np.diag([-1., -1, 1])
    x, _, z = np.cross([0, 1, 0], y)
    k = np.array([[0, -z, 0], [z, 0, -x], [0, x, 0]])
    return np.eye(3) + k + k @ k / (1 + y[1])


def rest_frame(name, head, tail, up):
    """(4 x 4 bone to world, length): Y from head to tail, Z the part of `up` square to it. A bone that runs along `up` itself (sockets, markers, the top of a sac) has no such part: it gets the frame
    that the old builders gave it, the shortest turn from world Y. Seen on Blender from outside, with the angle where it changes, 0.0005 to 0.0006 (rig_along_blender.py, 12-rigs.md)."""
    way = np.subtract(tail, head).astype(float)
    length = float(np.linalg.norm(way))
    if not length > 1e-6:
        raise Refused(f'{name}: a bone without length')
    y = way / length
    z = np.asarray(up, float) / np.linalg.norm(up)
    z = z - (z @ y) * y
    m = np.eye(4)
    m[:3, 3] = head
    if np.linalg.norm(z) < 5.5e-4:
        m[:3, :3] = shortest_turn(y)
    else:
        z /= np.linalg.norm(z)
        m[:3, :3] = np.stack([np.cross(y, z), y, z], 1)
    return m, length


def skeleton(bones, rules):
    """`bones` and `rest` of the document. The order is that of Blender: a bone, then all that hangs on it, before the next one beside it. In any other order the .blend of export.blend opens with its
    bones right at rest and wrong as soon as Blender poses them (12-rigs.md)."""
    below, known = {}, set()
    for b in bones:
        if b['name'] in known:
            raise Refused(f"{b['name']}: two bones of this name")
        if b['parent'] and b['parent'] not in known:
            raise Refused(f"{b['name']}: its parent {b['parent']} is missing or comes after it")
        known.add(b['name'])
        below.setdefault(b['parent'] or None, []).append(b)
    queue, ordered = below.get(None, [])[::-1], []
    while queue:
        ordered.append(queue.pop())
        queue += below.get(ordered[-1]['name'], [])[::-1]
    at, out, rest = {}, [], []
    for b in ordered:
        name, parent = b['name'], b['parent']
        up = b.get('up') or next((way for stems, way in rules['up'] if name.startswith(tuple(stems))), None)
        if up is None:
            raise Refused(f'{name}: no direction for its Z in the rules')
        m, length = rest_frame(name, b['head'], b['tail'], up)
        at[name] = len(out)
        out.append({'name': name, 'parent': at[parent] if parent else -1, 'deform': bool(b['deform']) or name.startswith(tuple(rules.get('deform', ()))), 'length': length})
        rest.append(m)
    return out, np.array(rest)


def skin(weights, groups, bones, count):
    """`skin` of the document: the weights as they were measured, vertex by vertex."""
    rows, cols, vals = (np.asarray(weights[k]) for k in ('rows', 'cols', 'vals'))
    at = {b['name']: i for i, b in enumerate(bones)}
    missing = [g for g in groups if g not in at]
    if missing:
        raise Refused(f'weights for bones that are not in the skeleton: {missing}')
    if len(rows) and (rows.min() < 0 or rows.max() >= count or cols.min() < 0 or cols.max() >= len(groups)) or not np.isfinite(vals).all():
        raise Refused('a weight of a vertex or a bone that does not exist, or one that is no number')
    held = vals > 0
    rows, cols, vals = rows[held], cols[held], vals[held]
    if len(np.unique(rows * len(groups) + cols)) != len(rows):
        raise Refused('two weights of one bone on one vertex')
    bare = np.flatnonzero(np.bincount(rows, vals, count) < .99)
    if len(bare):
        raise Refused(f'{len(bare)} vertices without their weight, the first ones {bare[:8].tolist()}')
    order = np.lexsort((cols, rows))
    return {'offsets': np.r_[0, np.cumsum(np.bincount(rows, minlength=count))].astype(np.uint32), 'bones': np.array([at[g] for g in groups], np.uint32)[cols[order]], 'weights': vals[order].astype(np.float64)}


def measure(script, work, influences, plan, more=()):
    """The joints and the weights, by the script of the body."""
    run = subprocess.run([sys.executable, str(HERE / script), str(work / 'mesh.npz'), str(work), '--influences', str(influences), *(['--plan', str(plan)] if plan else []), *map(str, more)],
                         capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=fbx.QUIET)
    if run.returncode or not (work / 'skeleton.json').is_file():
        raise Refused('skeleton measurement failed: ' + (run.stdout + run.stderr)[-1500:])
    with np.load(work / 'weights.npz') as z:
        return json.loads((work / 'skeleton.json').read_text(encoding='utf8')), dict(z)


def build(low_path, out, script=None, plan=None, influences=8, rules=None, body='hexapod', chains=6, chain_bones=8, parts=None):
    """Writes the files of the rig into `out`; the report."""
    own_script, own_rules, mapped, kept = BODIES[body]
    script, rules, chained = script or own_script, rules or own_rules, body == 'chain_quadruped'
    more = ['--chains', chains, '--chain-bones', chain_bones] if chained else ['--parts', parts] if parts else []
    out = Path(out).resolve()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    blend = out / 'rig.blend'
    if blend.exists():
        raise Refused(f'{blend} exists; nothing is overwritten')
    with toolbox.working(blend) as scratch:
        scene = fbx.load(low_path, scratch)
        scene.pop('not_carried', None)
        low, T, part, names = the_low(scene, mapped)
        low.pop('vertex_normals', None)                                                # those of a smooth mesh, worked out by Blender: written as normals of its own they would be up to 6 degrees off
        V = np.asarray(low['positions'], np.float32).astype(np.float64)               # as exact as a .blend keeps them, so both ways measure the same body
        height, move = float(np.ptp(V[:, 2])), over_the_origin(V)
        V += move
        rigid, layers = rigid_points(low, T, plan) if chained else ({}, None)
        said = {'part': part, 'names': np.array(names), 'move': move, **rigid}
        np.savez(work / 'mesh.npz', V=V, T=T, **{k: said[k] for k in kept if k in said})
        measured, weights = measure(script, work, influences, plan, more)
        low['positions'] = V
        bones, short = lengthened(measured['bones'], .005 * height) if chained else (measured['bones'], [])
        if body == 'winged_biped':
            rules = {**rules, 'up': wing_directions(measured) + rules['up']}
        scene['bones'], scene['rest'] = skeleton(bones, rules)
        low['skin'] = skin(weights, measured['deform_bones'], scene['bones'], len(V))
        if chained and len(weights['ribs']):                                          # the animation tools keep the legs out of the rib cage
            cage = np.zeros(len(V), np.uint8)
            cage[weights['ribs']] = 1
            low['attributes'] = [*low.get('attributes', ()), {'name': 'rib_cage', 'domain': 'vertex', 'values': cage}]
        scene['clips'], scene['name'] = [], low.get('node', low['name']).removesuffix('_Low')
        uzsource.write(out / 'rig.uzsource', scene)
        made, _ = toolbox.call('export.blend', scratch, scene['name'] + '.blend', '--armature', input=scene)
        os.replace(made, blend)
    groups, rows = measured['deform_bones'], weights['rows']
    used = np.bincount(weights['cols'], minlength=len(groups))
    report = {'low': str(low_path), 'object': low.get('node', low['name']), 'vertices': len(V), 'triangles': len(T), 'height_m': round(height, 4), 'ground_translation_m': [round(float(c), 5) for c in move],
              'bone_count': measured['bone_count'], 'deform_bone_count': len(groups), 'deform_bones_without_vertices': [g for g, k in zip(groups, used) if not k], 'unweighted_vertices': 0,
              'max_influences': int(np.bincount(rows, minlength=len(V)).max()), 'influence_limit': influences, 'measurement': measured.get('measurement'),
              'bones': {b['name']: {k: b[k] for k in ('head', 'tail', 'parent', 'deform')} for b in measured['bones']}}
    if chained:
        del report['deform_bones_without_vertices']
        report.update(deform_share=round(len(groups) / measured['bone_count'], 4), short_bones_lengthened=short, chain_count=chains, chain_bones=chain_bones, plan=str(plan) if plan else None,
                      rigid={'layers': layers, **measured['rigid']}, measurement={k: measured[k] for k in CHAIN_MEASURES})
    if body == 'tailed_biped':
        report['plan_joints'] = measured['plan_joints']
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--low', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--body', choices=BODIES, default='hexapod')
    p.add_argument('--skeleton')
    p.add_argument('--plan')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--rules')
    p.add_argument('--chains', type=int, default=6)
    p.add_argument('--chain-bones', type=int, default=8)
    p.add_argument('--parts')
    a = p.parse_args()
    try:
        report = build(a.low, a.out, a.skeleton, a.plan, a.influences, json.loads(Path(a.rules).read_text(encoding='utf8')) if a.rules else None, a.body, a.chains, a.chain_bones, a.parts)
    except Refused as why:
        raise SystemExit(f'RIG refused: {why}')
    print('RIG', json.dumps({k: report[k] for k in ('bone_count', 'deform_bone_count', 'vertices', 'unweighted_vertices', 'max_influences', 'deform_bones_without_vertices') if k in report}))


if __name__ == '__main__':
    main()
