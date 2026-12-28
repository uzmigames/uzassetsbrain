"""What the engine check compares Unreal with, read from scene documents (.uzsource).

  python Pipeline/engine/engine_samples.py source --config CONFIG.json                              the rig source checked, its rest mesh as FBX, skm_rest.json, source-receipt.json
  python Pipeline/engine/engine_samples.py rom --rig RIG.uzsource --out PAYLOAD.json --pose-set SET    the bones in the poses of the rig stage (rom_contract.POSE_SETS)
  python Pipeline/engine/engine_samples.py clips --clips SET.json --out PAYLOAD.json                 the bones on the sampled frames of every clip

engine_check.py starts it: the rig of body_rig.py, the animations.uzsource of body_clips.py, or what it wrote down itself from an older .blend (`source_document` of the config).
SET.json: the record of clip_contract.load_clips with `document` and `document_sha256`. The set humanoid is not here: its poses were made by a rig tool in Blender that no live body uses.
Limits and measures: Docs/analysis/blender-free/13-clips.md."""
import argparse
import importlib
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'Pipeline/rig'), str(ROOT / 'Pipeline/scene')]
import body_clips  # noqa: E402
import body_rom  # noqa: E402
import fbx  # noqa: E402
import uzsource  # noqa: E402
from Pipeline.engine.clip_contract import PAYLOAD, contact_clips, sample_frames, sha, tile_frames  # noqa: E402
from Pipeline.engine.rom_contract import POSE_SETS, rigid  # noqa: E402

REPORTED = ('knuckle_walker', 'heavy_biped', 'hoofed_quadruped')      # their turns are rom_turns of the rig-report.json beside the rig
MEASURED = ('dome_quadruped', 'hooked_serpent')                       # their poses also take the measurement of that report
STAGES = {'quadruped': 'chain_quadruped_rig_stage'}


class Refused(Exception):
    pass


def require(right, message):
    if not right:
        raise Refused(message)


def opened(path):
    """The document and its one skinned mesh; a weapon shown in the hand is a piece of its own."""
    path = Path(path)
    require(path.suffix.lower() == '.uzsource' and path.is_file(), f'a .uzsource document is needed: {path}')
    scene = uzsource.read(path)
    require(scene.get('units') == 'metres' and scene.get('frame') == 'z_up' and scene['bones'], 'a document in metres, Z up, with a skeleton is needed')
    held = [m for m in scene['meshes'] if 'skin' in m and not m.get('properties', {}).get('hand_item')]
    require(len(held) == 1, f'one skinned mesh is needed, found {len(held)}')
    require((held[0].get('face_sizes', np.array([3])) == 3).all(), 'the mesh of a rig must be triangles')
    return scene, held[0]


def told(body):
    return {n: {'parent': body.names[p] if p >= 0 else None, 'rest_world_m': rigid(m.tolist())} for n, p, m in zip(body.names, body.parent, body.rest)}


def bounds(points):
    return {'min': np.min(points, 0).tolist(), 'max': np.max(points, 0).tolist()}


def finished(out, payload, indent=None):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=indent) + '\n', encoding='utf8')


def turns_of(body, deform, pose_set, source):
    """(the turns of every pose of the rig stage, the file that says them, that file by name)."""
    heads = body.rest[:, :3, 3]
    if pose_set in REPORTED or pose_set in MEASURED or pose_set in ('winged_biped', 'tailed_biped'):
        path = source.parent / 'rig-report.json'
        report = json.loads(path.read_text(encoding='utf8'))
        turned = {name for pose in report.get('rom_turns', {}).values() for name in pose}
        socket = lambda i: pose_set in REPORTED and not deform[i] and i not in body.parent and body.names[i] not in turned      # no skin, no child, no turn: its place changes no pose
        far = [n for i, n in enumerate(body.names) if n not in report['bones'] or not socket(i) and np.abs(heads[i] - report['bones'][n]['head']).max() > 1e-4]
        require(not far and len(report['bones']) == len(body.names), f'rig-report.json beside the rig describes another skeleton: {far[:5]}')
        if pose_set in REPORTED:
            require(report.get('rom_turns'), 'rig-report.json beside the rig has no rom_turns')
            return report['rom_turns'], path, 'rig-report.json:rom_turns'
    name = STAGES.get(pose_set, f'{pose_set}_rig_stage')
    stage = importlib.import_module(f'Pipeline.rig.{name}')
    if pose_set in ('hexapod', 'serpent'):
        tails = heads + body.rest[:, :3, 1] * np.array(body.length)[:, None]
        turns = stage.poses({n: {'head': h.tolist(), 'tail': t.tolist(), 'parent': body.names[p] if p >= 0 else None} for n, h, t, p in zip(body.names, heads, tails, body.parent)})
    elif pose_set == 'quadruped':
        chain = [int(n[-2:]) for n in body.names if n.startswith('chain_') and n[-2:].isdigit()]
        require(chain, 'quadruped ROM needs the chain bones of chain_quadruped_skeleton.py')
        turns = stage.poses(list(body.names), max(chain))
    else:
        turns = stage.poses(report['bones'], report['measurement']) if pose_set in MEASURED else stage.poses(report)
    return turns, ROOT / f'Pipeline/rig/{name}.py', f'Pipeline/rig/{name}.py:poses'


def rom(rig, out, pose_set):
    source, out = Path(rig).resolve(), Path(out).resolve()
    require(not out.exists(), 'ROM payload already exists')
    require(pose_set in POSE_SETS and pose_set != 'humanoid', f'{pose_set}: no pose set of a live body')
    before = sha(source)
    scene, mesh = opened(source)
    body = body_rom.Body(scene, mesh)
    turns, path, name = turns_of(body, [b.get('deform', True) for b in scene['bones']], pose_set, source)
    missing = [p for p in POSE_SETS[pose_set] if p not in turns]
    require(not missing, f'the rig stage has no pose {missing}')
    payload = {'schema': 'engine-rom-v1', 'rig': str(source), 'rig_sha256': before, 'method': 'Pipeline/rig/body_rom.py:Body.moved', 'method_sha256': sha(body_rom.__file__),
               'pose_source': name, 'pose_source_sha256': sha(path), 'pose_set': pose_set, 'turns': {p: turns[p] for p in POSE_SETS[pose_set]},
               'coordinate_contract': 'column matrices; world metres, Z up; UE = (100X,-100Y,100Z); per-bone bind-roll correction', 'bones': told(body), 'poses': {}}
    for pose in POSE_SETS[pose_set]:
        moves = body.moved(turns[pose], pose)
        payload['poses'][pose] = {'world_m': {n: rigid(m.tolist()) for n, m in zip(body.names, moves @ body.rest)}, 'bbox_m': bounds(body.skin(moves))}
    payload['rest_restored'] = sha(source) == before                  # nothing is posed in a file: only that it is the same one
    require(payload['rest_restored'], 'the rig changed while it was read')
    finished(out, payload, 1)


def standing(body, clip, frames):
    """The bones of a clip in the world, (frames, bones, 4, 4): place, turn and scale against the parent, one after the other from the root on."""
    local = np.tile(np.eye(4), (len(frames), len(body.names), 1, 1))
    local[..., :3, :3] = body_clips.matrices(np.asarray(clip['rotation'], np.float64)[frames][..., [3, 0, 1, 2]])
    if 'scale' in clip:
        local[..., :3, :3] *= np.asarray(clip['scale'], np.float64)[frames][..., None, :]
    local[..., :3, 3] = clip['translation'][frames]
    for i in body.order:
        if body.parent[i] >= 0:
            local[:, i] = local[:, body.parent[i]] @ local[:, i]
    return local


def clips(record, out):
    out = Path(out).resolve()
    record = json.loads(Path(record).read_text(encoding='utf8'))
    require(not out.exists(), 'clip payload already exists')
    document, digest = record['document'], record['document_sha256']
    require(sha(document) == digest, 'animations.uzsource changed')
    scene, mesh = opened(document)
    body, made = body_rom.Body(scene, mesh), {c['name']: c for c in scene['clips']}
    back, contact = np.linalg.inv(body.rest), {c['name'] for c in contact_clips(record['clips'])}
    payload = {'schema': PAYLOAD, **{k: record[k] for k in ('blend', 'blend_sha256', 'document', 'document_sha256', 'rig_sha256')}, 'bones': told(body), 'clips': {}}
    for clip in record['clips']:
        name, held = clip['name'], made.get(clip['name'])
        require(held is not None and held['frames'] == clip['frames'] and abs(held['fps'] - clip['fps']) < 1e-6, f"{name}: no clip of {clip['frames']} frames, {clip['fps']} a second, in animations.uzsource")
        samples = sample_frames(clip['frames'])
        frames = sorted(set(samples) | set(tile_frames(clip) if name in contact else ()))
        world = standing(body, held, frames)
        skins = [body.skin(w @ back) for w in world]
        payload['clips'][name] = {'frames': {str(f): {n: rigid(m.tolist()) for n, m in zip(body.names, w)} for f, w in zip(frames, world) if f in samples},
                                  'bbox_m': bounds(np.concatenate([(p.min(0), p.max(0)) for p in skins]))}
    require(sha(document) == digest, 'animations.uzsource changed during the export')
    finished(out, payload)


def stable(source):
    require(source.is_file(), 'source_blend must exist')
    require('_tmp' not in [part.lower() for part in source.parts], 'source_blend must be stable, outside _tmp')


def kept(bones):
    """The bones that go into the FBX: those that deform, the root, and what carries them."""
    out = {i for i, b in enumerate(bones) if b.get('deform', True) or b['name'] == 'root'}
    for i in list(out):
        while (i := bones[i]['parent']) >= 0:
            out.add(i)
    return out


def source(config):
    path = Path(config)
    require(path.is_absolute(), '--config must be absolute')
    config = json.loads(path.read_text(encoding='utf-8'))
    character, sets, names = config['character'], config['texture_sets'], config.get('objects')
    require(isinstance(character, str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', character), 'unsafe character ID')
    given, out = Path(config['source_blend']), Path(config['out'])
    require(given.is_absolute() and out.is_absolute(), 'source_blend and out must be absolute')
    given, out = given.resolve(), out.resolve()
    read = Path(config.get('source_document', given))
    stable(given)
    require(read.suffix.lower() == '.uzsource' and read.is_file(), 'the rig is read from a .uzsource')
    require(isinstance(sets, list) and sets and all(isinstance(s, str) and s for s in sets) and len(sets) == len(set(sets)), 'texture_sets must contain distinct nonempty material names')
    before, scene = sha(given), uzsource.read(read)
    require(scene.get('units') == 'metres' and scene.get('frame') == 'z_up', 'source scene must use metre scale')
    slots = lambda m: [scene['materials'][k]['name'] for k in m.get('materials', ())]
    title = lambda m: m.get('node', m['name'])
    if names is not None:
        require(isinstance(names, list) and names and all(isinstance(n, str) for n in names) and len(names) == len(set(names)), 'objects must contain distinct exact names')
        there = {title(m): m for m in scene['meshes']}
        require(all(n in there for n in names), 'requested objects missing from source scene')
        meshes = [there[n] for n in names]
    else:
        meshes = sorted((m for m in scene['meshes'] if 'skin' in m and slots(m) and set(slots(m)) <= set(sets)), key=title)
    require(meshes, 'no valid mesh selection')
    require({s for m in meshes for s in slots(m)} == set(sets), 'selected material sets do not exactly match texture_sets')
    bones, rest = scene['bones'], scene.get('rest', np.zeros((0, 4, 4)))
    roots = [i for i, b in enumerate(bones) if b['parent'] < 0]
    require(len(roots) == 1 and bones[roots[0]]['name'] == 'root' and np.linalg.norm(rest[roots[0], :3, 3]) <= 1e-6, 'armature must have exactly one root named root at origin')
    for m in meshes:
        require('skin' in m, f'{title(m)}: missing armature')
        require(len(m['positions']) and len(m['corners']), f'{title(m)}: empty geometry')
        require(np.isfinite(m['positions']).all(), f'{title(m)}: nonfinite geometry')
        require(m.get('uv') and len(m['uv'][0]['values']) == len(m['corners']), f'{title(m)}: missing corner UV')
        require(all(np.isfinite(u['values']).all() for u in m['uv']), f'{title(m)}: nonfinite UV')
        require(not (m['skin']['weights'][m['skin']['bones'] == roots[0]] > 0).any(), f'{title(m)}: root carries skin weights')
    parts, used = {}, set()
    for m in meshes:
        part = stem = re.sub(r'[^A-Za-z0-9_]', '_', title(m)).strip('_') or 'Mesh'
        suffix = 1
        while part.casefold() in used:
            suffix += 1
            part = f'{stem}_{suffix}'
        parts[title(m)] = part
        used.add(part.casefold())
    box = bounds(np.concatenate([m['positions'] for m in meshes]))
    export, name = out / 'export', f'SKM_{character}'
    export.mkdir(parents=True, exist_ok=True)
    receipt = {'schema': 'engine-check-source-v1', 'status': 'fail', 'source_blend': str(given), 'source_sha256': before, 'source_version': given.name, 'written_by': 'engine_samples.py, export.fbx',
               'selected_objects': list(parts), 'material_slots': {title(m): slots(m) for m in meshes}, 'bbox_m': box, 'dimensions_m': [b - a for a, b in zip(box['min'], box['max'])]}
    try:
        chosen = kept(bones)
        info = {'source_blend': str(given), 'units': 'metres, Z up, before the export', 'bones': {
                    bones[i]['name']: {'parent': bones[bones[i]['parent']]['name'] if bones[i]['parent'] >= 0 else None, 'matrix_local': rest[i].tolist(), 'head': rest[i, :3, 3].tolist()} for i in sorted(chosen)},
                'meshes': {f'{name}_{parts[title(m)]}': {'tris': int((np.asarray(m.get('face_sizes', np.full(len(m['corners']) // 3, 3)), np.int64) - 2).sum()), 'verts': len(m['positions']), 'slots': slots(m)} for m in meshes},
                'bone_export_policy': {'required': [], 'included': sorted(bones[i]['name'] for i in chosen), 'excluded': sorted(b['name'] for i, b in enumerate(bones) if i not in chosen)}, 'bbox_m': box}
        info['tris_total'] = sum(m['tris'] for m in info['meshes'].values())
        target = export / f'{name}.fbx'
        report = fbx.write({**scene, 'clips': [], 'meshes': [{**m, 'name': f'{name}_{parts[title(m)]}', 'node': f'{name}_{parts[title(m)]}'} for m in meshes]}, target)
        written = report['summary']['bones']
        require(written == len(chosen), f'export.fbx wrote {written} bones, {len(chosen)} are expected')
        info.update(fbx=target.relative_to(ROOT).as_posix() if target.is_relative_to(ROOT) else str(target), fbx_sha256=sha(target), fbx_units='cm, root bone identity')
        (export / 'skm_rest.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
        receipt['status'] = 'pass'
    finally:
        after = sha(given)
        receipt.update(source_sha256_after=after, source_unchanged=before == after)
        if before != after:
            receipt['status'] = 'fail'
        (export / 'source-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
        require(before == after, 'source file changed during export')
    print('ENGINE_CHECK_SOURCE', json.dumps(receipt))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    modes = p.add_subparsers(dest='mode', required=True)
    modes.add_parser('source').add_argument('--config', required=True)
    r = modes.add_parser('rom')
    r.add_argument('--rig', required=True)
    r.add_argument('--out', required=True)
    r.add_argument('--pose-set', choices=tuple(POSE_SETS), default='humanoid')
    c = modes.add_parser('clips')
    c.add_argument('--clips', required=True)
    c.add_argument('--out', required=True)
    a = p.parse_args(argv)
    try:
        if a.mode == 'source':
            source(a.config)
        elif a.mode == 'rom':
            rom(a.rig, a.out, a.pose_set)
        else:
            clips(a.clips, a.out)
    except (Refused, body_rom.Refused, ValueError) as why:
        raise SystemExit(f'SAMPLES refused: {why}')
    except KeyError as why:
        raise SystemExit(f'SAMPLES refused: {why} is missing in what was given')


if __name__ == '__main__':
    main()
