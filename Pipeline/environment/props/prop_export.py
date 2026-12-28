"""The finished prop as FBX and GLB, written by UzToolbox and glb.py:   python prop_export.py PROP_DIR NAME OUT_DIR [GLOW]          (prop_final.py calls `export`)
From lods.npz and the maps of the paint in OUT_DIR/Textures: SM_<Name>.fbx (<Name>_LOD0-3 as the levels of one object, UV shared) and SM_<Name>.glb (LOD0 with its maps).
GLOW is the strength of the emissive map; 0 leaves it out."""
import sys
from pathlib import Path

import numpy as np

import prop_fbx as K                                                            # puts Pipeline/scene into the path
import fbx
import glb


def export(D, name, out, glow=0.):
    """Both files; gives the triangles of every level."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    maps = {'base_color_map': 'BaseColor', 'normal_map': 'Normal', 'orm_map': 'ORM', **({'emissive_map': 'Emissive'} if glow > 0 else {})}
    painted = {'name': f'M_{name}', **{k: f'T_{name}_{m}.png' for k, m in maps.items()}, **({'emissive_factor': glow} if glow > 0 else {})}
    with np.load(Path(D) / 'lods.npz') as z:
        levels = [K.mesh(f'{name}_LOD{i}', z[f'co{i}'], z[f'tri{i}'], z[f'uv{i}']) for i in range(4) if f'co{i}' in z.files]
    fbx.write(K.scene(f'SM_{name}', [{'name': f'M_{name}', 'base_color': [.8] * 3}], levels), out / f'SM_{name}.fbx', '--metres', '--levels')
    glb.write(K.scene(f'SM_{name}', [painted], [{**levels[0], 'name': f'SM_{name}'}]), out / f'SM_{name}.glb', pictures=out / 'Textures')
    return [len(m['face_sizes']) for m in levels]


if __name__ == '__main__':
    home, piece, to, *strength = sys.argv[1:]
    print('PROP_EXPORT', export(home, piece, to, float(strength[0]) if strength else 0.))
