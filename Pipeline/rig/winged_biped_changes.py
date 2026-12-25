"""The changes from one clip of a winged biped to another, measured and drawn (winged_biped_anim_stage.py --changes). System
python: numpy; the measures are those of motion_continuity.py, the boards those of hexapod_anim_stage.py.

joins    every place where a clip begins or ends on a frame of another: the gap in pose, and by how much a joint changes its
         speed there beyond what it does inside the loop anyway, both on the ground of the game. A blow or the ground stops the
         body on purpose: those cuts (STRUCK) are counted by themselves.
blends   the changes the Animation Blueprint makes itself (BLENDS of winged_biped_clips.py), with the formulas of the engine:
         the worst of four moments of the loop that is left. Those inside a blend space are counted by themselves (there the
         creature banks into a turn, both clips going on), and so is the fall into the ground.
draw     DIR/review: clips-<n>.png, every clip in twelve frames; changes-<n>.png, every join in consecutive frames, eight before
         the cut (red line) and eight after it; blends-<n>.png, six before and ten after; panel-<n>.jpg for the reviewer, who
         gets every image at 1024 pixels, PANEL_BYTES in all: every clip, every kind of blow, and of the other changes the
         PANEL_WORST with the largest jump of speed. All of them would only fit as a blur; the report says what is left out.
One camera for both sides of a cut: it stands still beside the actor, and the ground goes by under it."""
from __future__ import annotations

import numpy as np

import hexapod_anim_stage as boards_
import motion_continuity as flow
import winged_biped_clips as clips_tool

FLYING = ('fly', 'glide', 'hover')
STRUCK = ('flinch_', 'hit_reaction', 'air_hit_', 'knockdown_', 'jump_land', 'death')     # clips whose first frame is the blow or the ground
GROUND = '-> death_air_land'                             # the one blend in which the ground stops the body: a dead weight strikes it
CLIP_FRAMES = 12
PANEL_WORST = 24
AGAIN = ('_right', 'death_start')                        # what another clip already shows: its mirror image, the first frames of the same death
LOW = ('idle', 'walk', 'run', 'turn_', 'flinch_', 'hit_reaction', 'swim', 'sleep', 'death_start_collapse', 'knockdown_forward')   # the middle of the picture holds all of these
GROUND_CAMERA, AIR_CAMERA = ('side', 4.5, [0.0, 0.45, 0.95]), ('three_quarter', 5.4, [0.0, 0.25, 1.05])     # view, metres across, middle


def ways(records, arrays):
    """{clip: (samples, 4)}: where the game has the actor, x, y, z in metres and the heading. High in the air is the height at
    which the take-off hands over to the hover."""
    high = max((c['rise_cm'][-1] / 100 for c in records if c['name'] == 'takeoff' and c['rise_cm']), default=2.6)
    out = {}
    for c in records:
        n = c['frames'] + 1
        t, v, w = np.arange(n) / c['fps'], c['speed_cm_s'] / 100, np.radians(c['turn_rate_deg_s'] or 0)
        x, y, yaw = (v / w * (1 - np.cos(w * t)), -v / w * np.sin(w * t), w * t) if w else (0 * t, -v * t, 0 * t)
        way = np.stack([x, y, 0 * t, yaw], 1)
        way[:, :3] += arrays[f"{c['name']}__travel"]
        if c['gait'] in FLYING and c['name'] != 'jump_loop':
            way[:, 2] += high
        out[c['name']] = way
    return out


def points(s, turn, shift):
    """Every bone's head, then every bone's tail, (samples, 2 bones, 3), in the frame of the actor."""
    n, still = len(s.order), np.zeros((len(turn), len(s.order), 4))
    still[..., 0] = 1
    body = flow.Body(s.order + [b + '.tip' for b in s.order], s.parent + list(range(n)), np.concatenate([s.heads, s.tails]))
    return body.names, body.joints(np.concatenate([turn, still], 1), np.concatenate([shift, np.zeros((len(turn), n, 3))], 1))


def joins(s, records, arrays):
    """Writes measured['joins'] of every clip that begins or ends on another one: {end: {to, gap_m, excess_m_s, joint, struck}}."""
    by, seen = {c['name']: c for c in records}, {}

    def of(name):
        if name not in seen:
            seen[name] = points(s, arrays[name + '__turn'], arrays[name + '__shift'])
        return seen[name]
    for c in records:
        met = {end: j for end, j in (c['joins'] or {}).items() if j[0] in by}
        if not met:
            continue
        names, P = of(c['name'])
        c['measured']['joins'] = {}
        way = arrays[c['name'] + '__travel'] * (not c['name'].startswith('jump'))   # a jump and a fall are moved by the physics of the game, on both sides
        for end, (other, frame) in met.items():
            loop = by[other]
            theirs = of(other)[1]
            gap = float(np.linalg.norm(P[0 if end == 'start' else -1] - theirs[frame], axis=1).max())
            speed = loop['speed_cm_s'] / 100 if way[:, 1].any() else 0.0          # in the air the game moves the actor, on both sides alike
            on = P + way[:, None] + np.array([0, speed, 0]) * (np.arange(len(P)) / c['fps'])[:, None, None]
            _, excess, joint = flow.join(on, end, theirs, frame, loop=loop['loop'], fps=c['fps'])
            c['measured']['joins'][end] = {'to': other, 'gap_m': round(gap, 5), 'excess_m_s': round(excess, 3), 'joint': names[joint],
                                           'struck': end == 'start' and c['name'].startswith(STRUCK)}


def report(records):
    met = [(c['name'], end, j) for c in records for end, j in c['measured'].get('joins', {}).items()]
    asked = sum(len(c['joins'] or {}) for c in records)
    calm = [(j['excess_m_s'], n, end) for n, end, j in met if not j['struck']]
    return {'count': asked, 'unmeasured': asked - len(met), 'worst_gap_m': max((j['gap_m'] for *_, j in met), default=0.0),
            'worst_jump_of_speed_m_s': max(calm, default=(0.0,))[0], 'worst_at': list(max(calm, default=(0.0,))[1:]),
            'impacts': sum(j['struck'] for *_, j in met), 'impact_clips': sorted(n for n, _, j in met if j['struck'])}


def blends(s, records, arrays):
    """The numbers of every blend, and what was shown at it: {from__to: (title, in the air, turn, shift, place)}."""
    by = {c['name']: c for c in records}
    body = flow.Body(s.order, s.parent, s.heads)
    track = lambda n: (by[n], (arrays[f'{n}__turn'], arrays[f'{n}__shift']))
    each, shown = {}, {}
    for a, b, seconds in clips_tool.BLENDS:
        if a not in by or b not in by:
            continue
        got = [(at, *boards_.blend(body, track(a), track(b), seconds, at)) for at in ((0, 0.25, 0.5, 0.75) if by[a]['loop'] else (0.5,))]
        at, r, where = max(got, key=lambda g: g[1]['jump'] - g[1]['usual'])
        how = 'blend space' if seconds == clips_tool.SPACE else f'Dead Blending {seconds} s'
        each[f'{a} -> {b}'] = {'how': how, 'left_at': at, 'jump_m_s': r['jump'], 'usual_m_s': r['usual'], 'excess_m_s': round(max(0.0, r['jump'] - r['usual']), 3)}
        air = by[a]['gait'] in FLYING or by[b]['gait'] in FLYING
        place = np.concatenate([where[:, :2], np.full((len(where), 1), 2.6 if air else 0.0), where[:, 2:]], 1)
        shown[f'{a}__{b}'] = f'{a} -> {b}: {how}, jump {r["jump"]} m/s, inside the clips {r["usual"]} m/s', air, *r['track'], place
    met = {n for x in boards_.change_frames(records) for n in (x[0], x[2])} | {n for x in clips_tool.BLENDS for n in x[:2]}
    kind = lambda n: 'ground' if n.endswith(GROUND) else 'space' if each[n]['how'] == 'blend space' else 'dead'
    worst = lambda k: max(((r['excess_m_s'], n) for n, r in each.items() if kind(n) == k), default=(0.0, ''))
    (dead, dead_at), (bank, bank_at) = worst('dead'), worst('space')
    return {'count': len(each), 'worst_jump_of_speed_m_s': dead, 'worst_at': dead_at, 'worst_in_a_blend_space_m_s': bank, 'worst_in_a_blend_space_at': bank_at,
            'into_the_ground_m_s': worst('ground')[0], 'into_the_ground_at': worst('ground')[1],
            'clips_in_no_change': sorted(set(by) - met), 'each': each}, shown


def worst(records, cuts, numbers, most=PANEL_WORST):
    """What the reviewer sees of the changes: (keys of cuts, keys of numbers['each'], {left_out, largest_left_out_m_s})."""
    met = {(c['name'], end): j for c in records for end, j in c['measured'].get('joins', {}).items()}
    kind = lambda n: n[:-2] if n[-2:] in ('_2', '_3', '_4') else n
    again = lambda *names: any(a in n for a in AGAIN for n in names)
    struck, others = [], {}
    for key in cuts:
        a, b, end = key
        j = met[b if end == 'start' else a, end]
        if again(a, b):
            continue
        if j['struck']:
            struck.append(key)
        elif j['excess_m_s'] >= others.get((kind(a), kind(b)), (0.0, None))[0]:
            others[kind(a), kind(b)] = j['excess_m_s'], key
    others = list(others.values()) + [(r['excess_m_s'], n) for n, r in numbers['each'].items() if not again(n)]
    others.sort(key=lambda x: -x[0])
    shown, rest = [k for _, k in others[:most]], others[most:]
    return struck + [k for k in shown if isinstance(k, tuple)], [k for k in shown if isinstance(k, str)], {
        'changes_shown': len(struck) + len(shown), 'left_out': len(rest), 'largest_left_out_m_s': rest[0][0] if rest else 0.0}


def on_plain_ground(rows, folder):
    """The rows with the pattern of the ground wiped out: at the size of the panel it is noise that takes the room of the
    creature. The shadow stays."""
    from concurrent.futures import ThreadPoolExecutor

    from PIL import Image, ImageFilter
    folder.mkdir(parents=True, exist_ok=True)
    paths = {p: folder / f'{p.parent.name}-{p.name}' for _, tiles, *_ in rows for _, p in tiles}

    def wipe(pair):
        image = Image.open(pair[0]).convert('RGB')
        a = np.array(image)
        ground = np.median(a.reshape(-1, 3), 0)
        a[np.abs(np.asarray(image.filter(ImageFilter.GaussianBlur(2))) - ground).max(2) < 9] = ground
        Image.fromarray(a).save(pair[1])
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(wipe, paths.items()))
    return [(title, [(f, paths[p]) for f, p in tiles], *rest) for title, tiles, *rest in rows]


def draw(s, records, arrays, work, review, render):
    """All the boards. render(arrays file, jobs, folder) draws the frames. Returns (changes, blends, panel) for the report."""
    by = {c['name']: c for c in records}
    air = lambda *names: any(by[n]['gait'] in FLYING or n in ('takeoff', 'land') for n in names)
    camera = lambda flies: dict(zip(('view', 'span', 'middle'), AIR_CAMERA if flies else GROUND_CAMERA))
    cuts, wanted = [], {}
    for a, fa, b, fb in boards_.change_frames(records):
        view = camera(air(a, b))
        cuts.append((a, fa, b, fb, view['view']))
        for clip, frames in ((a, fa), (b, fb)):
            wanted.setdefault((clip, view['view']), (view, set()))[1].update(frames)
    jobs = [{'clip': clip, 'frames': sorted(frames), **view} for (clip, _), (view, frames) in wanted.items()]
    render(work / 'clips.npz', jobs, work / 'changes')
    rows = {(a, b, 'start' if (by[b]['joins'] or {}).get('start', [''])[0] == a else 'end'):
            (f'{a} -> {b}', [(f, work / 'changes' / f'{n}-{view}-{f:03d}.png') for n, frames in ((a, fa), (b, fb)) for f in frames], len(fa)) for a, fa, b, fb, view in cuts}
    boards_.boards(list(rows.values()), review / 'changes', 8)

    numbers, shown = blends(s, records, arrays)
    np.savez(work / 'blends.npz', **{f'{n}__{k}': v for n, (_, _, *track) in shown.items() for k, v in zip(('turn', 'shift', 'place'), track)})
    last = boards_.LEAD + boards_.TAIL
    render(work / 'blends.npz', [{'clip': n, 'frames': list(range(last + 1)), **camera(flies)} for n, (_, flies, *_) in shown.items()], work / 'blends')
    mixed = {n: (title, [(f - boards_.LEAD, work / 'blends' / f"{n}-{camera(flies)['view']}-{f:03d}.png") for f in range(last + 1)], boards_.LEAD + 1)
             for n, (title, flies, *_) in shown.items()}
    boards_.boards(list(mixed.values()), review / 'blends', 8)

    pick = lambda c: sorted({int(round(v)) for v in np.linspace(0, c['frames'] - (1 if c['loop'] else 0), CLIP_FRAMES)})
    seen_from = lambda c: 'three_quarter' if air(c['name']) else 'side'
    render(work / 'clips.npz', [{'clip': c['name'], 'view': seen_from(c), 'frames': pick(c)} for c in records], work / 'rows')
    sheets = {c['name']: (f"{c['name']}  {c['frames']} frames  {c['speed_cm_s']:.0f} cm/s", [(f, work / 'rows' / f"{c['name']}-{seen_from(c)}-{f:03d}.png") for f in pick(c)], None)
              for c in records}
    boards_.boards(list(sheets.values()), review / 'clips', 10)
    tall = lambda n: not n.startswith(LOW) or n == 'idle_roar'
    cut, mix, left = worst(records, rows, numbers)
    mix = [n.replace(' -> ', '__') for n in mix]
    seen = boards_.for_the_panel(records, sheets, {k: rows[k] for k in rows if k in cut}, {k: mixed[k] for k in mixed if k in mix}, tall)
    return report(records), numbers, {**boards_.pack(on_plain_ground(seen, work / 'panel'), review / 'panel'), **left}
