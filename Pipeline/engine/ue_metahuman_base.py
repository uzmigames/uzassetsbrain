"""Body base of the humanoid route: the default MetaHuman in its bind (A) pose, with the UE skeleton and weights,
eyes and teeth as separate meshes, a bind receipt and rest-pose renders. Stage body/base of
Pipeline/production/recipes/humanoid.json; the runner calls it with the attempt folder as --out.

  python Pipeline/engine/ue_metahuman_base.py --out DIR [--name MH_Base] [--package /Game/Characters/Base]
         [--fbx-body BODY.fbx --fbx-head HEAD.fbx] [--unreal-timeout-min 30] [--blender-timeout-min 20]

Steps, each timed into the receipt:
  1. Unreal 5.8 full editor, offscreen (heavy, a few minutes): Pipeline/engine/ue_metahuman_base_editor.py creates the
     default MetaHuman Character under --package, exports its Head, Body and FullBody skeletal meshes and writes them
     as FBX into DIR/unreal/. --fbx-body/--fbx-head skip this step and use existing exports (a repair, or a test).
  2. Blender headless: Pipeline/engine/base_probe_blender.py loads the Body and Head FBX under one armature (the head's,
     body bones plus the facial bones), brings them to metres with identity transforms and a weightless `root` bone,
     splits Head, Eyes, Teeth and the hidden head parts into their own objects, measures the bind pose and renders the
     rest pose (front, back, side) into DIR/base/. The FullBody export is one clay mesh with one material: not used.
  3. The receipt DIR/base/bind-receipt.json: status pass only when the UE skeleton bones are present, the root is at
     the origin with identity transforms, the height is human (1.5-2.1 m) with the feet on the floor, every skin part
     and the eyes and teeth carry weights, the eyes and teeth are separate objects and the three renders exist.
Outputs (recipe): DIR/base/<name>_Body.fbx and <name>_Head.fbx, DIR/base/bind-receipt.json, DIR/base/rest-pose-front.png
(+ back, side, <name>.blend, probe.json). Exit 0 on pass, 1 on fail, 2 on invalid input.
Measured (default MetaHuman): Unreal 135 s, Blender 16 s (first run) on this machine.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "engine-ue-metahuman-base",
  "stages": ["generation", "rig"],
  "status": "candidate",
  "runtime": "System Python 3; Unreal Editor 5.8 with the MetaHuman plugins (full editor, offscreen); Blender 5.2 headless",
  "inputs": {"out": "attempt folder", "package": "Unreal package for the character asset", "fbx": "optional existing Body and Head FBX (skip Unreal)"},
  "outputs": {"fbx": "DIR/base/<name>_Body.fbx, <name>_Head.fbx", "receipt": "DIR/base/bind-receipt.json", "renders": "DIR/base/rest-pose-{front,back,side}.png", "blend": "DIR/base/<name>.blend"},
  "effects": {"files": "writes DIR/unreal and DIR/base; creates or replaces the MetaHuman character asset and its Export folder in the Unreal project", "shared_app": true},
  "usage": "python Pipeline/engine/ue_metahuman_base.py --out DIR [--name MH_Base] [--package /Game/Characters/Base] [--fbx-body BODY.fbx --fbx-head HEAD.fbx]",
  "archetypes": ["humanoid"],
  "limits": ["The editor may crash on quit after the export; success is read from the editor script's log and the FBX files",
             "The default MetaHuman preset is the base; the owner's licensed rigged base is the alternative the recipe names"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
UNREAL = Path(os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
PROJECT = ROOT / 'Unreal/Brain.uproject'
EDITOR_SCRIPT = ROOT / 'Pipeline/engine/ue_metahuman_base_editor.py'
PROBE_SCRIPT = ROOT / 'Pipeline/engine/base_probe_blender.py'
REQUIRED_BONES = ['root', 'pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head'] + \
    [f'{b}_{s}' for s in 'lr' for b in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball',
                                        'thumb_01', 'index_01', 'middle_01', 'ring_01', 'pinky_01')]
SKIN_PARTS = ('Body', 'Head')
SEPARATE_PARTS = ('Eyes', 'Teeth')
HEIGHT_M = (1.5, 2.1)
FLOOR_TOLERANCE_M = 0.03
ROOT_TOLERANCE_M = 0.001
WEIGHT_COVERAGE = 0.999


class Failed(Exception):
    pass


def registered_donor(out):
    """Reuse the donor declared by a runner creature instead of replacing the shared Unreal base."""
    project = next((p for p in out.parents if p.name == 'Project' and (p / 'production.json').is_file()), None)
    if project is None:
        return None
    creature = project.parent
    manifest = creature / 'Concept/reference-package.json'
    if not manifest.is_file():
        raise Failed(f'production reference manifest missing: {manifest}')
    try:
        contract = creature / json.loads(manifest.read_text(encoding='utf8'))['contract']
        declared = json.loads(contract.read_text(encoding='utf8')).get('rig_donor')
        if declared is None:
            return None
        blend = Path(declared['file'])
        blend = (blend if blend.is_absolute() else ROOT / blend).resolve()
        if blend.suffix.lower() != '.blend':
            raise ValueError('rig_donor.file must name the saved Blender donor')
        body = blend.with_name(f'{blend.stem}_Body.fbx')
        head = blend.with_name(f'{blend.stem}_Head.fbx')
        files = (blend, body, head)
        for path in files:
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f'donor input missing or empty: {path}')
            if path.is_relative_to(out):
                raise ValueError(f'donor input must be outside the new attempt: {path}')
        return body, head, {
            'contract': str(contract.resolve()),
            'contract_sha256': hashlib.sha256(contract.read_bytes()).hexdigest(),
            'files': [{'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files],
        }
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Failed(f'invalid registered rig donor: {exc}') from exc


def run_logged(argv, log, timeout, env=None):
    """Run a heavy app with its output in `log`; kill its process tree on timeout. Returns (exit, seconds, timed_out)."""
    started = time.time()
    with open(log, 'w', encoding='utf8', errors='replace') as stream:
        proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, text=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            proc.kill()
            return None, time.time() - started, True
    return proc.returncode, time.time() - started, False


def unreal_export(out, package, name, timeout_min):
    """Step 1: the editor script writes DIR/unreal/<asset>.fbx and DIR/unreal/base.log; returns the Body and Head FBX."""
    folder = out / 'unreal'
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / 'base.log'
    env = dict(os.environ, UE_MH_BASE_ARGS=json.dumps({'package': package, 'name': name, 'fbx_out': str(folder).replace('\\', '/'),
                                                       'log': str(log).replace('\\', '/')}))
    argv = [str(UNREAL), str(PROJECT), f'-ExecutePythonScript={EDITOR_SCRIPT.as_posix()}', '-unattended', '-nop4', '-nosplash',
            '-RenderOffscreen', '-stdout', '-FullStdOutLogOutput']
    print(f'UNREAL: launching the editor offscreen for the MetaHuman base (heavy; up to {timeout_min} min)', flush=True)
    code, seconds, timed_out = run_logged(argv, folder / 'editor.log', timeout_min * 60, env)
    if timed_out:
        raise Failed(f'Unreal timed out after {timeout_min} min (editor.log in {folder})')
    if not log.exists():
        raise Failed(f'the editor script wrote no log (exit {code}; see {folder / "editor.log"})')
    lines = log.read_text(encoding='utf8', errors='replace').splitlines()
    done = next((l for l in lines if l.startswith('DONE ')), None)
    if done is None:
        raise Failed('the editor script did not finish: ' + ' | '.join(lines[-6:]))
    exported = json.loads(done[5:])
    picked = {}
    for part in ('body', 'head'):
        found = next((e for e in exported if e['ok'] and e['fbx'].lower().endswith(f'_{part}.fbx') and e['bytes'] > 0), None)
        if found is None:
            raise Failed(f'no {part} FBX in the export: {exported}')
        picked[part] = Path(found['fbx'])
    return picked['body'], picked['head'], seconds, exported


def blender_probe(fbx_body, fbx_head, out, name, timeout_min):
    """Step 2: DIR/base/probe.json, the renders and the .blend."""
    base = out / 'base'
    base.mkdir(parents=True, exist_ok=True)
    argv = [str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(PROBE_SCRIPT), '--', '--fbx-body', str(fbx_body),
            '--fbx-head', str(fbx_head), '--out', str(base), '--name', name]
    code, seconds, timed_out = run_logged(argv, base / 'blender.log', timeout_min * 60)
    if timed_out:
        raise Failed(f'Blender timed out after {timeout_min} min (blender.log in {base})')
    probe = base / 'probe.json'
    if code != 0 or not probe.exists():
        tail = (base / 'blender.log').read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'the Blender probe failed (exit {code}): ' + ' | '.join(tail))
    return json.loads(probe.read_text(encoding='utf8')), seconds


def receipt_from(probe, timings, renders_exist):
    """The bind receipt: every check with its measured value; status pass only when all hold."""
    checks, bones, objects = [], probe.get('bones', {}), probe.get('objects', {})
    missing = [b for b in REQUIRED_BONES if b not in bones]
    checks.append({'id': 'skeleton', 'passed': not missing, 'bones': probe.get('bone_count', len(bones)), 'missing': missing})
    root = bones.get('root', {}).get('head', [1, 1, 1])
    root_ok = probe.get('armature_identity', False) and all(abs(c) <= ROOT_TOLERANCE_M for c in root)
    checks.append({'id': 'identity_root', 'passed': root_ok, 'root_head_m': root, 'armature_identity': probe.get('armature_identity', False)})
    height, floor = probe.get('height_m', 0.0), probe.get('bbox_m', {}).get('min', [0, 0, 1])[2]
    checks.append({'id': 'units', 'passed': HEIGHT_M[0] <= height <= HEIGHT_M[1] and abs(floor) <= FLOOR_TOLERANCE_M,
                   'height_m': height, 'floor_m': floor, 'import_scale': probe.get('import_scale')})
    weighted = {n: objects[n]['weight_coverage'] for n in SKIN_PARTS + SEPARATE_PARTS if n in objects}
    checks.append({'id': 'weights', 'passed': all(n in objects for n in SKIN_PARTS) and all(v >= WEIGHT_COVERAGE for v in weighted.values())
                   and all(objects[n]['armature_modifier'] for n in weighted), 'coverage': weighted})
    checks.append({'id': 'separate_parts', 'passed': all(n in objects for n in SEPARATE_PARTS),
                   'objects': {n: objects[n]['triangles'] for n in objects}})
    checks.append({'id': 'renders', 'passed': renders_exist, 'files': probe.get('renders', {})})
    checks.append({'id': 'facing', 'passed': probe.get('front_axis') in ('+Y', '-Y'), 'front_axis': probe.get('front_axis')})
    status = 'pass' if all(c['passed'] for c in checks) else 'fail'
    return {'status': status, 'checks': checks, 'failures': [c['id'] for c in checks if not c['passed']],
            'joint_positions_m': {b: v['head'] for b, v in bones.items()}, 'height_m': height, 'units': 'metres, FBX in centimetres',
            'front_axis': probe.get('front_axis'), 'timings_s': {k: round(v, 1) for k, v in timings.items()}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', default='MH_Base')
    parser.add_argument('--package', default='/Game/Characters/Base')
    parser.add_argument('--fbx-body', help='existing Body FBX: skip the Unreal export (with --fbx-head)')
    parser.add_argument('--fbx-head', help='existing Head FBX: skip the Unreal export (with --fbx-body)')
    parser.add_argument('--unreal-timeout-min', type=float, default=30)
    parser.add_argument('--blender-timeout-min', type=float, default=20)
    a = parser.parse_args(argv)
    out = Path(a.out).resolve()
    base = out / 'base'
    timings, exported = {}, []
    fbx_body = fbx_head = None
    donor = None
    try:
        if a.fbx_body or a.fbx_head:
            if not (a.fbx_body and a.fbx_head):
                print('INVALID: --fbx-body and --fbx-head go together')
                return 2
            fbx_body, fbx_head = Path(a.fbx_body).resolve(), Path(a.fbx_head).resolve()
            if not fbx_body.is_file() or not fbx_head.is_file():
                print(f'INVALID: {fbx_body} or {fbx_head} is not a file')
                return 2
        else:
            reused = registered_donor(out)
            if reused is not None:
                fbx_body, fbx_head, donor = reused
                print(f'REUSE: registered donor FBX {fbx_body} and {fbx_head}; no Unreal export', flush=True)
            else:
                if not UNREAL.is_file() or not PROJECT.is_file():
                    print(f'INVALID: Unreal editor {UNREAL} or project {PROJECT} missing')
                    return 2
                fbx_body, fbx_head, timings['unreal_s'], exported = unreal_export(out, a.package, a.name, a.unreal_timeout_min)
        if not BLENDER.is_file():
            print(f'INVALID: Blender {BLENDER} missing')
            return 2
        probe, timings['blender_s'] = blender_probe(fbx_body, fbx_head, out, a.name, a.blender_timeout_min)
        base.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fbx_body, base / f'{a.name}_Body.fbx')
        shutil.copy2(fbx_head, base / f'{a.name}_Head.fbx')
        renders_exist = all(Path(p).is_file() and Path(p).stat().st_size > 0 for p in probe.get('renders', {}).values()) \
            and {'front', 'back', 'side'} <= set(probe.get('renders', {}))
        receipt = receipt_from(probe, timings, renders_exist)
    except Failed as exc:
        base.mkdir(parents=True, exist_ok=True)
        receipt = {'status': 'fail', 'checks': [], 'failures': [str(exc)], 'timings_s': {k: round(v, 1) for k, v in timings.items()}}
    receipt['source'] = {'fbx_body': str(fbx_body) if fbx_body else None, 'fbx_head': str(fbx_head) if fbx_head else None,
                         'package': a.package, 'name': a.name, 'exported': exported}
    if donor is not None:
        donor['preserved'] = all(Path(f['path']).is_file() and hashlib.sha256(Path(f['path']).read_bytes()).hexdigest() == f['sha256']
                                 for f in donor['files'])
        receipt['source']['registered_donor'] = donor
        if not donor['preserved']:
            receipt['status'] = 'fail'
            receipt['failures'].append('registered donor changed during base preparation')
    (base / 'bind-receipt.json').write_text(json.dumps(receipt, indent=1), encoding='utf8')
    print(f'{receipt["status"].upper()}: {base / "bind-receipt.json"}' + ('' if receipt['status'] == 'pass' else ': ' + '; '.join(map(str, receipt['failures']))))
    return 0 if receipt['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
