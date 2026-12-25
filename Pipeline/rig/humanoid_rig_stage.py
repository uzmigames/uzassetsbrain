"""Rig stage of the factory route (recipe humanoid, Docs/Production-Spec.md route C step 8): the finished
low of a closed humanoid auto-rigged to the UE skeleton, with the ROM renders. Runner auto stage tool; no ledger writes.

  python Pipeline/rig/humanoid_rig_stage.py --out {out} --low LOW.blend --skeleton SKELETON.json --contract C.json
         [--influences 8] [--bones ue]

1. Blender headless (this file, --build-skeleton): SKELETON.json (bones with name, parent, head, tail, z_axis and
   deform, metres, Z up, facing -Y; Pipeline/rig/skeletons/ue_main_skeleton.json is the MetaHuman/UE main chain) built
   as the armature 'Armature' in {out}/work/skeleton.blend.
2. Pipeline/rig/auto_rig_humanoid_blender.py on the low (one mesh: the low_uv stage's low/low.blend; a file with more
   meshes is refused, the tool would join them): landmarks, the skeleton re-placed in rest pose with the UE names,
   weights on the main chain at most --influences per vertex (owner standard 8), the feet centre moved to the origin
   (--ground), rest + 6 ROM poses rendered front and side. Finger tips expected per hand: the contract's
   construction_counts.fingers_per_hand (5 when it declares none). Writes {out}/rig/rig.blend,
   {out}/rig/rig-report.json and {out}/rig/rom/<pose>-<view>.png. Rigid materials: the low_uv report beside the low
   (low/report.json, `materials` keyed in FACE id_layer order) names them; the hard ones (RIGID_MATERIAL: metal, gem)
   go as --rigid-ids, so a plate of them over a joint (a pauldron) is bound to one bone and moves as a solid.
3. ROM boards: the seven poses of each view side by side, labelled, as {out}/review/rom-front.png and rom-side.png.
The tool's rig-report.json gets a `stage` block (inputs with hashes, skeleton, fingers source, boards, failures); its
status is the tool's checks AND the stage's (one mesh, every board written). Exit 0 on pass, 1 on fail, 2 on bad input.
Numeric checks and clay renders are evidence; the ROM look and the G2 review judge the skinning.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
AUTO_RIG = ROOT / 'Pipeline/rig/auto_rig_humanoid_blender.py'
ARMATURE = 'Armature'          # the name the Unreal FBX importer drops (export_skm_blender.py)
POSES = ('rest', 'arms_up', 'arms_forward', 'squat', 'twist', 'head_turn', 'fist')
VIEWS = ('front', 'side')
RIGID_MATERIAL = re.compile(r'steel|iron|metal|gold|silver|bronze|brass|copper|gem|crystal|jewel', re.I)


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def repo(path):
    path = Path(path)
    return (path if path.is_absolute() else ROOT / path).resolve()


def fingers_per_hand(contract):
    """Finger tips per hand the contract declares (construction_counts.fingers_per_hand), 5 when it declares none."""
    value = (contract.get('construction_counts') or {}).get('fingers_per_hand', 5)
    if type(value) is not int or not 1 <= value <= 5:
        raise ValueError(f'contract construction_counts.fingers_per_hand must be an integer 1-5, not {value!r}')
    return value


def skeleton_bones(data):
    """The bone list of a skeleton JSON, checked: unique names, parents listed before their children, one root."""
    bones = data.get('bones') if isinstance(data, dict) else None
    if not isinstance(bones, list) or not bones:
        raise ValueError('skeleton JSON needs a non-empty bones list')
    seen = set()
    for b in bones:
        if not isinstance(b, dict) or not {'name', 'parent', 'head', 'tail', 'z_axis', 'deform'} <= set(b):
            raise ValueError(f'bone entry without name/parent/head/tail/z_axis/deform: {b!r}'[:200])
        if b['name'] in seen:
            raise ValueError(f'bone {b["name"]} listed twice')
        if b['parent'] is not None and b['parent'] not in seen:
            raise ValueError(f'bone {b["name"]}: parent {b["parent"]} is not listed before it')
        seen.add(b['name'])
    if sum(b['parent'] is None for b in bones) != 1:
        raise ValueError('skeleton JSON needs exactly one root bone')
    return bones


def rigid_material_ids(low_report):
    """FACE id_layer values of the hard materials (RIGID_MATERIAL) of a low_uv report; its `materials` are keyed in
    id_layer order (Pipeline/retopology/region_low_uv_stage.py). {} without such a report."""
    materials = low_report.get('materials') if isinstance(low_report, dict) else None
    if not isinstance(materials, dict):
        return {}
    return {i: name for i, name in enumerate(materials) if RIGID_MATERIAL.search(name)}


def auto_rig_command(low, skeleton_blend, rig_dir, fingers, influences, bones, rigid_ids=()):
    cmd = [str(BLENDER), '-b', '--factory-startup', '--python', str(AUTO_RIG), '--',
           '--mesh', str(low), '--skeleton', str(skeleton_blend), '--armature', ARMATURE, '--out', str(rig_dir),
           '--bones', bones, '--influences', str(influences), '--fingers', str(fingers), '--ground']
    if rigid_ids:
        cmd += ['--rigid-ids', ','.join(str(i) for i in sorted(rigid_ids))]
    return cmd


def rom_board(rom, view, path):
    """The seven ROM poses of one view side by side, each labelled with its pose name."""
    from PIL import Image, ImageDraw, ImageFont
    images = [Image.open(rom[pose][view]).convert('RGB') for pose in POSES]
    w, h = images[0].size
    board = Image.new('RGB', (w * len(images), h + 40), (255, 255, 255))
    draw = ImageDraw.Draw(board)
    for i, (pose, image) in enumerate(zip(POSES, images)):
        board.paste(image.resize((w, h)), (i * w, 40))
        draw.text((i * w + 10, 6), f'{pose} ({view})', fill=(0, 0, 0), font=ImageFont.load_default(size=24))
    path.parent.mkdir(parents=True, exist_ok=True)
    board.save(path)
    return str(path)


def stage_failures(report, boards):
    """Stage checks on top of the tool's: one input mesh (the tool joins several), every ROM board written."""
    failures = []
    if any(str(n).startswith('joined ') for n in report.get('notes', [])):
        failures.append('the low file holds more than one mesh; the rig takes the one low of low_uv')
    missing = [b for b in boards if not Path(b).is_file()]
    if missing or len(boards) != len(VIEWS):
        failures.append(f'ROM boards missing: {missing or "no ROM renders"}')
    return failures


# ---- inside Blender ----------------------------------------------------------------------------------------------
def build_skeleton(json_path, blend_path):
    import bpy
    from mathutils import Vector
    bones = skeleton_bones(json.loads(Path(json_path).read_text(encoding='utf-8')))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = bpy.data.armatures.new(ARMATURE)
    arm = bpy.data.objects.new(ARMATURE, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for b in bones:
        eb = data.edit_bones.new(b['name'])
        eb.head, eb.tail = Vector(b['head']), Vector(b['tail'])
        eb.align_roll(Vector(b['z_axis']))
        eb.use_deform = bool(b['deform'])
        if b['parent']:
            eb.parent = data.edit_bones[b['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    Path(blend_path).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print('SKELETON_BUILT', len(bones), blend_path, flush=True)


# ---- stage --------------------------------------------------------------------------------------------------------
def run(a):
    out = repo(a.out)
    low, skeleton, contract_path = repo(a.low), repo(a.skeleton), repo(a.contract)
    for path, suffix in ((low, '.blend'), (skeleton, '.json'), (contract_path, '.json')):
        if not path.is_file() or path.suffix.lower() != suffix:
            print(f'INVALID: {path} is not a {suffix} file')
            return 2
    if not 1 <= a.influences <= 8:
        print('INVALID: --influences must be 1-8')
        return 2
    try:
        fingers = fingers_per_hand(json.loads(contract_path.read_text(encoding='utf-8')))
        skeleton_bones(json.loads(skeleton.read_text(encoding='utf-8')))
    except ValueError as exc:
        print(f'INVALID: {exc}')
        return 2
    inputs = {name: {'path': str(p), 'sha256': sha256(p)} for name, p in
              (('low', low), ('skeleton', skeleton), ('contract', contract_path))}
    work, rig_dir, review = out / 'work', out / 'rig', out / 'review'
    for folder in (work, rig_dir, review):
        folder.mkdir(parents=True, exist_ok=False)
    skeleton_blend = work / 'skeleton.blend'
    built = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python',
                            str(Path(__file__).resolve()), '--', '--build-skeleton', str(skeleton), str(skeleton_blend)],
                           capture_output=True, text=True, encoding='utf8', errors='replace', timeout=600)
    if built.returncode or not skeleton_blend.is_file():
        print(f'FAIL: skeleton build exit {built.returncode}: {built.stdout[-800:]} {built.stderr[-400:]}')
        return 1
    low_report = low.parent / 'report.json'
    rigid = rigid_material_ids(json.loads(low_report.read_text(encoding='utf-8'))) if low_report.is_file() else {}
    rigged = subprocess.run(auto_rig_command(low, skeleton_blend, rig_dir, fingers, a.influences, a.bones, rigid),
                            capture_output=True, text=True, encoding='utf8', errors='replace', timeout=a.timeout_min * 60)
    (work / 'auto-rig.log').write_text(rigged.stdout + rigged.stderr, encoding='utf8')
    report_path = rig_dir / 'rig-report.json'
    if not report_path.is_file():
        print(f'FAIL: auto-rig wrote no report (exit {rigged.returncode}): {rigged.stdout[-800:]}')
        return 1
    report = json.loads(report_path.read_text(encoding='utf8'))
    boards = []
    if report.get('rom'):
        boards = [rom_board(report['rom'], view, review / f'rom-{view}.png') for view in VIEWS]
    failures = stage_failures(report, boards)
    if rigged.returncode not in (0, 1):
        failures.append(f'auto-rig exit {rigged.returncode}: {report.get("error", "")}')
    report['stage'] = {'tool': 'Pipeline/rig/humanoid_rig_stage.py', 'inputs': inputs,
                       'auto_rig': {'path': str(AUTO_RIG), 'sha256': sha256(AUTO_RIG), 'exit': rigged.returncode},
                       'fingers_per_hand': fingers, 'fingers_source': 'contract construction_counts.fingers_per_hand',
                       'rigid_materials': {str(i): n for i, n in rigid.items()},
                       'rigid_source': str(low_report) if low_report.is_file() else None,
                       'skeleton_blend': str(skeleton_blend), 'boards': boards, 'failures': failures,
                       'tool_status': report.get('status')}
    if failures:
        report['status'] = 'fail'
    report_path.write_text(json.dumps(report, indent=1), encoding='utf8')
    print(f'{str(report.get("status")).upper()}: {report_path}' + (': ' + '; '.join(failures) if failures else ''))
    return 0 if report.get('status') == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True)
    p.add_argument('--low', required=True, help='the low_uv stage low (one mesh)')
    p.add_argument('--skeleton', required=True, help='skeleton JSON (Pipeline/rig/skeletons/ue_main_skeleton.json)')
    p.add_argument('--contract', required=True, help='the creature contract (construction_counts.fingers_per_hand)')
    p.add_argument('--influences', type=int, default=8, help='weights per vertex (owner standard 8)')
    p.add_argument('--bones', choices=('main', 'ue', 'all'), default='ue')
    p.add_argument('--timeout-min', type=float, default=25)
    return run(p.parse_args(argv))


if __name__ == '__main__':
    if '--build-skeleton' in sys.argv and '--' in sys.argv:
        i = sys.argv.index('--build-skeleton')
        build_skeleton(sys.argv[i + 1], sys.argv[i + 2])
    else:
        sys.exit(main())
