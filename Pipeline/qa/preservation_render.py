"""Fixed-camera deviation and high/low silhouette diagnostics; private scene only."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np



def boundary_offset(high, low, mm_per_pixel):
    """Mean silhouette offset: the differing pixels over the high mask's perimeter (pixels with a 4-neighbour outside),
    in mm. Unlike difference/union it does not grow as a region gets smaller: the full-body rule of 0.06
    difference/union measured 3.79-3.89 mm on the clothed humanoid, while a head-and-hands region with the same
    millimetres of deviation reads 0.09-0.12."""
    import numpy as np
    inner = high.copy()
    inner[1:] &= high[:-1]
    inner[:-1] &= high[1:]
    inner[:, 1:] &= high[:, :-1]
    inner[:, :-1] &= high[:, 1:]
    perimeter = int((high & ~inner).sum())
    differing = int((high ^ low).sum())
    return dict(perimeter_pixels=perimeter, mean_offset_mm=float(differing/max(perimeter, 1)*mm_per_pixel))

def render_review(spec, high, low, deviation, output, root):
    import bpy
    from mathutils import Matrix, Vector
    scene = bpy.context.scene
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = spec['review']['diagnostic_samples']
    scene.cycles.use_denoising = False
    scene.cycles.seed = 0
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = spec['review']['threads']
    scene.render.resolution_x, scene.render.resolution_y = spec['review']['resolution']
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.world = bpy.data.worlds.new('A0 diagnostic world')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = 0

    def material(name, color=None, attribute=False):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        out = nodes.new('ShaderNodeOutputMaterial')
        emission = nodes.new('ShaderNodeEmission')
        if attribute:
            attr = nodes.new('ShaderNodeVertexColor')
            attr.layer_name = 'deviation'
            mat.node_tree.links.new(attr.outputs['Color'], emission.inputs['Color'])
        else:
            emission.inputs['Color'].default_value = color
        mat.node_tree.links.new(emission.outputs[0], out.inputs['Surface'])
        return mat

    white = material('A0 silhouette', (1, 1, 1, 1))
    heat = material('A0 deviation', attribute=True)
    objects = {}
    for label, mesh in [('high', high), ('low', low)]:
        me = bpy.data.meshes.new('A0 '+label)
        me.from_pydata((mesh['vertices']/1000).tolist(), [], mesh['triangles'].tolist())
        me.update()
        ob = bpy.data.objects.new(me.name, me)
        scene.collection.objects.link(ob)
        me.materials.append(white)
        objects[label] = ob
    # Fixed linear ramp: blue / cyan / yellow / red, clamped at spec limit.
    ramp = np.array([[.025, .12, .8], [0, .65, .65], [1, .72, .025], [.9, .015, .01]])
    value = np.clip(deviation/spec['review']['color_max_mm'], 0, 1)*3
    interval = np.minimum(value.astype(int), 2)
    fraction = (value-interval)[:, None]
    rgb = ramp[interval]*(1-fraction)+ramp[interval+1]*fraction
    colors = np.repeat(np.column_stack((rgb, np.ones(len(rgb)))), 3, axis=0).astype(np.float32)
    attr = objects['low'].data.color_attributes.new(name='deviation', type='FLOAT_COLOR', domain='CORNER')
    attr.data.foreach_set('color', colors.ravel())
    camera = bpy.data.objects.new('A0 camera', bpy.data.cameras.new('A0 camera'))
    scene.collection.objects.link(camera)
    camera.data.type = 'ORTHO'
    camera.data.lens = 50
    camera.data.clip_start = .001
    camera.data.clip_end = 1000
    scene.camera = camera
    views = list(spec['review']['views'])
    ref_record = None
    if spec.get('ref_views'):
        ref = spec['ref_views']
        path = (root/ref['file']).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != ref['sha256']:
            raise ValueError('ref-views.json changed after spec freeze')
        entry = json.loads(raw)['views'][ref['key']]
        x, y, z = entry['dir']
        ux, uy, uz = entry['up']
        view = dict(id='reference', direction=[x, -z, y], up=[ux, -uz, uy], roll_degrees=entry['roll'],
                    target_mm=spec['review']['reference_target_mm'],
                    ortho_scale_mm=spec['review']['reference_ortho_scale_mm'])
        views.append(view)
        ref_record = dict(file=str(path), sha256=digest, key=ref['key'], source_entry=entry,
                          measured=entry['medida'], framing='fixed spec target and orthographic scale shared by high and low; no image-landmark fit performed')
    result = dict(images=[], silhouettes=[], ref_view=ref_record, cameras=[],
                  deviation_color_max_mm=spec['review']['color_max_mm'],
                  deviation_quantity='maximum of low-to-high vertex and declared interior samples per triangle',
                  diagnostic_pass='unlit emission, Standard sRGB, zero exposure; colors are measurements, not painted material',
                  artistic_status='pending_independent_reference_review')

    def render(path):
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        result['images'].append(str(path))

    def alpha(path):
        image = bpy.data.images.load(str(path), check_existing=False)
        pixels = np.empty(image.size[0]*image.size[1]*4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        a = pixels.reshape(image.size[1], image.size[0], 4)[:, :, 3] >= .5
        bpy.data.images.remove(image)
        return a

    for view in views:
        direction = Vector(view['direction']).normalized()
        right = Vector(view['up']).cross(direction).normalized()
        up = direction.cross(right).normalized()
        basis = Matrix((right, up, direction)).transposed().to_4x4()
        roll = Matrix.Rotation(math.radians(view.get('roll_degrees', 0)), 4, 'Z')
        target = Vector(view['target_mm'])/1000
        basis.translation = target+direction*10
        camera.matrix_world = basis @ roll
        camera.data.ortho_scale = view['ortho_scale_mm']/1000
        result['cameras'].append(dict(**view, camera_matrix_world=[list(row) for row in camera.matrix_world],
                                     resolution=list(spec['review']['resolution'])))
        masks = {}
        for label in ('high', 'low'):
            for name, ob in objects.items():
                ob.hide_render = name != label
            objects[label].data.materials[0] = white
            path = output/(view['id']+'-'+label+'-silhouette.png')
            render(path)
            masks[label] = alpha(path)
        union = masks['high'] | masks['low']
        difference = masks['high'] ^ masks['low']
        if not union.any() or not masks['high'].any() or not masks['low'].any():
            raise ValueError('Empty silhouette: invalid camera/source')
        border = np.concatenate((union[0], union[-1], union[:, 0], union[:, -1]))
        if border.any():
            raise ValueError(f"Clipped inspection camera: {view['id']}")
        offset = boundary_offset(masks['high'], masks['low'], view['ortho_scale_mm']/max(spec['review']['resolution']))
        result['silhouettes'].append(dict(id=view['id'], high_pixels=int(masks['high'].sum()),
                                          low_pixels=int(masks['low'].sum()), union_pixels=int(union.sum()),
                                          differing_pixels=int(difference.sum()),
                                          difference_over_union=float(difference.sum()/union.sum()), **offset,
                                          iou=float((masks['high'] & masks['low']).sum()/union.sum())))
        overlay = np.zeros((*union.shape, 4), dtype=np.float32)
        overlay[:, :, 3] = 1
        overlay[:, :, :3] = [.055, .065, .08]
        overlay[masks['high'] & masks['low'], :3] = [.38, .38, .38]
        overlay[masks['high'] & ~masks['low'], :3] = [0, .75, 1]
        overlay[masks['low'] & ~masks['high'], :3] = [1, .08, .02]
        im = bpy.data.images.new('A0 silhouette overlay', width=union.shape[1], height=union.shape[0], alpha=True)
        im.pixels.foreach_set(overlay.ravel())
        path = output/(view['id']+'-silhouette-overlay.png')
        im.filepath_raw = str(path)
        im.file_format = 'PNG'
        im.save()
        bpy.data.images.remove(im)
        result['images'].append(str(path))
        objects['low'].data.materials[0] = heat
        render(output/(view['id']+'-low-deviation.png'))

    # One actual ref_match clay pair accompanies diagnostic passes. No per-piece light tuning.
    if spec['review'].get('ref_match_clay', False):
        sys.path.insert(0, str(root/'Pipeline/render'))
        import blender_render_standard as standard
        standard_path = root/'Pipeline/render/Render-Comparison-Standard.json'
        standard.apply(str(standard_path), scene, preset='ref_match')
        scene.render.threads_mode = 'FIXED'
        scene.render.threads = spec['review']['threads']
        clay = bpy.data.materials.new('A0 reference clay')
        clay.use_nodes = True
        shader = clay.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (.3, .3, .3, 1)
        shader.inputs['Roughness'].default_value = .7
        for label in ('high', 'low'):
            for name, ob in objects.items():
                ob.hide_render = name != label
            objects[label].data.materials[0] = clay
            render(output/('reference-'+label+'-ref_match-clay.png'))
        result['ref_match_clay'] = dict(preset='ref_match', standard_sha256=hashlib.sha256(standard_path.read_bytes()).hexdigest(),
                                        samples=scene.cycles.samples,
                                        resolution=[scene.render.resolution_x, scene.render.resolution_y])
    return result
