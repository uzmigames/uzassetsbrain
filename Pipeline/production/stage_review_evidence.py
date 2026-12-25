"""Fail-closed stage verdicts and hash-bound report excerpts for review prompts."""
import hashlib
import json
import math
from pathlib import Path


class EvidenceError(ValueError):
    pass


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def _constant(value):
    raise EvidenceError(f'non-finite JSON value: {value}')


def _float(value):
    number = float(value)
    if not math.isfinite(number):
        raise EvidenceError(f'non-finite JSON value: {value}')
    return number


def _decode(text):
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_constant,
                          parse_float=_float)
    except (TypeError, json.JSONDecodeError) as exc:
        raise EvidenceError(f'invalid JSON: {exc}') from exc


def _nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def _specific(value):
    # Structural guard only; reviewers remain responsible for semantic evidence.
    return (_nonblank(value)
            and value.strip().lower().rstrip('.') not in {
                'pass', 'ok', 'good', 'looks good', 'no differences',
                'all checklist items have been checked',
                'everything looks good in the images',
                'all items pass with no differences',
            })


def parse_stage_verdict(text, checklist, image_ids):
    """Require one verdict object; PASS checks cite 1-based checklist/image IDs."""
    if not isinstance(text, str):
        raise EvidenceError('verdict must be JSON text')
    text = text.strip()
    if text.startswith('```'):
        lines = text.splitlines()
        if lines[0] not in ('```', '```json') or lines[-1] != '```':
            raise EvidenceError('invalid JSON fence')
        text = '\n'.join(lines[1:-1])
    verdict = _decode(text)
    if not isinstance(verdict, dict) or type(verdict.get('pass')) is not bool:
        raise EvidenceError('pass must be a JSON boolean')
    differences = verdict.get('differences')
    if not isinstance(differences, list) or any(not _nonblank(x) for x in differences):
        raise EvidenceError('differences must be concrete nonblank strings')
    if not verdict['pass']:
        if not differences:
            raise EvidenceError('FAIL requires concrete differences')
        return verdict
    if differences:
        raise EvidenceError('PASS requires empty differences')
    if not checklist or not image_ids or any(type(i) is not int or i < 1 for i in image_ids):
        raise EvidenceError('PASS requires checklist and positive integer image IDs')
    checks = verdict.get('checks')
    if not isinstance(checks, list) or len(checks) != len(checklist):
        raise EvidenceError('PASS requires every checklist item exactly once')
    seen = set()
    cited_images = set()
    for check in checks:
        if not isinstance(check, dict):
            raise EvidenceError('check must be an object')
        item = check.get('item')
        if type(item) is not int or item not in range(1, len(checklist) + 1) or item in seen:
            raise EvidenceError('invalid or duplicate checklist item')
        seen.add(item)
        refs = check.get('images')
        if (not isinstance(refs, list) or not refs
                or any(type(i) is not int or i not in image_ids for i in refs)
                or len(set(refs)) != len(refs)):
            raise EvidenceError('check images must cite supplied image IDs once')
        if not _specific(check.get('observation')):
            raise EvidenceError('check requires a specific visible observation')
        cited_images.update(refs)
    if cited_images != set(image_ids):
        raise EvidenceError('PASS must inspect every supplied image')
    return verdict


def _read_registered(root, record):
    if not isinstance(record, dict) or not isinstance(record.get('path'), str):
        raise EvidenceError('invalid artifact record')
    root = Path(root).resolve()
    relative = Path(record['path'])
    path = (root / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(root):
        raise EvidenceError(f'artifact path escapes root: {relative}')
    digest = record.get('sha256')
    if not isinstance(digest, str) or len(digest) != 64:
        raise EvidenceError('invalid registered sha256')
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise EvidenceError(f'missing/unreadable artifact: {relative}') from exc
    if hashlib.sha256(data).hexdigest() != digest:
        raise EvidenceError(f'artifact hash mismatch: {relative}')
    return data


def verify_report_artifacts(root, records):
    """Call again after panel execution, before recording its verdict."""
    for record in records:
        _read_registered(root, record)


def _select(value, parts, prefix=''):
    if not parts:
        return {prefix: value}
    part, *rest = parts
    if part == '*':
        if not isinstance(value, (dict, list)) or not value:
            raise EvidenceError(f'missing required evidence: {prefix}.*')
        children = value.items() if isinstance(value, dict) else enumerate(value)
    elif isinstance(value, dict) and part in value:
        children = [(part, value[part])]
    elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
        children = [(part, value[int(part)])]
    else:
        raise EvidenceError(f'missing required evidence: {prefix}.{part}')
    result = {}
    for key, child in children:
        result.update(_select(child, rest, f'{prefix}.{key}'.lstrip('.')))
    return result


def collect_report_evidence(root, records, selections):
    """Select required dotted fields from registered reports (wildcard supported).

    selections: {registered_path: {selector: type_name}}. Types are number,
    integer, boolean, string, or any. Use *. indexes for typed array values.
    Returned artifacts must be rechecked after the panel; reports belong in text.
    """
    validators = {
        'number': lambda v: type(v) is int or (type(v) is float and math.isfinite(v)),
        'integer': lambda v: type(v) is int,
        'boolean': lambda v: type(v) is bool,
        'string': lambda v: isinstance(v, str) and bool(v.strip()),
        'any': lambda v: v is not None,
    }
    indexed = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get('path'), str):
            raise EvidenceError('invalid artifact record')
        if record['path'] in indexed:
            raise EvidenceError('duplicate registered report path')
        indexed[record['path']] = record
    result = {'artifacts': [], 'reports': []}
    for path, selectors in selections.items():
        if path not in indexed or not isinstance(selectors, dict) or not selectors:
            raise EvidenceError(f'report not registered or no required fields: {path}')
        record = indexed[path]
        data = _decode(_read_registered(root, record).decode('utf-8-sig'))
        fields = {}
        for selector, kind in selectors.items():
            if not isinstance(selector, str) or not selector or kind not in validators:
                raise EvidenceError('invalid report selector/type')
            selected = _select(data, selector.split('.'))
            if any(not validators[kind](value) for value in selected.values()):
                raise EvidenceError(f'invalid evidence type for {selector}: expected {kind}')
            fields.update(selected)
        identity = {'path': path, 'sha256': record['sha256']}
        result['artifacts'].append(identity)
        result['reports'].append(dict(identity, fields=fields))
    return result
