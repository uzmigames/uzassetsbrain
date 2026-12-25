"""Final step of the factory route: the accepted delivery set of the engine_check stage copied into <creature>/Final/
with a provenance manifest (AGENTS.override.md section 2, Final folder; Docs/Production-Spec.md step 10).

  python Pipeline/engine/final_delivery_stage.py --deliver ATTEMPT/deliver --creature Creatures/<Family>/<Name>
         [--attempt "00-Body/engine_check a2"] --final [--require-unreal] [--replace] [--record FILE]
         [--engine-receipt ATTEMPT/export/engine-receipt.json] [--unreal-receipt ATTEMPT/unreal/export/engine-receipt.json]

--deliver takes the deliver folder or its deliver-manifest.json; --attempt names the runner attempt the set comes from
(default: the attempt folder that holds the deliver folder, repository-relative). In the factory recipe this is the
last runner stage, final, which opens only when the current engine_check artifacts were accepted (run.py
require_final_acceptance). Guarded: nothing is written without the explicit --final flag (without it the
command only lists what it would copy and exits 3). Publication requires, all checked before any copy:
- the engine receipt of the same attempt (default ATTEMPT/export/engine-receipt.json) with status pass, and its
  delivered FBX hash equal to the manifest's SKM_<Name>.fbx;
- the Unreal receipt (default ATTEMPT/unreal/export/engine-receipt.json; required with --require-unreal, checked
  whenever present) with status pass, lineage.byte_identical true and the same delivered FBX hash;
- a complete deliver-manifest.json: no missing entry; the skinned low FBX and GLB, the high FBX, the paint project and
  the rest data; the three maps BaseColor, Normal and ORM, each at the declared class size (longest side
  min(delivery_px, master size)) with its master;
- the complete requested LOD chain: as many levels as the engine receipt expected (lods.expected), every one passed,
  every level's FBX and GLB in the manifest and every level naming the SHA-256 of the toolbox it ran on
  (toolbox.sha256); a failed level is never dropped from the set silently;
- the UzEngine set, when the export stage made one (a machine without that engine makes none, and the manifest says so in
  uzengine.made and uzengine.reason): the cooked .uzmesh and .uzskel, every material's .uzmat with its
  albedo, normal and ORM .uztexture, and the cook report, all delivery files; the export stage's uzengine record passed,
  names the SHA-256 of the cook's toolbox and carries the skeleton format record (the runtime's binary .uzskel against the documented JSON .uzskeleton, never
  renamed); the cook report re-checked here by cook_checks against the delivered GLB, the UzPainter that cooked and the
  delivered copies;
- the GLB check of the embedded maps (glb_textures) passed, with or without the UzEngine set;
- when the manifest has them, the optional Emissive map at the same declared size, cooked into the UzEngine set from the
  image the GLB embeds (never UzPainter's black one); the optional Opacity map at that size, its cut in the cooked .uzmat
  and albedo .uztexture (mask_checks); and every clip of the animations record with its clips.json; the
  Unreal receipt must then have passed exactly those clip FBX (clips);
- every file still matching the manifest's SHA-256; an existing Final/ with a manifest only with --replace.
It copies every manifest file (masters into Final/master/, the UzEngine set into Final/uzengine/) and writes
Final/final-manifest.json: the files with hashes, the source attempt, the receipts' hashes, the deliver manifest's hash,
the LOD chain, the UzEngine record (formats, the skeleton discrepancy, the pins), the pending items (the UzEngine load,
shading parity and format harmonisation are a later step) and the time. Exit 0 on pass, 1 on a refusal, 2 on bad input,
3 on a listing without --final.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_FILES = ('low_fbx', 'low_glb', 'high_fbx', 'spp', 'skm_rest')
UZENGINE_FILES = ('uzengine_mesh', 'uzengine_skeleton', 'uzengine_cook_report')     # when the set was made
REQUIRED_MAPS = ('BaseColor', 'Normal', 'ORM')
COOK_OPERATION = 'delivery.cook_uzengine'
COOK_BINDINGS = ('albedo', 'normal', 'orm')
# a masked set: the clip value of the Unreal material (engine_check_editor.py material_master, ue_creature_import.py) and
# how far, in 8-bit codes, an opacity may lie from it and still fall on the other side after the BC7 block compression
# (one winged creature at 4096 px: 229 of 16,777,216 texels changed side, none of them 32 codes or more away)
MASK_CUTOFF = 0.333
MASK_BLOCK_CODES = 32
COOK_WORDS = {'operation': f'the report is not a {COOK_OPERATION} report',
              'diagnostics_pass': 'the cook did not pass its own diagnostics (diagnostics_pass is not true)',
              'mesh_skinned': 'the cooked .uzmesh is not skinned',
              'mesh_reread_ok': 'the .uzmesh did not reread exactly',
              'skeleton_reread_ok': 'the .uzskel did not reread exactly',
              'skeleton_bound': 'the .uzmesh does not name the cooked .uzskel',
              'textures_requested': 'the textures were not requested (textures: false is not a creature delivery)',
              'textures_ok': 'the textures did not cook (textures.ok is not true)',
              'engine_handshake': 'the engine-header handshake was not checked or found drift',
              'input_glb_matches': 'the cook input is not the delivered GLB (SHA-256)',
              'cooker_matches_pin': 'the textures were cooked by another UzPainter than the pinned one'}


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def is_sha256(value):
    value = str(value or '').strip().lower()
    return len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def cook_binding(material, item):
    """'material' for a cooked .uzmat, else the .uztexture binding (albedo, normal, orm, emissive) its receipt names
    (or its file name <material>_<binding>.uztexture)."""
    if item.get('format') == 'uzmat':
        return 'material'
    binding = ((item.get('receipt') or {}).get('uztexture') or {}).get('binding')
    return binding or Path(str(item.get('path', ''))).stem[len(str(material)) + 1:]


def cook_checks(report, folder, glb_sha256, cooker_sha256=None):
    """The gates of a delivery.cook_uzengine report (Toolbox/src/ops_delivery.cpp) as the UzEngine set of a creature
    delivery, against the cooked files in folder: the operation's own verdict (diagnostics_pass); a skinned mesh; the
    mesh and the skeleton reread exactly and bound to each other; the textures requested AND ok (the operation also
    runs with textures false, which is not a creature delivery); the engine-header handshake checked, every header
    equal to its pin, no drift; the cook input equal to the delivered GLB (SHA-256); the cooker equal to the pinned
    UzPainter (when cooker_sha256 is given); every material with a verified .uzmat and albedo, normal and ORM
    textures, and its .uzmat derivation passed when the report carries one (uzmat_contract); every output present with
    the SHA-256 the report records for the shipped file (final_sha256 of a derived .uzmat) and listed in its files.
    Returns {check: bool or count, ..., 'problems': [...]}: no problem is a passing cook."""
    r = report if isinstance(report, dict) else {}

    def part(data, key):
        return data.get(key) if isinstance(data.get(key), dict) else {}

    mesh, skeleton, textures, contract = (part(r, k) for k in ('mesh', 'skeleton', 'textures', 'engine_contract'))
    headers = contract.get('headers') if isinstance(contract.get('headers'), list) else []
    source = next((s for s in r.get('source_files') or [] if isinstance(s, dict)
                   and str(s.get('path', '')).lower().endswith('.glb')), {})
    checks = {'operation': r.get('operation') == COOK_OPERATION,
              'diagnostics_pass': r.get('diagnostics_pass') is True,
              'mesh_skinned': mesh.get('skinned') is True,
              'mesh_reread_ok': mesh.get('reread_ok') is True,
              'skeleton_reread_ok': skeleton.get('reread_ok') is True,
              'skeleton_bound': bool(skeleton.get('file')) and mesh.get('skeleton_path') == skeleton.get('file'),
              'textures_requested': textures.get('requested') is True,
              'textures_ok': textures.get('ok') is True,
              'engine_handshake': (contract.get('checked') is True and contract.get('drift') is False and bool(headers)
                                   and all(isinstance(h, dict) and h.get('matches') is True for h in headers)),
              'input_glb_matches': bool(glb_sha256) and source.get('sha256') == glb_sha256,
              'cooker_matches_pin': cooker_sha256 is None or part(textures, 'cooker').get('sha256') == cooker_sha256}
    problems = ([] if isinstance(report, dict) else ['no readable cook report']) + \
        [words for key, words in COOK_WORDS.items() if not checks[key]]
    outputs = {mesh.get('file'): mesh.get('sha256'), skeleton.get('file'): skeleton.get('sha256')}
    materials = [m for m in textures.get('materials') or [] if isinstance(m, dict)]
    incomplete, underived = [], []
    for m in materials:
        cook = part(m, 'cook')
        items = [f for f in cook.get('files') or [] if isinstance(f, dict)]
        bindings = {cook_binding(m.get('name'), f) for f in items}
        if cook.get('verified') is not True or any(f.get('verified') is not True for f in items) \
                or not set(COOK_BINDINGS + ('material',)) <= bindings:
            incomplete.append(str(m.get('name')))
        if isinstance(m.get('uzmat_contract'), dict) and m['uzmat_contract'].get('ok') is not True:
            underived.append(str(m.get('name')))
        # a derived .uzmat keeps
        # UzPainter's receipt hash in sha256 and the hash of the file the set ships in final_sha256
        outputs.update({f.get('path'): f.get('final_sha256') or f.get('sha256') for f in items})
    folder = Path(folder)
    missing = sorted(str(n) for n in outputs if not n or not (folder / n).is_file())
    changed = sorted(n for n in outputs if n and (folder / n).is_file() and sha256(folder / n) != outputs[n])
    listed = r.get('files') if isinstance(r.get('files'), list) else []
    checks.update(materials=len(materials), materials_incomplete=len(incomplete), uzmat_contract_failures=len(underived),
                  outputs=len(outputs), outputs_missing=len(missing), output_hash_mismatches=len(changed),
                  outputs_listed=bool(listed) and set(listed) == set(outputs))
    if not materials:
        problems.append('no material was cooked')
    if incomplete:
        problems.append(f'materials without a verified .uzmat and albedo, normal and ORM textures: {incomplete}')
    if underived:
        problems.append(f'materials whose .uzmat derivation failed (uzmat_contract.ok is not true): {underived}')
    if missing:
        problems.append(f'cooked files missing: {missing}')
    if changed:
        problems.append(f'cooked files differ from the SHA-256 the report records: {changed}')
    if not checks['outputs_listed']:
        problems.append('the report file list differs from its hashed outputs')
    checks['problems'] = problems
    return checks


def uztexture_alpha(path):
    """The alpha codes of every mip of an RGBA .uztexture (magic UZTX as a
    little-endian word, v1: 64-byte header, 24-byte mip table; RGBA8 or BC7), mip
    0 first, as uint8 arrays. ValueError when the file is not one."""
    import numpy as np
    from PIL import Image
    data = Path(path).read_bytes()
    if len(data) < 64 or data[:4] != b'UTXZ':
        raise ValueError(f'{Path(path).name} is not a UZTX file')
    version, _, _, count, layout = struct.unpack_from('<5I', data, 4)
    if version != 1 or layout not in (0, 4):
        raise ValueError(f'{Path(path).name}: version {version}, format {layout}: RGBA8 (0) or BC7 (4) expected')
    mips = []
    for i in range(count):
        offset, size, width, height = struct.unpack_from('<QQII', data, 64 + 24 * i)
        decoder = ('raw', 'RGBA') if layout == 0 else ('bcn', (7, 'BC7'))
        mips.append(np.asarray(Image.frombytes('RGBA', (width, height), data[offset:offset + size], *decoder))[..., 3])
    return mips


def mask_checks(folder, material, opacity):
    """The cut of a masked set in the cooked files of folder, against the delivered Opacity map (its R channel; a texel
    below MASK_CUTOFF is cut away, as in the Unreal material): the .uzmat is Masked, two-sided, clips at MASK_CUTOFF and
    takes its opacity from the albedo's alpha; the albedo .uztexture has the map's size and no texel whose opacity is
    more than MASK_BLOCK_CODES from the cutoff changed side. Returns the record (problems, the .uzmat values, the texels
    that changed side, the share kept in the map and in every mip)."""
    import numpy as np
    from PIL import Image
    folder, problems = Path(folder), []
    record = {'cutoff': MASK_CUTOFF, 'problems': problems}
    uzmat = read_json(folder / f'{material}.uzmat')
    nodes = {n.get('id'): n for n in (uzmat or {}).get('expressions') or [] if isinstance(n, dict)}
    output = next((n for n in nodes.values() if n.get('type') == 'PBROutput'), {})
    clip = (output.get('floatParams') or {}).get('alphaClipThreshold')
    wire = next((i for i in output.get('inputs') or [] if i.get('pin') == 5), {})          # pin 5 is the opacity
    source = nodes.get(wire.get('srcExpr')) or {}
    texture = (source.get('stringParams') or {}).get('texturePath')
    record['uzmat'] = {'blendMode': (uzmat or {}).get('blendMode'), 'twoSided': (uzmat or {}).get('twoSided'),
                       'alphaClipThreshold': clip, 'opacity': [texture, wire.get('srcPin')]}
    if record['uzmat']['blendMode'] != 'Masked' or record['uzmat']['twoSided'] is not True:
        problems.append(f'{material}.uzmat is not Masked and two-sided: {record["uzmat"]}')
    if not isinstance(clip, (int, float)) or abs(clip - MASK_CUTOFF) > 1e-6:
        problems.append(f'{material}.uzmat clips at {clip}, the Unreal material at {MASK_CUTOFF}')
    if record['uzmat']['opacity'] != [f'{material}_albedo.uztexture', 4]:                  # source pin 4 is the alpha
        problems.append(f'{material}.uzmat does not take its opacity from the albedo alpha: {record["uzmat"]["opacity"]}')
    try:
        mips = uztexture_alpha(folder / f'{material}_albedo.uztexture')
        with Image.open(opacity) as image:
            mask = np.asarray(image.convert('RGB'))[..., 0]
    except (OSError, ValueError, SyntaxError, struct.error) as exc:
        problems.append(f'the cut of {material}_albedo.uztexture cannot be read: {exc}')
        return record
    cutoff = MASK_CUTOFF * 255
    record.update(mask_kept=round(float((mask >= cutoff).mean()), 6),
                  mips_kept=[round(float((m >= cutoff).mean()), 6) for m in mips])
    if not mips or mips[0].shape != mask.shape:
        problems.append(f'{material}_albedo.uztexture is {mips[0].shape[::-1] if mips else None} px, the Opacity map '
                        f'{mask.shape[::-1]} px')
        return record
    changed = (mips[0] >= cutoff) != (mask >= cutoff)
    lost = int((changed & (np.abs(mask - cutoff) > MASK_BLOCK_CODES)).sum())
    record.update(texels=int(mask.size), texels_changed_side=int(changed.sum()), texels_changed_beyond_tolerance=lost)
    if lost:
        problems.append(f'{material}_albedo.uztexture does not carry the cut: {lost} texels more than {MASK_BLOCK_CODES} '
                        'codes from the cutoff are on the other side')
    return record


def uzengine_problems(manifest, deliver):
    """The UzEngine set of the delivery: the export stage's uzengine record passed, names its toolbox pin SHA-256 and
    keeps the skeleton format record; every material's .uzmat and albedo/normal/ORM textures are delivery files; the
    cook report (a delivery file, its absence refused here as well as by UZENGINE_FILES) re-checked by cook_checks
    against the delivered GLB, the pinned UzPainter and the delivered copies, every cooked file in the set; the cut of a
    masked set (texture_Opacity) in the delivered cooked files (mask_checks). A manifest that says no set was made
    (made False with its reason, no UzEngine on that machine) has nothing to check here, and no cooked file either."""
    files = manifest.get('files') or {}
    record = manifest.get('uzengine')
    if not isinstance(record, dict):
        return ['the delivery set has no UzEngine record (deliver-manifest.json uzengine)']
    if record.get('made') is False:
        stray = sorted(k for k in files if k.startswith('uzengine_'))
        return [f'the record says no UzEngine set was made, but these files are in the delivery: {stray}'] if stray else []
    problems = []
    if record.get('pass') is not True:
        problems.append(f'the UzEngine cook did not pass: {record.get("problems")}')
    # the cook's toolbox build is known only by its pin: refused here too, not left to the export stage's refusal
    toolbox = record.get('toolbox') if isinstance(record.get('toolbox'), dict) else {}
    if not is_sha256(toolbox.get('sha256')):
        problems.append(f'the UzEngine record has no toolbox pin SHA-256 (toolbox.sha256 {toolbox.get("sha256")!r}): '
                        'the cook is not traceable to a pinned toolbox build')
    materials = record.get('materials') if isinstance(record.get('materials'), dict) else {}
    if not materials:
        problems.append('the UzEngine record names no cooked material')
    for material, keys in materials.items():
        for binding in COOK_BINDINGS + ('material',):
            if (keys or {}).get(binding) not in files:
                problems.append(f'UzEngine {material} {binding} is not in the delivery set')
    if not any(isinstance(d, dict) and d.get('item') == 'skeleton' and d.get('renamed') is False
               for d in record.get('format_discrepancies') or []):
        problems.append('the skeleton format record (binary .uzskel against the documented .uzskeleton) is missing')
    entry = files.get('uzengine_cook_report')
    if entry:
        path = deliver / entry['path']
        report = read_json(path) if path.is_file() else None
        if 'texture_Emissive' in files:
            embedded = {m.get('material'): ((m.get('slots') or {}).get('emissive') or {}).get('sha256')
                        for m in (manifest.get('glb_textures') or {}).get('materials') or []}
            cooked = {m.get('name'): ((m.get('embedded_images') or {}).get('emissive') or {}).get('sha256')
                      for m in ((report or {}).get('textures') or {}).get('materials') or []}
            if not cooked or any(not digest or embedded.get(name) != digest for name, digest in cooked.items()):
                problems.append('the UzEngine emissive was not cooked from the delivered Emissive map')
        if 'texture_Opacity' in files:
            for material in materials:
                problems += [f'UzEngine mask: {p}' for p in
                             mask_checks(path.parent, material, deliver / files['texture_Opacity']['path'])['problems']]
        checks = cook_checks(report, path.parent, (files.get('low_glb') or {}).get('sha256'),
                             (record.get('uzpainter') or {}).get('sha256') or '')
        problems += [f'UzEngine cook: {p}' for p in checks['problems']]
        folder = Path(entry['path']).parent
        delivered = {e.get('path') for e in files.values() if isinstance(e, dict)}
        absent = sorted(n for n in (report or {}).get('files') or [] if (folder / n).as_posix() not in delivered)
        if absent:
            problems.append(f'cooked files not in the delivery set: {absent}')
    else:
        problems.append('the UzEngine cook report is not in the delivery set: no cook receipt to re-check')
    return problems


def receipt_problems(engine, unreal, manifest, require_unreal):
    """The receipts the publication needs: the engine receipt passed and names the delivered FBX; the Unreal receipt
    (when required or present) passed, imported that same FBX byte-identically."""
    problems = []
    low = (manifest.get('files') or {}).get('low_fbx') or {}
    if engine is None:
        problems.append('no readable engine receipt (export/engine-receipt.json) of this attempt')
    else:
        if engine.get('status') != 'pass':
            problems.append(f'the engine receipt did not pass: {engine.get("failures")}')
        if (engine.get('delivered_fbx') or {}).get('sha256') != low.get('sha256'):
            problems.append('the engine receipt names another delivered FBX than the manifest')
    if unreal is None:
        if require_unreal:
            problems.append('no readable Unreal receipt (unreal/export/engine-receipt.json): the import is required')
    else:
        if unreal.get('status') != 'pass':
            problems.append(f'the Unreal receipt did not pass: {unreal.get("failures") or unreal.get("error")}')
        if (unreal.get('lineage') or {}).get('byte_identical') is not True:
            problems.append('the Unreal import is not the delivered FBX (lineage.byte_identical is not true)')
        if (unreal.get('delivered_fbx') or {}).get('sha256') != low.get('sha256'):
            problems.append('the Unreal receipt imported another FBX than the delivered one')
        clips = (manifest.get('animations') or {}).get('clips')
        if clips:
            checked = unreal.get('clips') or {}
            delivered = {n: ((manifest.get('files') or {}).get(c.get('key')) or {}).get('sha256') for n, c in clips.items()}
            if checked.get('status') != 'pass' or delivered != {
                    n: c.get('fbx_sha256') for n, c in (checked.get('clips') or {}).items()}:
                problems.append('the Unreal receipt did not pass the delivered animation clips')
    return problems


def manifest_problems(manifest, engine):
    """Completeness of the delivery set: required files, the three maps at the declared size, the LOD chain."""
    problems = []
    files = manifest.get('files') or {}
    if manifest.get('missing'):
        problems.append(f'the delivery set is incomplete: {manifest["missing"]}')
    if (manifest.get('glb_textures') or {}).get('pass') is not True:
        problems.append('the delivered GLB does not carry the delivered maps (glb_textures did not pass)')
    made = (manifest.get('uzengine') or {}).get('made') is not False
    for key in REQUIRED_FILES + (UZENGINE_FILES if made else ()):
        if key not in files:
            problems.append(f'required file {key} is not in the delivery set')
    delivery_px = manifest.get('delivery_px')
    animations = manifest.get('animations')
    if animations is not None:
        keys = [animations.get('clips_json')] + [c.get('key') for c in (animations.get('clips') or {}).values()]
        absent = [k for k in keys if k not in files]
        if absent or len(keys) < 2:
            problems.append(f'animation files not in the delivery set: {absent or "no clip"}')
    for channel in REQUIRED_MAPS + tuple(c for c in ('Emissive', 'Opacity') if f'texture_{c}' in files):
        entry = files.get(f'texture_{channel}')
        if not entry:
            problems.append(f'required map {channel} is not in the delivery set')
            continue
        master = entry.get('master') or {}
        px, master_px = entry.get('px'), master.get('px')
        if not master or not isinstance(px, list) or not isinstance(master_px, list) or not delivery_px:
            problems.append(f'{channel}: no master or no declared sizes')
            continue
        expected = min(int(delivery_px), max(master_px))
        if max(px) != expected:
            problems.append(f'{channel}: delivered at {px}, the class size is {expected} px (master {master_px})')
    lods = manifest.get('lods') or []
    expected_count = ((engine or {}).get('lods') or {}).get('expected')
    if expected_count is None:
        expected_count = len(lods)
    if len(lods) != expected_count:
        problems.append(f'{len(lods)} LOD levels in the set, {expected_count} requested')
    for level in lods:
        n = level.get('level')
        if level.get('pass') is not True:
            problems.append(f'LOD{n} failed: {level.get("failures")}')
            continue
        # the simplifier and UV checker that made the level are known only by its pin, as the cook's
        toolbox = level.get('toolbox') if isinstance(level.get('toolbox'), dict) else {}
        if not is_sha256(toolbox.get('sha256')):
            problems.append(f'LOD{n} names no pinned toolbox SHA-256 (toolbox.sha256 {toolbox.get("sha256")!r}): the '
                            'level is not traceable to a pinned toolbox build')
        for kind in ('fbx', 'glb'):
            if f'lod{n}_{kind}' not in files:
                problems.append(f'LOD{n} {kind.upper()} is not in the delivery set')
    return problems


def resolve_deliver(path):
    """The deliver folder from the folder itself or its deliver-manifest.json."""
    path = Path(path).resolve()
    return path.parent if path.is_file() and path.name == 'deliver-manifest.json' else path


def plan(deliver, engine_receipt=None, unreal_receipt=None, require_unreal=False):
    """The files of a complete, accepted delivery set, checked against its receipts and the folder:
    returns (manifest, files, problems, receipts)."""
    deliver = resolve_deliver(deliver)
    manifest_path = deliver / 'deliver-manifest.json'
    receipts = {}
    if not manifest_path.is_file():
        return None, [], [f'no deliver-manifest.json in {deliver}'], receipts
    manifest = read_json(manifest_path)
    if manifest is None:
        return None, [], [f'{manifest_path} is not readable JSON'], receipts
    attempt = deliver.parent
    engine_path = Path(engine_receipt).resolve() if engine_receipt else attempt / 'export/engine-receipt.json'
    unreal_path = Path(unreal_receipt).resolve() if unreal_receipt else attempt / 'unreal/export/engine-receipt.json'
    engine = read_json(engine_path) if engine_path.is_file() else None
    unreal = read_json(unreal_path) if unreal_path.is_file() else None
    for key, path, data in (('engine', engine_path, engine), ('unreal', unreal_path, unreal)):
        if data is not None:
            receipts[key] = {'path': str(path), 'sha256': sha256(path), 'status': data.get('status')}
    problems = (receipt_problems(engine, unreal, manifest, require_unreal) + manifest_problems(manifest, engine)
                + uzengine_problems(manifest, deliver))
    files = []
    for key, entry in (manifest.get('files') or {}).items():
        for which, item in (('', entry), ('master', entry.get('master'))):
            if not item:
                continue
            path = deliver / item['path']
            if not path.is_file():
                problems.append(f'{key}{" master" if which else ""}: {item["path"]} is gone')
                continue
            digest = sha256(path)
            if digest != item.get('sha256'):
                problems.append(f'{key}{" master" if which else ""}: {item["path"]} changed since the manifest')
            files.append({'key': key + ('_master' if which else ''), 'path': item['path'], 'sha256': digest,
                          'bytes': path.stat().st_size})
    if not files:
        problems.append('the delivery set names no files')
    return manifest, files, problems, receipts


def copy_final(deliver, creature, attempt, replace=False, engine_receipt=None, unreal_receipt=None,
               require_unreal=False):
    """Copy the checked set into <creature>/Final/ and write final-manifest.json; returns (final dir, manifest)."""
    deliver, creature = resolve_deliver(deliver), Path(creature).resolve()
    manifest, files, problems, receipts = plan(deliver, engine_receipt, unreal_receipt, require_unreal)
    if problems:
        raise ValueError('; '.join(problems))
    final = creature / 'Final'
    if (final / 'final-manifest.json').is_file() and not replace:
        raise FileExistsError(f'{final} already holds a delivery (final-manifest.json); pass --replace to overwrite it')
    final.mkdir(parents=True, exist_ok=True)
    copied = []
    for item in files:
        target = final / item['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(deliver / item['path'], target)
        if sha256(target) != item['sha256']:
            raise RuntimeError(f'{item["path"]}: the copy differs from the delivery set')
        copied.append({**item, 'final_path': str(target.relative_to(creature)).replace('\\', '/')})
    record = {'schema': 'final-delivery-v2', 'creature': creature.name, 'name': manifest.get('name'),
              'texture_set': manifest.get('texture_set'), 'delivery_px': manifest.get('delivery_px'),
              'source_deliver': str(deliver), 'source_manifest_sha256': sha256(deliver / 'deliver-manifest.json'),
              'runner_attempt': attempt, 'receipts': receipts,
              'copied_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'files': copied, 'lods': manifest.get('lods', []), 'uzengine': manifest.get('uzengine'),
              'glb_textures': manifest.get('glb_textures'), 'pending': manifest.get('pending', {}),
              'notes': manifest.get('notes', [])}
    if 'animations' in manifest:
        record['animations'] = manifest['animations']
    (final / 'final-manifest.json').write_text(json.dumps(record, indent=1), encoding='utf-8')
    return final, record


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--deliver', required=True, help='the engine_check attempt deliver/ folder or its deliver-manifest.json')
    p.add_argument('--creature', required=True, help='the creature folder (Creatures/<Family>/<Name>)')
    p.add_argument('--attempt', help='the runner attempt the set comes from (piece/stage aN); default: the attempt '
                                     'folder that holds --deliver, repository-relative')
    p.add_argument('--engine-receipt', help='default: <attempt>/export/engine-receipt.json')
    p.add_argument('--unreal-receipt', help='default: <attempt>/unreal/export/engine-receipt.json')
    p.add_argument('--require-unreal', action='store_true', help='refuse without a passing byte-identical Unreal import')
    p.add_argument('--final', action='store_true', help='actually write <creature>/Final/ (without it: a listing only)')
    p.add_argument('--replace', action='store_true', help='overwrite an existing Final/ delivery')
    p.add_argument('--record', help='also write a copy of final-manifest.json here (the runner attempt\'s artifact)')
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    deliver, creature = resolve_deliver(a.deliver), Path(a.creature).resolve()
    if not deliver.is_dir() or not creature.is_dir():
        print(f'INVALID: deliver {deliver} and creature {creature} must be folders')
        return 2
    manifest, files, problems, _ = plan(deliver, a.engine_receipt, a.unreal_receipt, a.require_unreal)
    if problems:
        print('REFUSED: ' + '; '.join(problems))
        return 1
    if not a.final:
        print(f'DRY RUN (no --final): {len(files)} files would go to {creature / "Final"}: '
              + ', '.join(f['path'] for f in files))
        return 3
    attempt = a.attempt or (deliver.parent.relative_to(ROOT).as_posix() if deliver.parent.is_relative_to(ROOT)
                            else str(deliver.parent))
    try:
        final, record = copy_final(deliver, creature, attempt, a.replace, a.engine_receipt, a.unreal_receipt,
                                   a.require_unreal)
    except (ValueError, FileExistsError, RuntimeError) as exc:
        print(f'REFUSED: {exc}')
        return 1
    if a.record:
        Path(a.record).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(final / 'final-manifest.json', a.record)
    print(f'FINAL: {len(record["files"])} files in {final}; manifest {final / "final-manifest.json"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
