"""Render immutable original highs inside the runner's assembled-high attempt."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.production.run import Production, BLENDER, run_bounded, sha256


def validate_composite_instances(production, part):
    """Fit endpoints must still include every object of their composite source."""
    if not any(stage['id'] == 'source' for stage in production.stages(part['id'])):
        return
    state = production.state(part['id'], 'source')
    reports = state['artifacts'].get('report', [])
    if len(reports) != 1:
        raise ValueError('Expected one registered source report: ' + part['id'])
    artifact = reports[0]
    path = (ROOT / artifact['path']).resolve()
    if not path.is_file() or sha256(path) != artifact['sha256']:
        raise ValueError('Missing or changed source report: ' + part['id'])
    report = json.loads(path.read_text(encoding='utf8'))
    if report.get('method') != 'composite':
        return
    components = report.get('high', {}).get('components')
    if not isinstance(components, list) or not components:
        raise ValueError('Missing composite object inventory: ' + part['id'])
    names = [component.get('name') for component in components]
    if any(not isinstance(name, str) or not name for name in names) or len(names) != len(set(names)):
        raise ValueError('Invalid composite object inventory: ' + part['id'])
    objects = [instance.get('object') for instance in part.get('instances', [])]
    if len(objects) != len(names) or any(objects.count(name) != 1 for name in names):
        raise ValueError('Assembly must include every composite object exactly once: ' + part['id'])


def validate_sources(production, manifest):
    """Require exact complete registered endpoint sources, not a free-form source list."""
    config, assembly = production.assembled_config()
    production.assembled_inputs()
    expected = {p['id']: p for p in production.pieces
                if p['id'] != assembly and p['kind'] not in config.get('after_checkpoint_kinds', [])}
    support = {}
    if config.get('slice_end') == 'base':
        support = {pid: p for pid, p in expected.items() if p['kind'] == production.recipe['slice_kind']}
        expected = {pid: p for pid, p in expected.items() if pid not in support}
    inventory = manifest['inventory']
    parts = manifest['parts']
    if len(inventory) != len(set(inventory)) or set(inventory) != set(expected):
        raise ValueError('Inventory must list every runner part exactly once')
    if len(parts) != len(expected) or {p['id'] for p in parts} != set(expected):
        raise ValueError('Manifest must include every runner part exactly once')
    support_sources = manifest.get('support_sources', [])
    if len(support_sources) != len(support) or {p['id'] for p in support_sources} != set(support):
        raise ValueError('Manifest must pin every hidden donor support exactly once')
    if any(p.get('instances') for p in support_sources):
        raise ValueError('Hidden donor support cannot contain rendered instances')
    for part in parts + support_sources:
        definition = {**expected, **support}[part['id']]
        endpoint = config['prerequisites'][definition['kind']]
        state = production.state(part['id'], endpoint)
        source = Path(part['source']).resolve()
        registered = {Path(ROOT / artifact['path']).resolve(): artifact['sha256']
                      for files in state['artifacts'].values() for artifact in files
                      if artifact['path'].endswith('.blend')}
        if source not in registered or sha256(source) != registered[source] or part['sha256'] != registered[source]:
            raise ValueError('Unregistered or changed high source: ' + part['id'])
        if part['source_status'] != 'pass':
            raise ValueError('Only passed sources may enter production assembly')
        if part in parts:
            validate_composite_instances(production, part)
    reference = manifest['reference']
    canonical = (production.creature / production.refs['canonical']).resolve()
    if Path(reference['path']).resolve() != canonical or reference['sha256'] != sha256(canonical):
        raise ValueError('Assembly reference must be the registered canonical image')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--creature', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--manifest', required=True)
    args = parser.parse_args(argv)
    production = Production(Path(args.creature).resolve())
    _, piece = production.assembled_config()
    production.can(piece, 'assembled_high')
    state = production.state(piece, 'assembled_high')
    out = Path(args.out).resolve()
    if production.attempt_dir(piece, 'assembled_high', state['attempt']).resolve() != out:
        raise ValueError('Output must be the exact open assembled-high attempt')
    manifest_path = Path(args.manifest).resolve()
    if not manifest_path.is_relative_to(out):
        raise ValueError('Assembly manifest must belong to the open attempt')
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    validate_sources(production, manifest)
    remaining = (datetime.fromisoformat(state['deadline']) - datetime.now(timezone.utc)).total_seconds()
    if remaining <= 0:
        raise ValueError('Assembled-high deadline exhausted')
    command = [BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python',
               str(ROOT / 'Pipeline/assembly/assembled_high_blender.py'), '--',
               '--manifest', str(manifest_path), '--output', str(out)]
    code, seconds, timed_out = run_bounded(command, os.environ.copy(), out / 'assembly-render.log', min(remaining, 600))
    production.can(piece, 'assembled_high')
    validate_sources(production, manifest)
    print(json.dumps({'exit_code': code, 'seconds': seconds, 'timed_out': timed_out}))
    return code or int(timed_out)


if __name__ == '__main__':
    raise SystemExit(main())
