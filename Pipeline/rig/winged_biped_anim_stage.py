"""Animation set of a winged biped, on the rig of winged_biped_rig_stage.py.

  python Pipeline/rig/winged_biped_anim_stage.py --out DIR --rig RIG.blend --name NAME [--basecolor MAP.png] [--no-review]
         [--only idle,walk] [--no-export] [--changes] [--timeout-min 30]

1. Blender (chain_quadruped_anim_blender.py dump): bones, mesh and weights of the rig, read-only; the measurement of the
   skeleton comes from rig-report.json beside the rig.
2. winged_biped_clips.py authors the clips on that skeleton and measures them, winged_biped_passages.py the ways from one
   loop to another (starts, stops, changes of gait and of flight).
3. Blender (chain_quadruped_anim_blender.py apply): one action per clip, animations.blend, one FBX per clip with the
   delivered skeleton's axes and units, the bone positions read back from the keyed armature.
4. Blender (winged_biped_review_blender.py, several side by side): review frames, made straight from the authored poses.
5. With --changes, every place where one clip passes to another, measured and drawn in consecutive frames
   (winged_biped_changes.py): DIR/review/clips-<n>.png, changes-<n>.png, blends-<n>.png and, for the reviewer, panel-<n>.jpg.
Writes DIR/animations.blend, DIR/fbx/A_<NAME>_<clip>.fbx, DIR/clips.json (schema creature-clips-v1), DIR/anim-report.json
and DIR/review/anim-<clip>.png. --no-export writes no actions and no FBX (a pilot in seconds). Exit 0 on pass, 1 on fail, 2 on bad input. Numbers and sheets are evidence; the look is judged on the sheets
and in the engine. It writes no ledger."""
from __future__ import annotations

import argparse
import json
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
import winged_biped_changes as changes  # noqa: E402
import winged_biped_clips as clips_tool  # noqa: E402
import winged_biped_passages as passages  # noqa: E402

KEYS, REVIEW = HERE / 'chain_quadruped_anim_blender.py', HERE / 'winged_biped_review_blender.py'
RENDERERS, TILES = 4, 8
JUMP_M_S = 0.6                                           # most a joint may change its speed at a cut, beyond what it does in the loop


def skeleton_of(work, rig):
    data = base.arrays_of(work / 'rig.npz')
    bones = json.loads((work / 'bones.json').read_text(encoding='utf8'))
    notes = json.loads((rig.parent / 'rig-report.json').read_text(encoding='utf8'))['measurement']
    return clips_tool.Skeleton(bones, notes, (data['V'], data['T'], data['rows'], data['cols'], data['vals'], [str(g) for g in data['groups']]))


def write_clips(out, name, rig_sha, records):
    (out / 'clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': name, 'rig_sha256': rig_sha, 'clips': records},
                                               indent=1), encoding='utf8')


def drawer(out, rig, basecolor, left):
    """draw(arrays file, jobs, folder, size): the frames of the jobs, dealt out to a few Blenders."""
    def draw(arrays, jobs, folder, size='480x360'):
        def one(k):
            (out / f'review-{k}.json').write_text(json.dumps(jobs[k::RENDERERS]), encoding='utf8')
            argv = ['--rig', rig, '--arrays', arrays, '--out', folder, '--jobs', out / f'review-{k}.json', '--size', size]
            common.blender(None, REVIEW, argv + (['--basecolor', basecolor] if basecolor else []), out / f'review-{k}.log', left())
        with ThreadPoolExecutor(RENDERERS) as pool:
            list(pool.map(one, range(min(RENDERERS, len(jobs)))))
    return draw


def sheets(out, records, draw):
    """A sheet for every clip: TILES frames, from the side and three-quarter."""
    frames = lambda c: sorted({int(round(v)) for v in np.linspace(0, c['frames'], TILES)})
    draw(out / 'work' / 'clips.npz', [{'clip': c['name'], 'view': view, 'frames': frames(c)} for c in records for view in ('side', 'three_quarter')],
         out / 'work' / 'frames', '640x480')
    for clip in records:
        base.sheet(out / 'work' / 'frames', clip, out / 'review' / f"anim-{clip['name']}.png")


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
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'work'
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'rig': str(rig), 'rig_sha256': base.digest(rig)}
    log = out / 'anim.log'
    try:
        common.blender(None, KEYS, ['dump', '--rig', rig, '--out', work], log, left())
        body, only = skeleton_of(work, rig), a.only.split(',') if a.only else None
        records, arrays = clips_tool.author(body, only=only)
        between, more = passages.author(body, only=only)
        records, arrays = records + between, {**arrays, **more}
        heads = {k[:-6]: arrays.pop(k) for k in list(arrays) if k.endswith('__head')}
        changes.joins(body, records, arrays)
        for c in records:
            c['failures'] += [f"{j['joint']} changes its speed by {j['excess_m_s']} m/s at the {end}, against {j['to']}" for end, j in c['measured'].get('joins', {}).items()
                              if j['excess_m_s'] > JUMP_M_S and not j['struck']]
        write_clips(out, a.name, report['rig_sha256'], records)
        np.savez(work / 'clips.npz', **arrays, **{f'{n}__place': way for n, way in changes.ways(records, arrays).items()})
        report['failures'] += [f"{c['name']}: {f}" for c in records for f in c['failures']]
        jobs = []
        with ThreadPoolExecutor(2) as pool:
            if not a.no_review:
                draw = drawer(out, rig, a.basecolor, left)
                (out / 'review').mkdir(exist_ok=True)
                jobs.append(pool.submit(sheets, out, records, draw))
            if not a.no_export:
                jobs.append(pool.submit(common.blender, None, KEYS, ['apply', '--rig', rig, '--out', out, '--clips', out / 'clips.json', '--arrays',
                                                                    work / 'clips.npz', '--name', a.name], log, left()))
            for job in jobs:
                job.result()
        if not a.no_export:
            back = base.arrays_of(out / 'readback.npz')
            facts = json.loads((out / 'readback.json').read_text(encoding='utf8'))
            for clip in records:
                error = float(np.linalg.norm(back[clip['name']] - heads[clip['name']], axis=2).max() * 1000)
                clip['readback_error_mm'] = round(error, 4)
                bad = [f'the keyed armature differs from the authored clip by {error:.2f} mm'] if error > base.READBACK_MM else []
                bad += [] if (out / 'fbx' / facts[clip['name']]['fbx']).is_file() else ['FBX not written']
                clip['tracks'] = facts[clip['name']]
                clip['failures'] += bad
                report['failures'] += [f"{clip['name']}: {f}" for f in bad]
            write_clips(out, a.name, report['rig_sha256'], records)
        if a.changes and not a.no_review:
            report['changes'], report['blends'], report['panel'] = changes.draw(body, records, arrays, work, out / 'review', draw)
        report['clip_count'] = len(records)
        report['clips'] = {c['name']: {**c['measured'], 'failures': c['failures']} for c in records}
    except (common.Failed, OSError, KeyError, ValueError) as exc:
        report['failures'].append(str(exc))
    if base.digest(rig) != report['rig_sha256']:
        report['failures'].append('the rig changed during the stage')
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    for name in ('readback.npz', 'readback.json', *(f'review-{k}.{end}' for k in range(RENDERERS) for end in ('log', 'json'))):
        (out / name).unlink(missing_ok=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (out / 'anim-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('ANIM STAGE', report['status'], report['elapsed_seconds'], 's;', '; '.join(report['failures']))
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--rig', required=True, help='rig.blend of the rig stage (read only)')
    p.add_argument('--name', required=True, help='asset name, e.g. WingedBiped')
    p.add_argument('--basecolor', help='painted colour for the review frames')
    p.add_argument('--only', help='starts of clip names, for a pilot')
    p.add_argument('--changes', action='store_true', help='also every change between two clips in consecutive frames')
    p.add_argument('--no-review', action='store_true')
    p.add_argument('--no-export', action='store_true', help='review frames only: no actions, no FBX')
    p.add_argument('--keep-work', action='store_true')
    p.add_argument('--timeout-min', type=float, default=30)
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
