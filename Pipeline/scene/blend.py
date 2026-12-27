"""A .blend as a scene document, read by UzToolbox (`import.blend`, Toolbox/docs/blend-import.md); no Blender.

    scene, report = blend.read('low.blend', work)      work: an empty or a new folder of the caller; `document` leaves nothing in it
    blend.document('low.blend', 'cache/x.uzsource')    what the catalogue shows of it, in a file

The operation refuses what a document cannot hold rightly, and names in `report['not_carried']` what stayed behind; a modifier is
not applied, so whoever needs the shape with it has to look there (`modifiers`).
"""
import shutil
import tempfile
from pathlib import Path

import numpy as np
import uzsource

ROOT = Path(__file__).resolve().parents[2]
PICTURES = ('base_color_map', 'emissive_map', 'normal_map', 'orm_map')


def read(path, work, *flags):
    import toolbox                                             # it imports fbx, which reads through this file
    path, work = Path(path).resolve(), Path(work)
    work.mkdir(parents=True, exist_ok=True)
    folder, report = toolbox.call('import.blend', work, '', *flags, input=path)
    scene = uzsource.read(folder / f'{report["summary"]["name"]}.uzsource')
    scene['not_carried'] = report['not_carried']
    return scene, report


def modifiers(scene, nodes=None):
    """The modifiers of these objects (all, without `nodes`) that the document does not have in it."""
    nodes = [m.get('node', m['name']) for m in scene['meshes']] if nodes is None else nodes
    return [w for w in scene.get('not_carried', ()) if 'modifier' in w and any(w.startswith(f'object {n}:') for n in nodes)]


def still(scene):
    """Without skeleton, weights and clips."""
    for mesh in scene['meshes']:
        mesh.pop('skin', None)
    scene.pop('rest', None)
    scene.update(bones=[], clips=[])
    return scene


def document(path, out):
    """What the catalogue shows of a .blend: the meshes that are seen and rendered (all of them when none is), on their skeleton when there is a clip for it, else as they stand. The document does not lie beside the .blend,
    so its pictures get their whole path; those that are packed in the .blend are laid in a folder beside the document."""
    path, out = Path(path).resolve(), Path(out).resolve()
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.blend-') as work:
        scene, report = read(path, work, '--shown', '--pictures')
        if lost := modifiers(scene):
            raise ValueError(f'{path.name}: apply it first: {lost}')
        if not scene['clips']:
            still(scene)
        elif loose := [m['node'] for m in scene['meshes'] if 'skin' not in m]:
            raise ValueError(f'{path.name}: hangs on no skeleton: {loose}')
        inside = {}
        for picture in report['pictures']:
            if picture.get('written'):
                folder = out.with_suffix('')
                folder.mkdir(exist_ok=True)
                target = folder / Path(picture['written']).name
                shutil.move(str(Path(work) / 'import.blend' / picture['written']), str(target))
                inside[picture['in_document']] = target.as_posix()
        for material in scene['materials']:
            for key in PICTURES:
                if name := material.get(key):
                    material[key] = inside.get(name) or (path.parent / name).resolve().as_posix()
        scene.pop('not_carried')
        for mesh in scene['meshes']:
            mesh.setdefault('face_sizes', np.full(len(mesh['corners']) // 3, 3, np.uint32))
        uzsource.write(out, scene)
    return scene
