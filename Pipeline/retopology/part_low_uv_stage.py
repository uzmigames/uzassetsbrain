"""Fresh single-set garment low/UV adapter; no recipe adoption or ledger writes.

Inputs: --spec (high/object/legend/materials), --labels, --material, --name,
--target-faces, --out. Production requires --creature and --piece; all source
files must already be registered refs or accepted artifacts. --pilot is restricted
to trials under Docs/analysis/pilots and requires an absolute --deadline-utc.

Outputs for recipe registration: low/low.blend, low/report.json,
low/id-manifest.json, review/checker-*.png. Technical PASS never accepts shape.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
PILOTS = ROOT / 'Docs/analysis/pilots'
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
VIEWS = ('front', 'back', 'left', 'right', 'top', 'bottom')
TOOLS = ('Pipeline/retopology/part_low_uv_blender.py',
         'Pipeline/retopology/single_set_contract.py',
         'Pipeline/uv/validate_uv_mesh.py', 'Pipeline/uv/uv_xatlas_charts.py')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf8')


def repo(path):
    return (ROOT / path).resolve()


def input_snapshot(spec_path, labels_path):
    spec_path, labels_path = repo(spec_path), repo(labels_path)
    spec = read(spec_path)
    paths = {'spec': spec_path, 'labels': labels_path,
             'high': repo(spec['high']), 'legend': repo(spec['legend'])}
    require(len(set(paths.values())) == 4, 'source files must be distinct')
    for name, path in paths.items():
        require(path.is_relative_to(ROOT) and path.is_file() and path.stat().st_size > 0,
                f'{name}: nonempty project file required')
    require(paths['high'].suffix.lower() == '.blend', 'high must be a blend file')
    require(paths['labels'].suffix.lower() == '.npy', 'labels must be NPY')
    require(isinstance(spec.get('object', 'Mesh_0'), str), 'object name required')
    return {name: {'path': str(path), 'sha256': sha256(path)} for name, path in paths.items()}


def unchanged(snapshot):
    require(all(sha256(v['path']) == v['sha256'] for v in snapshot.values()),
            'input or tool changed during execution')


def authorize(a, inputs):
    out = repo(a.out)
    require(out.is_relative_to(ROOT), 'output must be inside project')
    for value in inputs.values():
        require(not Path(value['path']).is_relative_to(out), 'output contains source input')
    require(not (out / 'low').exists() and not (out / 'work').exists()
            and not (out / 'review').exists(), 'output already contains a stage result')
    requested = datetime.fromisoformat(a.deadline_utc.replace('Z', '+00:00')) if a.deadline_utc else None
    require(requested is None or requested.tzinfo is not None, 'deadline needs timezone')
    if a.pilot:
        require(not a.creature and not a.piece, 'pilot cannot use a creature or piece')
        require(requested is not None, 'pilot requires absolute deadline')
        require(out.is_relative_to(PILOTS) and out != PILOTS, 'pilot output must be under generic pilots')
        require(all(Path(v['path']).is_relative_to(PILOTS) for v in inputs.values()),
                'pilot inputs must be generic pilot files')
        return None, requested, {'mode': 'generic_pilot', 'production_readiness': 'not_adopted'}
    require(a.creature and a.piece, 'production requires creature and piece')
    sys.path.insert(0, str(ROOT))
    from Pipeline.production import run
    p = run.Production(a.creature)
    piece = Path(a.piece).name
    p.can(piece, 'low_uv')
    state = p.state(piece, 'low_uv')
    require(out == p.attempt_dir(piece, 'low_uv', state['attempt']).resolve(),
            'output is not exact open low_uv attempt')
    registered = {str((p.creature / path).resolve()): p.refs_sha256[name]
                  for name, path in p.refs.items()}
    for source_piece, source_stage in p.order():
        source = p.state(source_piece, source_stage)
        if source['status'] == 'done':
            for files in source['artifacts'].values():
                for item in files:
                    registered[str(repo(item['path']))] = item['sha256']
    for name, value in inputs.items():
        require(registered.get(value['path']) == value['sha256'],
                f'{name}: source must be a current registered ref or accepted artifact')
    stage_deadline = datetime.fromisoformat(state['deadline'])
    deadline = min(stage_deadline, requested) if requested else stage_deadline
    return p, deadline, {'mode': 'production_attempt', 'piece': piece, 'attempt': state['attempt'],
                         'deadline_utc': state['deadline']}


def command(a, low):
    require(type(a.target_faces) is int and a.target_faces > 0, 'target-faces must be positive')
    require(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', a.material), 'safe material name required')
    require(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', a.name), 'safe piece name required')
    return [str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python',
            str(ROOT / TOOLS[0]), '--', '--spec', str(repo(a.spec)), '--labels', str(repo(a.labels)),
            '--out', str(low), '--target-faces', str(a.target_faces), '--name', a.name,
            '--method', 'decimate', '--thin-sheet', '--unwrap', 'xatlas',
            '--single-set', a.material, '--resolution', '4096']


def launch(argv, work, label, deadline):
    seconds = (deadline - datetime.now(timezone.utc)).total_seconds()
    require(seconds > 0, 'shared execution deadline exhausted')
    started = time.monotonic()
    receipt = {'argv': argv, 'started_utc': datetime.now(timezone.utc).isoformat(),
               'deadline_utc': deadline.isoformat(), 'log': str(work / (label + '.log'))}
    with (work / (label + '.log')).open('w', encoding='utf8') as stream:
        proc = subprocess.Popen(argv, cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                                start_new_session=os.name != 'nt')
        receipt['pid'] = proc.pid
        write(work / (label + '-process.json'), receipt)
        print('PART_LOW_UV_PROCESS ' + json.dumps(receipt), flush=True)
        try:
            proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            else:
                import signal
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=30)
            receipt['timed_out'] = True
        receipt.update(exit_code=proc.returncode, seconds=round(time.monotonic() - started, 3))
        write(work / (label + '-process.json'), receipt)
    require(not receipt.get('timed_out') and proc.returncode == 0,
            f'{label} failed; inspect {receipt["log"]}')
    return receipt


def verify_saved(low):
    """Run inside private Blender; inspect saved bytes, never save the mesh again."""
    import bpy
    sys.path.insert(0, str(ROOT))
    from Pipeline.retopology.single_set_contract import signatures
    manifest = read(low / 'id-manifest.json')
    require(sha256(low / 'low.blend') == manifest['low_blend_sha256'], 'saved low hash mismatch')
    bpy.ops.wm.open_mainfile(filepath=str(low / 'low.blend'), load_ui=False)
    ob = bpy.data.objects[manifest['object']]
    mesh = ob.data
    actual = signatures(mesh)
    require(actual == manifest['saved_mesh'], 'saved per-corner UV/ID correspondence mismatch')
    require(len(mesh.materials) == 1 and mesh.materials[0].name == manifest['material']
            and all(f.material_index == 0 for f in mesh.polygons), 'saved material contract failed')
    require(all(len(f.vertices) == 3 for f in mesh.polygons), 'saved low must be triangulated')
    sys.argv = [str(ROOT / 'Pipeline/uv/validate_uv_mesh.py'), '--', ob.name, '4096']
    runpy.run_path(sys.argv[0], run_name='__main__')
    uv = read(low / 'report.json')['uv_validation']
    require(uv['numerical_gate_pass'] is True, 'saved low fails unchanged UV validator')
    write(low / 'saved-verification.json', {'status': 'pass', 'saved_mesh': actual,
          'low_blend_sha256': sha256(low / 'low.blend'), 'uv_validation': uv,
          'material_count': 1, 'triangulated': True})


def collect(low, inputs, name, material):
    report = read(low / 'low-report.json')
    ids = read(low / 'id-manifest.json')
    verified = read(low / 'saved-verification.json')
    require(report.get('status') == verified.get('status') == 'pass', 'technical reports did not pass')
    require(report.get('single_set') is True and report.get('material_count') == 1
            and report.get('uv_tiles_count') == 1 and report.get('resolution') == 4096,
            'single-set 4K output contract failed')
    require(ids.get('material') == f'{name}_{material}' and ids.get('schema') == 'piece-id-manifest-v1',
            'ID manifest material/schema mismatch')
    for key in ('materials', 'texture_sets'):
        require(isinstance(report.get(key), dict) and set(report[key]) == {material},
                f'unexpected logical {key}')
    expected = {v['path']: v['sha256'] for v in inputs.values()}
    require(ids.get('source_sha256') == expected, 'ID manifest source provenance mismatch')
    require(ids.get('saved_mesh') == verified.get('saved_mesh'), 'ID verification mismatch')
    require(ids.get('low_blend_sha256') == verified.get('low_blend_sha256') == sha256(low / 'low.blend'),
            'saved low changed after verification')
    require(ids.get('geometry_and_ids_preserved_during_uv') is True
            and ids['before_uv']['geometry_id_sha256'] == ids['saved_mesh']['geometry_id_sha256'],
            'geometry/ID preservation evidence missing')
    require(report.get('min_density_px_per_cm') is None and not report.get('split_sets'),
            'unexpected density floor or split sets')
    uv = verified['uv_validation']
    require(uv.get('numerical_gate_pass') is True and uv.get('density_floor_px_cm') is None,
            'unchanged technical UV gate required without density floor')
    for view in VIEWS:
        path = low / f'checker-{view}.png'
        require(path.is_file() and path.stat().st_size > 0, f'missing checker {view}')
    report.update(schema='part-low-uv-stage-v1', uv_validation=uv, inputs=inputs,
                  saved_verification=verified, artistic_status='pending',
                  scope='Generated garment decimation only; no anatomy, hair or shape acceptance',
                  density_occupancy_chart_count='diagnostic_only', rebake_required=True)
    return report


def execute(a):
    inputs = input_snapshot(a.spec, a.labels)
    p, deadline, authorization = authorize(a, inputs)
    require(math.isfinite(a.timeout_min) and 0 < a.timeout_min <= 90, 'timeout must be in (0,90] minutes')
    from datetime import timedelta
    deadline = min(deadline, datetime.now(timezone.utc) + timedelta(minutes=a.timeout_min))
    require(deadline > datetime.now(timezone.utc), 'stage deadline expired')
    out = repo(a.out)
    low, work, review = out / 'low', out / 'work', out / 'review'
    argv = command(a, low)
    tools = {name: {'path': str(ROOT / name), 'sha256': sha256(ROOT / name)}
             for name in (*TOOLS, 'Pipeline/retopology/part_low_uv_stage.py')}
    for folder in (low, work, review):
        folder.mkdir(parents=True, exist_ok=False)
    write(work / 'inputs.json', {'inputs': inputs, 'tools': tools, 'authorization': authorization})
    launches = [launch(argv, work, 'generate', deadline)]
    if p:
        p.can(Path(a.piece).name, 'low_uv')
    unchanged(inputs)
    launches.append(launch([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2',
                            '--python', str(Path(__file__).resolve()), '--', '--verify-saved', str(low)],
                           work, 'verify', deadline))
    unchanged(inputs)
    unchanged(tools)
    if p:
        p.can(Path(a.piece).name, 'low_uv')
    report = collect(low, inputs, a.name, a.material)
    report.update(authorization=authorization, tools=tools, processes=launches)
    for view in VIEWS:
        shutil.copy2(low / f'checker-{view}.png', review / f'checker-{view}.png')
    write(low / 'report.json', report)
    print('PART_LOW_UV_PASS ' + json.dumps({'low': str(low / 'low.blend'),
          'uv_report': str(low / 'report.json'), 'id_manifest': str(low / 'id-manifest.json')}), flush=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', required=True)
    parser.add_argument('--labels', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--material', required=True)
    parser.add_argument('--target-faces', type=int, required=True)
    parser.add_argument('--creature')
    parser.add_argument('--piece')
    parser.add_argument('--pilot', action='store_true')
    parser.add_argument('--deadline-utc')
    parser.add_argument('--timeout-min', type=float, default=25)
    execute(parser.parse_args(argv))


if __name__ == '__main__':
    if '--verify-saved' in sys.argv and '--' in sys.argv:
        verify_saved(Path(sys.argv[sys.argv.index('--verify-saved') + 1]).resolve())
    else:
        main()
