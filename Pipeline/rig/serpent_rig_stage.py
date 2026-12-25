"""Rig stage of a legless creature with a ringed body, a jaw and hooks round the tail: skeleton, weights, ROM renders.
Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/serpent_rig_stage.py --out {out} --low LOW.blend --contract C.json [--influences 8] [--timeout-min 25]

1. hexapod_rig_blender.py --skeleton serpent_skeleton.py on the low. The rings measured on the body must be the contract's
   construction_counts.rings when it names them.
2. quadruped_rom_blender.py with the poses below: edge stretch, triangles turned inside out and new self-intersections per
   pose, renders from the side and the front three-quarter.
3. {out}/rig/rom/<pose>-<view>.png with the bones drawn over them, {out}/review/rom-<view>.png and rom-weights.png.
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json. Exit 0 on pass, 1 on fail, 2 on bad input."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common

RIG = Path(__file__).resolve().parent
BUILD, ROM, VIEWS, LIMITS = RIG / 'hexapod_rig_blender.py', RIG / 'quadruped_rom_blender.py', base.VIEWS, base.LIMITS
COIL, ARCH, REACH = 11.0, 9.0, 0.16                    # degrees per joint sideways, upward; share of a ring's length


def poses(bones):
    """X turns in the side plane, Z about the vertical, both as in quadruped_rom_blender.py; the chain runs from the hub to
    both ends, so the two halves turn in opposite senses to close one arc."""
    chain = [n for n in bones if n.startswith('body_')]
    hub = next(n for n in chain if bones[n]['parent'] == 'root')
    front, rear = [n for n in chain if n < hub], [n for n in chain if n > hub] + ['tail']
    length = {n: bones[n]['tail'][1] - bones[n]['head'][1] for n in front + rear}

    def bend(axis, deg):
        return {**{n: [axis, deg] for n in front + ['head']}, **{n: [axis, -deg] for n in rear}}

    def slide(share):
        return {**{n: ['MOVE', [0, share * length[n], 0]] for n in front + rear}, 'head': ['MOVE', [0, share * length[front[0]], 0]]}
    def dip(half, more=0.0):
        """How far below the hub the end of one half hangs in the arch, metres."""
        return sum(length[n] * np.sin(np.radians(ARCH * (i + 1))) for i, n in enumerate(half)) + more * np.sin(np.radians(ARCH * (len(half) + 1)))
    skull = abs(bones['head']['tail'][1] - bones['head']['head'][1])
    lift = max(dip(front[::-1], skull), dip(rear))                              # the floor of the engine scene would hide what hangs under it
    hooks = {'hooks_top': ['X', 20], 'hooks_low': ['X', -20], 'hooks_left': ['Z', -20], 'hooks_right': ['Z', 20]}
    return {'rest': {}, 'gape': {'jaw': ['X', -20], 'head': ['X', 8]}, 'bite': {'jaw': ['X', 9]},
            'coil_left': bend('Z', COIL), 'coil_right': bend('Z', -COIL), 'arch_up': {hub: ['MOVE', [0, 0, round(float(lift), 4)]], **bend('X', -ARCH)},
            'stretch': {**slide(REACH), **hooks}, 'squash': slide(-REACH)}


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    rings = (json.loads(Path(a.contract).read_text(encoding='utf8')).get('construction_counts') or {}).get('rings')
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
        common.blender(None, BUILD, ['--low', low, '--out', rig, '--influences', a.influences, '--skeleton', 'serpent_skeleton.py'], rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        found = build['measurement']['rings']
        if isinstance(rings, int) and found != rings:
            report['failures'].append(f'{found} rings measured on the body, the contract says {rings}')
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
