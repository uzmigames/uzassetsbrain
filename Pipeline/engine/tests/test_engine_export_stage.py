"""Export stage of the factory route: the engine receipt rules, the GLB texture check, the pinned programs, the UzEngine
cook and its gates, the export without a UzEngine, the source rig lineage of the delivered rest data, the engine ROM
board, the whole stage with Blender's runs stood in (a nonzero cook exit, an image that does not decode, a GLB material
that is not the texture set, a rig that changes during the export), and one headless run on the skinned column that
fixtures/skinned-column/fixture.py makes (one combined mesh, FBX + GLB, three lit renders, the UzEngine set, LODs by the
toolbox when it is built). No test runs a real cook: fake_cook stands in for the toolbox operation.

Every run that writes stage files does so inside the repository (fixtures/engine-stage-runs/, ignored by git): the
exporter refuses a rig under _tmp. A failed headless run is kept there (its path is printed)."""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import zlib

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from Pipeline.engine import engine_export_stage as stage  # noqa: E402
from Pipeline.engine import engine_check  # noqa: E402
from Pipeline.engine import rom_contract  # noqa: E402

BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
FIXTURES = Path(__file__).resolve().parent / 'fixtures'
COLUMN = FIXTURES / 'skinned-column/fixture.py'     # makes rig.blend, high.blend and lod0-static.glb
SCRATCH = FIXTURES / 'engine-stage-runs'
LOD_TOOLBOX = ROOT / stage.TOOLBOX                  # without the built toolbox the headless run makes no LOD


def prepare(height=1.2, renders=3, textured=True):
    return {'height_m': height, 'bounds_m': {'min': [0, 0, 0], 'max': [0, 0, height]},
            'materials': [{'material': 'Body', 'base_color_image': 'bc.png' if textured else ''}],
            'renders': [f'r{i}.png' for i in range(renders)]}


PASSING_UZENGINE = {'made': True, 'pass': True, 'problems': [], 'checks': {'diagnostics_pass': True, 'textures_ok': True},
                    'format_discrepancies': [stage.skeleton_format('X')]}
DELIVERED = {'files': {'low_fbx': {}, 'low_glb': {}, 'high_fbx': {}, 'texture_BaseColor': {}, 'texture_Normal': {}, 'texture_ORM': {},
                       'spp': {}}, 'missing': [], 'pending': stage.PENDING,
             'glb_textures': {'pass': True, 'problems': [], 'materials': []}, 'uzengine': PASSING_UZENGINE}


def png(array):
    buffer = io.BytesIO()
    Image.fromarray(np.asarray(array).astype(np.uint8)).save(buffer, format='PNG')
    return buffer.getvalue()


def png16(data):
    """The PNG bytes data as the 16-bit PNG of the same codes (code x 257), as the stage embeds the delivered maps."""
    codes = np.asarray(Image.open(io.BytesIO(data)))
    order = [2, 1, 0, 3][:codes.shape[2]]
    return cv2.imencode('.png', codes[..., order].astype(np.uint16) * 257)[1].tobytes()


def embedded(maps):
    """{slot: 16-bit PNG bytes} of the delivered maps, for make_glb."""
    return {slot: png16(maps[kind].read_bytes())
            for slot, kind in (('base_color', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emissive', 'Emissive'))
            if kind in maps}


def broken_png(data):
    """The PNG bytes data with the image data split over two chunks and the second chunk's type broken: Pillow opens it
    and raises SyntaxError, not an OSError, while decoding."""
    chunks, offset = [], 8
    while offset < len(data):
        length = struct.unpack_from('>I', data, offset)[0]
        chunks.append((data[offset + 4:offset + 8], data[offset + 8:offset + 8 + length]))
        offset += 12 + length
    idat = b''.join(d for t, d in chunks if t == b'IDAT')
    parts = [(t, d) for t, d in chunks if t not in (b'IDAT', b'IEND')] + [
        (b'IDAT', idat[:len(idat) // 2]), (b'\0\0\0\0', idat[len(idat) // 2:]), (b'IEND', b'')]
    return data[:8] + b''.join(struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
                               for t, d in parts)


def delivered_maps(folder, size=8):
    """BaseColor, Normal and ORM PNGs whose ORM R (AO) varies, so a dropped or whitened AO channel shows."""
    rng = np.random.default_rng(3)
    arrays = {'BaseColor': rng.integers(30, 220, (size, size, 3)),
              'Normal': np.broadcast_to(np.array([128, 128, 255]), (size, size, 3)),
              'ORM': np.dstack([rng.integers(40, 200, (size, size)), np.full((size, size), 160), np.zeros((size, size))])}
    maps = {}
    for kind, array in arrays.items():
        maps[kind] = folder / f'T_X_Body_{kind}.png'
        maps[kind].write_bytes(png(array))
    return maps


def make_glb(path, pngs, occlusion=True, material='Body', factor=1, **cut):
    """A minimal GLB whose one material binds the PNG bytes pngs['base_color'], ['normal'] and ['orm'] (the ORM image
    also as the occlusion texture when occlusion) and, when given, ['emissive'] at factor, embedded as Blender's exporter
    embeds them; cut is the material's alphaMode, alphaCutoff and doubleSided."""
    views, images, binary = [], [], b''
    for key in ('base_color', 'normal', 'orm') + (('emissive',) if 'emissive' in pngs else ()):
        views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(pngs[key])})
        images.append({'bufferView': len(views) - 1, 'mimeType': 'image/png'})
        binary += pngs[key] + b'\0' * (-len(pngs[key]) % 4)
    mat = {'name': material, **cut, 'normalTexture': {'index': 1},
           'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 2}}}
    if occlusion:
        mat['occlusionTexture'] = {'index': 2}
    if 'emissive' in pngs:
        mat.update(emissiveTexture={'index': 3}, emissiveFactor=[factor] * 3)
    text = json.dumps({'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(binary)}], 'bufferViews': views,
                       'images': images, 'textures': [{'source': i} for i in range(len(images))], 'materials': [mat]}).encode()
    text += b' ' * (-len(text) % 4)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(binary))
                           + struct.pack('<II', len(text), 0x4E4F534A) + text
                           + struct.pack('<II', len(binary), 0x004E4942) + binary)


# four triangles in two separate UV and 3D areas (positions in metres, UVs in the GLB's top-left convention)
QUAD_A = [([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0.1, 0.9), (0.2, 0.9), (0.1, 0.8)]),
          ([(1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0.2, 0.9), (0.2, 0.8), (0.1, 0.8)])]
QUAD_B = [([(2, 0, 0), (3, 0, 0), (2, 1, 0)], [(0.6, 0.4), (0.7, 0.4), (0.6, 0.3)]),
          ([(3, 0, 0), (3, 1, 0), (2, 1, 0)], [(0.7, 0.4), (0.7, 0.3), (0.6, 0.3)])]


def make_mesh_glb(path, triangles):
    """A minimal indexed GLB of one mesh primitive: POSITION, TEXCOORD_0 and uint32 indices of triangles
    [(three positions, three UVs)]."""
    positions = np.array([p for t in triangles for p in t[0]], np.float32)
    uvs = np.array([u for t in triangles for u in t[1]], np.float32)
    indices = np.arange(len(positions), dtype=np.uint32)
    binary, views = b'', []
    for array in (positions, uvs, indices):
        views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': array.nbytes})
        binary += array.tobytes()
    accessors = [{'bufferView': 0, 'componentType': 5126, 'count': len(positions), 'type': 'VEC3'},
                 {'bufferView': 1, 'componentType': 5126, 'count': len(uvs), 'type': 'VEC2'},
                 {'bufferView': 2, 'componentType': 5125, 'count': len(indices), 'type': 'SCALAR'}]
    text = json.dumps({'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(binary)}], 'bufferViews': views,
                       'accessors': accessors, 'meshes': [{'primitives': [
                           {'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'indices': 2}]}]}).encode()
    text += b' ' * (-len(text) % 4)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(binary))
                           + struct.pack('<II', len(text), 0x4E4F534A) + text
                           + struct.pack('<II', len(binary), 0x004E4942) + binary)


def uv_report(triangles, flagged=(), **summary):
    """A uv.islands report of the toolbox's shape: flagged {triangle: [flags]}, summary overrides."""
    listed = [{'triangle': t, **{flag: flag in flags for flag in stage.UV_FLAGS}} for t, flags in dict(flagged).items()]
    return {'diagnostics_pass': not listed, 'flagged_triangles': listed, 'islands': [],
            'options': {'texture_width': 4096, 'texture_height': 4096},
            'summary': {'triangles': triangles, 'flagged_triangles': len(listed), 'flipped_triangles': 0,
                        'folded_triangles': 0, 'islands': 2, 'close_pairs': 0, 'islands_crossing_tiles': 0,
                        'padding_complete': True, **summary}}


def rgba8_uztexture(pixels):
    """An RGBA8 .uztexture (format 0) of one mip."""
    height, width = pixels.shape[:2]
    data = np.ascontiguousarray(pixels, np.uint8).tobytes()
    return (b'UTXZ' + struct.pack('<6I', 1, width, height, 1, 0, 1)).ljust(64, b'\0') + \
        struct.pack('<QQII', 88, len(data), width, height) + data


def masked_uzmat(name, cutoff, two_sided):
    """The .uzmat the toolbox ships for a MASK material: UzPainter's graph with the derived sides and clip value."""
    return {'version': 1, 'blendMode': 'Masked', 'twoSided': two_sided, 'expressions': [
        {'id': 1, 'type': 'PBROutput', 'inputs': [{'pin': 0, 'srcExpr': 2, 'srcPin': 0}, {'pin': 5, 'srcExpr': 2, 'srcPin': 4}],
         'floatParams': {'alphaClipThreshold': cutoff}},
        {'id': 2, 'type': 'TextureSample', 'stringParams': {'texturePath': f'{name}_albedo.uztexture'}}]}


def fake_cook(*knobs, exit_code=None, cut_knobs=()):
    """A stand-in for the pinned toolbox's delivery.cook_uzengine (no test needs a real cook): placeholder cooked files
    and a report of the operation's shape (Toolbox/src/ops_delivery.cpp) with the real hashes of the GLB, the images it
    embeds, the pinned UzPainter and the files; each knob edits the report before it is written, each cut knob the
    {binding: texture bytes} and the .uzmat before they are; exit_code replaces the operation's exit (0 when the report
    passes its own diagnostics, else 2)."""
    def run(toolbox, glb, document, out_dir, timeout_s):
        doc = json.loads(Path(document).read_text(encoding='utf-8'))
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True)

        def cooked(name, data):
            (out_dir / name).write_bytes(data)
            return stage.sha256(out_dir / name)

        mesh, skeleton = f'{Path(glb).stem}.uzmesh', f'{doc["skeleton_name"]}.uzskel'
        report = {'operation': 'delivery.cook_uzengine', 'diagnostics_pass': True,
                  'source_files': [{'path': str(glb), 'sha256': stage.sha256(glb)},
                                   {'path': str(document), 'sha256': stage.sha256(document)}],
                  'engine_contract': {'checked': True, 'drift': False, 'commit': 'bb5b5565',
                                      'headers': [{'path': 'engine/animation/skeleton_io.h', 'matches': True}]},
                  'mesh': {'file': mesh, 'sha256': cooked(mesh, b'UZMS'), 'skinned': True, 'reread_ok': True,
                           'skeleton_path': skeleton},
                  'skeleton': {'file': skeleton, 'sha256': cooked(skeleton, b'UZSK'), 'reread_ok': True},
                  'textures': {'requested': True, 'ok': True, 'materials': [],
                               'cooker': {'sha256': stage.sha256(doc['uzpainter_exe']), 'verb': 'cook-uzengine'}},
                  'files': [mesh, skeleton]}
        for m in stage.glb_images(glb):
            name = m['material']
            data = {b: b'UZTX ' + b.encode() for b in ('albedo', 'normal', 'orm', 'emissive')}
            uzmat = {'version': 1}
            if m['alpha_mode'] == 'MASK':                      # a masked set's cut is read back from these two files
                data['albedo'] = rgba8_uztexture(np.asarray(Image.open(io.BytesIO(m['slots']['base_color']['data']))))
                uzmat = masked_uzmat(name, m['alpha_cutoff'], m['double_sided'])
            for edit in cut_knobs:
                edit(data, uzmat)
            items = [{'path': f'{name}_{b}.uztexture', 'format': 'uztexture', 'verified': True,
                      'sha256': cooked(f'{name}_{b}.uztexture', data[b]),
                      'receipt': {'uztexture': {'binding': b}}} for b in data]
            items.append({'path': f'{name}.uzmat', 'format': 'uzmat', 'verified': True,
                          'sha256': cooked(f'{name}.uzmat', json.dumps(uzmat).encode()), 'receipt': {'uzmat': {}}})
            report['files'] += [i['path'] for i in items]
            report['textures']['materials'].append(
                {'name': name, 'cook': {'verified': True, 'files': items},
                 'embedded_images': {r: {'sha256': m['slots'][r]['sha256']} for r in ('base_color', 'normal', 'orm', 'emissive')
                                     if r in m['slots']}})
        for knob in knobs:
            knob(report)
        (out_dir / 'report.json').write_text(json.dumps(report), encoding='utf-8')
        code = exit_code if exit_code is not None else 0 if report['diagnostics_pass'] else 2
        return code, report, 'fake cook'
    return run


class ReceiptRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        for name in ('SKM_X.fbx', 'SKM_X.glb'):
            (self.dir / name).write_bytes(b'data')
        self.split = {'status': 'pass', 'split': False, 'name': 'X', 'faces_source': 10, 'parts': {},
                      'combined': {'faces': 10, 'files': {'fbx': {'path': 'SKM_X.fbx'}, 'glb': {'path': 'SKM_X.glb'}}}}

    def test_one_combined_mesh_passes(self):
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED)
        self.assertEqual((r['status'], r['split'], r['faces_missing'], r['files_missing']), ('pass', False, 0, 0))
        self.assertIn('engine_check.py', r['unreal_import'])
        self.assertEqual((r['uzengine']['status'], r['uzengine']['diagnostics_pass'], r['glb_textures']['pass']),
                         ('pass', True, True))
        self.assertEqual(r['uzengine']['format_discrepancies'][0]['delivered']['name'], 'SK_X.uzskel')

    def test_each_rule_fails(self):
        cases = [(dict(self.split, status='fail'), prepare(), 'export failed'),
                 (dict(self.split, combined=dict(self.split['combined'], faces=9)), prepare(), 'faces missing'),
                 (self.split, prepare(textured=False), 'without a BaseColor'),
                 (self.split, prepare(height=1.4), 'height'),
                 (self.split, prepare(renders=1), 'renders'),
                 (dict(self.split, split=True), prepare(), 'without --parts')]
        incomplete = dict(DELIVERED, missing=['spp'])
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, incomplete)
        self.assertEqual((r['status'], r['delivery_files_missing']), ('fail', 1))
        for split, prep, words in cases:
            r = stage.receipt(split, prep, 1.2, 0.05, self.dir, False, DELIVERED)
            self.assertEqual(r['status'], 'fail', words)
            self.assertIn(words, ' '.join(r['failures']))
        # the GLB check and the UzEngine set are part of the delivery: absent or failed, the receipt fails
        for delivery, words in ((dict(DELIVERED, glb_textures=None), 'not checked'),
                                (dict(DELIVERED, glb_textures={'pass': False, 'problems': ['orm R (AO) differs']}),
                                 'orm R (AO) differs'),
                                (dict(DELIVERED, uzengine=None), 'UzEngine set: not cooked'),
                                (dict(DELIVERED, uzengine={'pass': False, 'problems': ['textures not requested']}),
                                 'textures not requested')):
            r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, delivery)
            self.assertEqual(r['status'], 'fail', words)
            self.assertIn(words, ' '.join(r['failures']))
        self.assertEqual(stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False,
                                       dict(DELIVERED, uzengine=None))['uzengine']['status'], 'fail')

    def test_glb_texture_check_decodes_every_channel(self):
        maps = delivered_maps(self.dir)
        pngs = embedded(maps)
        make_glb(self.dir / 'ok.glb', pngs)
        ok = stage.glb_texture_check(self.dir / 'ok.glb', maps)
        self.assertEqual((ok['pass'], ok['problems']), (True, []))
        material = ok['materials'][0]
        self.assertEqual(material['slots']['orm']['max_abs_diff'], {'R (AO)': 0, 'G (roughness)': 0, 'B (metallic)': 0})
        self.assertEqual({s['bit_depth'] for s in material['slots'].values()}, {16})
        self.assertEqual({d for s in material['slots'].values() for d in s['max_abs_diff_16bit'].values()}, {0})
        self.assertTrue(material['occlusion_shares_orm_image'])
        # the exporter's repacking path fills an unmapped R with white: a PNG exists, the AO is gone
        orm = np.asarray(Image.open(maps['ORM'])).copy()
        orm[..., 0] = 255
        make_glb(self.dir / 'noao.glb', dict(pngs, orm=png16(png(orm))))
        lost = ' '.join(stage.glb_texture_check(self.dir / 'noao.glb', maps)['problems'])
        self.assertIn("Body orm: channels ['R (AO)'] differ from the delivered ORM", lost)
        self.assertIn("Body occlusion: channels ['R (AO)'] differ", lost)
        make_glb(self.dir / 'noocc.glb', pngs, occlusion=False)
        self.assertIn('Body: no occlusion texture in the GLB',
                      stage.glb_texture_check(self.dir / 'noocc.glb', maps)['problems'])
        # the masters embedded instead of the delivered copies (the order the cook must never see)
        masters = {k: png16(png(np.kron(np.asarray(Image.open(maps[m])), np.ones((2, 2, 1), np.uint8))))
                   for k, m in (('base_color', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'))}
        make_glb(self.dir / 'master.glb', masters)
        self.assertIn('Body orm: embedded at [16, 16] px, the delivered ORM is [8, 8] px',
                      stage.glb_texture_check(self.dir / 'master.glb', maps)['problems'])
        (self.dir / 'bad.glb').write_bytes(b'not a glb at all')
        bad = stage.glb_texture_check(self.dir / 'bad.glb', maps)
        self.assertFalse(bad['pass'])
        self.assertIn('not readable', bad['problems'][0])
        # an image that does not decode is a recorded problem, never a crash: an embedded ORM whose second
        # data chunk is broken (Pillow raises SyntaxError), a truncated embedded BaseColor, a delivered map not an image
        half = pngs['base_color'][:len(pngs['base_color']) // 2]
        make_glb(self.dir / 'broken.glb', dict(pngs, orm=broken_png(pngs['orm']), base_color=half))
        broken = stage.glb_texture_check(self.dir / 'broken.glb', maps)
        self.assertFalse(broken['pass'])
        for slot, image in (('orm', 2), ('occlusion', 2), ('base_color', 0)):
            self.assertTrue(any(p.startswith(f'Body {slot}: the embedded image {image} does not decode')
                                for p in broken['problems']), broken['problems'])
        self.assertIn('SyntaxError', ' '.join(p for p in broken['problems'] if p.startswith('Body orm')))
        self.assertEqual(broken['materials'][0]['slots']['normal']['max_abs_diff'], {'R': 0, 'G': 0, 'B': 0})
        (self.dir / 'garbage.png').write_bytes(b'not an image')
        unreadable = stage.glb_texture_check(self.dir / 'ok.glb', dict(maps, ORM=self.dir / 'garbage.png'))
        self.assertFalse(unreadable['pass'])
        self.assertTrue(unreadable['problems'][0].startswith('the delivered ORM map does not decode'), unreadable)
        self.assertEqual(unreadable['problems'][1:], ['Body orm: not compared, no decoded delivered ORM map',
                                                      'Body occlusion: not compared, no decoded delivered ORM map'])

    def test_glb_images_are_16_bit_containers_of_the_delivered_codes(self):
        maps = delivered_maps(self.dir)
        maps['Emissive'] = self.dir / 'T_X_Body_Emissive.png'
        maps['Emissive'].write_bytes(png(np.full((8, 8, 3), (90, 220, 40))))
        # the stage's own container: the same file names, 16 bits, every sample code x 257, the delivered files as they were
        before = {k: stage.sha256(p) for k, p in maps.items()}
        files = stage.embedded_maps(self.dir / 'embed', maps)
        self.assertEqual({k: p.name for k, p in files.items()}, {k: p.name for k, p in maps.items()})
        self.assertEqual({k: stage.sha256(p) for k, p in maps.items()}, before)
        for kind, path in files.items():
            stored = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
            self.assertEqual((stored.dtype, stored.shape), (np.uint16, (8, 8, 3)))
            np.testing.assert_array_equal(stored[..., ::-1], np.asarray(Image.open(maps[kind])).astype(np.uint16) * 257)
        slots = (('base_color', 'BaseColor'), ('normal', 'Normal'), ('orm', 'ORM'), ('emissive', 'Emissive'))
        pngs = {slot: files[kind].read_bytes() for slot, kind in slots}
        make_glb(self.dir / 'ok.glb', pngs)
        self.assertEqual(stage.glb_texture_check(self.dir / 'ok.glb', maps)['problems'], [])
        # an 8-bit embedded image crashes the pinned UzPainter: refused in every slot, the emissive included
        for slot, kind in slots:
            make_glb(self.dir / 'eight.glb', dict(pngs, **{slot: maps[kind].read_bytes()}))
            check = stage.glb_texture_check(self.dir / 'eight.glb', maps)
            self.assertFalse(check['pass'], slot)
            self.assertIn(f'Body {slot}: the embedded image is 8-bit', check['problems'][0])
        # a sample off by its low byte alone: Pillow's 8-bit comparison sees nothing, the 16-bit one does
        samples = cv2.imread(str(files['ORM']), cv2.IMREAD_UNCHANGED)
        samples[3, 4, 1] ^= 1
        make_glb(self.dir / 'low.glb', dict(pngs, orm=cv2.imencode('.png', samples)[1].tobytes()))
        low = stage.glb_texture_check(self.dir / 'low.glb', maps)
        self.assertEqual(low['problems'], ["Body orm: 16-bit samples of ['G (roughness)'] are not the delivered ORM codes x 257"])
        self.assertEqual(low['materials'][0]['slots']['orm']['max_abs_diff']['G (roughness)'], 0)

    def test_negative_z_of_the_normal_is_mirrored_in_the_glb_alone(self):
        maps = delivered_maps(self.dir)
        normal = np.asarray(Image.open(maps['Normal'])).copy()
        normal[0, :5] = [(3, 90, 127), (3, 90, 128), (250, 90, 0), (128, 1, 126), (0, 0, 129)]
        maps['Normal'].write_bytes(png(normal))
        before = {k: stage.sha256(p) for k, p in maps.items()}
        files = stage.embedded_maps(self.dir / 'embed', maps)
        pngs = {slot: files[kind].read_bytes() for slot, kind in (('base_color', 'BaseColor'), ('normal', 'Normal'),
                                                                   ('orm', 'ORM'))}
        stored = cv2.imread(str(files['Normal']), cv2.IMREAD_UNCHANGED)[..., ::-1]
        self.assertEqual(stored[0, :5].tolist(), [[c * 257 for c in t] for t in (
            (3, 90, 128), (3, 90, 128), (250, 90, 255), (128, 1, 129), (0, 0, 129))])
        self.assertGreater(int(stored[..., 2].min()), 32767)                       # nothing UzPainter refuses
        np.testing.assert_array_equal(stored[1:], normal[1:].astype(np.uint16) * 257)
        make_glb(self.dir / 'ok.glb', pngs)
        ok = stage.glb_texture_check(self.dir / 'ok.glb', maps, before)
        self.assertEqual((ok['pass'], ok['problems']), (True, []))
        record = ok['materials'][0]['slots']['normal']['negative_z']
        self.assertEqual((record['rule'], record['delivered_texels'], record['mirrored_texels']), (stage.NEGATIVE_Z_RULE, 3, 3))
        self.assertEqual((record['delivered_sha256_before'], record['delivered_sha256_after']), (before['Normal'],) * 2)
        # left negative, set to 128, or mirrored where the delivered Z is positive: each fails
        flat, extra = normal.copy(), normal.copy()
        flat[..., 2] = np.maximum(normal[..., 2], 128)
        extra[..., 2] = np.where(normal[..., 2] <= 127, 255 - normal[..., 2], normal[..., 2])
        extra[4, 4, 2] = 255 - extra[4, 4, 2]
        for other in (normal, flat, extra):
            make_glb(self.dir / 'other.glb', dict(pngs, normal=png16(png(other))))
            self.assertIn("Body normal: channels ['B'] differ from the delivered Normal",
                          stage.glb_texture_check(self.dir / 'other.glb', maps, before)['problems'])
        # the exception is the normal's alone: an ORM whose B is mirrored fails
        orm = np.asarray(Image.open(maps['ORM'])).copy()
        orm[..., 2] = 255 - orm[..., 2]
        make_glb(self.dir / 'orm.glb', dict(pngs, orm=png16(png(orm))))
        self.assertIn("Body orm: channels ['B (metallic)'] differ from the delivered ORM",
                      stage.glb_texture_check(self.dir / 'orm.glb', maps, before)['problems'])
        # the delivered PNG is never edited to match
        changed = stage.glb_texture_check(self.dir / 'ok.glb', maps, dict(before, Normal='0' * 64))
        self.assertIn('the delivered Normal map changed since its delivery', changed['problems'][0])

    def test_glb_of_a_masked_set_cuts_as_the_unreal_material(self):
        from Pipeline.engine.final_delivery_stage import MASK_CUTOFF
        editor = (ROOT / 'Pipeline/engine/engine_check_editor.py').read_text(encoding='utf-8')
        self.assertIn(f"set_editor_property('opacity_mask_clip_value', {MASK_CUTOFF})", editor)
        maps = delivered_maps(self.dir)
        mask = np.arange(0, 256, 4, dtype=np.uint8).reshape(8, 8)
        maps['Opacity'] = self.dir / 'T_X_Body_Opacity.png'
        Image.fromarray(mask).save(maps['Opacity'])                                    # one grey channel, as painted
        files = stage.embedded_maps(self.dir / 'embed', maps)
        self.assertEqual(sorted(files), ['BaseColor', 'Normal', 'ORM'])                 # the mask is the colour's alpha
        base = cv2.imread(str(files['BaseColor']), cv2.IMREAD_UNCHANGED)
        np.testing.assert_array_equal(base[..., 3], mask.astype(np.uint16) * 257)
        pngs = {slot: files[kind].read_bytes() for slot, kind in (('base_color', 'BaseColor'), ('normal', 'Normal'),
                                                                   ('orm', 'ORM'))}
        cut = {'alphaMode': 'MASK', 'alphaCutoff': float(np.float32(MASK_CUTOFF)), 'doubleSided': True}
        make_glb(self.dir / 'ok.glb', pngs, **cut)
        ok = stage.glb_texture_check(self.dir / 'ok.glb', maps)
        self.assertEqual((ok['pass'], ok['problems']), (True, []))
        self.assertEqual(ok['materials'][0]['slots']['base_color']['max_abs_diff_16bit'], {'R': 0, 'G': 0, 'B': 0, 'A': 0})
        for change in ({'alphaMode': 'OPAQUE'}, {'alphaMode': 'BLEND'}, {'alphaCutoff': 0.5}, {'doubleSided': False}):
            make_glb(self.dir / 'other.glb', pngs, **dict(cut, **change))
            self.assertEqual([p.split(':')[0] for p in stage.glb_texture_check(self.dir / 'other.glb', maps)['problems']],
                             ['Body'], change)
        # the mask left out, or another mask
        make_glb(self.dir / 'opaque.glb', dict(pngs, base_color=png16(maps['BaseColor'].read_bytes())), **cut)
        base[2, 2, 3] ^= 0xffff
        make_glb(self.dir / 'mask2.glb', dict(pngs, base_color=cv2.imencode('.png', base)[1].tobytes()), **cut)
        for other in ('opaque.glb', 'mask2.glb'):
            self.assertIn("Body base_color: channels ['A'] differ from the delivered BaseColor",
                          stage.glb_texture_check(self.dir / other, maps)['problems'])
        Image.fromarray(mask[:4, :4]).save(maps['Opacity'])
        with self.assertRaisesRegex(ValueError, 'the delivered Opacity is'):
            stage.embedded_maps(self.dir / 'embed2', maps)
        self.assertFalse(stage.glb_texture_check(self.dir / 'ok.glb', maps)['pass'])

    def test_cook_pins_refused_before_any_work(self):
        for name, data in (('r.blend', b'blend'), ('a.png', b'png'), ('b.png', b'png'), ('c.png', b'png'),
                           ('h.blend', b'blend'), ('s.spp', b'spp'), ('tb.exe', b'toolbox build'), ('up.exe', b'uzp'),
                           ('lod.exe', b'lod toolbox build')):
            (self.dir / name).write_bytes(data)
        (self.dir / 'k.json').write_text(json.dumps({'height_m': 1.2}))
        (self.dir / 'engine').mkdir()
        base = ['--out', str(self.dir / 'out'), '--rig', str(self.dir / 'r.blend'), '--basecolor', str(self.dir / 'a.png'),
                '--normal', str(self.dir / 'b.png'), '--orm', str(self.dir / 'c.png'), '--high', str(self.dir / 'h.blend'),
                '--spp', str(self.dir / 's.spp'), '--name', 'X', '--set', 'Body', '--contract', str(self.dir / 'k.json')]
        good = {'--cook-toolbox': str(self.dir / 'tb.exe'), '--cook-toolbox-sha256': stage.sha256(self.dir / 'tb.exe'),
                '--uzpainter': str(self.dir / 'up.exe'), '--uzpainter-sha256': stage.sha256(self.dir / 'up.exe'),
                '--lod-toolbox': str(self.dir / 'lod.exe'), '--lod-toolbox-sha256': stage.sha256(self.dir / 'lod.exe'),
                '--uzengine-runtime': str(self.dir / 'engine')}
        cases = [({'--cook-toolbox-sha256': '0' * 64}, 'the pin is ' + '0' * 64 + ': refused'),
                 ({'--cook-toolbox': ''}, '--cook-toolbox names no program'),
                 ({'--uzpainter': str(self.dir / 'gone.exe')}, 'gone.exe is missing'),
                 ({'--cook-toolbox-sha256': 'xyz'}, "'xyz' is not a SHA-256"),
                 ({'--uzengine-runtime': str(self.dir / 'nowhere')}, 'nowhere is not a folder (--uzengine-runtime'),
                 ({'--cook-timeout-s': '0'}, '--cook-timeout-s must be 1..3600'),
                 # the LODs (requested by the default --lod-ratios) have a program of their own
                 ({'--lod-toolbox': ''}, '--lod-toolbox names no program'),
                 ({'--lod-toolbox-sha256': '0' * 64}, '--lod-toolbox: '),
                 ({'--lod-toolbox': str(self.dir / 'lodgone.exe')}, 'lodgone.exe is missing'),
                 ({'--lod-toolbox-sha256': stage.sha256(self.dir / 'tb.exe')}, '--lod-toolbox: ')]
        runs = [base + [x for k, v in {**good, **change}.items() for x in (k, v)] for change, _ in cases]
        for argv, words in zip(runs, [w for _, w in cases]):
            with self.subTest(words=words), redirect_stdout(io.StringIO()) as printed:
                self.assertEqual(stage.main(argv), 2)
                self.assertIn(words, printed.getvalue())
                self.assertFalse((self.dir / 'out').exists())       # refused before any folder or Blender run

    def test_a_program_without_a_hash_is_pinned_for_the_run(self):
        # the toolbox and UzPainter are built from source, so nobody can know their hash beforehand: it is taken at the
        # start and holds for the run; a hash that is given must match; a relative path is under the repository
        exe = self.dir / 'tool.exe'
        exe.write_bytes(b'a build')
        self.assertEqual(stage.pinned(exe, '', '--tool'), (exe.resolve(), stage.sha256(exe), None))
        self.assertTrue(stage.pin_holds({'path': str(exe), 'sha256': stage.sha256(exe)}))
        self.assertIn('refused', stage.pinned(exe, '0' * 64, '--tool')[2])
        with mock.patch.object(stage, 'ROOT', self.dir):
            self.assertEqual(stage.pinned('tool.exe', None, '--tool')[0], exe.resolve())
        a = stage.parser().parse_args(['--out', 'o', '--rig', 'r', '--basecolor', 'b', '--normal', 'n', '--orm', 'm', '--high', 'h',
                                       '--spp', 's', '--name', 'X', '--set', 'Body', '--contract', 'c', '--lod-toolbox', '--uzpainter'])
        self.assertEqual((a.lod_toolbox, a.cook_toolbox, a.uzpainter), (stage.TOOLBOX, stage.TOOLBOX, stage.UZPAINTER))

    def test_lods_run_on_the_pinned_toolbox_only(self):
        # every geometry.simplify, uv.islands and geometry.validate of every level runs on the pinned build, recorded in
        # the level and the receipt; a build that changes during a level fails it, and the next level is refused before
        # any toolbox run (Blender's weight carry and export stood in)
        exe = self.dir / 'lod-toolbox.exe'
        exe.write_bytes(b'lod toolbox build')
        pin = {'path': str(exe), 'sha256': stage.sha256(exe)}
        calls = []

        def toolbox(argv, timeout_s=900):
            calls.append(list(argv))
            if argv[2] == 'geometry.simplify':
                out = Path(argv[argv.index('--output-dir') + 1])
                out.mkdir(parents=True, exist_ok=True)
                make_mesh_glb(out / 'simplified.glb', QUAD_A + QUAD_B)
                report = {'diagnostics_pass': True, 'summary': {'result_triangles': 10},
                          'surface_distance': {'max_m': 0.001}}
                (out / 'report.json').write_text(json.dumps(report))
                return 0, report, ''
            if argv[2] == 'uv.islands':
                return 0, uv_report(4), ''
            return 0, {'diagnostics_pass': True, 'summary': {}, 'components': [{}]}, ''

        def blender(argv, timeout_s):
            if '--blender-lod' in argv:
                config = json.loads(Path(argv[argv.index('--blender-lod') + 1]).read_text(encoding='utf-8'))
                Path(config['receipt']).write_text(json.dumps({'unweighted_vertices': 0, 'vertex_groups': 2}))
            else:
                out, name = Path(argv[argv.index('--out') + 1]), argv[argv.index('--name') + 1]
                out.mkdir(parents=True, exist_ok=True)
                (out / f'SKM_{name}.fbx').write_bytes(b'lod')
                (out / f'SKM_{name}.glb').write_bytes(lod_glb.pop(0) if lod_glb else b'lod')
                (out / 'split-report.json').write_text(json.dumps({'status': 'pass'}))
            return subprocess.CompletedProcess(argv, 0, '', '')

        def levels(folder, run_toolbox, lod0_glb=None, **route):
            with mock.patch.object(stage, 'toolbox_json', run_toolbox), mock.patch.object(stage, 'blender', blender):
                return stage.lod_levels(self.dir / folder / 'work', self.dir / folder / 'export', 'X',
                                        self.dir / 'lod0.glb', self.dir / 'textured.blend', [0.5, 0.25], [0.01, 0.02], pin,
                                        lod0_glb, **route)

        make_mesh_glb(self.dir / 'lod0.glb', QUAD_A + QUAD_B)
        lod_glb = []
        passing = levels('pinned', toolbox)
        self.assertEqual([(l['pass'], l['failures']) for l in passing], [(True, [])] * 2)
        # one uv.islands of the LOD0 (the reference of every level), then three operations per level
        self.assertEqual(sorted(c[2] for c in calls),
                         sorted(['uv.islands'] + ['geometry.simplify', 'uv.islands', 'geometry.validate'] * 2))
        self.assertTrue(all('--max-overlap-candidates' in c for c in calls if c[2] == 'geometry.simplify'))
        self.assertEqual({c[0] for c in calls}, {str(exe)})
        self.assertEqual([l['toolbox'] for l in passing], [pin, pin])
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED, passing, 2, pin)
        self.assertEqual((r['status'], r['lods']['toolbox']), ('pass', pin))
        self.assertEqual([l['toolbox'] for l in r['lods']['levels']], [pin, pin])

        # one maker per level: only the level that names collapse runs lod_collapse.py, and only that level records it
        made = []

        def collapse_level(exe, script, static_glb, skinned_glb, base, folder, ratio, allowance_m, target):
            made.append(folder.name)
            (folder / 'simplify').mkdir(parents=True, exist_ok=True)
            make_mesh_glb(folder / 'simplify' / 'simplified.glb', QUAD_A + QUAD_B)
            return 0, {'diagnostics_pass': True, 'summary': {'result_triangles': 10}, 'surface_distance': {'max_m': 0.001}}, ''

        calls.clear()
        with mock.patch.object(stage, 'collapse_level', collapse_level), mock.patch.object(stage, 'toolbox_self_report', lambda *a: ({}, '')):
            mixed = levels('mixed', toolbox, collapse=pin, routes=['simplify', 'collapse'])
        self.assertEqual([l['pass'] for l in mixed], [True, True])
        self.assertEqual((made, [l.get('route') for l in mixed]), (['lod2'], [None, {'collapse': pin}]))
        self.assertEqual(sum(c[2] == 'geometry.simplify' for c in calls), 1)

        # every level's GLB binds the LOD0's material: a LOD without the cut fails its level
        pngs = embedded(delivered_maps(self.dir))
        for path, mode in (('delivered.glb', 'MASK'), ('uncut.glb', 'OPAQUE')):
            make_glb(self.dir / path, pngs, alphaMode=mode)
        lod_glb = [(self.dir / path).read_bytes() for path in ('delivered.glb', 'uncut.glb')]
        bound = levels('bound', toolbox, self.dir / 'delivered.glb')
        self.assertEqual([(l['pass'], l['material_equals_lod0']) for l in bound], [(True, True), (False, False)])
        self.assertIn('does not bind the LOD0 material', bound[1]['failures'][0])

        def changing(argv, timeout_s=900):
            result = toolbox(argv, timeout_s)
            if argv[2] == 'geometry.validate':
                exe.write_bytes(b'another build')
            return result

        calls.clear()
        changed = levels('changed', changing)
        self.assertEqual([l['pass'] for l in changed], [False, False])
        self.assertIn('changed during the level', ' '.join(changed[0]['failures']))
        self.assertEqual(len(changed[1]['failures']), 1)
        self.assertIn('changed or vanished since the start of the stage: refused', changed[1]['failures'][0])
        self.assertEqual(len(calls), 4)                              # LOD0 + level 1; level 2 never ran the changed build
        self.assertEqual(stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED, changed, 2,
                                       pin)['status'], 'fail')

    def test_rom_board_composes_the_seven_receipt_frames(self):
        unreal = self.dir / 'unreal'
        (unreal / 'export').mkdir(parents=True)
        (unreal / 'review').mkdir()
        colours = {}
        renders, samples = {}, {}
        for index, pose in enumerate(rom_contract.POSES):
            frame = index * rom_contract.HOLD + rom_contract.HOLD // 2
            path = unreal / 'review' / f'unreal-{frame:04d}.png'
            colours[pose] = (20 + 30 * index, 200 - 20 * index, 90)
            Image.fromarray(np.full((60, 40, 4), colours[pose] + (255,), np.uint8)).save(path)
            renders[pose] = {'path': str(path), 'sha256': stage.sha256(path)}
            samples[pose] = {'frame': frame, 'status': 'pass'}
        good = {'status': 'pass', 'visual_review': 'pending',
                'rom': {'status': 'pass', 'renders': renders, 'actor_samples': samples,
                        'skinning_visual_review': 'pending'}}

        def board(receipt):
            (unreal / 'export/engine-receipt.json').write_text(json.dumps(receipt))
            (unreal / 'review/board.png').unlink(missing_ok=True)
            return stage.rom_board(unreal, tile_height=60)

        target, problems = board(good)
        self.assertEqual((target, problems), (unreal / 'review/board.png', []))
        with Image.open(target) as image:
            self.assertEqual(image.size, (7 * 40, 36 + 60))
            pixels = np.asarray(image.convert('RGB'))
        for index, pose in enumerate(rom_contract.POSES):                       # the receipt's pose order, left to right
            self.assertEqual(tuple(int(v) for v in pixels[36 + 30, index * 40 + 20]), colours[pose], pose)
        self.assertGreater(int((pixels[:36] < 128).sum()), 0)                    # the pose and frame labels
        with redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(stage.main(['--rom-board', str(unreal)]), 0)
        self.assertIn('ROM BOARD:', printed.getvalue())
        # a failed check, a check without ROM, a frame changed after the receipt, a missing pose: no board at all
        changed = json.loads(json.dumps(good))
        changed['rom']['renders']['squat']['sha256'] = '0' * 64
        missing = json.loads(json.dumps(good))
        del missing['rom']['renders']['fist']
        shifted = json.loads(json.dumps(good))
        shifted['rom']['actor_samples']['twist']['frame'] = 136
        for receipt, words in ((dict(good, status='fail'), 'the engine receipt did not pass'),
                               ({k: v for k, v in good.items() if k != 'rom'}, 'no passing engine ROM'),
                               (changed, 'squat: unreal-0105.png changed since the receipt'),
                               (missing, 'not exactly the poses'),
                               (shifted, 'twist: the receipt names')):
            with self.subTest(words=words):
                target, problems = board(receipt)
                self.assertIsNone(target)
                self.assertIn(words, ' '.join(problems))
                self.assertFalse((unreal / 'review/board.png').exists())
        with redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(stage.main(['--rom-board', str(unreal)]), 1)
            self.assertEqual(stage.main(['--rom-board', str(self.dir / 'nowhere')]), 2)
        self.assertIn('REFUSED:', printed.getvalue())
        self.assertIn('INVALID: --rom-board', printed.getvalue())

    def test_uzengine_set_gated_with_a_fake_cook(self):
        maps = delivered_maps(self.dir)
        glb = self.dir / 'SKM_X.glb'                                   # also the export's delivered GLB of setUp
        make_glb(glb, embedded(maps))
        check = stage.glb_texture_check(glb, maps)
        for name, data in (('tb.exe', b'toolbox build'), ('up.exe', b'uzpainter build')):
            (self.dir / name).write_bytes(data)
        toolbox = {'path': str(self.dir / 'tb.exe'), 'sha256': stage.sha256(self.dir / 'tb.exe')}
        uzpainter = {'path': str(self.dir / 'up.exe'), 'sha256': stage.sha256(self.dir / 'up.exe')}

        def cook(folder, *knobs, run=None, skip=None, texture_set='Body', exit_code=None):
            (self.dir / folder / 'work').mkdir(parents=True)
            with mock.patch.object(stage, 'run_cook', run or fake_cook(*knobs, exit_code=exit_code)):
                return stage.uzengine_set('X', texture_set, self.dir / folder / 'work', self.dir / folder / 'export',
                                          glb, check, toolbox, uzpainter, self.dir, 900, skip)

        record, files = cook('ok')
        self.assertEqual((record['pass'], record['problems']), (True, []))
        self.assertTrue(all(record['checks'][k] for k in ('diagnostics_pass', 'mesh_skinned', 'textures_requested',
                                                           'textures_ok', 'engine_handshake', 'input_glb_matches',
                                                           'cooker_matches_pin', 'cook_inputs_match_glb')))
        self.assertEqual(sorted(files), sorted(['uzengine_cook_report', 'uzengine_mesh', 'uzengine_skeleton'] +
                                               [f'uzengine_Body_{b}' for b in ('albedo', 'normal', 'orm', 'emissive',
                                                                               'material')]))
        self.assertEqual((files['uzengine_skeleton'][1], files['uzengine_cook_report'][1]),
                         ('uzengine/SK_X.uzskel', 'uzengine/cook-report.json'))
        document = json.loads((self.dir / 'ok/work/uzengine-cook.json').read_text(encoding='utf-8'))
        self.assertEqual((document['schema'], document['textures'], document['skeleton_name'], document['uzpainter_exe'],
                          document['engine_dir']), ('uzasset.uzengine-cook/1', True, 'SK_X', uzpainter['path'],
                                                    str(self.dir)))
        self.assertEqual([(d['documented']['name'], d['delivered']['name'], d['renamed'])
                          for d in record['format_discrepancies']], [('.uzskeleton', 'SK_X.uzskel', False)])
        # delivered with the set: the manifest, the receipt and the Final checks all pass on it
        (self.dir / 'high.fbx').write_bytes(b'fbx')
        (self.dir / 'p.spp').write_bytes(b'spp')
        manifest = stage.delivery_set(self.dir / 'deliver', 'X', 'Body', self.dir, self.dir / 'high.fbx', maps,
                                      self.dir / 'p.spp', 2048, files, glb_textures=check, uzengine=record)
        self.assertEqual(manifest['missing'], [])
        self.assertTrue((self.dir / 'deliver/uzengine/SKM_X.uzmesh').is_file())
        self.assertEqual(stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, manifest)['status'], 'pass')
        from Pipeline.engine import final_delivery_stage as final
        self.assertEqual(final.uzengine_problems(manifest, self.dir / 'deliver'), [])
        # every way the cook is not a creature delivery fails the record
        for folder, knobs, words in (
                ('notex', [lambda r: r['textures'].update(requested=False, ok='not requested')], 'not requested'),
                ('drift', [lambda r: r['engine_contract'].update(drift=True)], 'handshake'),
                ('otherinput', [lambda r: r['textures']['materials'][0]['embedded_images']['orm'].update(sha256='0' * 64)],
                 "the cooked inputs are not the images the GLB embeds: ['Body/orm']"),
                ('renamed', [lambda r: r['textures']['materials'][0].update(name='Body_001')],
                 "the cooked material is ['Body_001'], not the texture set 'Body'")):
            record, _ = cook(folder, *knobs)
            self.assertFalse(record['pass'], folder)
            self.assertIn(words, ' '.join(record['problems']))
        # a nonzero exit fails the set on its own, the report otherwise passing every gate
        record, files = cook('exit7', exit_code=7)
        self.assertEqual((record['pass'], record['exit_code'], record['problems']),
                         (False, 7, ['delivery.cook_uzengine exited 7: a nonzero exit fails the cook whatever its report '
                                     'says: fake cook']))
        self.assertTrue(all(v for k, v in record['checks'].items() if isinstance(v, bool)), record['checks'])
        # the cook names the .uzmat and .uztexture after the GLB material: another texture set is refused, never cooked
        never = mock.Mock(side_effect=AssertionError('the cook ran'))
        record, files = cook('otherset', run=never, texture_set='Armor')
        self.assertEqual((record['pass'], files, never.called), (False, {}, False))
        self.assertEqual(record['problems'], ["the GLB material is ['Body'], not the texture set 'Armor': the cook names "
                                              'the .uzmat and the .uztexture after it, refused'])
        self.assertFalse((self.dir / 'otherset/work/uzengine-cook.json').exists())
        record, files = cook('noreport', run=lambda *a: (1, None, 'Unknown operation: delivery.cook_uzengine'))
        self.assertEqual((record['pass'], files), (False, {}))
        self.assertIn('wrote no report (exit 1): Unknown operation', record['problems'][0])
        record, files = cook('skip', skip='the export failed')
        self.assertEqual((record['problems'], files), (['not cooked: the export failed'], {}))
        self.assertFalse((self.dir / 'skip/work/uzengine-cook.json').exists())
        (self.dir / 'tb.exe').write_bytes(b'another build')
        record, _ = cook('changed')
        self.assertIn('the pinned toolbox changed or vanished', record['problems'][0])
        self.assertFalse((self.dir / 'changed/export/uzengine').exists())
        (self.dir / 'SKM_X.glb').write_bytes(b'')
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED)
        self.assertEqual(r['files_missing_names'], ['glb'])

    def test_delivery_copies_at_the_class_resolution(self):
        maps = {}
        for key in ('BaseColor', 'Normal', 'ORM'):
            maps[key] = self.dir / f'{key}.png'
            Image.fromarray(np.full((256, 128, 3), 100, np.uint8)).save(maps[key])
        (self.dir / 'high.fbx').write_bytes(b'fbx')
        (self.dir / 'p.spp').write_bytes(b'spp')
        manifest = stage.delivery_set(self.dir / 'deliver', 'X', 'Body', self.dir, self.dir / 'high.fbx', maps,
                                      self.dir / 'p.spp', 128)
        self.assertEqual(manifest['missing'], [])
        base = manifest['files']['texture_BaseColor']
        self.assertEqual((base['px'], base['master']['px']), ([64, 128], [128, 256]))
        with Image.open(self.dir / 'deliver/master/T_X_Body_ORM.png') as image:
            self.assertEqual(image.size, (128, 256))
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, manifest)
        self.assertEqual(r['delivery']['textures']['texture_Normal'], {'delivery_px': [64, 128], 'master_px': [128, 256]})

    def test_downsample_is_channel_aware(self):
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            checker = np.zeros((2, 2, 3), np.uint8)
            checker[0, 0] = checker[1, 1] = 255                      # black/white checker
            Image.fromarray(checker).save(d / 'bc.png')
            master, delivered = stage.downsample_texture(d / 'bc.png', d / 'bc-1.png', 1, 'BaseColor')
            self.assertEqual((master, delivered), ([2, 2], [1, 1]))
            value = int(np.asarray(Image.open(d / 'bc-1.png'))[0, 0, 0])
            self.assertAlmostEqual(value, 188, delta=1)             # the sRGB mean in linear light, not 128
            Image.fromarray(checker).save(d / 'orm.png')
            stage.downsample_texture(d / 'orm.png', d / 'orm-1.png', 1, 'ORM')
            self.assertAlmostEqual(int(np.asarray(Image.open(d / 'orm-1.png'))[0, 0, 0]), 128, delta=1)   # linear mean
            normals = np.zeros((2, 2, 3), np.uint8)
            normals[:, 0] = (255, 128, 128)                          # +X
            normals[:, 1] = (128, 128, 255)                          # +Z
            Image.fromarray(normals).save(d / 'n.png')
            stage.downsample_texture(d / 'n.png', d / 'n-1.png', 1, 'Normal')
            pixel = np.asarray(Image.open(d / 'n-1.png'))[0, 0].astype(np.float64)
            vector = pixel / 255.0 * 2.0 - 1.0
            self.assertAlmostEqual(float(np.linalg.norm(vector)), 1.0, delta=0.02)   # renormalized, not (0.5, 0, 0.5)
            self.assertAlmostEqual(float(vector[0]), 0.7071, delta=0.02)
            self.assertAlmostEqual(float(vector[2]), 0.7071, delta=0.02)
            big = np.full((8, 8, 3), 200, np.uint8)
            Image.fromarray(big).save(d / 'big.png')
            self.assertEqual(stage.downsample_texture(d / 'big.png', d / 'big-16.png', 16, 'BaseColor'), ([8, 8], [8, 8]))
            self.assertEqual(stage.downsample_texture(d / 'big.png', d / 'big-3.png', 3, 'BaseColor'), ([8, 8], [3, 3]))
            self.assertEqual(int(np.asarray(Image.open(d / 'big-3.png'))[1, 1, 0]), 200)

    def test_emissive_filtered_like_the_base_color(self):
        checker = np.zeros((2, 2, 3), np.uint8)
        checker[0, 0] = checker[1, 1] = 255
        Image.fromarray(checker).save(self.dir / 'e.png')
        stage.downsample_texture(self.dir / 'e.png', self.dir / 'e-1.png', 1, 'Emissive')
        self.assertAlmostEqual(int(np.asarray(Image.open(self.dir / 'e-1.png'))[0, 0, 0]), 188, delta=1)

    def test_glb_emissive_compared_only_when_delivered(self):
        maps = delivered_maps(self.dir)
        pngs = embedded(maps)
        glow = np.zeros((8, 8, 3))
        glow[2:5, 2:5] = (90, 220, 40)
        emissive = self.dir / 'T_X_Body_Emissive.png'
        emissive.write_bytes(png(glow))
        make_glb(self.dir / 'plain.glb', pngs)
        self.assertNotIn('emissive', stage.glb_texture_check(self.dir / 'plain.glb', maps)['materials'][0]['slots'])
        with_map = dict(maps, Emissive=emissive)
        self.assertEqual(stage.glb_texture_check(self.dir / 'plain.glb', with_map)['problems'],
                         ['Body: no emissive texture in the GLB'])
        make_glb(self.dir / 'glow.glb', dict(pngs, emissive=png16(emissive.read_bytes())))
        ok = stage.glb_texture_check(self.dir / 'glow.glb', with_map)
        self.assertEqual((ok['pass'], ok['problems']), (True, []))
        self.assertEqual(ok['materials'][0]['slots']['emissive']['max_abs_diff'], {'R': 0, 'G': 0, 'B': 0})
        make_glb(self.dir / 'dim.glb', dict(pngs, emissive=png16(emissive.read_bytes())), factor=0.5)
        self.assertEqual(stage.glb_texture_check(self.dir / 'dim.glb', with_map)['problems'],
                         ['Body emissive: the factor is [0.5, 0.5, 0.5], not 1'])
        make_glb(self.dir / 'black.glb', dict(pngs, emissive=png16(png(np.zeros((8, 8, 3))))))
        self.assertIn('Body emissive: channels', stage.glb_texture_check(self.dir / 'black.glb', with_map)['problems'][0])

    def test_parts_flag_tolerates_the_runner_expansion(self):
        p = argparse.ArgumentParser()
        p.add_argument('--parts', nargs='?', const='', default='')
        p.add_argument('--height-tolerance', type=float)
        self.assertEqual(p.parse_args(['--parts', '--height-tolerance', '0.05']).parts, '')
        self.assertEqual(p.parse_args(['--parts', '', '--height-tolerance', '0.05']).parts, '')
        self.assertEqual(p.parse_args(['--parts', 'x.json']).parts, 'x.json')
        for argv in (['--parts', '--height-tolerance', '0.05'], ['--parts', '']):
            code = stage.main(['--out', 'nope', '--rig', 'r.blend', '--basecolor', 'a', '--normal', 'b', '--orm', 'c',
                               '--high', 'h.blend', '--spp', 's', '--name', 'X', '--set', 'Body', '--contract', 'k.json',
                               *argv])
            self.assertEqual(code, 2)                                   # parsed, then refused for the missing inputs

    def test_lod_checks_and_receipt_gate(self):
        good = {'diagnostics_pass': True, 'summary': {'result_triangles': 75}, 'surface_distance': {'max_m': 0.004}}
        validate = {'diagnostics_pass': True, 'components': [{}]}
        # LOD0: QUAD_A then QUAD_B, its own under-floor triangles 0 (in A) and 2 (in B), accepted at the UV stage
        make_mesh_glb(self.dir / 'lod0.glb', QUAD_A + QUAD_B)
        mesh0 = stage.glb_triangles(self.dir / 'lod0.glb')
        lod0 = uv_report(4, {0: ['under_floor'], 2: ['under_floor']})
        # the LOD numbers the same triangles B first: LOD 0, 1 = LOD0 2, 3 and LOD 2, 3 = LOD0 0, 1
        make_mesh_glb(self.dir / 'lod.glb', QUAD_B + QUAD_A)
        mesh = stage.glb_triangles(self.dir / 'lod.glb')
        self.assertTrue(np.allclose(mesh[1][0], [(0.6, 0.6), (0.7, 0.6), (0.6, 0.7)]))     # v' = 1 - v, as the toolbox

        def gate(report, base=lod0, lod_mesh=mesh, base_mesh=mesh0):
            return stage.lod_checks(good, report, validate, 0.012, base, lod_mesh, base_mesh)

        same = gate(uv_report(4, {2: ['under_floor'], 0: ['under_floor']}))
        self.assertEqual((same['pass'], same['failures']), (True, []))                   # the same defects pass
        self.assertTrue(gate(uv_report(4, {0: ['under_floor']}))['pass'])               # one LOD0 defect removed
        # a new flagged triangle elsewhere fails although the total drops (2 -> 1): LOD 3 is LOD0 1, never flagged
        moved = gate(uv_report(4, {3: ['under_floor']}))
        self.assertEqual(moved['pass'], False)
        self.assertIn('under_floor: 1 LOD triangles outside the LOD0 under_floor area (LOD triangles [3])',
                      moved['failures'][0])
        # a triangle between the two flagged areas, made of flagged corners only, is not inside either: it fails
        make_mesh_glb(self.dir / 'bridge.glb', QUAD_A + QUAD_B + [([QUAD_A[0][0][0], QUAD_A[0][0][1], QUAD_B[0][0][0]],
                                                                   [QUAD_A[0][1][0], QUAD_A[0][1][1], QUAD_B[0][1][0]])])
        bridge = gate(uv_report(5, {0: ['under_floor'], 4: ['under_floor']}),
                      lod_mesh=stage.glb_triangles(self.dir / 'bridge.glb'))
        self.assertIn('outside the LOD0 under_floor area (LOD triangles [4])', bridge['failures'][0])
        # per category: an LOD0 under-floor triangle that becomes flipped in the LOD is a new flipped defect
        flipped = gate(uv_report(4, {0: ['under_floor', 'flipped']}, flipped_triangles=1))
        self.assertIn('flipped: 1 triangles, the LOD0 0', flipped['failures'][0])
        self.assertIn('flipped: 1 LOD triangles outside the LOD0 flipped area', flipped['failures'][0])
        # incomplete padding, close pairs, tile crossings and a flagged list shorter than its summary fail
        for summary, words in (({'padding_complete': False}, 'padding search incomplete (False)'),
                               ({'close_pairs': 1}, 'close_pairs 1'),
                               ({'islands_crossing_tiles': 1}, 'islands_crossing_tiles 1'),
                               ({'flagged_triangles': 3}, 'the LOD report lists 2 flagged triangles for a summary of 3')):
            with self.subTest(words=words):
                bad = gate(uv_report(4, {2: ['under_floor'], 0: ['under_floor']}, **summary))
                self.assertEqual(bad['pass'], False)
                self.assertIn(words, bad['failures'][0])
        # a missing report or an unreadable GLB fails
        for missing in (gate(None), gate(uv_report(4), base=None)):
            self.assertEqual(missing['failures'], ['uv.islands did not report on the LOD or the LOD0'])
        unreadable = gate(uv_report(4), lod_mesh=None)
        self.assertIn('the LOD GLB has None triangles for a report of 4', unreadable['failures'][0])
        far = stage.lod_checks(dict(good, surface_distance={'max_m': 0.05}), uv_report(4), validate, 0.012, lod0,
                               mesh, mesh0)
        self.assertEqual(far['pass'], False)
        self.assertIn('over the allowance', far['failures'][0])
        lods = [{'level': 1, 'pass': True, 'failures': []}, {'level': 2, 'pass': False, 'failures': ['x']}]
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED, lods, 3)
        self.assertEqual((r['status'], r['lods']['count'], r['lods']['failed']), ('fail', 2, 1))
        self.assertIn('LODs: 1 of 3 passed', ' '.join(r['failures']))
        r = stage.receipt(self.split, prepare(), 1.2, 0.05, self.dir, False, DELIVERED, [dict(lods[0])] * 3, 3)
        self.assertEqual((r['status'], r['lods']['passed']), ('pass', 3))

    def test_delivered_source_binds_the_import_to_the_delivered_fbx(self):
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            (d / 'SKM_X.fbx').write_bytes(b'fbx bytes')
            digest = stage.sha256(d / 'SKM_X.fbx')
            (d / 'skm_rest.json').write_text(json.dumps({'bones': {'root': {'parent': None, 'head': [0, 0, 0]}},
                                                         'bbox_m': {'min': [0, 0, 0], 'max': [1, 1, 1]}, 'fbx_sha256': digest}))
            data, lineage = engine_check.delivered_source(d / 'SKM_X.fbx', d / 'skm_rest.json', d / 'out', 'X')
            self.assertEqual((lineage['byte_identical'], lineage['re_export'], lineage['delivered_fbx_sha256']), (True, False, digest))
            self.assertEqual(stage.sha256(d / 'out/export/SKM_X.fbx'), digest)
            self.assertEqual(data['bbox_m']['max'], [1, 1, 1])
            self.assertTrue((d / 'out/export/source-receipt.json').is_file())
            (d / 'SKM_X.fbx').write_bytes(b'other bytes')
            with self.assertRaisesRegex(ValueError, 'not the one its rest data names'):
                engine_check.delivered_source(d / 'SKM_X.fbx', d / 'skm_rest.json', d / 'out2', 'X')

    def test_parts_only_on_request(self):
        split = dict(self.split, split=True, every_face_in_exactly_one_part=True,
                     parts={'Upper': {'faces': 6, 'files': {}}, 'Lower': {'faces': 4, 'files': {}}})
        self.assertEqual(stage.receipt(split, prepare(), 1.2, 0.05, self.dir, True, DELIVERED)['status'], 'pass')
        split['parts']['Lower']['faces'] = 0
        self.assertEqual(stage.receipt(split, prepare(), 1.2, 0.05, self.dir, True, DELIVERED)['status'], 'fail')


class StageWithoutBlender(unittest.TestCase):
    """The whole stage (main, no LODs) with Blender's three runs stood in by the files they write for one 1.2 m skinned
    mesh with one material, and the cook by fake_cook: what reaches export/engine-receipt.json and Final/. Each test's
    attempt lives in the repository scratch (the stage writes its high-export script into work/), removed after it."""
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='unit-', dir=SCRATCH)
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.maps = delivered_maps(self.dir)                   # 8 px masters: the 2048 px class delivers them as they are
        for name, data in (('rig.blend', b'rig'), ('high.blend', b'high'), ('paint.spp', b'spp'),
                           ('tb.exe', b'toolbox build'), ('up.exe', b'uzpainter build')):
            (self.dir / name).write_bytes(data)
        (self.dir / 'contract.json').write_text(json.dumps({'height_m': 1.2}))
        (self.dir / 'engine').mkdir()

    @staticmethod
    def blender(material, embed, during_export=None):
        """subprocess.run for the prepare, export and high-FBX runs; embed edits the PNG bytes the GLB embeds;
        during_export runs inside the export run (a rig changed while the stage exports)."""
        prepared = {}

        def run(argv, **_):
            if '--blender-prepare' in argv:
                c = json.loads(Path(argv[argv.index('--blender-prepare') + 1]).read_text(encoding='utf-8'))
                prepared.update(c)
                for key in ('textured', 'static_glb'):
                    Path(c[key]).write_bytes(b'blender output')
                renders = [Path(c['review']) / f'engine-{view}.png' for view in stage.VIEWS]
                for path in renders:
                    path.write_bytes(png(np.zeros((4, 4, 3))))
                Path(c['prepare']).write_text(json.dumps({
                    'mesh': 'X_Low', 'armature': 'Armature', 'faces': 10, 'tris': 20, 'verts': 12,
                    'materials': [{'material': material, 'base_color_image': c['basecolor']}],
                    'bones': {'root': {'parent': None, 'head': [0, 0, 0]}}, 'height_m': 1.2,
                    'bounds_m': {'min': [0, 0, 0], 'max': [0.3, 0.2, 1.2]}, 'renders': [str(p) for p in renders]}),
                    encoding='utf-8')
            elif str(stage.EXPORT) in argv:
                out, name = Path(argv[argv.index('--out') + 1]), argv[argv.index('--name') + 1]
                out.mkdir(parents=True, exist_ok=True)
                if during_export:
                    during_export()
                (out / f'SKM_{name}.fbx').write_bytes(b'skinned fbx')
                pngs = {s: Path(prepared[k]).read_bytes() for s, k in (('base_color', 'basecolor'), ('normal', 'normal'),
                                                                        ('orm', 'orm'), ('emissive', 'emissive'))
                        if k in prepared}
                cut = {'alphaMode': 'MASK', 'alphaCutoff': prepared['alpha_cutoff'], 'doubleSided': True} \
                    if 'alpha_cutoff' in prepared else {}
                make_glb(out / f'SKM_{name}.glb', embed(pngs), material=material, **cut)
                (out / 'split-report.json').write_text(json.dumps({
                    'status': 'pass', 'split': False, 'name': name, 'faces_source': 10, 'parts': {},
                    'combined': {'object': f'SKM_{name}', 'faces': 10, 'tris': 20, 'vertex_groups': 1,
                                 'material_sections': [{'material': material}],
                                 'files': {'fbx': {'path': f'SKM_{name}.fbx'}, 'glb': {'path': f'SKM_{name}.glb'}}}}),
                    encoding='utf-8')
            elif argv[-1].endswith('_High.fbx'):
                Path(argv[-1]).write_bytes(b'high fbx')
            else:
                raise AssertionError(f'unexpected subprocess {argv}')
            return subprocess.CompletedProcess(argv, 0, 'fake blender', '')
        return run

    def run_stage(self, folder, cook, material='Body', embed=lambda pngs: pngs, during_export=None, more=()):
        """main() on the inputs of setUp: (exit code, export/engine-receipt.json, the attempt folder)."""
        out = self.dir / folder
        pins = {'--cook-toolbox': self.dir / 'tb.exe', '--uzpainter': self.dir / 'up.exe'}
        argv = ['--out', str(out), '--rig', str(self.dir / 'rig.blend'), '--high', str(self.dir / 'high.blend'),
                '--basecolor', str(self.maps['BaseColor']), '--normal', str(self.maps['Normal']),
                '--orm', str(self.maps['ORM']), '--spp', str(self.dir / 'paint.spp'), '--name', 'X', '--set', 'Body',
                '--contract', str(self.dir / 'contract.json'), '--lod-ratios', '', '--lod-error-fractions', '',
                '--uzengine-runtime', str(self.dir / 'engine'), *more]
        for flag, path in pins.items():
            argv += [flag, str(path), f'{flag}-sha256', stage.sha256(path)]
        with mock.patch.object(stage.subprocess, 'run', self.blender(material, embed, during_export)), \
                mock.patch.object(stage, 'run_cook', cook), redirect_stdout(io.StringIO()):
            code = stage.main(argv)
        return code, json.loads((out / 'export/engine-receipt.json').read_text(encoding='utf-8')), out

    @staticmethod
    def publish(attempt):
        """final_delivery_stage --final on the attempt: (exit code, printed text, Final/ written)."""
        from Pipeline.engine import final_delivery_stage as final
        creature = attempt / 'creature'
        creature.mkdir()
        with redirect_stdout(io.StringIO()) as printed:
            code = final.main(['--deliver', str(attempt / 'deliver'), '--creature', str(creature), '--attempt', 'a1',
                               '--final'])
        return code, printed.getvalue(), (creature / 'Final').exists()

    def test_emissive_reaches_every_delivery(self):
        glow = np.zeros((8, 8, 3))
        glow[2:5, 2:5] = (90, 220, 40)
        (self.dir / 'glow.png').write_bytes(png(glow))
        more = ['--emissive', str(self.dir / 'glow.png')]
        code, receipt, attempt = self.run_stage('glow', fake_cook(), more=more)
        self.assertEqual((code, receipt['status'], receipt['failures']), (0, 'pass', []))
        manifest = json.loads((attempt / 'deliver/deliver-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['files']['texture_Emissive']['path'], 'T_X_Body_Emissive.png')
        self.assertTrue((attempt / 'deliver/master/T_X_Body_Emissive.png').is_file())
        textures = json.loads((attempt / 'deliver/unreal-textures.json').read_text(encoding='utf-8'))
        self.assertEqual(textures, {'Body': {c: f'T_X_Body_{c}.png' for c in ('BaseColor', 'Normal', 'ORM', 'Emissive')}})
        read = engine_check.textures_for(argparse.Namespace(texture_manifest=str(attempt / 'deliver/unreal-textures.json'),
                                                            maps=None, sets=['Body'], masked_sets=[]))
        self.assertEqual(read['Body']['Emissive']['sha256'], manifest['files']['texture_Emissive']['sha256'])
        self.assertEqual(self.publish(attempt)[0::2], (0, True))
        self.assertTrue((attempt / 'creature/Final/T_X_Body_Emissive.png').is_file())
        # a cook that does not report the embedded emissive ships UzPainter's black one: the export fails on it
        code, receipt, attempt = self.run_stage(
            'black', fake_cook(lambda r: r['textures']['materials'][0]['embedded_images'].pop('emissive')), more=more)
        self.assertEqual((code, receipt['uzengine']['problems']),
                         (1, ["the cooked inputs are not the images the GLB embeds: ['Body/emissive']"]))
        self.assertEqual(self.publish(attempt)[0::2], (1, False))

    def test_opacity_is_delivered_for_the_masked_material(self):
        mask = np.full((8, 8, 3), 255)
        mask[:3] = 0
        (self.dir / 'mask.png').write_bytes(png(mask))
        code, receipt, attempt = self.run_stage('mask', fake_cook(), more=['--opacity', str(self.dir / 'mask.png')])
        self.assertEqual((code, receipt['status'], receipt['failures']), (0, 'pass', []))
        read = engine_check.textures_for(argparse.Namespace(texture_manifest=str(attempt / 'deliver/unreal-textures.json'),
                                                            maps=None, sets=['Body'], masked_sets=['Body']))
        manifest = json.loads((attempt / 'deliver/deliver-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(read['Body']['Opacity']['sha256'], manifest['files']['texture_Opacity']['sha256'])
        self.assertEqual(manifest['files']['texture_Opacity']['filter'], 'linear mean')
        with Image.open(attempt / 'deliver/T_X_Body_BaseColor.png') as image:          # the delivered colour is untouched
            self.assertEqual(image.mode, 'RGB')
        self.assertEqual(stage.sha256(attempt / 'deliver/T_X_Body_BaseColor.png'), stage.sha256(self.maps['BaseColor']))
        self.assertEqual({k: receipt['glb_textures']['materials'][0][k] for k in ('alpha_mode', 'alpha_cutoff', 'double_sided')},
                         {'alpha_mode': 'MASK', 'alpha_cutoff': 0.333, 'double_sided': True})
        self.assertTrue(receipt['uzengine']['mask_in_cooked_files'])
        self.assertEqual((manifest['uzengine']['mask']['mask_kept'], manifest['uzengine']['mask']['texels_changed_side']),
                         (0.625, 0))
        self.assertEqual(self.publish(attempt)[0::2], (0, True))
        self.assertTrue((attempt / 'creature/Final/T_X_Body_Opacity.png').is_file())

    def test_cooked_files_without_the_cut_fail_the_masked_set(self):
        mask = np.full((8, 8, 3), 255)
        mask[:3] = 0
        (self.dir / 'mask.png').write_bytes(png(mask))
        opaque = rgba8_uztexture(np.full((8, 8, 4), 255))
        for folder, edit, words in (
                ('noalpha', lambda data, uzmat: data.update(albedo=opaque), 'does not carry the cut: 24 texels'),
                ('nottexture', lambda data, uzmat: data.update(albedo=b'UZTX albedo'), 'cannot be read'),
                ('opaque', lambda data, uzmat: uzmat.update(blendMode='Opaque'), 'not Masked and two-sided'),
                ('onesided', lambda data, uzmat: uzmat.update(twoSided=False), 'not Masked and two-sided'),
                ('clip', lambda data, uzmat: uzmat['expressions'][0]['floatParams'].update(alphaClipThreshold=0.5),
                 'clips at 0.5, the Unreal material at 0.333'),
                ('unwired', lambda data, uzmat: uzmat['expressions'][0]['inputs'].pop(),
                 'does not take its opacity from the albedo alpha')):
            code, receipt, attempt = self.run_stage(folder, fake_cook(cut_knobs=[edit]),
                                                    more=['--opacity', str(self.dir / 'mask.png')])
            self.assertEqual((code, receipt['uzengine']['mask_in_cooked_files'], len(receipt['uzengine']['problems'])),
                             (1, False, 1), folder)
            self.assertIn(words, receipt['uzengine']['problems'][0])
            printed = self.publish(attempt)
            self.assertEqual(printed[0::2], (1, False), folder)
            self.assertIn('UzEngine mask: ', printed[1])

    def test_eight_bit_embedded_images_never_reach_the_cook(self):
        (self.dir / 'glow.png').write_bytes(png(np.full((8, 8, 3), (90, 220, 40))))
        never = mock.Mock(side_effect=AssertionError('the cook ran'))
        for slot, source in (('base_color', self.maps['BaseColor']), ('emissive', self.dir / 'glow.png')):
            code, receipt, _ = self.run_stage(f'eight-{slot}', never, more=['--emissive', str(self.dir / 'glow.png')],
                                              embed=lambda pngs: dict(pngs, **{slot: source.read_bytes()}))
            self.assertEqual((code, receipt['glb_textures']['pass'], never.called), (1, False, False))
            self.assertIn(f'Body {slot}: the embedded image is 8-bit', receipt['glb_textures']['problems'][0])
            self.assertEqual(receipt['uzengine']['problems'], ['not cooked: the GLB does not carry the delivered maps'])

    def test_opacity_of_another_size_writes_a_failed_receipt(self):
        (self.dir / 'mask.png').write_bytes(png(np.full((4, 4, 3), 255)))
        never = mock.Mock(side_effect=AssertionError('the cook ran'))
        code, receipt, _ = self.run_stage('size', never, more=['--opacity', str(self.dir / 'mask.png')])
        self.assertEqual((code, receipt['status'], never.called), (1, 'fail', False))
        self.assertIn('the delivered Opacity is (4, 4) px, the BaseColor (8, 8) px', receipt['failures'][0])

    def test_animations_delivered_with_the_set(self):
        from Pipeline.engine.tests.test_clip_contract import anim_folder
        anim = anim_folder(self.dir / 'anim', stage.sha256(self.dir / 'rig.blend'))
        code, receipt, attempt = self.run_stage('clips', fake_cook(), more=['--animations', str(anim)])
        self.assertEqual((code, receipt['failures'], receipt['animations']),
                         (0, [], {'status': 'pass', 'count': 2, 'changed': []}))
        manifest = json.loads((attempt / 'deliver/deliver-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['animations']['clips']['walk'],
                         {'key': 'animation_walk', 'frames': 30, 'loop': True, 'markers': 2})
        for key, rel in (('animation_walk', 'animations/A_X_walk.fbx'), ('animation_bite', 'animations/A_X_bite.fbx'),
                         ('animation_clips', 'animations/clips.json')):
            self.assertEqual(manifest['files'][key]['path'], rel)
            self.assertTrue((attempt / 'deliver' / rel).is_file())
        self.assertEqual(self.publish(attempt)[0::2], (0, True))
        self.assertTrue((attempt / 'creature/Final/animations/A_X_walk.fbx').is_file())
        # clips of another rig are refused before any work: no receipt to read
        other = anim_folder(self.dir / 'other', '0' * 64)
        with self.assertRaises(FileNotFoundError):
            self.run_stage('otherrig', fake_cook(), more=['--animations', str(other)])
        self.assertFalse((self.dir / 'otherrig/work').exists())

    def test_no_uzengine_on_this_machine_is_said_and_passes(self):
        def no_cook(*a, **k):
            raise AssertionError('cooked without an engine')
        with mock.patch.dict(os.environ):
            os.environ.pop('UZ_ENGINE', None)
            code, receipt, attempt = self.run_stage('no-engine', no_cook, more=['--uzengine-runtime', ''])
        self.assertEqual((code, receipt['status'], receipt['uzengine']['status']), (0, 'pass', 'not made'))
        self.assertIn('UZ_ENGINE', receipt['uzengine']['reason'])
        self.assertFalse((attempt / 'deliver/uzengine').exists())
        manifest = json.loads((attempt / 'deliver/deliver-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual((manifest['uzengine']['made'], manifest['missing']), (False, []))
        code, text, written = self.publish(attempt)
        self.assertEqual((code, written), (0, True), text)

    def test_uz_engine_names_the_runtime(self):
        with mock.patch.dict(os.environ, {'UZ_ENGINE': str(self.dir)}):
            (self.dir / 'runtime').mkdir()
            code, receipt, _ = self.run_stage('by-variable', fake_cook(), more=['--uzengine-runtime', ''])
        self.assertEqual((code, receipt['uzengine']['status']), (0, 'pass'))

    def test_empty_optional_arguments_change_nothing(self):
        code, plain_receipt, plain = self.run_stage('plain', fake_cook())
        empty, receipt, attempt = self.run_stage('empty', fake_cook(), more=['--emissive', '--animations'])
        self.assertEqual((code, empty), (0, 0))
        self.assertEqual(set(plain_receipt), set(receipt))
        self.assertNotIn('animations', receipt)
        self.assertEqual(*[sorted(p.relative_to(a).as_posix() for p in a.rglob('*') if p.is_file()) for a in (plain, attempt)])
        self.assertEqual(*[(a / 'deliver/unreal-textures.json').read_bytes() for a in (plain, attempt)])
        one, two = (json.loads((a / 'deliver/deliver-manifest.json').read_text(encoding='utf-8')) for a in (plain, attempt))
        self.assertEqual((set(one), set(one['files']), one['notes']), (set(two), set(two['files']), two['notes']))
        self.assertNotIn('texture_Emissive', one['files'])

    def test_nonzero_cook_exit_fails_the_export_and_keeps_final_out(self):
        # control: the same attempt with a cook that exits 0 passes and is published
        code, receipt, attempt = self.run_stage('exit0', fake_cook())
        self.assertEqual((code, receipt['status'], receipt['failures']), (0, 'pass', []))
        self.assertEqual(self.publish(attempt)[0::2], (0, True))
        # seq 2075 P1: an otherwise valid report with exit 7 fails the export on that alone; Final/ refuses the attempt
        code, receipt, attempt = self.run_stage('exit7', fake_cook(exit_code=7))
        self.assertEqual((code, receipt['status'], receipt['uzengine']['status']), (1, 'fail', 'fail'))
        self.assertEqual(receipt['uzengine']['problems'], ['delivery.cook_uzengine exited 7: a nonzero exit fails the '
                                                           'cook whatever its report says: fake cook'])
        self.assertEqual([f.split(':')[0] for f in receipt['failures']], ['UzEngine set'])
        self.assertTrue(all(receipt['uzengine'][k] for k in ('diagnostics_pass', 'textures_ok', 'engine_handshake',
                                                             'input_glb_matches', 'cook_inputs_match_glb')))
        code, printed, written = self.publish(attempt)
        self.assertEqual((code, written), (1, False))
        self.assertIn('the engine receipt did not pass', printed)
        self.assertIn('the UzEngine cook did not pass', printed)

    def test_delivered_rest_binds_the_rig_to_the_fbx(self):
        # seq 2118: the rig hashed before the preparation and after the export, both equal, with the delivered FBX's
        # hash, in the rest data the engine ROM gate (rom_contract.validate_source_link) reads
        rig = self.dir / 'rig.blend'
        digest = stage.sha256(rig)
        code, receipt, attempt = self.run_stage('lineage', fake_cook())
        self.assertEqual((code, receipt['status'], receipt['failures']), (0, 'pass', []))
        rest = json.loads((attempt / 'deliver/skm_rest.json').read_text(encoding='utf-8'))
        fbx = stage.sha256(attempt / 'deliver/SKM_X.fbx')
        self.assertEqual((rest['source_rig_sha256'], rest['source_rig_sha256_after'], rest['source_rig_unchanged'],
                          rest['fbx_sha256']), (digest, digest, True, fbx))
        self.assertEqual(receipt['source_rig'], {'path': str(rig.resolve()), 'sha256_before': digest,
                                                 'sha256_after_export': digest, 'unchanged': True,
                                                 'sha256_at_receipt': digest})
        self.assertEqual(receipt['delivered_fbx']['sha256'], fbx)
        rom_contract.validate_source_link(digest, fbx, rest)            # the engine accepts this lineage for --rom-rig
        self.assertEqual(self.publish(attempt)[0::2], (0, True))

    def test_rig_changed_during_the_export_fails_it(self):
        rig = self.dir / 'rig.blend'
        before = stage.sha256(rig)
        code, receipt, attempt = self.run_stage('rigchanged', fake_cook(),
                                                during_export=lambda: rig.write_bytes(b'rig edited during the export'))
        after = stage.sha256(rig)
        self.assertNotEqual(before, after)
        self.assertEqual((code, receipt['status']), (1, 'fail'))
        self.assertEqual([f.split(' (SHA-256')[0] for f in receipt['failures']],
                         [f'the source rig {rig.resolve()} changed during the preparation/export'])
        self.assertEqual((receipt['source_rig']['sha256_before'], receipt['source_rig']['sha256_after_export'],
                          receipt['source_rig']['unchanged']), (before, after, False))
        rest = json.loads((attempt / 'deliver/skm_rest.json').read_text(encoding='utf-8'))
        self.assertEqual((rest['source_rig_sha256'], rest['source_rig_sha256_after'], rest['source_rig_unchanged']),
                         (before, after, False))
        for rom_rig in (before, after):                                 # neither rig hash passes the engine ROM gate
            with self.assertRaisesRegex(ValueError, 'unchanged source rig hash linkage'):
                rom_contract.validate_source_link(rom_rig, rest['fbx_sha256'], rest)
        code, printed, written = self.publish(attempt)
        self.assertEqual((code, written), (1, False))
        self.assertIn('the engine receipt did not pass', printed)

    def test_undecodable_embedded_image_still_writes_the_receipt(self):
        never = mock.Mock(side_effect=AssertionError('the cook ran'))
        code, receipt, _ = self.run_stage('broken', never, embed=lambda pngs: dict(pngs, orm=broken_png(pngs['orm'])))
        self.assertEqual((code, receipt['status'], receipt['glb_textures']['pass'], never.called),
                         (1, 'fail', False, False))
        self.assertEqual([p.split(':')[0] for p in receipt['glb_textures']['problems']],
                         ['Body orm', 'Body occlusion'])
        self.assertIn('the embedded image 2 does not decode: SyntaxError', receipt['glb_textures']['problems'][0])
        self.assertEqual(receipt['uzengine']['problems'], ['not cooked: the GLB does not carry the delivered maps'])

    def test_glb_material_not_the_texture_set_refused_before_the_cook(self):
        never = mock.Mock(side_effect=AssertionError('the cook ran'))
        code, receipt, attempt = self.run_stage('otherset', never, material='Material')
        self.assertEqual((code, receipt['status'], receipt['glb_textures']['pass'], never.called),
                         (1, 'fail', True, False))
        self.assertEqual(receipt['uzengine']['problems'],
                         ["the GLB material is ['Material'], not the texture set 'Body': the cook names the .uzmat and "
                          'the .uztexture after it, refused'])
        self.assertEqual([f.split(':')[0] for f in receipt['failures']], ['UzEngine set'])
        self.assertFalse((attempt / 'export/uzengine').exists())


@unittest.skipUnless(BLENDER.is_file() and COLUMN.is_file(),
                     'Blender or the frozen fixture fixtures/lod-root-20261103 is missing')
class HeadlessRun(unittest.TestCase):
    """The whole stage, Blender included, on the skinned column, the attempt in
    fixtures/engine-stage-runs/headless-<UTC>-*/. The run is removed when every test passed; otherwise it stays there."""
    @classmethod
    def setUpClass(cls):
        # the toolbox only makes the LODs here: without it the stage runs with no LOD level, so the
        # delivered maps embedded, the AO occlusion, the one-sided material and the cook inside the export still run
        cls.lods, cls.failed, cls.code = LOD_TOOLBOX.is_file(), False, None
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.dir = Path(tempfile.mkdtemp(prefix=time.strftime('headless-%Y%m%dT%H%M%SZ-', time.gmtime()), dir=SCRATCH))
        inputs = cls.dir / 'inputs'
        inputs.mkdir()
        made = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(COLUMN), '--',
                               str(inputs)], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=300)
        if made.returncode:
            raise RuntimeError(made.stdout[-2000:] + made.stderr[-2000:])
        cls.rig, cls.high = inputs / 'rig.blend', inputs / 'high.blend'
        cls.rig_sha256 = stage.sha256(cls.rig)
        rng = np.random.default_rng(1)
        # 128 px masters delivered at 64 px; the ORM's R (AO) varies, so a dropped or whitened AO channel shows
        Image.fromarray(rng.integers(60, 200, (128, 128, 3)).astype(np.uint8)).save(inputs / 'X_Body_BaseColor.png')
        Image.fromarray(np.full((128, 128, 3), (128, 128, 255), np.uint8)).save(inputs / 'X_Body_Normal.png')
        Image.fromarray(np.dstack([rng.integers(40, 200, (128, 128)), np.full((128, 128), 160),
                                   np.zeros((128, 128))]).astype(np.uint8)).save(inputs / 'X_Body_ORM.png')
        (inputs / 'contract.json').write_text(json.dumps({'height_m': 1.2}))
        (inputs / 'paint.spp').write_bytes(b'painter project')
        for name, data in (('toolbox.exe', b'toolbox build'), ('UzPainter.exe', b'uzpainter build')):
            (inputs / name).write_bytes(data)
        (inputs / 'uzengine-runtime').mkdir()
        lod_args = (['--lod-toolbox', str(LOD_TOOLBOX)] if cls.lods else
                    ['--lod-ratios', '', '--lod-error-fractions', ''])
        with mock.patch.object(stage, 'run_cook', fake_cook()):
            cls.code = stage.main([
                '--out', str(cls.dir / 'stage'), '--rig', str(cls.rig),
                '--basecolor', str(inputs / 'X_Body_BaseColor.png'),
                '--normal', str(inputs / 'X_Body_Normal.png'), '--orm', str(inputs / 'X_Body_ORM.png'),
                '--high', str(cls.high), '--spp', str(inputs / 'paint.spp'),
                '--name', 'Fixture Name', '--set', 'Body', '--contract', str(inputs / 'contract.json'),
                '--parts', '', '--resolution', '256', '--delivery-px', '64',
                '--cook-toolbox', str(inputs / 'toolbox.exe'),
                '--cook-toolbox-sha256', stage.sha256(inputs / 'toolbox.exe'),
                '--uzpainter', str(inputs / 'UzPainter.exe'), '--uzpainter-sha256', stage.sha256(inputs / 'UzPainter.exe'),
                '--uzengine-runtime', str(inputs / 'uzengine-runtime')] + lod_args)
        cls.receipt = json.loads((cls.dir / 'stage/export/engine-receipt.json').read_text(encoding='utf8'))

    def tearDown(self):
        result = getattr(getattr(self, '_outcome', None), 'result', None)
        if result is not None and any(test is self or getattr(test, 'test_case', None) is self
                                      for test, _ in result.failures + result.errors):
            type(self).failed = True

    @classmethod
    def tearDownClass(cls):
        if not cls.failed:
            shutil.rmtree(cls.dir, ignore_errors=True)
        else:
            print(f'\nHeadlessRun: the run is kept (stage exit {cls.code}): {cls.dir}', file=sys.stderr)

    def test_rig_lineage_in_the_delivered_rest(self):
        # the rig is only read, and the delivered rest binds it to the delivered FBX exactly as the
        # engine's --rom-rig gate requires
        self.assertEqual(self.rig_sha256, stage.sha256(self.rig))
        rest = json.loads((self.dir / 'stage/deliver/skm_rest.json').read_text(encoding='utf8'))
        fbx = stage.sha256(self.dir / 'stage/deliver/SKM_FixtureName.fbx')
        self.assertEqual((rest['source_rig_sha256'], rest['source_rig_sha256_after'], rest['source_rig_unchanged'],
                          rest['fbx_sha256']), (self.rig_sha256, self.rig_sha256, True, fbx))
        self.assertEqual((self.receipt['source_rig']['unchanged'], self.receipt['source_rig']['sha256_at_receipt']),
                         (True, self.rig_sha256))
        rom_contract.validate_source_link(self.rig_sha256, fbx, rest)

    def test_lod0_is_the_unskinned_low(self):
        # the stage's own LOD0 geometry is the plain export of the low (the fixture's lod0-static.glb) in everything but the
        # exporter's version, which Blender writes into the file
        def content(path):
            data = path.read_bytes()
            size = int.from_bytes(data[12:16], 'little')
            head = json.loads(data[20:20 + size])
            head['asset'].pop('generator')
            return head, data[20 + size:]
        self.assertEqual(content(self.dir / 'stage/work/lod0-static.glb'), content(self.dir / 'inputs/lod0-static.glb'))

    def test_one_combined_skinned_mesh(self):
        # every check but the LOD gate passes on the fixture; the LOD gate is judged in test_lods_by_the_toolbox
        self.assertEqual([f for f in self.receipt['failures'] if not f.startswith('LODs:')], [])
        self.assertEqual(self.receipt['split'], False)
        self.assertEqual(sorted(p.name for p in (self.dir / 'stage/export').iterdir()),
                         sorted(['SKM_FixtureName.fbx', 'SKM_FixtureName.glb', 'engine-receipt.json', 'skm_rest.json',
                                 'split-report.json', 'uzengine'] + (['lod1', 'lod2', 'lod3'] if self.lods else [])))
        self.assertEqual(self.receipt['export_status'], 'pass')
        self.assertEqual(self.receipt['delivery_files_missing'], 0)
        self.assertEqual([s['material'] for s in self.receipt['combined']['material_sections']], ['Body'])
        self.assertAlmostEqual(self.receipt['height_m'], 1.2, places=3)

    def test_lit_renders_and_textured_glb(self):
        renders = sorted(p.name for p in (self.dir / 'stage/review').glob('engine-*.png'))
        self.assertEqual(renders, ['engine-back.png', 'engine-front.png', 'engine-three_quarter.png'])
        glb = (self.dir / 'stage/export/SKM_FixtureName.glb').read_bytes()
        self.assertIn(b'"images"', glb)
        self.assertIn(b'metallicRoughnessTexture', glb)
        self.assertIn(b'occlusionTexture', glb)
        # one-sided like the Unreal material of an opaque set: the cook derives the .uzmat twoSided from this flag
        doc = json.loads(glb[20:20 + struct.unpack_from('<I', glb, 12)[0]])
        self.assertEqual([m.get('doubleSided', False) for m in doc['materials']], [False])

    def test_glb_embeds_the_delivered_maps_with_the_ao(self):
        # the cook reads the GLB's embedded images: they are the delivered 64 px maps (masters 128 px), decoded and
        # compared channel by channel, the ORM's R (AO) intact and declared as the occlusion texture of the same image
        check = self.receipt['glb_textures']
        self.assertEqual((check['pass'], check['problems']), (True, []))
        material = check['materials'][0]
        self.assertTrue(material['occlusion_shares_orm_image'])
        for slot in ('base_color', 'normal', 'orm', 'occlusion'):
            entry = material['slots'][slot]
            self.assertEqual((entry['px'], entry['delivered_px'], entry['bit_depth']), ([64, 64], [64, 64], 16), slot)
            self.assertEqual(set(entry['max_abs_diff'].values()) | set(entry['max_abs_diff_16bit'].values()), {0}, slot)
        self.assertEqual(self.receipt['delivery']['textures']['texture_ORM'],
                         {'delivery_px': [64, 64], 'master_px': [128, 128]})
        uz = self.receipt['uzengine']
        self.assertEqual((uz['status'], uz['problems'], uz['cook_inputs_match_glb'], uz['input_glb_matches']),
                         ('pass', [], True, True))
        cooked = self.dir / 'stage/deliver/uzengine'
        self.assertEqual(sorted(p.name for p in cooked.iterdir()),
                         sorted(['SKM_FixtureName.uzmesh', 'SK_FixtureName.uzskel', 'Body.uzmat', 'cook-report.json']
                                + [f'Body_{b}.uztexture' for b in ('albedo', 'normal', 'orm', 'emissive')]))
        manifest = json.loads((self.dir / 'stage/deliver/deliver-manifest.json').read_text(encoding='utf8'))
        self.assertEqual([(d['delivered']['name'], d['renamed']) for d in manifest['uzengine']['format_discrepancies']],
                         [('SK_FixtureName.uzskel', False)])

    def test_delivery_set_for_final(self):
        folder = self.dir / 'stage/deliver'
        passing = [l['level'] for l in self.receipt['lods']['levels'] if l['pass']]
        lod_files = sorted(f'SKM_FixtureName_LOD{n}.{k}' for n in passing for k in ('fbx', 'glb'))
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         sorted(['FixtureName.spp', 'FixtureName_High.fbx', 'SKM_FixtureName.fbx', 'SKM_FixtureName.glb',
                          *lod_files, 'T_FixtureName_Body_BaseColor.png',
                          'T_FixtureName_Body_Normal.png', 'T_FixtureName_Body_ORM.png', 'deliver-manifest.json', 'master',
                          'skm_rest.json', 'unreal-textures.json', 'uzengine']))
        self.assertEqual(json.loads((folder / 'unreal-textures.json').read_text(encoding='utf8')),
                         {'Body': {k: f'T_FixtureName_Body_{k}.png' for k in ('BaseColor', 'Normal', 'ORM')}})
        manifest = json.loads((folder / 'deliver-manifest.json').read_text(encoding='utf8'))
        self.assertEqual(manifest['missing'], [])
        self.assertEqual(set(manifest['pending']), {'uzengine_harmonisation', 'assembly_blend'})
        self.assertEqual(self.receipt['delivery_files_missing'], 0)
        self.assertGreater((folder / 'FixtureName_High.fbx').stat().st_size, 1000)

    def test_lods_by_the_toolbox_with_weights_carried(self):
        # three levels with the default command (--uv-weight 10 --max-error E, E = 1/2/4 % of the height); how far a level gets
        # depends on the toolbox build, and a level that misses its target must fail truthfully and keep the set out of Final/
        if not self.lods:
            self.skipTest(f'the toolbox is not built ({LOD_TOOLBOX}): the stage ran without LODs')
        lods = self.receipt['lods']
        self.assertEqual((lods['count'], lods['expected']), (3, 3), json.dumps(lods)[:3000])
        pin = {'path': str(LOD_TOOLBOX.resolve()), 'sha256': stage.sha256(LOD_TOOLBOX)}
        self.assertEqual(lods['toolbox'], pin)
        self.assertEqual([l['toolbox'] for l in lods['levels']], [pin] * 3)
        passed = [l['level'] for l in lods['levels'] if l['pass']]
        self.assertIn(1, passed)
        self.assertEqual((lods['passed'], lods['failed']), (len(passed), 3 - len(passed)))
        for level in lods['levels']:
            self.assertEqual(level['export_status'], 'pass')
            self.assertLessEqual(level['surface_distance_max_m'], level['surface_distance_allowance_m'])
        self.assertEqual(self.code, 0 if len(passed) == 3 else 1, self.receipt['failures'])
        manifest = json.loads((self.dir / 'stage/deliver/deliver-manifest.json').read_text(encoding='utf8'))
        self.assertEqual([l['level'] for l in manifest['lods']], [1, 2, 3])
        for n in (1, 2, 3):
            weights = json.loads((self.dir / f'stage/work/lod{n}/weights.json').read_text(encoding='utf8'))
            self.assertEqual((weights['unweighted_vertices'], weights['vertex_groups']), (0, 2))
            split = json.loads((self.dir / f'stage/export/lod{n}/split-report.json').read_text(encoding='utf8'))
            self.assertEqual(split['combined']['vertex_groups'], 2)
            self.assertGreater(split['combined']['weight_sum_total'], 0)
            islands = json.loads((self.dir / f'stage/work/lod{n}/uv-islands.json').read_text(encoding='utf8'))
            self.assertIn('diagnostics_pass', islands)
        # the Final/ step reads this real attempt: a failed level keeps it out of Final/
        from Pipeline.engine import final_delivery_stage as final
        _, _, problems, _ = final.plan(self.dir / 'stage/deliver')
        self.assertEqual(any('LOD' in p and 'failed' in p for p in problems), len(passed) < 3, problems)
        rest = json.loads((self.dir / 'stage/deliver/skm_rest.json').read_text(encoding='utf8'))
        self.assertEqual(sorted(rest['bones']), ['head', 'root', 'spine_01'])
        self.assertEqual(rest['fbx_sha256'], stage.sha256(self.dir / 'stage/deliver/SKM_FixtureName.fbx'))
        self.assertEqual(self.receipt['delivered_fbx']['sha256'], rest['fbx_sha256'])


if __name__ == '__main__':
    unittest.main()
