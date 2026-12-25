"""Rig stage of a quadruped with back appendage chains (tentacles): skeleton, weights and the ROM renders.
Runner auto stage tool; no ledger writes.

  python Pipeline/rig/chain_quadruped_rig_stage.py --out {out} --low LOW.blend --contract C.json
         [--chain-key tentacles] [--chain-bones 8] [--influences 8] [--plan PLAN.json] [--timeout-min 25]

1. Pipeline/rig/chain_quadruped_rig_blender.py on the low (one mesh <Name>_Low): the feet centre moved to the origin,
   joints and weights measured by Pipeline/rig/chain_quadruped_skeleton.py (appendage chains found as the separate tall
   pieces above the back, --chain-bones bones each; four legs from the feet up; trunk, head and jaw), at most
   --influences weights per vertex. The number of chains is the contract's construction_counts[--chain-key].
   PLAN.json, when the creature has one (<creature>/Concept/rig-plan-v<N>.json), overrides ratios or single joints and
   names the rigid layers of the region ID ("rigid_layers"): ribs and sternum follow the pelvis, the spine and the
   chest only, teeth the neck, the head and the jaw, and the stage fails when one of their vertices does not.
2. Pipeline/rig/quadruped_rom_blender.py with the pose set of this tool (POSES below, built on the chain names of the
   skeleton; world-axis turns about each bone's head): edge stretch, inverted triangles and new self-intersections per
   pose against LIMITS, renders from the side and the front three-quarter.
3. {out}/rig/rom/<pose>-<view>.png: every render with the bones drawn over it; {out}/review/rom-<view>.png: the poses
   of one view in a labelled grid; {out}/review/rom-weights.png: the dominant bone of every vertex.
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json (status, weights, rom, inputs with hashes). Exit 0 on pass,
1 on fail, 2 on bad input. Numbers and renders are evidence; the ROM look and the G2 review judge the skinning.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

try:
    from . import rig_stage as common
except ImportError:
    import rig_stage as common

RIG = Path(__file__).resolve().parent
BUILD = RIG / 'chain_quadruped_rig_blender.py'
ROM = RIG / 'quadruped_rom_blender.py'
VIEWS = ('side', 'three_quarter')
# a skinned body: joints stretch, so a small share of edges may pass 25 %; nothing may turn inside out
LIMITS = {'edges_over_25pct': 0.02, 'inverted_triangles': 0, 'new_intersections': 0}
TILE = 600


def poses(bones, chain_bones):
    """The ROM set on the bones of this skeleton. X turns in the side plane (positive: an upright chain leans back, a
    hanging leg bone steps forward, the head rises), Y rolls about the body's long axis (positive: up toward the
    creature's left), Z turns about the vertical."""
    chains = sorted({name[:-3] for name in bones if name.startswith('chain_') and not name.endswith('_tip')})
    every = lambda turn: {f'{c}_{k:02d}': turn(c) for c in chains for k in range(1, chain_bones + 1)}
    side = lambda c: {'l': 1, 'r': -1, 'c': 0}[c.split('_')[2]]
    return {
        'rest': {},
        'chains_back': every(lambda c: ('X', 10)),
        'chains_forward': every(lambda c: ('X', -10)),
        'chains_spread': every(lambda c: ('Y', 7 * side(c))),
        'fore_step': {'upperarm_l': ('X', 20), 'forearm_l': ('X', -40), 'wrist_l': ('X', 30)},
        'hind_step': {'thigh_l': ('X', 20), 'shin_l': ('X', -35), 'hock_l': ('X', 30)},
        'crouch': {f'{bone}_{s}': turn for s in 'lr' for bone, turn in
                   {'forearm': ('X', -25), 'wrist': ('X', 30), 'shin': ('X', -25), 'hock': ('X', 30)}.items()},
        'bite': {'head': ('X', 10), 'jaw': ('X', -25)},
        'turn': {'spine_02': ('Z', 8), 'chest': ('Z', 8), 'neck': ('Z', 15), 'head': ('Z', 15)},
    }


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    if not Path(path).is_file():
        raise common.Failed(f'missing output: {path}')
    return json.loads(Path(path).read_text(encoding='utf8'))


def overlay(source, lines, target):
    """The ROM render with the bones drawn over it (heads and tails projected by the ROM script, 0..1 from the top left)."""
    from PIL import Image, ImageDraw
    with Image.open(source) as image:
        image = image.convert('RGB')
    w, h = image.size
    draw = ImageDraw.Draw(image)
    for name, head, tail in lines:
        colour = (255, 60, 60) if name.startswith('chain_') else (255, 220, 0)
        a, b = (head[0] * w, head[1] * h), (tail[0] * w, tail[1] * h)
        draw.line([a, b], fill=colour, width=3)
        draw.ellipse([a[0] - 4, a[1] - 4, a[0] + 4, a[1] + 4], fill=(20, 20, 20))
    image.save(target)


def board(tiles, target, columns=3):
    from PIL import Image, ImageDraw
    cells = []
    for label, path in tiles:
        with Image.open(path) as image:
            image = image.convert('RGB')
        image.thumbnail((TILE, TILE))
        cell = Image.new('RGB', (TILE, TILE + 28), (40, 40, 44))
        cell.paste(image, ((TILE - image.width) // 2, 28 + (TILE - image.height) // 2))
        ImageDraw.Draw(cell).text((8, 6), label, fill=(240, 240, 240))
        cells.append(cell)
    rows = -(-len(cells) // columns)
    sheet = Image.new('RGB', (columns * TILE, rows * (TILE + 28)), (40, 40, 44))
    for i, cell in enumerate(cells):
        sheet.paste(cell, ((i % columns) * TILE, (i // columns) * (TILE + 28)))
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    contract = json.loads(Path(a.contract).read_text(encoding='utf8'))
    chains = (contract.get('construction_counts') or {}).get(a.chain_key)
    if type(chains) is not int or chains < 1:
        raise ValueError(f'contract construction_counts.{a.chain_key} must be a positive integer, not {chains!r}')
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('--low must be an existing .blend file')
    if not 1 <= a.influences <= 8 or not 2 <= a.chain_bones <= 16:
        raise ValueError('--influences must be 1-8 and --chain-bones 2-16')
    plan = Path(a.plan).resolve() if a.plan else None
    if plan and not plan.is_file():
        raise ValueError(f'--plan not found: {plan}')
    rig, rom = out / 'rig', out / 'rig' / 'rom'
    if (rig / 'rig.blend').exists():
        raise ValueError('a fresh attempt folder is required (rig/rig.blend exists)')
    rom.mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(exist_ok=True)
    started = time.monotonic()
    deadline = started + a.timeout_min * 60
    left = lambda: max((deadline - time.monotonic()) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'limits': LIMITS,
              'stage': {'low': str(low), 'low_sha256': digest(low), 'contract': str(a.contract),
                        'contract_sha256': digest(a.contract), 'chain_key': a.chain_key, 'chains': chains,
                        'plan': str(plan) if plan else None, 'plan_sha256': digest(plan) if plan else None}}
    try:
        argv = ['--low', low, '--out', rig, '--chains', chains, '--chain-bones', a.chain_bones, '--influences', a.influences]
        common.blender(None, BUILD, argv + (['--plan', plan] if plan else []), rig / 'build.log', left())
        build = read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {'unweighted_vertices': build['unweighted_vertices'], 'max_influences': build['max_influences'],
                             'influence_limit': build['influence_limit']}
        pose_set = poses(build['bones'], a.chain_bones)
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'skinned': True}, indent=1), encoding='utf8')
        work = rig / 'work' / 'rom'
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', work, '--poses', rom / 'poses.json'],
                       rig / 'rom.log', left())
        measured = read_json(work / 'rom-report.json')
        lines = read_json(work / 'review' / 'rom-bones.json')
        report['rom'] = {pose: measured[pose] for pose in pose_set}
        report['rom_status'] = measured['technical_status']
        failed = [pose for pose in pose_set if measured[pose]['technical_status'] != 'pass']
        boards = {}
        for view in VIEWS:
            tiles = []
            for pose in pose_set:
                name = f'rom-{pose}-{view}.png'
                overlay(work / 'review' / name, lines[name], rom / f'{pose}-{view}.png')
                tiles.append((pose + ('' if pose not in failed else '  FAIL'), rom / f'{pose}-{view}.png'))
            board(tiles, out / 'review' / f'rom-{view}.png')
            boards[view] = str(out / 'review' / f'rom-{view}.png')
        board([(view, work / 'review' / f'weights-{view}.png') for view in VIEWS], out / 'review' / 'rom-weights.png', 2)
        report['boards'] = boards
        if build['unweighted_vertices']:
            report['failures'].append(f"{build['unweighted_vertices']} unweighted vertices")
        if build['max_influences'] > a.influences:
            report['failures'].append(f"{build['max_influences']} influences on a vertex, limit {a.influences}")
        if (build.get('rigid') or {}).get('on_a_wrong_bone'):
            report['failures'].append(f"{build['rigid']['on_a_wrong_bone']} vertices of rigid bone (ribs, teeth) follow a limb or the neck")
        if failed:
            report['failures'].append('ROM limits exceeded: ' + ', '.join(failed))
    except (common.Failed, OSError, KeyError) as exc:
        report['failures'].append(str(exc))
    if digest(low) != report['stage']['low_sha256']:
        report['failures'].append('the low changed during the stage')
    shutil.rmtree(rig / 'work', ignore_errors=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (rig / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG STAGE', report['status'], '; '.join(report['failures']))
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--low', required=True, help='the low_uv stage low (one mesh <Name>_Low)')
    p.add_argument('--contract', required=True, help='the creature contract (construction_counts)')
    p.add_argument('--chain-key', default='tentacles', help='the construction_counts key that counts the chains')
    p.add_argument('--chain-bones', type=int, default=8)
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan', help='optional creature rig plan (ratios, joints)')
    p.add_argument('--timeout-min', type=float, default=25)
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
