"""One operation of UzToolbox on scene documents, from Python:
with working(out) as work: scene, report = call('geometry.thickness', work, 'measured.uzsource', input=triangles('Mesh', co, tri))"""
import contextlib
import functools
import json
import shutil
from pathlib import Path

import fbx
import numpy as np
import uzsource


# What the text of an operation must say, where an older build knows the operation but does less: that one also drops `part_names` or poses bones wrong that are not in the order of the tree.
SAYS = {'export.blend': 'called Armature on request', 'geometry.picture': 'its light is studio'}


@functools.lru_cache(None)
def program(operation):
    """The first UzAsset3D.exe of `fbx.places` that knows the operation as it is used here."""
    for path in fbx.places():
        known = json.loads(fbx.run([path, 'operations'], f'operations of {path}')) if path.is_file() else []
        if any(o['name'] == operation and SAYS.get(operation, '') in o['description'] for o in known):
            return path
    raise FileNotFoundError(f'no UzAsset3D.exe that knows {operation} in {", ".join(map(str, fbx.places()))}. Build it, from the root of the repository: {fbx.BUILD}')


@contextlib.contextmanager
def working(out):
    """The folder `<out>.work` beside the file that is being made, gone afterwards. One that is there already is somebody else's: refused."""
    folder = Path(str(Path(out).resolve()) + '.work')
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def place(work, name, document):
    """The file of one source: a path as it is, a document of the toolbox (a scene, poses) as .uzsource, any other dictionary (cameras, a region) as JSON."""
    if isinstance(document, (str, Path)):
        return Path(document)
    if str(document.get('schema', '')).startswith('uzasset.'):
        uzsource.write(work / f'{name}.uzsource', document)
        return work / f'{name}.uzsource'
    (work / f'{name}.json').write_text(json.dumps(document), encoding='utf-8')
    return work / f'{name}.json'


def call(operation, work, result, *flags, fine=(0,), **sources):
    """Runs it on `sources` (see `place`). `fine`: the exit codes that are no error; 2 is a check that failed. The path of the file `result` that it wrote, or the document in it when it is one, and its report."""
    named, only = [], list(sources) == ['input']
    for name, document in sources.items():
        path = place(work, name, document)
        named += [path] if only else ['--source', f'{name}={path}']
    out = work / operation
    fbx.run([program(operation), 'op', operation, *named, '--output-dir', out, *flags], operation, fine)
    report = json.loads((out / 'report.json').read_text(encoding='utf-8'))
    return uzsource.read(out / result) if result.endswith('.uzsource') else out / result, report


def judge(operation, work, document, *flags):
    """The report of an operation that only looks at `document` and writes no file. A check that failed (exit code 2) is a result, not an error: read `diagnostics_pass`."""
    source, out = work / f'{operation}.uzsource', work / f'{operation}.json'
    uzsource.write(source, document)
    fbx.run([program(operation), 'op', operation, source, '--output', out, *flags], operation, fine=(0, 2))
    return json.loads(out.read_text(encoding='utf-8'))


def triangles(name, positions, corners, **more):
    """A document with one mesh of triangles; `more` are further keys of the mesh."""
    mesh = {'name': name, 'positions': np.asarray(positions, np.float64), 'corners': np.asarray(corners, np.uint32), **more}
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': name, 'materials': [], 'bones': [], 'meshes': [mesh], 'clips': []}
