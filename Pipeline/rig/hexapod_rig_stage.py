"""Rig stage of a hexapod with a pressure sac and a plated crust: skeleton, weights and the ROM renders.
Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/hexapod_rig_stage.py --out {out} --low LOW.blend --contract C.json [--influences 8] [--timeout-min 25]

1. hexapod_rig_blender.py on the low: feet centre to the origin, joints and weights measured by hexapod_skeleton.py from
   the physical parts the low carries. The contract's construction_counts.legs must be 6.
2. quadruped_rom_blender.py with the poses below (world-axis turns about each bone's head, or MOVE in metres): edge
   stretch, inverted triangles and new self-intersections per pose against LIMITS, renders from the side and the front
   three-quarter.
3. {out}/rig/rom/<pose>-<view>.png with the bones drawn over them, {out}/review/rom-<view>.png and rom-weights.png.
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json (status, weights, rom, inputs with hashes). Exit 0 on pass, 1 on
fail, 2 on bad input. Numbers and renders are evidence; the look at the ROM and the G2 review judge the skinning."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from pathlib import Path

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common

RIG = Path(__file__).resolve().parent
BUILD, ROM, VIEWS, LIMITS = RIG / 'hexapod_rig_blender.py', RIG / 'quadruped_rom_blender.py', base.VIEWS, base.LIMITS
WHERE = ('front', 'middle', 'rear')
TRIPOD = {'a': (('front', 'l'), ('middle', 'r'), ('rear', 'l')), 'b': (('front', 'r'), ('middle', 'l'), ('rear', 'r'))}
ORDER = ('rest', 'tripod_a', 'tripod_b', 'crouch', 'rear_up', 'swell', 'bite')
SWELL, LIFT = 0.020, 0.005        # metres: sac skin outward at full pressure, crust plates above the skin


def swell(bones, amount, lift=0.0):
    """MOVE of the six pressure bones and of every plate for a sac `amount` metres larger. bones: name -> {head, tail}.
    A plate follows the skin under it: the weighted sum of the pressure moves in its own direction, plus the lift."""
    mid = bones['sac']['tail']
    out, axes = {}, {}
    for name in ('front', 'back', 'left', 'right', 'top', 'low'):
        d = [t - h for h, t in zip(bones[f'sac_{name}']['head'], bones[f'sac_{name}']['tail'])]
        n = math.sqrt(sum(x * x for x in d))
        axes[name] = [x / n for x in d]
        out[f'sac_{name}'] = ['MOVE', [amount * x for x in axes[name]]]
    for name, b in bones.items():
        if not name.startswith('plate_'):
            continue
        d = [h - m for h, m in zip(b['head'], mid)]
        n = math.sqrt(sum(x * x for x in d))
        nn = [t - h for h, t in zip(b['head'], b['tail'])]
        nl = math.sqrt(sum(x * x for x in nn))
        share = {k: max(sum(x * y for x, y in zip(d, a)) / n, 0.0) ** 2 for k, a in axes.items()}
        out[name] = ['MOVE', [sum(0.85 * amount * share[k] * axes[k][i] for k in axes) + lift * nn[i] / nl for i in range(3)]]
    return out


def poses(bones):
    """The ROM set. X turns in the side plane (positive: a hanging bone steps forward, the head rises), Y rolls about the
    body's long axis, Z turns about the vertical (positive toward the creature's left)."""
    sign = {'l': 1, 'r': -1}

    # The sac overhangs the rear legs and the neck stands beside the front ones: a rear claw is lifted by the tibia, not by
    # raising the femur into the sac, and a front leg swings less.
    raise_ = {'front': (-16, -8), 'middle': (-7, -16), 'rear': (-3, -20)}
    swing = {'front': (-10, 8), 'middle': (-14, 7), 'rear': (-9, 7)}

    def tripod(lifted):
        out = {}
        for w in WHERE:
            for s in 'lr':
                up = (w, s) in lifted
                out[f'coxa_{w}_{s}'] = ['Z', swing[w][0 if up else 1] * sign[s]]
                if up:
                    out[f'femur_{w}_{s}'] = ['Y', raise_[w][0] * sign[s]]
                    out[f'tibia_{w}_{s}'] = ['Y', raise_[w][1] * sign[s]]
        return out
    bend = {'front': (-14, 12), 'middle': (-12, 11), 'rear': (-6, 7)}
    crouch = {f'femur_{w}_{s}': ['Y', bend[w][0] * sign[s]] for w in WHERE for s in 'lr'}
    crouch.update({f'tibia_{w}_{s}': ['Y', bend[w][1] * sign[s]] for w in WHERE for s in 'lr'})
    crouch['pelvis'] = ['MOVE', [0, 0, -0.02]]
    rear = {'pelvis': ['X', 16], 'neck': ['X', 8], 'head': ['X', 6]}
    rear.update({f'femur_front_{s}': ['Y', -18 * sign[s]] for s in 'lr'})
    rear.update({f'coxa_{w}_{s}': ['X', -12] for w in ('middle', 'rear') for s in 'lr'})
    bite = {'neck': ['X', 8], 'head': ['X', -10], 'jaw_l': ['Z', 18], 'jaw_r': ['Z', -18]}
    return {'rest': {}, 'tripod_a': tripod(TRIPOD['a']), 'tripod_b': tripod(TRIPOD['b']), 'crouch': crouch, 'rear_up': rear,
            'swell': swell(bones, SWELL, LIFT), 'bite': bite}


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    legs = (json.loads(Path(a.contract).read_text(encoding='utf8')).get('construction_counts') or {}).get('legs')
    if legs != 6:
        raise ValueError(f'contract construction_counts.legs must be 6, not {legs!r}')
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('--low must be an existing .blend file')
    if not 1 <= a.influences <= 8:
        raise ValueError('--influences must be 1-8')
    rig, rom = out / 'rig', out / 'rig' / 'rom'
    if (rig / 'rig.blend').exists():
        raise ValueError('a fresh attempt folder is required (rig/rig.blend exists)')
    rom.mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(exist_ok=True)
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'limits': LIMITS,
              'stage': {'low': str(low), 'low_sha256': base.digest(low), 'contract': str(a.contract), 'contract_sha256': base.digest(a.contract)}}
    try:
        common.blender(None, BUILD, ['--low', low, '--out', rig, '--influences', a.influences], rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        pose_set = poses(build['bones'])
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'skinned': True}, indent=1), encoding='utf8')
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
