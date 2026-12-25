"""The animation clips of Pipeline/rig/chain_quadruped_anim_stage.py in the engine check: the folder it wrote, the
sampled source bones and their Unreal targets. No Blender or Unreal dependencies; the matrices are rom_contract's."""
import hashlib
import json
from pathlib import Path

from Pipeline.engine.rom_contract import POSITION_CM, ROTATION_RAD, errors, inverse, mapped, matrix, mul

SCHEMA = 'creature-clips-v1'
PAYLOAD = 'engine-clips-v1'
SAMPLES = 5                      # evenly spaced source frames per clip, the first and the last included
CONTACT = ('idle', 'walk', 'run', 'attack_lash', 'attack_bite', 'attack_slam', 'attack_spawn', 'attack_slam_right', 'attack_charge', 'death')   # the clips that get a contact picture
CONTACT_TILES = 6
CONTACT_START = 1000             # first sequence frame of the contact capture: away from every ROM sample frame


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_clips(folder, name, rig_sha256):
    """The clip set of an animation stage folder: {'folder', 'clips_json', 'clips_sha256', 'rig_sha256', 'blend',
    'blend_sha256', 'clips': [{name, fps, frames, loop, markers, fbx, fbx_sha256}]}. ValueError unless the stage passed,
    the set is authored for asset name on the rig rig_sha256 and every clip has its own FBX A_<name>_<clip>.fbx."""
    folder = Path(folder).resolve()
    paths = {key: folder / file for key, file in (('clips', 'clips.json'), ('report', 'anim-report.json'),
                                                  ('blend', 'animations.blend'))}
    missing = [p.name for p in paths.values() if not p.is_file()]
    if missing:
        raise ValueError(f'{folder} is not an animation stage folder: no {missing}')
    data, report = (json.loads(paths[k].read_text(encoding='utf8')) for k in ('clips', 'report'))
    if report.get('status') != 'pass':
        raise ValueError(f'the animation stage did not pass: {report.get("failures")}')
    if data.get('schema') != SCHEMA or data.get('name') != name:
        raise ValueError(f'clips.json is {data.get("schema")!r} of {data.get("name")!r}, not {SCHEMA!r} of {name!r}')
    if not rig_sha256 or data.get('rig_sha256') != rig_sha256 or report.get('rig_sha256') != rig_sha256:
        raise ValueError(f'the clips were authored on another rig ({data.get("rig_sha256")}) than the delivered one '
                         f'({rig_sha256})')
    clips = []
    for record in data.get('clips') or []:
        clip = {k: record[k] for k in ('name', 'fps', 'frames', 'loop', 'markers')}
        fbx = folder / 'fbx' / f'A_{name}_{clip["name"]}.fbx'
        if not str(clip['name']).replace('_', '').isalnum() or not fbx.is_file() or not fbx.stat().st_size:
            raise ValueError(f'{clip["name"]}: no clip FBX {fbx.name}')
        if record.get('failures') or clip['frames'] < 1 or clip['fps'] < 1 or not isinstance(clip['loop'], bool):
            raise ValueError(f'{clip["name"]}: not a passed clip record')
        if any(not 0 <= m['frame'] <= clip['frames'] for m in clip['markers']):
            raise ValueError(f'{clip["name"]}: a marker lies outside the clip')
        clips.append({**clip, 'fbx': str(fbx), 'fbx_sha256': sha(fbx)})
    if not clips or len({c['name'] for c in clips}) != len(clips):
        raise ValueError('clips.json needs at least one clip and no clip twice')
    if len({c['fps'] for c in clips}) != 1:
        raise ValueError('the clips of one set share one frame rate')
    return {'folder': str(folder), 'clips_json': str(paths['clips']), 'clips_sha256': sha(paths['clips']),
            'rig_sha256': rig_sha256, 'blend': str(paths['blend']), 'blend_sha256': sha(paths['blend']), 'clips': clips}


def sample_frames(frames, count=SAMPLES):
    """count evenly spaced frames of a clip of frames intervals, the first and the last included."""
    return sorted({round(i * frames / (count - 1)) for i in range(count)})


def tile_frames(clip):
    """The frames of a clip's contact picture, up to the last frame before its end (a sequencer section evaluates a clip's
    exact end as its start)."""
    return sample_frames(clip['frames'] - 1, CONTACT_TILES)


def contact_clips(clips):
    """The clips that get a contact picture: those of CONTACT, or the first ones of a set with other names."""
    by_name = {c['name']: c for c in clips}
    return [by_name[n] for n in CONTACT if n in by_name] or list(clips[:len(CONTACT)])


def contact_layout(clips):
    """[(clip name, clip frame, sequence frame)] of the contact capture: one sequence frame per tile, each clip on its
    own stretch of the sequence (clip frame f at its start + f)."""
    layout, start = [], CONTACT_START
    for clip in contact_clips(clips):
        layout += [(clip['name'], frame, start + frame) for frame in tile_frames(clip)]
        start += clip['frames']
    return layout


def clip_targets(payload, imported):
    """{clip: {frame: {bone: component-space matrix in Unreal}}} of the sampled source bones, by the mapping of
    rom_contract.targets: targetWorld = (C pose C^-1)(C bind C^-1)^-1 importedBind."""
    if payload.get('schema') != PAYLOAD or not payload.get('clips'):
        raise ValueError(f'{PAYLOAD} payload required')
    bones = payload['bones']
    if not imported or not set(imported) <= set(bones):
        raise ValueError('imported bones absent from the animated rig: ' + ', '.join(sorted(set(imported) - set(bones))[:5]))
    carry = {}
    for name, b in imported.items():
        if b['parent'] != bones[name]['parent']:
            raise ValueError('clip/import hierarchy differs: ' + name)
        rest = matrix(b['translation_cm'], b['rotation_xyzw'], b['scale'])
        bind = mapped(bones[name]['rest_world_m'])
        if errors(bind, rest)[0] > POSITION_CM:
            raise ValueError('clip/import rest position differs: ' + name)
        carry[name] = mul(inverse(bind), rest)
    return {clip: {int(frame): {n: mul(mapped(world[n]), carry[n]) for n in imported}
                   for frame, world in data['frames'].items()} for clip, data in payload['clips'].items()}


def judge_clip(clip, expected, observed, bones):
    """Failures of one imported clip, from what Unreal read back of it (engine_clips_editor.read_clip): the sequence on
    the imported skeleton, its length, one track per bone of the skeleton, the sampled bones against the source, the loop
    flag and the notifies of clips.json."""
    failures = []
    if not observed.get('sequence') or observed.get('skeleton_matches') is not True:
        return ['no sequence on the imported skeleton']
    seconds = clip['frames'] / clip['fps']
    if observed.get('frames') != clip['frames'] or abs((observed.get('seconds') or 0) - seconds) > 1e-3:
        failures.append(f'{observed.get("frames")} frames, {observed.get("seconds")} s; the source has {clip["frames"]} '
                        f'frames, {seconds:.4f} s')
    tracks = observed.get('tracks') or []
    if set(tracks) != set(bones) or len(tracks) != len(set(tracks)):
        failures.append(f'{len(tracks)} bone tracks for {len(bones)} bones (missing '
                        f'{sorted(set(bones) - set(tracks))[:5]}, extra {sorted(set(tracks) - set(bones))[:5]})')
    samples = observed.get('samples') or {}
    if set(samples) != {str(f) for f in expected}:
        failures.append(f'sampled frames {sorted(samples)}, expected {sorted(expected)}')
    for frame, s in samples.items():
        if s.get('bones') != len(bones) or not s['position_cm'] <= POSITION_CM or not s['rotation_rad'] <= ROTATION_RAD:
            failures.append(f'frame {frame}: {s["worst_bone"]} differs from the source by {s["position_cm"]:.4f} cm, '
                            f'{s["rotation_rad"]:.5f} rad ({s.get("bones")} bones)')
    if observed.get('loop') is not clip['loop']:
        failures.append(f'loop {observed.get("loop")}, the source {clip["loop"]}')
    wanted = sorted((m['name'], m['frame']) for m in clip['markers'])
    found = sorted((n['name'], round(n['time'] * clip['fps'], 2)) for n in observed.get('notifies') or [])
    if len(found) != len(wanted) or any(a != b or abs(f - g) > 0.05 for (a, f), (b, g) in zip(wanted, found)):
        failures.append(f'notifies {found}, the source {wanted}')
    return failures
