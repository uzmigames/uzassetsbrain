"""Extracts a fitted piece from an assembly into the piece's working file.

Usage: blender -b <Assembly>.blend --factory-startup --python retopo_extract_piece.py -- <object> <output.blend> [high_suffix] [body_object]
Reads the assembly (never saves it). Writes <output.blend> with High/Ref/Low collections:
  - <object>-High-<suffix>: evaluated mesh (shape keys and modifiers applied) in world space
  - <body>-Ref: body in world space, reference/occlusion only (default 00-Corpo)
Records the "extract" section in the report.json of the output folder.
"""
import bpy, json, sys
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
from pathlib import Path


def update_report(section, data):
    """Writes/updates one section of the piece's single report.json (the .blend's folder)."""
    p = Path(bpy.data.filepath).parent / 'report.json'
    r = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    r[section] = data
    p.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding='utf-8')

args = sys.argv[sys.argv.index('--') + 1:]
PIECE, OUT_BLEND = args[0], Path(args[1])
SUFFIX = args[2] if len(args) > 2 else 'fit'
BODY = args[3] if len(args) > 3 else '00-Corpo'
SRC = Path(bpy.data.filepath)
OUT = OUT_BLEND.parent
OUT.mkdir(parents=True, exist_ok=True)

# Hidden objects are not evaluated: their matrix_world stays stale (identity in Assembly-v6 for the hidden belt/sash,
# measured 07/10). Unhide the two sources in this in-memory session and update the view layer before copying.
for name in (PIECE, BODY):
    o = bpy.data.objects[name]
    o.hide_set(False); o.hide_viewport = False
bpy.context.view_layer.update()
for name in (PIECE, BODY):
    o = bpy.data.objects[name]
    if o.parent is None and not all(abs(a - b) < 1e-6 for ra, rb in zip(o.matrix_world, o.matrix_basis) for a, b in zip(ra, rb)):
        raise SystemExit(f'{name}: matrix_world differs from matrix_basis after the update; check parenting/constraints')

dg = bpy.context.evaluated_depsgraph_get()
report = {'source': str(SRC), 'objects': {}}


def world_copy(name, new_name):
    src = bpy.data.objects[name]
    ev = src.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=False, depsgraph=dg)
    me.transform(src.matrix_world)
    me.name = new_name
    ob = bpy.data.objects.new(new_name, me)
    report['objects'][new_name] = {
        'from': name,
        'matrix_world_source': [list(r) for r in src.matrix_world],
        'shape_keys_source': {k.name: k.value for k in src.data.shape_keys.key_blocks} if src.data.shape_keys else {},
        'verts': len(me.vertices), 'tris': sum(len(p.vertices) - 2 for p in me.polygons),
    }
    return ob


high = world_copy(PIECE, f'{PIECE}-High-{SUFFIX}')
body = world_copy(BODY, f'{BODY}-Ref')

# New clean scene holding only the two copies.
scene = bpy.data.scenes.new(f'Retopo {PIECE}')
for name in ('High', 'Ref', 'Low'):
    scene.collection.children.link(bpy.data.collections.new(name))
scene.collection.children['High'].objects.link(high)
scene.collection.children['Ref'].objects.link(body)
bpy.context.window.scene = scene
for s in list(bpy.data.scenes):
    if s != scene:
        bpy.data.scenes.remove(s)
bpy.data.orphans_purge(do_recursive=True)

bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), copy=False)
update_report('extract', report)
print('EXTRACT_OK', json.dumps({k: (v['verts'], v['tris']) for k, v in report['objects'].items()}))
