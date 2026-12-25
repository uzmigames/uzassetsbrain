"""Inside Blender (headless, --factory-startup): load the MetaHuman base from its Body and Head FBX exports, bring it
to metres with identity transforms under one armature with a weightless `root` bone, split the head into Head, Eyes,
Teeth and the hidden parts, measure the bind pose and render the rest pose. Launched by Pipeline/engine/ue_metahuman_base.py:
  blender -b --factory-startup --python Pipeline/engine/base_probe_blender.py -- --fbx-body BODY.fbx --fbx-head HEAD.fbx --out DIR --name MH_Base
Measured on the default MetaHuman, Unreal 5.8.3: each FBX imports as an Empty (the file node, scale 0.01)
-> Armature `root` (Blender turns the UE root joint into the armature object; bones start at `pelvis`) -> one mesh.
Body: 341 bones, one material; Head: 874 bones (843 FACIAL_*), materials Head, Teeth, two Eyes and five M_Hide parts
(eyelashes, eye shells, saliva, cartilage). The head's skeleton is the body's plus the facial bones, so it is the one
armature kept; the body mesh binds to it by bone names.
Writes DIR/<name>.blend, DIR/probe.json (units, bones with world head positions, objects with weight coverage, bbox,
facing axis) and DIR/rest-pose-{front,back,side}.png: orthographic clay views, portrait 1536 x 2048, the body filling
92 % of the height. Never saves anything else.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PART_NAMES = (('eyelash', 'Eyelashes'), ('eyeshell', 'EyeShell'), ('eyeedge', 'EyeShell'), ('eye_edge', 'EyeShell'),
              ('saliva', 'Saliva'), ('cartilage', 'Cartilage'), ('teeth', 'Teeth'), ('tooth', 'Teeth'), ('eye', 'Eyes'),
              ('head', 'Head'), ('face', 'Head'), ('body', 'Body'), ('skin', 'Body'), ('hide', 'Hidden'))
SKIN = ('Body', 'Head')
FRAME_FILL = 0.92
RESOLUTION = (1536, 2048)
ROOT_LENGTH = 0.05


def part_name(material):
    """The pipeline's part for a MetaHuman material: eyes and teeth are their own meshes (character construction standard)."""
    key = (material or '').lower()
    for needle, name in PART_NAMES:
        if needle in key:
            return name
    return material or 'Part'


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--fbx-body', required=True)
    parser.add_argument('--fbx-head', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', default='MH_Base')
    parser.add_argument('--no-weld', action='store_true', help='keep the FBX split vertices (the low_uv route welds after its UV chain)')
    return parser.parse_args(argv)


def select_only(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0] if objects else None


def import_fbx(path):
    """Import one UE FBX; return (armature, meshes, empties) of that import."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, use_custom_normals=True)
    new = [o for o in bpy.context.scene.objects if o not in before]
    armature = next(o for o in new if o.type == 'ARMATURE')
    return armature, [o for o in new if o.type == 'MESH'], [o for o in new if o.type == 'EMPTY']


def flatten(objects):
    """Clear every parent keeping the world transform, then apply location, rotation and scale: metres, identity."""
    select_only(objects)
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    for o in objects:
        select_only([o])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.view_layer.update()


def add_root(armature):
    """The UE `root` bone Blender folded into the object: weightless, at the origin, pointing +Y with roll 0
    (Docs/Lessons/export-skeletal-fbx-root-scale.md), parent of pelvis."""
    select_only([armature])
    bpy.ops.object.mode_set(mode='EDIT')
    bones = armature.data.edit_bones
    root = bones.new('root')
    root.head, root.tail, root.roll = Vector((0, 0, 0)), Vector((0, ROOT_LENGTH, 0)), 0.0
    root.use_deform = False
    for b in bones:
        if b.parent is None and b.name != 'root':
            b.parent = root
    bpy.ops.object.mode_set(mode='OBJECT')


def merge_facial_bones(body_arm, head_arm):
    """The head export's skeleton is spine, clavicles, upper arms, neck plus the facial bones, not the whole body: keep
    the body armature and bring in only the bones it lacks, re-parented by name (FACIAL_C_FacialRoot under head)."""
    body_names = {b.name for b in body_arm.data.bones}
    select_only([head_arm])
    bpy.ops.object.mode_set(mode='EDIT')
    parents = {b.name: b.parent.name for b in head_arm.data.edit_bones if b.parent}
    for b in [b for b in head_arm.data.edit_bones if b.name in body_names]:
        head_arm.data.edit_bones.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    added = [b.name for b in head_arm.data.bones]
    select_only([body_arm, head_arm])
    bpy.context.view_layer.objects.active = body_arm
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode='EDIT')
    bones = body_arm.data.edit_bones
    for name in added:
        if name in bones and bones[name].parent is None and parents.get(name) in bones:
            bones[name].parent = bones[parents[name]]
    bpy.ops.object.mode_set(mode='OBJECT')
    return added


def split_by_material(mesh):
    select_only([mesh])
    if len(mesh.data.materials) > 1:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='MATERIAL')
        bpy.ops.object.mode_set(mode='OBJECT')
    return [o for o in bpy.context.selected_objects if o.type == 'MESH']


def name_parts(meshes):
    """Rename by material; parts of the same name (two eyes) are joined; hidden MetaHuman parts stay as Hidden_N."""
    merged, hidden = {}, 0
    for o in meshes:
        used = {p.material_index for p in o.data.polygons}
        material = next((o.data.materials[i].name for i in sorted(used) if i < len(o.data.materials) and o.data.materials[i]), '')
        name = part_name(material)
        if name == 'Hidden':
            hidden += 1
            name = f'Hidden_{hidden}'
        if name in merged:
            select_only([merged[name], o])
            bpy.context.view_layer.objects.active = merged[name]
            bpy.ops.object.join()
        else:
            merged[name] = o
            o.name = name
            o.data.name = name
    return merged


def weld(parts, distance=1e-4):
    """Unreal's FBX export splits vertices along UV seams (measured: body 1,879 and head 1,322 duplicates), which
    leaves open borders, shading seams and false crossings in the gates. Merge the duplicates that sit on open
    borders only (seam splits); coincident vertices of distinct surfaces (lip corners, lid layers) stay apart, so no
    bow-tie vertex is made. Custom normals stay per corner."""
    import bmesh
    merged = {}
    for name, ob in parts.items():
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        before = len(bm.verts)
        border = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
        bmesh.ops.remove_doubles(bm, verts=border, dist=distance)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        merged[name] = before - len(ob.data.vertices)
    return merged


def weight_coverage(mesh):
    weighted = sum(1 for v in mesh.data.vertices if any(g.weight > 0.0 for g in v.groups))
    return weighted / max(1, len(mesh.data.vertices))


def bbox(objects):
    points = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    return lo, hi


def facing(skin, lo, hi):
    """Sign of the Y direction the body faces. A standing biped's feet reach forward of its shins: the sign of the
    feet band's mean y against the shins band's, which does not depend on hair or on the nose beating the occiput.
    Fallback (no feet): the frontmost point of the top quarter at |x| < 3 cm."""
    height = hi.z - lo.z
    feet, shins, best = [], [], None
    for o in skin:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            if w.z < lo.z + 0.07 * height:
                feet.append(w.y)
            elif w.z < lo.z + 0.30 * height:
                shins.append(w.y)
            if w.z > hi.z - 0.25 * height and abs(w.x) < 0.03 and (best is None or abs(w.y) > abs(best.y)):
                best = w
    if len(feet) > 50 and len(shins) > 50:
        return 1 if (sum(feet) / len(feet)) > (sum(shins) / len(shins)) else -1
    return (1 if best.y > 0 else -1) if best is not None else -1


def render_views(out, lo, hi, front_sign):
    """Front = the camera on the side the face points to; back opposite; side from +X. The camera looks down its -Z."""
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (0.62, 0.60, 0.58)
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    if scene.world is None:
        scene.world = bpy.data.worlds.new('World')
    scene.world.color = (0.72, 0.72, 0.73)
    centre = (lo + hi) / 2
    camera_data = bpy.data.cameras.new('RestCam')
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = (hi.z - lo.z) / FRAME_FILL
    camera_data.clip_end = 100
    camera = bpy.data.objects.new('RestCam', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    distance = 10.0
    looking_plus_y, looking_minus_y = (math.pi / 2, 0, 0), (math.pi / 2, 0, math.pi)
    views = {'front': ((0, front_sign * distance, centre.z), looking_minus_y if front_sign > 0 else looking_plus_y),
             'back': ((0, -front_sign * distance, centre.z), looking_plus_y if front_sign > 0 else looking_minus_y),
             'side': ((distance, 0, centre.z), (math.pi / 2, 0, math.pi / 2))}
    files = {}
    for view, (location, rotation) in views.items():
        camera.location = location
        camera.rotation_euler = rotation
        path = out / f'rest-pose-{view}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        files[view] = str(path)
    return files


def main():
    a = args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    head_arm, head_meshes, head_empties = import_fbx(a.fbx_head)
    body_arm, body_meshes, body_empties = import_fbx(a.fbx_body)
    import_scale = [round(s, 4) for s in body_arm.matrix_world.to_scale()]
    meshes = head_meshes + body_meshes
    flatten(meshes + [body_arm, head_arm])
    select_only(head_empties + body_empties)
    bpy.ops.object.delete()
    armature = body_arm                                   # the whole body; the facial bones are merged in
    facial = merge_facial_bones(body_arm, head_arm)
    for o in meshes:
        for m in o.modifiers:
            if m.type == 'ARMATURE':
                m.object = armature
    add_root(armature)
    armature.name = a.name
    armature.data.name = a.name
    for o in meshes:
        o.parent = armature
        o.matrix_parent_inverse.identity()
    split = []
    for o in meshes:
        split += split_by_material(o)
    parts = name_parts(split)
    welded = {} if a.no_weld else weld(parts)
    bpy.context.view_layer.update()
    skin = [parts[n] for n in SKIN if n in parts]
    lo, hi = bbox(list(parts.values()))
    front_sign = facing(skin or list(parts.values()), lo, hi)
    bones = {b.name: {'head': [round(c, 4) for c in (armature.matrix_world @ b.head_local)],
                      'tail': [round(c, 4) for c in (armature.matrix_world @ b.tail_local)], 'parent': b.parent.name if b.parent else None,
                      'deform': b.use_deform}
             for b in armature.data.bones}
    objects = {name: {'material': next((m.name for m in o.data.materials if m), ''), 'vertices': len(o.data.vertices),
                      'triangles': sum(len(p.vertices) - 2 for p in o.data.polygons), 'uv_layers': [u.name for u in o.data.uv_layers],
                      'weight_coverage': round(weight_coverage(o), 4), 'vertex_groups': len(o.vertex_groups),
                      'armature_modifier': any(m.type == 'ARMATURE' and m.object == armature for m in o.modifiers),
                      'world_scale': [round(s, 4) for s in o.matrix_world.to_scale()]}
               for name, o in parts.items()}
    renders = render_views(out, lo, hi, front_sign)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f'{a.name}.blend'), compress=True)
    identity = all(abs(armature.matrix_world[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4))
    probe = {'fbx_body': a.fbx_body, 'fbx_head': a.fbx_head, 'import_scale': import_scale, 'armature': a.name,
             'armature_identity': identity and armature.parent is None, 'bone_count': len(bones),
             'facial_bones': sum(1 for b in bones if b.startswith('FACIAL')), 'merged_from_head': len(facial),
             'welded_duplicate_vertices': welded, 'bones': bones, 'objects': objects,
             'bbox_m': {'min': [round(c, 4) for c in lo], 'max': [round(c, 4) for c in hi]},
             'height_m': round(hi.z - lo.z, 4), 'front_axis': f'{"+" if front_sign > 0 else "-"}Y',
             'renders': renders, 'blend': str(out / f'{a.name}.blend')}
    (out / 'probe.json').write_text(json.dumps(probe, indent=1), encoding='utf8')
    print('PROBE', json.dumps({k: probe[k] for k in ('height_m', 'bone_count', 'facial_bones', 'front_axis', 'armature_identity')}),
          'objects', {k: v['triangles'] for k, v in objects.items()})


main()
