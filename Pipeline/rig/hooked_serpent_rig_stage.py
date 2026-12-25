"""Rig stage of a hooked serpent (a legless body on rows of rib hooks, two separate mandibles, a roof of loose slabs, a tail
spike): skeleton, weights, ROM measures and boards. Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/hooked_serpent_rig_stage.py --out {out} --low LOW.blend [--contract C.json] [--influences 8] [--timeout-min 40]

LOW.blend: one mesh <Name>_Low, metres, with the physical part of every face (face attribute UV_region, mesh property
part_names). {out} must be a fresh folder. The contract is only recorded: the hooks of this body are counted on the mesh.
1. hexapod_rig_blender.py --skeleton hooked_serpent_skeleton.py builds armature and weights.
2. quadruped_rom_blender.py measures the poses below with the limits of the serpent stage: edge stretch, triangles turned
   inside out, new self-intersections; renders from the side and the front three-quarter.
3. hooked_serpent_looks_blender.py draws what those two views hide (top, front, mouth) and stores the posed vertices;
   hooked_serpent_measures.py turns them into the numbers of this body: stretch of roof and skin, crossings by kind.
Writes {out}/rig/rig.blend, {out}/rig/rig-report.json, {out}/rig/rom/<pose>-<view>.png, {out}/review/rom-<view>.png,
rom-looks.png and rom-weights.png. Exit 0 on pass, 1 on fail, 2 on bad input.
poses() is also read by hooked_serpent_skeleton.py and, inside Blender, by Pipeline/engine/export_rom_blender.py: no scipy here."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common
    from .serpent_rig_stage import BUILD, LIMITS, ROM, VIEWS
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common
    from serpent_rig_stage import BUILD, LIMITS, ROM, VIEWS

RIG = Path(__file__).resolve().parent
SIDES = (('l', 1), ('r', -1))
BONE = 0.118        # metres, the length a body bone aims at (the distance of the hooks at the front)
COIL, TUCK = 7.0, 30.0                       # degrees per BONE of length at the widest place of the body; fold of the inner hooks
FLARE = 45.0                                 # degrees the hooks of the neck open outward in the raised pose
RISE, RISE_JOINTS = 80.0, 6                  # degrees of each of the two bends of the raised pose, joints they are spread over
HUMP, HUMP_JOINTS = 12.0, 4                  # degrees per joint of the gather, joints of each of its four bends
SWING = 24.0                                 # degrees a hook swings to each side of rest


def poses(bones, limits):
    """The ROM set. X turns in the side plane (positive lifts what lies in front of the joint and swings a hanging hook
    forward), Y rolls about the long axis, Z turns about the vertical (positive to the creature's left), as in
    quadruped_rom_blender.py; a list [x, y, z] is an axis of its own. The chain runs from the hub to both ends, so the two
    halves turn in opposite senses to close one arc. limits: the measurement of skeleton.json, of which hook_swing_limit_deg
    (how far a hook bone may swing) and bend_limit_deg (how far a joint may bend sideways) are kept."""
    chain = sorted(n for n in bones if n.startswith('body_'))
    hub = next(n for n in chain if bones[n]['parent'] == 'root')
    front, rear = [n for n in chain if n < hub][::-1] + ['head'], [n for n in chain if n > hub] + ['tail']      # both away from the hub
    hooks = [n for n in bones if n.startswith('hook_')]
    size = {n: abs(bones[n]['tail'][1] - bones[n]['head'][1]) for n in chain}
    body = {h: bones[h]['parent'] for h in hooks}

    def around(n):
        """Length a joint bends: half of the bone in front of it and half of the bone behind, metres."""
        return (size.get(n, 0.5 * BONE if n == 'tail' else 1.4 * BONE) + size.get(bones[n]['parent'], BONE)) / 2

    def coil(sign):
        """The turn goes with the length of the bone, so the arc is even; what a joint cannot take before two hooks meet
        goes to the joints of the same half that have room. The hooks of the inner side fold under the body."""
        out, heading, room = {}, {hub: 0.0}, limits['bend_limit_deg']
        for half, way in ((front, 1), (rear, -1)):
            total = 0.0
            wish = np.array([COIL * around(n) / BONE for n in half])
            most = np.array([room[n] for n in half])
            steps = np.minimum(wish, most)
            for _ in range(20):
                free = (steps < most - 1e-6) * wish
                steps = np.minimum(steps + (wish.sum() - steps.sum()) * free / max(free.sum(), 1e-9), most)
            for n, step in zip(half, steps):
                step = float(step)
                total += way * step
                out[n], heading[n] = ['Z', sign * way * step], total
        for h in hooks:
            inner = (h[-1] == 'l') == (sign > 0)
            a = np.radians(sign * heading[body[h]])
            along = [-float(np.sin(a)), float(np.cos(a)), 0.0]           # the long axis of that part of the body in the coil
            out[h] = [along, (TUCK if inner else -0.4 * TUCK) * (1 if h[-1] == 'l' else -1)]
        return out

    def rise():
        """The cobra of the concept: a bend up, a short straight neck, a bend forward that brings the head back to level."""
        up, over = front[:RISE_JOINTS], front[-RISE_JOINTS:]
        part = lambda half: {n: around(n) / sum(around(m) for m in half) * RISE for n in half}
        out = {n: ['X', part(up).get(n, 0.0) - part(over).get(n, 0.0)] for n in front}
        heading = 0.0
        for n in front[:-1]:                                             # the ribs of the neck spread like a hood where the throat bends in
            heading += out.get(n, ['X', 0.0])[1]
            open_ = FLARE * min(1.0, (front.index(n) - RISE_JOINTS + 2) / 3)
            for h in hooks:
                if body[h] == n and open_ > 0:
                    a = np.radians(heading)
                    out[h] = [[0.0, float(np.cos(a)), -float(np.sin(a))], -open_ if h[-1] == 'l' else open_]
        return {n: t for n, t in out.items() if t[1]}

    def hump():
        """The gather of a crawl: the middle lifted, both ends flat on the ground."""
        out, lift = {}, 0.0
        for half in (front, rear):
            heading, drop = 0.0, 0.0
            for i, n in enumerate(half[:2 * HUMP_JOINTS]):
                step = -HUMP if i < HUMP_JOINTS else HUMP
                out[n] = ['X', step if half is front else -step]
                heading += step
                drop -= size.get(n, 0.1) * np.sin(np.radians(heading))
            lift = max(lift, drop)
        return {hub: ['MOVE', [0, 0, round(float(lift), 4)]], **out}
    side = lambda bone, axis, turn, mirrored: {f'{bone}_{s}': [axis, turn * (sign if mirrored else 1)] for s, sign in SIDES}
    swing = lambda way: {h: ['X', way * limits['hook_swing_limit_deg'][h]] for h in hooks}
    return {'rest': {},
            'gape': {'head': ['X', 10], **side('mandible_01', 'Z', 13, True), **side('mandible_02', 'X', -9, False), 'flap_01': ['X', -8], 'flap_02': ['X', -10]},
            'bite': {**{f'mandible_01_{s}': [[-24.0, 0.0, -8.0 * sign], float(np.hypot(24, 8))] for s, sign in SIDES},      # up and inward at once
                     **side('mandible_02', 'Z', -24, True), 'flap_01': ['X', 16], 'flap_02': ['X', 20]},
            'coil_left': coil(1), 'coil_right': coil(-1), 'raised': rise(), 'arch_up': hump(),
            'hooks_forward': swing(1), 'hooks_back': swing(-1)}


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('--low must be an existing .blend file')
    if not 1 <= a.influences <= 8:
        raise ValueError('--influences must be 1-8')
    rig, rom = out / 'rig', out / 'rig' / 'rom'
    if (rig / 'rig.blend').exists():
        raise ValueError('a fresh folder is required (rig/rig.blend exists)')
    rom.mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(exist_ok=True)
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'limits': LIMITS, 'stage': {'low': str(low), 'low_sha256': base.digest(low)}}
    if a.contract:
        report['stage'].update(contract=str(a.contract), contract_sha256=base.digest(a.contract))
    try:
        common.blender(None, BUILD, ['--low', low, '--out', rig, '--influences', a.influences, '--skeleton', 'hooked_serpent_skeleton.py'], rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        pose_set = poses(build['bones'], build['measurement'])
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'skinned': True}, indent=1), encoding='utf8')
        work = rig / 'work' / 'rom'
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', work, '--poses', rom / 'poses.json'], rig / 'rom.log', left())
        measured, lines = base.read_json(work / 'rom-report.json'), base.read_json(work / 'review' / 'rom-bones.json')
        report['rom'] = {pose: measured[pose] for pose in pose_set}
        report['rom_status'] = measured['technical_status']
        failed = [pose for pose in pose_set if measured[pose]['technical_status'] != 'pass']
        for view in VIEWS:
            tiles = []
            for pose in pose_set:
                name = f'rom-{pose}-{view}.png'
                base.overlay(work / 'review' / name, lines[name], rom / f'{pose}-{view}.png')
                tiles.append((pose + ('  FAIL' if pose in failed else ''), rom / f'{pose}-{view}.png'))
            base.board(tiles, out / 'review' / f'rom-{view}.png', 3)
        base.board([(view, work / 'review' / f'weights-{view}.png') for view in VIEWS], out / 'review' / 'rom-weights.png', 2)
        common.blender(None, RIG / 'hooked_serpent_looks_blender.py', ['--rig', rig / 'rig.blend', '--poses', rom / 'poses.json', '--out', work / 'looks'], rig / 'looks.log', left())
        looks = base.read_json(work / 'looks' / 'looks.json')
        for name in looks:
            shutil.copy(work / 'looks' / f'{name}.png', rom / f'look-{name}.png')
        base.board([(name, rom / f'look-{name}.png') for name in looks], out / 'review' / 'rom-looks.png', 3)
        subprocess.run([sys.executable, str(RIG / 'hooked_serpent_measures.py'), str(work / 'looks' / 'posed.npz'), str(work / 'body.json')], check=True)
        report['body_measures'] = base.read_json(work / 'body.json')
        if build['unweighted_vertices']:
            report['failures'].append(f"{build['unweighted_vertices']} unweighted vertices")
        if build['max_influences'] > a.influences:
            report['failures'].append(f"{build['max_influences']} influences on a vertex, limit {a.influences}")
        if failed:
            report['failures'].append('ROM limits exceeded: ' + ', '.join(failed))
    except (common.Failed, OSError, KeyError, subprocess.CalledProcessError) as exc:
        report['failures'].append(str(exc))
    if base.digest(low) != report['stage']['low_sha256']:
        report['failures'].append('the low changed during the stage')
    if not a.keep_work:
        shutil.rmtree(rig / 'work', ignore_errors=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (rig / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG STAGE', report['status'], '; '.join(report['failures']), report['elapsed_seconds'], 's')
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--low', required=True)
    p.add_argument('--contract', help='recorded with its digest, not read')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--timeout-min', type=float, default=40)
    p.add_argument('--keep-work', action='store_true', help='keep rig/work (raw renders and posed vertices)')
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
