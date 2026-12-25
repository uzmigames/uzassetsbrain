"""What the game gets of a piece of a kit, for the scenes of UzCatalog (portal.py, props_scene.py, level_scene.py).

A scene made of the sculptures, `Project/kit/*.npz`, shows polygon counts the game never sees; it is made of the low versions as
soon as they exist. Environments/<Name>/catalog.json names the places of these: `low`, folders with <piece>_LOD0.npz, and `props`, the
folder with <Name>/Final/SM_<Name>.glb (finished) and <Name>/Project/packed.npz (low with its UV, not painted yet).
"""
from pathlib import Path

import map_steps


def prop(name, props):
    """(the finished GLB, the low with its UV) of the prop SM_Prop_<Name>, each None while it does not exist."""
    if not props or not name.startswith('SM_Prop_'):
        return None, None
    home, short = Path(props) / name.removeprefix('SM_Prop_'), name.removeprefix('SM_Prop_')
    return tuple(f if f.is_file() else None for f in (home / f'Final/SM_{short}.glb', home / 'Project/packed.npz'))


def low(name, folders):
    """LOD0 of the piece of this name, or None."""
    return next((f for d in folders for f in [Path(d) / f'{name}_LOD0.npz'] if f.is_file()), None)


def shown(sculpture, folders=(), props=None, sketched=False):
    """What a scene shows for a piece of the kit: the finished prop, else its low dressed with the paint of the sculpture
    ("SCULPTURE|LOW"), else LOD0 of a stone, else the sculpture itself. `sketched`: the kit holds sketches, each replaced by the newest
    state of its piece (map_steps.py)."""
    if sketched and props and Path(sculpture).stem.startswith('SM_Prop_'):
        return map_steps.newest(Path(sculpture).stem.removeprefix('SM_Prop_'), props) or str(sculpture)
    done, bare = prop(Path(sculpture).stem, props)
    return str(done or (f'{sculpture}|{bare}' if bare else low(Path(sculpture).stem, folders) or sculpture))
