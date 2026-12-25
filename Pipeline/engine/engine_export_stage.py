"""Export stage of the factory route (Docs/Production-Spec.md steps 9-10): the rigged, painted character exported as ONE
combined skinned mesh (FBX for Unreal, GLB) with its levels of detail, the UzEngine set when that engine is on this
machine, and Blender renders as producer evidence. Runner auto stage tool; no ledger writes.

  python Pipeline/engine/engine_export_stage.py --out {out} --rig RIG.blend --basecolor BC.png --normal N.png --orm ORM.png
         --high HIGH.blend [--high-object Mesh_0] --spp PAINT.uzp --name NAME --set SET --contract CONTRACT.json
         [--parts PARTS.json] [--height-tolerance 0.05] [--emissive EMISSIVE.png] [--opacity OPACITY.png]
         [--animations ANIM_DIR] [--lod-ratios 0.5,0.25,0.125] [--uzengine-runtime UZENGINE/runtime]
  python Pipeline/engine/engine_export_stage.py --rom-board {out}/unreal      (the board of the engine ROM, see rom_board)

Nothing is split by default: a model of route C is one thing, and the contract's delivery_split is not read as an order.
Only an explicit --parts PARTS.json (a recipe parameter, empty by default) splits by region ID as well.

Optional, absent by default (every output is then as without them): --opacity, the mask of a set whose material is masked
(a wing skin with holes), delivered as T_<Name>_<Set>_Opacity.png and listed in unreal-textures.json for
engine_check.py --masked-sets. The GLB, the LOD GLBs and the UzEngine set carry it as the alpha of the base colour: glTF
alphaMode MASK at the Unreal material's cutoff (final_delivery_stage.MASK_CUTOFF), two-sided; the cooked .uzmat and the
albedo .uztexture are read back for the cut (final_delivery_stage.mask_checks). --emissive, a fourth sRGB map of the set
(T_<Name>_<Set>_Emissive.png, master and delivery copy filtered in linear light like BaseColor), bound in the GLB as
emissiveTexture at factor 1, compared like the other maps and listed in unreal-textures.json; the UzEngine set passes
only when the cook took that embedded image (its report lists it), so a toolbox that ships UzPainter's black emissive
instead fails. --animations, the output folder of an animation stage (Pipeline/rig/*_anim_stage.py) made on this rig: its
clip FBX and clips.json go to deliver/animations/, listed in deliver-manifest.json (animations).

Programs. The LODs and the cook run on the toolbox built from the submodule (Toolbox/out/Release/UzAsset3D.exe) and the
cook on UzPainter (Tools/uzpainter/zig-out/bin/UzPainter.exe); --lod-toolbox, --cook-toolbox and --uzpainter name another
build. Every program is pinned for the run: its SHA-256 is taken before any work, checked again right before the cook and
before and after every LOD level, and written into the receipt, so a build that changes in between cannot mix two versions
in one delivery. A recipe that must run on one exact build gives the hash as well (--lod-toolbox-sha256,
--cook-toolbox-sha256, --uzpainter-sha256, --lod-collapse-sha256): a file that differs is refused (exit 2). --lod-route
collapse makes the LOD meshes with Pipeline/engine/lod_collapse.py, for a mesh whose UV seams stop geometry.simplify short
of its targets; simplify,collapse,collapse names one maker per level. The toolbox judges them by the same checks, and
nothing falls back to the other route.

UzEngine is optional. Its runtime tree is --uzengine-runtime, or the folder "runtime" of the environment variable
UZ_ENGINE. Without one no UzEngine set is cooked: the receipt says so (uzengine.status "not made", with the reason) and
passes on the rest; the Unreal files, the GLB and the LODs do not need it.

Rig lineage (the engine ROM gate of engine_check.py --rom-rig): the registered rig (--rig) is hashed before any preparation
and again after the export; deliver/skm_rest.json carries both (source_rig_sha256, source_rig_sha256_after),
source_rig_unchanged (true only when they match) and fbx_sha256 of the exact delivered FBX. A rig that changed fails the
export (receipt source_rig), so no passing receipt names a rig other than the one the FBX came from.

1. Delivery textures first, {out}/deliver/ (AGENTS.override.md section 2 "Final folder", Docs/Production-Spec.md step 10):
   the paint stage's masters copied into deliver/master/ and T_<Name>_<Set>_{BaseColor,Normal,ORM}.png beside them at the
   class delivery resolution (--delivery-px, longest side; each map filtered in its own space). Every later step uses
   these delivered maps, so the GLB and the UzEngine textures cooked from its embedded images carry exactly the delivered
   pixels. The GLB embeds them as 16-bit PNGs of the same codes, code x 257 (embedded_maps, {out}/work/embed/): the
   UzPainter build this was made with read past the buffer of an 8-bit PNG and crashed. Its cook also refuses a normal
   with a negative Z, so the embedded normal alone has B mirrored where the code is 127 or less (NEGATIVE_Z_RULE, counted
   in the receipt). The files in deliver/ stay 8-bit and as they were.
2. Blender headless (this file, --blender-prepare): the rig .blend opened read-only; its one skinned mesh's one
   material (one texture set) gets the delivered maps (BaseColor sRGB, Normal OpenGL tangent, ORM: G roughness,
   B metallic, R AO through the glTF exporter's 'glTF Material Output' Occlusion input, so the GLB also declares the
   ORM image as the occlusion texture; the AO is in the albedo too by the painting route), saved as
   {out}/work/textured.blend; the rest-pose bounds measured; lit renders at game framing (full character, orthographic
   front, three-quarter and back, Cycles under the comparison standard's ref_match light) as
   {out}/review/engine-<view>.png.
3. Pipeline/engine/export_split_regions_blender.py on textured.blend: {out}/export/SKM_<Name>.fbx (centimetres, armature
   'Armature', identity root, deform bones) and .glb (metres, +Y up, skinned, materials and images packed), with the
   preservation checks of every face, vertex, UV, normal and weight in {out}/export/split-report.json (with --parts also
   SKM_<Name>_<Part>.* and render-<Part>.png). The GLB's embedded images are decoded and compared channel by channel
   with the delivered maps (glb_texture_check: BaseColor, Normal, the metallic-roughness image's R AO / G roughness /
   B metallic, the occlusion texture's R), never only by file presence, once by Pillow and once sample by sample at 16
   bits; an 8-bit embedded image or, with --opacity, a material without the cut keeps the cook from running; an image
   that does not decode is a recorded problem of the check, never a crash before the receipt.
4. LOD1..n (lod_levels) of the delivered mesh by the toolbox; every LOD GLB carries the LOD0's material: the same images,
   alpha mode, cutoff and sides.
5. UzEngine set, only with an engine runtime: the toolbox operation delivery.cook_uzengine on export/SKM_<Name>.glb with a
   uzasset.uzengine-cook/1 document (UzPainter for the textures, the runtime for the engine-header handshake, skeleton
   SK_<Name>, textures on) writes export/uzengine/: SKM_<Name>.uzmesh, SK_<Name>.uzskel,
   <Set>_{albedo,normal,orm,emissive}.uztexture, <Set>.uzmat and report.json. Gated by
   final_delivery_stage.cook_checks (diagnostics_pass, skinned mesh, mesh and skeleton reread and bound, textures
   requested AND ok, the handshake checked without drift, the input GLB SHA-256, every output SHA-256, the cooker equal
   to the pin) and by the cooked inputs equal to the GLB's embedded images. A nonzero cook exit fails the set whatever
   its report says. The cook names the .uztexture and .uzmat after the GLB material, so the GLB's one material must be
   the texture set (--set): another name is refused before the cook and the cooked name is checked again. The
   skeleton is the runtime's binary .uzskel, not the documented JSON .uzskeleton: recorded as a format discrepancy,
   never renamed. Only LOD0 is cooked. File-level success is not an engine load.
6. Delivery set {out}/deliver/ (final_delivery_stage.py --final copies it to <creature>/Final/ later; nothing is written
   there here): SKM_<Name>.fbx (the skinned low), SKM_<Name>.glb (the same skinned low, the cook's input),
   <Name>_High.fbx (the accepted high, metres, EXPORT_HIGH), the textures of step 1 (Normal OpenGL, the Unreal import
   flips green; ORM = AO/roughness/metallic), deliver/unreal-textures.json (the texture manifest of
   Pipeline/engine/engine_check.py), <Name>.uzp, skm_rest.json, the passing LOD files and uzengine/ (the cooked set and
   cook-report.json, when made), listed with hashes in deliver-manifest.json with the GLB check, the uzengine record and
   what is not made here: for a one-piece model, no Blender assembly file.
7. Receipt {out}/export/engine-receipt.json: status pass when the export passed, every face is in the combined mesh,
   every file was written non-empty, every material carries its BaseColor texture, the height matches the contract's
   height_m within the tolerance, every delivery file is present, every requested LOD passed, the GLB carries the
   delivered maps, the UzEngine cook passed every gate or was not made for want of the engine, the source rig is unchanged
   (and, with --parts, every part is non-empty and every face in one part).
The Unreal import, the engine ROM and the engine render are the next steps of the engine_check stage
(Pipeline/engine/engine_check.py --delivered-fbx ... --rom-rig RIG.blend --require-rom, headless); --rom-board then
composes its frames into one board (rom_board). This tool's Blender renders are extra producer evidence. Exit 0 on pass, 1
on fail, 2 on bad input.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
EXPORT = ROOT / 'Pipeline/engine/export_split_regions_blender.py'
LOD_COLLAPSE = ROOT / 'Pipeline/engine/lod_collapse.py'
TOOLBOX = 'Toolbox/out/Release/UzAsset3D.exe'                    # the build of the submodule; a relative path is under ROOT
UZPAINTER = 'Tools/uzpainter/zig-out/bin/UzPainter.exe'
NO_UZENGINE = ('not made: this machine names no UzEngine (environment variable UZ_ENGINE, or --uzengine-runtime); the '
               'Unreal files, the GLB and the LODs do not need it')
VIEWS = {'front': ((0, -1, 0), (math.pi / 2, 0, 0)),
         'three_quarter': ((math.sin(math.radians(45)), -math.cos(math.radians(45)), 0), (math.pi / 2, 0, math.radians(45))),
         'back': ((0, 1, 0), (math.pi / 2, 0, math.pi))}
# the LODs' uv.islands options (LOD0 and every level) and geometry.simplify's UV overlap budget (lod_levels)
LOD_UV_ISLANDS = ('--padding', '40', '--gap-search', '128', '--density-floor', '1')
LOD_OVERLAP_CANDIDATES = 100_000_000
LOD_DISTANCE_SAMPLES = 60_000               # per side, besides every vertex and triangle centre (blender_distance)
UNREAL_NOTE = ('not run by this tool: the engine_check stage imports deliver/ into Unreal/Brain.uproject next '
               '(Pipeline/engine/engine_check.py --delivered-fbx deliver/SKM_<Name>.fbx --texture-manifest '
               'deliver/unreal-textures.json: headless import, then its headless MRQ render)')
PENDING = {'uzengine_harmonisation': (
               'the UzEngine set is cooked and checked at file level here (the toolbox readers, the UzPainter receipt, '
               'the pinned engine headers); a UzEngine load, shading parity against the Unreal render and the format '
               'harmonisation (the skeleton format, the texture organisation, LOD files) are a later step'),
           'assembly_blend': 'none: a one-piece model has no Blender assembly file'}
COOK_SCHEMA = 'uzasset.uzengine-cook/1'
COOK_OPERATION = 'delivery.cook_uzengine'
GLB_JSON, GLB_BIN = 0x4E4F534A, 0x004E4942
# slot, delivered map, path in the glTF material, the channels compared (the ORM image is what the cook reads as ORM)
GLB_SLOTS = (('base_color', 'BaseColor', ('pbrMetallicRoughness', 'baseColorTexture'), None),
             ('normal', 'Normal', ('normalTexture',), ('R', 'G', 'B')),
             ('orm', 'ORM', ('pbrMetallicRoughness', 'metallicRoughnessTexture'),
              ('R (AO)', 'G (roughness)', 'B (metallic)')),
             ('occlusion', 'ORM', ('occlusionTexture',), ('R (AO)',)))
EMISSIVE_SLOT = ('emissive', 'Emissive', ('emissiveTexture',), ('R', 'G', 'B'))   # only with --emissive
NEGATIVE_Z_RULE = ('embedded normal: R and G = delivered code x 257; B = code x 257 where code >= 128, (255 - code) x 257 '
                   'where code <= 127 (UzPainter refuses negative Z, BC5 keeps X and Y '
                   'only and the shader rebuilds a positive Z)')

EXPORT_HIGH = r'''
import bpy, sys
args = sys.argv[sys.argv.index('--') + 1:]
high = bpy.data.objects[args[0]]
if not high.users_scene:   # a fit placed.blend keeps its object outside any scene (matrix_world reads identity)
    bpy.context.scene.collection.objects.link(high)
    bpy.context.view_layer.update()
for ob in list(bpy.context.scene.objects):
    if ob is not high:
        bpy.data.objects.remove(ob)
bpy.ops.object.select_all(action='DESELECT')
high.select_set(True)
bpy.ops.export_scene.fbx(filepath=args[1], use_selection=True, object_types={'MESH'}, global_scale=1.0, apply_unit_scale=True,
                         apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=False,
                         path_mode='STRIP', bake_anim=False, add_leaf_bones=False)
print('HIGH_FBX', args[1])
'''


def srgb_to_linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def box_resize(data, size):
    """Average float data (H x W x C) down to size (w, h): an exact box mean when the factor is integral, else a
    Lanczos resample of the same floats (Pillow 'F' mode per channel). The caller decides the space (linear light
    for colour, vectors for normals, raw for linear masks)."""
    from PIL import Image
    h, w = data.shape[:2]
    tw, th = size
    if w % tw == 0 and h % th == 0:
        return data.reshape(th, h // th, tw, w // tw, data.shape[2]).mean(axis=(1, 3))
    return np.dstack([np.asarray(Image.fromarray(np.ascontiguousarray(data[:, :, c], dtype=np.float32), mode='F')
                                 .resize(size, Image.LANCZOS)) for c in range(data.shape[2])])


def downsample_texture(source, target, delivery_px, kind):
    """The delivery copy of a texture at the class size (longest side delivery_px), filtered by what the map holds:
    BaseColor and Emissive are averaged in linear light (sRGB decode, mean, encode), a Normal is averaged as vectors and
    renormalized, ORM and other linear data are averaged as they are. A master already within the size is copied.
    Returns (master px, delivered px)."""
    import shutil
    from PIL import Image
    with Image.open(source) as image:
        size = image.size
        mode = 'RGBA' if image.mode in ('RGBA', 'LA', 'PA') else 'RGB'
        data = np.asarray(image.convert(mode)).astype(np.float32) / 255.0
    scale = min(1.0, delivery_px / max(size))
    if scale >= 1.0:
        shutil.copy2(source, target)
        return list(size), list(size)
    new = (max(1, round(size[0] * scale)), max(1, round(size[1] * scale)))
    rgb, alpha = data[:, :, :3], data[:, :, 3:]
    if kind in ('BaseColor', 'Emissive'):
        out = linear_to_srgb(box_resize(srgb_to_linear(rgb), new))
    elif kind == 'Normal':
        vec = box_resize(rgb * 2.0 - 1.0, new)
        length = np.linalg.norm(vec, axis=2, keepdims=True)
        vec = np.where(length > 1e-6, vec / np.maximum(length, 1e-6), np.array([0.0, 0.0, 1.0], np.float32))
        out = vec * 0.5 + 0.5
    else:
        out = box_resize(rgb, new)
    if alpha.shape[2]:
        out = np.dstack([out, box_resize(alpha, new)])
    Image.fromarray(np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8), mode).save(target)
    return list(size), list(new)


def file_record(folder, path, source):
    return {'path': str(path.relative_to(folder)).replace('\\', '/'), 'source': str(source),
            'bytes': path.stat().st_size, 'sha256': sha256(path)}


def delivery_textures(folder, name, texture_set, maps, delivery_px):
    """The paint stage's maps {BaseColor, Normal, ORM: path} as delivered: each master copied into folder/master and
    its copy at the class delivery resolution (downsample_texture, channel-aware) written into folder as
    T_<Name>_<Set>_<Map>.png. Returns ({texture_<Map>: entry with px, filter and master}, [missing keys])."""
    import shutil
    (folder / 'master').mkdir(parents=True, exist_ok=True)
    files, missing = {}, []
    for kind, source in maps.items():
        key, target = f'texture_{kind}', f'T_{name}_{texture_set}_{kind}.png'
        if not Path(source).is_file() or Path(source).stat().st_size == 0:
            missing.append(key)
            continue
        master = folder / 'master' / target
        shutil.copy2(source, master)
        master_px, delivered = downsample_texture(master, folder / target, delivery_px, kind)
        files[key] = {**file_record(folder, folder / target, source), 'px': delivered,
                      'filter': {'BaseColor': 'sRGB decoded, averaged in linear light, encoded',
                                 'Emissive': 'sRGB decoded, averaged in linear light, encoded',
                                 'Normal': 'vectors averaged and renormalized'}.get(kind, 'linear mean'),
                      'master': {**file_record(folder, master, source), 'px': master_px}}
    return files, missing


def delivery_set(folder, name, texture_set, export_dir, high_fbx, maps, spp, delivery_px, extra=None, lods=None,
                 textures=None, glb_textures=None, uzengine=None, animations=None):
    """Copy the Unreal-ready set into folder: meshes, the paint project (.uzp of UzPainter), the textures
    (delivery_textures, or its result when the caller made them first), extra {key: (source, target)} files (the rest data, the LOD meshes, the UzEngine set under
    uzengine/) beside them; writes unreal-textures.json (the texture manifest of Pipeline/engine/engine_check.py) and
    deliver-manifest.json, and returns the manifest (files with bytes, sha256 and pixel size; missing; pending; lods;
    the GLB texture check; the uzengine record)."""
    import shutil
    files, missing = textures if textures is not None else delivery_textures(folder, name, texture_set, maps,
                                                                             delivery_px)
    files, missing = dict(files), list(missing)
    wanted = {'low_fbx': (export_dir / f'SKM_{name}.fbx', f'SKM_{name}.fbx'),
              'low_glb': (export_dir / f'SKM_{name}.glb', f'SKM_{name}.glb'),
              'high_fbx': (high_fbx, f'{name}_High.fbx'),
              'spp': (spp, f'{name}{Path(spp).suffix}'), **(extra or {})}
    for key, (source, target) in wanted.items():
        if not Path(source).is_file() or Path(source).stat().st_size == 0:
            missing.append(key)
            continue
        (folder / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, folder / target)
        files[key] = file_record(folder, folder / target, source)
    (folder / 'unreal-textures.json').write_text(json.dumps(
        {texture_set: {k: f'T_{name}_{texture_set}_{k}.png' for k in maps}}, indent=1), encoding='utf-8')
    manifest = {'schema': 'delivery-set-v4', 'name': name, 'texture_set': texture_set, 'delivery_px': delivery_px,
                'files': files, 'missing': missing, 'pending': PENDING, 'lods': lods or [],
                'glb_textures': glb_textures, 'uzengine': uzengine,
                'notes': ['Normal maps are OpenGL (green +Y) as UzPainter exported them; the Unreal import flips green',
                          'Textures: the masters in master/, the delivery copies at the class resolution beside them '
                          '(AGENTS.override.md -> Game-ready budget), each filtered in its own space; the GLB embeds '
                          'the delivery copies (glb_textures: decoded and compared channel by channel) in 16-bit PNGs of '
                          'the same codes (code x 257), a temporary container: the pinned UzPainter crashes on 8-bit PNGs; '
                          'the T_*.png files are the delivered maps as they are. ' + NEGATIVE_Z_RULE,
                          'LOD1..3: geometry.simplify of the LOD0 mesh by the pinned LOD toolbox (lods[].toolbox: its '
                          'path and SHA-256), weights carried from the nearest LOD0 vertex, every level checked by '
                          'uv.islands and geometry.validate of the same build; a level whose route names collapse has '
                          'its mesh from Pipeline/engine/lod_collapse.py (--lod-route collapse) under the same checks',
                          'UzEngine set in uzengine/: delivery.cook_uzengine of the pinned toolbox on '
                          f'SKM_{name}.glb (LOD0); the skeleton is the runtime binary .uzskel, not the documented JSON '
                          '.uzskeleton (uzengine.format_discrepancies); engine load and harmonisation pending',
                          'Copied to <creature>/Final/ only by Pipeline/engine/final_delivery_stage.py --final']}
    if 'texture_Opacity' in files:
        manifest['notes'].append('Masked set: the Opacity map cuts the Unreal material; the GLB, the LOD GLBs and the '
                                 'UzEngine albedo carry it as the alpha of the base colour (uzengine.mask)')
    if animations:
        manifest['animations'] = animations
        manifest['notes'].append('Animations in animations/: one armature-only FBX per clip on the skeleton of '
                                 f'SKM_{name}.fbx; frames, loops, markers and travel curves in animations/clips.json')
    (folder / 'deliver-manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
    return manifest


def animation_files(clip_set, name):
    """(the manifest's animations record, {key: (source, path in deliver/)}) of a clip_contract.load_clips set."""
    record = {'folder': 'animations', 'clips_json': 'animation_clips', 'rig_sha256': clip_set['rig_sha256'],
              'fps': clip_set['clips'][0]['fps'],
              'clips': {c['name']: {'key': f'animation_{c["name"]}', 'frames': c['frames'], 'loop': c['loop'],
                                    'markers': len(c['markers'])} for c in clip_set['clips']}}
    files = {f'animation_{c["name"]}': (Path(c['fbx']), f'animations/A_{name}_{c["name"]}.fbx') for c in clip_set['clips']}
    files['animation_clips'] = (Path(clip_set['clips_json']), 'animations/clips.json')
    return record, files


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe_name(name):
    clean = ''.join(c for c in name if c.isalnum())
    if not clean or not clean[0].isalpha():
        raise ValueError(f'name {name!r} needs a letter first')
    return clean


def file_entry(folder, entry):
    path = Path(folder) / entry['path']
    return {'path': str(path), 'bytes': path.stat().st_size if path.is_file() else 0, 'sha256': entry.get('sha256')}


def toolbox_json(argv, timeout_s=900):
    """Run one toolbox operation; returns (exit, parsed stdout JSON or None, raw text)."""
    proc = subprocess.run(argv, capture_output=True, text=True, encoding='utf8', errors='replace', timeout=timeout_s,
                          cwd=ROOT)
    text = proc.stdout.strip()
    try:
        data = json.loads(text[text.index('{'):]) if '{' in text else None
    except ValueError:
        data = None
    return proc.returncode, data, text + proc.stderr


def pinned(path, expected, what):
    """(resolved path, SHA-256, refusal) of a program pinned for this run: its SHA-256 is taken now and checked again
    before every use. expected, when given, is the hash the build must have; a missing file or another hash is refused.
    A relative path is under the repository."""
    expected = (expected or '').strip().lower()
    if not path:
        return None, None, f'{what} names no program'
    if expected and (len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected)):
        return None, None, f'{what}: {expected!r} is not a SHA-256'
    resolved = (ROOT / path).resolve()
    if not resolved.is_file():
        return None, None, f'{what}: {resolved} is missing; python setup/check.py says how to build it'
    digest = sha256(resolved)
    if expected and digest != expected:
        return None, None, f'{what}: {resolved} has SHA-256 {digest}, the pin is {expected}: refused'
    return resolved, digest, None


def pin_holds(pin):
    """True while the pinned file {path, sha256} still exists with its pinned SHA-256."""
    return Path(pin['path']).is_file() and sha256(pin['path']) == pin['sha256']


def glb_document(path):
    """(JSON document, binary chunk) of a binary glTF 2.0 file; ValueError when it is not one."""
    raw = Path(path).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', raw) if len(raw) >= 12 else (b'', 0, 0)
    if magic != b'glTF' or version != 2 or length != len(raw):
        raise ValueError(f'{path} is not a binary glTF 2.0 file')
    chunks, offset = {}, 12
    while offset + 8 <= length:
        size, kind = struct.unpack_from('<II', raw, offset)
        chunks.setdefault(kind, raw[offset + 8:offset + 8 + size])
        offset += 8 + size
    return json.loads(chunks[GLB_JSON]), chunks.get(GLB_BIN, b'')


GLB_COMPONENTS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
GLB_WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}


def glb_triangles(path):
    """(positions (T, 3, 3) in metres, TEXCOORD_0 (T, 3, 2) in the toolbox's UDIM convention v' = 1 - v) of every
    triangle of a GLB, indexed as the toolbox reports number them: meshes, then primitives, in document order (checked:
    the LOD0 and LOD triangles the uv.islands reports name reproduce each report's anisotropy and minimum density). ValueError for a primitive that is not an indexed or plain triangle list with
    TEXCOORD_0."""
    doc, binary = glb_document(path)

    def accessor(index):
        a = doc['accessors'][index]
        view, width = doc['bufferViews'][a['bufferView']], GLB_WIDTH[a['type']]
        dtype = np.dtype(GLB_COMPONENTS[a['componentType']]).newbyteorder('<')
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = view.get('byteStride') or dtype.itemsize * width
        return np.ndarray((a['count'], width), dtype, buffer=binary, offset=start, strides=(stride, dtype.itemsize))

    positions, uvs = [], []
    for mesh in doc.get('meshes', []):
        for primitive in mesh['primitives']:
            if primitive.get('mode', 4) != 4 or 'TEXCOORD_0' not in primitive['attributes']:
                raise ValueError(f'{path}: a primitive is not a triangle list with TEXCOORD_0')
            position = accessor(primitive['attributes']['POSITION']).astype(np.float64)
            uv = accessor(primitive['attributes']['TEXCOORD_0']).astype(np.float64)
            index = (accessor(primitive['indices'])[:, 0].astype(np.int64) if 'indices' in primitive
                     else np.arange(len(position)))
            positions.append(position[index.reshape(-1, 3)])
            uvs.append(uv[index.reshape(-1, 3)])
    if not positions:
        raise ValueError(f'{path} has no mesh')
    uv = np.concatenate(uvs)
    uv[..., 1] = 1 - uv[..., 1]
    return np.concatenate(positions), uv


def png_samples(data):
    """The samples of PNG bytes as uint16, H x W x (R, G, B[, A]): an 8-bit code is code x 257, a grey image R = G = B.
    Read by OpenCV, which keeps the 16 bits (Pillow drops the low byte of a 16-bit colour PNG). ValueError when the bytes
    do not decode."""
    import cv2
    try:
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED) if data else None
    except cv2.error as exc:
        raise ValueError(f'OpenCV does not decode the PNG: {exc}') from exc
    if image is None:
        raise ValueError('OpenCV does not decode the PNG')
    if image.ndim == 2:
        image = np.repeat(image[:, :, None], 3, axis=2)
    image = image[:, :, [2, 1, 0, 3][:image.shape[2]]]
    return image.astype(np.uint16) * 257 if image.dtype == np.uint8 else image


def png_bit_depth(data):
    """The bit depth in the PNG header (IHDR) of data."""
    return data[24]


def embedded_maps(folder, delivered):
    """The images the GLB embeds, {map: path}: every delivered map {map: path} as a 16-bit PNG of the same codes and the
    same file name in folder, the base colour with the delivered Opacity (its R) as alpha when there is one and the normal
    with a negative Z mirrored to positive (NEGATIVE_Z_RULE); the delivered files are only read. A temporary container for
    the UzPainter cook, whose ReadPng read an 8-bit PNG at twice its offset and crashed, and whose cook-uzengine has no option for a negative Z."""
    import cv2
    folder.mkdir(parents=True)
    files = {}
    for kind, path in delivered.items():
        if kind == 'Opacity':
            continue
        samples = png_samples(Path(path).read_bytes())
        if kind == 'BaseColor' and 'Opacity' in delivered:
            opacity = png_samples(Path(delivered['Opacity']).read_bytes())
            if opacity.shape[:2] != samples.shape[:2]:
                raise ValueError(f'the delivered Opacity is {opacity.shape[1::-1]} px, the BaseColor '
                                 f'{samples.shape[1::-1]} px')
            samples = np.dstack([samples[:, :, :3], opacity[:, :, 0]])
        if kind == 'Normal':
            blue = samples[:, :, 2]
            samples[:, :, 2] = np.where(blue <= 32767, 65535 - blue, blue)
        written, data = cv2.imencode('.png', samples[:, :, [2, 1, 0, 3][:samples.shape[2]]])
        if not written:
            raise ValueError(f'the 16-bit copy of {path} was not encoded')
        files[kind] = folder / Path(path).name
        files[kind].write_bytes(data.tobytes())
    return files


def glb_images(path):
    """The images a GLB's materials bind, as embedded, and how the material cuts: [{'material', 'alpha_mode',
    'alpha_cutoff', 'double_sided', 'slots': {slot: {'image', 'mime', 'uri', 'bytes', 'sha256', 'data'}}}] for the slots
    of GLB_SLOTS; an image that is not an embedded bufferView has data None."""
    doc, binary = glb_document(path)
    materials = []
    for index, material in enumerate(doc.get('materials', [])):
        slots = {}
        for slot, _, keys, _ in GLB_SLOTS + (EMISSIVE_SLOT,):
            ref = material
            for key in keys:
                ref = ref.get(key) if isinstance(ref, dict) else None
            if not isinstance(ref, dict) or 'index' not in ref:
                continue
            image_index = doc['textures'][ref['index']]['source']
            image, data = doc['images'][image_index], None
            if 'bufferView' in image:
                view = doc['bufferViews'][image['bufferView']]
                data = binary[view.get('byteOffset', 0):view.get('byteOffset', 0) + view['byteLength']]
            slots[slot] = {'image': image_index, 'mime': image.get('mimeType'), 'uri': image.get('uri'),
                           'bytes': len(data or b''), 'sha256': hashlib.sha256(data).hexdigest() if data else None,
                           'data': data}
        if 'emissive' in slots:
            strength = (material.get('extensions') or {}).get('KHR_materials_emissive_strength') or {}
            slots['emissive']['factor'] = [f * strength.get('emissiveStrength', 1) for f in material.get('emissiveFactor', [0, 0, 0])]
        materials.append({'material': material.get('name', f'material_{index}'),
                          'alpha_mode': material.get('alphaMode', 'OPAQUE'),
                          'alpha_cutoff': material.get('alphaCutoff', 0.5),
                          'double_sided': material.get('doubleSided', False), 'slots': slots})
    return materials


def material_binding(glb):
    """What the materials of a GLB bind, to compare a LOD with its LOD0: name, alpha mode, cutoff, sides and the SHA-256
    of every image; None when the GLB is not readable."""
    try:
        return [{**m, 'slots': {slot: v['sha256'] for slot, v in m['slots'].items()}} for m in glb_images(glb)]
    except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error):
        return None


def glb_texture_check(glb, maps, before=None):
    """The GLB's embedded material images against the delivered maps {BaseColor, Normal, ORM: path}, decoded and compared
    channel by channel: the base colour image (every channel of the delivered map), the normal image (RGB), the
    metallic-roughness image (R AO, G roughness, B metallic: the UzEngine cook reads this image as the ORM) and the
    occlusion texture (R AO), each an embedded PNG at the delivered size, and with an Emissive map the emissive image
    (RGB) at factor 1. Every embedded image is a 16-bit PNG whose samples are the delivered codes x 257, read at 16 bits
    (png_samples) beside Pillow's 8-bit comparison: the pinned UzPainter crashes on an 8-bit one. With an Opacity map the
    base colour's alpha is that map's R and the material cuts as the Unreal one: alphaMode MASK at MASK_CUTOFF, two-sided.
    The one exception to the literal codes is the B of the normal map where the delivered code is 127 or less
    (NEGATIVE_Z_RULE): the slot's negative_z records the rule, those texels in the delivered PNG, the texels mirrored in
    the GLB (the same count) and the delivered PNG's SHA-256 before (before {map: sha256}, recorded when the maps were
    delivered) and after; a delivered map that changed meanwhile fails.
    A GLB that kept another resolution, dropped the
    AO or repacked a channel fails, whatever files exist; a delivered map or an embedded image that does not decode is a
    recorded problem, never a crash before the receipt. Returns the record (pass, problems, per material its alpha mode,
    cutoff and sides, per slot the image index, hash, size, bit depth and the largest difference per channel, in codes and
    in 16-bit samples)."""
    from PIL import Image
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Pipeline.engine.final_delivery_stage import MASK_CUTOFF
    # what Pillow raises on an image it cannot decode: an unidentified, missing or truncated file and a broken data
    # stream are OSErrors, a broken PNG chunk after the first IDAT a SyntaxError, an oversized image its own error
    undecodable = (OSError, SyntaxError, ValueError, EOFError, IndexError, struct.error, Image.DecompressionBombError)
    record = {'glb': str(glb), 'pass': False, 'materials': [], 'problems': []}
    problems = record['problems']
    try:
        materials = glb_images(glb)
    except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error) as exc:
        problems.append(f'the GLB is not readable: {exc!r}')
        return record
    if len(materials) != 1:
        problems.append(f'{len(materials)} materials in the GLB, one texture set expected')
    delivered, digests, negative_z = {}, {}, None
    for kind, path in maps.items():
        try:
            with Image.open(path) as image:
                mode = 'RGBA' if image.mode in ('RGBA', 'LA', 'PA') else 'RGB'
                codes = np.asarray(image.convert(mode)).astype(np.int16)
            delivered[kind] = (codes, png_samples(Path(path).read_bytes()))
            digests[kind] = sha256(path)
            if before and digests[kind] != before.get(kind):
                problems.append(f'the delivered {kind} map changed since its delivery: {before.get(kind)} before, '
                                f'{digests[kind]} now')
        except undecodable as exc:
            problems.append(f'the delivered {kind} map does not decode ({path}): {exc!r}')
    if 'Opacity' in delivered and 'BaseColor' in delivered:
        base, mask = delivered['BaseColor'], delivered['Opacity']
        if base[0].shape[:2] == mask[0].shape[:2]:
            delivered['BaseColor'] = tuple(np.dstack([b[..., :3], m[..., 0]]) for b, m in zip(base, mask))
        else:
            problems.append(f'the delivered Opacity is {mask[0].shape[1::-1]} px, the BaseColor {base[0].shape[1::-1]} px')
    if 'Normal' in delivered:
        literal = delivered['Normal']
        negative_z = literal[0][..., 2] <= 127
        delivered['Normal'] = tuple(np.dstack([d[..., 0], d[..., 1], np.where(negative_z, top - d[..., 2], d[..., 2])])
                                    for d, top in zip(literal, (255, 65535)))
    for material in materials:
        name = material['material']
        entry = {k: material[k] for k in ('material', 'alpha_mode', 'alpha_cutoff', 'double_sided')} | {'slots': {}}
        if 'Opacity' in maps and (material['alpha_mode'] != 'MASK' or material['double_sided'] is not True
                                  or abs(material['alpha_cutoff'] - MASK_CUTOFF) > 1e-6):
            problems.append(f'{name}: alphaMode {material["alpha_mode"]}, cutoff {material["alpha_cutoff"]}, doubleSided '
                            f'{material["double_sided"]}: the Unreal material is masked at {MASK_CUTOFF}, two-sided')
        for slot, kind, _, channels in GLB_SLOTS + ((EMISSIVE_SLOT,) if 'Emissive' in maps else ()):
            item = material['slots'].get(slot)
            if item is None:
                problems.append(f'{name}: no {slot} texture in the GLB')
                continue
            if item['data'] is None or item['mime'] != 'image/png':
                problems.append(f'{name} {slot}: the image is not an embedded PNG ({item["mime"]}, {item["uri"]})')
                continue
            if kind not in delivered:
                problems.append(f'{name} {slot}: not compared, no decoded delivered {kind} map')
                continue
            want, want_samples = delivered[kind]
            try:
                with Image.open(io.BytesIO(item['data'])) as image:
                    got = np.asarray(image.convert('RGBA' if want.shape[2] == 4 else 'RGB')).astype(np.int16)
                samples = png_samples(item['data'])
            except undecodable as exc:
                problems.append(f'{name} {slot}: the embedded image {item["image"]} does not decode: {exc!r}')
                continue
            if slot == 'emissive' and item['factor'] != [1, 1, 1]:
                problems.append(f'{name} emissive: the factor is {item["factor"]}, not 1')
            channels = channels or ('R', 'G', 'B', 'A')[:want.shape[2]]
            result = {'image': item['image'], 'sha256': item['sha256'], 'bytes': item['bytes'],
                      'px': [int(got.shape[1]), int(got.shape[0])],
                      'delivered_px': [int(want.shape[1]), int(want.shape[0])],
                      'bit_depth': png_bit_depth(item['data'])}
            if result['bit_depth'] != 16:
                problems.append(f'{name} {slot}: the embedded image is {result["bit_depth"]}-bit; the pinned UzPainter '
                                'reads past the buffer of an 8-bit PNG: 16-bit samples (code x 257) are required')
            if got.shape[:2] != want.shape[:2]:
                problems.append(f'{name} {slot}: embedded at {result["px"]} px, the delivered {kind} is '
                                f'{result["delivered_px"]} px')
            else:
                result['max_abs_diff'] = {c: int(np.abs(got[..., i] - want[..., i]).max()) for i, c in enumerate(channels)}
                differ = [c for c, d in result['max_abs_diff'].items() if d]
                if differ:
                    problems.append(f'{name} {slot}: channels {differ} differ from the delivered {kind}')
                if samples.shape[2] < len(channels):
                    problems.append(f'{name} {slot}: {samples.shape[2]} channels embedded, {len(channels)} expected')
                else:
                    result['max_abs_diff_16bit'] = {
                        c: int(np.abs(samples[..., i].astype(np.int32) - want_samples[..., i]).max())
                        for i, c in enumerate(channels)}
                    differ = [c for c, d in result['max_abs_diff_16bit'].items() if d]
                    if differ:
                        problems.append(f'{name} {slot}: 16-bit samples of {differ} are not the delivered {kind} codes x 257')
                    if slot == 'normal':
                        result['negative_z'] = {
                            'rule': NEGATIVE_Z_RULE, 'delivered_texels': int(negative_z.sum()),
                            'mirrored_texels': int((samples[..., 2] != literal[1][..., 2]).sum()),
                            'delivered_sha256_before': (before or {}).get(kind), 'delivered_sha256_after': digests[kind]}
                        if result['negative_z']['mirrored_texels'] != result['negative_z']['delivered_texels']:
                            problems.append(f'{name} normal: {result["negative_z"]["mirrored_texels"]} texels mirrored, the '
                                            f'delivered Normal has {result["negative_z"]["delivered_texels"]} with B <= 127')
            entry['slots'][slot] = result
        orm, occlusion = entry['slots'].get('orm'), entry['slots'].get('occlusion')
        entry['occlusion_shares_orm_image'] = bool(orm and occlusion and orm['image'] == occlusion['image'])
        record['materials'].append(entry)
    record['pass'] = not problems
    return record


def run_cook(toolbox, glb, document, out_dir, timeout_s):
    """One delivery.cook_uzengine run of the pinned toolbox into the new folder out_dir (the operation writes
    its report there as report.json); returns (exit code or None on a timeout, report or None, log text)."""
    try:
        code, _, text = toolbox_json([str(toolbox), 'op', COOK_OPERATION, '--source', f'mesh={glb}', '--source',
                                      f'cook={document}', '--output-dir', str(out_dir)], timeout_s)
    except subprocess.TimeoutExpired:
        return None, None, f'{COOK_OPERATION} timed out after {timeout_s} s'
    report = Path(out_dir) / 'report.json'
    try:
        data = json.loads(report.read_text(encoding='utf-8')) if report.is_file() else None
    except ValueError:
        data = None
    return code, data, text


def skeleton_format(name):
    """The skeleton format record of the delivery contract: the runtime's binary .uzskel is delivered; the documented
    JSON .uzskeleton is not faked by a rename."""
    return {'item': 'skeleton', 'renamed': False,
            'documented': {'name': '.uzskeleton', 'format': 'JSON',
                           'where': ['AGENTS.override.md section 2 (Final folder)', 'Docs/Production-Spec.md step 10',
                                     'the skeletal mesh chapter of the UzEngine manual']},
            'delivered': {'name': f'SK_{name}.uzskel',
                          'format': 'UZSK v1 binary: bone name, int16 parent, local bind TRS, at most 256 bones'},
            'reason': ('the UzEngine runtime reads and writes the binary .uzskel (runtime/engine/animation/'
                       'skeleton_io.h, one of the engine headers the cook pins); no runtime source implements a JSON '
                       '.uzskeleton'),
            'decision': ('the toolbox writes the runtime formats with a pinned engine-header handshake '
                         '(Toolbox/README.md, Creature delivery)'),
            'pending': 'the docs or the runtime are aligned in the later UzEngine harmonisation step'}


def uzengine_set(name, texture_set, work, export_dir, glb, glb_textures, toolbox, uzpainter, engine_dir, timeout_s,
                 skip=None, opacity=None):
    """Step 5, the UzEngine set of the delivered GLB: the cook document (work/uzengine-cook.json), the pinned toolbox's
    delivery.cook_uzengine into export/uzengine/ (run_cook), its gates (final_delivery_stage.cook_checks, plus the cooked
    inputs equal to the images the GLB embeds) and the files for deliver/uzengine/. toolbox and uzpainter are the pins
    {path, sha256}, checked again here; skip is the reason not to cook (a failed export). The cook names the .uzmat and
    the .uztexture after the GLB material, so a GLB whose one material is not texture_set (--set) is refused before the
    cook and the cooked material name is checked again; a nonzero cook exit fails the set whatever its report says.
    opacity is the delivered Opacity map of a masked set: the cooked files must show its cut (mask_checks).
    Without an engine (engine_dir None) nothing is cooked and the record says so: made False, no pass or fail.
    Returns (the manifest's uzengine record, {key: (cooked file, path in deliver/)})."""
    if engine_dir is None:
        return {'schema': 'uzengine-set-v1', 'made': False, 'pass': None, 'reason': NO_UZENGINE, 'problems': []}, {}
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Pipeline.engine.final_delivery_stage import cook_binding, cook_checks, mask_checks
    cook_dir, document = export_dir / 'uzengine', work / 'uzengine-cook.json'
    glb_sha = sha256(glb) if glb.is_file() else None
    glb_materials = [m['material'] for m in glb_textures.get('materials', [])]
    problems = [f'not cooked: {skip}'] if skip else []
    problems += [f'the pinned {what} changed or vanished since the start of the stage: refused'
                 for what, pin in (('toolbox', toolbox), ('uzpainter', uzpainter))
                 if not skip and (not Path(pin['path']).is_file() or sha256(pin['path']) != pin['sha256'])]
    if not skip and glb_materials != [texture_set]:
        problems.append(f'the GLB material is {glb_materials}, not the texture set {texture_set!r}: the cook names the '
                        '.uzmat and the .uztexture after it, refused')
    code, report = None, None
    if not problems:
        document.write_text(json.dumps({'schema': COOK_SCHEMA, 'uzpainter_exe': str(uzpainter['path']),
                                        'engine_dir': str(engine_dir), 'skeleton_name': f'SK_{name}',
                                        'timeout_s': timeout_s, 'textures': True}, indent=1), encoding='utf-8')
        code, report, log = run_cook(toolbox['path'], glb, document, cook_dir, timeout_s + 120)
        (work / 'uzengine-cook.log').write_text(log, encoding='utf8')
        if report is None:
            problems.append(f'{COOK_OPERATION} wrote no report (exit {code}): {log[-800:]}')
        elif code != 0:
            problems.append(f'{COOK_OPERATION} exited {code}: a nonzero exit fails the cook whatever its report says: '
                            f'{log[-800:]}')
    checks = cook_checks(report, cook_dir, glb_sha, uzpainter['sha256'])
    cook_problems = checks.pop('problems')
    problems += cook_problems if report is not None else []
    embedded = {m['material']: {slot: v.get('sha256') for slot, v in m['slots'].items()}
                for m in glb_textures.get('materials', [])}
    cooked = [m for m in ((report or {}).get('textures') or {}).get('materials') or [] if isinstance(m, dict)]
    mismatched = [f'{m.get("name")}/{role}' for m in cooked
                  for role in ('base_color', 'normal', 'orm') + (('emissive',) if 'emissive' in embedded.get(m.get('name'), {}) else ())
                  if ((m.get('embedded_images') or {}).get(role) or {}).get('sha256')
                  != embedded.get(m.get('name'), {}).get(role)]
    checks['cook_inputs_match_glb'] = bool(cooked) and not mismatched
    if report is not None and not checks['cook_inputs_match_glb']:
        problems.append(f'the cooked inputs are not the images the GLB embeds: {mismatched or "no material"}')
    cooked_names = [m.get('name') for m in cooked]
    if report is not None and cooked_names != [texture_set]:
        problems.append(f'the cooked material is {cooked_names}, not the texture set {texture_set!r}')
    mask = mask_checks(cook_dir, texture_set, opacity) if opacity and report is not None else None
    if opacity:
        checks['mask_in_cooked_files'] = bool(mask) and not mask['problems']
        problems += mask['problems'] if mask else []
    files, materials = {}, {}
    if report is not None:
        files['uzengine_cook_report'] = (cook_dir / 'report.json', 'uzengine/cook-report.json')
        for key, part in (('uzengine_mesh', report.get('mesh')), ('uzengine_skeleton', report.get('skeleton'))):
            if isinstance(part, dict) and part.get('file'):
                files[key] = (cook_dir / part['file'], f'uzengine/{part["file"]}')
        for m in cooked:
            for item in (m.get('cook') if isinstance(m.get('cook'), dict) else {}).get('files') or []:
                if isinstance(item, dict) and item.get('path'):
                    binding = cook_binding(m.get('name'), item)
                    files[f'uzengine_{m.get("name")}_{binding}'] = (cook_dir / item['path'], f'uzengine/{item["path"]}')
                    materials.setdefault(str(m.get('name')), {})[binding] = f'uzengine_{m.get("name")}_{binding}'
    contract = (report or {}).get('engine_contract') or {}
    record = {'schema': 'uzengine-set-v1', 'made': True, 'pass': not problems, 'problems': problems, 'checks': checks,
              'operation': COOK_OPERATION, 'exit_code': code, 'folder': 'uzengine', 'lod': 0,
              'toolbox': {k: str(v) for k, v in toolbox.items()},
              'uzpainter': {k: str(v) for k, v in uzpainter.items()}, 'engine_dir': str(engine_dir),
              'cook_document': {'path': str(document), 'sha256': sha256(document) if document.is_file() else None},
              'input_glb': {'path': f'SKM_{name}.glb', 'sha256': glb_sha},
              'engine_contract': {k: contract.get(k) for k in ('commit', 'checked', 'drift', 'formats')},
              'keys': {'mesh': 'uzengine_mesh', 'skeleton': 'uzengine_skeleton', 'cook_report': 'uzengine_cook_report'},
              'materials': materials, **({'mask': mask} if opacity else {}),
              'format_discrepancies': [skeleton_format(name)],
              'not_cooked': ['LOD1..n: the toolbox cooks one LOD per file and UZMS v2 has a LOD table; how the engine '
                             'takes the LODs is part of the harmonisation'],
              'pending': PENDING['uzengine_harmonisation']}
    return record, files


UV_FLAGS = ('under_floor', 'flipped', 'folded', 'degenerate_uv', 'degenerate_geometry')
UV_MATCH_TOLERANCE = 1e-6   # metres and UV units: a LOD corner is a LOD0 vertex copied as is


def uv_point_distance(point, triangles):
    """Distance in UV from point (2,) to each triangle of triangles (k, 3, 2): 0 inside, else to the nearest edge (a
    degenerate sliver counts as its edges only)."""
    a, b = triangles, np.roll(triangles, -1, axis=1)
    edge, rel = b - a, point - a
    t = np.clip((rel * edge).sum(-1) / np.maximum((edge * edge).sum(-1), 1e-30), 0, 1)
    to_edges = np.linalg.norm(rel - t[..., None] * edge, axis=-1).min(-1)
    cross = edge[..., 0] * rel[..., 1] - edge[..., 1] * rel[..., 0]
    span = triangles[:, 1:] - triangles[:, :1]
    area = np.abs(span[:, 0, 0] * span[:, 1, 1] - span[:, 0, 1] * span[:, 1, 0])
    inside = ((cross >= 0).all(-1) | (cross <= 0).all(-1)) & (area > 1e-18)
    return np.where(inside, 0.0, to_edges)


def uv_islands_new_defects(islands, islands_lod0, triangles, triangles_lod0):
    """The uv.islands defects a LOD has that its LOD0 (measured with the same options) does not: a list of problems,
    empty when none; None when either report is missing. The LOD carries the LOD0's corner UVs, so the LOD0's own UV
    state (accepted at the UV stage) is the reference, never an absolute pass the LOD0 itself may not have (one
    accepted LOD0 had 113 triangles under the 1 px/cm floor). Totals alone could hide a new defect behind removed old
    ones, so:
    - per category (UV_FLAGS: under the density floor, flipped, folded, degenerate UV, degenerate geometry) the LOD has
      no more flagged triangles than the LOD0;
    - per triangle, every flagged LOD triangle lies inside the LOD0's flagged area of each of its categories: its three
      corners are corners of LOD0 triangles flagged with that category (same position and UV, UV_MATCH_TOLERANCE) and
      its UV centroid lies inside one of them (half a texel), so a new defect elsewhere fails even when the total drops;
      triangles and triangles_lod0 are the glb_triangles (positions, UVs) of the LOD and the LOD0, numbered as the
      reports number them (each report's triangle count must match its GLB);
    - close pairs, islands crossing a tile and islands on an invalid tile are reported by island number, renumbered
      between the LOD and the LOD0, so they cannot be located: none is allowed (absolute, as before);
    - the LOD's padding search is complete and each report's flagged list is complete (its length is the summary
      count)."""
    lod, base = islands or {}, islands_lod0 or {}
    if not lod.get('summary') or not base.get('summary'):
        return None
    problems = []
    for label, report, mesh in (('LOD', lod, triangles), ('LOD0', base, triangles_lod0)):
        listed, count = report.get('flagged_triangles'), report['summary'].get('flagged_triangles')
        if not isinstance(listed, list) or len(listed) != count:
            problems.append(f'the {label} report lists {len(listed) if isinstance(listed, list) else None} flagged '
                            f'triangles for a summary of {count}')
        if mesh is None or len(mesh[0]) != report['summary'].get('triangles'):
            problems.append(f'the {label} GLB has {None if mesh is None else len(mesh[0])} triangles for a report of '
                            f'{report["summary"].get("triangles")}: its flagged triangles cannot be located')
    summary = lod['summary']
    if summary.get('padding_complete') is not True:
        problems.append(f'padding search incomplete ({summary.get("padding_complete")})')
    for key in ('close_pairs', 'islands_crossing_tiles'):
        if summary.get(key) != 0:
            problems.append(f'{key} {summary.get(key)}')
    invalid = sum(1 for island in lod.get('islands', []) if island.get('invalid_tile'))
    if invalid:
        problems.append(f'{invalid} islands on an invalid tile')
    if problems:
        return problems
    (positions, uvs), (positions0, uvs0) = triangles, triangles_lod0
    options = lod.get('options') or {}
    half_texel = 0.5 / max(options.get('texture_width', 4096), options.get('texture_height', 4096))
    for flag in UV_FLAGS:
        flagged = [f['triangle'] for f in lod['flagged_triangles'] if f.get(flag)]
        reference = [f['triangle'] for f in base['flagged_triangles'] if f.get(flag)]
        if len(flagged) > len(reference):
            problems.append(f'{flag}: {len(flagged)} triangles, the LOD0 {len(reference)}')
        corners0 = np.concatenate([positions0[reference], uvs0[reference]], -1).reshape(-1, 5)
        outside = []
        for t in flagged:
            corners = np.concatenate([positions[t], uvs[t]], -1)
            at_corners = bool(len(corners0)) and bool(
                (np.abs(corners[:, None] - corners0[None]).max(-1) <= UV_MATCH_TOLERANCE).any(-1).all())
            if not at_corners or uv_point_distance(uvs[t].mean(0), uvs0[reference]).min() > half_texel:
                outside.append(t)
        if outside:
            problems.append(f'{flag}: {len(outside)} LOD triangles outside the LOD0 {flag} area '
                            f'(LOD triangles {outside[:10]})')
    return problems


def lod_checks(simplify, islands, validate, allowance_m, islands_lod0, triangles, triangles_lod0):
    """Pass/fail of one LOD from the three toolbox reports (geometry.simplify, uv.islands, geometry.validate) and the
    measured surface distance against the level's allowance (a fraction of the character height; the simplifier's own
    estimate is bounded by the same value through --max-error and is conservative: 0.0216 m estimated against
    0.0107 m measured at ratio 0.25 on the test body). uv.islands is judged against the LOD0's uv.islands report of the
    same options, per category and per flagged triangle (uv_islands_new_defects; triangles and triangles_lod0 are the
    glb_triangles of the LOD and the LOD0, None when unreadable): a delivered LOD0 can itself fail
    the absolute uv.islands pass (113 triangles under the 1 px/cm floor on one model), and then every LOD failed it
    whatever the simplifier did."""
    summary = (islands or {}).get('summary', {})
    measured = (simplify or {}).get('surface_distance', {}).get('max_m')
    failures = []
    if not simplify or simplify.get('diagnostics_pass') is not True:
        failures.append('geometry.simplify did not pass')
    if measured is None or not math.isfinite(measured) or measured > allowance_m:
        failures.append(f'measured surface distance {measured} m over the allowance {allowance_m:.4f} m')
    added = uv_islands_new_defects(islands, islands_lod0, triangles, triangles_lod0)
    if added is None:
        failures.append('uv.islands did not report on the LOD or the LOD0')
    elif added:
        failures.append(f'uv.islands, against the LOD0: {"; ".join(added)}')
    if not validate or validate.get('diagnostics_pass') is not True:
        failures.append('geometry.validate did not pass')
    return {'pass': not failures, 'failures': failures,
            'triangles': (simplify or {}).get('summary', {}).get('result_triangles'),
            'surface_distance_max_m': measured, 'surface_distance_allowance_m': allowance_m,
            'simplifier_error_estimate_m': (simplify or {}).get('summary', {}).get('simplifier_error_m'),
            'uv_flipped': summary.get('flipped_triangles'), 'uv_folded': summary.get('folded_triangles'),
            'uv_islands': summary.get('islands'), 'uv_close_pairs': summary.get('close_pairs'),
            'uv_flagged': summary.get('flagged_triangles'),
            'uv_islands_lod0': (islands_lod0 or {}).get('summary', {}).get('islands'),
            'uv_flagged_lod0': (islands_lod0 or {}).get('summary', {}).get('flagged_triangles'),
            'components': len((validate or {}).get('components', [])) or None}


def toolbox_self_report(exe, glb, folder):
    """The pinned toolbox's own counts of one mesh: the report of geometry.simplify at ratio 1.0, which keeps the mesh and
    counts its topology (source_validation) and UV defects (uv_defects.source)."""
    _, _, text = toolbox_json([exe, 'op', 'geometry.simplify', '--source', f'input={glb}', '--output-dir', str(folder),
                               '--ratio', '1.0', '--max-overlap-candidates', str(LOD_OVERLAP_CANDIDATES)])
    path = folder / 'report.json'
    return (json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None), text


def collapse_verdict(report, base, distance, target, allowance_m):
    """The geometry.simplify verdict on a mesh made by lod_collapse.py, for lod_checks: the rule of the toolbox (target met,
    measured distance within the allowance, no topology defect and no UV defect beyond the LOD0's) on the toolbox's own
    counts of the level and of the LOD0 (toolbox_self_report) and the distance of blender_distance. Never on the report of
    lod_collapse.py."""
    if not report or not base or not distance:
        return None
    level, lod0 = report['source_validation'], base['source_validation']
    uv, uv0 = report['uv_defects']['source'], base['uv_defects']['source']
    defects = [f'{key} {level[key]} against {lod0[key]}' for key in
               ('inconsistent_winding_edges', 'non_manifold_edges', 'repeated_index_triangles', 'zero_area_triangles')
               if level[key] > lod0[key]]
    defects += [f'{key} {level[key]} against {lod0[key]}' for key in ('boundary_edges', 'components') if level[key] != lod0[key]]
    defects += [f'{key} {uv[key]} against {uv0[key]}' for key in
                ('degenerate_uv_triangles', 'flipped_triangles', 'folded_triangles', 'overlap_pairs', 'under_floor_triangles')
                if uv[key] > uv0[key]]
    if not (uv['overlap_complete'] and uv0['overlap_complete']):
        defects.append('the UV overlap search is not complete')
    if level['triangles'] > target:
        defects.append(f'{level["triangles"]} triangles, target {target}')
    return {'diagnostics_pass': not defects and distance['max_m'] <= allowance_m, 'defects': defects,
            'summary': {'result_triangles': level['triangles'], 'target_triangles': target, 'simplifier_error_m': None},
            'surface_distance': distance, 'uv_defects': {'source': uv0, 'result': uv},
            'source_validation': lod0, 'result_validation': level}


COLLAPSE_CAP = 96            # lod_collapse.CAP, the triangles its table has room for round one vertex
WIDER = ('import sys; from pathlib import Path; script = Path(sys.argv[1]); sys.path.insert(0, str(script.parent)); '
         'tool = __import__(script.stem); tool.CAP = int(sys.argv[2]); sys.exit(tool.main(sys.argv[3:]))')


def collapse_level(exe, script, static_glb, skinned_glb, base, folder, ratio, allowance_m, target):
    """One LOD by lod_collapse.py, the script pin {path, sha256}, on its own interpreter flags (no system site-packages).
    Returns (exit, collapse_verdict or None, text); the mesh is folder/simplify/simplified.glb, absent on any failure.
    A mesh with more than COLLAPSE_CAP triangles round one vertex (98 on the roof of the hooked serpent) runs the same
    script with a table four times as wide as that fan: the fan grows while its neighbours collapse onto it."""
    mesh = folder / 'simplify' / 'simplified.glb'
    mesh.parent.mkdir(parents=True, exist_ok=True)
    fan = int(np.unique(glb_triangles(static_glb)[0].reshape(-1, 3), axis=0, return_counts=True)[1].max())
    start = [script['path']] if fan <= COLLAPSE_CAP else ['-c', WIDER, script['path'], str(4 * fan)]
    made = subprocess.run([sys.executable, '-S', '-E', *start, str(static_glb), str(skinned_glb), str(mesh),
                           str(ratio)], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=1800)
    text = made.stdout + made.stderr
    if made.returncode or not mesh.is_file():
        mesh.unlink(missing_ok=True)
        return made.returncode or 1, None, text
    report, told = toolbox_self_report(exe, mesh, folder / 'toolbox-counts')
    config, measured = folder / 'distance-config.json', folder / 'distance.json'
    config.write_text(json.dumps({'lod0': str(static_glb), 'lod': str(mesh), 'out': str(measured)}), encoding='utf-8')
    run_ = blender(['--python', str(Path(__file__).resolve()), '--', '--blender-distance', str(config)], 1800)
    distance = json.loads(measured.read_text(encoding='utf-8')) if measured.is_file() else None
    verdict = collapse_verdict(report, base, distance, target, allowance_m)
    if verdict:
        verdict['collapse'] = {**json.loads(made.stdout[:made.stdout.index('\n')]), 'widest_fan_lod0': fan}
        (folder / 'simplify' / 'report.json').write_text(json.dumps(verdict, indent=1), encoding='utf-8')
    return 0, verdict, text + told + run_.stdout + run_.stderr


def lod_levels(work, export_dir, name, static_glb, textured, ratios, allowances_m, toolbox, lod0_glb=None, collapse=None,
               routes=None):
    """LOD1..n of the delivered mesh by the toolbox build toolbox {path, sha256} pinned for this run
    (--lod-toolbox):
    geometry.simplify --ratio R --uv-weight 10 --max-error E on the LOD0 geometry, E the level's allowance (a fraction
    of the character height; the measured surface distance is gated by the same value, see lod_checks; a level whose
    simplifier estimate hits E before the target fails geometry.simplify), every level re-checked with uv.islands
    (against the LOD0's own uv.islands report, work/lod0-uv-islands.json, per category and per flagged triangle located
    in both GLBs: uv_islands_new_defects) and geometry.validate of the same build, the
    LOD0 weights carried onto each level (nearest LOD0 vertex, in Blender) and the skinned level exported by
    export_split_regions_blender.py as SKM_<Name>_LOD<n>.fbx/.glb. geometry.simplify gets an overlap budget of
    LOD_OVERLAP_CANDIDATES: the toolbox default (2,000,000) ran out on a LOD0 of 42,712 triangles, which makes its UV
    gate inconclusive and fails the level. The pin is checked again before and after each
    level's toolbox runs and recorded in every level (toolbox): a build that changed or vanished fails the level. With
    lod0_glb, the delivered LOD0, every level's GLB binds the same material: the same images, alpha mode, cutoff and
    sides (material_binding).

    With collapse, the pin {path, sha256} of lod_collapse.py (--lod-route collapse), that script makes the mesh of every level,
    or of the levels whose route in routes is 'collapse', in
    the place of geometry.simplify; the checks, their limits and the toolbox that runs them are the same (collapse_verdict),
    and a level it cannot make fails: the other route never takes over."""
    def triangles_of(glb):
        try:
            return glb_triangles(glb)
        except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error):
            return None                              # lod_checks fails the level: its flagged triangles cannot be located

    levels = []
    exe = str(toolbox['path'])
    islands_lod0 = triangles_lod0 = None
    if ratios and pin_holds(toolbox):
        triangles_lod0 = triangles_of(static_glb)
        _, islands_lod0, text = toolbox_json([exe, 'op', 'uv.islands', '--source', f'input={static_glb}', *LOD_UV_ISLANDS])
        work.mkdir(parents=True, exist_ok=True)
        (work / 'lod0-uv-islands.json').write_text(json.dumps(islands_lod0, indent=1) if islands_lod0 else text,
                                                   encoding='utf8')
        base = toolbox_self_report(exe, static_glb, work / 'lod0-toolbox-counts')[0] if collapse else None
    pinned_collapse = collapse
    for n, (ratio, allowance) in enumerate(zip(ratios, allowances_m), 1):
        collapse = pinned_collapse if not routes or routes[n - 1] == 'collapse' else None
        folder = work / f'lod{n}'
        folder.mkdir(parents=True, exist_ok=True)
        level = {'level': n, 'ratio': ratio, 'pass': False, 'failures': [],
                 'toolbox': {'path': exe, 'sha256': toolbox['sha256']}}
        if not pin_holds(toolbox):
            level['failures'].append(f'the pinned LOD toolbox {exe} changed or vanished since the start of the stage: '
                                     'refused')
            levels.append(level)
            continue
        if collapse:
            level['route'] = {'collapse': collapse}
            if not pin_holds(collapse):
                level['failures'].append(f'the pinned {collapse["path"]} changed since the start of the stage: refused')
                levels.append(level)
                continue
            code, simplify, text = collapse_level(exe, collapse, static_glb, lod0_glb, base, folder, ratio, allowance,
                                                  int(len(triangles_lod0[0]) * ratio) if triangles_lod0 else 0)
        else:
            code, simplify, text = toolbox_json([exe, 'op', 'geometry.simplify', '--source', f'input={static_glb}',
                                                 '--output-dir', str(folder / 'simplify'), '--ratio', str(ratio),
                                                 '--uv-weight', '10', '--max-error', str(allowance),
                                                 '--max-overlap-candidates', str(LOD_OVERLAP_CANDIDATES)])
            report_path = folder / 'simplify' / 'report.json'
            if report_path.is_file():
                simplify = json.loads(report_path.read_text(encoding='utf-8'))
        (folder / 'simplify.log').write_text(text, encoding='utf8')
        simplified = folder / 'simplify' / 'simplified.glb'
        if not simplified.is_file():
            level['failures'].append(f'lod_collapse.py wrote no mesh (exit {code}): {text.strip()[-300:]}' if collapse else
                                     f'geometry.simplify wrote no mesh (exit {code})')
            levels.append(level)
            continue
        _, islands, text = toolbox_json([exe, 'op', 'uv.islands', '--source', f'input={simplified}', *LOD_UV_ISLANDS])
        (folder / 'uv-islands.json').write_text(json.dumps(islands, indent=1) if islands else text, encoding='utf8')
        _, validate, text = toolbox_json([exe, 'op', 'geometry.validate', '--source', f'input={simplified}'])
        (folder / 'geometry-validate.json').write_text(json.dumps(validate, indent=1) if validate else text, encoding='utf8')
        level.update(lod_checks(simplify, islands, validate, allowance, islands_lod0, triangles_of(simplified),
                                triangles_lod0))
        if not pin_holds(toolbox):
            level['failures'].append(f'the pinned LOD toolbox {exe} changed during the level: its reports are not '
                                     'traceable to the pin')
        config = folder / 'lod-config.json'
        config.write_text(json.dumps({'textured': str(textured), 'simplified': str(simplified),
                                      'name': f'{name}_LOD{n}', 'blend': str(folder / 'lod.blend'),
                                      'receipt': str(folder / 'weights.json')}), encoding='utf-8')
        carried = blender(['--python', str(Path(__file__).resolve()), '--', '--blender-lod', str(config)], 1800)
        (folder / 'weights.log').write_text(carried.stdout + carried.stderr, encoding='utf8')
        if carried.returncode or not (folder / 'weights.json').is_file():
            level['failures'].append(f'weight carry exit {carried.returncode}: {(carried.stdout + carried.stderr)[-500:]}')
            level['pass'] = False
            levels.append(level)
            continue
        weights = json.loads((folder / 'weights.json').read_text(encoding='utf-8'))
        level['weights'] = weights
        if weights.get('unweighted_vertices'):
            level['failures'].append(f'{weights["unweighted_vertices"]} LOD vertices without weights')
        exported = blender(['--python', str(EXPORT), '--', '--rig', str(folder / 'lod.blend'), '--out',
                            str(export_dir / f'lod{n}'), '--format', 'both', '--name', f'{name}_LOD{n}'], 1800)
        (folder / 'export.log').write_text(exported.stdout + exported.stderr, encoding='utf8')
        split_path = export_dir / f'lod{n}' / 'split-report.json'
        split = json.loads(split_path.read_text(encoding='utf-8')) if split_path.is_file() else {}
        level['export_status'] = split.get('status')
        level['fbx'] = str(export_dir / f'lod{n}' / f'SKM_{name}_LOD{n}.fbx')
        level['glb'] = str(export_dir / f'lod{n}' / f'SKM_{name}_LOD{n}.glb')
        if split.get('status') != 'pass' or not Path(level['fbx']).is_file() or not Path(level['glb']).is_file():
            level['failures'].append(f'LOD export failed: {split.get("failures", exported.returncode)}')
        elif lod0_glb:
            binding = material_binding(level['glb'])
            level['material_equals_lod0'] = binding is not None and binding == material_binding(lod0_glb)
            if not level['material_equals_lod0']:
                level['failures'].append('the LOD GLB does not bind the LOD0 material (images, alpha mode, cutoff, sides)')
        level['pass'] = not level['failures']
        levels.append(level)
    return levels


def receipt(split, prepare, contract_height, tolerance, export_dir, parts_requested, delivery, lods=None, lod_count=None,
            lod_toolbox=None):
    """The engine receipt from the export's split-report.json, the prepare measurements, the delivery manifest (with
    its GLB texture check and uzengine record) and the LOD levels with the pinned toolbox {path, sha256} they ran on."""
    combined = split.get('combined') or {}
    files = {k: file_entry(export_dir, v) for k, v in (combined.get('files') or {}).items()}
    expected = {'fbx', 'glb'}
    files_missing = sorted(expected - {k for k, v in files.items() if v['bytes'] > 0})
    height = prepare['height_m']
    error = abs(height - contract_height) / contract_height if contract_height else None
    no_texture = [m['material'] for m in prepare['materials'] if not m.get('base_color_image')]
    faces_source = split.get('faces_source', 0)
    result = {'schema': 'engine-receipt-v1', 'status': 'fail', 'name': split.get('name'), 'split': bool(split.get('split')),
              'export_status': split.get('status'), 'faces_source': faces_source,
              'combined': {'object': combined.get('object'), 'faces': combined.get('faces'), 'tris': combined.get('tris'),
                           'vertex_groups': combined.get('vertex_groups'),
                           'material_sections': combined.get('material_sections'), 'files': files},
              'faces_missing': faces_source - (combined.get('faces') or 0), 'files_missing': len(files_missing),
              'files_missing_names': files_missing, 'materials': prepare['materials'],
              'materials_without_texture': no_texture, 'materials_without_texture_count': len(no_texture),
              'height_m': height, 'contract_height_m': contract_height, 'height_error_fraction': error,
              'height_tolerance': tolerance, 'bounds_m': prepare['bounds_m'], 'renders': prepare['renders'],
              'delivery': {'files': sorted(delivery['files']), 'missing': delivery['missing'],
                           'pending': delivery['pending'], 'delivery_px': delivery.get('delivery_px'),
                           'textures': {k: {'delivery_px': v.get('px'), 'master_px': v['master']['px']}
                                        for k, v in delivery['files'].items() if 'master' in v}},
              'delivery_files_missing': len(delivery['missing']), 'unreal_import': UNREAL_NOTE,
              'lods': {'count': len(lods or []), 'expected': lod_count, 'toolbox': lod_toolbox,
                       'passed': sum(1 for l in (lods or []) if l.get('pass')),
                       'failed': sum(1 for l in (lods or []) if not l.get('pass')),
                       'levels': [{k: v for k, v in l.items() if k != 'weights'} for l in (lods or [])]},
              'failures': []}
    glb_check, uzengine = delivery.get('glb_textures') or {}, delivery.get('uzengine') or {}
    result['glb_textures'] = {'pass': glb_check.get('pass') is True,
                              'problems': glb_check.get('problems', ['not checked']),
                              'materials': glb_check.get('materials', [])}
    no_engine = uzengine.get('made') is False
    result['uzengine'] = {'status': 'not made' if no_engine else 'pass' if uzengine.get('pass') is True else 'fail',
                          'reason': uzengine.get('reason'), **(uzengine.get('checks') or {}),
                          'problems': uzengine.get('problems', ['not cooked']),
                          'files': sorted(k for k in delivery['files'] if k.startswith('uzengine_')),
                          'toolbox': uzengine.get('toolbox'), 'uzpainter': uzengine.get('uzpainter'),
                          'format_discrepancies': uzengine.get('format_discrepancies', [])}
    failures = result['failures']
    if glb_check.get('pass') is not True:
        failures.append(f'the GLB does not carry the delivered maps: {glb_check.get("problems") or "not checked"}')
    if uzengine.get('pass') is not True and not no_engine:
        failures.append(f'UzEngine set: {uzengine.get("problems") or "not cooked"}')
    if lod_count is not None and (result['lods']['count'] != lod_count or result['lods']['failed']):
        failures.append(f'LODs: {result["lods"]["passed"]} of {lod_count} passed: '
                        + '; '.join(f'LOD{l["level"]}: {l["failures"]}' for l in (lods or []) if not l.get('pass')))
    if split.get('status') != 'pass':
        failures.append(f'export failed: {split.get("failures")}')
    if result['faces_missing']:
        failures.append(f'{result["faces_missing"]} faces missing from the combined mesh')
    if files_missing:
        failures.append(f'files missing or empty: {files_missing}')
    if no_texture:
        failures.append(f'materials without a BaseColor texture: {no_texture}')
    if error is None or error > tolerance:
        failures.append(f'height {height:.3f} m against the contract {contract_height} m (tolerance {tolerance:.0%})')
    if delivery['missing']:
        failures.append(f'delivery set incomplete: {delivery["missing"]}')
    if len(prepare['renders']) != len(VIEWS):
        failures.append(f'{len(prepare["renders"])} of {len(VIEWS)} renders')
    if parts_requested:
        parts = split.get('parts') or {}
        result['parts'] = {p: {'faces': e['faces'], 'files': {k: file_entry(export_dir, v) for k, v in e.get('files', {}).items()}}
                           for p, e in parts.items()}
        if not parts or any(not e['faces'] for e in parts.values()):
            failures.append('a delivery part is empty')
        if split.get('every_face_in_exactly_one_part') is not True:
            failures.append('a face is missing from the parts or in two parts')
    elif split.get('split'):
        failures.append('a split was exported without --parts')
    result['status'] = 'pass' if not failures else 'fail'
    return result


def rom_board(unreal_out, tile_height=768):
    """The review board of an engine_check.py --rom-rig run: the seven MRQ frames its
    passing receipt <unreal_out>/export/engine-receipt.json names in rom.renders (rest and the six ROM poses in the order
    of the receipt's pose set, rom_contract.pose_names, each the centered frame review/unreal-<frame>.png with the
    SHA-256 the receipt records and the frame its actor sample read back), scaled to tile_height and labelled with pose and frame, side by side in
    <unreal_out>/review/board.png. A review convenience composed from the registered frames, never a new render: the
    frames stay the authoritative evidence and the receipt's visual_review / rom.skinning_visual_review stay pending for
    the review. Returns (board path or None, problems); nothing is written when there is a problem."""
    from PIL import Image, ImageDraw, ImageFont
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Pipeline.engine.rom_contract import HOLD, pose_names
    unreal_out = Path(unreal_out).resolve()
    path = unreal_out / 'export/engine-receipt.json'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, [f'no readable engine receipt {path}: {exc!r}']
    rom = data.get('rom') if isinstance(data.get('rom'), dict) else {}
    renders = rom.get('renders') if isinstance(rom.get('renders'), dict) else {}
    samples = rom.get('actor_samples') if isinstance(rom.get('actor_samples'), dict) else {}
    try:
        poses = pose_names(rom)
    except ValueError as exc:
        return None, [str(exc)]
    problems = []
    if data.get('status') != 'pass':
        problems.append(f'the engine receipt did not pass (status {data.get("status")!r}): no board of a failed check')
    if rom.get('status') != 'pass':
        problems.append('the receipt carries no passing engine ROM (rom.status): engine_check.py runs with --rom-rig '
                        '--require-rom')
    if set(renders) != set(poses):
        problems.append(f'the receipt renders {sorted(renders)}, not exactly the poses {list(poses)}')
    frames = []
    for index, pose in enumerate(poses):
        frame = index * HOLD + HOLD // 2
        image = unreal_out / 'review' / f'unreal-{frame:04d}.png'
        entry = renders.get(pose) if isinstance(renders.get(pose), dict) else {}
        sample = samples.get(pose) if isinstance(samples.get(pose), dict) else {}
        if Path(str(entry.get('path', ''))).name != image.name or sample.get('frame') != frame:
            problems.append(f'{pose}: the receipt names {entry.get("path")!r} at frame {sample.get("frame")!r}, not '
                            f'{image.name} at frame {frame}')
        elif not image.is_file():
            problems.append(f'{pose}: {image} is missing')
        elif sha256(image) != entry.get('sha256'):
            problems.append(f'{pose}: {image.name} changed since the receipt (its SHA-256 differs)')
        frames.append((pose, frame, image))
    if problems:
        return None, problems
    tiles = []
    for pose, frame, image in frames:
        with Image.open(image) as opened:
            rgb = opened.convert('RGB')
        width = max(1, round(rgb.width * tile_height / rgb.height))
        tiles.append((f'{pose}  frame {frame}  ({image.name})', rgb.resize((width, tile_height), Image.LANCZOS)))
    band, font = 36, ImageFont.load_default(size=22)
    board = Image.new('RGB', (sum(tile.width for _, tile in tiles), band + tile_height), 'white')
    draw, x = ImageDraw.Draw(board), 0
    for label, tile in tiles:
        board.paste(tile, (x, band))
        draw.text((x + 8, 6), label, fill='black', font=font)
        x += tile.width
    target = unreal_out / 'review/board.png'
    board.save(target)
    return target, []


# ---- inside Blender ----------------------------------------------------------------------------------------------
def part_coincident(me):
    """Two sheets that touch at a vertex have two vertices at one point. A tool that welds by position joins them, an edge
    between two such places then has four faces, and geometry.validate refuses every LOD of the mesh. On the mesh me, the source of the LODs and never the delivered one, all but one of the vertices at such a
    place move 0.1 mm into their own sheet. Returns how many moved; a mesh without such an edge stays as it is."""
    at, faces, near = {}, {}, {}
    for v in me.vertices:
        at.setdefault(tuple(v.co), []).append(v.index)
    place = {i: k for k, same in enumerate(at.values()) for i in same}
    for p in me.polygons:
        for a, b in p.edge_keys:
            edge = tuple(sorted((place[a], place[b])))
            faces[edge] = faces.get(edge, 0) + 1
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    crowded = {k for edge, n in faces.items() if n > 2 for k in edge}
    moves = {}
    for k, same in enumerate(at.values()):
        for i in same[1:] if k in crowded else ():
            co = me.vertices[i].co
            moves[i] = co + (sum((me.vertices[j].co for j in near[i]), co * 0) / len(near[i]) - co).normalized() * 1e-4
    for i, co in moves.items():
        me.vertices[i].co = co
    return len(moves)


def blender_prepare(config_path):
    import bpy
    import numpy as np
    sys.path.insert(0, str(ROOT / 'Pipeline/render'))
    import blender_render_standard as standard
    c = json.loads(Path(config_path).read_text(encoding='utf-8'))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.open_mainfile(filepath=c['rig'], load_ui=False)
    skinned = [o for o in bpy.data.objects if o.type == 'MESH'
               and any(m.type == 'ARMATURE' and m.object for m in o.modifiers)]
    if len(skinned) != 1:
        raise SystemExit(f'one skinned mesh expected, found {[o.name for o in skinned]}')
    mesh = skinned[0]
    arm = next(m.object for m in mesh.modifiers if m.type == 'ARMATURE' and m.object)
    slots = [m for m in mesh.data.materials]
    if len(slots) != 1 or slots[0] is None:
        raise SystemExit(f'{mesh.name}: one material (one texture set) expected, found {[m.name if m else None for m in slots]}')

    def image(path, colorspace):
        img = bpy.data.images.load(str(Path(path).resolve()), check_existing=True)
        img.colorspace_settings.name = colorspace
        return img

    def gltf_output_group():
        """The glTF exporter's 'glTF Material Output' group (io_scene_gltf2 material_helpers) with its Occlusion input:
        fed by the ORM's R, the GLB declares the ORM image as the occlusion texture too (render and FBX ignore it)."""
        group = bpy.data.node_groups.get('glTF Material Output')
        if group is None:
            group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            group.nodes.new('NodeGroupInput')
            group.nodes.new('NodeGroupOutput')
        if not any(i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.name == 'Occlusion'
                   for i in group.interface.items_tree):
            group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        return group

    materials = []
    for mat in slots:
        mat.use_nodes = True
        # one-sided, as the Unreal material of an opaque set (engine_check.py judge), two-sided for a masked one and with --two-sided: the
        # glTF exporter writes doubleSided from this flag (Blender's default False exports doubleSided true) and the
        # UzEngine cook derives the .uzmat twoSided from the GLB; Cycles renders and the FBX ignore it
        mat.use_backface_culling = 'alpha_cutoff' not in c and not c.get('two_sided')
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        base = nt.nodes.new('ShaderNodeTexImage')
        base.image = image(c['basecolor'], 'sRGB')
        nt.links.new(base.outputs['Color'], bsdf.inputs['Base Color'])
        if 'alpha_cutoff' in c:
            # 1 - (alpha < cutoff): the node pair the glTF exporter writes as alphaMode MASK with that alphaCutoff
            base.image.alpha_mode = 'CHANNEL_PACKED'                      # the colour under the cut stays as painted
            below, kept = nt.nodes.new('ShaderNodeMath'), nt.nodes.new('ShaderNodeMath')
            below.operation, kept.operation = 'LESS_THAN', 'SUBTRACT'
            below.inputs[1].default_value, kept.inputs[0].default_value = c['alpha_cutoff'], 1.0
            nt.links.new(base.outputs['Alpha'], below.inputs[0])
            nt.links.new(below.outputs['Value'], kept.inputs[1])
            nt.links.new(kept.outputs['Value'], bsdf.inputs['Alpha'])
        orm = nt.nodes.new('ShaderNodeTexImage')
        orm.image = image(c['orm'], 'Non-Color')
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(orm.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
        gltf = nt.nodes.new('ShaderNodeGroup')
        gltf.node_tree = gltf_output_group()
        nt.links.new(sep.outputs['Red'], gltf.inputs['Occlusion'])
        normal = nt.nodes.new('ShaderNodeTexImage')
        normal.image = image(c['normal'], 'Non-Color')
        nmap = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(normal.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
        materials.append({'material': mat.name, 'base_color_image': base.image.filepath,
                          'normal_image': normal.image.filepath, 'orm_image': orm.image.filepath})
        if c.get('emissive'):
            emissive = nt.nodes.new('ShaderNodeTexImage')
            emissive.image = image(c['emissive'], 'sRGB')
            nt.links.new(emissive.outputs['Color'], bsdf.inputs['Emission Color'])
            bsdf.inputs['Emission Strength'].default_value = 1.0          # exported as emissiveFactor 1
            materials[-1]['emissive_image'] = emissive.image.filepath
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    co = np.array([mesh.matrix_world @ v.co for v in evaluated.data.vertices])
    lo, hi = co.min(0), co.max(0)
    # the rest data of the exported skeleton (the SKM exporter's bone policy) for the engine check's judge, in metres
    # before the export fix, as export_skm_blender.py's skm_rest.json
    sys.path.insert(0, str(ROOT))
    from Pipeline.engine.export_split_regions_blender import load_export_bone_names
    selected = load_export_bone_names()(arm.data.bones, [])
    bones = {b.name: {'parent': b.parent.name if b.parent else None,
                      'head': [float(v) for v in (arm.matrix_world @ b.head_local)],
                      'matrix_local': [list(map(float, r)) for r in (arm.matrix_world @ b.matrix_local)]}
             for b in arm.data.bones if b.name in selected}
    bpy.ops.wm.save_as_mainfile(filepath=c['textured'])
    # the LOD0 geometry alone (no skin, no materials) for the toolbox simplifier: metres, glTF Y up
    parted = part_coincident(mesh.data)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is mesh)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.export_scene.gltf(filepath=c['static_glb'], export_format='GLB', use_selection=True, export_yup=True,
                              export_normals=True, export_texcoords=True, export_materials='NONE',
                              export_animations=False, export_skins=False, export_apply=False)

    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = o is not mesh
    standard.apply(str(ROOT / 'Pipeline/render/Render-Comparison-Standard.json'), scene, preset='ref_match')
    standard.use_gpu(scene)
    scene.render.resolution_x = scene.render.resolution_y = c['resolution']
    cam = bpy.data.objects.new('EngineCam', bpy.data.cameras.new('EngineCam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_end = 'ORTHO', 100
    centre = (lo + hi) / 2
    cam.data.ortho_scale = float(max(hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1])) * 1.1
    renders = []
    for view, (direction, rotation) in VIEWS.items():
        cam.location = tuple(centre + np.array(direction) * 10.0)
        cam.rotation_euler = rotation
        path = Path(c['review']) / f'engine-{view}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        renders.append(str(path))
    Path(c['prepare']).write_text(json.dumps({
        'mesh': mesh.name, 'armature': arm.name, 'faces': len(mesh.data.polygons), 'materials': materials,
        'tris': sum(len(p.vertices) - 2 for p in mesh.data.polygons), 'verts': len(mesh.data.vertices),
        'lod_source_vertices_parted': parted, 'bones': bones, 'bounds_m': {'min': lo.round(5).tolist(), 'max': hi.round(5).tolist()},
        'height_m': round(float(hi[2] - lo[2]), 5), 'renders': renders}, indent=1), encoding='utf-8')
    print('ENGINE_PREPARED', mesh.name, flush=True)


def blender_lod(config_path):
    """One LOD level: the toolbox's simplified GLB bound to the LOD0 armature with the LOD0 material and the weights of
    the nearest LOD0 vertex (rest pose), saved as a one-skinned-mesh .blend for export_split_regions_blender.py."""
    import bpy
    from mathutils import Matrix
    from mathutils.kdtree import KDTree
    c = json.loads(Path(config_path).read_text(encoding='utf-8'))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.open_mainfile(filepath=c['textured'], load_ui=False)
    lod0 = next(o for o in bpy.data.objects if o.type == 'MESH'
                and any(m.type == 'ARMATURE' and m.object for m in o.modifiers))
    arm = next(m.object for m in lod0.modifiers if m.type == 'ARMATURE' and m.object)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=c['simplified'])
    imported = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in imported if o.type == 'MESH']
    if len(meshes) != 1:
        raise SystemExit(f'the simplified GLB holds {len(meshes)} meshes, expected one')
    lod = meshes[0]
    bpy.context.view_layer.update()
    lod.data.transform(lod.matrix_world)
    lod.parent = None
    lod.matrix_world = Matrix.Identity(4)
    for o in imported:
        if o is not lod:
            bpy.data.objects.remove(o, do_unlink=True)
    lod.data.materials.clear()
    lod.data.materials.append(lod0.data.materials[0])
    for p in lod.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    kd = KDTree(len(lod0.data.vertices))
    for v in lod0.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    names = {g.index: g.name for g in lod0.vertex_groups}
    lod.vertex_groups.clear()
    groups = {name: lod.vertex_groups.new(name=name) for name in names.values()}
    unweighted, farthest = 0, 0.0
    for v in lod.data.vertices:
        _, index, distance = kd.find(v.co)
        farthest = max(farthest, distance)
        source = lod0.data.vertices[index].groups
        if not source:
            unweighted += 1
        for g in source:
            groups[names[g.group]].add([v.index], g.weight, 'REPLACE')
    lod.parent = arm
    lod.matrix_parent_inverse = Matrix.Identity(4)
    modifier = lod.modifiers.new('Armature', 'ARMATURE')
    modifier.object = arm
    modifier.use_vertex_groups = True
    lod.name = lod.data.name = c['name']
    bpy.data.objects.remove(lod0, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=c['blend'])
    Path(c['receipt']).write_text(json.dumps({
        'object': lod.name, 'vertices': len(lod.data.vertices), 'faces': len(lod.data.polygons),
        'tris': sum(len(p.vertices) - 2 for p in lod.data.polygons), 'vertex_groups': len(lod.vertex_groups),
        'unweighted_vertices': unweighted, 'max_nearest_lod0_distance_m': round(farthest, 6),
        'method': 'weights of the nearest LOD0 vertex (rest pose)'}, indent=1), encoding='utf-8')
    print('LOD_BOUND', lod.name, flush=True)


def blender_distance(config_path):
    """Largest two-sided distance between the surfaces of the LOD0 and a level: LOD_DISTANCE_SAMPLES area-weighted points
    per side, every vertex and every triangle centre, each to the nearest point of the other surface."""
    from mathutils.bvhtree import BVHTree
    c = json.loads(Path(config_path).read_text(encoding='utf-8'))
    meshes = [glb_triangles(c[key])[0] for key in ('lod0', 'lod')]

    def tree(mesh):
        return BVHTree.FromPolygons(mesh.reshape(-1, 3).tolist(), np.arange(len(mesh) * 3).reshape(-1, 3).tolist())

    def points(mesh, seed):
        rng = np.random.default_rng(seed)
        area = np.linalg.norm(np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0]), axis=1)
        chosen = mesh[rng.choice(len(mesh), LOD_DISTANCE_SAMPLES, p=area / area.sum())]
        at = rng.random((LOD_DISTANCE_SAMPLES, 2))
        over = at.sum(1) > 1
        at[over] = 1 - at[over]
        inside = (chosen[:, 0] + at[:, :1] * (chosen[:, 1] - chosen[:, 0]) + at[:, 1:] * (chosen[:, 2] - chosen[:, 0]))
        return np.concatenate([inside, np.unique(mesh.reshape(-1, 3), axis=0), mesh.mean(1)])

    trees = [tree(m) for m in meshes]
    sides = [np.array([trees[1 - k].find_nearest(p)[3] for p in points(meshes[k], k + 1).tolist()]) for k in (0, 1)]
    both = np.concatenate(sides)
    Path(c['out']).write_text(json.dumps({
        'max_m': float(both.max()), 'p95_m': float(np.percentile(both, 95)), 'samples': len(both),
        'source_to_result_max_m': float(sides[0].max()), 'result_to_source_max_m': float(sides[1].max()),
        'measured_by': 'engine_export_stage.py blender_distance'}, indent=1), encoding='utf-8')
    print('LOD_DISTANCE', float(both.max()), flush=True)


# ---- stage --------------------------------------------------------------------------------------------------------
def blender(argv, timeout_s):
    return subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', *argv],
                          capture_output=True, text=True, encoding='utf8', errors='replace', timeout=timeout_s)


def run(a):
    out = Path(a.out).resolve()
    inputs = {k: Path(v).resolve() for k, v in (('rig', a.rig), ('basecolor', a.basecolor), ('normal', a.normal),
                                                ('orm', a.orm), ('contract', a.contract), ('high', a.high),
                                                ('spp', a.spp))}
    if a.emissive:
        inputs['emissive'] = Path(a.emissive).resolve()
    if a.opacity:
        inputs['opacity'] = Path(a.opacity).resolve()
    parts = Path(a.parts).resolve() if a.parts else None
    if parts:
        inputs['parts'] = parts
    missing = [str(p) for p in inputs.values() if not p.is_file() or not p.stat().st_size]
    try:
        name = safe_name(a.name)
        if len([s for s in a.set.split(',') if s]) != 1 or safe_name(a.set) != a.set:
            raise ValueError(f'one safe texture set expected, not {a.set!r}')
        contract_height = float(json.loads(inputs['contract'].read_text(encoding='utf-8'))['height_m'])
    except (ValueError, KeyError, OSError) as exc:
        print(f'INVALID: {exc}')
        return 2
    if missing or not 0 < a.height_tolerance < 1 or a.delivery_px < 64:
        print(f'INVALID: missing inputs {missing}' if missing else 'INVALID: --height-tolerance must be in (0, 1)')
        return 2
    try:
        lod_ratios = [float(r) for r in a.lod_ratios.split(',') if r]
        lod_fractions = [float(f) for f in a.lod_error_fractions.split(',') if f]
        if len(lod_ratios) != len(lod_fractions) or any(not 0 < r < 1 for r in lod_ratios) or any(f <= 0 for f in lod_fractions):
            raise ValueError
    except ValueError:
        print('INVALID: --lod-ratios needs ratios in (0, 1) and --lod-error-fractions one positive fraction per ratio')
        return 2
    lod_routes = a.lod_route.split(',')
    lod_routes = lod_routes * len(lod_ratios) if len(lod_routes) == 1 else lod_routes
    if set(lod_routes) - {'simplify', 'collapse'} or len(lod_routes) != len(lod_ratios):
        print('INVALID: --lod-route is simplify or collapse, one for every level or one per level')
        return 2
    # the programs of this run, pinned before any work: the toolbox when a LOD level is requested, the cook's toolbox and
    # UzPainter when an engine runtime is named
    runtime = a.uzengine_runtime or (Path(os.environ['UZ_ENGINE']) / 'runtime' if os.environ.get('UZ_ENGINE') else None)
    engine_dir = Path(runtime).resolve() if runtime else None
    nothing = (None, None, None)
    toolbox, toolbox_sha, refused_toolbox = (pinned(a.cook_toolbox, a.cook_toolbox_sha256, '--cook-toolbox')
                                             if engine_dir else nothing)
    uzpainter, uzpainter_sha, refused_uzpainter = (pinned(a.uzpainter, a.uzpainter_sha256, '--uzpainter')
                                                   if engine_dir else nothing)
    lod_toolbox, lod_toolbox_sha, refused_lod = (pinned(a.lod_toolbox, a.lod_toolbox_sha256, '--lod-toolbox')
                                                 if lod_ratios else nothing)
    collapse, collapse_sha, refused_collapse = (pinned(LOD_COLLAPSE, a.lod_collapse_sha256, '--lod-collapse-sha256')
                                                if 'collapse' in lod_routes else nothing)
    refused = [r for r in (refused_toolbox, refused_uzpainter, refused_lod, refused_collapse) if r]
    if engine_dir and not engine_dir.is_dir():
        refused.append(f'the UzEngine runtime {engine_dir} is not a folder (--uzengine-runtime, or UZ_ENGINE/runtime): '
                       'correct it, or take it away to go without the UzEngine set')
    if not 1 <= a.cook_timeout_s <= 3600:
        refused.append('--cook-timeout-s must be 1..3600 (the cook document limit)')
    if refused:
        print('INVALID: ' + '; '.join(refused))
        return 2
    if engine_dir is None:
        print(f'UzEngine set {NO_UZENGINE}')
    lod_pin = {'path': str(lod_toolbox), 'sha256': lod_toolbox_sha} if lod_toolbox else None
    collapse_pin = {'path': str(collapse), 'sha256': collapse_sha} if collapse else None
    # the registered rig before any preparation or export: the delivered rest data binds the FBX to it
    rig_before = sha256(inputs['rig'])
    clip_set = None
    if a.animations:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from Pipeline.engine.clip_contract import load_clips
        try:
            clip_set = load_clips(a.animations, name, rig_before)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            print(f'INVALID: --animations: {exc}')
            return 2
    work, export_dir, review, deliver = out / 'work', out / 'export', out / 'review', out / 'deliver'
    for folder in (work, review):
        folder.mkdir(parents=True, exist_ok=False)
    # step 1: the delivered textures first; Blender, the GLB and the UzEngine cook all take these
    maps = {'BaseColor': inputs['basecolor'], 'Normal': inputs['normal'], 'ORM': inputs['orm']}
    if 'emissive' in inputs:
        maps['Emissive'] = inputs['emissive']
    if 'opacity' in inputs:
        maps['Opacity'] = inputs['opacity']
    textures = delivery_textures(deliver, name, a.set, maps, a.delivery_px)
    delivered = {k: deliver / textures[0][f'texture_{k}']['path'] for k in maps}

    def failed(text):
        export_dir.mkdir()
        (export_dir / 'engine-receipt.json').write_text(json.dumps({
            'schema': 'engine-receipt-v1', 'status': 'fail', 'failures': [text]}, indent=1), encoding='utf-8')
        return 1
    try:
        embedded = embedded_maps(work / 'embed', delivered)
    except ValueError as exc:
        print(f'FAIL: {exc}')
        return failed(f'the 16-bit maps of the GLB: {exc}')
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from Pipeline.engine.final_delivery_stage import MASK_CUTOFF
    config = work / 'prepare-config.json'
    config.write_text(json.dumps({'rig': str(inputs['rig']), 'basecolor': str(embedded['BaseColor']),
                                  'normal': str(embedded['Normal']), 'orm': str(embedded['ORM']),
                                  **({'emissive': str(embedded['Emissive'])} if 'Emissive' in embedded else {}),
                                  **({'alpha_cutoff': MASK_CUTOFF} if 'Opacity' in delivered else {}),
                                  **({'two_sided': True} if a.two_sided else {}),
                                  'textured': str(work / 'textured.blend'), 'review': str(review),
                                  'static_glb': str(work / 'lod0-static.glb'),
                                  'prepare': str(work / 'prepare.json'), 'resolution': a.resolution}), encoding='utf-8')
    prepared = blender(['--python', str(Path(__file__).resolve()), '--', '--blender-prepare', str(config)], 1800)
    (work / 'prepare.log').write_text(prepared.stdout + prepared.stderr, encoding='utf8')
    if prepared.returncode or not (work / 'prepare.json').is_file():
        print(f'FAIL: prepare exit {prepared.returncode}')
        return failed(f'prepare exit {prepared.returncode}: {(prepared.stdout + prepared.stderr)[-800:]}')
    exported = blender(['--python', str(EXPORT), '--', '--rig', str(work / 'textured.blend'), '--out', str(export_dir),
                        '--format', 'both', '--name', name] + (['--parts', str(parts), '--render'] if parts else []), 1800)
    (work / 'export.log').write_text(exported.stdout + exported.stderr, encoding='utf8')
    split_path = export_dir / 'split-report.json'
    split = json.loads(split_path.read_text(encoding='utf-8')) if split_path.is_file() else {
        'status': 'fail', 'failures': [f'export exit {exported.returncode}: {(exported.stdout + exported.stderr)[-800:]}']}
    export_dir.mkdir(exist_ok=True)
    # step 3: the GLB's embedded images decoded against the delivered maps (the cook's input, AO in the ORM's R)
    glb = export_dir / f'SKM_{name}.glb'
    glb_textures = glb_texture_check(
        glb, delivered, {k: textures[0][f'texture_{k}']['sha256'] for k in delivered}) if split.get('status') == 'pass' and glb.is_file() else {
        'glb': str(glb), 'pass': False, 'materials': [], 'problems': ['not checked: the export failed']}
    # the high as FBX for the delivery set, with the export settings the bake's high takes (metres, -Z forward, Y up)
    high_script, high_fbx = work / 'export_high.py', work / f'{name}_High.fbx'
    high_script.write_text(EXPORT_HIGH, encoding='utf8')
    high_run = subprocess.run([str(BLENDER), '-b', str(inputs['high']), '--factory-startup', '--python-exit-code', '2',
                               '--python', str(high_script), '--', a.high_object, str(high_fbx)],
                              capture_output=True, text=True, encoding='utf8', errors='replace', timeout=1800)
    (work / 'high-fbx.log').write_text(high_run.stdout + high_run.stderr, encoding='utf8')
    prepare = json.loads((work / 'prepare.json').read_text(encoding='utf-8'))
    # the rest data of the delivered FBX (engine_check.py --delivered-fbx judges the Unreal import against it), with the
    # lineage its --rom-rig gate requires: the registered rig hashed before the preparation and again after the export;
    # a changed rig fails the receipt below
    rig_after = sha256(inputs['rig'])
    low_fbx = export_dir / f'SKM_{name}.fbx'
    rest = {'schema': 'skm-rest-v1', 'source_blend': str(inputs['rig']),
            'source_rig_sha256': rig_before, 'source_rig_sha256_after': rig_after,
            'source_rig_unchanged': rig_after == rig_before,
            'units': 'metres, Blender armature space, before the export fix', 'bones': prepare['bones'],
            'meshes': {prepare['mesh']: {'tris': prepare['tris'], 'verts': prepare['verts'],
                                         'slots': [m['material'] for m in prepare['materials']]}},
            'bbox_m': prepare['bounds_m'], 'tris_total': prepare['tris'],
            'bone_export_policy': {'included': sorted(prepare['bones'])},
            'fbx': f'deliver/SKM_{name}.fbx', 'fbx_sha256': sha256(low_fbx) if low_fbx.is_file() else None,
            'fbx_units': 'cm (scene unit scale 0.01, armature x100 applied), root bone identity'}
    (export_dir / 'skm_rest.json').write_text(json.dumps(rest, indent=1), encoding='utf-8')
    ratios = [float(r) for r in a.lod_ratios.split(',') if r]
    fractions = [float(f) for f in a.lod_error_fractions.split(',') if f]
    allowances = [f * prepare['height_m'] for f in fractions]
    lods = lod_levels(work, export_dir, name, work / 'lod0-static.glb', work / 'textured.blend', ratios,
                      allowances, lod_pin, glb, collapse_pin, lod_routes) if split.get('status') == 'pass' and ratios else []
    extra = {'skm_rest': (export_dir / 'skm_rest.json', 'skm_rest.json')}
    for level in lods:
        if level.get('pass'):
            for kind in ('fbx', 'glb'):
                extra[f'lod{level["level"]}_{kind}'] = (Path(level[kind]), f'SKM_{name}_LOD{level["level"]}.{kind}')
    # step 5: the UzEngine set of the delivered GLB, cooked inside this attempt before the manifest is written
    skip = ('the export failed' if split.get('status') != 'pass' else
            None if glb_textures['pass'] else 'the GLB does not carry the delivered maps')
    uzengine, cooked = uzengine_set(name, a.set, work, export_dir, glb, glb_textures,
                                    {'path': str(toolbox), 'sha256': toolbox_sha},
                                    {'path': str(uzpainter), 'sha256': uzpainter_sha}, engine_dir, a.cook_timeout_s,
                                    skip, delivered.get('Opacity'))
    extra.update(cooked)
    animations, clip_files = animation_files(clip_set, name) if clip_set else (None, {})
    extra.update(clip_files)
    delivery = delivery_set(deliver, name, a.set, export_dir, high_fbx, maps, inputs['spp'], a.delivery_px, extra,
                            lods, textures=textures, glb_textures=glb_textures, uzengine=uzengine, animations=animations)
    result = receipt(split, prepare, contract_height, a.height_tolerance, export_dir, bool(parts), delivery,
                     lods, len(ratios), lod_pin)
    if clip_set:
        changed = [c['name'] for c in clip_set['clips']
                   if (delivery['files'].get(f'animation_{c["name"]}') or {}).get('sha256') != c['fbx_sha256']]
        result['animations'] = {'status': 'fail' if changed else 'pass', 'count': len(clip_set['clips']), 'changed': changed}
        if changed:
            result['failures'].append(f'clips not delivered as the animation stage wrote them: {changed}')
    result['delivered_fbx'] = delivery['files'].get('low_fbx')
    result['inputs'] = {k: {'path': str(p), 'sha256': sha256(p)} for k, p in inputs.items()}
    rig_end = result['inputs']['rig']['sha256']
    result['source_rig'] = {'path': str(inputs['rig']), 'sha256_before': rig_before, 'sha256_after_export': rig_after,
                            'unchanged': rig_after == rig_before, 'sha256_at_receipt': rig_end}
    if rig_after != rig_before:
        result['failures'].append(f'the source rig {inputs["rig"]} changed during the preparation/export (SHA-256 '
                                  f'{rig_before} before, {rig_after} after): the delivered FBX is not traceable to '
                                  'the registered rig')
    elif rig_end != rig_before:
        result['failures'].append(f'the source rig {inputs["rig"]} changed after the export (SHA-256 {rig_end} at the '
                                  f'receipt, {rig_before} before the preparation)')
    if result['failures']:
        result['status'] = 'fail'
    result['tools'] = {rel: sha256(ROOT / rel) for rel in ('Pipeline/engine/engine_export_stage.py',
                                                           'Pipeline/engine/export_split_regions_blender.py',
                                                           'Pipeline/engine/final_delivery_stage.py')}
    (export_dir / 'engine-receipt.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    print(f'{result["status"].upper()}: {export_dir / "engine-receipt.json"}' +
          (': ' + '; '.join(result['failures']) if result['failures'] else ''))
    return 0 if result['status'] == 'pass' else 1


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True)
    p.add_argument('--rig', required=True, help='the rig stage .blend (one skinned mesh)')
    p.add_argument('--basecolor', required=True)
    p.add_argument('--normal', required=True)
    p.add_argument('--orm', required=True)
    p.add_argument('--emissive', nargs='?', const='', default='', help='optional sRGB emissive map of the set')
    p.add_argument('--opacity', nargs='?', const='', default='',
                   help='optional linear mask of the set (white = there, black = cut away), for a masked material')
    p.add_argument('--two-sided', action='store_true', help='an opaque set drawn from both sides (engine_check.py --two-sided-sets)')
    p.add_argument('--animations', nargs='?', const='', default='',
                   help='optional output folder of Pipeline/rig/chain_quadruped_anim_stage.py, made on --rig')
    p.add_argument('--high', required=True, help='the accepted source high (.blend), for the delivery set')
    p.add_argument('--high-object', default='Mesh_0')
    p.add_argument('--spp', required=True, help='the paint project of the paint stage (.uzp), for the delivery set')
    p.add_argument('--name', required=True)
    p.add_argument('--set', required=True, help="the piece's one texture set (the runner's {texture_sets})")
    p.add_argument('--contract', required=True, help='the creature contract (height_m)')
    p.add_argument('--parts', nargs='?', const='', default='',
                   help='PARTS.json to split by region ID as well; empty or absent = one combined mesh only '
                        '(a bare --parts, as the runner expands an empty parameter, means the same)')
    p.add_argument('--height-tolerance', type=float, default=0.05)
    p.add_argument('--delivery-px', type=int, default=2048, help='class delivery texture size (AGENTS.override.md table)')
    p.add_argument('--lod-ratios', default='0.5,0.25,0.125',
                   help='triangle ratios of LOD1.. (toolbox geometry.simplify); empty = no LODs')
    p.add_argument('--lod-error-fractions', default='0.01,0.02,0.04',
                   help='allowed measured surface distance per level, as a fraction of the character height')
    # programs: a relative path is under the repository; a hash is optional, one that is given must match
    p.add_argument('--lod-toolbox', nargs='?', const=TOOLBOX, default=TOOLBOX,
                   help='the toolbox build that runs geometry.simplify, uv.islands and geometry.validate for the LODs')
    p.add_argument('--lod-toolbox-sha256', nargs='?', const='', default='',
                   help='the SHA-256 it must have (optional); a mismatch is refused')
    p.add_argument('--lod-route', default='simplify',
                   help='what makes the LOD meshes: geometry.simplify of the LOD toolbox, or Pipeline/engine/lod_collapse.py '
                        'for a mesh whose UV seams stop it short of its targets; simplify,collapse,collapse names one per '
                        'level; the checks are the same')
    p.add_argument('--lod-collapse-sha256', nargs='?', const='', default='',
                   help='the SHA-256 lod_collapse.py must have (optional); a mismatch is refused')
    p.add_argument('--resolution', type=int, default=1024)
    # the UzEngine cook, only with an engine runtime (a bare flag, as the runner expands an empty parameter, is none)
    p.add_argument('--cook-toolbox', nargs='?', const=TOOLBOX, default=TOOLBOX,
                   help='the toolbox build that runs delivery.cook_uzengine')
    p.add_argument('--cook-toolbox-sha256', nargs='?', const='', default='',
                   help='the SHA-256 it must have (optional); a mismatch is refused')
    p.add_argument('--uzpainter', nargs='?', const=UZPAINTER, default=UZPAINTER,
                   help='the UzPainter.exe that cooks the textures')
    p.add_argument('--uzpainter-sha256', nargs='?', const='', default='',
                   help='the SHA-256 it must have (optional); a mismatch is refused')
    p.add_argument('--uzengine-runtime', nargs='?', const='', default='',
                   help='the UzEngine runtime tree whose format headers the cook checks (default: the folder runtime of '
                        'the environment variable UZ_ENGINE); without one no UzEngine set is made')
    p.add_argument('--cook-timeout-s', type=int, default=900, help='the cook document timeout (1..3600 s)')
    return p


def rom_board_parser():
    p = argparse.ArgumentParser(prog='engine_export_stage.py --rom-board', description=rom_board.__doc__)
    p.add_argument('--rom-board', required=True, metavar='UNREAL_OUT',
                   help="the engine_check.py --out folder of a --rom-rig --require-rom run (the stage's {out}/unreal)")
    return p


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if '--rom-board' in argv:
        folder = rom_board_parser().parse_args(argv).rom_board
        if not Path(folder).is_dir():
            print(f'INVALID: --rom-board {folder} is not a folder')
            return 2
        board, problems = rom_board(folder)
        print(f'ROM BOARD: {board}' if board else 'REFUSED: ' + '; '.join(problems))
        return 0 if board else 1
    return run(parser().parse_args(argv))


if __name__ == '__main__':
    if '--blender-prepare' in sys.argv and '--' in sys.argv:
        blender_prepare(sys.argv[sys.argv.index('--blender-prepare') + 1])
    elif '--blender-lod' in sys.argv and '--' in sys.argv:
        blender_lod(sys.argv[sys.argv.index('--blender-lod') + 1])
    elif '--blender-distance' in sys.argv and '--' in sys.argv:
        blender_distance(sys.argv[sys.argv.index('--blender-distance') + 1])
    else:
        sys.exit(main())
