"""Rig stage of a winged biped (two legs, forelimbs that are wings with struts and a skin): skeleton, weights and the ROM.
Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/winged_biped_rig_stage.py --out {out} --low LOW.blend --contract C.json [--influences 8]
         [--plan PLAN.json] [--timeout-min 25] [--keep-work]

1. winged_biped_rig_blender.py on the low: feet centre to the origin, joints and weights measured by
   winged_biped_skeleton.py from the physical parts the low carries. The contract's construction_counts must say legs 2,
   wings 2 and as many struts as the skeleton found on both sides.
2. quadruped_rom_blender.py with the poses of winged_biped_pose.rom (wings up, down and folded, step, crouch, bite; the
   pleat bones of the skin placed by the same solver the clips use): edge stretch, inverted triangles and new
   self-intersections per pose, renders from the side and the front three-quarter.
3. {out}/rig/rom/<pose>-<view>.png with the bones drawn over them, {out}/review/rom-<view>.png and rom-weights.png.
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json (status, weights, rom, inputs with hashes). Exit 0 on pass, 1 on
fail, 2 on bad input. Numbers and renders are evidence; the look at the ROM and the G2 review judge the skinning."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common, winged_biped_pose as pose_math
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common
    import winged_biped_pose as pose_math

RIG = Path(__file__).resolve().parent
BUILD, ROM, VIEWS, LIMITS = RIG / 'winged_biped_rig_blender.py', RIG / 'quadruped_rom_blender.py', base.VIEWS, {**base.LIMITS, 'inverted_triangles': 40}
ORDER = ('rest', 'wings_up', 'wings_down', 'wings_folded', 'step', 'crouch', 'bite')
# The sculpt has folds narrower than a triangle: up to 40 may turn over in a pose (0.04 % of a 100k low). The skin is tucked
# into the struts, so a flap moves crossings that exist at rest; folding must bring surfaces together: the skin gathers in
# pleats, struts lie side by side, the arm lies on the flank. The skin is two-sided.
POSE_LIMITS = {'wings_up': {'new_intersections': 400}, 'wings_down': {'new_intersections': 400},
               'wings_folded': {'inverted_triangles': 2500, 'new_intersections': 8000}}


def skeleton(report):
    """The skeleton.json view of a rig report: what winged_biped_pose.Rig reads."""
    return {'bones': [{'name': n, **b} for n, b in report['bones'].items()], 'measurement': report['measurement']}


def poses(report):
    """The ROM set as the turns quadruped_rom_blender.py applies."""
    rig = pose_math.Rig(skeleton(report))
    made = pose_math.rom(rig)
    return {name: rig.turns(*made[name]) for name in ORDER}


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    counts = json.loads(Path(a.contract).read_text(encoding='utf8')).get('construction_counts') or {}
    if counts.get('legs') != 2 or counts.get('wings') != 2:
        raise ValueError(f'contract construction_counts must say legs 2 and wings 2, not {counts!r}')
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('--low must be an existing .blend file')
    if not 1 <= a.influences <= 8:
        raise ValueError('--influences must be 1-8')
    plan = Path(a.plan).resolve() if a.plan else None
    if plan and not plan.is_file():
        raise ValueError(f'--plan not found: {plan}')
    rig, rom = out / 'rig', out / 'rig' / 'rom'
    if (rig / 'rig.blend').exists():
        raise ValueError('a fresh attempt folder is required (rig/rig.blend exists)')
    rom.mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(exist_ok=True)
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'limits': LIMITS, 'pose_limits': POSE_LIMITS,
              'stage': {'low': str(low), 'low_sha256': base.digest(low), 'contract': str(a.contract), 'contract_sha256': base.digest(a.contract),
                        'plan': str(plan) if plan else None, 'plan_sha256': base.digest(plan) if plan else None}}
    try:
        argv = ['--low', low, '--out', rig, '--influences', a.influences] + (['--plan', plan] if plan else [])
        common.blender(None, BUILD, argv, rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        pose_set = poses(build)
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'pose_limits': POSE_LIMITS, 'skinned': True},
                                                   indent=1), encoding='utf8')
        work = rig / 'work' / 'rom'
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', work, '--poses', rom / 'poses.json'], rig / 'rom.log', left())
        measured = base.read_json(work / 'rom-report.json')
        lines = base.read_json(work / 'review' / 'rom-bones.json')
        report['rom'] = {pose: measured[pose] for pose in pose_set}
        report['rom_status'] = measured['technical_status']
        failed = [pose for pose in pose_set if measured[pose]['technical_status'] != 'pass']
        report['boards'] = {}
        for view in VIEWS:
            tiles = []
            for pose in pose_set:
                name = f'rom-{pose}-{view}.png'
                base.overlay(work / 'review' / name, lines[name], rom / f'{pose}-{view}.png')
                tiles.append((pose + ('  FAIL' if pose in failed else ''), rom / f'{pose}-{view}.png'))
            base.board(tiles, out / 'review' / f'rom-{view}.png', 4)
            report['boards'][view] = str(out / 'review' / f'rom-{view}.png')
        base.board([(view, work / 'review' / f'weights-{view}.png') for view in VIEWS], out / 'review' / 'rom-weights.png', 2)
        if build['measurement']['struts'] * 2 != counts.get('struts'):
            report['failures'].append(f"{build['measurement']['struts']} struts a side, the contract says {counts.get('struts')} in all")
        if build['unweighted_vertices']:
            report['failures'].append(f"{build['unweighted_vertices']} unweighted vertices")
        if build['max_influences'] > a.influences:
            report['failures'].append(f"{build['max_influences']} influences on a vertex, limit {a.influences}")
        if failed:
            report['failures'].append('ROM limits exceeded: ' + ', '.join(failed))
    except (common.Failed, OSError, KeyError) as exc:
        report['failures'].append(str(exc))
    if base.digest(low) != report['stage']['low_sha256']:
        report['failures'].append('the low changed during the stage')
    if not a.keep_work:
        shutil.rmtree(rig / 'work', ignore_errors=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (rig / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG STAGE', report['status'], '; '.join(report['failures']))
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--low', required=True, help='the low_uv stage low (one mesh <Name>_Low with its part map)')
    p.add_argument('--contract', required=True, help='the creature contract (construction_counts)')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan', help='optional creature rig plan (single joints)')
    p.add_argument('--timeout-min', type=float, default=25)
    p.add_argument('--keep-work', action='store_true', help='pilot runs: keep rig/work (raw ROM renders and reports)')
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
