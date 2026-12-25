"""Rig stage of a heavy quadruped that carries a dome of brood pits: skeleton, weights, ROM renders.
Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/dome_quadruped_rig_stage.py --out {out} --low LOW.blend --contract C.json --plan PLAN.json [--influences 8] [--timeout-min 25]

1. hexapod_rig_blender.py --skeleton dome_quadruped_skeleton.py on the low; PLAN.json (<creature>/Concept/rig-plan-v<N>.json) names the sealed pits. The open pits measured on the body must be the
   contract's construction_counts.open_pits when it names them, and each has its socket.
2. quadruped_rom_blender.py with the poses below: edge stretch, triangles turned inside out and new self-intersections per
   pose, renders from the left side, the front three-quarter and the rear three-quarter of the other side.
3. {out}/rig/rom/<pose>-<view>.png with the bones drawn over them, {out}/review/rom-<view>.png and rom-weights.png, and
   {out}/review/look-<n>.png: the same pictures four to a page at the 1024 px the runner sends to a reviewer.
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json. Exit 0 on pass, 1 on fail, 2 on bad input."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common

RIG = Path(__file__).resolve().parent
BUILD, ROM, LIMITS = RIG / 'hexapod_rig_blender.py', RIG / 'quadruped_rom_blender.py', base.LIMITS
REAR = {'rear_three_quarter': 225}                     # from behind its right side: the pits, hips and shoulders the other two cameras do not see
VIEWS = (*base.VIEWS, *REAR)
SEALED, OPENED = 0.22, 0.25                            # how far a sealed membrane and the floor of an open pit push out, share of the pit's radius


def poses(bones, info):
    """X turns in the side plane (positive: a hanging leg steps forward, the head rises), Y rolls about the long axis, Z
    turns about the vertical, all as in quadruped_rom_blender.py. The shovel is shut, so the head digs instead of biting."""
    push = {name: ['MOVE', [round(float(c) * p['radius'] * (OPENED if p['open'] else SEALED), 4) for c in p['normal']]] for name, p in info['pits'].items()}
    both = lambda turns: {f'{bone}_{s}': turn for s in 'lr' for bone, turn in turns.items()}
    look = lambda s: {'chest': ['Z', 2 * s], 'neck': ['MOVE', [0, round(-0.052 * info['height'], 4), 0]], 'head': ['Z', 7 * s]}
    return {'rest': {},
            'fore_step': {'upperarm_l': ['X', 16], 'forearm_l': ['X', -28], 'hand_l': ['X', 14]},
            'hind_step': {'thigh_l': ['X', 14], 'shin_l': ['X', -26], 'foot_l': ['X', 14]},
            'crouch': both({'upperarm': ['X', 8], 'forearm': ['X', -20], 'hand': ['X', 12], 'thigh': ['X', 8], 'shin': ['X', -20], 'foot': ['X', 12]}),
            'head_dig': {'neck': ['X', -6], 'head': ['X', -12]},
            # the wings of the head plate lie on the side plates: the head comes forward to turn
            'head_left': look(1), 'head_right': look(-1),
            'dome_sway': {'dome_01': ['Y', 4], 'dome_02': ['Y', 6], 'belly': ['MOVE', [0.02 * info['height'], 0, -0.02 * info['height']]]},
            'pits_swell': push,
            'toes_grip': {name: ['X', -14] for name in bones if name.startswith('toe_')}}


def pages(tiles, folder, side=1024):
    """look-<n>.png, two by two: a reviewer gets every picture at half the side of a page and not at a quarter of it."""
    from PIL import Image, ImageDraw
    w = side // 2
    h, names = w * 3 // 4, []
    for n in range(0, len(tiles), 4):
        sheet = Image.new('RGB', (side, 2 * h), (40, 40, 44))
        draw = ImageDraw.Draw(sheet)
        for i, (label, path) in enumerate(tiles[n:n + 4]):
            with Image.open(path) as image:
                sheet.paste(image.convert('RGB').resize((w, h), Image.Resampling.LANCZOS), (i % 2 * w, i // 2 * h))
            draw.text((i % 2 * w + 8, i // 2 * h + 6), label, fill=(0, 0, 0))
        names.append(folder / f'look-{n // 4 + 1}.png')
        sheet.save(names[-1])
    return names


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    named = (json.loads(Path(a.contract).read_text(encoding='utf8')).get('construction_counts') or {}).get('open_pits')
    plan = Path(a.plan).resolve()
    if not plan.is_file():
        raise ValueError(f'--plan not found: {plan}')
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
              'stage': {'low': str(low), 'low_sha256': base.digest(low), 'contract': str(a.contract), 'contract_sha256': base.digest(a.contract),
                        'plan': str(plan), 'plan_sha256': base.digest(plan)}}
    try:
        common.blender(None, BUILD, ['--low', low, '--out', rig, '--influences', a.influences, '--skeleton', 'dome_quadruped_skeleton.py', '--plan', plan], rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['sockets'] = sorted(n for n in build['bones'] if n.startswith('socket_'))
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        found = build['measurement']['open_pits']
        if isinstance(named, int) and found != named:
            report['failures'].append(f'{found} open pits measured on the body, the contract says {named}')
        if build['deform_bones_without_vertices']:
            report['failures'].append('bones that move nothing: ' + ', '.join(build['deform_bones_without_vertices']))
        pose_set = poses(build['bones'], build['measurement'])
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'skinned': True, 'views': REAR}, indent=1), encoding='utf8')
        work = rig / 'work' / 'rom'
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', work, '--poses', rom / 'poses.json'], rig / 'rom.log', left())
        measured = base.read_json(work / 'rom-report.json')
        lines = base.read_json(work / 'review' / 'rom-bones.json')
        report['rom'] = {pose: measured[pose] for pose in pose_set}
        report['rom_status'] = measured['technical_status']
        failed = [pose for pose in pose_set if measured[pose]['technical_status'] != 'pass']
        report['boards'], look = {}, []
        for view in VIEWS:
            tiles = []
            for pose in pose_set:
                name = f'rom-{pose}-{view}.png'
                base.overlay(work / 'review' / name, lines[name], rom / f'{pose}-{view}.png')
                tiles.append((pose + ('  FAIL' if pose in failed else ''), rom / f'{pose}-{view}.png'))
            base.board(tiles, out / 'review' / f'rom-{view}.png')
            report['boards'][view] = str(out / 'review' / f'rom-{view}.png')
            look += [(f'{label}, {view}', path) for label, path in tiles]
        report['look'] = len(pages(look, out / 'review'))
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
    p.add_argument('--plan', required=True, help='the creature rig plan: its sealed pits')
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
