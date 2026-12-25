"""Import regional sources as rigid candidates; no full-body normalization or fitting deformation."""
import argparse
import json
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).parent))
from regional_frames import hand_frame, placement, yaw_points, projected_bounds
sys.path.insert(0, str(Path(__file__).parents[1] / 'render'))
import blender_render_standard as standard


def points(ob):
    return np.asarray([ob.matrix_world @ v.co for v in ob.data.vertices], float)


def imported(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    added = set(bpy.data.objects) - before
    added_names = {o.name for o in added}
    meshes = [o for o in added if o.type == 'MESH']
    if not meshes:
        raise ValueError('source contains no mesh: ' + str(path))
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = name
    ob.data.materials.clear()
    mat = bpy.data.materials.get('RegionalClay') or bpy.data.materials.new('RegionalClay')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (.32, .32, .32, 1)
    bsdf.inputs['Roughness'].default_value = .65
    ob.data.materials.append(mat)
    for face in ob.data.polygons:
        face.use_smooth = True
    for o in list(bpy.data.objects):
        if o != ob and o.name in added_names:
            bpy.data.objects.remove(o, do_unlink=True)
    return ob


def render(ob, frame, direction, path, framing=None):
    scene = bpy.context.scene
    for other in scene.objects:
        if other.type == 'MESH':
            other.hide_render = other != ob
    v = points(ob)
    centre = Vector((v.min(0)+v.max(0))/2)
    camera = scene.camera
    d = Vector(frame @ np.asarray(direction, float))
    up = Vector(frame[:, 2])
    camera.location = centre + d * 3
    forward = (centre-camera.location).normalized()
    right = forward.cross(up).normalized()
    actual_up = right.cross(forward).normalized()
    camera.rotation_euler = Matrix((right, actual_up, -forward)).transposed().to_euler()
    midpoint, span = projected_bounds(v, centre, right, actual_up)
    camera.location += right*float(midpoint[0])+actual_up*float(midpoint[1])
    standard.apply(Path(__file__).parents[1]/'render'/'Render-Comparison-Standard.json', scene, preset='ref_match')
    standard.use_gpu(scene)
    aspect = 1.0
    fill = .90
    if framing:
        width,height = framing['size']
        x0,y0,x1,y1 = framing['bbox']
        aspect = width/height
        fill = (y1-y0)/height
        scene.render.resolution_x = round(1200*min(1,aspect))
        scene.render.resolution_y = round(1200*min(1,1/aspect))
    vertical = max(span[1]/fill, span[0]/(.95*aspect))
    camera.data.ortho_scale = vertical*max(1,aspect)
    if framing:
        offset_x = ((x0+x1)/2/width-.5)*vertical*aspect
        offset_y = (.5-(y0+y1)/2/height)*vertical
        camera.location -= right*offset_x+actual_up*offset_y
    projected = np.column_stack(((v-np.asarray(camera.location))@np.asarray(right)/(vertical*aspect)+.5,
                                 (v-np.asarray(camera.location))@np.asarray(actual_up)/vertical+.5))
    bounds = {'min':projected.min(0).tolist(),'max':projected.max(0).tolist()}
    if projected.min() < 0 or projected.max() > 1:
        raise ValueError('regional review camera clips geometry: '+str(bounds))
    scene.render.filepath = str(path)
    print('REGIONAL render '+str(path), flush=True)
    bpy.ops.render.render(write_still=True)
    return bounds


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--spec', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--no-render', action='store_true', help='offline transform pilot only; no production pass')
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(Path(a.spec).read_text())
    out = Path(a.out).resolve()
    (out/'high').mkdir(parents=True, exist_ok=True)
    (out/'review').mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=spec['base'])
    bpy.context.preferences.filepaths.save_version = 0
    arm, = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    joints = {b.name: list(arm.matrix_world@b.head_local) for b in arm.data.bones}
    tails = {b.name: list(arm.matrix_world@b.tail_local) for b in arm.data.bones}
    symmetry = {}
    for prefix in ('hand','index_01','pinky_01','middle_03'):
        left = np.asarray(joints[prefix+'_l']) * [-1,1,1]
        symmetry[prefix] = float(np.linalg.norm(left-np.asarray(joints[prefix+'_r'])))
    if max(symmetry.values()) > .005:
        raise ValueError('donor sagittal reflection differs by >5 mm: '+str(symmetry))
    origin, hand_axes = hand_frame(joints, tails)
    body = bpy.data.objects['Body']
    left_ids = [v.index for v in body.data.vertices if any(body.vertex_groups[g.group].name.endswith('_l') and g.weight > .05 for g in v.groups)]
    if not left_ids:
        raise ValueError('regional base has no left-hand vertices')
    targets = {'head': points(bpy.data.objects['Head']), 'hand-left': points(body)[left_ids]}
    donor_part_counts = {name:len(bpy.data.objects[name].data.vertices) for name in ('Eyes','Teeth') if name in bpy.data.objects}
    frames = {'head': (np.zeros(3), np.eye(3)), 'hand-left': (origin, hand_axes)}
    for ob in list(bpy.data.objects):
        if ob.type != 'ARMATURE':
            bpy.data.objects.remove(ob, do_unlink=True)
    camera = bpy.data.objects.new('RegionalReview', bpy.data.cameras.new('RegionalReview'))
    bpy.context.scene.collection.objects.link(camera)
    camera.data.type = 'ORTHO'
    bpy.context.scene.camera = camera
    report = {'status':'pending', 'base':spec['base'], 'render_preset':'ref_match', 'regions':{},
              'authoring_source_scope':{'separate_eye_teeth_donor_vertices':donor_part_counts,
                  'eye_teeth_donor_preserved_at':spec['base'], 'eye_teeth_in_high_scene':False,
                  'nails':'Generated high may contain fused nail relief; separate nail authoring not completed.',
                  'surface_quality':'Geometry, anatomical detail and pose await independent review; no paint or shader detail accepted.'},
              'sagittal_joint_error_m':symmetry,
              'limitations':['Initial rigid placement uses regional longitudinal extent, not anatomical correspondence.',
                             'Generated forward axis must be visually verified against source; no automatic nose guess.',
                             'No skinning or finger pose transfer performed; downstream full-body conform is not supported.',
                             'Eyes, teeth and nails still require separate authoring sources.']}
    obs = {}
    for region, job in spec['jobs'].items():
        ob = imported(job['glb'], 'High_' + region.replace('-', '_'))
        print('REGIONAL imported '+region, flush=True)
        origin, frame = frames[region]
        source = points(ob)
        yaw = spec.get('hand_yaw_deg',0) if region == 'hand-left' else 0
        source = yaw_points(source,yaw)
        transformed, fit = placement(source, targets[region], origin, frame)
        fit['source_yaw_degrees_z'] = yaw
        ob.data.vertices.foreach_set('co', transformed.ravel())
        ob.data.update()
        obs[region] = ob
        report['regions'][region] = {'fit':fit, 'vertices':len(ob.data.vertices),
                                     'source_glb':job['glb'], 'source_provenance':job.get('source_provenance',{}),
                                     'generation_views':job.get('generation_views', {}),
                                     'triangles':sum(len(p.vertices)-2 for p in ob.data.polygons), 'renders':{}}
    right = obs['hand-left'].copy()
    right.data = right.data.copy()
    right.name = 'High_hand_right'
    bpy.context.scene.collection.objects.link(right)
    right.data.transform(Matrix.Diagonal((-1,1,1,1)))
    bm = bmesh.new()
    bm.from_mesh(right.data)
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(right.data)
    bm.free()
    report['right_hand'] = {'source':'High_hand_left', 'reflection_plane':'world X=0', 'winding_reversed':True}
    if not a.no_render:
        directions = {'front':(0,-1,0),'back':(0,1,0),'side':(1,0,0),
                      'hand-palmar':(0,-1,0),'hand-dorsal':(0,1,0)}
        directions['side'] = (1 if joints['hand_l'][0] > joints['hand_r'][0] else -1,0,0)
        for region, job in spec['jobs'].items():
            for view, image in job['views'].items():
                path = out/'review'/('clay-'+view+'.png')
                bounds = render(obs[region], frames[region][1], directions[view], path, job.get('framing',{}).get(view))
                report['regions'][region]['renders'][view] = {'image':image, 'render':str(path), 'projected_bounds_01':bounds}
            report['regions'][region]['close_projected_bounds_01'] = render(obs[region], frames[region][1], (.6,-1,.15), out/'review'/('close-'+region+'.png'))
        # Reflect the left anatomical camera frame into a proper right-handed
        # right-hand frame, preserving palmar direction and longitudinal up.
        reflection = np.diag([-1.0, 1.0, 1.0])
        right_frame = reflection @ frames['hand-left'][1] @ reflection
        right_close = out/'review'/'close-hand-right.png'
        report['right_hand']['close_projected_bounds_01'] = render(right, right_frame, (-.6,-1,.15), right_close)
        report['right_hand']['close'] = str(right_close)
    for ob in list(obs.values())+[right]:
        ob.hide_render = False
    path = out/'high'/(spec['name']+'-regions.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path))
    report['saved_reopened'] = all(n in bpy.data.objects for n in ('High_head','High_hand_left','High_hand_right'))
    report['saved_mesh_objects'] = {o.name:len(o.data.vertices) for o in bpy.data.objects if o.type=='MESH'}
    report['blend'] = str(path)
    (out/'high'/'import-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__ == '__main__':
    main()
