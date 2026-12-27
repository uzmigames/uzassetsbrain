"""FBX out of a scene, written by UzToolbox (`export.fbx`); no code of an exporter of Blender.

    scene = fbx.load('low.blend', work)     a .uzsource as it is; a .blend is read by UzToolbox (blend.py)
    fbx.pick(scene, 'High')                 only this object stays
    fbx.write(scene, 'out/High.fbx', '--metres')
    fbx.high('high.blend', 'High', 'out/High.fbx')      the three together, for a high

`load` refuses an object whose modifiers would be lost: the document takes the mesh as it is stored. The flags are those of
`export.fbx` (Toolbox/docs/export-and-delivery.md): centimetres unless `--metres`, `--tangents`, `--keep-root`, `--levels`.
Every file is read back and compared with the scene by the program before it exists.
"""
import functools
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import blend
import uzsource

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
QUIET = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)


BUILD = ('cmake -S Toolbox -B Toolbox/out/fbx -G "Visual Studio 17 2022" -A x64 && '
         'cmake --build Toolbox/out/fbx --config Release --target UzAsset3D')


def places():
    """Where the program may lie: UZASSET3D alone if it is set; else a kept build, the build of BUILD, the general build of the toolbox."""
    named = os.environ.get('UZASSET3D')
    if named:
        return [Path(named)]
    out = ROOT / 'Toolbox/out'
    return [*sorted(out.glob('candidates/fbx-*/UzAsset3D.exe'), reverse=True), out / 'fbx/Release/UzAsset3D.exe', out / 'Release/UzAsset3D.exe']


@functools.lru_cache(None)
def able(path, _changed):
    """Whether this build knows export.fbx with all the flags used here; `--levels` was the last one."""
    r = subprocess.run([str(path), 'operations'], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=QUIET)
    return r.returncode == 0 and '"export.fbx"' in r.stdout and '--levels' in r.stdout


def tool():
    """The first of `places` that can write the files; an old build is passed over."""
    for path in places():
        if path.is_file() and able(path, path.stat().st_mtime_ns):
            return path
    raise FileNotFoundError(f'no UzAsset3D.exe that knows export.fbx --levels in {", ".join(map(str, places()))}. Build it, from the root of the repository: {BUILD}')


def run(argv, what, fine=(0,)):
    r = subprocess.run([str(a) for a in argv], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=QUIET)
    if r.returncode not in fine:
        raise RuntimeError(f'{what}: {(r.stdout + r.stderr)[-1500:]}')
    return r.stdout


def load(path, work, name=None):
    """Beside the scene of a .blend its report stays in `work` as <stem>.json: `placed_objects` {object: its matrix, 4 x 4}, for whoever needs a body that stands in the frame of its skeleton."""
    path = Path(path).resolve()
    if path.suffix == '.uzsource':
        scene = uzsource.read(path)
        for mesh in scene['meshes']:                          # a document of triangles alone leaves the sizes of its faces out
            mesh.setdefault('face_sizes', np.full(len(mesh['corners']) // 3, 3, np.uint32))
        return scene
    scene, report = blend.read(path, work)
    shutil.rmtree(Path(work) / 'import.blend')
    placed = {o['name']: np.array(o['matrix'], float).reshape(4, 4).tolist() for o in report['objects'] if o['type'] == 'MESH'}
    (Path(work) / f'{path.stem}.json').write_text(json.dumps({'placed_objects': placed, 'not_carried': report['not_carried']}, indent=1, ensure_ascii=False), encoding='utf-8')
    if name:
        scene['name'] = name
    return scene


def pick(scene, *nodes):
    """Only these objects, in this order; what would be lost of one of them is an error."""
    by_name = {m.get('node', m['name']): m for m in scene['meshes']}
    missing = [n for n in nodes if n not in by_name]
    if missing:
        raise ValueError(f'no object {missing} in the scene; it has {sorted(by_name)}')
    lost = [w for w in scene.pop('not_carried', ()) if 'modifier' in w and any(w.startswith(f'object {n}:') for n in nodes)]
    if lost:
        raise ValueError(f'apply it first: {lost}')
    scene['meshes'] = [by_name[n] for n in nodes]
    return scene


def still(scene, node):
    """One object as a high goes into a file: without skeleton, weights, clips and smoothing flags; its normals say it all."""
    mesh = pick(scene, node)['meshes'][0]
    mesh.pop('face_smooth', None)
    mesh.pop('skin', None)
    scene.pop('rest', None)
    scene.update(bones=[], clips=[])
    return scene


def sound(mesh):
    """Every point and corner normal is a finite number and no normal is zero: UzPainter refuses the whole mesh for one of them, and names a corner of the triangles, not the place. Here the place is named."""
    at, corners = np.asarray(mesh['positions'], float), np.asarray(mesh['corners'])
    bad = [f'point {i} is not finite' for i in np.flatnonzero(~np.isfinite(at).all(1))]
    if mesh.get('corner_normals') is not None:
        n = np.asarray(mesh['corner_normals'], float).reshape(-1, 3)
        c = np.flatnonzero(~(np.linalg.norm(n, axis=1) > 1e-6))
        face = np.repeat(np.arange(len(mesh['face_sizes'])), mesh['face_sizes'])
        bad += [f'corner {i}, face {face[i]}, point {corners[i]} at {np.round(at[corners[i]], 4).tolist()} m: normal {n[i].tolist()}' for i in c]
    if bad:
        raise ValueError(f'{len(bad)} places of {mesh.get("node", mesh["name"])} cannot be baked:\n  ' + '\n  '.join(bad[:20]) + '\n  a normal of zero comes from faces folded onto each other, or from a tool that stored it')


def high(source, node, out, change=lambda scene: scene):
    """An accepted high as FBX in metres; `change` may put something else on it, such as the colours of its regions."""
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.high-') as work:
        scene = change(still(load(source, work), node))
        sound(scene['meshes'][0])
    write(scene, out, '--metres')
    return scene


def write(scene, out, *flags):
    """OUT.fbx, or with clips a folder of them; the report of the program."""
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    clips = bool(scene.get('clips'))
    scene = {k: v for k, v in scene.items() if k != 'not_carried'} | ({} if clips else {'name': out.stem})
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.fbx-') as folder:
        source, made = Path(folder) / 'scene.uzsource', Path(folder) / 'made'
        uzsource.write(source, scene)
        run([tool(), 'op', 'export.fbx', source, '--output-dir', made, *flags], f'export.fbx {out.name}')
        report = json.loads((made / 'report.json').read_text(encoding='utf-8'))
        if clips:
            out.mkdir(exist_ok=True)
        for name in report['files']:
            shutil.move(str(made / name), str(out / name if clips else out))
    return report
