"""Run existing quadruped build and ROM in private, bounded Blender processes.

Technical success does not certify visual acceptance or animator controls.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import re
import time
from pathlib import Path

try:
    from . import rig_stage as common
except ImportError:
    import rig_stage as common

RIG = Path(__file__).resolve().parent
BUILD = RIG / 'quadruped_rig_blender.py'
ROM = RIG / 'quadruped_rom_blender.py'
VIEWS = ('side', 'three_quarter')


def contract():
    # Read the upstream literals without importing a script that invokes bpy/main.
    values = {}
    for node in ast.parse(ROM.read_text(encoding='utf8')).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('POSES', 'LIMITS'):
                    values[target.id] = ast.literal_eval(node.value)
    return values['POSES'], values['LIMITS']


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def present(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise common.Failed(f'Missing or empty output: {path}')


def read_json(path):
    present(path)
    def finite_float(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError(f'Nonfinite number in {path}')
        return value
    value = json.loads(path.read_text(encoding='utf8'), parse_float=finite_float,
                       parse_constant=finite_float)
    if not isinstance(value, dict):
        raise common.Failed(f'Expected JSON object: {path}')
    return value


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def validate_build(build):
    for key in ('bone_count', 'vertices', 'max_influences'):
        if type(build.get(key)) is not int or build[key] <= 0:
            raise common.Failed(f'Invalid build metric: {key}')
    if type(build.get('unweighted_vertices')) is not int or build['unweighted_vertices'] != 0:
        raise common.Failed('Rig has unweighted vertices or missing weight evidence')
    if not isinstance(build.get('bones'), dict) or len(build['bones']) != build['bone_count']:
        raise common.Failed('Missing or inconsistent bone inventory')


def validate_rom(rom, poses, limits):
    failed = []
    for pose in poses:
        entry = rom.get(pose)
        if not isinstance(entry, dict):
            raise common.Failed(f'Missing ROM pose: {pose}')
        for key in (*limits, 'stretch_p99', 'joint_contacts'):
            if not number(entry.get(key)):
                raise common.Failed(f'Invalid ROM metric: {pose}/{key}')
        measured = 'pass' if all(entry[k] <= v for k, v in limits.items()) else 'fail'
        if entry.get('technical_status') != measured:
            raise common.Failed(f'Inconsistent ROM status: {pose}')
        if measured == 'fail':
            failed.append(pose)
    expected = 'fail' if failed else 'pass'
    if rom.get('technical_status') != expected:
        raise common.Failed('Inconsistent aggregate ROM status')
    return failed


def validate_images(out, poses):
    from PIL import Image
    paths = [out / 'review' / f'rom-{pose}-{view}.png' for pose in poses for view in VIEWS]
    paths += [out / 'review' / f'weights-{view}.png' for view in VIEWS]
    for path in paths:
        present(path)
        with Image.open(path) as image:
            if image.format != 'PNG':
                raise common.Failed(f'Expected PNG: {path}')
            image.verify()
    read_json(out / 'review' / 'rom-bones.json')


def run(low, out, name, timeout_min=30):
    low, out = Path(low).resolve(), Path(out).resolve()
    if not low.is_file() or low.suffix.lower() != '.blend':
        raise ValueError('Low must be an existing .blend file')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError('Name must contain only letters, digits, underscores or hyphens')
    if not number(timeout_min) or not 0 < timeout_min <= 180:
        raise ValueError('Timeout must be finite and in (0, 180] minutes')
    if low.is_relative_to(out):
        raise ValueError('Output directory must not contain the input')
    if out.exists() and not out.is_dir():
        raise ValueError('Output must be a directory')
    if any((out / child).exists() or (out / child).is_symlink() for child in ('rig', 'rom')):
        raise ValueError('Fresh rig and rom output directories required')
    if not common.BLENDER.is_file():
        raise ValueError(f'Blender executable missing: {common.BLENDER}')
    poses, limits = contract()
    started = time.monotonic()
    deadline = started + timeout_min * 60
    source_hash = digest(low)
    rig, rom = out / 'rig', out / 'rom'
    rig.mkdir(parents=True)
    report = {'name': name, 'low': str(low), 'source_sha256': source_hash,
              'technical_status': 'fail', 'visual_acceptance': 'pending',
              'rigged': str(rig / 'rig.blend'), 'rom_report': str(rom / 'rom-report.json'),
              'timeout_minutes': timeout_min, 'limits': limits, 'errors': []}

    def remaining():
        left = (deadline - time.monotonic()) / 60
        if left <= 0:
            raise common.Failed('Shared stage timeout expired')
        return left

    try:
        common.blender(None, BUILD, ['--low', low, '--out', rig], rig / 'build.log', remaining())
        present(rig / 'rig.blend')
        report['build'] = read_json(rig / 'rig-report.json')
        validate_build(report['build'])
        rom.mkdir()
        common.blender(None, ROM, ['--rig', rig / 'rig.blend', '--out', rom], rom / 'rom.log', remaining())
        report['rom'] = read_json(rom / 'rom-report.json')
        failed = validate_rom(report['rom'], poses, limits)
        report['failed_poses'] = failed
        validate_images(rom, poses)
        remaining()
        if failed:
            raise common.Failed('ROM failed: ' + ', '.join(failed))
        report['technical_status'] = 'pass'
    except (common.Failed, OSError, ValueError, KeyError) as exc:
        report['errors'].append(str(exc))
    finally:
        try:
            if digest(low) != source_hash:
                report['errors'].append('Source changed during execution')
        except OSError as exc:
            report['errors'].append(f'Source no longer readable: {exc}')
        if report['errors']:
            report['technical_status'] = 'fail'
        report['elapsed_seconds'] = round(time.monotonic() - started, 3)
        (rig / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf8')
    return 0 if report['technical_status'] == 'pass' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--low', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', default='Quadruped')
    parser.add_argument('--timeout-min', type=float, default=30)
    args = parser.parse_args(argv)
    try:
        return run(args.low, args.out, args.name, args.timeout_min)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
