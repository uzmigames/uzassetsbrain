"""Blender side of the garment material-mask workflow. Background only; the source scene is never saved.

  blender -b scene.blend --python garment_blender_io.py -- extract --low-object NAME --out DIR
          [--lining-attribute LiningMask] [--normal-image NAME] [--high-object NAME]
          [--ao-resolution 2048] [--ao-samples 96] [--cage 0.006] [--max-ray 0.014]
      Writes low.npz (evaluated world-space mesh: co, lt, lv, uv, cn, lining), highnormal.npy
      (the high-to-low tangent normal already baked on this UV, OpenGL) and ao.npy (Cycles AO
      baked from the high). These feed garment_material_masks.py.

  blender -b scene.blend --python garment_blender_io.py -- preview --low-object NAME --out-prefix PATH
          --base PNG --rough PNG [--normal PNG | --normal-image NAME] [--height PNG --bump-distance 0.0015]
          [--views-json FILE] [--samples 40]
  blender -b scene.blend --python garment_blender_io.py -- preview --low-object NAME --out-prefix PATH --emit PNG
      Renders look-dev previews with the lights already in the scene, or a mask as flat emission.
      Views: JSON list of {name, center, direction, ortho_scale, resolution}; default is front/back/side
      from the bounding box. Height is a preview bump on top of the baked normal; the final normal
      comes from UzPainter.

  blender -b scene.blend --python garment_blender_io.py -- highrelief --high-object NAME --out FILE.npz [--iterations 120]
      World positions, normals and relief (offset from a Laplacian-smoothed copy along the normal) of the
      high, for book_material_masks.py features.

Distances are metres. Run with the working directory in _tmp/<agent>.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import mathutils
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'render'))
import gpu_turn  # noqa: E402


def use_gpu(scene):
    gpu_turn.queue()
    scene.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            scene.cycles.device = 'GPU'
    except Exception as exc:
        print("GPU unavailable:", exc)


def show_everything():
    def visit(layer_collection):
        layer_collection.exclude = False
        layer_collection.hide_viewport = False
        for child in layer_collection.children:
            visit(child)
    for collection in bpy.data.collections:
        collection.hide_render = False
        collection.hide_viewport = False
    visit(bpy.context.view_layer.layer_collection)


def extract(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    low = bpy.data.objects[a.low_object]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(low.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
    world = low.matrix_world
    mesh.calc_loop_triangles()
    nv = len(mesh.vertices)
    co = np.empty(nv * 3, np.float32)
    mesh.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    co = (np.array(world.to_3x3(), np.float64) @ co.T).T + np.array(world.translation)
    lt = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get('loops', lt)
    lv = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get('vertex_index', lv)
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers.active.data.foreach_get('uv', uv)
    cn = np.empty(len(mesh.loops) * 3, np.float32)
    mesh.corner_normals.foreach_get('vector', cn)
    normal_matrix = np.array(world.to_3x3().inverted().transposed(), np.float64)
    cn = (normal_matrix @ cn.reshape(-1, 3).T).T
    cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-12
    lining = np.zeros(nv, np.float32)
    attribute = mesh.attributes.get(a.lining_attribute)
    if attribute is not None and attribute.domain == 'POINT':
        attribute.data.foreach_get('value', lining)
    else:
        print(f"WARNING no POINT attribute '{a.lining_attribute}': the whole mesh is treated as outer cloth")
    np.savez(out / "low.npz", co=co.astype(np.float32), lt=lt.reshape(-1, 3), lv=lv, uv=uv.reshape(-1, 2), cn=cn.astype(np.float32), lining=lining)
    report = {"low": a.low_object, "vertices": nv, "triangles": int(len(lt) // 3), "uv_map": mesh.uv_layers.active.name,
              "lining_attribute": a.lining_attribute if attribute is not None else None,
              "bounds_min": co.min(0).round(5).tolist(), "bounds_max": co.max(0).round(5).tolist()}
    bpy.data.meshes.remove(mesh)
    if a.normal_image:
        image = bpy.data.images[a.normal_image]
        width, height = image.size
        pixels = np.empty(width * height * 4, np.float32)
        image.pixels.foreach_get(pixels)
        np.save(out / "highnormal.npy", pixels.reshape(height, width, 4)[..., :3])
        report["normal_image"] = {"name": a.normal_image, "size": [width, height], "colorspace": image.colorspace_settings.name}
    if a.high_object:
        high = bpy.data.objects[a.high_object]
        show_everything()
        for obj in scene.objects:
            if obj.type == 'MESH':
                obj.hide_render = obj not in (low, high)
        low.hide_set(False)
        high.hide_set(False)
        resolution = a.ao_resolution
        bake = bpy.data.images.new('garment_ao_bake', resolution, resolution, alpha=False, float_buffer=True)
        bake.colorspace_settings.name = 'Non-Color'
        for material in low.data.materials:
            node = material.node_tree.nodes.new('ShaderNodeTexImage')
            node.image = bake
            material.node_tree.nodes.active = node
        use_gpu(scene)
        scene.cycles.samples = a.ao_samples
        for obj in bpy.context.view_layer.objects:
            obj.select_set(False)
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        gpu_turn.bake(type='AO', use_selected_to_active=True, max_ray_distance=a.max_ray, cage_extrusion=a.cage, margin=8)
        pixels = np.empty(resolution * resolution * 4, np.float32)
        bake.pixels.foreach_get(pixels)
        ao = pixels.reshape(resolution, resolution, 4)[..., 0]
        np.save(out / "ao.npy", ao.astype(np.float16))
        report["ao"] = {"high": a.high_object, "resolution": resolution, "samples": a.ao_samples, "cage_m": a.cage, "max_ray_m": a.max_ray,
                        "mean": float(ao.mean())}
    (out / "extract_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("EXTRACT_DONE", json.dumps(report))


def default_views(obj):
    corners = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    lo = mathutils.Vector([min(c[i] for c in corners) for i in range(3)])
    hi = mathutils.Vector([max(c[i] for c in corners) for i in range(3)])
    center = ((lo + hi) / 2)[:]
    scale = (hi.z - lo.z) * 1.2
    return [{"name": "front", "center": center, "direction": [0.2, -1, 0], "ortho_scale": scale, "resolution": [1000, 1300]},
            {"name": "back", "center": center, "direction": [-0.2, 1, 0], "ortho_scale": scale, "resolution": [1000, 1300]},
            {"name": "side", "center": center, "direction": [1, -0.1, 0], "ortho_scale": scale, "resolution": [1000, 1300]}]


def preview(a):
    scene = bpy.context.scene
    low = bpy.data.objects[a.low_object]
    for obj in scene.objects:
        if obj.type == 'MESH':
            obj.hide_render = obj != low

    def load(path, colorspace):
        image = bpy.data.images.load(path, check_existing=False)
        image.colorspace_settings.name = colorspace
        return image

    material = bpy.data.materials.new('garment_preview')
    material.use_nodes = True
    tree = material.node_tree
    nodes, link = tree.nodes, tree.links.new
    nodes.clear()
    output = nodes.new('ShaderNodeOutputMaterial')

    def texture(image):
        node = nodes.new('ShaderNodeTexImage')
        node.image = image
        return node

    if a.emit:
        emission = nodes.new('ShaderNodeEmission')
        link(texture(load(a.emit, 'Non-Color')).outputs[0], emission.inputs[0])
        link(emission.outputs[0], output.inputs[0])
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'
    else:
        bsdf = nodes.new('ShaderNodeBsdfPrincipled')
        link(bsdf.outputs[0], output.inputs[0])
        link(texture(load(a.base, 'sRGB')).outputs[0], bsdf.inputs['Base Color'])
        link(texture(load(a.rough, 'Non-Color')).outputs[0], bsdf.inputs['Roughness'])
        bsdf.inputs['Metallic'].default_value = 0
        normal_out = None
        normal_image = load(a.normal, 'Non-Color') if a.normal else (bpy.data.images[a.normal_image] if a.normal_image else None)
        if normal_image is not None:
            normal_map = nodes.new('ShaderNodeNormalMap')
            link(texture(normal_image).outputs[0], normal_map.inputs['Color'])
            normal_out = normal_map.outputs[0]
        if a.height:
            bump = nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = 1.0
            bump.inputs['Distance'].default_value = a.bump_distance
            link(texture(load(a.height, 'Non-Color')).outputs[0], bump.inputs['Height'])
            if normal_out is not None:
                link(normal_out, bump.inputs['Normal'])
            normal_out = bump.outputs[0]
        if normal_out is not None:
            link(normal_out, bsdf.inputs['Normal'])
    low.data.materials.clear()
    low.data.materials.append(material)
    use_gpu(scene)
    scene.cycles.samples = 4 if a.emit else a.samples
    scene.cycles.use_denoising = True
    camera_data = bpy.data.cameras.new('garment_preview')
    camera_data.type = 'ORTHO'
    camera = bpy.data.objects.new('garment_preview', camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    views = json.loads(Path(a.views_json).read_text(encoding='utf-8')) if a.views_json else default_views(low)
    for view in views:
        direction = mathutils.Vector(view["direction"]).normalized()
        camera_data.ortho_scale = view["ortho_scale"]
        camera.location = mathutils.Vector(view["center"]) + direction * 5
        camera.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = view.get("resolution", [1000, 1300])
        scene.render.resolution_percentage = 100
        scene.render.filepath = f"{a.out_prefix}{view['name']}.png"
        bpy.ops.render.render(write_still=True)
    print("PREVIEW_DONE", json.dumps([v["name"] for v in views]))


def highrelief(a):
    high = bpy.data.objects[a.high_object]
    mesh = high.data
    n = len(mesh.vertices)
    M = np.array(high.matrix_world)
    co = np.empty(n * 3)
    mesh.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    no = np.empty(n * 3)
    mesh.vertices.foreach_get('normal', no)
    no = no.reshape(-1, 3) @ M[:3, :3].T
    no /= np.linalg.norm(no, axis=1, keepdims=True)
    ed = np.empty(len(mesh.edges) * 2, np.int64)
    mesh.edges.foreach_get('vertices', ed)
    ed = ed.reshape(-1, 2)
    deg = np.bincount(ed.ravel(), minlength=n).astype(float)
    s = co.copy()
    for _ in range(a.iterations):
        acc = np.stack([np.bincount(ed[:, 0], weights=s[ed[:, 1], k], minlength=n) + np.bincount(ed[:, 1], weights=s[ed[:, 0], k], minlength=n) for k in range(3)], 1)
        s = 0.5 * s + 0.5 * acc / deg[:, None]
    relief = ((co - s) * no).sum(1)
    np.savez(a.out, co=co.astype(np.float32), no=no.astype(np.float32), relief=relief.astype(np.float32))
    print("HIGHRELIEF_DONE", json.dumps({"vertices": n, "relief_mm_p5_p50_p95": np.percentile(relief * 1000, [5, 50, 95]).round(3).tolist()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--low-object", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--lining-attribute", default="LiningMask")
    e.add_argument("--normal-image")
    e.add_argument("--high-object")
    e.add_argument("--ao-resolution", type=int, default=2048)
    e.add_argument("--ao-samples", type=int, default=96)
    e.add_argument("--cage", type=float, default=0.006)
    e.add_argument("--max-ray", type=float, default=0.014)
    p = sub.add_parser("preview")
    p.add_argument("--low-object", required=True)
    p.add_argument("--out-prefix", required=True)
    p.add_argument("--emit")
    p.add_argument("--base")
    p.add_argument("--rough")
    p.add_argument("--normal")
    p.add_argument("--normal-image")
    p.add_argument("--height")
    p.add_argument("--bump-distance", type=float, default=0.0015)
    p.add_argument("--views-json")
    p.add_argument("--samples", type=int, default=40)
    h = sub.add_parser("highrelief")
    h.add_argument("--high-object", required=True)
    h.add_argument("--out", required=True)
    h.add_argument("--iterations", type=int, default=120)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.command == "preview" and not args.emit and not (args.base and args.rough):
        parser.error("preview needs --emit or both --base and --rough")
    {"extract": extract, "preview": preview, "highrelief": highrelief}[args.command](args)


if __name__ == "__main__":
    main()
