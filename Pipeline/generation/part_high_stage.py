"""Generate isolated part highs inside an open production source attempt.

Submit every Meshy part once, then finish/download/import each saved task. --generate does both in one run (the
runner's auto source stage): it submits only when the attempt's journal has no task of that name yet, so a re-run or a
finish never pays for a second generation. The task is named after the creature folder and the piece.
Generation success is mechanical evidence; artistic review stays in the runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.generation import meshy_session, meshy_run
from Pipeline.production.run import Production, run_bounded

BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'


def load_plan(path, piece):
    plan = json.loads(Path(path).read_text(encoding='utf-8'))
    return check_item(plan['pieces'][piece])


def supplemental_input(plan_path, piece, production):
    """Supply an omitted, already declared donor detail without rewriting the registered plan."""
    plan_path = Path(plan_path).resolve()
    if plan_path != (production.creature / production.refs['parts_plan']).resolve():
        raise ValueError('Supplement requires the registered parts plan')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    if piece in plan['pieces']:
        raise ValueError('Supplement cannot replace an existing plan entry')
    declared = next((p for p in production.pieces if p['id'] == piece), None)
    added = {i for e in production.events if e['action'] == 'decision' and e['data'].get('equipment_extension')
             for i in e['data']['equipment_extension']['added_ids']}
    if declared and piece in added:
        return extension_input(plan_path, piece, production)
    kind = piece.split('-', 1)[-1].lower()
    if not declared or declared['kind'] != 'separate_part' or kind not in ('eyes', 'teeth'):
        raise ValueError('Supplement only supports declared eyes or teeth donor pieces')
    path = plan_path.parent / 'source-inputs' / f'{piece}.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    reference_events = [e['data'] for e in production.events
                        if e['action'] == 'references' and e['data'].get('passed')]
    package_path = production.creature / reference_events[-1]['manifest']
    package = json.loads(package_path.read_text(encoding='utf-8'))
    contract_path = production.creature / package['contract']
    contract = json.loads(contract_path.read_text(encoding='utf-8'))
    item, images = check_item(data['entry'])
    if (data.get('piece') != piece or item['method'] != 'donor' or item.get('kind') != kind
            or piece not in contract['separate_parts']
            or item.get('donor') != contract['rig_donor']['file']):
        raise ValueError('Supplement conflicts with declared piece, method, kind or contract donor')
    face = (production.creature / package['details']['face']).resolve()
    if images != [face] or item['views'] != ['front']:
        raise ValueError('Donor detail requires the registered face reference')
    bound = {'parts_plan': plan_path, 'contract': contract_path,
             'reference_package': package_path, 'donor': ROOT / item['donor'], 'face': face}
    actual = {key: hashlib.sha256(value.read_bytes()).hexdigest() for key, value in bound.items()}
    if data.get('bound_sha256') != actual:
        raise ValueError('Supplement input hashes changed or are incomplete')
    return item, images, {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                          'bound_sha256': actual, 'scope': 'Declared donor source only; fit remains pending'}


def extension_input(plan_path, piece, production):
    """A piece added by an owner equipment extension takes its Meshy entry from source-inputs/<piece>.json; its images
    must be the piece's views in the registered reference package."""
    path = Path(plan_path).parent / 'source-inputs' / f'{piece}.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    item, images = check_item(data['entry'])
    reference_events = [e['data'] for e in production.events
                        if e['action'] == 'references' and e['data'].get('passed')]
    package = json.loads((production.creature / reference_events[-1]['manifest']).read_text(encoding='utf-8'))
    registered = package.get('pieces', {}).get(piece)
    if data.get('piece') != piece or item['method'] != 'meshy' or not registered:
        raise ValueError('Extension input needs a Meshy entry for a piece in the registered reference package')
    views = {(production.creature / v).resolve() for v in [registered['image'], *registered.get('views', {}).values()]}
    if not set(p.resolve() for p in images) <= views:
        raise ValueError('Extension input images must be the registered views of the piece')
    return item, images, {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                          'scope': 'Owner equipment extension source; fit remains pending'}


def repair_input(plan_path, piece, attempt):
    """A repair attempt (attempt 2 or later) may change the piece's inputs only through an explicit record next to the
    registered plan, repairs/<piece>-a<attempt>.json, holding the failed check, the change and the full new plan
    entry. The registered plan stays unchanged; the attempt report keeps the record and its hash."""
    if attempt < 2:
        return None
    path = Path(plan_path).parent / 'repairs' / f'{piece}-a{attempt}.json'
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    for key in ('failed_check', 'change', 'entry'):
        if not data.get(key):
            raise ValueError(f'repair record {path.name} needs a non-empty {key!r}')
    item, images = check_item(data['entry'])
    record = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
              'failed_check': data['failed_check'], 'change': data['change']}
    return item, images, record


def source_input(plan_path, piece, attempt, production=None):
    """(item, images, repair record or None, supplement or None) of a source attempt. A repair record replaces the
    registered entry whole, so it is read first: an invalid registered entry (an unsupported method) is corrected by
    the repair of attempt 2 instead of failing every attempt."""
    repair = repair_input(plan_path, piece, attempt)
    if repair:
        item, images, record = repair
        return item, images, record, None
    try:
        item, images = load_plan(plan_path, piece)
    except KeyError as exc:
        if exc.args != (piece,):
            raise
        item, images, supplement = supplemental_input(plan_path, piece, production)
        return item, images, None, supplement
    return item, images, None, None


def check_item(item):
    if item['method'] == 'composite':
        from Pipeline.generation.part_high_composite import check_composite
        return check_composite(item, check_item)
    if item['method'] not in ('meshy', 'donor', 'modeled', 'authored_glb'):
        raise ValueError('Unsupported source method')
    if item['method'] == 'authored_glb':
        authored_glb(item)
    images = [meshy_session.workspace_path(p) for p in item['images']]
    if not 1 <= len(images) <= 4 or any(not p.is_file() for p in images):
        raise ValueError('Part requires 1-4 existing registered construction images')
    if len(images) != len(item['views']) or len(set(item['views'])) != len(item['views']):
        raise ValueError('One distinct view name per input')
    generation_images(item, images)
    if detail_views(item) and item['method'] not in ('meshy', 'authored_glb'):
        raise ValueError('details are rendered by the GLB import only (meshy or authored_glb)')
    if count_triangles(item) and item['method'] not in ('meshy', 'authored_glb'):
        raise ValueError('count_triangles belongs to the GLB import only (meshy or authored_glb)')
    return item, images


def authored_glb(item):
    """A hand-authored GLB source (e.g. solid stylized hair clumps built on the reused skin): a repository-relative
    .glb pinned by glb_sha256, rechecked before every copy and import; no Meshy credential or paid call."""
    relative = Path(item.get('glb') or '')
    path = (ROOT / relative).resolve()
    if (not item.get('glb') or relative.is_absolute() or not path.is_relative_to(ROOT.resolve())
            or path.suffix.lower() != '.glb' or not path.is_file()):
        raise ValueError('authored_glb needs an existing repository-relative .glb path')
    if hashlib.sha256(path.read_bytes()).hexdigest() != item.get('glb_sha256'):
        raise ValueError('authored GLB hash differs from glb_sha256')
    if item.get('mirror_pair'):
        raise ValueError('authored_glb does not support mirror_pair')
    return path


def detail_views(item):
    """Optional close views of an entry (`details`), for what the whole views cannot show: at most 10, distinct names."""
    details = item.get('details') or []
    numbers = lambda d: [d['azimuth'], d['elevation'], d['width_m'], *d['at']]
    if (not isinstance(details, list) or len(details) > 10
            or any(not isinstance(d, dict) or set(d) != {'name', 'azimuth', 'elevation', 'width_m', 'at'}
                   or not re.fullmatch(r'[a-z0-9-]+', str(d['name'])) or not isinstance(d['at'], list) or len(d['at']) != 3
                   or any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n)
                          for n in numbers(d)) or d['width_m'] <= 0 for d in details)
            or len({d['name'] for d in details}) != len(details)):
        raise ValueError('details: at most 10 close views with name, azimuth, elevation, width_m > 0 and at [x, y, z]')
    return details


def count_triangles(item):
    """Optional `count_triangles` of an entry: the import counts the construction on a decimated copy of that size, for a
    high whose level cuts do not fit the import time; the report names both triangle numbers. Absent: the full mesh."""
    number = item.get('count_triangles', 0)
    if isinstance(number, bool) or not isinstance(number, int) or number and number < 100000:
        raise ValueError('count_triangles must be a whole number of at least 100000')
    return number


def generation_images(item, images):
    """The registered images sent to Meshy: all of them, or the optional `generation_views` subset (a correction
    conditioned on fewer views); the import and the source boards always keep every registered view."""
    views = item.get('generation_views')
    if views is None:
        return images
    if (not isinstance(views, list) or not views or len(set(views)) != len(views)
            or any(v not in item['views'] for v in views)):
        raise ValueError('generation_views must be a non-empty distinct subset of the item views')
    return [images[item['views'].index(v)] for v in views]


def command(item, images, name):
    cmd = {'op': 'submit', 'name': name}
    relative = [str(p.relative_to(ROOT)) for p in images]
    cmd['images' if len(relative) > 1 else 'image'] = relative if len(relative) > 1 else relative[0]
    return cmd


def authorize(piece_dir, out):
    piece_dir, out = Path(piece_dir).resolve(), Path(out).resolve()
    if piece_dir.parent.name != 'Project':
        raise ValueError('Expected the runner piece directory')
    production = Production(piece_dir.parent.parent)
    production.can(piece_dir.name, 'source')
    st = production.state(piece_dir.name, 'source')
    if production.attempt_dir(piece_dir.name, 'source', st['attempt']).resolve() != out:
        raise ValueError('Output must be the exact open source attempt')
    return production, st


def task_name(production, piece):
    """Meshy task name: the creature folder name and the runner piece ID (e.g. Wanderer-11-Robe)."""
    return re.sub(r'[^A-Za-z0-9_-]+', '-', f'{production.creature.name}-{piece}')


def source_boards(out, report):
    outputs = []
    donor = bool(report.get('donor'))
    context = next((p['image'] for p in report['renders'].values() if p.get('image')), None)
    for view, pair in report['renders'].items():
        if donor:
            from PIL import Image, ImageDraw, ImageFont
            canvas = Image.new('RGB', (1600, 2050 if report.get('pair_evidence') else 1450), '#eeeeee')
            draw = ImageDraw.Draw(canvas)
            font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 22)
            draw.text((16, 12), f"DONOR SOURCE ONLY | {report['kind']} | actual {view} clay view", fill='black', font=font)
            image = Image.open(context).convert('RGB')
            image.thumbnail((380, 500))
            canvas.paste(image, (10, 110))
            draw.text((10, 55), 'IDENTITY CONTEXT ONLY', fill='black', font=font)
            draw.text((10, 82), 'Closed mouth; not source mesh', fill='black', font=font)
            if report.get('pair_evidence'):
                original = Image.open(context).convert('RGB')
                w, h = original.size
                crop = original.crop((int(w*.28), int(h*.27), int(w*.70), int(h*.42)))
                crop.thumbnail((380, 300))
                draw.text((10, 580), 'REFERENCE EYE CROP', fill='black', font=font)
                canvas.paste(crop, (10, 615))
                draw.text((10, 770), 'Same pixels; no generated view', fill='black', font=font)
            render = Image.open(pair['render']).convert('RGB')
            render.thumbnail((1200, 1200))
            canvas.paste(render, (400, 55))
            components = report['components']
            lines = ['Separate donor object; no head/body mesh included. Fit and final shaders are later stages.']
            for component in components:
                lines.append(f"Object {component['name']}: {component['vertices']} vertices, {component['triangles']} triangles")
                lines.append('Material polygon counts: ' + ', '.join(f"{m['name']}={m['polygons']}" for m in component.get('material_faces', [])))
            if report['kind'] == 'teeth':
                lines += ['Donor dental/oral assembly includes gums and internal oral continuation; not a display stand.',
                          'No tooth/gum semantic face labels claimed. Closed-mouth reference does not expose tooth design.']
            elif report['kind'] == 'region':
                lines += ['Face subset of a registered source high by the region rule; no vertex moved, scaled or added.',
                          f"Faces kept {report['region']['faces_kept']}, removed {report['region']['faces_removed']}."]
            elif report['kind'] == 'hands':
                lines += ['Both donor hands with forearm stubs cut from the donor body at its rest pose; one object, no mirror.',
                          'Hand lengths wrist to middle tip (m): ' + ', '.join(
                              f"{s}={v['wrist_to_middle_tip_m']:.4f}" for s, v in (report.get('hands') or {}).items()
                              if v.get('wrist_to_middle_tip_m'))]
            else:
                lines += ['Paired donor eye geometry and original material slots preserved; neutral clay overrides shaders.',
                          'Iris/pupil painting and socket fit not demonstrated here. No separate corneal shell claimed.']
            if report.get('pair_evidence'):
                evidence = report['pair_evidence']
                lines += ['Whole-pair world bbox metres: ' + str(report['bbox_m']),
                          'Immutable donor: ' + evidence['donor'],
                          'Donor SHA256: ' + evidence['donor_sha256'],
                          'Unchanged extracted geometry/UV digest: ' + evidence['geometry_uv_digest'],
                          'Both eyes extracted together from donor Eyes object; no duplication, recreation or mirror operation.']
                for side, measurements in evidence['eyes'].items():
                    lines.append(side + ' diameter XYZ(mm): ' + ', '.join(f'{v:.4f}' for v in measurements['diameters_xyz_mm']))
                    lines.append(side + ' source centre XYZ(m): ' + ', '.join(f'{v:.7f}' for v in measurements['centre_m']))
                lines += ['Centres are measured source bbox centres; in-socket placement is a later fit gate.']
            import textwrap
            lines = [part for line in lines for part in textwrap.wrap(line, 125)]
            for row, line in enumerate(lines):
                draw.text((15, 1260 + row * 29), line, fill='black', font=font)
            path = out / 'review' / f'source-board-{view}.png'
            canvas.save(path)
            outputs.append(str(path))
        elif pair.get('image'):
            path = out / 'review' / f'source-board-{view}.png'
            meshy_run.board(pair['image'], pair['render'], path)
            outputs.append(str(path))
    details = report.get('detail_renders') or []
    if details:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 26)
        sheet = Image.new('RGB', (1800, 710 * ((len(details) + 1) // 2)), '#eeeeee')
        draw = ImageDraw.Draw(sheet)
        for i, detail in enumerate(details):
            x, y = 900 * (i % 2), 710 * (i // 2)
            draw.text((x + 10, y + 4), 'HIGH, close view: ' + detail['name'].replace('-', ' '), fill='black', font=font)
            sheet.paste(Image.open(detail['render']).convert('RGB').resize((890, 668)), (x + 5, y + 38))
        path = out / 'review' / 'source-board-details.png'
        sheet.save(path)
        outputs.append(str(path))
    return outputs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    parser.add_argument('--piece', required=True)
    parser.add_argument('--manifest', required=True)
    phase = parser.add_mutually_exclusive_group(required=True)
    phase.add_argument('--submit-only', action='store_true')
    phase.add_argument('--finish', action='store_true')
    phase.add_argument('--generate', action='store_true', help='submit once if not yet submitted, then finish')
    a = parser.parse_args(argv)
    out, piece = Path(a.out).resolve(), Path(a.piece).name
    production, st = authorize(a.piece, out)
    item, images, repair, supplement = source_input(a.manifest, piece, st['attempt'], production)
    return run_source(a, out, piece, production, st, item, images, repair, supplement)


def run_source(a, out, piece, production, st, item, images, repair=None, supplement=None, credential=None):
    """Execute already-authorized source work; component calls share the parent's deadline."""
    if item['method'] == 'composite':
        from Pipeline.generation.part_high_composite import generate
        return generate(sys.modules[__name__], a, out, piece, production, st, item, images, repair)
    name = task_name(production, piece)
    report = {'status': 'pending', 'piece': piece, 'method': item['method'],
              'artistic_status': 'pending', 'fit_status': 'pending',
              'inputs': [{'path': str(p.relative_to(ROOT)),
                          'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in images],
              'attachment': item.get('attachment'), 'scale_status': item.get('scale_status')}
    if repair:
        report['repair_input'] = repair
    if supplement:
        if repair:
            raise ValueError('Supplemental donor input cannot also use a repair override')
        report['supplemental_input'] = supplement
    session = None
    if item['method'] == 'meshy':
        key = credential or os.environ.pop('MESHY_API_KEY', '').strip() or meshy_session.read_dotenv_key('MESHY_API_KEY')
        if not key:
            raise RuntimeError('Meshy credential missing')
        session = meshy_session.MeshySession(key, out / 'meshy', out / 'meshy/manifest.json')
        if a.submit_only or a.generate:
            session.submit(command(item, generation_images(item, images), name))  # skips a journalled name
        elif name not in session.state['tasks']:
            raise RuntimeError('No submitted task; finish never creates a new paid generation')
        task = session.state['tasks'][name]
        report['meshy'] = {k: task.get(k) for k in ('id', 'status', 'endpoint', 'consumed_credits')}
    if a.submit_only:
        (out / 'source-task.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print('SUBMITTED', piece, report.get('meshy', {}).get('status', 'local-source-ready'), flush=True)
        return 0
    from datetime import datetime, timezone
    remaining = (datetime.fromisoformat(st['deadline']) - datetime.now(timezone.utc)).total_seconds()
    if remaining <= 0:
        raise RuntimeError('Source attempt deadline exhausted')
    if session:
        task = meshy_run.wait_for(session, name, min(remaining, 900), 15)
        if task['status'] != 'SUCCEEDED':
            raise RuntimeError('Meshy task terminal failure: ' + str(task.get('task_error')))
        session.download({'op': 'download', 'name': name})
        glb = out / 'meshy' / name / 'model.glb'
        if not glb.is_file() or not glb.stat().st_size:
            raise RuntimeError('Meshy GLB download missing')
        script = ROOT / 'Pipeline/generation/part_high_import_blender.py'
        args = ['--glb', str(glb), '--out', str(out), '--name', name,
                '--height-m', str(item['height_m']), '--images', *map(str, images), '--views', *item['views']]
        if item.get('mirror_pair'):
            args.append('--mirror-pair')
        if detail_views(item):
            args += ['--details', json.dumps(detail_views(item))]
        if count_triangles(item):
            args += ['--count-triangles', str(count_triangles(item))]
        task = session.state['tasks'][name]
        report['meshy'] = {k: task.get(k) for k in ('id', 'status', 'endpoint', 'consumed_credits', 'settings')}
    elif item['method'] == 'authored_glb':
        source = authored_glb(item)                       # rechecked on every run, before the copy and the import
        glb = out / 'authored' / 'source.glb'
        glb.parent.mkdir(parents=True, exist_ok=True)
        if not glb.exists():
            shutil.copyfile(source, glb)
        if hashlib.sha256(glb.read_bytes()).hexdigest() != item['glb_sha256']:
            raise ValueError('Copied authored GLB differs from glb_sha256')
        script = ROOT / 'Pipeline/generation/part_high_import_blender.py'
        args = ['--glb', str(glb), '--out', str(out), '--name', name, '--height-m', str(item['height_m']),
                '--images', *map(str, images), '--views', *item['views'], '--preserve-transform']
        if detail_views(item):
            args += ['--details', json.dumps(detail_views(item))]
        if count_triangles(item):
            args += ['--count-triangles', str(count_triangles(item))]
        report['authored'] = {'glb': str(source.relative_to(ROOT.resolve())), 'sha256': item['glb_sha256']}
    else:
        script = ROOT / 'Pipeline/generation/anatomy_detail_high_blender.py'
        args = ['--kind', item['kind'], '--out', str(out), '--name', name, '--image', str(images[0])]
        if item.get('donor'):
            args += ['--donor', str(ROOT / item['donor'])]
        if item.get('forearm_m'):
            args += ['--forearm-m', str(float(item['forearm_m']))]
        if item.get('region'):
            args += ['--region', str(ROOT / item['region'])]
    imported_path = out / 'high/import-report.json'
    if not imported_path.exists():
        remaining = (datetime.fromisoformat(st['deadline']) - datetime.now(timezone.utc)).total_seconds()
        # the whole time left of the attempt: the import draws its views on the card and may have to wait for its turn there
        code, seconds, timed_out = run_bounded(
            [BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *args],
            os.environ.copy(), out / 'high-import.log', remaining)
        report['import_seconds'] = seconds
        if code or timed_out:
            raise RuntimeError(f'High import failed: exit {code}, timeout {timed_out}; see high-import.log')
    imported = json.loads(imported_path.read_text(encoding='utf-8'))
    if item.get('pair_evidence'):
        evidence_path = ROOT / item['pair_evidence']['path']
        if hashlib.sha256(evidence_path.read_bytes()).hexdigest() != item['pair_evidence']['sha256']:
            raise ValueError('Pair evidence changed')
        evidence = json.loads(evidence_path.read_text(encoding='utf-8'))
        if (evidence['geometry_uv_digest'] != imported['components'][0]['local_geometry_uv_digest']
                or evidence['donor_sha256'] != imported['donor_sha256']):
            raise ValueError('Pair measurements do not match extracted donor geometry')
        imported['pair_evidence'] = evidence
        report['pair_evidence_input'] = item['pair_evidence']
    report['high'] = imported
    report['boards'] = source_boards(out, imported)
    report['status'] = 'pass'
    report['status_scope'] = 'High source generation and evidence only; fit, low/UV and artistic acceptance remain separate'
    (out / 'high/report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print('HIGH_SAVED', piece, imported['blend'], flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
