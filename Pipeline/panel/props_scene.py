"""Every prop of an environment in one 3D scene for UzCatalog: one GLB, the props side by side, tall ones at the back.
Its stones, rocks and pieces of terrain the same way.

  Tools/mesh-venv/Scripts/python.exe Pipeline/panel/props_scene.py --out SCENE.glb [--textures DIR] PIECE.npz|PIECE.glb ...

With many assets, one scene with all of them is better than a list of single previews.

A prop is a painted mesh with up to 420,000 triangles (v, f, n; c: colour in sRGB; uv1: roughness, metal; uv2: openness, heat;
m, slots: the substance of each face). A stone has only a mask in c: stone_look.py dresses it with the tiling textures of
--textures. A delivered prop (SM_<Name>.glb) is shown as it is, with its own maps; so is the low of a stone (<piece>_LOD0.npz), and a low
prop that is not painted yet (PIECE.npz|LOW.npz: the look of the first on the mesh and layout of the second). A piece that is being made (map_steps.py) is
grey until it has its paint (LOW.npz|FOLDER: its low with the maps of that folder); its high is shown almost whole (sculpted()). Any other piece gets a light copy, and what its surface is like goes to its square of three textures:
colour, normal and ORM (occlusion, roughness, metal), and a fourth for what glows. A viewing proxy, never a delivered asset:
its automatic UV serves the preview only. Writes --out and, last, its .json with the numbers of the source meshes.
"""
import argparse
import hashlib
import io
import json
import os
import re
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import stone_look

sys.path.append(str(Path(__file__).resolve().parents[2] / 'Tools/mesh-venv/Lib/site-packages'))   # xatlas lives there

TRIANGLES = 9_000     # of the light copy of one piece
SHEET = 4096          # side of the textures
EDGE = 3              # pixels round every piece of the layout
GLOW = (1, .2, .03)   # of hot coal
GAP = .55             # metres between two props
KEPT = Path(__file__).resolve().parent / 'cache/glb/pieces'
CLAY = .601           # the grey of an unpainted model in the catalogue, .32 linear, in sRGB


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-20)


def smooth_normals(v, f):
    out = np.zeros_like(v)
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        a, b = unit(v[f[:, (k + 1) % 3]] - v[f[:, k]]), unit(v[f[:, (k + 2) % 3]] - v[f[:, k]])
        np.add.at(out, f[:, k], unit(face) * np.arccos(np.clip((a * b).sum(1), -1, 1))[:, None])
    return unit(out)


def tangents(v, n, uv, f):
    """The tangents UzCatalog makes for a mesh without any (make_tangents in model.cpp): the relief is written for them."""
    sums = np.zeros((2, len(v), 3))
    d1, d2, u1, u2 = v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]], uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]
    area = u1[:, 0] * u2[:, 1] - u2[:, 0] * u1[:, 1]
    along = (d1 * u2[:, 1:] - d2 * u1[:, 1:]) * np.where(area < 0, -1, 1)[:, None]
    for k in range(3):
        c = f[:, k]
        flat = lambda d: unit(d - n[c] * (n[c] * d).sum(1, keepdims=True))   # noqa: E731
        angle = np.arccos(np.clip((flat(v[f[:, (k + 1) % 3]] - v[c]) * flat(v[f[:, (k + 2) % 3]] - v[c])).sum(1), -1, 1))
        for side in (0, 1):
            of = ((area < 0) == bool(side)) & (area != 0)
            np.add.at(sums[side], c[of], (flat(along) * angle[:, None])[of])
    length = (sums ** 2).sum(-1)
    side = (length[1] > length[0]).astype(int)
    return unit(sums[side, np.arange(len(v))]), np.where(side, -1., 1.)


def layout(v, f, n, size):
    """An automatic layout of the light copy in a square of `size` pixels: (source vertex of each vertex, faces, pixels)."""
    import xatlas
    scale = size * .7 / np.sqrt(np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2)
    for tries in range(12):
        atlas = xatlas.Atlas()
        atlas.add_mesh(v.astype(np.float32), f.astype(np.uint32), n.astype(np.float32))
        chart, pack = xatlas.ChartOptions(), xatlas.PackOptions()
        chart.max_cost = 6 * 2 ** max(0, tries - 3)   # a small square: the space between many pieces alone fills it, so make fewer
        pack.padding, pack.texels_per_unit, pack.bilinear, pack.rotate_charts = EDGE if size > 512 else 1, scale, True, True
        atlas.generate(chart, pack)
        took = max(atlas.width, atlas.height)
        if took <= size:
            break
        scale *= size / took * .985
    else:
        raise SystemExit(f'the layout does not fit in {size} pixels')
    ref, faces, uv = atlas[0]
    return ref.astype(int), faces.astype(int), uv * (atlas.width, atlas.height)


def raster(px, faces, size):
    """The pixels each face covers: (pixel, face, weights of its corners)."""
    pixel, owner, weights = [], [], []
    for i, t in enumerate(px[faces]):
        lo, hi = np.maximum(np.floor(t.min(0) - .5).astype(int), 0), np.minimum(np.ceil(t.max(0) + .5).astype(int), size)
        x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        x, y = x.ravel(), y.ravel()
        a, b = t[1] - t[0], t[2] - t[0]
        det = a[0] * b[1] - a[1] * b[0]
        if not len(x) or abs(det) < 1e-9:
            continue
        dx, dy = x + .5 - t[0, 0], y + .5 - t[0, 1]
        w1, w2 = (dx * b[1] - dy * b[0]) / det, (a[0] * dy - a[1] * dx) / det
        w = np.stack([1 - w1 - w2, w1, w2], 1)
        inside = w.min(1) > -.02 - .6 / max(np.sqrt(abs(det)), 1)   # half a pixel over the edge
        pixel.append((y * size + x)[inside])
        owner.append(np.full(inside.sum(), i))
        weights.append(w[inside])
    return np.concatenate(pixel), np.concatenate(owner), np.concatenate(weights)


def spread(image, known):
    """Fills the pixels between the pieces from the nearest known one, so that smaller copies of a texture show no seams."""
    from scipy.ndimage import distance_transform_edt
    at = distance_transform_edt(~known, return_distances=False, return_indices=True)
    return image[at[0], at[1]]


def piece(path):
    """The name of a piece in its files: SM_Block_0 of SM_Block_0_LOD0.npz, SM_Prop_Well of Props/Well/Project/high.npz."""
    if Path(path).parent.name == 'Project':
        return 'SM_Prop_' + Path(path).parts[-3]
    return re.sub(r'_LOD\d$', '', Path(path).stem)


def called(path):
    """SM_Prop_BroodColumn is the Brood Column, SM_Floor_C0_1 the Floor C0 1."""
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', piece(path).removeprefix('SM_').removeprefix('Prop_')).replace('_', ' ')


def thicken(v, n, uv, f):
    """A shell that faces inward, with an outside of the same rock a little further out: the catalogue looks at it from there,
    and a wall without thickness would throw its shadow on itself."""
    return np.concatenate([v, v - n * np.ptp(v, 0).max() * .01]), np.concatenate([n, -n]), np.concatenate([uv, uv]), np.concatenate([f, f[:, ::-1] + len(v)])


def corners(co, tri, uv):
    """A mesh whose faces hold their own places in the layout (V up), as one with a vertex for every place: (source vertex of each, layout with V down, faces)."""
    rows, faces = np.unique(np.c_[tri.reshape(-1, 1), uv.reshape(-1, 2)], axis=0, return_inverse=True)
    return rows[:, 0].astype(int), np.c_[rows[:, 1], 1 - rows[:, 2]], faces.reshape(-1, 3)


def lightest(z):
    """The number of the lightest level of detail in a lods.npz that keeps the shape of the first one. The last level of a thin piece does not: a board 5 cm thick lay up to 8 cm off
    its place with 86 triangles. Measured between two clouds of points; two clouds of the first level itself give the measure of what counts as the same."""
    from scipy.spatial import cKDTree

    def cloud(which, seed):
        chance, (a, b, c) = np.random.default_rng(seed), z[f'co{which}'][z[f'tri{which}']].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        i, (u, v) = chance.choice(len(area), 20_000, p=area / area.sum()), chance.random((2, 20_000, 1))
        u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
        return a[i] + (b - a)[i] * u + (c - a)[i] * v
    first = cloud('0', 0)
    tree = cKDTree(first)
    apart = lambda other: np.percentile(np.r_[tree.query(other)[0], cKDTree(other).query(first)[0]], 95)   # noqa: E731
    same = apart(cloud('0', 1)) * 1.15
    return next((n for n in sorted((k[3:] for k in z.files if k.startswith('tri') and k != 'tri0'), key=int, reverse=True) if apart(cloud(n, 1)) <= same), '0')


def creased(v, uv, f, most=40):
    """A light copy with its hard edges: every corner takes its normal from the faces round it that lie within `most` degrees of its own. (v, n, uv, f). The catalogue lifts a point along this
    normal before it asks whether the sun is seen from it; a normal that leans over the edge of a board left whole triangles in the shade."""
    from scipy.sparse import coo_matrix
    a, b, c = (v[f[:, k]] for k in range(3))
    face = unit(np.cross(b - a, c - a))
    _, point = np.unique(v, axis=0, return_inverse=True)
    corner, wide = point.ravel()[f], []
    for k in range(3):
        one, two = unit(v[f[:, (k + 1) % 3]] - v[f[:, k]]), unit(v[f[:, (k + 2) % 3]] - v[f[:, k]])
        wide.append(np.arccos(np.clip((one * two).sum(1), -1, 1)))
    rows, owner = corner.T.ravel(), np.tile(np.arange(len(f)), 3)
    at = coo_matrix((np.concatenate(wide), (rows, owner)), (rows.max() + 1, len(f))).tocsr()
    pairs = at[rows].tocoo()                                                  # every corner with every face that meets there
    near = (face[pairs.col] * face[owner[pairs.row]]).sum(1) > np.cos(np.radians(most))
    n = np.zeros((len(rows), 3))
    np.add.at(n, pairs.row[near], face[pairs.col[near]] * pairs.data[near][:, None])
    n = unit(np.where((n ** 2).sum(1, keepdims=True) > 0, n, face[owner]))
    ref = f.T.ravel()
    kept_, faces = np.unique(np.c_[ref, n.round(5)], axis=0, return_index=True, return_inverse=True)[1:]
    return v[ref][kept_], n[kept_], uv[ref][kept_], faces.reshape(3, -1).T


def refit(sheet, whole, light):
    """The relief of `sheet`, which belongs to the mesh `whole` (v, n, layout, f), written anew for its light copy on the same layout: the same surface over other normals. Without this a
    copy with an eighth of the triangles shows big false shadows."""
    size = len(sheet)

    def frames(v, n, uv, f):
        pixel, owner, w = raster(uv * size, f, size)
        order = np.argsort(w.min(1), kind='stable')   # where two faces claim a pixel, the one that has it inside wins
        pixel, corner, w = pixel[order], f[owner[order]], w[order][:, :, None]
        t, sign = tangents(v, n, np.c_[uv[:, 0], 1 - uv[:, 1]], f)
        n, t = unit((n[corner] * w).sum(1)), unit((t[corner] * w).sum(1))
        return pixel, np.stack([t, np.cross(n, t) * sign[corner[:, 0]][:, None], n], 1)

    def image(pixel, values):
        out, known = np.zeros((size * size, 3)), np.zeros(size * size, bool)
        out[pixel], known[pixel] = values, True
        return spread(out.reshape(size, size, 3), known.reshape(size, size)).reshape(-1, 3)
    pixel, axes = frames(*whole)
    surface = image(pixel, np.einsum('pa,pax->px', sheet[..., 9:].reshape(-1, 3)[pixel] / 127.5 - 1, axes))
    pixel, axes = frames(*light)
    relief = image(pixel, unit(np.einsum('pax,px->pa', axes, surface[pixel])))
    return np.dstack([sheet[..., :9], np.clip((relief * .5 + .5) * 255 + .5, 0, 255).astype(np.uint8).reshape(size, size, 3)])


def finished(path, size, light=None):
    """A delivered prop, SM_<Name>.glb: its own mesh, layout and maps, the maps brought down to its square. `light` is its lods.npz: then
    the mesh of its lightest level of detail that keeps the shape, for a scene that shows it many times."""
    from PIL import Image
    raw = Path(path).read_bytes()
    length = struct.unpack_from('<I', raw, 12)[0]
    doc, data = json.loads(raw[20:20 + length]), raw[28 + length:]

    def array(i):
        a = doc['accessors'][i]
        width, kind = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']], {5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        return np.frombuffer(data, kind, a['count'] * width, doc['bufferViews'][a['bufferView']].get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, width)

    def picture(slot, empty):
        if not slot:
            return np.full((size, size, 3), empty, np.uint8)
        view = doc['bufferViews'][doc['images'][doc['textures'][slot['index']]['source']]['bufferView']]
        im = Image.open(io.BytesIO(data[view.get('byteOffset', 0):][:view['byteLength']])).convert('RGB')
        return np.asarray(im.resize((size, size), Image.Resampling.BOX))

    (part,), material = doc['meshes'][0]['primitives'], doc['materials'][0]
    v, n, uv = (array(part['attributes'][k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
    f = array(part['indices']).reshape(-1, 3)
    turn = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]].astype(float)   # noqa: E731   +Y up back to Blender's axes
    pbr = material['pbrMetallicRoughness']
    sheet = np.dstack([picture(pbr.get('baseColorTexture'), 128), picture(pbr.get('metallicRoughnessTexture'), 255), picture(material.get('emissiveTexture'), 0), picture(material.get('normalTexture'), (128, 128, 255))])
    out = {'name': called(path), 'open': False, 'triangles': len(f), 'vertices': len(np.unique(v, axis=0)), 'v': turn(v), 'n': turn(n), 'uv': uv.astype(float), 'f': f.astype(int), 'sheet': sheet}
    if light:
        z = np.load(light)
        last = lightest(z)
        ref, uv, faces = corners(z[f'co{last}'], z[f'tri{last}'], z[f'uv{last}'])
        at = z[f'co{last}'][ref]
        copy = creased(at, uv, faces)
        out.update(zip(('v', 'n', 'uv', 'f'), copy), sheet=refit(sheet, (out['v'], out['n'], out['uv'], out['f']), copy))
    return out


def dressed(path, maps, size):
    """A low with the maps of its own paint, before it is delivered; of a file with levels of detail (lods.npz) the lightest that keeps the shape."""
    from PIL import Image

    def picture(kind, empty):
        found = next(Path(maps).glob(f'*_{kind}.png'), None)
        if not found:
            return np.full((size, size, 3), empty, np.uint8)
        with Image.open(found) as im:
            return np.asarray(im.convert('RGB').resize((size, size), Image.Resampling.BOX))

    z = np.load(path)
    last = lightest(z) if 'tri0' in z.files else ''
    sheet = np.dstack([picture('BaseColor', 128), picture('ORM', 255), picture('Emissive', 0), picture('Normal', (128, 128, 255))])

    def level(which):
        co, tri = z[f'co{which}'], z[f'tri{which}']
        ref, uv, faces = corners(co, tri, z[f'uv{which}'])
        return co[ref], smooth_normals(co, tri)[ref], uv, faces
    v, n, uv, faces = level(last)
    if last not in ('', '0'):   # the relief was baked for the first level
        copy = creased(v, uv, faces)
        sheet = refit(sheet, level('0'), copy)
        v, n, uv, faces = copy
    return {'name': called(path), 'open': False, 'triangles': len(faces), 'vertices': len(z[f'co{last}']), 'v': v, 'n': n, 'uv': uv, 'f': faces, 'sheet': sheet}


def sculpted(path, size):
    """The high of a piece that is being made, as prop_high.py keeps it beside the sculpture: about 420,000 triangles with the normals of all of them, so that every stone and straw is seen
    ."""
    whole, near = Path(path), Path(path).parents[3] / 'Project/kit/raw' / f'{Path(path).parts[-3]}.npz'
    if not near.is_file():
        return None
    with np.load(whole) as z, np.load(near) as r:
        v, n, f, count, points = r['v'].astype(float), unit(r['n'].astype(float)), r['f'].astype(int), len(z['f' if 'f' in z.files else 'tri']), len(z['v' if 'v' in z.files else 'co'])
    lo, span = v.min(0), np.ptp(v, 0).max() * 2
    uv = np.c_[v[:, 0] - lo[0] + .37 * (v[:, 1] - lo[1]), v[:, 2] - lo[2] + .61 * (v[:, 1] - lo[1])] / span         # the sheet is one grey: any place in it will do
    sheet = np.tile(np.array([CLAY * 255 + .5] * 3 + [255, 191, 0, 0, 0, 0, 128, 128, 255], np.uint8), (size, size, 1))
    return {'name': called(path), 'open': False, 'triangles': count, 'vertices': points, 'v': v, 'n': n, 'uv': uv, 'f': f, 'sheet': sheet}


def bake(job):
    path, size, triangles, textures = job
    path, _, game = path.partition('|')
    if Path(path).name == 'high.npz' and not game and (whole := sculpted(path, size)):
        return whole
    if Path(path).suffix == '.glb':
        return finished(path, size, game)
    if game and Path(game).is_dir():
        return dressed(path, game, size)
    import pymeshlab
    from scipy.spatial import cKDTree
    z = np.load(path)
    v, f = (z['co'], z['tri'].astype(np.int32)) if 'tri' in z.files else (z['v'].astype(float), z['f'])
    n = unit(z['n'].astype(float)) if 'n' in z.files else smooth_normals(v, f)
    clay = 'n' not in z.files   # the high or the low of a piece that is being made
    painted = clay or 'slots' in z.files
    if clay:
        told = np.concatenate([np.tile((CLAY, CLAY, CLAY, 1, .75, 0, 0, 0, 0), (len(v), 1)), n], 1)
    elif painted:
        hot = np.zeros(len(v), bool)
        hot[f[np.isin(z['m'], [i for i, s in enumerate(z['slots']) if str(s) == 'coal'])]] = True
        told = np.concatenate([z['c'], z['uv2'][:, :1], z['uv1'], z['uv2'][:, 1:2] * hot[:, None] * GLOW, n], 1)   # what goes to the textures
    else:
        told = np.concatenate([z['c'], np.zeros((len(v), 6)), n], 1)
    boxes = 'slots' in z.files and len(f) <= TRIANGLES   # a stand-in, not a sculpture
    # shown as it is, with its own hard edges: the low of a stone, as the engine has it, and a stand-in that is not thinned for a level
    own = path == game or not game and (bool(re.search(r'_LOD\d$', Path(path).stem)) or boxes and len(f) <= triangles)
    count, points = len(f), len(np.unique(v, axis=0))
    if game:
        y = np.load(game)
        count, points, normals = len(y['tri']), len(y['co']), smooth_normals(y['co'], y['tri'])
        ref, uv, faces = corners(y['co'], y['tri'], y['uv'])
        low, normals, px = y['co'][ref], normals[ref], uv * size
    else:
        low, faces, normals = v, f, n
        if not own:
            meshes = pymeshlab.MeshSet(verbose=False)
            meshes.add_mesh(pymeshlab.Mesh(v, f))
            if len(f) > triangles:
                if boxes:
                    meshes.meshing_remove_duplicate_vertices()
                meshes.meshing_decimation_quadric_edge_collapse(targetfacenum=triangles, preservenormal=True, planarquadric=True, optimalplacement=True)
            meshes.meshing_remove_unreferenced_vertices()
            low, faces = meshes.current_mesh().vertex_matrix(), meshes.current_mesh().face_matrix()
            normals = smooth_normals(low, faces)
        ref, faces, px = layout(low, faces, normals, size)
        low, normals = low[ref], normals[ref]
        uv = px / size
    tangent, sign = tangents(low, normals, np.c_[uv[:, 0], 1 - uv[:, 1]], faces)
    pixel, owner, w = raster(px, faces, size)
    corner = faces[owner]
    mix = lambda a: (a[corner] * w[:, :, None]).sum(1)   # noqa: E731
    at, normal = mix(low), unit(mix(normals))
    if own:
        data = mix(told[ref])
    else:
        far, near = cKDTree(v).query(at, k=min(32, len(v)) if boxes else 6, workers=1)   # a corner of a box is several points
        facing = np.maximum((n[near] * normal[:, None]).sum(-1), 0) + 1e-3   # never the back of a thin sheet
        share = facing ** 2 / (far ** 2 + 1e-8)
        data = (told[near] * (share / share.sum(1, keepdims=True))[:, :, None]).sum(1)
    if not painted:
        area = np.linalg.norm(np.cross(low[faces[:, 1]] - low[faces[:, 0]], low[faces[:, 2]] - low[faces[:, 0]]), axis=1).sum() / 2
        data = stone_look.look(piece(path), at, unit(data[:, 9:]), data[:, :3], np.sqrt(area / len(pixel)), textures)
    t = unit(mix(tangent))
    b = np.cross(normal, t) * sign[corner[:, 0]][:, None]
    relief = unit(data[:, 9:])
    data[:, 9:] = unit(np.stack([(relief * a).sum(1) for a in (t, b, normal)], 1)) * .5 + .5
    sheet, known = np.zeros((size * size, 12)), np.zeros(size * size, bool)
    order = np.argsort(w.min(1), kind='stable')   # where two faces claim a pixel, the one that has it inside wins
    sheet[pixel[order]], known[pixel] = data[order], True
    sheet = spread(sheet.reshape(size, size, 12), known.reshape(size, size))
    what = '' if painted else stone_look.kind(piece(path))
    if what == stone_look.SHELL:
        low, normals, uv, faces = thicken(low, normals, uv, faces)
    return {'name': called(path), 'stone': '' if painted else piece(path), 'open': what in stone_look.OPEN, 'triangles': count, 'vertices': points, 'v': low, 'n': normals,
            'uv': uv, 'f': faces, 'sheet': np.clip(sheet * 255 + .5, 0, 255).astype(np.uint8)}


def kept(job):
    """bake(job). The grey copy of a piece that is being made is kept in the cache: a scene that is made again for one piece does not bake the others anew."""
    path, size, triangles, _textures = job
    sources = [Path(p) for p in path.split('|')]
    if any(p.name not in ('high.npz', 'packed.npz') for p in sources):
        return bake(job)
    short = lambda text: hashlib.sha1(text.encode()).hexdigest()[:12]   # noqa: E731
    own = f'{sources[0].parts[-3]}-{short(str(sources[0].parent))}-{size}-{triangles}-'
    file = KEPT / f'{own}{short("|".join(f"{p.name}:{p.stat().st_mtime_ns}" for p in [*sources, Path(__file__)]))}.npz'
    if file.is_file():
        with np.load(file) as z:
            return {k: z[k] if z[k].ndim else z[k].item() for k in z.files}
    out = bake(job)
    KEPT.mkdir(parents=True, exist_ok=True)
    for old in KEPT.glob('*.npz'):   # those of its earlier states, and what no scene has needed for days
        if old.name.startswith(own) or old.stat().st_mtime < time.time() - 3 * 86400:
            old.unlink(missing_ok=True)
    half = file.with_name(f'{own}{os.getpid()}.npz')
    np.savez_compressed(half, **out)
    os.replace(half, file)
    return out


def places(props):
    """Where each prop stands: rows of like height, the tall ones at the back, every row centred. Blender axes, front -Y."""
    order = sorted(props, key=lambda p: -np.ptp(p['v'][:, 2]))
    widths = [np.ptp(p['v'][:, 0]) + GAP for p in order]
    rows = max(1, round((len(props) / 2.2) ** .5))
    share, at, y, out = sum(widths) / rows, 0, 0., []
    for row in range(rows):
        line, total = [], 0.
        while at < len(order) and (total + widths[at] / 2 < share or not line or row == rows - 1):
            line.append(order[at])
            total += widths[at]
            at += 1
        if not line:
            break
        line = line[::2] + line[1::2][::-1]   # the tallest of a row at its ends, the others between them
        deep, tall = max(np.ptp(p['v'][:, 1]) for p in line), max(np.ptp(p['v'][:, 2]) for p in line)
        y -= deep / 2 + (1.4 * tall if out else 0)   # seen from above, a row never hides the one behind it
        x = -total / 2
        for p in line:
            lo, hi = p['v'].min(0), p['v'].max(0)
            out.append((p, np.array([x + GAP / 2 - lo[0], y - (lo[1] + hi[1]) / 2, -lo[2]])))
            x += hi[0] - lo[0] + GAP
        y -= deep / 2 + GAP
    return out


def write(out, props, side, stand, mirrored=(), ground=None, textures=''):
    """One GLB with a mesh for each prop, all in one sheet of side x side squares. `stand(accessor)` gives its nodes. `mirrored`: numbers of props that also stand as in a mirror (left for right); their
    meshes follow after the others, in this order. `ground`: the height of the ground for the viewer, in `asset.extras`.
    `textures`: the folder of the tiling stone: its pictures go along, and the material of every kind of stone says in `extras.tiling` how the viewer lays them over the small square, as the engine does."""
    from PIL import Image
    data, views, accessors, meshes = bytearray(), [], [], []

    def view(raw, target=None):
        while len(data) % 4:
            data.append(0)
        views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw), **({'target': target} if target else {})})
        data.extend(raw)
        return len(views) - 1

    def accessor(a, kind, component, target, **more):
        accessors.append({'bufferView': view(a.tobytes(), target), 'componentType': component, 'type': kind, 'count': len(a), **more})
        return len(accessors) - 1

    size = SHEET // side
    looks = [(bool(p['open']), stone_look.tiling(p['stone']) if textures and p.get('stone') else None) for p in props]
    kinds = [(False, None)]                                                  # the materials: closed or open, and which stone
    kinds += [k for i, k in enumerate(looks) if k not in kinds and k not in looks[:i]]
    whole = np.zeros((SHEET, SHEET, 12), np.uint8)
    whole[..., 9:] = (128, 128, 255)
    for i, p, flip in [*((i, p, False) for i, p in enumerate(props)), *((i, props[i], True) for i in mirrored)]:
        col, row = i % side, i // side
        whole[row * size:(row + 1) * size, col * size:(col + 1) * size] = p['sheet']
        if flip:
            p = {**p, 'v': p['v'] * (-1, 1, 1), 'n': p['n'] * (-1, 1, 1), 'f': p['f'][:, ::-1]}
        v, n = (p['v'][:, [0, 2, 1]] * (1, 1, -1)).astype(np.float32), (p['n'][:, [0, 2, 1]] * (1, 1, -1)).astype(np.float32)
        uv = ((p['uv'] + (col, row)) * size / SHEET).astype(np.float32)
        meshes.append({'primitives': [{'attributes': {'POSITION': accessor(v, 'VEC3', 5126, 34962, min=v.min(0).tolist(), max=v.max(0).tolist()),
                                                      'NORMAL': accessor(n, 'VEC3', 5126, 34962), 'TEXCOORD_0': accessor(uv, 'VEC2', 5126, 34962)},
                                       'indices': accessor(p['f'].astype(np.uint32).ravel(), 'SCALAR', 5125, 34963), 'material': kinds.index(looks[i])}]})
    nodes = stand(accessor)
    below = {c for n in nodes for c in n.get('children', ())}
    images = []
    for first, kind in ((0, 'jpeg'), (9, 'png'), (3, 'jpeg'), (6, 'jpeg')):
        im, raw = Image.fromarray(np.ascontiguousarray(whole[..., first:first + 3])), io.BytesIO()
        im = im.resize((SHEET // 2,) * 2) if first == 6 else im
        im.save(raw, kind.upper(), **({'compress_level': 3} if kind == 'png' else {'quality': 93}))
        images.append({'bufferView': view(raw.getvalue()), 'mimeType': f'image/{kind}'})
    if any(stone for _open, stone in kinds):
        for name, kind in (('BaseColor', 'jpeg'), ('Normal', 'png'), ('ORMH', 'jpeg')):
            raw = io.BytesIO()
            Image.open(Path(textures) / f'T_Stone_{name}.png').convert('RGB').save(raw, kind.upper(), **({} if kind == 'png' else {'quality': 95, 'subsampling': 0}))
            images.append({'bufferView': view(raw.getvalue()), 'mimeType': f'image/{kind}'})
    doc = {'asset': {'version': '2.0', 'generator': 'props_scene.py', **({'extras': {'ground': ground}} if ground is not None else {})}, 'scene': 0, 'scenes': [{'nodes': [i for i in range(len(nodes)) if i not in below]}], 'nodes': nodes, 'meshes': meshes,
           'textures': [{'source': i} for i in range(len(images))], 'images': images, 'bufferViews': views, 'accessors': accessors}
    plain = {'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 2}}, 'normalTexture': {'index': 1}, 'occlusionTexture': {'index': 2},
             'emissiveTexture': {'index': 3}, 'emissiveFactor': [1, 1, 1]}
    doc['materials'] = [{'name': f'stone {stone["repeat"]}' if stone else 'open' if through else 'props', **plain, **({'doubleSided': True} if through else {}),      # sheets of lava and ash: seen from behind too
                         **({'extras': {'tiling': {'colour': 4, 'normal': 5, 'orm': 6, **stone}}} if stone else {})} for through, stone in kinds]
    if any('extensions' in n for n in nodes):
        doc['extensionsUsed'] = doc['extensionsRequired'] = ['EXT_mesh_gpu_instancing']
    while len(data) % 4:
        data.append(0)
    doc['buffers'] = [{'byteLength': len(data)}]
    head = json.dumps(doc).encode()
    head += b' ' * (-len(head) % 4)
    out.write_bytes(struct.pack('<4sIIII', b'glTF', 2, 28 + len(head) + len(data), len(head), 0x4e4f534a) + head + struct.pack('<II', len(data), 0x4e4942) + data)


def bake_all(paths, triangles, textures):
    """Every piece of `paths` with `triangles(path)` faces, and how many squares each side of their sheet has."""
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)   # below normal, the workers too: the owner works on this PC
    side = int(np.ceil(len(paths) ** .5))
    with ProcessPoolExecutor(min(8, len(paths))) as pool:
        return list(pool.map(kept, [(p, SHEET // side, triangles(p), textures) for p in paths])), side


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--textures', default='')
    parser.add_argument('props', nargs='+')
    args = parser.parse_args()
    props, side = bake_all(args.props, lambda _path: TRIANGLES, args.textures)
    placed = places(props)
    write(args.out, [p for p, _at in placed], side, lambda _accessor: [
        {'name': p['name'], 'mesh': i, 'translation': [float(at[0]), float(at[2]), float(-at[1])]} for i, (p, at) in enumerate(placed)], textures=args.textures)
    corners = np.concatenate([[p['v'].min(0) + at, p['v'].max(0) + at] for p, at in placed])
    args.out.with_suffix('.json').write_text(json.dumps({
        'objects': len(props), 'triangles': sum(p['triangles'] for p in props), 'vertices': sum(p['vertices'] for p in props), 'materials': 1,
        'preview_decimated': any(len(p['f']) < p['triangles'] for p in props), 'size_m': np.ptp(corners, 0).round(3).tolist(),
        'scene': [{k: p[k] for k in ('name', 'triangles', 'vertices')} for p in sorted(props, key=lambda p: p['name'])]}), encoding='utf8')


if __name__ == '__main__':
    main()
