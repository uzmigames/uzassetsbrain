"""Inside Blender (headless, --factory-startup): material labels on a part high from its colour-ID views.

blender -b --factory-startup --python Pipeline/generation/part_id_labels_blender.py -- --spec SPEC.json --out DIR

SPEC.json (paths relative to the repository):
  {"high": ".../high/Wanderer-20-Grimoire.blend", "object": "Mesh_0",
   "legend": ".../Wanderer-20-Grimoire-ID-legend-v1.json", "cameras": ".../Wanderer-20-Grimoire-Clay-cameras-v1.json",
   "views": [{"camera": "right", "image": ".../ClayRight-ID-v1.png"},                       # painted over the clay view
             {"camera": "front", "image": ".../Front-ID-v1.png", "register": true}]}        # edit of a reference view
A view painted over the clay render of its camera projects exactly. A view that edits a generated reference image is
first registered to the clay silhouette of its camera (uniform scale and shift, best mask IoU).

Per view, every face whose centre sees the camera (facing it and unoccluded) takes the legend colour at its projected
pixel (3 x 3 majority; black and colours far from the legend give nothing), weighted by how squarely it faces the
camera. Each face takes the label with the most weight; faces no view sees take the majority of labelled neighbours,
repeatedly; then a majority filter over edge neighbours removes speckles. Writes DIR/labels.npy (int8 per face, the
legend order), DIR/labels-report.json (counts per material, unseen share, registrations) and DIR/labels-<view>.png
(the labelled high from each camera, legend colours) for review. The high is opened read-only and never saved.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--spec', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--smooth', type=int, default=3)
    p.add_argument('--regions-deg', type=float, default=0.0,
                   help='grow regions whose faces stay within this angle of the region normal; each region takes its '
                        'majority vote (0 = per-face votes only)')
    p.add_argument('--crease-deg', type=float, default=0.0,
                   help='with --regions-deg: faces whose summed concave dihedral to their neighbours exceeds this '
                        'are groove faces; regions stop at them and they take their neighbours\' label (borders in '
                        'the grooves of a fused high; 0 = off)')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def repo(path):
    return (ROOT / path).resolve()


def load_rgb(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return (np.flipud(px.reshape(h, w, 4))[..., :3] * 255).round().astype(np.int16)


def project(points, cam):
    centre, right, up = (np.array(cam[k]) for k in ('centre', 'right', 'up'))
    res, scale = cam['resolution'][0], cam['ortho_scale']
    rel = points - centre
    x = (rel @ right / scale + 0.5) * res
    y = (0.5 - rel @ up / scale) * res
    return x, y


def silhouette(ob_world, faces_world, cam):
    """Mask of the high from this camera: every triangle's vertices splatted, dilated twice (cheap, no render)."""
    res = cam['resolution'][0]
    x, y = project(ob_world, cam)
    mask = np.zeros((res, res), bool)
    xi, yi = np.clip(x.astype(int), 0, res - 1), np.clip(y.astype(int), 0, res - 1)
    mask[yi, xi] = True
    for _ in range(3):
        mask[1:, :] |= mask[:-1, :]; mask[:-1, :] |= mask[1:, :]
        mask[:, 1:] |= mask[:, :-1]; mask[:, :-1] |= mask[:, 1:]
    return mask


def register(clay_mask, id_mask):
    """Uniform scale s and shift (dx, dy) mapping clay pixel coords to ID-image pixel coords, best IoU."""
    def bbox(m):
        r, c = np.nonzero(m)
        return r.min(), r.max(), c.min(), c.max()
    r0, r1, c0, c1 = bbox(clay_mask)
    q0, q1, p0, p1 = bbox(id_mask)
    s0 = (q1 - q0) / max(1, r1 - r0)
    cy, cx = (r0 + r1) / 2, (c0 + c1) / 2
    iy, ix = (q0 + q1) / 2, (p0 + p1) / 2
    rr, cc = np.nonzero(clay_mask[::2, ::2]); rr = rr * 2; cc = cc * 2
    best = None
    h, w = id_mask.shape
    for s in s0 * np.linspace(0.96, 1.04, 9):
        for dy in range(-12, 13, 3):
            for dx in range(-12, 13, 3):
                ty = np.round((rr - cy) * s + iy + dy).astype(int); tx = np.round((cc - cx) * s + ix + dx).astype(int)
                ok = (ty >= 0) & (ty < h) & (tx >= 0) & (tx < w)
                inter = id_mask[ty[ok], tx[ok]].sum()
                iou = inter / (len(rr) + id_mask[::2, ::2].sum() * 4 / 4 - inter + 1e-9)
                if best is None or iou > best[0]:
                    best = (float(iou), float(s), cy, cx, iy + dy, ix + dx)
    return best


def main():
    a = arguments()
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    legend = json.loads(repo(spec['legend']).read_text(encoding='utf-8'))
    colours = np.array([l['rgb'] for l in legend['layers']], np.int16)
    names = [spec.get('materials', {}).get(l['colour'], l['colour'].title()) for l in legend['layers']]
    cams = json.loads(repo(spec['cameras']).read_text(encoding='utf-8'))['views']
    bpy.ops.wm.open_mainfile(filepath=str(repo(spec['high'])), load_ui=False)
    ob = bpy.data.objects[spec.get('object', 'Mesh_0')]
    me = ob.data
    m = np.array(ob.matrix_world)
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
    vw = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    me.calc_loop_triangles()
    nf = len(me.polygons)
    centres = np.empty(nf * 3); me.polygons.foreach_get('center', centres)
    centres = centres.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    normals = np.empty(nf * 3); me.polygons.foreach_get('normal', normals)
    normals = normals.reshape(-1, 3) @ np.linalg.inv(m[:3, :3])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    tris = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get('vertices', tris)
    tree = BVHTree.FromPolygons(vw.tolist(), tris.reshape(-1, 3).tolist())
    votes = np.zeros((nf, len(colours)), np.float64)
    report = {'schema': 'part-id-labels-v1', 'spec': str(Path(a.spec).resolve()), 'faces': nf, 'materials': names,
              'views': []}
    for view in spec['views']:
        cam = cams[view['camera']]
        img = load_rgb(repo(view['image']))
        h, w = img.shape[:2]
        towards = -np.array(cam['forward'])
        facing = normals @ towards
        cand = np.flatnonzero(facing > 0.1)
        visible = np.zeros(nf, bool)
        dvec = Vector(towards.tolist())
        for i in cand:
            c = Vector(centres[i].tolist())
            if tree.ray_cast(c + dvec * 1e-4, dvec, 10.0)[0] is None:
                visible[i] = True
        idx = np.flatnonzero(visible)
        x, y = project(centres[idx], cam)
        reg = None
        if view.get('register'):
            clay = silhouette(vw, tris, cam)
            id_mask = img.sum(2) > 60
            iou, s, cy, cx, iy, ix = register(clay, id_mask)
            reg = {'iou': round(iou, 4), 'scale': round(s, 4)}
            x, y = (x - cx) * s + ix, (y - cy) * s + iy
        else:
            sx, sy = w / cam['resolution'][0], h / cam['resolution'][1]
            x, y = x * sx, y * sy
        xi, yi = np.round(x).astype(int), np.round(y).astype(int)
        counts = np.zeros((len(idx), len(colours)), np.int16)
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                px = np.clip(xi + ox, 0, w - 1); py = np.clip(yi + oy, 0, h - 1)
                rgb = img[py, px]
                d = np.abs(rgb[:, None, :] - colours[None, :, :]).sum(2)
                best = d.argmin(1); near = d.min(1) < 90
                counts[np.flatnonzero(near), best[near]] += 1
        lab = counts.argmax(1); has = counts.max(1) >= 5
        votes[idx[has], lab[has]] += facing[idx[has]]
        report['views'].append({'camera': view['camera'], 'image': view['image'], 'visible_faces': int(len(idx)),
                                'labelled_faces': int(has.sum()), 'registration': reg})
        print('VIEW', view['camera'], len(idx), int(has.sum()), reg, flush=True)
    labels = np.where(votes.max(1) > 0, votes.argmax(1), -1).astype(np.int64)
    seen = int((labels >= 0).sum())
    # face adjacency through shared edges
    loop_edges = np.empty(len(me.loops), np.int64); me.loops.foreach_get('edge_index', loop_edges)
    loop_face = np.repeat(np.arange(nf), [p.loop_total for p in me.polygons])
    order = np.argsort(loop_edges, kind='stable')
    e_sorted, f_sorted = loop_edges[order], loop_face[order]
    same = e_sorted[1:] == e_sorted[:-1]
    fa, fb = f_sorted[:-1][same], f_sorted[1:][same]
    regions = None
    barrier = np.zeros(nf, bool)
    if a.crease_deg > 0:
        # concave creases (the groove where a rivet, rim or strap meets the surface beneath) are material borders on
        # a fused high: a face whose summed concave dihedral to its edge neighbours exceeds the threshold is a groove
        # face; it joins no region and takes its label from its neighbours afterwards, so borders sit in the grooves
        cosang = np.clip((normals[fa] * normals[fb]).sum(1), -1, 1)
        ang = np.degrees(np.arccos(cosang))
        concave_a = ((centres[fb] - centres[fa]) * normals[fa]).sum(1) > 0
        concave_b = ((centres[fa] - centres[fb]) * normals[fb]).sum(1) > 0
        conc = np.zeros(nf)
        np.add.at(conc, fa, np.where(concave_a, ang, 0.0))
        np.add.at(conc, fb, np.where(concave_b, ang, 0.0))
        barrier = conc > a.crease_deg
    if a.regions_deg > 0:
        # region growing: a face joins when its normal stays within the angle of the region's running mean normal
        nbr_start = np.zeros(nf + 1, np.int64)
        both_a, both_b = np.concatenate([fa, fb]), np.concatenate([fb, fa])
        o = np.argsort(both_a, kind='stable'); both_a, both_b = both_a[o], both_b[o]
        np.add.at(nbr_start, both_a + 1, 1); nbr_start = np.cumsum(nbr_start)
        cos_t = np.cos(np.radians(a.regions_deg))
        regions = np.full(nf, -1, np.int64)
        rid = 0
        for seed in range(nf):
            if regions[seed] >= 0 or barrier[seed]:
                continue
            regions[seed] = rid
            acc = normals[seed].copy()
            stack = [seed]
            while stack:
                f = stack.pop()
                mean = acc / (np.linalg.norm(acc) + 1e-12)
                for g in both_b[nbr_start[f]:nbr_start[f + 1]]:
                    if regions[g] < 0 and not barrier[g] and normals[g] @ mean >= cos_t:
                        regions[g] = rid
                        acc += normals[g]
                        stack.append(g)
            rid += 1
        rvotes = np.zeros((rid, votes.shape[1]))
        inside = regions >= 0
        np.add.at(rvotes, regions[inside], votes[inside])
        rlab = np.where(rvotes.max(1) > 0, rvotes.argmax(1), -1)
        labels = np.where(inside, rlab[np.maximum(regions, 0)], -1)
        report['regions'] = {'angle_deg': a.regions_deg, 'count': int(rid),
                             'without_votes': int((rlab < 0).sum()), 'crease_deg': a.crease_deg,
                             'groove_faces': int(barrier.sum())}
        np.save(out / 'regions.npy', regions.astype(np.int32))      # per face, for the region review render
    k = len(colours)
    def neighbour_counts(lbl):
        cnt = np.zeros((nf, k), np.int32)
        ok = lbl[fb] >= 0
        np.add.at(cnt, (fa[ok], lbl[fb][ok]), 1)
        ok = lbl[fa] >= 0
        np.add.at(cnt, (fb[ok], lbl[fa][ok]), 1)
        return cnt
    passes = 0
    while (labels < 0).any() and passes < 2000:
        cnt = neighbour_counts(labels)
        fill = (labels < 0) & (cnt.max(1) > 0)
        if not fill.any():
            break
        labels[fill] = cnt[fill].argmax(1)
        passes += 1
    labels[labels < 0] = 0
    for _ in range(a.smooth):
        cnt = neighbour_counts(labels)
        cnt[np.arange(nf), labels] += 1
        labels = cnt.argmax(1)
    np.save(out / 'labels.npy', labels.astype(np.int8))
    report.update({'seen_faces': seen, 'unseen_share': round(1 - seen / nf, 4), 'fill_passes': passes,
                   'counts': {names[i]: int((labels == i).sum()) for i in range(k)}})
    # review renders: one material per label, legend colours, every camera of the spec file
    me.materials.clear()
    for i, n in enumerate(names):
        mat = bpy.data.materials.new(f'ID_{n}')
        mat.diffuse_color = (*(colours[i] / 255.0), 1.0)
        me.materials.append(mat)
    me.polygons.foreach_set('material_index', labels.astype(np.int32))
    me.update()
    scene = bpy.context.scene
    for other in bpy.data.objects:
        if other.type == 'MESH':
            other.hide_render = other is not ob
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'MATERIAL'
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0, 0, 0)
    scene.view_settings.view_transform = 'Standard'
    cam_ob = bpy.data.objects.new('IdCam', bpy.data.cameras.new('IdCam'))
    scene.collection.objects.link(cam_ob); scene.camera = cam_ob
    cam_ob.data.type = 'ORTHO'
    for name, cam in cams.items():
        right, up, fwd = (Vector(cam[k]) for k in ('right', 'up', 'forward'))
        cam_ob.matrix_world = Matrix.Translation(Vector(cam['location'])) @ Matrix((right, up, -fwd)).transposed().to_4x4()
        cam_ob.data.ortho_scale = cam['ortho_scale']
        scene.render.resolution_x, scene.render.resolution_y = cam['resolution']
        scene.render.filepath = str(out / f'labels-{name}.png')
        bpy.ops.render.render(write_still=True)
    (out / 'labels-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('LABELS', json.dumps({k: report[k] for k in ('faces', 'seen_faces', 'unseen_share', 'counts')}), flush=True)


main()
