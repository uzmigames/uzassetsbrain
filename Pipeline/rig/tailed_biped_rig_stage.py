"""Rig stage of a biped without arms (big head with an open jaw and jaw muscles, two digitigrade legs, a straight tail):
skeleton, weights and the ROM. Runner interactive/auto stage tool; no ledger writes.

  python Pipeline/rig/tailed_biped_rig_stage.py --out {out} --low LOW.blend --contract C.json [--influences 8]
         [--plan PLAN.json] [--parts PARTS.npz] [--timeout-min 25] [--keep-work]

1. tailed_biped_rig_blender.py on the low: feet centre to the origin, joints and weights measured by
   tailed_biped_skeleton.py on the surface alone; --parts (co, tri, part, names of the same low) makes every tooth, gum,
   spike and claw it names one rigid piece. The contract's construction_counts must say legs 2, tails 1,
   arms 0, wings 0.
2. quadruped_rom_blender.py with the poses of tailed_biped_pose.rom (rest, step, crouch, gape, bite, head_turn,
   tail_swing; the jaw muscles placed by the same solver the clips use): edge stretch, inverted triangles and new
   self-intersections per pose, renders from the side and the front three-quarter.
3. That script takes bones up to two links apart for one joint, so teeth in the other jaw or the crest in the back would not
   count: Skin.crossings measures those pairs exactly, with their depth. Any crossing of a tooth, a gum or a jaw fails, and
   any other pair deeper than DEEP of the height.
4. The mouth (Skin.mouth): no tooth or gum collar may hang on two bones; at gape the jaw muscles are longer and flatter
   than at rest, at bite shorter and fuller; the skin between the jaws stretches at most TEAR times at an edge.
5. {out}/rig/rom/<pose>-<view>.png with the bones drawn over them, {out}/review/rom-<view>.png, rom-weights.png and
   rom-mouth.png (the open and the closed mouth, close).
Writes {out}/rig/rig.blend and {out}/rig/rig-report.json (status, weights, rom, crossings, mouth, inputs with hashes). Exit
0 on pass, 1 on fail, 2 on bad input. Numbers and renders are evidence; the look at the ROM and the G2 review judge the
skinning."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np

try:
    from . import chain_quadruped_rig_stage as base, rig_stage as common, tailed_biped_pose as pose_math
except ImportError:
    import chain_quadruped_rig_stage as base
    import rig_stage as common
    import tailed_biped_pose as pose_math

RIG = Path(__file__).resolve().parent
BUILD, ROM, VIEWS, LIMITS = RIG / 'tailed_biped_rig_blender.py', RIG / 'quadruped_rom_blender.py', base.VIEWS, base.LIMITS
LOOK = RIG / 'tailed_biped_anim_blender.py'
ORDER = pose_math.ROM
COUNTS = {'legs': 2, 'tails': 1, 'arms': 0, 'wings': 0}
DEEP = 0.004            # of the height: skin that touches skin sinks this much at most
TEAR = 4.0              # times its rest length: the longest an edge between the jaws may get at gape
CLOSE = {'side': (1, -0.25, 0.06), 'front': (0.55, -1, -0.02), 'inside': (0.25, -1, -0.42)}      # the camera's side of the mouth


def body():
    """tailed_biped_skeleton: only for the measures, it needs scipy; the python of Blender, which asks for the poses, has none."""
    try:
        from . import tailed_biped_skeleton as it
    except ImportError:
        import tailed_biped_skeleton as it
    return it


def skeleton(report):
    """The skeleton.json view of a rig report: what tailed_biped_pose.Rig reads."""
    return {'bones': [{'name': n, **b} for n, b in report['bones'].items()], 'measurement': report['measurement']}


def poses(report):
    """The ROM set as the turns quadruped_rom_blender.py applies."""
    rig = pose_math.Rig(skeleton(report))
    made = pose_math.rom(rig)
    return {name: rig.turns(*made[name]) for name in ORDER}


def skin_of(report, work):
    """The mesh and the weights the build left in work, as tailed_biped_skeleton.Skin."""
    with np.load(work / 'mesh.npz') as m, np.load(work / 'weights.npz') as w:
        return body().Skin(m['V'], m['T'], w['rows'], w['cols'], w['vals'], json.loads((work / 'skeleton.json').read_text(encoding='utf8'))['deform_bones'],
                         pose_math.Rig(skeleton(report)))


def mouth_faults(skin, mouth):
    """What of the mouth fails: mouth is {pose: Skin.mouth()}."""
    bad = [f'the tooth at {tip} hangs on more than its own jaw' for tip in skin.bent]
    bad += [f'{skin.stray} vertices far from the legs move with a leg'] if skin.stray else []
    bad += [f'the bone {b} moves no part of the mesh by itself' for b in skin.numb]
    open_, shut = mouth['gape'], mouth['bite']
    for q in 'lr':
        if not (open_['muscle_length_pct_' + q] > 0 > shut['muscle_length_pct_' + q] and open_['muscle_belly_mm_' + q] < 0 < shut['muscle_belly_mm_' + q]):
            bad.append(f'the jaw muscle {q} does not stretch at gape and bulge at bite')
    bad += [f"the skin of the mouth is torn: an edge {m['skin_stretch_max']} times its length at {pose}" for pose, m in mouth.items() if m['skin_stretch_max'] > TEAR]
    return bad


def sheet(tiles, target, columns, size):
    """A board of whole pictures, each with its name in the corner. tiles: [(name, picture)]."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = size
    out = Image.new('RGB', (w * columns, h * -(-len(tiles) // columns)), (40, 40, 44))
    draw = ImageDraw.Draw(out)
    for i, (name, path) in enumerate(tiles):
        x, y = w * (i % columns), h * (i // columns)
        with Image.open(path) as picture:
            out.paste(picture.convert('RGB').resize(size, Image.LANCZOS), (x, y))
        draw.text((x + 8, y + 6), name, fill=(15, 15, 15), font=ImageFont.load_default(16))
    out.save(target)


def close_looks(rig_file, skin, folder, target, minutes, size=(1000, 760)):
    """The open and the closed mouth from three sides, close, on one board."""
    folder.mkdir(parents=True, exist_ok=True)
    rig, shots, tiles, frames = skin.rig, [], [], {}
    middle = 0.5 * (rig.tail['head'] + rig.tail['jaw']) * [0, 0.45, 1] + rig.head['jaw'] * [0, 0.55, 0]
    wide = 1.25 * np.linalg.norm(rig.tail['head'] - rig.head['jaw'])
    made = pose_math.rom(rig)
    for pose in ('gape', 'bite'):
        G, H = (x[0] for x in made[pose])
        frames[pose] = skin.pose(G, H)[None].astype(np.float32)
        k = rig.at['head']
        for view, way in CLOSE.items():
            out = folder / f'mouth-{pose}-{view}.png'
            shots.append({'key': pose, 'frame': 0, 'out': str(out), 'at': (H[k] + G[k] @ (middle - rig.heads[k])).tolist(), 'from': list(way), 'scale': wide})
            tiles.append((f'{pose}, {view}', out))
    np.savez(folder / 'poses.npz', **frames)
    np.save(folder / 'colour.npy', skin.colour())
    job = {'poses': str(folder / 'poses.npz'), 'colour': str(folder / 'colour.npy'), 'size': size, 'shots': shots}
    (folder / 'job.json').write_text(json.dumps(job), encoding='utf8')
    common.blender(None, LOOK, ['shots', '--rig', rig_file, '--out', folder, '--job', folder / 'job.json'], folder / 'shots.log', minutes)
    sheet(tiles, target, 3, (800, 608))


def through(found, height):
    """The crossings that fail: any of the jaws, the others when they are deep."""
    return [f'{pose} {pair} {n} triangle pairs, {deep} mm' for pose, pairs in found.items() for pair, (n, deep) in pairs.items()
            if tuple(pair.split('>')) in body().Skin.MOUTH or deep > 1000 * DEEP * height]


def run(a):
    out, low = Path(a.out).resolve(), Path(a.low).resolve()
    counts = json.loads(Path(a.contract).read_text(encoding='utf8')).get('construction_counts') or {}
    if any(counts.get(k) != v for k, v in COUNTS.items()):
        raise ValueError(f'contract construction_counts must say {COUNTS}, not {counts!r}')
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('--low must be an existing .blend file')
    if not 1 <= a.influences <= 8:
        raise ValueError('--influences must be 1-8')
    plan = Path(a.plan).resolve() if a.plan else None
    parts = Path(a.parts).resolve() if a.parts else None
    for k, path in (('plan', plan), ('parts', parts)):
        if path and not path.is_file():
            raise ValueError(f'--{k} not found: {path}')
    rig, rom = out / 'rig', out / 'rig' / 'rom'
    if (rig / 'rig.blend').exists():
        raise ValueError('a fresh attempt folder is required (rig/rig.blend exists)')
    rom.mkdir(parents=True, exist_ok=True)
    (out / 'review').mkdir(exist_ok=True)
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'limits': LIMITS,
              'stage': {'low': str(low), 'low_sha256': base.digest(low), 'contract': str(a.contract), 'contract_sha256': base.digest(a.contract),
                        'plan': str(plan) if plan else None, 'plan_sha256': base.digest(plan) if plan else None,
                        'parts': str(parts) if parts else None, 'parts_sha256': base.digest(parts) if parts else None}}
    try:
        argv = ['--low', low, '--out', rig, '--influences', a.influences] + (['--plan', plan] if plan else []) + (['--parts', parts] if parts else [])
        common.blender(None, BUILD, argv, rig / 'build.log', left())
        build = base.read_json(rig / 'rig-report.json')
        report.update(build)
        report['weights'] = {k: build[k] for k in ('unweighted_vertices', 'max_influences', 'influence_limit')}
        skin, made = skin_of(build, rig / 'work'), pose_math.rom(pose_math.Rig(skeleton(build)))
        report['crossings'] = {name: skin.crossings(skin.pose(G[0], H[0])) for name, (G, H) in made.items()}
        report['mouth'] = {name: skin.mouth(G[0], H[0]) for name, (G, H) in made.items()}
        pose_set = poses(build)
        (rom / 'poses.json').write_text(json.dumps({'poses': pose_set, 'limits': LIMITS, 'skinned': True}, indent=1), encoding='utf8')
        work = rig / 'work' / 'rom'
        work.mkdir(parents=True, exist_ok=True)
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', work, '--poses', rom / 'poses.json'], rig / 'rom.log', left())
        measured = base.read_json(work / 'rom-report.json')
        lines = base.read_json(work / 'review' / 'rom-bones.json')
        report['rom'] = {pose: measured[pose] for pose in pose_set}
        failed = [pose for pose in pose_set if measured[pose]['technical_status'] != 'pass']
        deep = through(report['crossings'], build['height_m'])
        report['rom_status'] = 'pass' if measured['technical_status'] == 'pass' and not deep else 'fail'
        report['boards'] = {}
        for view in VIEWS:
            tiles = []
            for pose in pose_set:
                name = f'rom-{pose}-{view}.png'
                base.overlay(work / 'review' / name, lines[name], rom / f'{pose}-{view}.png')
                bad = pose in failed or any(d.startswith(pose + ' ') for d in deep)
                tiles.append((pose + ('  FAIL' if bad else ''), rom / f'{pose}-{view}.png'))
            base.board(tiles, out / 'review' / f'rom-{view}.png', 4)
            report['boards'][view] = str(out / 'review' / f'rom-{view}.png')
        base.board([(view, work / 'review' / f'weights-{view}.png') for view in VIEWS], out / 'review' / 'rom-weights.png', 2)
        close_looks(rig / 'rig.blend', skin, rig / 'work' / 'mouth', out / 'review' / 'rom-mouth.png', left())
        report['boards']['mouth'] = str(out / 'review' / 'rom-mouth.png')
        if build['unweighted_vertices']:
            report['failures'].append(f"{build['unweighted_vertices']} unweighted vertices")
        if build['max_influences'] > a.influences:
            report['failures'].append(f"{build['max_influences']} influences on a vertex, limit {a.influences}")
        if failed:
            report['failures'].append('ROM limits exceeded: ' + ', '.join(failed))
        report['failures'] += deep + mouth_faults(skin, report['mouth'])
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
    p.add_argument('--low', required=True, help='the low_uv stage low (one mesh <Name>_Low)')
    p.add_argument('--contract', required=True, help='the creature contract (construction_counts)')
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan', help='optional creature rig plan (single joints)')
    p.add_argument('--parts', help='optional named parts of the low (npz: co, tri, part, names)')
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
