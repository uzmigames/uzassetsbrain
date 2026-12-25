"""Animation set of a biped without arms, on the rig of tailed_biped_rig_stage.py.

  python Pipeline/rig/tailed_biped_anim_stage.py --out DIR --rig RIG.blend --name NAME [--basecolor MAP.png] [--no-review]
         [--only idle,walk] [--no-export] [--keep-work] [--timeout-min 30]

1. Blender (tailed_biped_anim_blender.py dump): bones, mesh and weights of the rig, read-only; the measurement of the
   skeleton comes from rig-report.json beside the rig.
2. tailed_biped_clips.py authors the clips on that skeleton, measures them on the posed mesh and judges them: teeth and
   gums of one jaw against the other in every clip, legs against the head, tail against the legs, feet that slip.
3. Blender, side by side: the actions (keys) with one FBX per clip read back bone by bone (fbx), and the review pictures
   (shots) straight from the authored poses.
Writes DIR/animations.blend, DIR/fbx/A_<NAME>_<clip>.fbx, DIR/clips.json (schema creature-clips-v1), DIR/anim-report.json
and DIR/review/anim-<clip>.png: the clip from the side and from the front quarter; an attack has one more row with its
mouth close. --no-export stops after the pictures (a pilot). Exit 0 on pass, 1 on fail, 2 on bad input. Numbers and
sheets are evidence; the look is judged on the sheets and in the engine. It writes no ledger."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chain_quadruped_anim_stage as base  # noqa: E402
import rig_stage as common  # noqa: E402
import tailed_biped_clips as clips_tool  # noqa: E402

TOOL = HERE / 'tailed_biped_anim_blender.py'
BLENDERS, TILES, COLUMNS, TILE = 5, 10, 5, (512, 340)
VIEWS = {'side': (1.0, 0.0, 0.10), 'quarter': (0.75, -0.80, 0.42)}
CLOSE = (0.92, -0.62, 0.10)                                          # the mouth from the front, half open to the side


def skeleton_of(work, rig):
    data = base.arrays_of(work / 'rig.npz')
    bones = json.loads((work / 'bones.json').read_text(encoding='utf8'))
    notes = json.loads((rig.parent / 'rig-report.json').read_text(encoding='utf8'))['measurement']
    return clips_tool.Skeleton(bones, notes, (data['V'], data['T'], data['rows'], data['cols'], data['vals'], [str(g) for g in data['groups']]))


def write_clips(out, name, rig_sha, records):
    (out / 'clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': name, 'rig_sha256': rig_sha, 'clips': records},
                                               indent=1), encoding='utf8')


def frames_of(clip):
    """The samples of the review: evenly spread, the blow among them."""
    last = clip['frames'] - (1 if clip['loop'] else 0)
    out = np.unique(np.linspace(0, last, TILES).round().astype(int))
    for m in clip['markers']:
        if m['name'] in ('contact', 'body_fall'):
            out[np.abs(out - m['frame']).argmin()] = m['frame']
    return np.unique(out).tolist()


def close_frames(clip, G, s):
    """Of an attack: the mouth on its way open, wide open, at the blow, after it and coming back."""
    jaw = clips_tool.angles(np.swapaxes(G[:, s.at['head']], -1, -2) @ G[:, s.at['jaw']])[:, 0]
    hit = next(m['frame'] for m in clip['markers'] if m['name'] == 'contact')
    wide = int(jaw[:hit + 1].argmin())
    return [wide // 2, wide, hit, min(hit + 4, clip['frames']), (hit + clip['frames'] * 2) // 3]


def pictures(out, s, records, posed, arrays):
    """The poses and the shots of every clip: {clip: (poses (k, n, 3), shots)}."""
    made, rest = {}, s.head['pelvis'] * [1, 1, 0]
    middle = 0.5 * (s.tail['head'] + s.tail['jaw']) * [0, 0.45, 1] + s.head['jaw'] * [0, 0.55, 0]
    wide = 1.3 * float(np.linalg.norm(s.tail['head'] - s.head['jaw']))
    for clip in records:
        name = clip['name']
        G, H = posed[name]
        travel = arrays[name + '__travel']
        rate, v, t = np.radians(clip['turn_rate_deg_s']), clip['speed_cm_s'] / 100, np.arange(len(G)) / clip['fps']
        way = np.stack([0 * t, -v * t], -1) if not rate else np.stack([v / rate * (1 - np.cos(rate * t)), -v / rate * np.sin(rate * t)], -1)
        way = way + travel[:, :2]
        main, near = frames_of(clip), close_frames(clip, G, s) if name.startswith('attack') else []
        every = sorted({*main, *near})
        poses = np.stack([s.skin.pose(G[f], H[f]) + [0, 0, travel[f, 2]] for f in every]).astype(np.float32)
        shots, rise = [], max(float(travel[:, 2].max()), 0.0)          # a leap stays in the picture
        for f in main:
            at = H[f, s.at['pelvis']] * [1, 1, 0] - [0, rest[1], 0] + [0, 0, 0.47 * s.height + rise / 2]
            yaw = -float(np.degrees(rate * t[f]))
            place = clips_tool.mul(clips_tool.Z(yaw), np.append(-way[f], 0))
            for view, side in VIEWS.items():
                shots.append({'key': name, 'frame': every.index(f), 'out': str(out / f'{name}-{view}-{f:03d}.png'), 'at': at.tolist(), 'from': list(side),
                              'scale': 2.55 * s.height + rise / 2, 'ground': [float(place[0]), float(place[1]), yaw]})
        k = s.at['head']
        for f in near:
            at = H[f, k] + G[f, k] @ (middle - s.heads[k]) + [0, 0, travel[f, 2]]
            shots.append({'key': name, 'frame': every.index(f), 'out': str(out / f'{name}-mouth-{f:03d}.png'), 'at': at.tolist(),
                          'from': (G[f, k] @ np.array(CLOSE)).tolist(), 'scale': wide, 'ground': [0.0, 0.0, 0.0]})
        made[name] = poses, shots, main, near
    return made


def board(folder, clip, main, near, target):
    """Rows of whole pictures: side over quarter, five samples a row, and the mouth of an attack under them."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = TILE
    rows = [(view, main[i:i + COLUMNS]) for i in range(0, len(main), COLUMNS) for view in VIEWS] + ([('mouth', near)] if near else [])
    out = Image.new('RGB', (w * COLUMNS, 28 + h * len(rows)), (40, 40, 44))
    draw, font = ImageDraw.Draw(out), ImageFont.load_default(16)
    marks = ', '.join(f"{m['name']}@{m['frame']}" for m in clip['markers'])
    draw.text((8, 5), f"{clip['name']}  {clip['frames']} frames  {clip['speed_cm_s']:.0f} cm/s  {marks}", fill=(240, 240, 240), font=font)
    for r, (view, samples) in enumerate(rows):
        for i, f in enumerate(samples):
            with Image.open(folder / f"{clip['name']}-{view}-{f:03d}.png") as picture:
                out.paste(picture.convert('RGB').resize(TILE, Image.LANCZOS), (w * i, 28 + h * r))
            draw.text((w * i + 8, 32 + h * r), f'{f}', fill=(15, 15, 15), font=font)
            if clip['water_line_m'] and view == 'side':
                y = 28 + h * r + h / 2 - (clip['water_line_m'] - 0.47 * clip['height_m']) * w / (2.55 * clip['height_m'])
                draw.line((w * i, y, w * (i + 1), y), fill=(40, 90, 170), width=2)
    out.save(target)


def render(out, rig, s, records, posed, arrays, basecolor, minutes, blenders=BLENDERS):
    """Review boards of every clip from the authored poses, the clips dealt out to a few Blenders."""
    folder = out / 'work' / 'frames'
    folder.mkdir(parents=True, exist_ok=True)
    made = pictures(folder, s, records, posed, arrays)
    np.save(folder / 'colour.npy', s.skin.colour())
    deal = sorted(records, key=lambda c: -len(made[c['name']][1]))

    def one(k):
        mine = [c['name'] for c in deal[k::blenders]]
        if not mine:
            return
        np.savez(folder / f'poses-{k}.npz', **{n: made[n][0] for n in mine})
        job = {'poses': str(folder / f'poses-{k}.npz'), 'colour': str(folder / 'colour.npy'), 'size': TILE, 'ground': True, 'shots': [x for n in mine for x in made[n][1]]}
        (folder / f'job-{k}.json').write_text(json.dumps(job), encoding='utf8')
        argv = ['shots', '--rig', rig, '--out', folder, '--job', folder / f'job-{k}.json'] + (['--basecolor', basecolor] if basecolor else [])
        common.blender(None, TOOL, argv, folder / f'shots-{k}.log', minutes)
    with ThreadPoolExecutor(blenders) as pool:
        list(pool.map(one, range(blenders)))
    (out / 'review').mkdir(exist_ok=True)
    for clip in records:
        board(folder, {**clip, 'height_m': s.height}, *made[clip['name']][2:], out / 'review' / f"anim-{clip['name']}.png")


def export(out, rig, name, records, minutes, blenders=BLENDERS):
    """animations.blend, then the FBX files from it in a few Blenders; returns the bone heads read back per clip."""
    work = out / 'work'
    common.blender(None, TOOL, ['keys', '--rig', rig, '--out', out, '--clips', out / 'clips.json', '--arrays', work / 'clips.npz'], work / 'keys.log', minutes)
    deal = [[c['name'] for c in sorted(records, key=lambda c: -c['frames'])[k::blenders]] for k in range(blenders)]

    def one(k):
        common.blender(None, TOOL, ['fbx', '--rig', out / 'animations.blend', '--out', out, '--clips', out / 'clips.json', '--name', name, '--only', ','.join(deal[k])],
                       work / f'fbx-{k}.log', minutes)
    with ThreadPoolExecutor(blenders) as pool:
        list(pool.map(one, [k for k in range(blenders) if deal[k]]))
    back = {}
    for path in out.glob('readback-*.npz'):
        back.update(base.arrays_of(path))
        path.unlink()
    return back


def run(a):
    out, rig = Path(a.out).resolve(), Path(a.rig).resolve()
    if not rig.is_file() or rig.suffix.lower() != '.blend' or not (rig.parent / 'rig-report.json').is_file():
        raise ValueError('--rig must be the rig.blend of the rig stage, with rig-report.json beside it')
    if not a.name.isalnum():
        raise ValueError('--name takes letters and digits only (asset name)')
    if a.basecolor and not Path(a.basecolor).is_file():
        raise ValueError('--basecolor must be an existing image')
    if (out / 'animations.blend').exists():
        raise ValueError('a fresh output folder is required (animations.blend exists)')
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'rig': str(rig), 'rig_sha256': base.digest(rig), 'seconds': {}}
    log = out / 'anim.log'
    try:
        common.blender(None, TOOL, ['dump', '--rig', rig, '--out', work], log, left())
        s = skeleton_of(work, rig)
        report['seconds']['dump'] = round(time.monotonic() - started, 1)
        records, arrays, posed = clips_tool.author(s, a.jobs, a.only.split(',') if a.only else None)
        report['seconds']['author'] = round(time.monotonic() - started, 1)
        write_clips(out, a.name, report['rig_sha256'], records)
        np.savez(work / 'clips.npz', **arrays)
        report['failures'] += [f"{c['name']}: {f}" for c in records for f in c['failures']]
        most = min(x for x in (a.jobs, a.blenders, 2 * BLENDERS) if x)
        few = max(1, most // 2)
        with ThreadPoolExecutor(1 if most == 1 else 2) as pool:      # the pictures and the files, side by side unless there is one Blender
            look = None if a.no_review else pool.submit(render, out, rig, s, records, posed, arrays, a.basecolor, left(), few)
            made = None if a.no_export else pool.submit(export, out, rig, a.name, records, left(), few)
            for job in (look, made):
                if job:
                    job.result()
        report['seconds']['blender'] = round(time.monotonic() - started, 1)
        if made:
            back = made.result()
            for clip in records:
                n = clip['name']
                error = float(np.linalg.norm(back[n] - posed[n][1], axis=2).max() * 1000)
                clip['readback_error_mm'] = round(error, 4)
                bad = [f'the keyed armature differs from the authored clip by {error:.2f} mm'] if error > base.READBACK_MM else []
                bad += [] if (out / 'fbx' / f'A_{a.name}_{n}.fbx').is_file() else ['FBX not written']
                clip['failures'] += bad
                report['failures'] += [f'{n}: {f}' for f in bad]
            write_clips(out, a.name, report['rig_sha256'], records)
        report['clips'] = {c['name']: {**c['measured'], 'readback_error_mm': c.get('readback_error_mm'), 'failures': c['failures']} for c in records}
        m = [c['measured'] for c in records]
        report['mouth'] = {'shut_deg': s.shut, 'largest_closing_deg': max(x['jaw_deg'][1] for x in m), 'widest_opening_deg': min(x['jaw_deg'][0] for x in m),
                           'smallest_clearance_mm': min(x['teeth_clearance_mm'] for x in m), 'skin_stretch_max': max(x['skin_stretch_max'] for x in m),
                           'clips_with_a_crossing': [c['name'] for c in records if any(tuple(k.split('>')) in s.skin.MOUTH for k in c['measured']['crossings'])]}
    except (common.Failed, OSError, KeyError, ValueError) as exc:
        report['failures'].append(str(exc))
    if base.digest(rig) != report['rig_sha256']:
        report['failures'].append('the rig changed during the stage')
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (out / 'anim-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('ANIM STAGE', report['status'], report['elapsed_seconds'], 's;', '; '.join(report['failures']))
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--rig', required=True, help='rig.blend of the rig stage (read only)')
    p.add_argument('--name', required=True, help='asset name, e.g. TailedBiped')
    p.add_argument('--basecolor', help='painted colour for the review pictures')
    p.add_argument('--only', help='starts of clip names, for a pilot')
    p.add_argument('--no-review', action='store_true')
    p.add_argument('--no-export', action='store_true', help='review pictures only: no actions, no FBX')
    p.add_argument('--keep-work', action='store_true')
    p.add_argument('--timeout-min', type=float, default=30)
    p.add_argument('--jobs', type=int, default=int(os.environ.get('ASSETS3D_JOBS') or 0),
                   help='most processes at a time, for a light load (0: as many as the machine takes; default from ASSETS3D_JOBS)')
    p.add_argument('--blenders', type=int, default=int(os.environ.get('ASSETS3D_BLENDERS') or 0),
                   help='most of those that are Blenders (0: no limit of their own; default from ASSETS3D_BLENDERS)')
    a = p.parse_args(argv)
    if min(a.jobs, a.blenders) < 0:
        p.error('--jobs and --blenders are 0 or more')
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
