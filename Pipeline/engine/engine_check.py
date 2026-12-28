"""Export-check stage for a rigged, painted humanoid; never creates a character.

python Pipeline/engine/engine_check.py --source RIG.blend --maps MAPS --sets Head Body \
    --name Walker --out ATTEMPT [--objects Body Head]

engine_samples.py reads the rig (.uzsource, body_rig.py) and the clips (animations.uzsource, body_clips.py). An older
.blend is written down once as such a document by `import.blend`, in OUT/documents; its hash stays the one that is compared.
The hashes that tie rig, clips and delivery together are those of the file that is given: a chain is made on
the .uzsource or on the .blend, not on both.

Alternatively --texture-manifest supplies {set: {BaseColor: path, Normal: path, ORM: path}}.
--masked-sets Hair requires an additional Opacity PNG for each named set; its R
channel drives a two-sided masked material with a 0.333 clip threshold.
--two-sided-sets Body, opaque sets drawn from both sides: open cloth, a mantle, plates whose back can be seen.
--translucent-sets Body, some of the masked sets, lets light through their skin: the shading
model and the MembraneLight colour of the game package (ue_creature_import.py), read back.
A set of the manifest may also name an Emissive PNG (sRGB): it is wired to emissive
colour times the scalar parameter EmissiveIntensity (--emissive-intensity) and read back.
--clips takes the output folder of Pipeline/rig/chain_quadruped_anim_stage.py: every
clip FBX is imported onto the imported skeleton and read back against the keyed source
(clip_contract.judge_clip) in the import and in the fresh render process, and
review/clips/<clip>.png holds the contact pictures of clip_contract.CONTACT.
Uses the existing SKM exporter and Basic-template Preview wrapper. The candidate
is read-only; each check imports into a new namespace in the shared Unreal project.
The final receipt requires observed engine data and a completed MRQ render. Visual
acceptance remains the production runner's independent review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.collab import collab  # noqa: E402
from Pipeline.production.run import run_bounded  # noqa: E402

ENGINE = ROOT / 'Pipeline/engine'
PROJECT = ROOT / 'Unreal/Brain.uproject'
UNREAL = Path(os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
SAFE = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,60}$')
CHANNELS = ('BaseColor', 'Normal', 'ORM')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')


def textures_for(args):
    masked = set(getattr(args, 'masked_sets', None) or [])
    if not masked <= set(args.sets):
        raise ValueError('masked sets must be declared texture sets')
    if not set(getattr(args, 'two_sided_sets', None) or []) <= set(args.sets):
        raise ValueError('two-sided sets must be declared texture sets')
    if not set(getattr(args, 'translucent_sets', None) or []) <= masked:
        raise ValueError('translucent sets must be masked sets')
    if args.texture_manifest:
        path = Path(args.texture_manifest).resolve()
        data = json.loads(path.read_text(encoding='utf8'))
        base = path.parent
    else:
        base = Path(args.maps).resolve()
        data = {s: {c: f'{s}_{c}.png' for c in CHANNELS + (('Opacity',) if s in masked else ())}
                for s in args.sets}
    if set(data) != set(args.sets):
        raise ValueError('texture manifest must match the exact declared texture sets')
    result = {}
    for name, channels in data.items():
        required = set(CHANNELS) | ({'Opacity'} if name in masked else set())
        if not required <= set(channels) <= required | {'Emissive'}:
            raise ValueError(f'{name}: exactly {sorted(required)} are required (Emissive is optional)')
        result[name] = {}
        for channel, value in channels.items():
            path = (base / value).resolve()
            if not path.is_file() or path.suffix.lower() != '.png':
                raise ValueError(f'{name}/{channel}: missing PNG {path}')
            from PIL import Image
            with Image.open(path) as image:
                if image.format != 'PNG':
                    raise ValueError(f'{name}/{channel}: file content is not PNG')
                image.verify()
            result[name][channel] = {'path': str(path), 'sha256': sha(path)}
    return result


def judge(source, observed, expected_textures, material_settings=None):
    """Compare observed engine data, never a tool's claimed success flag alone."""
    errors = []
    if observed.get('result') != 'ok':
        errors.append('engine import did not complete')
    bones = observed.get('bones', {})
    expected_bones = source.get('bones', {})
    if not expected_bones or set(bones) != set(expected_bones):
        errors.append('imported bone set differs from exported skeleton')
    max_error = 0.0
    for name, bone in expected_bones.items():
        actual = bones.get(name, {})
        head = actual.get('translation_cm', [])
        if len(bone.get('head', [])) != 3 or not all(math.isfinite(v) for v in bone['head']):
            errors.append(f'{name}: invalid source bone position')
            continue
        target = [bone['head'][0] * 100, -bone['head'][1] * 100, bone['head'][2] * 100]
        if len(head) != 3 or not all(math.isfinite(v) for v in head):
            errors.append(f'{name}: missing or nonfinite bone position')
            continue
        error = math.dist(head, target)
        max_error = max(max_error, error)
        if error > 0.1:
            errors.append(f'{name}: reference position error {error:.4f} cm exceeds 0.1 cm')
        if actual.get('parent') != bone.get('parent'):
            errors.append(f'{name}: parent changed')
    root = bones.get('root', {})
    for field, identity in (('translation_cm', [0, 0, 0]), ('scale', [1, 1, 1])):
        value = root.get(field, [])
        if len(value) != 3 or any(not math.isfinite(v) or abs(v - t) > 0.001 for v, t in zip(value, identity)):
            errors.append(f'root {field} is not identity')
    q = root.get('rotation_xyzw', [])
    if len(q) != 4 or not all(math.isfinite(v) for v in q) or any(abs(v) > 0.001 for v in q[:3]) or abs(abs(q[3]) - 1) > 0.001:
        errors.append('root rotation is not identity')
    expected_dims = [100 * (b - a) for a, b in zip(source['bbox_m']['min'], source['bbox_m']['max'])]
    if len(expected_dims) != 3 or not all(math.isfinite(v) and v > 0 for v in expected_dims):
        errors.append('invalid source dimensions')
    dims = observed.get('dimensions_cm', [])
    if len(dims) != 3 or any(not math.isfinite(a) or abs(a - b) > max(0.1, b * 0.005) for a, b in zip(dims, expected_dims)):
        errors.append('mesh dimensions changed by more than 0.5% or 1 mm')
    slots = observed.get('material_slots', [])
    if not slots or len(slots) != len(expected_textures) or {s.get('slot') for s in slots} != set(expected_textures):
        errors.append('material slot set mismatch')
    for slot in slots:
        if not slot.get('assigned') or not slot.get('material'):
            errors.append(f'{slot.get("slot")}: missing material instance')
    actual_textures = observed.get('textures', {})
    if set(actual_textures) != set(expected_textures):
        errors.append('texture-set readback mismatch')
    for name in expected_textures:
        for channel in expected_textures[name]:
            entry = actual_textures.get(name, {}).get(channel, {})
            if not entry.get('assigned') or not entry.get('asset'):
                errors.append(f'{name}/{channel}: missing or wrong material texture')
            if entry.get('source_sha256') != expected_textures[name][channel]['sha256']:
                errors.append(f'{name}/{channel}: imported source hash mismatch')
            if entry.get('srgb') is not (channel in ('BaseColor', 'Emissive')):
                errors.append(f'{name}/{channel}: wrong sRGB setting')
            if channel == 'Normal' and entry.get('flip_green') is not True:
                errors.append(f'{name}: OpenGL normal is not converted to DirectX')
            required_compression = {'Normal': 'TC_NORMALMAP', 'ORM': 'TC_MASKS', 'Opacity': 'TC_MASKS'}.get(channel)
            if required_compression and required_compression not in entry.get('compression', ''):
                errors.append(f'{name}/{channel}: wrong texture compression')
    for name, settings in (material_settings or {}).items():
        actual = observed.get('materials', {}).get(name, {})
        masked = settings['masked']
        if actual.get('blend_mode') != ('masked' if masked else 'opaque'):
            errors.append(f'{name}: wrong or missing material blend mode')
        if actual.get('two_sided') is not (masked or settings.get('two_sided', False)):
            errors.append(f'{name}: wrong or missing two-sided setting')
        if masked:
            if 'Opacity' not in expected_textures.get(name, {}):
                errors.append(f'{name}: masked material requires Opacity')
            if actual.get('opacity_parameter') != 'Opacity':
                errors.append(f'{name}: opacity mask is not connected to Opacity')
            if actual.get('opacity_output') != 'R':
                errors.append(f'{name}: opacity mask does not use the R channel')
            clip = actual.get('opacity_mask_clip_value')
            if not isinstance(clip, (int, float)) or not math.isfinite(clip) or abs(clip - 0.333) > 1e-5:
                errors.append(f'{name}: wrong or missing opacity mask clip value')
        if settings.get('translucent'):
            if actual.get('shading_model') != 'two_sided_foliage':
                errors.append(f'{name}: wrong or missing shading model of the translucent skin')
            if sorted(actual.get('subsurface_inputs') or []) != ['BaseColor', 'MembraneLight']:
                errors.append(f'{name}: subsurface colour is not BaseColor times MembraneLight')
            light, package = actual.get('membrane_light') or [], actual.get('package_membrane_light') or []
            if not len(light) == len(package) == 3 or not all(isinstance(v, (int, float)) and abs(v - w) <= 1e-4 and w > 0 for v, w in zip(light, package)):
                errors.append(f'{name}: wrong or missing membrane light')
        if 'emissive_intensity' in settings:
            if sorted(actual.get('emissive_inputs') or []) != ['Emissive', 'EmissiveIntensity']:
                errors.append(f'{name}: emissive colour is not Emissive times EmissiveIntensity')
            intensity = actual.get('emissive_intensity')
            if not isinstance(intensity, (int, float)) or not math.isfinite(intensity) or abs(intensity - settings['emissive_intensity']) > 1e-4:
                errors.append(f'{name}: wrong or missing emissive intensity')
    if not observed.get('skeleton') or not observed.get('physics_asset'):
        errors.append('skeleton or physics asset missing')
    return {'status': 'fail' if errors else 'pass', 'failures': errors,
            'max_bone_position_error_cm': max_error, 'expected_dimensions_cm': expected_dims,
            'observed_dimensions_cm': dims}


def combined_mesh(observed, persisted, preview, expected_slots):
    """One combined imported skinned mesh, as Unreal reported it in the import and the fresh render process: exactly
    one SkeletalMesh asset in the check namespace and one SkeletalMeshActor in the Preview level, both the candidate.
    Returns (record for the receipt, failures)."""
    failures = []
    mesh = observed.get('mesh')
    for label, data in (('import', observed), ('render', persisted)):
        assets = data.get('skeletal_mesh_assets')
        if not mesh or assets != [mesh]:
            failures.append(f'{label} process: the check namespace holds {len(assets or [])} SkeletalMesh assets; '
                            'exactly the one candidate is required')
        if data.get('material_slot_count') != expected_slots:
            failures.append(f'{label} process: material slot count {data.get("material_slot_count")} != {expected_slots}')
        lods = data.get('lod_count')
        if not isinstance(lods, int) or isinstance(lods, bool) or lods < 1:
            failures.append(f'{label} process: missing or invalid LOD count')
    if persisted.get('lod_count') != observed.get('lod_count'):
        failures.append('LOD count differs between the import and render processes')
    actors = preview.get('skeletal_mesh_actors') or []
    if [a.get('mesh') for a in actors] != [mesh]:
        failures.append(f'Preview level holds {len(actors)} SkeletalMeshActors; exactly one holding the candidate is required')
    record = {'status': 'fail' if failures else 'pass', 'mesh': mesh, 'namespace': observed.get('namespace'),
              'skeletal_mesh_assets_imported': len(observed.get('skeletal_mesh_assets') or []),
              'skeletal_mesh_assets_render_process': len(persisted.get('skeletal_mesh_assets') or []),
              'preview_level': preview.get('level'), 'skeletal_mesh_actors_in_preview': len(actors),
              'preview_actor': actors[0].get('actor') if len(actors) == 1 else None,
              'material_slot_count': observed.get('material_slot_count'), 'lod_count': observed.get('lod_count'),
              'lod0_section_count': observed.get('lod0_section_count'), 'failures': failures}
    return record, failures


def judge_clips(clip_set, payload, bones, imported, rendered=None):
    """The clips as Unreal read them back in the import process and, once it ran, the fresh render process, each judged
    against the source (clip_contract): the receipt's clips record. A clip passes when every process agrees with it."""
    from Pipeline.engine.clip_contract import clip_targets, judge_clip
    expected = clip_targets(payload, bones)
    record = {'count': len(clip_set['clips']), 'source': {k: clip_set[k] for k in ('clips_json', 'clips_sha256', 'rig_sha256', 'blend',
              'blend_sha256', 'document', 'document_sha256') if k in clip_set}, 'clips': {}}
    reports = [('import', imported.get('clips') or {}, False)]
    if rendered is not None:
        reports.append(('render', rendered.get('clips') or {}, True))
    for clip in clip_set['clips']:
        name, failures = clip['name'], []
        for process, report, fresh in reports:
            if report.get('fresh_process') is not fresh:
                failures.append(f'{process} process: no clip read-back')
                continue
            failures += [f'{process} process: {f}' for f in judge_clip(
                clip, expected[name], (report.get('clips') or {}).get(name) or {}, bones)]
        last = (reports[-1][1].get('clips') or {}).get(name) or {}
        samples = (last.get('samples') or {}).values()
        record['clips'][name] = {
            'status': 'fail' if failures else 'pass', 'failures': failures, 'fbx_sha256': clip['fbx_sha256'],
            'sequence': last.get('sequence'), 'frames': last.get('frames'), 'seconds': last.get('seconds'),
            'tracks': len(last.get('tracks') or []), 'loop': last.get('loop'), 'notifies': last.get('notifies'),
            'sampled_frames': sorted(expected[name]),
            'max_position_error_cm': max((s['position_cm'] for s in samples), default=None),
            'max_rotation_error_rad': max((s['rotation_rad'] for s in samples), default=None)}
    record['failed'] = sum(c['status'] != 'pass' for c in record['clips'].values())
    record['status'] = 'fail' if record['failed'] or not record['count'] else 'pass'
    return record, [f'clip {n}: {f}' for n, c in record['clips'].items() for f in c['failures']]


def clip_boards(tiles, folder):
    """review/clips/<clip>.png: the captured tiles of each clip side by side, the clip frame written on each."""
    from PIL import Image, ImageDraw, ImageFont, ImageStat
    groups = {}
    for name, frame, at in tiles:
        path = folder / 'frames' / f'clip-{at:04d}.png'
        if not path.is_file():
            raise RuntimeError(f'MRQ did not save the contact frame {path.name} of {name}')
        groups.setdefault(name, []).append((frame, path))
    result, font = {}, ImageFont.load_default(size=20)
    for name, frames in groups.items():
        if len(frames) > 1 and len({sha(p) for _, p in frames}) == 1:
            raise RuntimeError(f'{name}: the contact frames are identical; the clip did not reach the capture')
        images = []
        for frame, path in frames:
            with Image.open(path) as image:
                images.append((frame, image.convert('RGB')))
            if max(ImageStat.Stat(images[-1][1]).stddev) < 3:
                raise RuntimeError(f'empty contact frame: {path}')
        width, height = images[0][1].size
        board = Image.new('RGB', (width * 3, height * -(-len(images) // 3)))
        draw = ImageDraw.Draw(board)
        for i, (frame, image) in enumerate(images):
            corner = (width * (i % 3), height * (i // 3))
            board.paste(image, corner)
            draw.text((corner[0] + 10, corner[1] + 8), f'{name}  frame {frame}', fill='white', font=font,
                      stroke_width=2, stroke_fill='black')
        board.save(folder / f'{name}.png')
        result[name] = {'path': str(folder / f'{name}.png'), 'sha256': sha(folder / f'{name}.png'),
                        'frames': [f for f, _ in frames]}
    return result


def delivered_source(fbx, rest, out, name):
    """The delivered FBX itself as the engine import source, no re-export: a byte-identical copy of deliver/SKM_<name>.fbx
    becomes export/SKM_<name>.fbx (the file engine_check_editor.py imports) and the rest data (skm_rest.json written
    beside it by engine_export_stage.py: bones with head and parent in metres, bbox_m) is the judge's reference.
    Returns (rest data, lineage record); writes export/source-receipt.json."""
    import shutil
    fbx, rest = Path(fbx).resolve(), Path(rest).resolve()
    if not fbx.is_file() or fbx.suffix.lower() != '.fbx' or fbx.stat().st_size == 0:
        raise ValueError(f'--delivered-fbx must be an existing non-empty .fbx: {fbx}')
    data = json.loads(rest.read_text(encoding='utf8'))
    if not isinstance(data.get('bones'), dict) or not data['bones'] or not isinstance(data.get('bbox_m'), dict):
        raise ValueError(f'--rest must be the skm_rest.json of the delivered FBX (bones, bbox_m): {rest}')
    expected = data.get('fbx_sha256')
    digest = sha(fbx)
    if expected and expected != digest:
        raise ValueError(f'the delivered FBX ({digest[:12]}) is not the one its rest data names ({expected[:12]})')
    export = out / 'export'
    export.mkdir(parents=True, exist_ok=True)
    target = export / f'SKM_{name}.fbx'
    shutil.copy2(fbx, target)
    copied = sha(target)
    if copied != digest:
        raise RuntimeError('the copy of the delivered FBX differs from its source')
    lineage = {'delivered_fbx': str(fbx), 'delivered_fbx_sha256': digest, 'import_fbx': str(target),
               'import_fbx_sha256': copied, 'byte_identical': True, 'rest': str(rest), 'rest_sha256': sha(rest),
               're_export': False}
    write(export / 'source-receipt.json', {'schema': 'engine-check-source-v2', 'status': 'pass', **lineage,
                                           'bbox_m': data['bbox_m'], 'bones': len(data['bones'])})
    return data, lineage


def collab_lock(action, owner=None, token=None):
    """The lock on Unreal between sessions (Pipeline/collab/collab.py). It ends with this process, whatever happens to it."""
    if action == 'acquire':
        return collab.acquire('unreal', owner, 'a script of Pipeline/engine', pid=os.getpid())
    return collab.release('unreal', token)


def sampling(mode, *args):
    """The command that reads a rig or its clips."""
    return [sys.executable, str(ENGINE / 'engine_samples.py'), mode, *args]


def as_document(given, out):
    """`given`, or what `import.blend` reads out of a .blend, in OUT/documents beside the report of its rig stage."""
    given = Path(given)
    if given.suffix.lower() == '.uzsource':
        return given
    sys.path[:0] = [p for p in (str(ROOT / 'Pipeline/scene'), str(ROOT / 'Pipeline/rig')) if p not in sys.path]
    import blend
    import fbx
    import uzsource
    folder = out / 'documents' / given.stem
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        scene = fbx.load(given, Path(work))
    if lost := [m for m in blend.modifiers(scene) if 'ARMATURE' not in m]:
        raise ValueError(f'{given.name}: apply it first: {lost}')
    if left := scene.pop('not_carried', None):
        print('left behind in', given.name, left)
    uzsource.write(folder / f'{given.stem}.uzsource', scene)
    report = given.with_name('rig-report.json')
    if report.is_file():
        shutil.copyfile(report, folder / report.name)
    return folder / f'{given.stem}.uzsource'


def run_step(argv, out, name, env, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise RuntimeError('engine-check time box exhausted')
    code, seconds, timeout = run_bounded(argv, env, out / f'{name}.log', remaining)
    if timeout or code != 0:
        raise RuntimeError(f'{name} failed: exit={code}, timeout={timeout}; see {out / (name + ".log")}')
    return round(seconds, 2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument('--source', help='a rig .blend or .uzsource: the SKM is exported from it (engine_samples.py)')
    what.add_argument('--delivered-fbx', help='the delivered SKM FBX itself (deliver/SKM_<name>.fbx): imported as is, '
                                              'no re-export; needs --rest')
    parser.add_argument('--rest', help='skm_rest.json of the delivered FBX (engine_export_stage.py)')
    parser.add_argument('--name', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--sets', nargs='+', required=True)
    parser.add_argument('--masked-sets', nargs='+', default=[])
    parser.add_argument('--two-sided-sets', nargs='+', default=[], help='opaque sets drawn from both sides (a masked set always is)')
    parser.add_argument('--translucent-sets', nargs='+', default=[], help='masked sets whose skin lets light through (a wing membrane)')
    maps = parser.add_mutually_exclusive_group(required=True)
    maps.add_argument('--maps')
    maps.add_argument('--texture-manifest')
    parser.add_argument('--objects', nargs='+')
    parser.add_argument('--rom-rig', help='approved factory rig.blend or rig.uzsource; export and validate its exact six ROM poses in Unreal')
    parser.add_argument('--rom-pose-set', choices=('humanoid', 'quadruped', 'hexapod', 'winged_biped', 'tailed_biped', 'serpent', 'dome_quadruped', 'hooked_serpent', 'knuckle_walker', 'heavy_biped', 'hoofed_quadruped'), default='humanoid',
                        help='the rest and the poses of the ROM (rom_contract.POSE_SETS); quadruped: the rig of '
                             'Pipeline/rig/chain_quadruped_rig_stage.py; hexapod: Pipeline/rig/hexapod_rig_stage.py; '
                             'winged_biped: Pipeline/rig/winged_biped_rig_stage.py; tailed_biped: Pipeline/rig/tailed_biped_rig_stage.py; '
                             'serpent: Pipeline/rig/serpent_rig_stage.py; dome_quadruped: Pipeline/rig/dome_quadruped_rig_stage.py; '
                             'hooked_serpent: Pipeline/rig/hooked_serpent_rig_stage.py; '
                             'knuckle_walker, heavy_biped, hoofed_quadruped: rom_turns of the rig-report.json beside the rig')
    parser.add_argument('--require-rom', action='store_true', help='fail closed unless --rom-rig supplies engine ROM evidence')
    parser.add_argument('--emissive-intensity', type=float, default=1.0,
                        help='EmissiveIntensity of every set whose manifest entry names an Emissive map')
    parser.add_argument('--clips', help='output folder of the animation stage (clips.json, anim-report.json, fbx/, animations.blend)')
    parser.add_argument('--timeout-min', type=float, default=40)
    args = parser.parse_args(argv)
    delivered = bool(args.delivered_fbx)
    out, source = Path(args.out).resolve(), Path(args.delivered_fbx or args.source).resolve()
    token, owns_output = None, False
    receipt = {'schema': 'engine-check-v1', 'status': 'fail', 'character': args.name, 'timings_s': {}}
    try:
        if args.require_rom and not args.rom_rig:
            raise ValueError('--require-rom needs --rom-rig; Blender boards alone do not satisfy engine ROM')
        if not SAFE.fullmatch(args.name) or any(not SAFE.fullmatch(s) for s in args.sets) or len(set(args.sets)) != len(args.sets):
            raise ValueError('character and texture sets must be unique safe identifiers')
        if delivered:
            if not args.rest or not source.is_file() or source.suffix.lower() != '.fbx' or source.is_relative_to(ROOT / '_tmp'):
                raise ValueError('--delivered-fbx must be a durable .fbx outside _tmp, with --rest skm_rest.json')
        elif not source.is_file() or source.suffix.lower() not in ('.blend', '.uzsource') or source.is_relative_to(ROOT / '_tmp'):
            raise ValueError('source must be a durable .blend or .uzsource outside _tmp')
        if not out.is_relative_to(ROOT) or source.is_relative_to(out) or not math.isfinite(args.timeout_min) or args.timeout_min <= 0:
            raise ValueError('output must be inside the workspace, separate from the source; timeout must be positive')
        if (out / 'export/engine-receipt.json').exists():
            raise ValueError('receipt already exists: use a fresh attempt directory')
        if any((out / child).exists() for child in ('export', 'review', 'engine-config.json', 'preview-config.json')):
            raise ValueError('engine-check outputs already exist: use a fresh attempt directory')
        textures = textures_for(args)
        material_settings = {name: {'masked': name in args.masked_sets} for name in args.sets}
        if not math.isfinite(args.emissive_intensity) or args.emissive_intensity < 0:
            raise ValueError('--emissive-intensity must be zero or more')
        for name in args.two_sided_sets:
            material_settings[name]['two_sided'] = True
        for name in args.translucent_sets:
            material_settings[name]['translucent'] = True
        for name in args.sets:
            if 'Emissive' in textures[name]:
                material_settings[name]['emissive_intensity'] = args.emissive_intensity
        receipt['source_sha256'] = sha(source)
        tag = hashlib.sha256(str(out).encode()).hexdigest()[:12]
        config = {'character': args.name, 'source_blend': str(source), 'out': str(out),
                  'texture_sets': args.sets, 'textures': textures, 'objects': args.objects,
                  'materials': material_settings,
                  'root': str(ROOT), 'namespace': f'/Game/{args.name}/Checks/{tag}'}
        preview = ROOT / 'Unreal/Content' / args.name / 'Scenes/Preview.umap'
        if preview.exists():
            raise ValueError(f'Preview already exists; refusing to replace an unowned level: {preview}')
        out.mkdir(parents=True, exist_ok=True)
        owns_output = True
        config_path = out / 'engine-config.json'
        write(config_path, config)
        deadline = time.monotonic() + args.timeout_min * 60
        env = dict(os.environ, UZ_ENGINE_CHECK_CONFIG=str(config_path))
        if delivered:
            # the delivered file is the import source: no re-export, the receipt carries its hash and lineage
            source_data, receipt['lineage'] = delivered_source(source, args.rest, out, args.name)
            receipt['timings_s']['export'] = 0.0
            receipt['delivered_fbx'] = {'path': str(source), 'sha256': receipt['lineage']['delivered_fbx_sha256']}
        else:
            read = as_document(source, out)
            if read != source:
                config.update(source_document=str(read))
                write(config_path, config)
            receipt['timings_s']['export'] = run_step(sampling('source', '--config', str(config_path)), out, 'source', env, deadline)
            source_data = json.loads((out / 'export/skm_rest.json').read_text(encoding='utf8'))
        if args.rom_rig:
            rom_rig = Path(args.rom_rig).resolve()
            if not rom_rig.is_file() or rom_rig.suffix.lower() not in ('.blend', '.uzsource'):
                raise ValueError('--rom-rig must name the approved rig.blend or rig.uzsource')
            rom_hash = sha(rom_rig)
            from Pipeline.engine.rom_contract import validate_source_link
            validate_source_link(rom_hash, receipt['source_sha256'], source_data if delivered else None)
            payload_path = out / 'export/rom-payload.json'
            read = as_document(rom_rig, out)
            read_hash = sha(read)
            receipt['timings_s']['rom_export'] = run_step(sampling('rom', '--rig', str(read), '--out', str(payload_path),
                *(['--pose-set', args.rom_pose_set] if args.rom_pose_set != 'humanoid' else [])), out, 'rom-export', env, deadline)
            payload = json.loads(payload_path.read_text(encoding='utf8'))
            if payload.get('rig_sha256') != read_hash or not payload.get('rest_restored') or sha(rom_rig) != rom_hash:
                raise RuntimeError('ROM rig lineage/rest preservation failed')
            if payload.get('pose_set', 'humanoid') != args.rom_pose_set:
                raise RuntimeError('ROM payload carries another pose set than --rom-pose-set')
            config.update(rom_payload=str(payload_path), rom_payload_sha256=sha(payload_path))
            write(config_path, config)
            receipt['rom_source'] = {'rig':str(rom_rig), 'sha256':rom_hash,
                                     'payload':str(payload_path), 'payload_sha256':config['rom_payload_sha256']}
        if args.clips:
            from Pipeline.engine.clip_contract import contact_clips, load_clips
            clip_set = load_clips(args.clips, args.name, source_data.get('source_rig_sha256') if delivered else receipt['source_sha256'])
            set_path, clips_path = out / 'export/clips-source.json', out / 'export/clips-payload.json'
            document = Path(clip_set['folder']) / 'animations.uzsource'
            document = document if document.is_file() else as_document(clip_set['blend'], out)
            clip_set.update(document=str(document), document_sha256=sha(document))
            write(set_path, clip_set)
            receipt['timings_s']['clips_export'] = run_step(sampling('clips',
                '--clips', str(set_path), '--out', str(clips_path)), out, 'clips-export', env, deadline)
            clips_payload = json.loads(clips_path.read_text(encoding='utf8'))
            boxes = [clips_payload['clips'][c['name']]['bbox_m'] for c in contact_clips(clip_set['clips'])]
            low = [100 * min(b['min'][i] for b in boxes) for i in range(3)]
            high = [100 * max(b['max'][i] for b in boxes) for i in range(3)]
            low[1], high[1] = -high[1], -low[1]          # Unreal mirrors Y
            config.update(clips=clip_set['clips'], clips_payload=str(clips_path), clips_payload_sha256=sha(clips_path),
                          clips_bounds_cm={'min': low, 'max': high})
            write(config_path, config)
        token = collab_lock('acquire', owner=f'engine-check/{args.name}')['token']
        editor = str(ENGINE / 'engine_check_editor.py')
        env['UZ_ENGINE_CHECK_MODE'] = 'import'
        commandlet = UNREAL.with_name('UnrealEditor-Cmd.exe')
        receipt['timings_s']['import'] = run_step([str(commandlet), str(PROJECT), '-run=pythonscript',
            f'-script={editor}', '-unattended', '-nop4', '-nosplash', '-AllowCommandletRendering', '-stdout', '-FullStdOutLogOutput'], out, 'unreal-import', env, deadline)
        observed = json.loads((out / 'export/engine-observed.json').read_text(encoding='utf8'))
        receipt.update(judge(source_data, observed, textures, material_settings))
        receipt['status'] = 'fail'
        receipt['observed'] = observed
        if receipt['failures']:
            raise RuntimeError('; '.join(receipt['failures']))
        if args.clips:
            receipt['clips'], failures = judge_clips(clip_set, clips_payload, observed['bones'], observed)
            if failures:
                raise RuntimeError('; '.join(failures))
        preview_config = {'unreal_project': str(PROJECT), 'staging': str(out),
                          'template_level': '/Engine/Maps/Templates/Template_Default',
                          'characters': {args.name: {'kind': 'skeletal', 'mesh': observed['mesh'], 'attach': []}}}
        preview_path = out / 'preview-config.json'
        write(preview_path, preview_config)
        receipt['timings_s']['preview'] = run_step([sys.executable, str(ENGINE / 'ue_preview_run.py'),
            args.name, '--config', str(preview_path)], out, 'preview', env, deadline)
        env['UZ_ENGINE_CHECK_MODE'] = 'render'
        receipt['timings_s']['render'] = run_step([str(UNREAL), str(PROJECT), f'-ExecCmds=py {editor}',
            '-unattended', '-nop4', '-nosplash', '-RenderOffscreen', '-stdout', '-FullStdOutLogOutput'], out, 'unreal-render', env, deadline)
        rendered = json.loads((out / 'review/render-receipt.json').read_text(encoding='utf8'))
        persisted = rendered.get('persisted_observed', {})
        receipt['persisted_observed'] = persisted
        receipt.update(judge(source_data, persisted, textures, material_settings))
        receipt['status'] = 'fail'
        if persisted.get('mesh') != observed['mesh']:
            receipt['failures'].append('fresh-process mesh differs from imported candidate')
        if receipt['failures']:
            raise RuntimeError('; '.join(receipt['failures']))
        receipt['combined_mesh'], failures = combined_mesh(observed, persisted, rendered.get('preview', {}), len(args.sets))
        if failures:
            raise RuntimeError('; '.join(failures))
        images = sorted((out / 'review').glob('unreal-*.png'))
        if rendered.get('result') != 'ok' or not images:
            raise RuntimeError('MRQ did not confirm success with a saved render')
        if args.rom_rig:
            from Pipeline.engine.rom_contract import HOLD, pose_names
            rom = rendered.get('rom', {})
            poses = pose_names(payload)
            if pose_names(rom) != poses:
                raise RuntimeError('the engine ROM ran another pose set than its payload')
            if rom.get('status') != 'pass' or rom.get('fresh_process') is not True or set(rom.get('checks', {})) != set(poses):
                raise RuntimeError('fresh-process evaluation of all six ROM poses missing')
            actor_samples = rom.get('actor_samples', {})
            if set(actor_samples) != set(poses) or rom.get('capture_errors'):
                raise RuntimeError('MRQ actual actor readback missing or failed')
            shots = rom.get('capture', {}).get('shots')
            if shots != [[i*HOLD+HOLD//2, i*HOLD+HOLD//2+1] for i in range(len(poses))]:
                raise RuntimeError('ROM capture must render each pose as its own shot (fresh renderer history)')
            for i, name in enumerate(poses):
                sample = actor_samples[name]
                if (sample.get('status') != 'pass' or sample.get('frame') != i*HOLD+HOLD//2
                        or sample.get('mesh') != observed['mesh']
                        or set(sample.get('bones_component_space', {})) != set(observed['bones'])
                        or not all(sample.get(k) for k in ('actor','world','pipeline'))):
                    raise RuntimeError('MRQ actual actor readback differs: '+name)
            expected_images = [out / 'review' / f'unreal-{i*HOLD+HOLD//2:04d}.png' for i in range(len(poses))]
            if images != sorted(expected_images) or any(not p.is_file() for p in expected_images):
                raise RuntimeError('MRQ did not save exactly rest and six ROM sample frames')
            if len({sha(p) for p in expected_images}) != len(poses):
                raise RuntimeError('ROM rendered frames are identical; animation evaluation did not reach capture')
            receipt['rom'] = dict(rom, renders={name:{'path':str(p),'sha256':sha(p)} for name,p in zip(poses,expected_images)},
                                  skinning_visual_review='pending')
            if sha(rom_rig) != rom_hash or sha(payload_path) != config['rom_payload_sha256']:
                raise RuntimeError('ROM rig/payload changed during engine check')
        if args.clips:
            receipt['clips'], failures = judge_clips(clip_set, clips_payload, observed['bones'], observed, rendered)
            if failures:
                raise RuntimeError('; '.join(failures))
            receipt['clips']['contact'] = clip_boards((rendered['clips'].get('contact') or {}).get('tiles') or [], out / 'review/clips')
            if any(sha(c['fbx']) != c['fbx_sha256'] for c in clip_set['clips']) or sha(clips_path) != config['clips_payload_sha256']:
                raise RuntimeError('a clip FBX or the clip payload changed during the engine check')
        turn = rendered.get('turnaround', {}).get('views', {})
        turn_images = {view: out / 'review/turn' / f"turn-{v['frame']:04d}.png" for view, v in turn.items()}
        if set(turn_images) != {'front', 'three_quarter', 'back'} or any(not p.is_file() for p in turn_images.values()):
            raise RuntimeError('MRQ did not save the front, three-quarter and back rest frames (review/turn)')
        if len({sha(p) for p in turn_images.values()}) != len(turn_images):
            raise RuntimeError('turnaround frames are identical; the camera cuts did not reach capture')
        receipt['turnaround'] = {view: {'path': str(p), 'sha256': sha(p), 'camera': turn[view]} for view, p in turn_images.items()}
        from PIL import Image, ImageStat
        for path in images + list(turn_images.values()):
            with Image.open(path) as image:
                image.load()
                if min(image.size) < 1000 or max(ImageStat.Stat(image.convert('RGB')).stddev) < 3:
                    raise RuntimeError(f'empty or undersized render: {path}')
        if sha(source) != receipt['source_sha256'] or any(sha(t['path']) != t['sha256'] for s in textures.values() for t in s.values()):
            raise RuntimeError('source or paint map changed during the check')
        receipt.update(status='pass', failures=[], source_unchanged=True, fbx_sha256=sha(out / f'export/SKM_{args.name}.fbx'),
                       renders=[{'path': str(p), 'sha256': sha(p)} for p in images], visual_review='pending')
    except Exception as exc:
        receipt.update(status='fail', error=f'{type(exc).__name__}: {exc}')
    finally:
        if token:
            try:
                collab_lock('release', token=token)
            except Exception as exc:
                receipt.update(status='fail', lock_release_error=str(exc))
        if owns_output:
            write(out / 'export/engine-receipt.json', receipt)
    print(json.dumps({key: receipt[key] for key in ('status', 'character', 'timings_s', 'failures', 'error',
                                                   'max_bone_position_error_cm') if key in receipt}, indent=2))
    print(f'Receipt: {out / "export/engine-receipt.json"}')
    return 0 if receipt['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
