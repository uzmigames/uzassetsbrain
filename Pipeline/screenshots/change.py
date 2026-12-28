"""Writes what was changed in the tab `screenshots` of UzCatalog into the scene file, for the picture it was changed in.

The viewer hands over only what differs ("uz.scene-change/1"; app_edit.cpp writes it, compose.py --change reads it):

    pieces      name: {at, turn, scale, up, candles}, or null for one that was taken away
    add         name: {what or like, at, turn, scale}; back: names of pieces that were left out and come back
    creatures   all of them: {from, clip, frame, at, turn, scale, glow}; from: which one of the file it was
    lights      name: [turn, up, distance, size, watts, colour, spread]; footlights: all, [from, turn, distance, size, watts, colour]
    lamps, fires    name: {power, colour, at, to ...}
    camera      the picture is taken from here; light: stops added to its exposure

A colour is null when it stayed as it was. Nothing of the set itself changes: the other pictures stay as they are.
"""
import copy
import json
import math

NEAR = .35                                       # a fire, coals and sparks this near to the middle of a piece belong to it


def tidy(x, digits=3):
    """A number as somebody would write it."""
    if isinstance(x, (list, tuple)):
        return [tidy(v, digits) for v in x]
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return x
    x = round(x, digits)
    return int(x) if x == int(x) else x


def text(value, depth=0, before=0, width=260):
    """JSON with one thing on a line, as long as it fits."""
    one = json.dumps(value, ensure_ascii=False)
    if not value or not isinstance(value, (dict, list)) or (depth and depth + before + len(one) <= width):
        return one
    pad, rows = ' ' * (depth + 1), []
    for k, v in value.items() if isinstance(value, dict) else ((None, v) for v in value):
        key = '' if k is None else json.dumps(k, ensure_ascii=False) + ': '
        rows.append(pad + key + text(v, depth + 1, len(key), width))
    a, b = '{}' if isinstance(value, dict) else '[]'
    return a + '\n' + ',\n'.join(rows) + '\n' + ' ' * depth + b


def pieces_of(plan):
    return {n: (g, p) for g, ps in plan.get('pieces', {}).items() for n, p in ps.items()}


def left_out(plan, shot):
    """The pieces of the set that this picture does without, and that can come back."""
    without = set(shot.get('without', []))
    return [{'name': n, 'group': g, 'what': p['what']} for n, (g, p) in pieces_of(plan).items() if n in without or g in without]


def belongs(at, name, piece_name, piece):
    return name == piece_name or math.dist(at[:2], piece['at']) < NEAR * max(1, piece.get('scale', 1))


def along(plan, shot, name, old, new):
    """The fire of a brazier, its sparks and the coals under a cauldron go where it goes; new None: they go out."""
    k = new and new.get('scale', 1) / old.get('scale', 1)
    a = new and math.radians(new.get('turn', 0) - old.get('turn', 0))

    def moved(at):
        x, y = (at[0] - old['at'][0]) * k, (at[1] - old['at'][1]) * k
        return tidy([new['at'][0] + x * math.cos(a) - y * math.sin(a), new['at'][1] + x * math.sin(a) + y * math.cos(a)]) + list(at[2:])
    for n, f in {**plan.get('fires', {}), **shot.get('fires', {})}.items():
        if f and belongs(f['at'], n, name, old):
            shot.setdefault('fires', {})[n] = new and {**f, 'at': moved(f['at'])}
    coals = shot.get('coals', plan.get('coals', []))
    if any(belongs(c, None, name, old) for c in coals):
        shot['coals'] = [c if not belongs(c, None, name, old) else moved(c[:2]) + [tidy(c[2] * k)] for c in coals if new or not belongs(c, None, name, old)]
    sparks = shot.get('sparks', plan.get('sparks', []))
    rising = [s for s in sparks if s['from'] != 'stream' and len(s['from']) == 1 and belongs(s['from'][0], None, name, old)]
    if rising:
        shot['sparks'] = [s if s not in rising else {**s, 'from': [moved(s['from'][0])]} for s in sparks if new or s not in rising]


def piece(plan, shot, name, c):
    base, own = pieces_of(plan), shot.get('pieces', {})
    old = own[name] if name in own else {**base[name][1], **shot.get('moved', {}).get(name, {})}
    if c is None:
        along(plan, shot, name, old, None)
        if own.pop(name, None) is None:
            shot.setdefault('without', []).append(name)
            shot.get('moved', {}).pop(name, None)
        return
    new = {k: tidy(c[k], 1 if k == 'turn' else 3) for k in ('at', 'turn', 'scale', 'candles') if k in c}
    if up := c.get('up', 0):
        k = next((k for k in ('hang', 'z') if k in old), 'sink')
        new[k] = tidy(old.get(k, 0) + (-up if k == 'sink' else up))
    along(plan, shot, name, old, {**old, **new})
    to = own[name] if name in own else shot.setdefault('moved', {}).setdefault(name, {})
    to.update({k: v for k, v in new.items() if v != old.get(k, {'turn': 0, 'scale': 1}.get(k))})


def back(plan, shot, name):
    """A piece returns; when its whole group was left out, the others of the group stay away."""
    without, (group, _) = shot.get('without', []), pieces_of(plan)[name]
    if group in without:
        without[without.index(group):without.index(group) + 1] = [n for n in plan['pieces'][group] if n != name and n not in without]
    shot['without'] = [n for n in without if n != name]


def on_piece(was, c):
    """A creature on a piece keeps what says where its ground is; the search begins where it was put, and a place kept in the file is good only for the pose and the start it was found with."""
    new = {**was, 'clip': c['clip'], 'frame': round(c['frame']), 'near': [*tidy(c['at']), was['near'][2]]}
    for k, digits, plain in ('turn', 1, None), ('scale', 3, 1), ('glow', 2, 1):
        if k in was or plain is not None and tidy(c[k], digits) != plain:
            new[k] = tidy(c[k], digits)
    if 'turn' not in was and tidy(c['turn'], 1):               # it has `facing`, a direction of the place: that one turns
        a, (x, y, z) = math.radians(c['turn']), was['facing']
        new['facing'] = tidy([x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z])
    if 'stands' in was.get('search', {}) and any(new.get(k) != was.get(k) for k in ('clip', 'frame', 'near', 'turn', 'facing', 'scale')):
        new['search'] = {k: v for k, v in was['search'].items() if k != 'stands'}
        if not new['search']:
            del new['search']
    return new


def merge(plan, name, change):
    """The plan with the change in the picture `name`; the plan given stays as it is."""
    plan = copy.deepcopy(plan)
    shot = next(s for s in plan['shots'] if s['name'] == name)
    known = {**{n: p for n, (_, p) in pieces_of(plan).items()}, **shot.get('pieces', {})}
    moved = shot.get('moved', {})
    fresh = {n: tidy({**{k: v for k, v in {**known[p['like']], **moved.get(p['like'], {})}.items() if k != 'may_go'}, **p} if 'like' in p else dict(p)) for n, p in change.get('add', {}).items()}
    for n, c in change.get('pieces', {}).items():
        piece(plan, shot, n, c)
    for n, p in fresh.items():
        if n in known:
            raise SystemExit(f'there is a piece called {n} already')
        p.pop('like', None)
        shot.setdefault('pieces', {})[n] = {k: tidy(p[k], 1 if k == 'turn' else 3) for k in sorted(p, key=lambda k: k != 'what')}
    for n in change.get('back', []):
        back(plan, shot, n)
    if 'creatures' in change:
        old, shot['creatures'] = shot['creatures'], []
        for c in change['creatures']:
            was = old[c.pop('from')]
            if 'on' in was:
                shot['creatures'].append(on_piece(was, c))
                continue
            c = {'clip': c['clip'], 'frame': round(c['frame']), 'at': tidy(c['at']), 'turn': tidy(c['turn'], 1), 'scale': tidy(c['scale']), 'glow': tidy(c['glow'], 2)}
            shot['creatures'].append({**was, **{k: v for k, v in c.items() if k in was or k not in ('scale', 'glow') or v != 1}})
    for n, l in change.get('lights', {}).items():
        was = shot['lights'].get(n) or plan.get('lights', {})[n]
        *place, tint, spread = l
        shot['lights'][n] = [*tidy(place[:2], 1), *tidy(place[2:4], 2), tidy(place[4], 0 if place[4] >= 20 else 1), was[5] if tint is None else tidy(tint)]
        if len(was) > 6 or spread != 70:
            shot['lights'][n].append(tidy(spread, 0))
    if 'footlights' in change:
        old = shot.get('footlights', plan.get('footlights', []))
        shot['footlights'] = [[tidy(turn, 1), tidy(far, 2), tidy(size, 2), tidy(watts, 1), old[was][4] if tint is None else tidy(tint)] for was, turn, far, size, watts, tint in change['footlights']]
    for kind in 'lamps', 'fires':
        for n, c in change.get(kind, {}).items():
            was = shot.get(kind, {}).get(n) or plan.get(kind, {})[n]
            shot.setdefault(kind, {})[n] = {**was, **{k: tidy(v) for k, v in c.items() if v is not None}}
    if 'camera' in change:
        shot['camera'] = {k: tidy(v, 1 if k in ('lens', 'stop') else 3) for k, v in change['camera'].items()}
    if change.get('light'):
        shot['exposure'] = tidy(shot.get('exposure', 0) + change['light'], 2)
    for k in 'moved', 'without', 'pieces':
        if k in shot and not shot[k]:
            del shot[k]
    return plan
