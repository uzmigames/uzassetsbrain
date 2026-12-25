"""Feather or hair cards inside the preview of a creature, so that UzCatalog shows them on the model and in the clips.

  add(GLB, CARDS.npz, {'basecolor': PNG with alpha, 'normal': PNG, 'orm': PNG}, cutoff=.333, name='Cards')

CARDS.npz: co, nor (corners; metres, frame of the rig, Z up), tan (4), uv (picture from the top left), tri, joints (corners, 4: numbers into bones), weights, bones (names). The cards become a
second mesh on the same skeleton, with a material `name` of their own that is cut out at `cutoff` and seen from both sides. The bones are found by their names in the skin of the body."""
from pathlib import Path

import numpy as np

from hair_mesh import Adder, body, read, write


def add(path, cards, maps, cutoff=.333, name='Cards'):
    """Puts the cards into the GLB. ValueError when a bone of theirs is not in its skeleton."""
    doc, blob = read(path)
    at_node = body(doc, blob)[0]
    node = doc['nodes'][at_node]
    with np.load(cards) as z:
        c = {k: z[k] for k in ('co', 'nor', 'tan', 'uv', 'tri', 'joints', 'weights', 'bones', 'card')}
    up = lambda v: v[:, [0, 2, 1]] * np.array([1, 1, -1], 'f4')              # Z up to Y up
    put = Adder(doc, blob)
    co = up(c['co']).astype('<f4')
    at = {'POSITION': put.accessor(co, 'VEC3', 5126, min=co.min(0).tolist(), max=co.max(0).tolist()), 'NORMAL': put.accessor(up(c['nor']).astype('<f4'), 'VEC3', 5126),
          'TANGENT': put.accessor(np.concatenate([up(c['tan'][:, :3]), c['tan'][:, 3:]], 1).astype('<f4'), 'VEC4', 5126), 'TEXCOORD_0': put.accessor(c['uv'].astype('<f4'), 'VEC2', 5126)}
    if 'skin' in node:
        order = [doc['nodes'][j]['name'] for j in doc['skins'][node['skin']]['joints']]
        names, used = [str(b) for b in c['bones']], np.unique(c['joints'][c['weights'] > 0])
        lost = [names[i] for i in used if names[i] not in order]
        if lost:
            raise ValueError(f'bones of the cards that the model does not have: {lost[:5]}')
        number = np.array([order.index(n) if n in order else 0 for n in names])
        at['JOINTS_0'] = put.accessor(np.where(c['weights'] > 0, number[c['joints']], 0).astype('<u2'), 'VEC4', 5123)
        at['WEIGHTS_0'] = put.accessor(c['weights'].astype('<f4'), 'VEC4', 5126)

    def texture(kind):
        data = Path(maps[kind]).read_bytes()
        return {'index': put.put('textures', {'source': put.put('images', {'bufferView': put.view(data), 'mimeType': 'image/png', 'name': f'{name}_{kind}'})})}
    look = {'baseColorTexture': texture('basecolor'), 'metallicFactor': 0}
    material = {'name': name, 'pbrMetallicRoughness': look, 'alphaMode': 'MASK', 'alphaCutoff': cutoff, 'doubleSided': True}
    if maps.get('orm'):
        look['metallicRoughnessTexture'] = texture('orm')
        material['occlusionTexture'] = {'index': look['metallicRoughnessTexture']['index']}
    if maps.get('normal'):
        material['normalTexture'] = texture('normal')
    mesh = put.put('meshes', {'name': name, 'primitives': [{'attributes': at, 'indices': put.accessor(c['tri'].astype('<u4').ravel(), 'SCALAR', 5125, index=True), 'material': put.put('materials', material)}]})
    own = put.put('nodes', {'name': name, 'mesh': mesh, **{k: node[k] for k in ('skin', 'translation', 'rotation', 'scale', 'matrix') if k in node}})
    parent = next((n for n in doc['nodes'] if at_node in n.get('children', [])), None)
    (parent['children'] if parent else doc['scenes'][doc.get('scene', 0)]['nodes']).append(own)
    write(path, doc, blob)
    return {'cards': len(np.unique(c['card'])), 'triangles': len(c['tri']), 'vertices': len(co), 'materials': 1}
