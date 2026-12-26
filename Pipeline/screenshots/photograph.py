"""Photographs of a finished creature in a set of its own, from one file: <creature>/Screenshots/scene.json.

    blender -b --factory-startup --python-exit-code 1 -P Pipeline/screenshots/photograph.py -- "<Family>/<Name>" [picture ...]
            [--draft | --set] [--out DIR] [--view views.json NAME]

Without --draft and --out the pictures are made in 4K into the Screenshots folder; --set writes the live 3D set of UzCatalog. What
the file says, field by field: Docs/Screenshots-Guide.md, "The file of a creature". Metres and degrees; stage.py builds what it names.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage import DARK, MAPS, ROOT, Stage, set_file, shots_wanted   # noqa: E402

FORMAT = 'uz.photo-set/1'
COLOURS = {'white': (.96, .93, .90), 'cold': (.58, .70, .88), 'sky': (.7, .8, 1.), 'warm': (1., .36, .10), 'fire': (1., .42, .13), 'lava': (1., .26, .06), 'amber': (1., .60, .30)}


def read_plan(file):
    plan = json.loads(Path(file).read_text(encoding='utf8'))
    if plan.get('format') != FORMAT:
        raise SystemExit(f'{file} needs format {FORMAT}')
    return plan


def colour(c):
    return COLOURS[c] if isinstance(c, str) else tuple(c)


def cast_of(plan):
    """The models of the set by their names in the pictures (`who`): '' is the one the set belongs to, the others are in `cast`."""
    return {'': {'model': plan['model'], **plan['creature']}, **plan.get('cast', {})}


def worn(c):
    """How Stage.creature takes one of them: its clip file, and the rest by name. All paths lie in the folder of its model."""
    base = f'Creatures/{c["model"]}'
    maps = f'{base}/{c["maps"]}'
    if 'own_maps' in c:                                   # a colour of its own: the pictures that differ
        if gone := [v for v in c['own_maps'].values() if not (ROOT / base / v).is_file()]:
            raise SystemExit(f'{base} has no {", ".join(gone)}: name in own_maps only what this colour has of its own')
        maps = {**{k: maps.format(k) for k in MAPS}, **{k: f'{base}/{v}' for k, v in c['own_maps'].items()}}
    more = {k: c[k] for k in ('wet', 'flesh', 'glow', 'inside', 'skin_from') if k in c}
    if 'fur' in c:
        tint = json.loads((ROOT / base / 'Docs/hair.json').read_text(encoding='utf8')).get('tint', {})
        more['fur'] = {'strands': f'{base}/{c["fur"]}', 'tint': c.get('fur_tint', tint)}
    return f'{base}/{c["clips"]}', {'maps': maps, 'tools': {k: f'{base}/{v}' for k, v in c.get('tools', {}).items()}, **more}


def heading(camera, at, turn):
    """The direction `turn` degrees off the way to the camera, as a vector and as the yaw of a model."""
    a = math.atan2(camera[1] - at[1], camera[0] - at[0]) + math.radians(turn)
    return (math.cos(a), math.sin(a), 0), math.degrees(a) + 90


class Set:
    def __init__(self, plan, shot, how):
        self.plan, self.shot, self.how = plan, shot, how
        self.st = Stage(plan['environment'])
        self.named = {}
        self.standing = [c for c in shot['creatures'] if 'on' not in c]
        self.clear = [tuple(c) for c in shot.get('clear', [])] + [(*p['at'], .6 * p.get('scale', 1)) for p in shot.get('pieces', {}).values()]

    def of(self, key, default):
        """What the picture says, else what the set says."""
        return self.shot.get(key, self.plan.get(key, default))

    # ---- what stands in the set

    def ground(self, bodies):
        st, g = self.st, {**self.plan['ground'], **self.shot.get('ground', {})}
        if g['kind'] == 'floor':
            st.floor(g.get('half', 11.))
            for k, (x, y, r, *drops) in enumerate(self.of('blood', [])):
                st.blood(x, y, r, seed=k, drops=int(drops[0]) if drops else 60)
            return
        if g['kind'] == 'earth':
            st.earth(count={'draft': 1100, 'set': 700, 'full': 2600}[self.how], steps=[s for o in bodies for s in st.touching(o, radius=g.get('foot', .055))],
                     standing=[(*c['at'], 1.35 * c.get('scale', 1)) for c in self.standing],
                     **{k: g[k] for k in ('half', 'texture', 'tile', 'uneven', 'marks', 'hills') if k in g})
            for k, s in enumerate(self.of('straw', [])):
                st.straw(s['count'], s['at'], s['radius'], seed=12 + k, **{k: s[k] for k in ('long', 'thick', 'heap') if k in s})
            x, y, z = self.shot['camera']['at']
            for k, s in enumerate(self.of('grass', [])):
                st.grass(s['count'], s['at'], s['radius'], seed=31 + k, lens=(x, y) if z < 1.3 else None, share=1. if self.how == 'full' else .3, **{k: s[k] for k in ('high', 'wide', 'clump', 'eared', 'trod', 'keep') if k in s})
            return
        flat = g.get('stand', .50)
        st.ground(stream=[tuple(p) for p in g['stream']], open_cracks=g.get('cracks', .35), count={'draft': 800, 'set': 800, 'full': 2200}[self.how],
                  standing=[] if 'lift' in self.shot else [(*c['at'], flat * c.get('scale', 1)) for c in self.standing], steps=[s for o in bodies for s in st.touching(o)])
        st.lava()

    def piece(self, name, p):
        st, what = self.st, p['what']
        mesh = st.stone(what) if what.startswith('SM_') else st.prop(what, p.get('tone', self.plan.get('tone', .42)), p.get('heat', 1.))
        x, y = p['at']
        turn, scale, tilt = p.get('turn', 0), p.get('scale', 1), tuple(p.get('tilt', (0, 0)))
        if 'hang' in p:
            o = st.hang(mesh, x, y, p['hang'], turn, scale, tilt=tilt, turned=p.get('head_down', False), top=p.get('top', 8.5))
        else:
            o = st.place(mesh, x, y, turn, scale, z=p.get('z'), sink=p.get('sink', 0), tilt=tilt)
        if 'candles' in p:
            st.candles(o, p['candles'])
        if 'flames' in p:
            st.flames(o, p['flames'], turn, scale)
        self.named[name] = o

    def furnish(self):
        st, plan, shot = self.st, self.plan, self.shot
        st.group('House')
        for h in self.of('houses', []):
            st.house(h['what'], *h.get('at', (0, 0)), h.get('turn', 0), h.get('z', 0), set(h.get('without', [])), h.get('tone', 1.))
        without, free = set(shot.get('without', [])), lambda x, y: all(math.hypot(x - a, y - b) > r + .5 for a, b, r in self.clear)
        for group, pieces in plan.get('pieces', {}).items():
            st.group(group)
            for name, p in pieces.items():
                if name not in without and group not in without and (not p.get('may_go') or free(*p['at'])):
                    self.piece(name, {**p, **shot.get('moved', {}).get(name, {})})
        st.group('Walls')
        for k, w in enumerate(plan.get('walls', [])):
            st.wall(w['from'], w['to'], w['height'], seed=29 + k, low=w.get('low', 0))
        st.group('Iron')
        for x, y, z, turn, *size in self.of('hooks', []):
            st.hook(x, y, z, turn, *size)
        for x, y, z, *turn in self.of('lanterns', []):
            st.lantern(x, y, z, *turn)
        for x, y, r in self.of('coals', []):
            st.coals(x, y, r, z=st.ground_at(x, y))
        st.group('Pieces')
        for name, p in shot.get('pieces', {}).items():
            self.piece(name, p)

    def rubble(self):
        st = self.st
        st.group('Rubble')
        wide = [(*c['at'], .55 * c.get('scale', 1) * self.plan.get('size', 1)) for c in self.standing] + [(x, y, r * .8) for x, y, r in self.clear]
        tight = [(*c['at'], .36 * c.get('scale', 1) * self.plan.get('size', 1)) for c in self.standing]
        for s in self.plan.get('rubble', []):
            lo, hi = s['ring']

            def ring(r, lo=lo, hi=hi):
                a, d = r.uniform(0, 6.283), r.uniform(lo, hi)
                return math.cos(a) * d, math.sin(a) * d
            st.scatter(s['what'], s['count'], ring, tuple(s['scale']), tight if s.get('near') else wide, seed=s.get('seed', 3))

    # ---- the creatures

    def creatures(self):
        """Those on the ground, before it is made: the crust takes the print of their feet."""
        st, cast = self.st, cast_of(self.plan)
        st.group('Creatures')
        for who in dict.fromkeys(x.get('who', '') for x in self.shot['creatures']):
            clips, more = worn(cast[who])
            st.creature(clips, who=who, **more)
        eye = self.shot['camera']['at']
        return [st.stand(x['clip'], x['frame'], *x['at'], heading(eye, x['at'], x['turn'])[1], x.get('scale', 1), glow=x.get('glow', 1), who=x.get('who', '')) for x in self.standing]

    def settle(self, bodies):
        """Down to the ground they stand on, or up in the air."""
        st = self.st
        for o in bodies:
            heights = sorted(st.ground_at(x, y) for x, y, _ in st.touching(o))
            floor = self.plan['ground']['kind'] == 'floor'
            if heights:       # on slabs the upper ones carry, on crust the claws press in
                o.location.z += heights[len(heights) * 3 // 4] if floor else sum(heights) / len(heights)
            o.location.z += self.shot.get('lift', 0)
            o.rotation_euler.x = math.radians(self.shot.get('pitch', 0))

    def climb(self):
        self.st.group('Creatures')
        for c in self.shot['creatures']:
            if 'on' in c:
                facing = tuple(c['facing']) if 'facing' in c else heading(self.shot['camera']['at'], c['near'], c['turn'])[0]
                self.st.perch([self.named[c['on']]], c['clip'], c['frame'], tuple(c['near']), facing, up=tuple(c.get('up', (0, 0, 1))), scale=c.get('scale', 1), glow=c.get('glow', 1), who=c.get('who', ''), **c.get('search', {}))

    # ---- air and light

    def shine(self):
        st, plan, camera = self.st, self.plan, self.shot['camera']
        st.group('Air')
        st.air(self.of('air', .012), size=tuple(plan.get('air_size', (24, 24, 9))))
        big, near = plan.get('size', 1), (tuple(camera['at']), tuple(camera['focus']), .42 * plan.get('size', 1))
        for k, s in enumerate(self.of('sparks', [])):
            path = [tuple(p) for p in s['from']] if s['from'] != 'stream' else [(x, y, 0) for x, y, _ in {**plan['ground'], **self.shot.get('ground', {})}['stream']]

            def source(r, path=path):
                if len(path) == 1:
                    return path[0]
                i, t = r.integers(len(path) - 1), r.random()
                return tuple(a + (b - a) * t for a, b in zip(path[i], path[i + 1]))
            st.sparks(s['count'], source, size=tuple(s.get('size', (.0010, .0030))), rise=s.get('rise', 1.6), spread=s.get('spread', .5), seed=5 + k, free=near)
        st.flakes(self.of('flakes', 900), tuple(map(tuple, plan.get('flakes_in', ((-3, -2.6, 0), (3, 3, 2.4))))), size=(.0015 * big ** .5, .004 * big ** .5))
        st.world(strength=plan.get('world', .006))
        st.group('Lamps')
        for name, l in {**plan.get('lamps', {}), **self.shot.get('lamps', {})}.items():
            if l:
                st.lamp(name, l['at'], l['to'], l['size'], l['power'], colour(l['colour']), l.get('spread', 180))
        for name, f in {**plan.get('fires', {}), **self.shot.get('fires', {})}.items():
            if f:
                st.glow(name, f['at'], f['power'], colour(f.get('colour', 'fire')), f.get('size', .15))
        st.footlights(camera['target'], camera['at'], [(*r[:4], colour(r[4])) for r in self.of('footlights', [])])
        lights = {k: v for k, v in {**plan.get('lights', {}), **self.shot['lights']}.items() if v}
        st.light(camera['target'], camera['at'], {k: (*v[:5], colour(v[5]), *v[6:]) for k, v in lights.items()}, reach=plan.get('reach', 1.7), haze=plan.get('haze', 1.))

    def build(self):
        bodies = self.creatures()
        first = list(self.st.scene.objects) if self.plan['ground']['kind'] == 'floor' else []
        for o in first:                                   # the floor is measured from above, so nothing may stand on it yet
            o.hide_viewport = True
        self.st.group('Ground')
        self.ground(bodies)
        for o in first:
            o.hide_viewport = False
        self.settle(bodies)
        self.furnish()
        self.climb()
        self.rubble()
        self.shine()
        return self.st


def take(plan, shot, out, how, view=None):
    st = Set(plan, shot, how).build()
    name, camera, exposure = shot['name'], {k: tuple(v) if isinstance(v, list) else v for k, v in shot['camera'].items()}, shot.get('exposure', 0.)
    if how == 'set':
        from realtime import export
        return export(st, set_file(plan['model'], name), name, shot['title'], camera, DARK, exposure, room=plan.get('room', 7.5))
    if view:                                              # the lamps stay where they were: only the camera is the owner's
        camera, exposure, name = view['camera'], exposure + view['light'], view['name']
    st.camera(**camera)
    size = dict(width=1280, height=720, samples=48, noise=.08) if how == 'draft' else dict(width=3840, height=2160, samples=512, noise=.015)
    st.render(out / f'{name}.png', exposure=exposure, **size)


def main(argv):
    folder = ROOT / 'Creatures' / argv[0] / 'Screenshots'
    plan = read_plan(folder / 'scene.json')
    shots = {s['name']: s for s in plan['shots']}
    names, how, out, view = shots_wanted(shots, argv[1:])
    for n in names:
        take(plan, shots[n], out or folder, how, view)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:])
