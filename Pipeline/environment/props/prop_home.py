"""Whose props the scripts of this folder work on: those of the map or biome named by the environment variable PROPS_HOME, a folder such as Environments/Harbour.

There they read     Project/props_tables.py            the tables of its pieces; examples/props_tables.py beside this file shows every key
                    Concept/Props/NAME.png, NAME-ID.png the picture of a piece and the same picture in flat colours, one for each substance (pictures.py)
                    Concept/Swatches/                   the photographs of its substances (swatches.py)
The tables may hold functions (rules, way). They import what they use, paint, areas, prop_id, INSIDE the function: at the top of the file it would be a circle.

The scripts write   Project/kit/raw/NAME.npz            the piece in metres with its substances, light enough for the processor
                    Props/NAME/Project/                 high.npz, mid.npz, low.npz, packed.npz, regions/, maps/, paint/, lods.npz
                    Props/NAME/Final/, preview.png      what is delivered"""
import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_name = os.environ.get('PROPS_HOME')
if not _name:
    sys.exit('PROPS_HOME is not set. Name the folder of the map or biome whose props are made, for example:\n    PROPS_HOME=Environments/Harbour python Pipeline/environment/props/prop_low.py Chest')
HOME = Path(_name) if Path(_name).is_absolute() else next((d for d in (ROOT / _name, Path.cwd() / _name) if d.is_dir()), ROOT / _name)
HOME = HOME.resolve()
os.environ['PROPS_HOME'] = HOME.as_posix()                                       # the scripts called from here start in another folder
_file = HOME / 'Project/props_tables.py'
if not _file.is_file():
    sys.exit(f'PROPS_HOME is {HOME}, and there is no {_file}.\nCopy Pipeline/environment/props/examples/props_tables.py there and put your own pieces into it.')
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
UZPAINTER = ROOT / 'Tools/uzpainter/zig-out/bin/UzPainter.exe'
UZCATALOG = ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe'
UZTOOLBOX = ROOT / 'Toolbox/out/Release/UzAsset3D.exe'
MESH_PYTHON = ROOT / 'Tools/mesh-venv/Scripts/python.exe'
NUMERIC = ROOT / 'Tools/uv-relax-lib'                                           # numba, libigl, numpy and scipy for the system Python; goes into PYTHONPATH. cv2 is in the system Python, scikit-image in Tools/mesh-venv


def _load():
    """The tables, under the name `props_tables`, so that a script and the file itself mean the same module."""
    if 'props_tables' in sys.modules:
        return sys.modules['props_tables']
    q = importlib.util.spec_from_file_location('props_tables', _file)
    m = importlib.util.module_from_spec(q)
    sys.modules['props_tables'] = m
    q.loader.exec_module(m)
    return m


TABLES = _load()


def table(name, mine):
    """The table `name` of the biome. A dict of the biome is laid over `mine`, key by key; what the biome does not have is `mine`."""
    theirs = getattr(TABLES, name, None)
    if theirs is None:
        return mine
    return {**mine, **theirs} if isinstance(mine, dict) else theirs


def swatches(file):
    """Path of one file of a photographed substance."""
    f = HOME / 'Concept/Swatches' / file
    if not f.is_file():
        raise FileNotFoundError(f'{f} is missing: make it with swatches.py, or name another photograph for this substance (option `swatch` of the piece)')
    return f
