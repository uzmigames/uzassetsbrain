"""Whose level the scripts of openmap/ work on: the one of the map named by the environment variable LEVEL_HOME, a folder such as Environments/Harbour.

There lie     Project/map/         country.py (the tables of an open map; openmap/examples/ shows one) and everything made from it
              Project/level/       base/ (the blocks of the map), kit/ (the meshes), level.json (what stands where)
              Props/NAME/          the finished props (Pipeline/environment/props/)"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_name = os.environ.get('LEVEL_HOME')
if not _name:
    sys.exit('LEVEL_HOME is not set. Name the folder of the map or biome whose level is built, for example:\n    LEVEL_HOME=Environments/Harbour python Pipeline/environment/level/openmap/blocks_kit.py')
HOME = Path(_name) if Path(_name).is_absolute() else next((d for d in (ROOT / _name, Path.cwd() / _name) if d.is_dir()), ROOT / _name)
HOME = HOME.resolve()
if not HOME.is_dir():
    sys.exit(f'LEVEL_HOME is {HOME}, and there is no such folder.')
os.environ['LEVEL_HOME'] = HOME.as_posix()                                       # what is called from here starts in another folder
LEVEL, MAP, PROPS = HOME / 'Project/level', HOME / 'Project/map', HOME / 'Props'
KIT, BASE = LEVEL / 'kit', LEVEL / 'base'
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
UNREAL = os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe'
for _d in (HERE.parent, HERE / 'openmap', HERE, MAP, LEVEL):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))


def table(name, example):
    """The module `name` of the level (rooms, houses, country ...): Project/level/NAME.py or Project/map/NAME.py."""
    import importlib
    if not any((d / f'{name}.py').is_file() for d in (LEVEL, MAP)):
        sys.exit(f'There is no {name}.py in {LEVEL} or {MAP}.\nCopy Pipeline/environment/level/{example} there and put your own numbers into it.')
    return importlib.import_module(name)
