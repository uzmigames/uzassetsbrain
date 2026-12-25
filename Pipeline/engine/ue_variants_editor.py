"""In-editor half of ue_variants.py (Unreal 5.8 pythonscript commandlet). UZ_VARIANTS_CONFIG, UZ_VARIANTS_MODE=build|verify.
Writes <out>/variants-<mode>.json. Never replaces an existing asset."""
import hashlib
import json
import os
import traceback
from pathlib import Path

import unreal

CONFIG = json.loads(Path(os.environ['UZ_VARIANTS_CONFIG']).read_text(encoding='utf8'))
MODE = os.environ['UZ_VARIANTS_MODE']
OUT = Path(CONFIG['out'])
NAME, SET, NS = CONFIG['name'], CONFIG['set'], CONFIG['namespace']
MASKED = CONFIG['masked']
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
CH = ('R', 'G', 'B', 'A')
REPORT = {'mode': MODE, 'run_id': CONFIG.get('run_id'), 'result': 'running',
          'engine': unreal.SystemLibrary.get_engine_version()}
MASTER, PROBE = f'{NS}/Materials/M_{NAME}_DyeMaster', f'{NS}/Materials/M_{NAME}_DyeProbe'
BASE_MI = f'{NS}/Materials/MI_{NAME}_{SET}'


def variant_path(v):
    return f'{NS}/Materials/MI_{NAME}_{SET}_{v}'


def file_of(asset_path):
    content = Path(unreal.Paths.project_content_dir()).resolve()
    return content / (asset_path[len('/Game/'):] + '.uasset')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def new_asset(path, cls, factory):
    if EAL.does_asset_exist(path):
        raise RuntimeError(f'refusing to replace existing asset: {path}')
    folder, name = path.rsplit('/', 1)
    asset = AT.create_asset(name, folder, cls, factory)
    if asset is None:
        raise RuntimeError(f'asset creation failed: {path}')
    return asset


def import_textures():
    out = {}
    for channel, file in CONFIG['textures'].items():
        task = unreal.AssetImportTask()
        task.filename, task.destination_path = file, f'{NS}/Textures'
        task.destination_name = f'T_{NAME}_{SET}_{channel}'
        task.automated, task.replace_existing, task.save = True, False, True
        AT.import_asset_tasks([task])
        tex = unreal.load_asset(f'{task.destination_path}/{task.destination_name}')
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f'texture import failed: {file}')
        tex.set_editor_property('srgb', channel == 'BaseColor')
        if channel == 'Normal':
            tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel', True)
        elif channel != 'BaseColor':
            tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        EAL.save_loaded_asset(tex)
        out[channel] = tex
    return out


def sampler(mat, name, texture, kind, y):
    node = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -1400, y)
    node.set_editor_property('parameter_name', name)
    node.set_editor_property('texture', texture)
    node.set_editor_property('sampler_type', kind)
    return node


def dye_graph(mat, textures):
    """BaseColor * prod_c lerp(1, Tint_c.rgb, DyeMask.c): the one graph both the lit master and the unlit probe use."""
    S = unreal.MaterialSamplerType
    bc = sampler(mat, 'BaseColor', textures['BaseColor'], S.SAMPLERTYPE_COLOR, 0)
    dye = sampler(mat, 'DyeMask', textures['DyeMask'], S.SAMPLERTYPE_MASKS, 300)
    acc, acc_pin = bc, 'RGB'
    for i, c in enumerate(CH):
        tint = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -1100, 600 + i * 220)
        tint.set_editor_property('parameter_name', f'Tint_{c}')
        tint.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
        rgb = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -900, 600 + i * 220)
        for k, on in (('r', True), ('g', True), ('b', True), ('a', False)):
            rgb.set_editor_property(k, on)
        lerp = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -700, 600 + i * 220)
        lerp.set_editor_property('const_a', 1.0)
        mul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, i * 220)
        links = [(tint, '', rgb, ''), (rgb, '', lerp, 'B'), (dye, c, lerp, 'Alpha'),
                 (acc, acc_pin, mul, 'A'), (lerp, '', mul, 'B')]
        for a, ap, b, bp in links:
            if not MEL.connect_material_expressions(a, ap, b, bp):
                raise RuntimeError(f'cannot connect {a.get_name()}.{ap} -> {b.get_name()}.{bp}')
        acc, acc_pin = mul, ''
    return acc


def masters(textures):
    P = unreal.MaterialProperty
    lit = new_asset(MASTER, unreal.Material, unreal.MaterialFactoryNew())
    lit.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED if MASKED else unreal.BlendMode.BLEND_OPAQUE)
    lit.set_editor_property('two_sided', MASKED)
    if MASKED:
        lit.set_editor_property('opacity_mask_clip_value', 0.333)
    out = dye_graph(lit, textures)
    if not MEL.connect_material_property(out, '', P.MP_BASE_COLOR):
        raise RuntimeError('cannot connect dyed BaseColor')
    S = unreal.MaterialSamplerType
    n = sampler(lit, 'Normal', textures['Normal'], S.SAMPLERTYPE_NORMAL, 1600)
    orm = sampler(lit, 'ORM', textures['ORM'], S.SAMPLERTYPE_MASKS, 1900)
    for node, pin, prop in ((n, 'RGB', P.MP_NORMAL), (orm, 'R', P.MP_AMBIENT_OCCLUSION), (orm, 'G', P.MP_ROUGHNESS),
                            (orm, 'B', P.MP_METALLIC)):
        if not MEL.connect_material_property(node, pin, prop):
            raise RuntimeError(f'cannot connect {pin} -> {prop}')
    if MASKED:
        op = sampler(lit, 'Opacity', textures['Opacity'], S.SAMPLERTYPE_MASKS, 2200)
        if not MEL.connect_material_property(op, 'R', P.MP_OPACITY_MASK):
            raise RuntimeError('cannot connect Opacity/R to the opacity mask')
    MEL.set_material_usage(lit, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.recompile_material(lit)
    EAL.save_loaded_asset(lit)
    probe = new_asset(PROBE, unreal.Material, unreal.MaterialFactoryNew())
    probe.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    if not MEL.connect_material_property(dye_graph(probe, textures), '', P.MP_EMISSIVE_COLOR):
        raise RuntimeError('cannot connect probe emissive')
    MEL.recompile_material(probe)
    EAL.save_loaded_asset(probe)
    return lit, probe


def instance(path, parent, textures=None, params=None):
    mi = new_asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in (textures or {}).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, v in (params or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def sample_probe(world, mi, points):
    rt = unreal.RenderingLibrary.create_render_target2d(world, 256, 256, unreal.TextureRenderTargetFormat.RTF_RGBA32F)
    unreal.RenderingLibrary.draw_material_to_render_target(world, rt, mi)
    vals = {}
    for name, (u, v) in points.items():
        c = unreal.RenderingLibrary.read_render_target_raw_uv(world, rt, u, v)
        vals[name] = [round(float(c.r), 4), round(float(c.g), 4), round(float(c.b), 4)]
    return vals


def build():
    textures = import_textures()
    lit, probe = masters(textures)
    base = instance(BASE_MI, lit, textures)
    base_sha = sha(file_of(BASE_MI))
    variants = {v['name']: instance(variant_path(v['name']), base, params=v['params']) for v in CONFIG['variants']}
    REPORT['base_mi_sha256_before_variants'] = base_sha
    REPORT['base_mi_sha256_after_variants'] = sha(file_of(BASE_MI))
    REPORT['base_mi_unchanged'] = base_sha == REPORT['base_mi_sha256_after_variants']
    # Probe: the same graph, unlit, drawn to a render target per variant; bands R, G, B, A and none across U.
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    declared = CONFIG['probe_points']
    if not declared:
        raise RuntimeError('no probe_points declared: colour separation cannot be measured')
    points = {p['name']: tuple(p['uv']) for p in declared}
    probes = {'neutral': CONFIG['neutral']} | {v['name']: v['params'] for v in CONFIG['variants']}
    measured = {}
    for pname, params in probes.items():
        mi = instance(f'{NS}/Materials/MI_{NAME}_{SET}_Probe_{pname}', probe, textures, params)
        measured[pname] = sample_probe(world, mi, points)
    REPORT['probe_samples_linear'] = measured
    neutral = measured['neutral']
    checks = []
    for v in CONFIG['variants']:
        for p in declared:
            # expected = neutral * prod_c lerp(1, Tint_c, mask_c), with mask_c read from the dye mask at this UV
            factor = [1.0, 1.0, 1.0]
            for i, c in enumerate(CH):
                t = v['params'][f'Tint_{c}']
                factor = [f * (1.0 + p['mask'][i] * (t[k] - 1.0)) for k, f in enumerate(factor)]
            want = [neutral[p['name']][k] * factor[k] for k in range(3)]
            got = measured[v['name']][p['name']]
            err = max(abs(a - b) for a, b in zip(got, want))
            checks.append({'variant': v['name'], 'point': p['name'], 'mask': p['mask'],
                           'expected': [round(x, 4) for x in want], 'measured': got,
                           'max_abs_err': round(err, 4), 'pass': err <= 0.02})
    REPORT['separation_checks'] = checks
    REPORT['separation_pass'] = all(c['pass'] for c in checks)
    REPORT['neutral_note'] = 'neutral probe = BaseColor through the graph with white tints (reference for every band)'
    REPORT['result'] = 'ok' if REPORT['separation_pass'] and REPORT['base_mi_unchanged'] else 'fail'


def verify():
    prev = json.loads((OUT / 'variants-build.json').read_text(encoding='utf8'))
    lit, base = unreal.load_asset(MASTER), unreal.load_asset(BASE_MI)
    REPORT['master'] = {'blend_mode': str(lit.get_editor_property('blend_mode')),
                        'two_sided': bool(lit.get_editor_property('two_sided')),
                        'opacity_mask_clip_value': round(float(lit.get_editor_property('opacity_mask_clip_value')), 4)}
    # What actually drives each output: the parameter name of the expression wired to the property.
    P = unreal.MaterialProperty
    wired = {}
    for label, prop in (('BaseColor', P.MP_BASE_COLOR), ('Normal', P.MP_NORMAL), ('Roughness', P.MP_ROUGHNESS),
                        ('OpacityMask', P.MP_OPACITY_MASK)):
        node = MEL.get_material_property_input_node(lit, prop)
        try:
            wired[label] = str(node.get_editor_property('parameter_name')) if node else None
        except Exception:
            wired[label] = node.get_class().get_name()
    REPORT['wired'] = wired
    REPORT['base_mi_sha256'] = sha(file_of(BASE_MI))
    REPORT['base_mi_unchanged_since_build'] = REPORT['base_mi_sha256'] == prev['base_mi_sha256_after_variants']
    base_tex = {k: MEL.get_material_instance_texture_parameter_value(base, k).get_path_name()
                for k in ('BaseColor', 'Normal', 'ORM', 'DyeMask')}
    rows = []
    for v in CONFIG['variants']:
        mi = unreal.load_asset(variant_path(v['name']))
        parent = mi.get_editor_property('parent')
        got = {}
        for c in CH:
            col = MEL.get_material_instance_vector_parameter_value(mi, f'Tint_{c}')
            got[f'Tint_{c}'] = [round(col.r, 6), round(col.g, 6), round(col.b, 6), round(col.a, 6)]
        tex = {k: MEL.get_material_instance_texture_parameter_value(mi, k).get_path_name() for k in base_tex}
        overrides = len(mi.get_editor_property('texture_parameter_values'))
        params_ok = all(max(abs(a - b) for a, b in zip(got[k], v['params'][k])) < 1e-5 for k in got)
        rows.append({'variant': v['name'], 'parent': parent.get_path_name() if parent else None,
                     'parent_ok': parent is not None and parent.get_path_name().split('.')[0] == BASE_MI,
                     'tints': got, 'params_ok': params_ok, 'textures_inherited': tex == base_tex,
                     'texture_overrides': overrides})
    REPORT['variants'] = rows
    m = REPORT['master']
    REPORT['blend_ok'] = ('MASKED' in m['blend_mode']) == MASKED and m['two_sided'] == MASKED
    REPORT['wiring_ok'] = wired['Normal'] == 'Normal' and wired['Roughness'] == 'ORM' and (
        (wired['OpacityMask'] == 'Opacity' and m['opacity_mask_clip_value'] == 0.333) if MASKED
        else wired['OpacityMask'] is None)
    if MASKED:
        REPORT['opacity_inherited'] = all(
            MEL.get_material_instance_texture_parameter_value(unreal.load_asset(variant_path(v['name'])), 'Opacity')
            .get_path_name() == MEL.get_material_instance_texture_parameter_value(base, 'Opacity').get_path_name()
            for v in CONFIG['variants'])
    ok = REPORT['base_mi_unchanged_since_build'] and REPORT['blend_ok'] and REPORT['wiring_ok'] and \
        REPORT.get('opacity_inherited', True) and all(
        r['parent_ok'] and r['params_ok'] and r['textures_inherited'] and r['texture_overrides'] == 0 for r in rows)
    REPORT['result'] = 'ok' if ok else 'fail'


try:
    build() if MODE == 'build' else verify()
except Exception:
    REPORT['result'] = 'error'
    REPORT['error'] = traceback.format_exc()
OUT.mkdir(parents=True, exist_ok=True)
(OUT / f'variants-{MODE}.json').write_text(json.dumps(REPORT, indent=1), encoding='utf8')
print('UE_VARIANTS', MODE, REPORT['result'])
