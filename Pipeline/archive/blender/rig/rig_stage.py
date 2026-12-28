"""Stage body/rig of the humanoid route: the low keeps the base's skeleton and weights (the MetaHuman conform of the
low_uv stage), limited to the influence count, and passes a range-of-motion test on the UE humanoid skeleton.

  python Pipeline/rig/rig_stage.py --out DIR --low LOW.blend --name Walker [--influences 8] [--gpu]

Steps, each timed into DIR/rig/report.json:
  1. Blender: Pipeline/rig/rig_stage_blender.py writes DIR/rig/<name>_Rig.blend (weights limited to --influences per
     vertex over the deform bones and normalized), DIR/rig/weights.json, the ROM input DIR/rom/rom-input.blend (the body
     sets joined and welded, ROM_ region groups) and the pose set DIR/rom/pose-set.json generated from the skeleton.
  2. Blender: Pipeline/rig/rom_gate.py measures every pose against the approved reference: inverted and degenerate triangles, edge stretch, band
     volume and sections, armpit collapse, the self-intersections each pose adds, weight hygiene and the region
     contract) and renders the fixed views under the ref_match preset into DIR/rom/<pose>/<view>.png.
  3. The boards DIR/review/rom-<view>.png: every pose of one view in a labelled grid.
--influences 8 is the commercial standard, measured on creatures approved by the asset stores (at most 8 per vertex on
three of them, 9 and 10 on two), and the MetaHuman's own.
Exit 0 when the ROM report's technical_status is pass, 1 otherwise, 2 on bad input.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "rig-stage",
  "stages": ["rig"],
  "status": "candidate",
  "runtime": "System Python 3 with Pillow; Blender 5.2 headless (Cycles on the GPU with --gpu)",
  "inputs": {"low": "the low_uv stage's <name>_Low.blend (sets bound to the base armature)", "out": "attempt folder", "name": "character name"},
  "outputs": {"rigged": "DIR/rig/<name>_Rig.blend", "rom": "DIR/rom/rom-report.json", "board": "DIR/review/rom-<view>.png", "report": "DIR/rig/report.json"},
  "effects": {"files": "writes DIR/rig, DIR/rom, DIR/review", "shared_app": false},
  "usage": "python Pipeline/rig/rig_stage.py --out DIR --low LOW.blend --name Walker --gpu",
  "archetypes": ["humanoid"],
  "limits": ["The ROM mesh is the body sets; the head and its facial rig are not posed", "Linear blend skinning in Blender: the engine's corrective bones and pose drivers are not evaluated", "A retargeted walk is the engine_check stage's"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
RIG = ROOT / 'Pipeline/rig'
TILE = 360


class Failed(Exception):
    pass


def blender(blend, script, script_args, log, timeout_min):
    argv = [str(BLENDER), '-b'] + ([str(blend)] if blend else []) + ['--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, script_args)]
    started = time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(str(a) for a in argv) + '\n')
        stream.flush()
        proc = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, text=True,
                                creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        try:
            proc.wait(timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            proc.kill()
            raise Failed(f'Blender timed out after {timeout_min} min on {Path(script).name}')
    if proc.returncode != 0:
        tail = Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'{Path(script).name} failed (exit {proc.returncode}): ' + ' | '.join(tail))
    return time.time() - started


def last_json(log, prefix):
    for line in reversed(Path(log).read_text(encoding='utf8', errors='replace').splitlines()):
        if line.startswith(prefix + ' '):
            return json.loads(line[len(prefix) + 1:])
    raise Failed(f'no {prefix} line in {log}')


def board_layout(pose_ids, columns=6):
    """(pose id, column, row) of each tile of a board, in pose order; pure, for the tests."""
    return [(p, i % columns, i // columns) for i, p in enumerate(pose_ids)]


def boards(rom_dir, review_dir, rom_report):
    """One board per view: every pose's render of that view, labelled with the pose id and its status."""
    from PIL import Image, ImageDraw
    poses = rom_report['poses']
    views = [v['id'] for v in rom_report['pose_set']['views']]
    written = []
    for view in views:
        layout = board_layout([p['id'] for p in poses])
        columns = max(c for _, c, _ in layout) + 1
        rows = max(r for _, _, r in layout) + 1
        board = Image.new('RGB', (columns * TILE, rows * (TILE + 24)), (32, 32, 32))
        draw = ImageDraw.Draw(board)
        for (pid, c, r), pose in zip(layout, poses):
            path = rom_dir / pid / f'{view}.png'
            if path.is_file():
                board.paste(Image.open(path).convert('RGB').resize((TILE, TILE)), (c * TILE, r * (TILE + 24) + 24))
            colour = (120, 220, 120) if pose['status'] == 'pass' else (240, 200, 90) if pose['status'] == 'pending' else (240, 90, 90)
            draw.text((c * TILE + 6, r * (TILE + 24) + 5), f'{pid} {pose["status"]}', fill=colour)
        out = review_dir / f'rom-{view}.png'
        board.save(out)
        written.append(str(out))
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--low', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--influences', type=int, default=8)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--reference', default=str(RIG / 'rom_reference_humanoid.json'),
                        help="the approved reference measured by the same gate")
    a = parser.parse_args(argv)
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    if not low.is_file() or not re.fullmatch(r'[A-Za-z0-9_-]+', a.name) or not 1 <= a.influences <= 12:
        print('INVALID: --low must be a .blend, --name letters, digits, _ or -, --influences 1-12')
        return 2
    if not BLENDER.is_file():
        print(f'INVALID: Blender {BLENDER} missing')
        return 2
    for folder in ('rig', 'rom', 'review'):
        (out / folder).mkdir(parents=True, exist_ok=True)
    log = out / 'rig' / 'tool.log'
    log.write_text('', encoding='utf8')
    report = {'status': 'fail', 'name': a.name, 'low': str(low), 'influences': a.influences, 'reference': a.reference, 'timings_s': {}, 'failures': []}
    try:
        report['timings_s']['build_s'] = round(blender(low, RIG / 'rig_stage_blender.py', ['--out', out, '--name', a.name, '--influences', a.influences]
                                                       + (['--reference', a.reference] if a.reference else []), log, 20), 1)
        build = last_json(log, 'RIG_BUILD')
        report['build'] = build
        rom_args = ['--blend', out / 'rom' / 'rom-input.blend', '--armature', build['armature'], '--mesh', build['rom_mesh'],
                    '--pose-set', out / 'rom' / 'pose-set.json', '--out-dir', out / 'rom'] + (['--gpu'] if a.gpu else []) + (['--reference', a.reference] if a.reference else [])
        report['timings_s']['rom_s'] = round(blender(None, RIG / 'rom_gate.py', rom_args, log, 120), 1)
        rom = json.loads((out / 'rom' / 'rom-report.json').read_text(encoding='utf8'))
        report['rom'] = {'technical_status': rom['technical_status'], 'weight_status': rom['weight_status'], 'render_device': rom.get('render_device'),
                         'neutral_intersections': rom.get('neutral_intersections', {}).get('pair_count'),
                         'poses': {p['id']: {'status': p['status'], 'failed': [k for k, v in p['checks'].items() if v != 'pass']} for p in rom['poses']},
                         'weights': {k: rom['weights'][k] for k in ('max_influences', 'influence_limit', 'over_influence_limit_vertices', 'unweighted_vertices',
                                                                       'sum_error_over_limit_vertices', 'cross_digit_vertices', 'opposite_limb_vertices')
                                     if k in rom['weights']}}
        report['boards'] = boards(out / 'rom', out / 'review', rom)
        if rom['technical_status'] != 'pass':
            report['failures'].append(f"ROM {rom['technical_status']}: " + '; '.join(f'{k} {v["failed"]}' for k, v in report['rom']['poses'].items() if v['status'] != 'pass')
                                      + ('' if rom['weight_status'] == 'pass' else f"; weights {rom['weight_status']}"))
        report['status'] = 'pass' if not report['failures'] else 'fail'
    except Failed as exc:
        report['failures'].append(str(exc))
    (out / 'rig' / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print(f'{report["status"].upper()}: {out / "rig" / "report.json"}' + ('' if report['status'] == 'pass' else ': ' + '; '.join(report['failures'])[:2000]))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
