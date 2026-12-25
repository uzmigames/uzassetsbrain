"""Animation set of a quadruped with back appendage chains, on the rig of chain_quadruped_rig_stage.py.

  python Pipeline/rig/chain_quadruped_anim_stage.py --out DIR --rig RIG.blend --name NAME [--no-review] [--workers N] [--timeout-min 30]

1. Blender (chain_quadruped_anim_blender.py dump): bones, mesh and weights of the rig, read-only.
2. Pipeline/rig/chain_quadruped_clips.py authors the thirteen clips on that skeleton and measures them against its bands
   (measured on AAA games).
3. Blender (apply): one action per clip, animations.blend, one FBX per clip with the delivered skeleton's axes and
   units, the bone positions read back from the keyed armature, and review frames.
Writes DIR/animations.blend, DIR/fbx/A_<NAME>_<clip>.fbx, DIR/clips.json (frames, loop, speed, markers, travel curve and
measurements per clip), DIR/anim-report.json and DIR/review/anim-<clip>.png (side row over
three-quarter row). Exit 0 on pass, 1 on fail, 2 on bad input. Numbers and sheets are evidence; the look is
judged on the sheets and in the engine. It writes no ledger."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chain_quadruped_clips as clips_tool  # noqa: E402
import rig_stage as common  # noqa: E402

BLENDER_SIDE = HERE / 'chain_quadruped_anim_blender.py'
READBACK_MM = 0.5


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def arrays_of(path):
    with np.load(path) as data:                          # closed at once: Windows refuses to delete an open file
        return {k: data[k] for k in data.files}


def sheet(frames, clip, target):
    """Two rows of frames (side, three-quarter) with the frame numbers."""
    from PIL import Image, ImageDraw
    rows = []
    for view in ('side', 'three_quarter'):
        found = sorted(frames.glob(f"{clip['name']}-{view}-*.png"))
        rows.append([(p, Image.open(p).convert('RGB').resize((400, 300))) for p in found])
    board = Image.new('RGB', (400 * len(rows[0]), 624), (40, 40, 44))
    draw = ImageDraw.Draw(board)
    marks = ', '.join(f"{m['name']}@{m['frame']}" for m in clip['markers'])
    draw.text((8, 6), f"{clip['name']}  {clip['frames']} frames  {clip['speed_cm_s']:.0f} cm/s  {marks}", fill=(240, 240, 240))
    for r, row in enumerate(rows):
        for i, (path, image) in enumerate(row):
            board.paste(image, (400 * i, 24 + 300 * r))
            draw.text((400 * i + 6, 28 + 300 * r), path.stem[-3:], fill=(20, 20, 20))
    board.save(target)


def run(a):
    out, rig = Path(a.out).resolve(), Path(a.rig).resolve()
    if not rig.is_file() or rig.suffix.lower() != '.blend':
        raise ValueError('--rig must be an existing .blend file')
    if not a.name.isalnum():
        raise ValueError('--name takes letters and digits only (asset name)')
    if (out / 'animations.blend').exists():
        raise ValueError('a fresh output folder is required (animations.blend exists)')
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'work'
    started = time.monotonic()
    left = lambda: max(a.timeout_min - (time.monotonic() - started) / 60, 0.1)
    report = {'status': 'fail', 'failures': [], 'rig': str(rig), 'rig_sha256': digest(rig)}
    log = out / 'anim.log'
    try:
        common.blender(None, BLENDER_SIDE, ['dump', '--rig', rig, '--out', work], log, left())
        data = arrays_of(work / 'rig.npz')
        bones = json.loads((work / 'bones.json').read_text(encoding='utf8'))
        skeleton = clips_tool.Skeleton(bones, (data['V'], data['T'], data['rows'], data['cols'], data['vals'],
                                               [str(g) for g in data['groups']], data['cage']))
        records, arrays = clips_tool.author(skeleton, a.workers)
        heads = {k[:-6]: arrays.pop(k) for k in list(arrays) if k.endswith('__head')}
        (out / 'clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': a.name, 'rig_sha256': report['rig_sha256'],
                                                    'clips': records}, indent=1), encoding='utf8')
        np.savez_compressed(work / 'clips.npz', **arrays)
        argv = ['apply', '--rig', rig, '--out', out, '--clips', out / 'clips.json', '--arrays', work / 'clips.npz', '--name', a.name]
        common.blender(None, BLENDER_SIDE, argv + ([] if a.no_review else ['--review', work / 'frames']), log, left())
        back = arrays_of(out / 'readback.npz')
        facts = json.loads((out / 'readback.json').read_text(encoding='utf8'))
        for clip in records:
            error = float(np.linalg.norm(back[clip['name']] - heads[clip['name']], axis=2).max() * 1000)
            clip['readback_error_mm'] = round(error, 4)
            if error > READBACK_MM:
                clip['failures'].append(f'the keyed armature differs from the authored clip by {error:.2f} mm')
            if not (out / 'fbx' / facts[clip['name']]['fbx']).is_file():
                clip['failures'].append('FBX not written')
            clip['tracks'] = facts[clip['name']]
            report['failures'] += [f"{clip['name']}: {f}" for f in clip['failures']]
            if not a.no_review:
                (out / 'review').mkdir(exist_ok=True)
                sheet(work / 'frames', clip, out / 'review' / f"anim-{clip['name']}.png")
        (out / 'clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': a.name, 'rig_sha256': report['rig_sha256'],
                                                    'clips': records}, indent=1), encoding='utf8')
        report['clips'] = {c['name']: {**c['measured'], 'readback_error_mm': c['readback_error_mm'], 'failures': c['failures']}
                           for c in records}
    except (common.Failed, OSError, KeyError, ValueError) as exc:
        report['failures'].append(str(exc))
    if digest(rig) != report['rig_sha256']:
        report['failures'].append('the rig changed during the stage')
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    for name in ('readback.npz', 'readback.json'):
        (out / name).unlink(missing_ok=True)
    report['status'] = 'fail' if report['failures'] else 'pass'
    report['elapsed_seconds'] = round(time.monotonic() - started, 1)
    (out / 'anim-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('ANIM STAGE', report['status'], '; '.join(report['failures']))
    return 0 if report['status'] == 'pass' else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--out', required=True)
    p.add_argument('--rig', required=True, help='rig.blend of the rig stage (read only)')
    p.add_argument('--name', required=True, help='asset name, e.g. Walker')
    p.add_argument('--no-review', action='store_true')
    p.add_argument('--keep-work', action='store_true')
    p.add_argument('--workers', type=int, help='processes that author the clips; without it, half of the processors up to 16')
    p.add_argument('--timeout-min', type=float, default=30)
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, OSError) as exc:
        print(f'BAD INPUT: {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
