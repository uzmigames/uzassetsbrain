"""Export a posed composition as a static GLB for the review: every visible mesh evaluated in the current pose (armature
applied, bone-parented items at their world transform), textures capped at MAXPX. The source .blend is only read.
blender -b POSED.blend --python export_pose_glb.py -- OUT.glb [MAXPX]"""
import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]; out = a[0]; maxpx = int(a[1]) if len(a) > 1 else 2048
sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
src = [o for o in sc.objects if o.type == "MESH" and o.name in bpy.context.view_layer.objects and not o.hide_render and not o.hide_get()
       and not o.name.startswith("WGT-")]   # Rigify widgets are not geometry
new = []
for o in src:
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob = bpy.data.objects.new(o.name + "_posed", me); ob.matrix_world = o.matrix_world.copy(); sc.collection.objects.link(ob); new.append(ob)
sc.view_settings.view_transform = "Standard"   # a scaled image is re-encoded through the view transform; AgX bends normal maps
sizes = []
for im in bpy.data.images:
    if im.size[0] > maxpx: im.scale(maxpx, maxpx * im.size[1] // im.size[0])
    sizes.append((im.name, tuple(im.size)))
print("IMAGES", sizes)
for o in sc.objects: o.select_set(o in new)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_skins=False, export_animations=False,
                          export_image_format="JPEG", export_image_quality=90)   # preview: 16-bit PNG made 313 MB
print("POSE_GLB", out, len(new), [o.name for o in new])
