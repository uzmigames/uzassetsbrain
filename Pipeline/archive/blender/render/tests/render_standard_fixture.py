"""Inside Blender: the comparison light on a small scene. Arguments after --: the config to apply, the picture to write."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import blender_render_standard as standard  # noqa: E402

config, picture = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=4, rotation=(1.5707963, 0, 0))
card = bpy.data.materials.new('Card')
card.use_nodes = True
shader = next(n for n in card.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
shader.inputs['Base Color'].default_value = (0.18, 0.18, 0.18, 1)
bpy.context.object.data.materials.append(card)
camera = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
camera.location, camera.rotation_euler = (0, -5, 0), (1.5707963, 0, 0)
scene.collection.objects.link(camera)
scene.camera = camera
evidence = standard.apply(config, scene)
scene.render.resolution_x = scene.render.resolution_y = 16
scene.cycles.samples = 4
scene.render.filepath = picture
with standard.base_color_diagnostic(scene):
    bpy.ops.render.render(write_still=True)
print('EVIDENCE ' + json.dumps(evidence))
