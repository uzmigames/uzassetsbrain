"""Check every named composite source mesh using the existing rigid-fit gate."""
from __future__ import annotations

import os
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import uuid

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_names(report, source):
    high = report.get('high', report)
    if high.get('composite_sha256') != sha256(source):
        raise ValueError('Composite source hash does not match its import report')
    components = high.get('components', [])
    sources = high.get('component_sources', [])
    groups = [item.get('name') for item in sources]
    names = [item.get('name') for item in components]
    if (len(groups) < 2 or len(set(groups)) != len(groups)
            or not names or any(not isinstance(name, str) or not name for name in names)
            or len(set(names)) != len(names)):
        raise ValueError('Composite report needs distinct sources and a complete named mesh inventory')
    if set(item.get('component') for item in components) != set(groups):
        raise ValueError('Composite report omits or mislabels a source component')
    for item in sources:
        if sha256(item['blend']) != item['sha256']:
            raise ValueError('Independent component source changed: ' + item['name'])
        if sha256(item['import_report']) != item['import_report_sha256']:
            raise ValueError('Independent component import report changed: ' + item['name'])
    return names, groups


INVENTORY_WORKER = r'''
import bpy, hashlib, json, sys
args = json.loads(sys.argv[sys.argv.index('--') + 1])
out = {}
for side in ('source', 'placed'):
    bpy.ops.wm.open_mainfile(filepath=args[side])
    objects = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        me = ob.data
        uv = hashlib.sha256()
        for layer in me.uv_layers:
            uv.update(layer.name.encode())
            for loop in layer.data:
                uv.update(__import__('struct').pack('<ff', *loop.uv))
        materials = {
            'slots': [m.name if m else None for m in me.materials],
            'faces': [p.material_index for p in me.polygons],
        }
        objects[ob.name] = {
            'uv_sha256': uv.hexdigest(),
            'material_sha256': hashlib.sha256(json.dumps(materials, sort_keys=True).encode()).hexdigest(),
            'vertices': len(me.vertices),
            'polygons': len(me.polygons),
            'linked': bool(ob.users_scene),
        }
    out[side] = objects
with open(args['output'], 'w', encoding='utf-8') as stream:
    json.dump(out, stream)
'''


def inventory(source, placed, blender, workdir):
    script = workdir / 'inventory.py'
    destination = workdir / 'inventory.json'
    script.write_text(INVENTORY_WORKER, encoding='utf-8')
    job = {'source': str(source), 'placed': str(placed), 'output': str(destination)}
    result = subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '2',
                             '--python', str(script), '--', json.dumps(job)],
                            capture_output=True, text=True, timeout=120)
    if result.returncode or not destination.exists():
        raise ValueError('Composite mesh inventory failed: ' + result.stdout[-1000:] + result.stderr[-1000:])
    return json.loads(destination.read_text(encoding='utf-8'))


def check_inventory(names, groups, actual):
    failures = []
    if set(actual['source']) != set(names):
        failures.append('Source report does not cover the exact saved source mesh inventory')
    unexpected = [name for name in actual['placed']
                  if any(name.startswith(group + '__') for group in groups) and name not in names]
    if unexpected:
        failures.append('Unregistered placed component meshes: ' + ', '.join(unexpected))
    for name in names:
        if name not in actual['source'] or name not in actual['placed']:
            failures.append('Missing source or placed mesh: ' + name)
            continue
        src, dst = actual['source'][name], actual['placed'][name]
        if not dst['linked']:
            failures.append('Placed component not linked to a saved scene: ' + name)
        for key in ('uv_sha256', 'material_sha256', 'vertices', 'polygons'):
            if src[key] != dst[key]:
                failures.append(name + ': changed ' + key)
    return failures


def run_component(source, placed, name, destination, blender):
    spec = importlib.util.spec_from_file_location('rigid_fit', ROOT / 'Pipeline/qa/gate_rigid_fit.py')
    rigid = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rigid)
    scratch = destination.parent / (destination.stem + '-data')
    scratch.mkdir()
    args = argparse.Namespace(source=str(source), placed=str(placed), source_object=name,
                              placed_object=name, blender=blender)
    src, dst, meta, _ = rigid.extract(args, scratch)
    result = rigid.judge(src, dst, meta, 0.05)
    result.update({'schema': 'rigid-fit-verdict-v1', 'tolerance_mm': 0.05})
    for side, path in (('source', source), ('placed', placed)):
        result[side] = {'file': str(path), 'file_sha256': sha256(path), 'object': name, **meta[side]}
    destination.write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


def evaluate(source, report_path, placed, output, blender=BLENDER):
    source, placed, report_path, output = map(lambda p: Path(p).resolve(),
                                             (source, placed, report_path, output))
    if source == placed:
        raise ValueError('Fit must be a separate saved artifact')
    if any((placed.parent / filename).exists() for filename in ('conform.json', 'instances.json')):
        raise ValueError('Composite rigid fit does not accept conform or implicit instance overrides')
    before = {str(p): sha256(p) for p in (source, placed, report_path)}
    report = json.loads(report_path.read_text(encoding='utf-8'))
    names, groups = source_names(report, source)
    output.parent.mkdir(parents=True, exist_ok=True)
    scratch = output.parent / ('composite-fit-' + uuid.uuid4().hex)
    scratch.mkdir()
    actual = inventory(source, placed, blender, scratch)
    failures = check_inventory(names, groups, actual)
    verdicts = {}
    if not failures:
        for index, name in enumerate(names):
            destination = output.parent / (output.stem + f'-component-{index:03d}.json')
            if destination.exists():
                raise ValueError('Use a fresh verdict path; component receipt already exists')
            try:
                result = run_component(source, placed, name, destination, blender)
            except (OSError, ValueError, RuntimeError, KeyError) as exc:
                failures.append(name + ': rigid gate failed: ' + str(exc))
                continue
            verdicts[name] = {'path': str(destination), 'sha256': sha256(destination)}
            if result.get('status') != 'pass' or result.get('mode') != 'rigid':
                failures.append(name + ': not a rigid pass')
            for side, path in (('source', source), ('placed', placed)):
                if (result[side].get('object') != name
                        or result[side].get('file_sha256') != before[str(path)]):
                    failures.append(name + ': rigid receipt input mismatch')
    if {p: sha256(p) for p in before} != before:
        failures.append('An input changed while the composite gate ran')
    result = {
        'schema': 'composite-rigid-fit-verdict-v1',
        'status': 'fail' if failures else 'pass',
        'failures': failures,
        'source': {'file': str(source), 'sha256': before[str(source)]},
        'placed': {'file': str(placed), 'sha256': before[str(placed)]},
        'source_report': {'file': str(report_path), 'sha256': before[str(report_path)]},
        'objects': names,
        'inventory': actual,
        'rigid_verdicts': verdicts,
        'scope': 'Every composite mesh rigidly placed with unchanged UV and materials; no artistic or contact acceptance',
    }
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'source-report', 'placed', 'output'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--blender', default=BLENDER)
    args = parser.parse_args(argv)
    try:
        result = evaluate(args.source, args.source_report, args.placed, args.output, args.blender)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}))
        return 2
    print(json.dumps({'status': result['status'], 'failures': result['failures']}))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
