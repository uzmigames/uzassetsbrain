"""python Pipeline/creature/high_fbx.py HIGH OBJECT REGIONS_DIR OUT.fbx: the accepted high as FBX, one material per region, each in the colour of the legend (UzPainter bakes the ID from the material colour). HIGH: a .blend or a .uzsource, never written to."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import fbx  # noqa: E402


def regions(scene, folder):
    """The slots of the high replaced by its regions, each in the colour of the legend."""
    mesh = scene['meshes'][0]
    labels = np.load(Path(folder) / 'labels.npy').astype(np.int32)
    layers = json.loads((Path(folder) / 'legend.json').read_text(encoding='utf-8'))['layers']
    faces = len(mesh['face_sizes'])
    if len(labels) != faces or labels.min() < 0 or labels.max() >= len(layers):
        raise ValueError(f'{len(labels)} labels up to {labels.max()} for {faces} faces and {len(layers)} regions')
    scene['materials'] = [{'name': m['material'], 'base_color': [v / 255 for v in m['rgb']]} for m in layers]
    mesh.update(materials=list(range(len(layers))), face_materials=labels)
    return scene


def main():
    source, name, folder, out = sys.argv[1:]
    mesh = fbx.high(source, name, out, lambda scene: regions(scene, folder))['meshes'][0]
    z, labels = mesh['positions'][:, 2], mesh['face_materials']
    print('HIGH_FBX', len(labels), 'faces', np.bincount(labels), 'z', z.min().round(4), z.max().round(4))


if __name__ == '__main__':
    main()
