"""blender -b --factory-startup --python Pipeline/creature/finalize_blender.py -- PACKED.npz HIGH.blend HIGH_OBJECT LEGEND.json STAGE_DIR NAME MATERIAL VIEWS.json [SHIFT_Z] [TRIM.npz]
Writes low/low.blend, low/report.json (fields of the automatic low/UV stage), low/id-map.png and the review images, then runs Pipeline/uv/validate_uv_mesh.py.
PACKED.npz: co, tri, part, names, mat, uv, report (uz_uv.py). VIEWS.json: the table of bake_views_blender.py; its views with a centre are added to the turnaround. SHIFT_Z: metres the low moves up to lie on the high.
TRIM.npz (co, tri, src): the high without loose hair strands no UV can open, its holes closed; src is the face of the high, -1 for a closing face. The two distances and the
counts are then taken against it, and the report keeps, beside them, the same numbers against the full high and the area taken off."""
import json, math, runpy, sys
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
packed, high_path, high_name, legend_path, stage, name, material, table, *rest = sys.argv[sys.argv.index('--') + 1:]; trim = next((a for a in rest if a.endswith('.npz')), None); shift = float(next((a for a in rest if a != trim), 0.)); stage = Path(stage).resolve(); ROOT = next(q for q in stage.parents if (q / 'Pipeline').is_dir()); low_dir, review = stage / 'low', stage / 'review'; low_dir.mkdir(parents=True, exist_ok=True); review.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / 'Pipeline/qa')); from construction_counts_blender import construction_counts
stage_lib = runpy.run_path(str(ROOT / 'Pipeline/retopology/region_low_uv_stage.py'), run_name='lib'); lib = runpy.run_path(str(ROOT / 'Pipeline/uv/uv_region_unwrap.py'), run_name='lib'); z = np.load(packed); names = [str(n) for n in z['names']]; part = z['part'].astype(int); co, tri, uvc = z['co'] + [0, 0, shift], z['tri'], z['uv']
layers = json.loads(Path(legend_path).read_text(encoding='utf-8'))['layers']; mats = [l['material'] for l in layers]; rgb = np.array([l['rgb'] for l in layers]) / 255.; mat = z['mat'].astype(int)[part]; nf = len(tri)
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.open_mainfile(filepath=str(Path(high_path).resolve()), load_ui=False); high = bpy.data.objects[high_name]; me = bpy.data.meshes.new(name); me.from_pydata(co.tolist(), [], tri.tolist()); low = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(low); me.polygons.foreach_set('use_smooth', np.ones(nf, bool))
assert (np.array([tuple(p.vertices) for p in me.polygons]) == tri).all(); me.uv_layers.new(name='UVMap').data.foreach_set('uv', uvc.reshape(-1, 2).ravel().astype(np.float32)); me.materials.append(bpy.data.materials.new(material)); me.attributes.new('id_layer', 'INT', 'FACE').data.foreach_set('value', mat.astype(np.int32)); me['part_names'] = json.dumps(names); me.attributes.new('UV_region', 'INT', 'FACE').data.foreach_set('value', part.astype(np.int32))
me.color_attributes.new('ID', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.c_[rgb[np.repeat(mat, 3)], np.ones(nf * 3)].ravel()); me.update(); me.validate(); island = lib['islands'](me); ni = int(island.max() + 1); mix = sum(len(np.unique(mat[island == i])) > 1 for i in range(ni)); per = [int((island == i).sum()) for i in range(ni)]
lt = BVHTree.FromPolygons(co.tolist(), tri.tolist()); low_counts = construction_counts([low])
def against(ob):
    """The two distances in mm and the counts of the low against one mesh."""
    v = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3); ht = BVHTree.FromPolygons(v.tolist(), [tuple(p.vertices) for p in ob.data.polygons]); s = np.random.default_rng(0).choice(len(v), min(40000, len(v)), replace=False)
    c = {'high': construction_counts([ob]), 'low': low_counts}; c['slices_dropped'] = stage_lib['count_drops'](c['high'], c['low']); c['slices_with_fewer_sections'] = len(c['slices_dropped'])
    return np.array([ht.find_nearest(Vector(p))[3] for p in co]) * 1000, np.array([lt.find_nearest(Vector(v[i]))[3] for i in s]) * 1000, c
lh, hl, counts = against(high); full = None
if trim:
    q = np.load(trim); src, qc, qt = q['src'].astype(int), q['co'], q['tri']; kept = src >= 0; hc = np.empty(len(high.data.polygons) * 3); high.data.polygons.foreach_get('center', hc); ha = np.empty(len(high.data.polygons)); high.data.polygons.foreach_get('area', ha)
    if np.abs(qc[qt[kept]].mean(1) - hc.reshape(-1, 3)[src[kept]]).max() > 1e-4 or len(np.unique(src[kept])) != kept.sum(): raise SystemExit('TRIM is not this high: a kept face is not where the high has it')
    left = np.ones(len(ha), bool); left[src[kept]] = False; closing = np.linalg.norm(np.cross(qc[qt[~kept, 1]] - qc[qt[~kept, 0]], qc[qt[~kept, 2]] - qc[qt[~kept, 0]]), axis=1).sum() / 2
    tm = bpy.data.meshes.new('trimmed'); tm.from_pydata(qc.tolist(), [], qt.tolist()); full = lh, hl, counts; lh, hl, counts = against(bpy.data.objects.new('trimmed', tm))
    trimmed = {'file': Path(trim).name, 'faces_off': int(left.sum()), 'area_off_cm2': round(float(ha[left].sum()) * 1e4, 1), 'area_off_share': round(float(ha[left].sum() / ha.sum()), 4), 'closing_faces': int((~kept).sum()), 'closing_area_cm2': round(float(closing) * 1e4, 1)}
size = 2048; uv = uvc * size; img = np.zeros((size, size, 3), np.uint8); isl = np.full((size, size), -1); col = (rgb * 255).round().astype(np.uint8)
for f in range(nf):
    p = uv[f]; x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), size - 1); (ax, ay), (bx, by), (cx, cy) = p; d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-12: continue
    X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); px, py = X.ravel() + .5, Y.ravel() + .5; a = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d; b = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d; k = (a >= -1e-3) & (b >= -1e-3) & (1 - a - b >= -1e-3); r, c = size - 1 - Y.ravel()[k], X.ravel()[k]; img[r, c] = col[mat[f]]; isl[r, c] = island[f]
lib['save_png'](low_dir / 'id-map.png', img); edge = np.zeros((size, size), bool)
for ax_ in (0, 1): edge |= np.pad(np.diff(isl, axis=ax_) != 0, ((0, 1), (0, 0)) if ax_ == 0 else ((0, 0), (0, 1)))
lay = img.copy(); lay[edge & (isl >= 0)] = 255; lib['save_png'](review / 'layout-id.png', lay)
sc = bpy.context.scene; high.hide_render = True; sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.show_cavity = False; sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x = sc.render.resolution_y = 1024; sc.world = sc.world or bpy.data.worlds.new('World'); sc.world.color = (.18, .18, .18); flat = me.color_attributes.new('REGION', 'BYTE_COLOR', 'CORNER')
tint = np.random.default_rng(3).uniform(.15, 1, (ni, 3))[np.repeat(island, 3)]; flat.data.foreach_set('color', np.c_[tint, np.ones(len(tint))].ravel()); chk = bpy.data.images.new('checker', 1024, 1024); g = np.indices((1024, 1024)) // 8; v = ((g[0] + g[1]) % 2) * .55 + .25; hue = np.stack([v, v * (.6 + .4 * ((g[0] // 8) % 2)), v * (.6 + .4 * ((g[1] // 8) % 2)), np.ones_like(v)], 2); chk.pixels.foreach_set(hue.astype(np.float32).ravel()); m = me.materials[0]; m.use_nodes = True; tn = m.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = chk; m.node_tree.nodes.active = tn
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; lo, hi = co.min(0), co.max(0); ext = float((hi - lo).max()); mid = Vector((lo + hi) / 2); cam.data.clip_end = ext * 20
views = {k: (d_, mid, ext * 1.1) for k, d_ in dict(stage_lib['VIEWS']).items()}; views.setdefault('left', ((1, 0, .1), mid, ext * 1.1)); views.setdefault('top', ((0, -.02, 1), mid, ext * 1.1)); views.setdefault('bottom', ((0, -.3, -1), mid, ext * 1.1)); table = json.loads(Path(table).read_text(encoding='utf-8')); aim = lambda az, el: (math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)); views.update({k: (aim(math.radians(az), math.radians(el)), Vector(at), w) for k, (az, el, at, w) in table.items() if at is not None})
for view, (direction, at, scale) in views.items():
    d = Vector(direction).normalized(); cam.data.ortho_scale = scale; cam.location = at + d * ext * 5; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    for ctype, attr, light, tag in (('VERTEX', 'ID', 'STUDIO', 'id-lit'), ('VERTEX', 'REGION', 'FLAT', 'regions'), ('TEXTURE', None, 'STUDIO', 'checker')):
        sh.color_type = ctype; sh.light = light
        if attr: me.color_attributes.active_color = me.color_attributes[attr]
        sc.render.filepath = str(review / f'{tag}-{view}.png'); bpy.ops.render.render(write_still=True)
me.color_attributes.remove(me.color_attributes['REGION']); me.color_attributes.active_color = me.color_attributes['ID']; m.node_tree.nodes.remove(tn); m.use_nodes = False; bpy.data.images.remove(chk)
for ob in list(bpy.data.objects):
    if ob is not low: bpy.data.objects.remove(ob)
bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=str(low_dir / 'low.blend'), compress=True); charts = json.loads(str(z['report'])) if 'report' in z.files else {}; pc = lambda v, q: round(float(np.percentile(v, q)), 3)
(low_dir / 'report.json').write_text(json.dumps({'schema': 'region-low-uv-v1', 'object': name, 'triangles': nf, 'vertices': len(co), 'texture_set_count': len(me.materials), 'texture_sets': [x.name for x in me.materials], 'materials': {n: int((mat == i).sum()) for i, n in enumerate(mats)},
    'region_uv': {'islands': ni, 'uv_islands': ni, 'islands_mixing_ids': int(mix), 'micro_islands_1_3_tris': sum(x < 4 for x in per), 'one_triangle_islands': sum(x == 1 for x in per), 'pack_rotation': False, 'density': {q['name']: q['density'] for q in charts.get('parts', [])}, 'id_note': 'the region of a low face is the material of its physical part; a material that is a region of the high inside another part comes from the baked ID',
                  'unwrap': charts.get('tool', 'not recorded'), 'charts': charts}, 'distance_low_to_high': {'p95_mm': pc(lh, 95), 'max_mm': pc(lh, 100)}, 'distance_high_to_low': {'p95_mm': pc(hl, 95), 'max_mm': pc(hl, 100)}, 'construction_counts': counts,
    **({'measured_against': 'the high without the listed strands', 'trimmed': trimmed, 'against_the_full_high': {'distance_low_to_high_p95_mm': pc(full[0], 95), 'distance_high_to_low_p95_mm': pc(full[1], 95), 'slices_dropped': full[2]['slices_dropped']}} if full else {})}, indent=1), encoding='utf-8')
print('FINAL', nf, 'tris', ni, 'islands', 'mixing', mix, 'counts dropped', counts['slices_dropped'], 'low-high mm p95', pc(lh, 95), 'max', pc(lh, 100), 'high-low p95', pc(hl, 95)); sys.argv = [str(ROOT / 'Pipeline/uv/validate_uv_mesh.py'), '--', name, '4096', '20']; runpy.run_path(sys.argv[0], run_name='__main__')
