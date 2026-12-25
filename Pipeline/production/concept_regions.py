"""Register unchanged regional design images against a measured donor bind frame.

This stage copies references; it neither generates images nor aligns their pose.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import Production


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def native_crop_box(sheet, crop):
    """Prove an unchanged rectangular crop, without relying on author metadata."""
    whole = np.asarray(Image.open(sheet).convert('RGBA'))
    part = np.asarray(Image.open(crop).convert('RGBA'))
    h, w = part.shape[:2]
    if h > whole.shape[0] or w > whole.shape[1]:
        raise ValueError('hand view exceeds owner-approved sheet')
    candidates = []
    for y in (h // 4, h // 2, 3 * h // 4):
        for x in (w // 4, w // 2, 3 * w // 4):
            yy, xx = np.where(np.all(whole == part[y, x], axis=2))
            candidates.append((len(yy), yy - y, xx - x))
    _, ys, xs = min(candidates, key=lambda item: item[0])
    for y, x in zip(ys, xs):
        if (0 <= y <= whole.shape[0] - h and 0 <= x <= whole.shape[1] - w
                and np.array_equal(whole[y:y+h, x:x+w], part)):
            return [int(x), int(y), int(x+w), int(y+h)]
    raise ValueError('hand view is not an unchanged native crop of owner-approved sheet')


def build(out, manifest, base, receipt):
    out, manifest, base, receipt = (Path(p).resolve() for p in (out, manifest, base, receipt))
    creature = manifest.parent.parent
    production = Production(creature)
    production.require_references()
    registered = [e['data'] for e in production.events if e['action'] == 'references'][-1]
    if (creature / registered['manifest']).resolve() != manifest:
        raise ValueError('manifest differs from registered reference package')
    package = json.loads(manifest.read_text(encoding='utf8'))

    def source(value):
        path = (creature / value).resolve()
        if not path.is_relative_to(creature / 'Concept') or not path.is_file():
            raise ValueError('selected reference must exist inside creature Concept')
        return path

    contract_path = source(package['contract'])
    contract = json.loads(contract_path.read_text(encoding='utf8'))
    scope = contract['anatomy_scope']
    if scope.get('mode') != 'visible_regions' or set(scope.get('visible_regions', [])) != {'head_neck', 'hands'}:
        raise ValueError('regional concept requires head_neck and hands only')
    if base.suffix != '.blend' or not base.is_file() or not receipt.is_file():
        raise ValueError('regional base blend and bind receipt required')
    bind = json.loads(receipt.read_text(encoding='utf8'))
    if (bind.get('status') != 'pass' or not bind.get('rest_matrices_unchanged_after_scale')
            or bind.get('selection', {}).get('region') != 'hands'):
        raise ValueError('passed regional donor receipt required')
    if abs(bind['height_m'] - contract['height_m']) > 1e-6:
        raise ValueError('donor height differs from contract')
    approved = source(package['owner_decision']['approved_image'])
    if sha(approved) != package['owner_decision']['sha256']:
        raise ValueError('owner-approved image hash changed')
    paths = {view: source(package['anatomy'][view]) for view in ('front', 'back', 'side')}
    paths.update({'hand-palmar': source(package['details']['hand_front']),
                  'hand-dorsal': source(package['details']['hand_back'])})
    boxes = {view: native_crop_box(approved, paths[view]) for view in ('hand-palmar', 'hand-dorsal')}
    for path in paths.values():
        with Image.open(path) as image:
            if image.format != 'PNG':
                raise ValueError('selected reference must be a PNG for lossless byte-copy outputs')
            image.verify()
    # All validations precede writes. Outputs retain native bytes and resolution.
    images = out / 'images'
    images.mkdir(parents=True, exist_ok=True)
    copies = {}
    for view, path in paths.items():
        dest = images / f'{view}.png'
        if dest == path:
            raise ValueError('output cannot replace reference source')
        shutil.copyfile(path, dest)
        copies[view] = {'source': str(path), 'path': str(dest), 'sha256': sha(dest),
                        'region': 'hands' if view.startswith('hand-') else 'head_neck'}
        if view in boxes:
            copies[view].update(side='left', owner_sheet_crop_box=boxes[view])
    with Image.open(approved) as sheet:
        native = sheet.convert('RGBA')
        differences = {}
        for view, box in boxes.items():
            with Image.open(copies[view]['path']) as crop:
                differences[view] = int(np.count_nonzero(np.any(
                    np.asarray(native.crop(box)) != np.asarray(crop.convert('RGBA')), axis=2)))
        evidence = Image.new('RGB', (max(native.width, 1200), native.height + 136), '#eeeeee')
        evidence.paste(native.convert('RGB'), (0, 0))
    draw = ImageDraw.Draw(evidence)
    try:
        font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 20)
    except OSError:
        font = ImageFont.load_default(size=20)
    lines = [
        'OWNER-APPROVED SOURCE: ' + approved.name + ' (native pixels above)',
        f"Palmar box {boxes['hand-palmar']}; dorsal box {boxes['hand-dorsal']}. No resampling or generation.",
        'Computed differing pixels (RGBA): ' + ', '.join(f'{key}: {value}' for key, value in differences.items()),
        'Registered source SHA-256: ' + sha(approved),
    ]
    for index, line in enumerate(lines):
        draw.text((12, native.height + 9 + index * 30), line, fill='#141414', font=font)
    provenance = images / 'approved-hand-sheet-evidence.png'
    evidence.save(provenance)
    record = {'status': 'pass', 'method': 'unchanged_registered_regional_references',
              'images': copies, 'inputs': {str(p): sha(p) for p in (manifest, contract_path, base, receipt, approved)},
              'reference_provenance': {'source': str(approved), 'source_sha256': sha(approved),
                                       'board': str(provenance), 'differing_pixels': differences},
              'native_crop_pixel_difference': sum(differences.values()),
              'base': str(base), 'height_m': bind['height_m'], 'bone_count': bind['bone_count'],
              'bind_mapping': {'head_neck': {'objects': ['Head'], 'joints': ['head', 'neck_01', 'neck_02']},
                               'hands': {'objects': ['Body'], 'left_joint': 'hand_l', 'right_joint': 'hand_r',
                                         'source_side': 'left', 'right_source': 'bilateral counterpart from contract'},
                               'joint_positions_m': bind.get('joint_positions_m', {}),
                               'selection': bind['selection'], 'measured_hand_length_m': bind['measured_hand_length_m']},
              'pose_alignment_performed': False, 'pixel_alignment_performed': False,
              'limits': ['Design views remain in their approved image poses; no pixel-to-bind transform inferred.',
                         'Bind metadata defines placement support, not completed high geometry or fitted anatomy.',
                         'Cuff/neck overlap requires garment and supported-motion validation at later gates.']}
    production.require_references()
    (images / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('out', 'manifest', 'base', 'receipt'):
        parser.add_argument('--' + name, required=True)
    a = parser.parse_args(argv)
    try:
        build(a.out, a.manifest, a.base, a.receipt)
    except (ValueError, OSError, KeyError) as exc:
        print(f'FAIL: {exc}')
        return 1
    print('PASS: unchanged regional references registered; no pose alignment performed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
