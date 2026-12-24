"""The plan of a level with every piece fixed to what carries it (../settle.py); names what still hangs in the air. The plan itself stays as it was written.
    Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/settled.py Environments/Harbour [--ground 0]

reads   Project/level/level.json          the plan (Docs/Environment-Guide.md, "The plan as a file")
        Project/level/settle.json         which piece goes which way; without it everything rests, hangs or goes to the wall by what is near it:
                                              {"fixed": ["SM_Floor", "SM_Wall", "SM_Beam"],              beginnings of names: masonry and carpentry
                                               "ways": {"SM_Prop_Lantern": "hook", "SM_Prop_Fence": "root", "SM_Prop_Shingles": "lay"},
                                               "hook": ["SM_Prop_LanternHook", 0.19, 0.045]}             the hook, its length from the plate to the notch, the height of the notch over the middle of the plate
        Project/level/kit/SM_NAME.npz     the pieces (v, f); of a prop SM_Prop_NAME its low, Props/NAME/Project/packed.npz, when there is one
writes  Project/level/level-settled.json  the same plan with the new places: give this one to level_scene.py and to the engine

Each block is settled once, in its own coordinates, with level ground at the height --ground under its floors. On hills call settle.settle() with a ground of your own.
The exit code is 1 while there is a fault."""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2] / 'Pipeline/panel')]
import cut_piece  # noqa: E402
import settle  # noqa: E402


def shapes(home):
    """mesh -> (points, triangles): the form the game shows."""
    seen = {}

    def shape(mesh):
        if mesh not in seen:
            whole, cuts = cut_piece.base(mesh)
            tried = [home / 'Props' / whole.removeprefix('SM_Prop_') / 'Project/packed.npz'] if whole.startswith('SM_Prop_') else []
            tried.append(home / f'Project/level/kit/{whole}.npz')
            file = next((f for f in tried if f.is_file()), None)
            if file is None:
                sys.exit(f'{mesh} is in the plan, but there is no form of it: looked for ' + ' and '.join(map(str, tried)))
            with np.load(file) as z:
                v, f = (z['co'], z['tri']) if 'tri' in z.files else (z['v'], z['f'])
            if cuts:
                v, _, _, f = cut_piece.cut(mesh, v, np.zeros_like(v), np.zeros((len(v), 2)), f)
            seen[mesh] = np.asarray(v, float), np.asarray(f, int)
        return seen[mesh]
    return shape


def settled(home, plan, table, height=0.):
    """(the plan with the new places, [(block, mesh, place, why)], how many pieces moved by more than 2 cm)"""
    fixed, ways, iron = tuple(table.get('fixed', ())), table.get('ways', {}), table.get('hook')
    shape, faults, far, blocks = shapes(home), [], 0, {}

    def way(mesh):
        return 'fixed' if fixed and mesh.startswith(fixed) else ways.get(cut_piece.base(mesh)[0])
    if 'hook' in ways.values() and not iron:
        sys.exit('settle.json sends a piece to a hook, but does not say which piece the hook is: key "hook".')
    for name, block in plan['blocks'].items():
        old = block['placements']
        rows, bad, moved = settle.settle([(p['mesh'], [*p['loc'], *p['rot'], *p['scale']]) for p in old], shape, lambda x, y: np.full(np.shape(x), float(height)), way, iron)
        own = list(old) + [{'group': 'hooks'}] * (len(rows) - len(old))                      # the hooks come after the pieces of the plan
        blocks[name] = {**block, 'placements': [{**p, 'mesh': m, 'loc': r[:3], 'rot': r[3:7], 'scale': r[7:10]} for p, (m, r) in zip(own, rows)]}
        faults += [(name, mesh, place, why if isinstance(why, str) else f'{why} m from the nearest piece that is carried') for _, mesh, place, why in bad]
        far += sum(d > .02 for _, _, d, _ in moved)
    return {**plan, 'blocks': blocks}, faults, far


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('home', type=Path, help='the folder of the map, Environments/NAME')
    parser.add_argument('--ground', type=float, default=0., help='height of the ground in the coordinates of a block')
    args = parser.parse_args()
    level = args.home / 'Project/level'
    if not (level / 'level.json').is_file():
        sys.exit(f'There is no plan {level / "level.json"}.')
    table = json.loads((level / 'settle.json').read_text(encoding='utf8')) if (level / 'settle.json').is_file() else {}
    start = time.time()
    plan, faults, far = settled(args.home, json.loads((level / 'level.json').read_text(encoding='utf8')), table, args.ground)
    (level / 'level-settled.json').write_text(json.dumps(plan), encoding='utf8')
    print(f'{sum(len(b["placements"]) for b in plan["blocks"].values())} pieces in {len(plan["blocks"])} blocks, {far} moved by more than 2 cm, {time.time() - start:.1f} s;',
          f'{len(faults)} faults' if faults else 'nothing hangs in the air')
    for q in faults:
        print('  FAULT', *q)
    return bool(faults)


if __name__ == '__main__':
    sys.exit(main())
