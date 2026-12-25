"""blender -b LOW.blend --factory-startup --python bake_views_blender.py -- HIGH.blend HIGH_OBJECT MAPS_PREFIX|- OUT_DIR VIEWS.json: the high in clay and the low with the baked Normal and AO in the same clay, same camera, ref_match light.
VIEWS.json: {name: [azimuth (0 front, 90 its left side), elevation, centre or null, width in metres or null]}; null is the whole body."""
import bpy, json, sys, math, numpy as np
from pathlib import Path
from mathutils import Vector as V
hp, hn, maps, out, table = sys.argv[sys.argv.index('--') + 1:]; ROOT = next(q for q in Path(out).resolve().parents if (q / 'Pipeline').is_dir()); sys.path.insert(0, str(ROOT / 'Pipeline/painting')); sys.path.insert(0, str(ROOT / 'Pipeline/render')); import bake_review_blender as R, blender_render_standard as standard
low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
with bpy.data.libraries.load(hp) as (s, d): d.objects = [hn]
high = d.objects[0]; sc = bpy.context.scene; sc.collection.objects.link(high); bpy.context.view_layer.update(); img = lambda k: bpy.data.images.load(f'{maps}_{k}.png'); n, a = (None, None) if maps == '-' else (img('Normal'), img('AO'))
for x in (n, a):
    if x: x.colorspace_settings.name = 'Non-Color'
low.data.materials.clear(); low.data.materials.append(R.clay('BakeClay', n, a)); high.data.materials.clear(); high.data.materials.append(R.clay('HighClay')); standard.apply(str(ROOT / 'Pipeline/render/Render-Comparison-Standard.json'), sc, preset='ref_match'); standard.use_gpu(sc)
sc.render.resolution_x = sc.render.resolution_y = 1024; cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.clip_end = 100
v = np.array([low.matrix_world @ V(c) for c in low.bound_box]); lo, hi = v.min(0), v.max(0); mid = (lo + hi) / 2; e = float((hi - lo).max()) * 1.1
W = {k: (az, el, mid if at is None else at, w or e) for k, (az, el, at, w) in json.loads(Path(table).read_text(encoding='utf-8')).items()}
for k, (az, el, at, w) in W.items():
    A, E = math.radians(az), math.radians(el); q = V((math.sin(A) * math.cos(E), -math.cos(A) * math.cos(E), math.sin(E))); cam.location = V(at) + q * 10; cam.rotation_euler = (-q).to_track_quat('-Z', 'Y').to_euler(); cam.data.ortho_scale = w
    for t, o in (('high', high), ('low', low)): high.hide_render, low.hide_render = o is not high, o is not low; sc.render.filepath = f'{out}/{k}-{t}.png'; bpy.ops.render.render(write_still=True)
