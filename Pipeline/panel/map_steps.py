"""In which step each generated piece of a map is, and its newest mesh (portal.py, props_scene.py, level_scene.py; "Steps of a map" in README.md).

Creatures and maps have the same steps: a pre-high, a sketch in temporary paint, is replaced piece by piece until the final version.

A step is proven by the file that the scripts of the pieces write last in it (Pipeline/generation/local3d/make_props.py; prop_bake.py, prop_paint.py and prop_final.py of the
Dungeon). Nothing here writes a file. Standard library only.
"""
from pathlib import Path

STEPS = {'picture': 'Picture', 'sketch': 'Pre-high', 'high': 'High', 'low_uv': 'Low', 'bake': 'Bake', 'paint': 'Paint', 'final': 'Finished'}
MAPS = ('BaseColor', 'Normal', 'ORM', 'Emissive')


def when(file):
    try:
        return Path(file).stat().st_mtime
    except OSError:
        return 0


def proofs(name, props, sketches=None):
    """{step: the time it was done} of the piece `name`, in the order of STEPS. `props`: the folder Props of its map; `sketches`: the folder of the stand-ins, for a map that has them.
    What is older than the newest generation of the piece belongs to the form before it and does not count."""
    home, own, sculpted = Path(props).parent, Path(props) / name, ('high', 'low_uv', 'bake', 'paint', 'final')
    work = own / 'Project'
    files = {'picture': [home / f'Concept/Props/{name}.png'], 'sketch': [Path(sketches) / f'SM_Prop_{name}.npz'] if sketches else [], 'high': [work / 'high.npz'],
             'low_uv': [work / 'packed.npz'], 'bake': [work / 'maps/bake.json'], 'paint': [work / f'paint/out/{name}_BaseColor.png'],
             'final': [own / f'Final/SM_{name}.glb', own / 'preview.png']}          # the picture is published once somebody has looked at the piece
    born, out = max(when(home / f'Project/local/{name}-{model}.glb') for model in ('direct', 'trellis')), {}
    for step, needed in files.items():
        times = [when(f) for f in needed]
        if times and min(times) > (born if step in sculpted else 0):
            out[step] = max(times)
    return out


def passed(made):
    """What proofs() says of all pieces of a map, where a piece has passed every step before its newest one too, also a step it never had: built by script, or taken from a kit."""
    known, out = [k for k in STEPS if k not in ('picture', 'sketch') or any(k in steps for steps in made.values())], {}
    for name, steps in made.items():
        whole, later = {}, 0
        for k in reversed(known):
            later = steps.get(k, later)
            if later:
                whole[k] = later
        out[name] = dict(reversed(whole.items()))
    return out


def newest(name, props, light=False):
    """What a scene shows of a piece that began as a sketch, in the words of props_scene.py: its high in clay, until the relief of it is on the low; the low with its own
    paint; the delivered GLB. None while there is only the sketch. `light`: for a level, which shows a piece many times and makes light copies: there a high stays a sketch
    until it has its low, because a sculpture thinned to a few thousand triangles is only rags."""
    done, own = proofs(name, props), Path(props) / name
    high, low, lods, paint, glb = own / 'Project/high.npz', own / 'Project/packed.npz', own / 'Project/lods.npz', own / 'Project/paint/out', own / f'Final/SM_{name}.glb'
    if 'final' in done and 'low_uv' not in done:          # built by script or taken from a kit: it has nothing but its Final/
        return f'{glb}|{lods}' if light and lods.is_file() else str(glb)
    if 'low_uv' not in done:
        return str(high) if 'high' in done and not light else None
    levels = when(lods) > done['low_uv']
    if 'paint' in done and when(glb) > done['paint'] and (levels or not light):
        return f'{glb}|{lods}' if light else str(glb)
    if 'paint' in done and (levels or not light):
        return f'{lods if light else low}|{paint}'
    return str(low) if light else f'{high}|{low}' if 'bake' in done else str(high)


def piece(file):
    """The name of the piece a file of a scene belongs to: BarnDoor of SM_Prop_BarnDoor.npz and of Props/BarnDoor/Final/SM_BarnDoor.glb. None: it is no generated piece."""
    stem, parts = Path(file).stem, Path(file).parts
    return stem.removeprefix('SM_Prop_') if stem.startswith('SM_Prop_') else parts[-3] if parts[-2] == 'Final' and stem == f'SM_{parts[-3]}' else None


def files(shown):
    """The files of a name given by newest() or game_mesh.shown()."""
    out = []
    for part in map(Path, shown.split('|')):
        out += [f for kind in MAPS for f in sorted(part.glob(f'*_{kind}.png'))] if part.is_dir() else [part]
    return list(dict.fromkeys(out))
