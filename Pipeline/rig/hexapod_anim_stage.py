"""Animation set of a hexapod with a pressure sac, on the rig of hexapod_rig_stage.py.

  python Pipeline/rig/hexapod_anim_stage.py --out DIR --rig RIG.blend --name NAME [--basecolor MAP.png] [--no-review]
         [--only idle,walk] [--timeout-min 30] [--body serpent]

1. Blender (chain_quadruped_anim_blender.py dump): bones, mesh and weights of the rig, read-only.
2. Pipeline/rig/hexapod_clips.py authors the clips on that skeleton and measures them; --body serpent: serpent_clips.py, on the
   rig of serpent_rig_stage.py; --body dome_quadruped: dome_quadruped_clips.py, on the rig of dome_quadruped_rig_stage.py;
   --body hooked_serpent: hooked_serpent_clips.py, on the rig of hooked_serpent_rig_stage.py; --body chain_quadruped:
   chain_quadruped_clips.py, on the rig of chain_quadruped_rig_stage.py.
3. Blender (apply): one action per clip, animations.blend, one FBX per clip with the delivered skeleton's axes and units,
   the bone positions read back from the keyed armature.
4. Blender (hexapod_anim_review_blender.py, several side by side): review frames in the painted colour.
5. With --changes, in DIR/review: clips-<n>.png, twelve frames of every clip, ten clips to a picture; changes-<n>.png, every
   place where a clip begins or ends on another in consecutive frames, eight before the cut and eight after it; and
   blends-<n>.png, the changes the game makes itself (BLENDS of the clips module), worked out with the formulas of the
   engine (motion_continuity.py), keyed and drawn on the ground of the game with a camera that stands still, six frames
   before and ten after: the worst of four moments of the loop that is left. A change at which the game moves the actor
   (actor_shift_m) is drawn that way too. The numbers of all of them are in the report (changes, blends). panel-<n>.jpg are
   the same pictures for the reviewer, who gets every image at 1024 pixels: eight frames a row, of the four clips that leave
   a gait on its four quarters the one with the largest jump, of a left and right pair the left one. --panel-bytes N: the clips have
   a review of their own, so the frames are cut to the creature and drawn lighter, and may take N bytes.
Writes the same files as chain_quadruped_anim_stage.py: DIR/animations.blend, DIR/fbx/A_<NAME>_<clip>.fbx, DIR/clips.json
(schema creature-clips-v1), DIR/anim-report.json and DIR/review/anim-<clip>.png. Exit 0 on pass, 1 on fail, 2 on bad input.
Numbers and sheets are evidence; the look is judged on the sheets and in the engine. It writes no ledger."""
from __future__ import annotations

import argparse
import importlib
import io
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
import motion_continuity as flow  # noqa: E402
import rig_stage as common  # noqa: E402

KEYS, REVIEW = HERE / 'chain_quadruped_anim_blender.py', HERE / 'hexapod_anim_review_blender.py'
RENDERERS = 5
TILES = 12                                                                 # frames of a clip on its sheet
LEAD, TAIL = 6, 10                                                         # frames of a blend before and after the change
PANEL_BYTES = 850_000                                                      # of the 2.5 MB run.py sends with one review; the rest are the pictures of the engine
SPACE_S = 0.25                                                             # BS_SMOOTHING_S of ue_animbp.py
CLOSE = {'serpent': ['--zoom', 1.3, '--level', 0.2],                       # a long low body: nearer, and the camera lower
         'hooked_serpent': ['--zoom', 1.15, '--level', 0.16],
         'dome_quadruped': ['--zoom', 1.35, '--level', 0.28]}


def skeleton_of(work, clips_tool):
    data = base.arrays_of(work / 'rig.npz')
    bones = json.loads((work / 'bones.json').read_text(encoding='utf8'))
    cage = (data['cage'],) if getattr(clips_tool, 'TAKES_CAGE', False) else ()  # the rigid ribs of the dump, for a body whose legs go round them
    return clips_tool.Skeleton(bones, (data['V'], data['T'], data['rows'], data['cols'], data['vals'], [str(g) for g in data['groups']], *cage))


def write_clips(out, name, rig_sha, records):
    (out / 'clips.json').write_text(json.dumps({'schema': 'creature-clips-v1', 'name': name, 'rig_sha256': rig_sha, 'clips': records},
                                               indent=1), encoding='utf8')


def render(out, records, basecolor, minutes, close=()):
    """Review frames of every clip, the clips dealt out to a few Blenders."""
    parts = [[c['name'] for c in records[k::RENDERERS]] for k in range(RENDERERS)]

    def one(k):
        argv = ['--blend', out / 'animations.blend', '--out', out / 'work' / 'frames', '--clips', ','.join(parts[k]), '--tiles', TILES, *close]
        common.blender(None, REVIEW, argv + (['--basecolor', basecolor] if basecolor else []), out / f'review-{k}.log', minutes)
    with ThreadPoolExecutor(RENDERERS) as pool:
        list(pool.map(one, [k for k in range(RENDERERS) if parts[k]]))
    (out / 'review').mkdir(exist_ok=True)
    for clip in records:
        base.sheet(out / 'work' / 'frames', clip, out / 'review' / f"anim-{clip['name']}.png")


def change_frames(records, n=8):
    """[(from clip, its last n frames, to clip, its first n frames)] of every place where a clip begins or ends on another."""
    by, out = {c['name']: c for c in records}, []

    def last(clip, f):                                                        # the frames that lead to f; a loop comes round
        k = clip['frames']
        return [(f + k - n + i) % k for i in range(n)] if clip['loop'] else list(range(max(0, f - n), f))

    def first(clip, f):
        k = clip['frames']
        return [(f + i) % k for i in range(n)] if clip['loop'] else list(range(f, min(k, f + n - 1) + 1))
    for c in records:
        for end, (other, f) in (c['joins'] or {}).items():
            if other in by:
                out.append((other, last(by[other], f), c['name'], first(c, 0)) if end == 'start'
                           else (c['name'], last(c, c['frames']), other, first(by[other], f)))
    return out


def boards(rows, target, per, size=(240, 180)):
    """Pictures of `per` rows: rows of (title, [(frame number, picture)], how many of them come before the red line, or None)."""
    from PIL import Image, ImageDraw
    for s in range(0, len(rows), per):
        part = rows[s:s + per]
        board = Image.new('RGB', (max(len(r[1]) for r in part) * size[0], len(part) * (size[1] + 18)), (40, 40, 44))
        draw = ImageDraw.Draw(board)
        for r, (title, tiles, cut) in enumerate(part):
            y = r * (size[1] + 18)
            draw.text((6, y + 3), title, fill=(240, 240, 240))
            for i, (f, path) in enumerate(tiles):
                board.paste(Image.open(path).convert('RGB').resize(size), (i * size[0], y + 18))
                draw.text((i * size[0] + 4, y + 20), f'{f}', fill=(20, 20, 20))
            if cut:
                draw.line([(cut * size[0], y + 18), (cut * size[0], y + 18 + size[1])], fill=(210, 40, 40), width=3)
        board.save(target.with_name(f'{target.name}-{s // per + 1}.png'))


def seen_box(paths):
    """The part of the frames of one row in which the creature is: what has a colour, the ground is grey. None when nothing has."""
    from PIL import Image, ImageChops, ImageFilter
    boxes = []
    for path in paths:
        with Image.open(path) as image:
            red, _, blue = image.convert('RGB').reduce(2).split()
        box = ImageChops.difference(red, blue).point(lambda v: 255 if v > 12 else 0).filter(ImageFilter.MinFilter(3)).getbbox()
        if box:
            boxes.append(box)
    if not boxes:
        return None
    a, b, c, d = zip(*boxes)
    return 2 * min(a) - 6, 2 * min(b) - 6, 2 * max(c) + 6, 2 * max(d) + 6


def pack_close(rows, target, budget, side=1024, across=8):
    """pack for a stage that sends the clips with a review of their own and so has more bytes (--panel-bytes): every row is cut to the
    creature, drawn lighter, and its finest relief goes (a median keeps the outline of the limbs, a blur does not). Same return."""
    from PIL import Image, ImageDraw, ImageFilter
    wide = side // across
    lighter = [round(255 * (v / 255) ** 0.7) for v in range(256)] * 3

    def strip(row):
        title, tiles, cuts, _ = row
        with Image.open(tiles[0][1]) as first:
            w, h = first.size
        a, b, c, d = seen_box([path for _, path in tiles]) or (0, 0, w, h)
        a, b, c, d = max(a, 0), max(b, 0), min(c, w), min(d, h)
        high = min(round(wide * (d - b) / (c - a)), wide)
        out = []
        for _, path in tiles:
            with Image.open(path) as image:
                part = image.convert('RGB').crop((a, b, c, d)).filter(ImageFilter.MedianFilter(9))
            part.thumbnail((wide, high), Image.Resampling.LANCZOS)
            out.append(part.point(lighter))
        return title, [f for f, _ in tiles], out, cuts, max(part.height for part in out)
    with ThreadPoolExecutor(RENDERERS) as pool:
        strips = list(pool.map(strip, rows))

    def draw_pages(soft):
        made, y = [], side
        for title, frames, parts, cuts, high in strips:
            if y + high + 13 > side:
                made.append(Image.new('RGB', (side, side), (40, 40, 44)))
                y = 0
            draw = ImageDraw.Draw(made[-1])
            draw.text((3, y + 1), title, fill=(240, 240, 240))
            for i, (f, part) in enumerate(zip(frames, parts)):
                made[-1].paste(part.filter(ImageFilter.GaussianBlur(soft)) if soft else part, (i * wide + (wide - part.width) // 2, y + 13))
                draw.text((i * wide + 3, y + 14), f'{f}', fill=(20, 20, 20))
            for cut in cuts:
                draw.line([(cut * wide, y + 13), (cut * wide, y + 13 + high)], fill=(210, 40, 40), width=2)
            y += high + 13
        made[-1] = made[-1].crop((0, 0, side, y))
        return made
    return press(draw_pages, target, budget, ((0, (60, 45, 35, 25)), (0.5, (35, 25, 20)), (0.7, (25, 20))))


def press(draw_pages, target, budget, steps):
    """The first step of (softness, qualities) whose pages the runner, which writes them again at quality 85, can send in the budget; the last one if none."""
    from PIL import Image

    def jpeg(image, quality):
        data = io.BytesIO()
        image.save(data, 'JPEG', quality=quality, optimize=True)
        return data
    for soft, qualities in steps:
        made = draw_pages(soft)
        for quality in qualities:
            files = [jpeg(image, quality) for image in made]
            sent = sum(len(jpeg(Image.open(f), 85).getvalue()) for f in files)
            if sent <= budget:
                break
        if sent <= budget:
            break
    for k, data in enumerate(files, 1):
        Path(f'{target}-{k}.jpg').write_bytes(data.getvalue())
    return {'count': len(made), 'quality': quality, 'softness_px': soft, 'bytes_sent': sent, 'budget': budget}


def pack(rows, target, side=1024, across=8, budget=PANEL_BYTES):
    """The rows for a reviewer: (title, tiles, the places of the red lines, tall). A low body needs only the middle of its frame.
    The pictures are pressed until the runner, which writes them again at quality 85, can send them all; a body whose relief fills its
    frame still does not fit then, and its frames (not the writing) are drawn a little softer. Returns count, quality, softness, bytes."""
    from PIL import Image, ImageDraw, ImageFilter
    wide = side // across

    def draw_pages(soft):
        made, y = [], side
        for title, tiles, cuts, tall in rows:
            high = wide * 3 // 4 if tall else wide // 2
            if y + high + 13 > side:
                made.append(Image.new('RGB', (side, side), (40, 40, 44)))
                y = 0
            draw = ImageDraw.Draw(made[-1])
            draw.text((3, y + 1), title, fill=(240, 240, 240))
            for i, (f, path) in enumerate(tiles):
                image = Image.open(path).convert('RGB')
                if not tall:
                    image = image.crop((0, int(0.13 * image.height), image.width, int(0.13 * image.height) + image.width // 2))
                image = image.resize((wide, high))
                made[-1].paste(image.filter(ImageFilter.GaussianBlur(soft)) if soft else image, (i * wide, y + 13))
                draw.text((i * wide + 3, y + 14), f'{f}', fill=(20, 20, 20))
            for cut in cuts:
                draw.line([(cut * wide, y + 13), (cut * wide, y + 13 + high)], fill=(210, 40, 40), width=2)
            y += high + 13
        made[-1] = made[-1].crop((0, 0, side, y))
        return made

    return press(draw_pages, target, budget, ((0, (85, 75, 65, 60, 55, 50, 45, 40)), (0.7, (45, 35, 30)), (0.9, (35, 30, 25, 20)), (1.2, (30, 25, 20)), (1.5, (25, 20))))


def for_the_panel(records, clip_rows, change_rows, blend_rows, tall):
    """Every clip in eight frames, the four versions of a passage in four frames each, two to a row; every kind of change four
    frames before and four after it, and what begins and ends standing in one row, two frames before and two after each of both."""
    group = lambda n: n[:-2] if n[-2:] in ('_2', '_3', '_4') else n
    jump = {(c['name'], end): j['excess_m_s'] for c in records for end, j in c['measured'].get('joins', {}).items()}
    worst, both = {}, []
    for (a, b, end), row in change_rows.items():
        back = change_rows.get((b, a, 'end'))
        if a == 'idle' and end == 'start' and back:
            both.append((f'{row[0]}   |   {back[0]}', [t for title, tiles, cut in (row, back) for t in tiles[cut - 2:cut + 2]], (2, 6), tall(b)))
            continue
        if b == 'idle' and end == 'end' and ('idle', a, 'start') in change_rows:
            continue
        key, size = (group(a), group(b)), jump.get((b if end == 'start' else a, end), 0.0)
        if key not in worst or size > worst[key][0]:
            worst[key] = size, row, tall(a) or tall(b)
    near = lambda row: (row[0], row[1][row[2] - 4:row[2] + 4], (4,))
    some = lambda tiles, n: [tiles[int(round(i))] for i in np.linspace(0, len(tiles) - 1, n)]
    versions = [[n for n in (g, f'{g}_2', f'{g}_3', f'{g}_4') if n in clip_rows] for g in dict.fromkeys(group(n) for n in clip_rows if group(n) != n)]
    pairs = [v[k:k + 2] for v in versions for k in (0, 2) if v[k:k + 2]]
    single = [n for n in clip_rows if not any(n in v for v in versions)]
    return ([(clip_rows[n][0], some(clip_rows[n][1], 8), (), tall(n)) for n in single]
            + [('   |   '.join(clip_rows[n][0] for n in pair), [t for n in pair for t in some(clip_rows[n][1], 4)], (), any(map(tall, pair))) for pair in pairs]
            + both
            + [(*near(row), high) for _, row, high in worst.values()]
            + [(*near(row), True) for name, row in blend_rows.items() if '_right' not in name])


def draw_frames(blend, frames, names, basecolor, log, minutes, extra, size=(480, 360), view='side'):
    """Every frame of the named clips, dealt out to a few Blenders."""
    def one(k):
        common.blender(None, REVIEW, ['--blend', blend, '--out', frames, '--clips', ','.join(names[k::RENDERERS]), '--every', 1,
                                      '--views', view, '--size', f'{size[0]}x{size[1]}', *extra] + (['--basecolor', basecolor] if basecolor else []),
                       log.with_name(f'review-{k}.log'), minutes)
    with ThreadPoolExecutor(RENDERERS) as pool:
        list(pool.map(one, [k for k in range(RENDERERS) if names[k::RENDERERS]]))
    return lambda clip, f: frames / f'{clip}-{view}-{f:03d}.png'


def moved_by_the_game(clip):
    return bool((clip['solve'] or {}).get('actor_shift_m'))


def change_sheets(out, records, basecolor, minutes, close=()):
    """The changes in consecutive frames, a red line at the cut. Returns the numbers of the report and the rows."""
    by = {c['name']: c for c in records}
    todo = change_frames(records)
    shown = [x for x in todo if not moved_by_the_game(by[x[2]])]
    names = [n for n in by if any(n in (x[0], x[2]) for x in shown)]
    at = draw_frames(out / 'animations.blend', out / 'work' / 'changes', names, basecolor, out / 'x', minutes, ['--travel', *close])
    rows = {(a, b, 'start' if by[b]['joins'] and by[b]['joins'].get('start', [''])[0] == a else 'end'):
            (f'{a} -> {b}', [(f, at(a, f)) for f in fa] + [(f, at(b, f)) for f in fb], len(fa)) for a, fa, b, fb in shown}
    boards(list(rows.values()), out / 'review' / 'changes', 8)
    met = [(c['name'], j, (c['solve'] or {}).get('impact') == end) for c in records for end, j in c['measured'].get('joins', {}).items()]
    return {'count': len(todo), 'unmeasured': len(todo) - len(met), 'impacts': sum(hit for _, _, hit in met), 'impact_clips': sorted({n for n, _, hit in met if hit}),
            'worst_gap_m': max((j['gap_m'] for _, j, _ in met), default=0.0),
            'worst_jump_of_speed_m_s': max((j['excess_m_s'] for _, j, hit in met if not hit), default=0.0)}, rows   # a blow or a landing changes the speed by intent


# ---- the changes the game makes itself -----------------------------------------------------------------------------------

def blend(body, a, b, seconds, at):
    """The change from clip a, left at the share `at` of its length, to clip b, as the Animation Blueprint makes it. a, b: (record,
    track). seconds: of the Dead Blending, b from its first frame; 'space': two clips of one blend space, both going on in step."""
    (ca, A), (cb, B) = a, b
    long = lambda c: c['frames'] / c['fps']
    space = seconds == 'space'
    T = SPACE_S if space else seconds
    fine = np.linspace(-1, 1, 4001)
    weight = flow.fade(np.clip(fine / T, 0, 1))
    speed = (ca['speed_cm_s'] + (cb['speed_cm_s'] - ca['speed_cm_s']) * weight) / 100            # the movement of the actor passes over in the same time
    turning = np.radians((ca['turn_rate_deg_s'] or 0) + ((cb['turn_rate_deg_s'] or 0) - (ca['turn_rate_deg_s'] or 0)) * weight)
    grow = lambda v: (lambda s: s - np.interp(0, fine, s))(np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2)] * (fine[1] - fine[0]))
    heading = grow(turning)
    path = grow(speed * np.sin(heading)), grow(-speed * np.cos(heading)), heading
    place = lambda t: np.stack([np.interp(t, fine, v) for v in path], 1)
    phase = grow(1 / (long(ca) + (long(cb) - long(ca)) * weight)) + at                          # a blend space plays its clips in step
    before = lambda t: flow.sample(A, at * long(ca) + t, ca['loop'])
    if space:
        after = lambda t: flow.mix([flow.sample(c, np.interp(t, fine, phase) * long(r), True) for r, c in (a, b)],
                                   [1 - np.interp(t, fine, weight), np.interp(t, fine, weight)])
    else:
        after = lambda t: flow.sample(B, t, cb['loop'])
    got = flow.passage(body, before, after, place, (), 0.0, T, 'none' if space else 'dead', LEAD / 30, TAIL / 30)
    return got, place(np.arange(-LEAD, TAIL + 1) / 30)


def handed_over(records, arrays, name):
    """A cut at which the game moves the actor (actor_shift_m) and lets it fall: both sides as they stand in the world."""
    by = {c['name']: c for c in records}
    c = by[name]
    other, f = c['joins']['start']
    turn, shift = (np.concatenate([arrays[f'{other}__{k}'][f - LEAD:f + 1], arrays[f'{name}__{k}'][1:TAIL + 1]]) for k in ('turn', 'shift'))
    t = np.arange(1, TAIL + 1) / c['fps']
    return turn, shift, np.r_[np.zeros((LEAD + 1, 3)), np.array(c['solve']['actor_shift_m']) + np.stack([0 * t, 0 * t, -4.905 * t * t], 1)]


def blend_sheets(out, rig, records, arrays, skeleton, blends, basecolor, minutes):
    """The blends keyed as short clips on the rig and drawn with a camera that stands still. Returns the numbers of the report and the rows."""
    by, s, fps = {c['name']: c for c in records}, skeleton, records[0]['fps']
    body = flow.Body(s.names, s.parent, s.head)
    carried = [b for b, p in enumerate(s.parent) if p >= 0 and s.parent[p] < 0 and s.names[b] != 'position_marker']      # what hangs from the root
    track = lambda n: (by[n], (arrays[f'{n}__turn'], arrays[f'{n}__shift']))
    clips, keyed, rows, report = [], {}, [], {}

    def key(name, turn, shift, gait=None):
        clips.append({'name': name, 'gait': gait, 'fps': fps, 'frames': LEAD + TAIL, 'loop': False, 'speed_cm_s': 0.0, 'turn_rate_deg_s': 0.0, 'travel_cm': None, 'markers': []})
        keyed[f'{name}__turn'], keyed[f'{name}__shift'] = turn, shift
    for name in [c['name'] for c in records if moved_by_the_game(c) and c['joins']['start'][0] in by]:
        turn, shift, off = handed_over(records, arrays, name)
        shift[:, carried] += off[:, None]
        other = by[name]['joins']['start'][0]
        key(f'{other}__{name}', turn, shift)
        rows.append((f'{other} -> {name}: the game moves the actor by {by[name]["solve"]["actor_shift_m"]} m and it falls', f'{other}__{name}'))
    for a, b, seconds in blends:
        if a not in by or b not in by:
            continue
        got = [(at, *blend(body, track(a), track(b), seconds, at)) for at in ((0, 0.25, 0.5, 0.75) if by[a]['loop'] else (0.5,))]
        at, r, where = max(got, key=lambda g: g[1]['jump'] - g[1]['usual'])
        turn, shift = (v.copy() for v in r['track'])
        half = where[:, 2] / 2
        for c in carried:
            turn[:, c] = flow.qmul(np.stack([np.cos(half), 0 * half, 0 * half, np.sin(half)], 1), turn[:, c])
            shift[:, c] = r['H'][:, c] - s.head[c]
        key(f'{a}__{b}', turn, shift, 'swim' if 'swim' in (by[a].get('gait'), by[b].get('gait')) else None)
        how = 'blend space' if seconds == 'space' else f'Dead Blending {seconds} s'
        report[f'{a} -> {b}'] = {'how': how, 'left_at': at, 'jump_m_s': r['jump'], 'usual_m_s': r['usual'], 'excess_m_s': round(max(0.0, r['jump'] - r['usual']), 3)}
        rows.append((f'{a} -> {b}: {how}, jump {r["jump"]} m/s, inside the clips {r["usual"]} m/s', f'{a}__{b}'))
    work = out / 'work' / 'blends'
    work.mkdir(parents=True)
    (work / 'clips.json').write_text(json.dumps({'clips': clips}), encoding='utf8')
    np.savez_compressed(work / 'clips.npz', **keyed)
    common.blender(None, KEYS, ['apply', '--rig', rig, '--out', work, '--clips', work / 'clips.json', '--arrays', work / 'clips.npz', '--name', 'Blends'], out / 'anim.log', minutes)
    at = draw_frames(work / 'animations.blend', work / 'frames', [c['name'] for c in clips], basecolor, out / 'x', minutes, ['--fixed'])
    rows = {name: (title, [(f - LEAD, at(name, f)) for f in range(LEAD + TAIL + 1)], LEAD + 1) for title, name in rows}
    boards(list(rows.values()), out / 'review' / 'blends', 8)
    met = {n for x in change_frames(records) for n in (x[0], x[2])} | {n for x in blends for n in x[:2]}
    return {'count': len(report), 'worst_jump_of_speed_m_s': max((r['excess_m_s'] for r in report.values()), default=0.0),
            'clips_in_no_change': sorted(set(by) - met), 'each': report}, rows


def run(a):
    out, rig, clips_tool = Path(a.out).resolve(), Path(a.rig).resolve(), importlib.import_module(f'{a.body}_clips')
    if not rig.is_file() or rig.suffix.lower() != '.blend':
        raise ValueError('--rig must be an existing .blend file')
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
        skeleton = skeleton_of(work, clips_tool)
        if hasattr(skeleton, 'respect'):                                      # the joint limits the rig stage measured on this mesh
            skeleton.respect(json.loads((rig.parent / 'rig-report.json').read_text(encoding='utf8'))['measurement'])
        records, arrays = clips_tool.author(skeleton, only=a.only.split(',') if a.only else None)
        heads = {k[:-6]: arrays.pop(k) for k in list(arrays) if k.endswith('__head')}
        write_clips(out, a.name, report['rig_sha256'], records)
        np.savez_compressed(work / 'clips.npz', **arrays)
        common.blender(None, KEYS, ['apply', '--rig', rig, '--out', out, '--clips', out / 'clips.json', '--arrays', work / 'clips.npz',
                                    '--name', a.name], log, left())
        back = base.arrays_of(out / 'readback.npz')
        facts = json.loads((out / 'readback.json').read_text(encoding='utf8'))
        for clip in records:
            error = float(np.linalg.norm(back[clip['name']] - heads[clip['name']], axis=2).max() * 1000)
            clip['readback_error_mm'] = round(error, 4)
            if error > base.READBACK_MM:
                clip['failures'].append(f'the keyed armature differs from the authored clip by {error:.2f} mm')
            if not (out / 'fbx' / facts[clip['name']]['fbx']).is_file():
                clip['failures'].append('FBX not written')
            clip['tracks'] = facts[clip['name']]
            report['failures'] += [f"{clip['name']}: {f}" for f in clip['failures']]
        if not a.no_review:
            render(out, records, a.basecolor, left(), CLOSE.get(a.body, ()))
            if a.changes:
                tiles = lambda n: sorted((out / 'work' / 'frames').glob(f'{n}-side-*.png'))
                sheets = {c['name']: (f"{c['name']}  {c['frames']} frames  {c['speed_cm_s']:.0f} cm/s", [(int(f.stem[-3:]), f) for f in tiles(c['name'])], None) for c in records}
                boards(list(sheets.values()), out / 'review' / 'clips', 10)
                report['changes'], cuts = change_sheets(out, records, a.basecolor, left(), CLOSE.get(a.body, ()))
                blends = {}
                if hasattr(clips_tool, 'BLENDS'):
                    report['blends'], blends = blend_sheets(out, rig, records, arrays, skeleton, clips_tool.BLENDS, a.basecolor, left())
                size = skeleton.height
                tall = lambda n: heads[n][..., 2].min() < -0.05 * size or heads[n][..., 2].max() > 0.5 * size
                rows = for_the_panel(records, sheets, cuts, blends, tall)
                target = out / 'review' / 'panel'
                report['panel'] = pack_close(rows, target, a.panel_bytes) if a.panel_bytes else pack(rows, target)
        write_clips(out, a.name, report['rig_sha256'], records)
        report['clip_count'] = len(records)
        report['clips'] = {c['name']: {**c['measured'], 'readback_error_mm': c['readback_error_mm'], 'failures': c['failures']} for c in records}
    except (common.Failed, OSError, KeyError, ValueError) as exc:
        report['failures'].append(str(exc))
    if base.digest(rig) != report['rig_sha256']:
        report['failures'].append('the rig changed during the stage')
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    for name in ('readback.npz', 'readback.json', *(f'review-{k}.log' for k in range(RENDERERS))):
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
    p.add_argument('--name', required=True, help='asset name, e.g. Hexapod')
    p.add_argument('--basecolor', help='painted colour for the review frames')
    p.add_argument('--only', help='clip or author names, for a pilot')
    p.add_argument('--body', choices=('hexapod', 'serpent', 'dome_quadruped', 'hooked_serpent', 'chain_quadruped'), default='hexapod')
    p.add_argument('--changes', action='store_true', help='also every change between two clips in consecutive frames')
    p.add_argument('--panel-bytes', type=int, help='bytes the pictures of the reviewer may have when the clips go to a review of their own: larger, lighter frames (pack_close)')
    p.add_argument('--no-review', action='store_true')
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
