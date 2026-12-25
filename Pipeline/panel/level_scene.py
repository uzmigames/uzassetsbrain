"""A whole level in one 3D scene for UzCatalog: its rooms, each with the stones and props that stand in it.

  Tools/mesh-venv/Scripts/python.exe Pipeline/panel/level_scene.py --out SCENE.glb --level PLAN.json --kit DIR [--kit DIR] [--low DIR] [--props DIR] [--sketched] [--textures DIR]

Without it the maps show only their props, and not the stones and terrain that build the level.

PLAN.json is what the level is built from in the engine (Project/dungeon.json of the Dungeon): `blocks` with their
`placements` (mesh, loc, rot as w x y z, scale), `instances` (name, block, at) and, beside the rooms, `rock` and `lava`; `ground`: how high the
ground lies that the pieces are partly sunk into (without it the viewer puts its ground under the lowest point).
Every mesh is in the file once, light and with its square of one sheet (props_scene.py), and the rooms repeat it with
EXT_mesh_gpu_instancing. The numbers are those of the meshes the game gets (game_mesh.py: --low, --props), and a finished prop is
shown with its own maps on its last level of detail. Left out: what is only there in motion (flames) and the loose gravel, too fine for a light copy.
"""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

import game_mesh
import map_steps
import props_scene

LEFT_OUT = re.compile(r'SM_(Flame|Gravel)')
BESIDE = (('rock', 'Rock walls'), ('lava', 'Lava river'))
# triangles of the light copy of a mesh that stands in more than so many places: what is everywhere is small on the screen
STONE, PROP = ((2000, 44), (500, 64), (100, 160), (20, 500), (0, 1500)), ((50, 500), (20, 900), (0, 2000))
PEBBLE = (.3, 20)   # metres, triangles


def rooms(plan):
    """[(name, id, where it is, its placements)]: a block that stands in several places is numbered."""
    titles = [re.sub(r'_R\d$', '', i['block']).replace('_', ' ') for i in plan['instances']]
    often, seen, out = Counter(titles), Counter(), []
    for title, i in zip(titles, plan['instances']):
        seen[title] += 1
        out.append((f'{title} {seen[title]}' if often[title] > 1 else title, i['name'], i['at'], plan['blocks'][i['block']]['placements']))
    return out + [(name, key, [0, 0, 0], plan[key]) for key, name in BESIDE if plan.get(key)]


def nodes(placed, index, accessor):
    """The nodes of the rooms, each above one node for every mesh in it. glTF axes: X, Z up as Y, -Y as Z. A copy with a negative first scale stands mirrored: index[name, True]."""
    out = []
    for name, _id, spot, placements in placed:
        room = {'name': name, 'translation': [float(spot[0]), float(spot[2]), float(-spot[1])], 'children': []}
        out.append(room)
        by_mesh = defaultdict(list)
        for p in placements:
            if (p['mesh'], p['scale'][0] < 0) in index:
                by_mesh[p['mesh'], p['scale'][0] < 0].append(p)
        for mesh, many in sorted(by_mesh.items()):
            loc, rot, scale = (np.array([p[k] for p in many], np.float32) for k in ('loc', 'rot', 'scale'))
            places = {'TRANSLATION': accessor((loc[:, [0, 2, 1]] * (1, 1, -1)).astype(np.float32), 'VEC3', 5126, None),
                      'ROTATION': accessor((rot[:, [1, 3, 2, 0]] * (1, 1, -1, 1)).astype(np.float32), 'VEC4', 5126, None),
                      'SCALE': accessor((scale[:, [0, 2, 1]] * np.where(scale[:, :1] < 0, (-1, 1, 1), 1)).astype(np.float32), 'VEC3', 5126, None)}
            room['children'].append(len(out))
            out.append({'mesh': index[mesh], 'extensions': {'EXT_mesh_gpu_instancing': {'attributes': places}}})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--level', required=True, type=Path)
    parser.add_argument('--kit', required=True, type=Path, action='append')
    parser.add_argument('--low', type=Path, action='append', default=[])
    parser.add_argument('--props', type=Path)
    parser.add_argument('--sketched', action='store_true', help='the kit holds sketches: each gives way to the newest state of its piece')
    parser.add_argument('--textures', default='')
    args = parser.parse_args()
    plan = json.loads(args.level.read_text(encoding='utf8'))
    placed = rooms(plan)
    count = Counter(p['mesh'] for *_room, placements in placed for p in placements)
    files = {}
    for mesh in sorted(count):
        files[mesh] = next((f for kit in args.kit if (f := kit / f'{mesh}.npz').is_file()), None)
        if not files[mesh]:
            raise SystemExit(f'{mesh} is in the level and in no kit folder')
    sizes, wide = {}, {}
    for mesh, file in files.items():
        v = np.load(file)['v']
        wide[mesh] = float(np.ptp(v, 0).max())
        z = np.load(game_mesh.prop(mesh, args.props)[1] or game_mesh.low(mesh, args.low) or file)
        v, f = (z['co'], z['tri']) if 'tri' in z.files else (z['v'], z['f'])
        sizes[mesh] = len(f), len(np.unique(v, axis=0))
    shown = [m for m in files if not LEFT_OUT.match(m)]

    def triangles(mesh):
        if wide[mesh] < PEBBLE[0]:
            return PEBBLE[1]
        return next(t for often, t in (PROP if mesh.startswith('SM_Prop_') else STONE) if count[mesh] > often)

    def source(mesh):
        if args.sketched and args.props and mesh.startswith('SM_Prop_'):
            return map_steps.newest(mesh.removeprefix('SM_Prop_'), args.props, light=True) or str(files[mesh])
        done, bare = game_mesh.prop(mesh, args.props)
        levels = bare and bare.with_name('lods.npz')
        return f'{done}|{levels}' if done and levels.is_file() else str(files[mesh])
    wanted = {source(m): triangles(m) for m in shown}
    pieces, side = props_scene.bake_all(list(wanted), wanted.get, args.textures)
    index = {(m, False): i for i, m in enumerate(shown)}
    turned = sorted({p['mesh'] for *_room, placements in placed for p in placements if p['scale'][0] < 0} & set(shown))
    mirrored = [index[m, False] for m in turned]
    index.update({(m, True): len(shown) + i for i, m in enumerate(turned)})
    props_scene.write(args.out, pieces, side, lambda accessor: nodes(placed, index, accessor), mirrored, plan.get('ground'), args.textures)
    scene = [{'name': name, 'id': key, 'triangles': sum(sizes[p['mesh']][0] for p in placements), 'vertices': sum(sizes[p['mesh']][1] for p in placements)}
             for name, key, _spot, placements in placed]
    args.out.with_suffix('.json').write_text(json.dumps({
        'objects': len(scene), 'triangles': sum(r['triangles'] for r in scene), 'vertices': sum(r['vertices'] for r in scene), 'materials': 1,
        'preview_decimated': True, 'pieces': len(files), 'placed': sum(count.values()), 'scene': scene}), encoding='utf8')


if __name__ == '__main__':
    main()
