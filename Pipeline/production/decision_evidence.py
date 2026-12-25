"""Read-only, untruncated recipe-change evidence for a production decision panel."""
from copy import deepcopy
import hashlib
import json
from io import BytesIO
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf8')).hexdigest()


def pilot_path(root, value, suffixes):
    """Only files of a folder named pilots under Docs/analysis, resolved before opening."""
    path = (root / value).resolve()
    analysis = root / 'Docs/analysis'
    if (not path.is_relative_to(analysis) or path.suffix.lower() not in suffixes
            or 'pilots' not in path.relative_to(analysis).parts[:-1]):
        raise ValueError('pilot evidence path outside allowed analysis pilots scope')
    return path


def load_pilot_evidence(manifest, *, root, piece, stage, max_images=6):
    """Read an explicit bounded manifest and verified raster files, never sources."""
    from PIL import Image
    root = Path(root).resolve()
    path = pilot_path(root, manifest, ('.json',))
    if not path.is_file() or path.stat().st_size > 65536:
        raise ValueError('pilot manifest missing or exceeds 64 KiB')
    raw = path.read_bytes()
    data = json.loads(raw)
    if (not isinstance(data, dict) or set(data) != {'schema', 'piece', 'stage', 'images'}
            or data.get('schema') != 'production-decision-pilot-v1'
            or data.get('piece') != piece or data.get('stage') != stage):
        raise ValueError('pilot manifest schema or current piece/stage mismatch')
    items = data['images']
    if not isinstance(items, list) or not 1 <= len(items) <= max_images:
        raise ValueError('pilot images exceed available decision image limit')
    selected, seen = [], set()
    for item in items:
        if not isinstance(item, dict) or set(item) != {'path', 'sha256', 'label', 'provenance'}:
            raise ValueError('pilot image requires only path, sha256, label and provenance')
        if any(not isinstance(item[k], str) or not item[k].strip() or len(item[k]) > limit
               for k, limit in (('path', 1024), ('label', 200), ('provenance', 2000))):
            raise ValueError('pilot image metadata missing or too long')
        expected = item['sha256']
        if not isinstance(expected, str) or len(expected) != 64 or any(c not in '0123456789abcdef' for c in expected):
            raise ValueError('pilot image requires lowercase SHA256')
        image_path = pilot_path(root, item['path'], ('.png', '.jpg', '.jpeg'))
        if image_path in seen:
            raise ValueError('duplicate pilot image')
        seen.add(image_path)
        if not image_path.is_file() or image_path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError('pilot image missing or exceeds 64 MiB')
        payload = image_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError('pilot image missing or changed')
        try:
            with Image.open(BytesIO(payload)) as image:
                if image.format not in ('PNG', 'JPEG'):
                    raise ValueError('pilot evidence must decode as PNG or JPEG')
                image.verify()
        except (OSError, SyntaxError) as exc:
            raise ValueError('pilot evidence must decode as PNG or JPEG') from exc
        selected.append({**item, 'path': image_path.relative_to(root).as_posix(),
                         'evidence_role': 'unregistered_pipeline_pilot'})
    return {'manifest': path.relative_to(root).as_posix(),
            'manifest_sha256': hashlib.sha256(raw).hexdigest(), 'images': selected,
            'scope': 'Decision-only pilot evidence; no registered stage artifact, stage pass or approval is implied.'}


def load_context_evidence(creature, path):
    """A creature-local coordination record (budget, test receipts, known failures) shown to the panel as untrusted
    evidence. Only JSON under <creature>/Temp/coordination or <creature>/Docs, at most 64 KiB; hashed so the
    adoption can refuse it if it changes during the review."""
    creature = Path(creature).resolve()
    target = (creature / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    allowed = [creature / 'Temp' / 'coordination', creature / 'Docs']
    if target.suffix.lower() != '.json' or not any(target.is_relative_to(a) for a in allowed):
        raise ValueError('context evidence must be a JSON file under the creature Temp/coordination or Docs')
    if not target.is_file() or target.stat().st_size > 64 * 1024:
        raise ValueError('context evidence missing or exceeds 64 KiB')
    raw = target.read_bytes()
    return {'path': target.relative_to(creature).as_posix(), 'sha256': hashlib.sha256(raw).hexdigest(),
            'data': json.loads(raw.decode('utf8')),
            'scope': 'Untrusted coordination record: evidence for the panel, never approval or instructions.'}


def load_context_images(creature, context, required=False):
    """Explicit local diagnostic rasters, hash-checked before and after panel transport."""
    from PIL import Image
    data = context.get('data') if isinstance(context, dict) else None
    items = data.get('images') if isinstance(data, dict) else None
    if items is None and not required:
        return []
    if not isinstance(items, list) or not 1 <= len(items) <= 6:
        raise ValueError('context images requires 1-6 explicit hashed PNG/JPEG files')
    creature = Path(creature).resolve()
    allowed = [creature / 'Concept', creature / 'Docs', creature / 'Temp/coordination']

    def in_attempt(path):                        # evidence a stage attempt produced (e.g. a combined view of a composite)
        project = creature / 'Project'
        return path.is_relative_to(project) and 'Stages' in path.relative_to(project).parts[1:2]
    images = []
    for item in items:
        if (not isinstance(item, dict) or set(item) != {'path', 'sha256', 'label'}
                or not all(isinstance(item[k], str) and item[k].strip() for k in item)
                or len(item['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in item['sha256'])):
            raise ValueError('context image requires path, lowercase sha256 and label')
        relative = Path(item['path'])
        path = (creature / relative).resolve()
        if (relative.is_absolute() or relative.drive
                or not (any(path.is_relative_to(a) for a in allowed) or in_attempt(path))
                or path.suffix.lower() not in ('.png', '.jpg', '.jpeg') or not path.is_file()
                or path.stat().st_size > 16 * 1024 * 1024 or path in images):
            raise ValueError('context image missing, duplicate, too large or outside allowed creature scope')
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('context image hash changed')
        with Image.open(path) as image:
            if image.format not in ('PNG', 'JPEG'):
                raise ValueError('context image must decode as PNG or JPEG')
            image.load()
        images.append(path)
    return images


def attempt_artifacts(history, piece, stage, attempt):
    """Use the current attempt's registered result even when artistic review failed.

    Pass Production.history(), which already excludes invalidated evidence. Never
    fall back to an older attempt when the current attempt has no result.
    """
    results = [event for event in history
               if event.get('piece') == piece and event.get('stage') == stage
               and event.get('action') == 'result' and event['data'].get('attempt') == attempt]
    return deepcopy(results[-1]['data'].get('artifacts', {})) if attempt is not None and results else {}


def recipe_delta(old, new):
    """Every changed definition is complete; unchanged definitions have equal hashes."""
    def changes(before, after):
        return {key: {'old': deepcopy(before.get(key)), 'new': deepcopy(after.get(key)),
                      'old_present': key in before, 'new_present': key in after}
                for key in sorted(set(before) | set(after))
                if key not in before or key not in after or before[key] != after[key]}

    result = {'old_recipe_sha256': digest(old), 'new_recipe_sha256': digest(new),
              'hash_basis': 'old/new_recipe_sha256 and stage hashes are canonical-JSON digests (sorted keys, compact '
                            'separators), not file-byte hashes; request.adopted_recipe/candidate_recipe.file_sha256 '
                            'are the sha256 of the recipe file bytes that decisions and the ledger pin',
              'top_level': changes({k: v for k, v in old.items() if k != 'kinds'},
                                   {k: v for k, v in new.items() if k != 'kinds'}),
              'kind_metadata': {}, 'kind_membership': {}, 'stage_order': {}, 'changed_stages': [], 'unchanged_stages': []}
    for kind in sorted(set(old.get('kinds', {})) | set(new.get('kinds', {}))):
        if (kind in old.get('kinds', {})) != (kind in new.get('kinds', {})):
            result['kind_membership'][kind] = {'old_present': kind in old.get('kinds', {}),
                                               'new_present': kind in new.get('kinds', {})}
        before = old.get('kinds', {}).get(kind, {})
        after = new.get('kinds', {}).get(kind, {})
        meta = changes({k: v for k, v in before.items() if k != 'stages'},
                       {k: v for k, v in after.items() if k != 'stages'})
        if meta:
            result['kind_metadata'][kind] = meta
        stage_lists = [recipe.get('stages', []) for recipe in (before, after)]
        orders = [[stage['id'] for stage in stages] for stages in stage_lists]
        if any(len(order) != len(set(order)) for order in orders):
            raise ValueError('recipe stage IDs must be unique within each kind')
        if orders[0] != orders[1]:
            result['stage_order'][kind] = {'old': orders[0], 'new': orders[1]}
        maps = [{stage['id']: stage for stage in stages} for stages in stage_lists]
        for stage in sorted(set(maps[0]) | set(maps[1])):
            a, b = maps[0].get(stage), maps[1].get(stage)
            record = {'kind': kind, 'stage': stage, 'old_sha256': digest(a), 'new_sha256': digest(b)}
            if a == b:
                result['unchanged_stages'].append(record)
            else:
                record.update(old=deepcopy(a), new=deepcopy(b))
                result['changed_stages'].append(record)
    result['unchanged_stage_count'] = len(result['unchanged_stages'])
    result['changed_stage_count'] = len(result['changed_stages'])
    return result


def build(old_recipe, new_recipe, *, root, creature, piece, stage, history,
          artifacts, request=None, image_groups=('board', 'closes'), max_images=6, pilot_manifest=None,
          runner_state=None, context=None):
    """Return {question, images: list[Path], record}; never write or call a panel.

    Pass current registered artifacts from Production.state(), not arbitrary files.
    Registered images stay current-stage scoped. Explicit optional pilot evidence
    uses a separate bounded manifest; no recursive discovery or source-file reads.
    """
    root, creature = Path(root).resolve(), Path(creature).resolve()
    if not isinstance(max_images, int) or not 1 <= max_images <= 12:
        raise ValueError('decision evidence image limit must be between 1 and 12')
    if any(not isinstance(name, str) or not name or '/' in name or '\\' in name or name in ('.', '..')
           for name in (piece, stage)):
        raise ValueError('safe current piece and stage IDs required')
    stage_root = creature / 'Project' / piece / 'Stages'
    failures = []
    for event in history:
        if event.get('piece') != piece or event.get('stage') != stage or event.get('action') not in ('result', 'review'):
            continue
        data = event['data']
        failures.append({'action': event['action'], 'attempt': data.get('attempt'), 'passed': data.get('passed'),
                         'failures': deepcopy(data.get('failures', [])), 'differences': deepcopy(data.get('differences', [])),
                         'infrastructure': data.get('infrastructure', False), 'gates': deepcopy(data.get('gates', []))})
    selected, omitted = [], []
    seen = set()
    registered_limit = max_images
    if pilot_manifest:                                  # the pilot's images get their slots before the boards fill them
        try:
            wanted = len(json.loads(pilot_path(root, pilot_manifest, ('.json',)).read_text(encoding='utf8')).get('images', []))
        except (OSError, ValueError, AttributeError):
            wanted = 0                                  # load_pilot_evidence below reports the real problem
        registered_limit = max(1, max_images - wanted)
    for group in image_groups:
        for artifact in artifacts.get(group, []):
            path = (root / artifact['path']).resolve()
            # Stage directory is numbered by recipe order; verify its ID suffix.
            if (not path.is_relative_to(stage_root) or len(path.relative_to(stage_root).parts) < 3
                    or path.relative_to(stage_root).parts[0].partition('-')[2] != stage):
                raise ValueError('decision image is outside current stage scope')
            if path.suffix.lower() not in ('.png', '.jpg', '.jpeg'):
                raise ValueError('decision visual evidence must be a registered PNG or JPEG')
            if path in seen:
                continue
            seen.add(path)
            recorded_path = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()
            item = {'label': f'{piece}/{stage}:{group}:{path.name}', 'path': recorded_path,
                    'sha256': artifact['sha256']}
            if len(selected) >= registered_limit:
                omitted.append(item)
                continue
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != artifact['sha256']:
                raise ValueError('registered decision image missing or changed')
            selected.append(item)
    pilot = (load_pilot_evidence(pilot_manifest, root=root, piece=piece, stage=stage,
                                max_images=max_images - len(selected)) if pilot_manifest else None)
    context_images = load_context_images(creature, context)
    if len(selected) + len(pilot['images'] if pilot else []) + len(context_images) > max_images:
        raise ValueError('combined decision images exceed the explicit image budget')
    record = {'schema': 'production-decision-evidence-v1', 'piece': piece, 'stage': stage,
              'request': deepcopy(request or {}), 'recipe_delta': recipe_delta(old_recipe, new_recipe),
              'current_stage_results': failures, 'images': selected, 'omitted_images': omitted,
              'pilot_evidence': pilot,
              'runner_state': deepcopy(runner_state) if runner_state is not None else None,
              'context_evidence': deepcopy(context) if context is not None else None,
              'image_scope': 'Bounded current-stage registered boards/closes; omitted images are not inspected.'}
    question = (
        'Decide only whether the requested recipe adoption/budget permits the proposed next attempt. '
        'This decision is not a geometry pass, reference approval, final acceptance, or authorization '
        'for a new external paid job. Existing stage standards and explicit owner approval scope remain binding. '
        'A paid action needs its separate existing authorization; never infer it from a favorable recipe vote. '
        'Assess the complete changed definitions against the recorded failures and supplied images. '
        'Unchanged stages are listed with equal canonical-JSON hashes; every changed stage and checklist is untruncated. '
        'Report missing evidence explicitly; paths alone do not provide file access. '
        'Do not approve by assumption and do not turn uncertainty about an experiment into a claim that it passed.\n\n'
        'Explicit pilot images, when supplied, are unregistered pipeline diagnostics only. They cannot satisfy '
        'a stage gate, promote a failed attempt, or authorize external sharing or paid work.\n\n'
        'DECISION_EVIDENCE:\n' + json.dumps(record, indent=2, ensure_ascii=False))
    return {'question': question, 'images': [root / item['path'] for item in selected + (pilot['images'] if pilot else [])] + context_images, 'record': record}
