"""Is this a leg, is this a hand? The form of a body against real people, in numbers and in clay beside photographs, before UV, bake, rig and clips.

  python Pipeline/creature/body_check.py MODEL.glb|BODY.npz --sex woman|man --out FOLDER [--style normal|hero|slim]
         [--leg-only "name,name"] [--hand-only "name,name"] [--without "name,name"]   which meshes or materials are the bare leg, the bare hand
         [--parts leg,hand] [--covered 1.43-2]   places of the leg (0 hip, 1 knee, 2 ankle) under a boot or cloth: shown, not judged
         [--cloth 2]     thickness in mm of tight trousers over the leg, taken off all round and written into the report
         [--joints FILE.json]   {"thigh_l": [x, y, z], ...} for a mesh without skeleton: a high, or a loose hand (--parts hand; z up, front -y, metres; left side)
         [--photos FOLDER] [--concept leg.jpg,hand.jpg] [--no-sheet] [--name NAME]

Writes FOLDER/body-check.json (every number, its range, passed) and FOLDER/body-sheet.jpg: leg and hand from six sides, closed fist, each beside the photograph of the same side
(leg-front, leg-front45, leg-outside, leg-back45, leg-back, leg-inside, hand-back, hand-palm, hand-thumb, hand-little, hand-turned, hand-tips, fist-palm, fist-front .jpg; default _tmp/anatomy/photos/set;
a subfolder man or woman is used first, sources.json names each).
A sheet with photographs never goes into git. Exit code 1 when a number is outside. THE NUMBERS ALONE NEVER PASS A LEG OR A HAND:
the sheet is looked at by somebody who did not make the body, point by point of the look list (body_gate.py sign). The knob of a kneecap and curled toes pass every number and are wrong.
Ranges and their sources: body_guide.json, Docs/analysis/anatomy/."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'Tools/uv-relax-lib'), str(Path(__file__).resolve().parent)]          # numba with the NumPy it wants, before NumPy itself
import numpy as np

import body_form as bf

GUIDE = Path(__file__).with_name('body_guide.json')
VERSION = 1


def leg_numbers(body, cloth=0.):
    l = bf.leg(body, cloth=cloth)
    m = bf.leg_marks(l)
    for k in list(m):
        if not k.endswith('_at') and '_over_' not in k:
            m[k] *= 100
    m['calf_heads'] = m['calf_inner_at'] - m['calf_outer_at']
    m['shin_over_thigh'] = l['shin'] / l['thigh']
    return l, m


def hand_numbers(body, leg_length=None):
    h = bf.hand(body)
    f, n = h['fingers'], h['length']
    r = lambda finger, tag, key: (f[finger]['rows'][tag] or {}).get(key, np.nan)
    mean = lambda q: float(np.nanmean(q)) if not np.isnan(q).all() else np.nan
    four = bf.FINGERS
    m = dict(knuckle=f['middle']['knuckle'], palm_width=(h['palm']['knuckles'] or {}).get('width', np.nan) / n,
             index_pip=r('index', 'pip', 'width') / n, index_dip=r('index', 'dip', 'width') / n,
             taper=mean(np.array([r(k, 'dip', 'width') / r(k, 'pip', 'width') for k in four])),
             pinky_middle=r('pinky', 'pip', 'width') / r('middle', 'pip', 'width'),
             thick_dip=mean(np.array([r(k, 'dip', 'depth') / r(k, 'dip', 'width') for k in four])),
             thick_pad=mean(np.array([r(k, 'pad', 'depth') / r(k, 'pad', 'width') for k in four])),
             index_reach=f['index']['reach'], ring_reach=f['ring']['reach'], pinky_reach=f['pinky']['reach'], thumb_reach=h['thumb_reach'], arc_off=h['arc_off'],
             web=mean(np.array([np.nan if f[k]['web'] is None else f[k]['web'] for k in four])))
    if leg_length:
        m['length_leg'] = n / leg_length
    return h, m


# where on the leg a number is taken: a covered place takes it out of the judgement
PLACE = dict(thigh_girth=(.27,), mid_thigh_girth=(.5,), over_knee_girth=(.93,), calf_girth=(1.22, 1.42), calf_at=(1.22, 1.42), ankle_girth=(1.76, 1.92), ankle_at=(1.76, 1.92), calf_over_ankle=(1.32, 1.84), thigh_over_knee=(.5, .93),
             calf_over_under_knee=(1.1, 1.36), under_knee_at=(1.04, 1.18), cap_at=(.9, 1.2), cap_step=(.9, 1.2), calf_back=(1.0, 1.3, 1.86), calf_outer=(1.06, 1.3, 1.8), calf_heads=(1.06, 1.3, 1.8), thigh_front=(.24, .5, .96), thigh_front_at=(.24, .5, .96))


def judge(part, numbers, sex, style='normal', covered=None, guide=None):
    """One row for every number of the guide: value, range, True, False or None (covered or not to be measured)."""
    rows = []
    for key, g in (guide or json.loads(GUIDE.read_text(encoding='utf8')))[part].items():
        if key not in numbers and key == 'length_leg':
            continue
        v = numbers.get(key, np.nan)
        lo, hi = g[sex]
        if style in g:
            a, b = g[style]
            lo, hi = lo if a is None else min(a, lo), hi if b is None else max(b, hi)
        hidden = bool(covered) and part == 'leg' and any(covered[0] <= p <= covered[1] for p in PLACE.get(key, ()))
        ok = None if hidden else bool(np.isfinite(v) and (lo is None or v >= lo) and (hi is None or v <= hi))
        rows.append(dict(key=key, say=g['say'], value=None if not np.isfinite(v) else round(float(v), 4), low=lo, high=hi, ok=ok, source=g['source'], cure=g['cure'], note='covered' if hidden else ('' if np.isfinite(v) else 'cannot be measured')))
    return rows


def stations(l):
    """The table of twelve sections: place, width and depth in cm and in % of the leg."""
    out = []
    for t in (.20, .35, .50, .65, .80, .92, 1.0, 1.10, 1.30, 1.50, 1.70, 1.88):
        r = l['rows'][int(np.abs(l['u'] - t).argmin())]
        out.append(dict(at=t) if r is None else dict(at=t, width_cm=round(100 * r['width'], 1), depth_cm=round(100 * r['depth'], 1), width=round(100 * r['width'] / l['length'], 1), depth=round(100 * r['depth'] / l['length'], 1), form=round(100 * r['form'], 1)))
    return out


def fingers(h):
    return {f: {t: None if r is None else [round(1000 * r['width'], 1), round(1000 * r['depth'], 1)] for t, r in q['rows'].items() if not (f == 'thumb' and t in ('mid1', 'pip'))} for f, q in h['fingers'].items()}


def text(rows):
    say = lambda x: '' if x is None else f'{x:g}'
    return '\n'.join(f"{ {True: 'ok  ', False: 'FAIL', None: '-   '}[r['ok']]} {r['say'][:62]:62} {'?' if r['value'] is None else round(r['value'], 3):>8}   {say(r['low']):>6} .. {say(r['high']):<6} {r['note'] or ('' if r['ok'] is not False else r['cure'])}" for r in rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('model')
    p.add_argument('--sex', choices=('man', 'woman'), required=True)
    p.add_argument('--style', choices=('normal', 'hero', 'slim'), default='normal')
    p.add_argument('--out', required=True)
    p.add_argument('--name')
    for k in ('leg-only', 'hand-only', 'without', 'concept'):
        p.add_argument('--' + k, default='')
    p.add_argument('--parts', default='leg,hand')
    p.add_argument('--covered')
    p.add_argument('--cloth', type=float, default=0., metavar='MM')
    p.add_argument('--joints')
    p.add_argument('--photos', default=str(ROOT / '_tmp/anatomy/photos/set'))
    p.add_argument('--no-sheet', action='store_true')
    a = p.parse_args()
    words = lambda s: tuple(w for w in s.split(',') if w)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    covered = tuple(float(x) for x in a.covered.split('-')) if a.covered else None
    parts = words(a.parts)
    leg_body = bf.load(a.model, words(a.leg_only), words(a.without), a.joints)
    hand_body = bf.load(a.model, words(a.hand_only), words(a.without), a.joints) if a.hand_only != a.leg_only else leg_body
    report = dict(version=VERSION, model=str(Path(a.model)), sha256=hashlib.sha256(Path(a.model).read_bytes()).hexdigest(), sex=a.sex, style=a.style, covered=covered, cloth_mm=a.cloth, joints=a.joints, parts=list(parts), checks={})
    l = h = None
    J = leg_body.J
    length = float(np.linalg.norm(J['calf_l'] - J['thigh_l']) + np.linalg.norm(J['foot_l'] - J['calf_l'])) if {'thigh_l', 'calf_l', 'foot_l'} <= set(J) else None
    need = {'leg': 'foot_', 'hand': 'middle_03_'}
    for side in 'lr':
        if not any(need[k] + side in J for k in parts):
            continue
        B, H = (leg_body, hand_body) if side == 'l' else (leg_body.flipped(), hand_body.flipped())
        if 'leg' in parts:
            q, m = leg_numbers(B, a.cloth / 1000)
            report['checks']['leg_' + side] = dict(length_m=round(q['length'], 4), rows=judge('leg', m, a.sex, a.style, covered), stations=stations(q))
            l = l or q
        if 'hand' in parts:
            q, m = hand_numbers(H, length)
            report['checks']['hand_' + side] = dict(length_mm=round(1000 * q['length'], 1), rows=judge('hand', m, a.sex, a.style), width_and_thickness_mm=fingers(q))
            h = h or q
    report['failed'] = [f"{k}: {r['say']} {r['value']} ({r['low']} .. {r['high']})" for k, c in report['checks'].items() for r in c['rows'] if r['ok'] is False]
    report['passed'] = not report['failed']
    if not a.no_sheet:
        import body_sheet
        sheet = out / 'body-sheet.jpg'
        report['photos'] = body_sheet.make(leg_body, hand_body, l, h, sheet, Path(a.photos), a.name or leg_body.name, a.sex, report, [Path(x) for x in words(a.concept)])
        report['sheet'] = sheet.name
        report['sheet_sha256'] = hashlib.sha256(sheet.read_bytes()).hexdigest()
    report['look'] = json.loads(GUIDE.read_text(encoding='utf8'))['look']
    (out / 'body-check.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    for k, c in report['checks'].items():
        if k.endswith('_l') or k[:-1] + 'l' not in report['checks'] or any(r['ok'] is False for r in c['rows']) != any(r['ok'] is False for r in report['checks'][k[:-1] + 'l']['rows']):
            print('##', k), print(text(c['rows']))
    print('NUMBERS INSIDE. That passes nothing yet: look at the sheet, then body_gate.py sign' if report['passed'] else f"FAILED: {len(report['failed'])} numbers", '->', out / 'body-check.json')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
