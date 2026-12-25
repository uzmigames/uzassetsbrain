"""Render an exported pose GLB for its review: the reference camera view plus front, 3/4, side, back.

  blender -b --factory-startup --python Pipeline/rig/render_pose_views.py -- POSE.glb OUTDIR [CAMERA.json] [samples]

Every reviewer judges the same exported candidate, so the views come from the GLB, not from the producer's working blend.
CAMERA.json is the camera fitted to the reference (matrix_world, ORTHO with ortho_scale or PERSP with lens_mm/sensor_width_mm,
resolution "res" or "resolution"); it renders ref.png at the reference framing. The four orbit views are orthographic, 2.25 m
tall, aimed at 0.98 m. Light and colour: Render-Comparison-Standard.json -> ref_match (the same preset as every piece).
"""
import bpy, json, os, sys
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index("--") + 1:]
glb, out = os.path.abspath(a[0]), os.path.abspath(a[1]); cam_json = a[2] if len(a) > 2 and a[2].endswith(".json") else None
spp = int(a[-1]) if a[-1].isdigit() else 32; os.makedirs(out, exist_ok=True)
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")).replace("\\", "/") + "/"
sys.path.insert(0, ROOT + "Pipeline/render"); import blender_render_standard as RS

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=glb)
sc = bpy.context.scene; RS.apply(ROOT + "Pipeline/render/Render-Comparison-Standard.json", sc, preset="ref_match")
sc.cycles.samples = spp; sc.cycles.device = "CPU"


def shoot(name, cam, res):
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.filepath = os.path.join(out, name + ".png"); bpy.ops.render.render(write_still=True)


if cam_json:
    d = json.load(open(cam_json)); c = bpy.data.objects.new("ref", bpy.data.cameras.new("ref")); sc.collection.objects.link(c)
    c.matrix_world = Matrix(d["matrix_world"]); c.data.clip_end = 30
    if d.get("type", "ORTHO") == "ORTHO": c.data.type = "ORTHO"; c.data.ortho_scale = d["ortho_scale"]
    else: c.data.lens = d["lens_mm"]; c.data.sensor_width = d.get("sensor_width_mm", 36.0); c.data.sensor_fit = d.get("sensor_fit", "AUTO")
    sh = d.get("shift", [0, 0]); c.data.shift_x, c.data.shift_y = sh
    shoot("ref", c, d.get("res") or d.get("resolution"))
for name, v in (("front", (0, -1, 0.05)), ("three-quarter", (0.62, -0.78, 0.08)), ("side", (1, 0, 0.05)), ("back", (0, 1, 0.05))):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(c); dv = Vector(v).normalized()
    c.location = Vector((0, 0, 0.98)) + dv * 6; c.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    c.data.type = "ORTHO"; c.data.ortho_scale = 2.25; c.data.clip_end = 30
    shoot(name, c, (768, 1152))
print("POSE_VIEWS_DONE", out)
