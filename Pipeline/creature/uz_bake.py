"""UzPainter.exe run uz_bake.py CONFIG.json --evaluator-profile uzp-production-1
Bakes the mesh maps of one texture set in UzPainter from the high (one material per region) onto the low, with the same distances as our toolbox, and exports them unpadded.
Further passes (longer or straighter rays) only serve the texels the first one misses: uz_compose.py picks them.
CONFIG: low, high (FBX, forward slashes), set, name, out, front_m, rear_m, ao_cm, ao_rays, curvature_radius_cm, curvature_rays, thickness_cm, thickness_rays, thickness_spread_deg, size_log2, maps {usage: [mesh map name, letters, bit depth]}, passes [[front_m, rear_m, averaged normals], ...]"""
import json, os, sys, time
from substance_painter import baking, export, project, resource, textureset as ts
import uzpainter
A = json.load(open(sys.argv[1], encoding='utf-8')); os.makedirs(A['out'], exist_ok=True); log = {'maps': {}, 'seconds': {}}; n = A['size_log2']
project.create(A['low'], settings=project.Settings(normal_map_format=project.NormalMapFormat.OpenGL, tangent_space_mode=project.TangentSpace.PerFragment, default_texture_resolution=2 ** n))
uzpainter.project.set_evaluator_profile('uzp-production-1'); s = ts.TextureSet.from_name(A['set'])
for k, (front, rear, smooth) in enumerate(A['passes']):
    for usage in A['maps']:
        t = time.time(); u = ts.MeshMapUsage.__members__[usage]; p = baking.BakingParameters.from_texture_set(s); c = p.common(); b = p.baker(u)
        # Normal and ID take one ray a texel here (more has no rule yet in UzPainter); AO takes its rays from every texel centre
        v = {c['LowAsHigh']: False, c['HipolyMesh']: 'file:///' + A['high'], c['RelativeScale']: False, c['MaxHeight']: front * 100, c['MaxDepth']: rear * 100, c['OutputSize']: (n, n), c['IgnoreBackface']: True, c['SmoothNormals']: smooth, c['DilationWidth']: 0}
        if usage == 'ID': v[b['ColorSource']] = b['ColorSource'].enum_value('Material color')
        E = lambda key, label: b[key].enum_value(label); D = b['MaxDistanceRelativeScale'] if usage in ('AO', 'Curvature', 'Thickness') else None
        if D: v[D] = False                              # every distance in centimetres
        if usage == 'Curvature': v.update({b['SamplingRadius']: A['curvature_radius_cm'], b['NbSecondary']: A['curvature_rays'], b['AutoMinMax']: False})
        if usage == 'Thickness': v.update({b['MaxDistance']: A['thickness_cm'], b['NbSecondary']: A['thickness_rays'], b['Spread']: A['thickness_spread_deg'], b['Distribution']: E('Distribution', 'Uniform'), b['MaximizeRange']: E('MaximizeRange', 'Relative to ray distances')})
        if usage == 'Position': v[b['Normalization']] = E('Normalization', 'BBox')
        if usage == 'AO': v.update({b['MinDistance']: 1e-4, b['MaxDistance']: A['ao_cm'], b['NbSecondary']: A.get('ao_rays', 64), b['Attenuation']: b['Attenuation'].enum_value('None'), b['IgnoreBackfaceSecondary']: b['IgnoreBackfaceSecondary'].enum_value('Never'), b['FilterMethodSecondary']: b['FilterMethodSecondary'].enum_value('Always'), b['Spread']: 180.0, b['GroundPlane']: False})
        p.set(v); p.set_enabled_bakers([u]); baking.bake_async(s)
        for j in uzpainter.jobs.list(): j.wait()
        uzpainter.event.drain(); log['seconds'][f'{k}-{usage}'] = round(time.time() - t, 1); got = s.get_mesh_map_resource(u); log['maps'][f'{k}-{usage}'] = str(got.url() if hasattr(got, 'url') else got); log.setdefault('distance', []).append([k, usage, c['MaxHeight'].value(), c['MaxDepth'].value(), c['SmoothNormals'].value()]); print(k, usage, log['seconds'][f'{k}-{usage}'], 's', flush=True)
    for usage, (name, letters, depth) in A['maps'].items():
        r = export.export_project_textures({'exportShaderParams': False, 'exportPath': A['out'] + f'/{k}-{usage}', 'defaultExportPreset': 'p', 'exportPresets': [{'name': 'p', 'maps': [{'fileName': f"{A['name']}_{usage}", 'channels': [{'destChannel': x, 'srcChannel': x, 'srcMapType': 'meshMap', 'srcMapName': name} for x in letters]}]}],
            'exportList': [{'rootPath': A['set']}], 'exportParameters': [{'parameters': {'fileFormat': 'png', 'bitDepth': depth, 'sizeLog2': n, 'paddingAlgorithm': 'passthrough', 'dithering': False}}]}); assert r.status == export.ExportStatus.Success, r.message
project.save_as(A['out'] + f"/{A['name']}-bake.uzp"); json.dump(log, open(A['out'] + '/uz-bake.json', 'w'), indent=1); result = log
