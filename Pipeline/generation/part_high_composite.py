"""Independent Meshy sources in one runner piece; no fitting or artistic acceptance."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


REPO = Path(__file__).resolve().parents[2]


def reused_record(component, root=REPO):
    """A component carried unchanged from a registered earlier composite source (e.g. the accepted skin while only
    the hair is regenerated): the source report and every file of the component are hash-checked; no acceptance of
    the earlier attempt is inherited."""
    report_path = Path(component.get('report', ''))
    report_path = report_path if report_path.is_absolute() else root / report_path
    if not report_path.is_file() or sha(report_path) != component.get('report_sha256'):
        raise ValueError('Reused component report missing or changed')
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if report.get('method') != 'composite' or report.get('status') != 'pass':
        raise ValueError('Reuse requires a passed composite source report')
    matches = [s for s in report.get('component_sources', []) if s.get('name') == component['name']]
    if len(matches) != 1:
        raise ValueError('Reused component is not in the registered composite report: ' + component['name'])
    record = matches[0]
    for key, hash_key in (('blend', 'sha256'), ('glb', 'glb_sha256'), ('import_report', 'import_report_sha256'),
                          ('source_report', 'source_report_sha256')):
        if not Path(record[key]).is_file() or sha(record[key]) != record[hash_key]:
            raise ValueError('Reused component file missing or changed: ' + record[key])
    for board in record['boards']:
        if not Path(board).is_file() or sha(board) != record['board_sha256'][board]:
            raise ValueError('Reused component board missing or changed: ' + board)
    return dict(record, reused_from={'report': str(report_path), 'report_sha256': component['report_sha256']})


def check_composite(item, check_item):
    components = item.get('components')
    if not isinstance(components, list) or not 2 <= len(components) <= 8:
        raise ValueError('Composite requires 2-8 named Meshy components')
    names, images = set(), []
    for component in components:
        name = component.get('name', '')
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,39}', name) or name.casefold() in names:
            raise ValueError('Component names must be unique portable identifiers (at most 40 characters)')
        names.add(name.casefold())
        if component.get('method') == 'reuse':
            reused_record(component)
            continue
        if component.get('method') not in ('meshy', 'authored_glb'):
            raise ValueError('Composite supports independent Meshy or authored components only')
        if component.get('mirror_pair') and component.get('method') != 'meshy':
            # the documented pair fallback (one side generated, its mirror the other, after a pair came
            # out fused): only for a generated component, mirrored by the importer
            raise ValueError('mirror_pair is only for a generated (meshy) component')
        height = component.get('height_m')
        if isinstance(height, bool) or not isinstance(height, (int, float)) or not math.isfinite(height) or height <= 0:
            raise ValueError('Component height_m must be finite and positive')
        _, refs = check_item(component)
        if not set(component['views']) <= {'front', 'back', 'side', 'three_quarter'}:
            raise ValueError('Unsupported component view; use the importer view names')
        images.extend(refs)
    if all(c.get('method') == 'reuse' for c in components):
        raise ValueError('A composite attempt must generate at least one component; reuse alone changes nothing')
    return item, images


@contextmanager
def exclusive(path):
    """Crash-released OS lock; concurrent retries must not race a paid submission."""
    with Path(path).open('a+b') as stream:
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def pin(path, data):
    """Fail closed on changed inputs or source artifacts, including interrupted retries."""
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8')) != data:
            raise ValueError(f'Pinned composite input/artifact changed: {path}')
    else:
        with path.open('x', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2)
            stream.write('\n')


def remaining(st):
    seconds = (datetime.fromisoformat(st['deadline']) - datetime.now(timezone.utc)).total_seconds()
    if seconds <= 0:
        raise RuntimeError('Source attempt deadline exhausted')
    return seconds


def source_record(component, child):
    report_path = child / 'high/report.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    imported_path = child / 'high/import-report.json'
    imported = json.loads(imported_path.read_text(encoding='utf-8'))
    if report.get('status') != 'pass' or imported.get('status') != 'pass' or not imported.get('components'):
        raise ValueError('Component mechanical import incomplete')
    blend = Path(imported['blend']).resolve()
    if blend.parent != (child / 'high').resolve():
        raise ValueError('Component blend outside its immutable source directory')
    glb = Path(imported['glb']).resolve()
    if not glb.is_relative_to((child / ('authored' if component.get('method') == 'authored_glb' else 'meshy')).resolve()):
        raise ValueError('Component GLB outside its source directory')
    boards = [Path(p).resolve() for p in report.get('boards', [])]
    if len(boards) != len(component['views']) or any(p.parent != (child / 'review').resolve() for p in boards):
        raise ValueError('Component source boards incomplete or outside source directory')
    return {'name': component['name'], 'blend': str(blend), 'sha256': sha(blend),
            'glb': str(glb), 'glb_sha256': sha(glb),
            'import_report': str(imported_path), 'import_report_sha256': sha(imported_path),
            'source_report': str(report_path), 'source_report_sha256': sha(report_path),
            'boards': [str(p) for p in boards], 'board_sha256': {str(p): sha(p) for p in boards}}


def generate(stage, args, out, piece, production, st, item, images, repair):
    out.mkdir(parents=True, exist_ok=True)
    with exclusive(out / 'composite.lock'):
        remaining(st)
        pin(out / 'composite-input.json', {'entry': item, 'repair': repair,
             'inputs': [{'path': str(p), 'sha256': sha(p)} for p in images]})
        records = []
        credential = None
        for component in item['components']:
            remaining(st)
            if component.get('method') == 'reuse':          # unchanged earlier component, rechecked on every run
                if not args.submit_only:
                    records.append(reused_record(component))
                continue
            child = out / 'components' / component['name']
            child.mkdir(parents=True, exist_ok=True)
            _, refs = stage.check_item(component)
            receipt = child / 'source-receipt.json'
            if not receipt.exists():
                if credential is None and component['method'] == 'meshy':    # authored sources never read the key
                    credential = os.environ.pop('MESHY_API_KEY', '').strip() or stage.meshy_session.read_dotenv_key('MESHY_API_KEY')
                stage.run_source(args, child, piece + '-' + component['name'], production, st,
                                 component, refs, credential=credential)
            if args.submit_only:
                continue
            record = source_record(component, child)
            pin(receipt, record)
            records.append(record)
        if args.submit_only:
            (out / 'source-task.json').write_text(json.dumps({
                'status': 'pending', 'method': 'composite', 'piece': piece,
                'components': [c['name'] for c in item['components']],
                'artistic_status': 'pending', 'fit_status': 'pending'}, indent=2), encoding='utf-8')
            return 0
        manifest = out / 'composite-sources.json'
        pin(manifest, {'schema': 'composite-high-v1', 'components': records})
        imported_path = out / 'high/import-report.json'
        if not imported_path.exists():
            script = Path(__file__).with_name('part_high_composite_blender.py')
            code, seconds, timed_out = stage.run_bounded([
                stage.BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(script),
                '--', '--manifest', str(manifest), '--out', str(out), '--name', stage.task_name(production, piece)],
                os.environ.copy(), out / 'composite-import.log', min(remaining(st), 300))
            if code or timed_out:
                raise RuntimeError(f'Composite import failed: exit {code}, timeout {timed_out}')
        imported = json.loads(imported_path.read_text(encoding='utf-8'))
        if imported.get('status') != 'pass' or imported.get('component_sources') != records:
            raise ValueError('Composite import evidence does not match the pinned components')
        pin(out / 'composite-receipt.json', {
            'blend': sha(imported['blend']), 'import_report': sha(imported_path)})
        review = out / 'review'
        review.mkdir(exist_ok=True)
        boards = []
        for record in records:
            for board in record['boards']:
                target = review / ('source-board-' + record['name'] + '-' + Path(board).name)
                if target.exists():
                    if sha(target) != record['board_sha256'][board]:
                        raise ValueError('Copied component board changed')
                else:
                    shutil.copyfile(board, target)
                boards.append(str(target))
        report = {'status': 'pass', 'piece': piece, 'method': 'composite', 'high': imported,
                  'artistic_status': 'pending', 'fit_status': 'pending', 'boards': boards,
                  'repair_input': repair, 'component_sources': records,
                  'status_scope': 'Mechanical independent source imports only; no fit or artistic acceptance'}
        (out / 'high/report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print('COMPOSITE_HIGH_SAVED', piece, imported['blend'], flush=True)
        return 0
