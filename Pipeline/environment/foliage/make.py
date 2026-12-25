"""The plants of a biome, from their recipes to their files:     python make.py RECIPES.py [Name ...] [--no-fbx]
RECIPES.py: GROWN = {name: {'sheet': 'Meadow', 'grow': (function, {settings}), 'levels': (1, .5, .2)}}; the function gets the cells of the sheets and `much`, the share of its blades or twigs on that level.
Writes beside the sheets, in Plants/Final/:
    SM_<Name>.glb            the first level, to be looked at, with its pictures at half size in summer, Autumn/SM_<Name>.glb the same plant in autumn
    SM_<Name>.fbx            all levels under one root (<Name>_LOD0 ...), for Unreal, Unity and Blender; the pictures lie once in Textures/
and Plants/Project/<Name>.npz, the levels as they were grown, from which the other steps start."""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

import mesh as M
from sheet import recipes

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
QUIET = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
FIELDS = ('v', 'n', 'uv', 'grey', 'sway', 'leaf', 'f', 'm')


def looks(book, plant, season):
    """The materials of a plant in the order its faces count them: its sheet, and its own trunk."""
    T, tag = Path(book.OUT), '' if season == book.SEASONS[0] else f'_{season.capitalize()}'
    name = f'T_{book.NAME}_{plant["sheet"]}'
    colour = T / f'{name}{tag}_BaseColor.png'
    first = {'name': f'M_{book.NAME}_{plant["sheet"]}{tag}', 'BaseColor': colour if colour.is_file() else T / f'{name}_BaseColor.png', 'Normal': T / f'{name}_Normal.png', 'ORM': T / f'{name}_ORM.png', 'cut': True, 'size': 2048}
    return [first, *([{**plant['trunk'], 'size': 2048}] if 'trunk' in plant else [])]


def one(job):
    path, name = job
    t, book = time.time(), recipes(path)
    plant, final = book.GROWN[name], Path(book.OUT).parent
    cells = json.loads((Path(book.OUT) / 'cells.json').read_text(encoding='utf8'))
    grow, settings = plant['grow']
    levels = [M.whole(grow(cells, much=k, **settings)) for k in plant['levels']]
    store = final.parent / f'Project/{name}.npz'
    store.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(store, levels=len(levels), slots=np.array([m['name'] for m in looks(book, plant, book.SEASONS[0])]), **{f'{k}{i}': p[k].astype(np.int32 if k in 'fm' else np.float32) for i, p in enumerate(levels) for k in FIELDS})
    for season in plant.get('seasons', book.SEASONS):
        M.glb(final / ('' if season == book.SEASONS[0] else season.capitalize()) / f'SM_{name}.glb', {f'SM_{name}': levels[0]}, looks(book, plant, season))
    return name, [len(p['f']) for p in levels], np.ptp(levels[0]['v'], 0).round(2).tolist(), round(time.time() - t, 1)


def main():
    path = sys.argv[1]
    book = recipes(path)
    names = [a for a in sys.argv[2:] if not a.startswith('--')] or list(book.GROWN)
    shared = {(str(m[k]), m.get('size'), k == 'BaseColor' and m.get('cut', False)) for n in names for season in book.SEASONS for m in looks(book, book.GROWN[n], season) for k in ('BaseColor', 'Normal', 'ORM')}
    with ThreadPoolExecutor(8) as pool:                                      # every picture once, before the plants ask for it
        list(pool.map(lambda a: M.picture(*a), shared))
    with ProcessPoolExecutor(min(8, len(names))) as pool:
        for name, count, size, took in pool.map(one, [(path, n) for n in names]):
            print(f'{name:18} triangles {count}  metres {size}  {took} s', flush=True)
    if '--no-fbx' not in sys.argv:
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(HERE / 'fbx_blender.py'), '--', str(Path(book.OUT).parents[1] / 'Project'), str(Path(book.OUT).parent), *names],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=QUIET)
        if r.returncode:
            raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
        print([line for line in r.stdout.splitlines() if line.startswith('FBX')][-1])


if __name__ == '__main__':
    main()
