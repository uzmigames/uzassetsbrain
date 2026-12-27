"""python Pipeline/creature/low_fbx.py LOW OUT.fbx: the low of a piece as FBX for the bake and the paint, in metres, with its tangents, its smoothing flags, its UV and its materials (each one a texture set). LOW: a .blend or a .uzsource, never written to; the object is the one whose name ends with _Low."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))

import fbx  # noqa: E402


def low(source, out):
    """The first object by name that ends with _Low, alone and without a skeleton."""
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.low-') as work:
        scene = fbx.load(source, work)
        names = sorted(n for m in scene['meshes'] for n in [m.get('node', m['name'])] if n.endswith('_Low'))
        if not names:
            raise ValueError(f'no object in {source} ends with _Low')
        mesh = fbx.pick(scene, names[0])['meshes'][0]
    fbx.sound(mesh)
    mesh.pop('skin', None)
    scene.pop('rest', None)
    scene.update(bones=[], clips=[])
    fbx.write(scene, out, '--metres', '--tangents')
    return scene


def main():
    source, out = sys.argv[1:]
    scene = low(source, out)
    print('LOW_FBX', scene['meshes'][0].get('node', scene['meshes'][0]['name']), len(scene['meshes'][0]['face_sizes']), 'faces', [m['name'] for m in scene['materials']])


if __name__ == '__main__':
    main()
