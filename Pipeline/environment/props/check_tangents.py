"""Before the bake: corners of a low whose tangent (MikkTSpace) is zero or not a number. UzPainter refuses the whole piece for one of them ("Normal tangents need finite nonzero xyz").
    PROPS_HOME=<biome> python check_tangents.py Name ...        well under a second a piece; ends with 2 when a piece has a bad corner
It comes from a triangle that the normal of its corner sees edge-on, not from a thin one: pieces with hundreds of thin triangles bake well. Cure: move that point 0.5 mm along the mean of the normals round
it, in packed.npz and low.npz. The check is `geometry.tangents` of UzToolbox; a finished FBX: `UzAsset3D op import.fbx`, then the operation on its scene."""
import sys

import numpy as np

from prop_home import HOME, ROOT

sys.path.insert(0, str(ROOT / 'Pipeline/scene'))
import toolbox  # noqa: E402


def document(name, v, f, uv):
    """The low as a scene: one smooth mesh of triangles, the UV by corner. Points in single precision, as the FBX carries them."""
    n = len(f)
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': name, 'materials': [{'name': name}], 'bones': [], 'clips': [],
            'meshes': [{'name': name, 'positions': v.astype(np.float32).astype('<f8'), 'face_sizes': np.full(n, 3, '<u4'), 'corners': f.astype('<u4').ravel(), 'face_materials': np.zeros(n, '<u4'),
                        'materials': [0], 'colors': [], 'uv': [{'name': 'UVMap', 'values': uv.reshape(-1, 2).astype(np.float32).astype('<f8')}]}]}


def check(work, name, v, f, uv):
    """The row of the report for this mesh: missing, normals_off, first."""
    with toolbox.working(work / 'tangents') as folder:
        _, report = toolbox.call('geometry.tangents', folder, 'bad.json', fine=(0, 2), input=document(name, v, f, uv))
    return report['summary']['meshes'][0]


def main(names):
    bad = 0
    for name in names:
        D = HOME / f'Props/{name}/Project'
        with np.load(D / 'packed.npz') as p:
            row = check(D, name, p['co'], p['tri'], p['uv'])
        bad += row['missing'] + row['normals_off']
        print('TANGENTS', name, 'bad corners', row['missing'], 'normals off', row['normals_off'],
              [('triangle', b['face'], 'corner', b['corner'], 'at', [round(c, 3) for c in b['at']]) for b in row['first'][:4]])
    return 2 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
