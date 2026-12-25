"""Append equipment scope without rewriting existing stage evidence or approvals."""
import json
from pathlib import Path


try:
    from .writer_ownership import mutator
except ImportError:
    from writer_ownership import mutator


@mutator
def extend(production, recipe, pieces, refs, quote):
    # Imported lazily to share the CLI's module instance in both script and package mode.
    import sys
    run = sys.modules[production.__class__.__module__]
    p = production
    if not quote or not run.owner_said(quote):
        raise run.Blocked('equipment extension requires verified explicit owner words')
    p.guard_recipe()
    p.require_references()
    if p.changed_artifacts():
        raise run.Blocked('registered artifacts changed; resolve before equipment extension')
    path = (run.ROOT / recipe).resolve()
    if not path.is_relative_to(run.RECIPES.resolve()) or path.suffix != '.json':
        raise run.Invalid('equipment recipe must be JSON inside Pipeline/production/recipes')
    candidate_hash = run.sha256(path)
    candidate = json.loads(path.read_text(encoding='utf8'))
    old = p.snapshot()
    allowed = {'archetype', 'source', 'kinds', 'piece_order', 'required_refs', 'required_pieces',
               'assembly_kind', 'assembled_high_checkpoint', 'owner_pre_slice_sources', 'lanes'}
    if {k: v for k, v in old.items() if k not in allowed} != {k: v for k, v in candidate.items() if k not in allowed}:
        raise run.Invalid('equipment extension cannot change existing production policy')
    if any(candidate.get('kinds', {}).get(k) != v for k, v in old['kinds'].items()):
        raise run.Invalid('equipment extension must preserve every existing kind and stage')
    if old.get('assembly_kind') and candidate.get('assembly_kind') != old['assembly_kind']:
        raise run.Invalid('existing assembly kind must be preserved')
    for key in ('required_refs', 'piece_order'):
        if not set(old.get(key, [])) <= set(candidate.get(key, [])):
            raise run.Invalid(f'equipment extension cannot remove {key}')
    for kind, names in old.get('required_pieces', {}).items():
        if not set(names) <= set(candidate.get('required_pieces', {}).get(kind, [])):
            raise run.Invalid('equipment extension cannot remove required pieces')
    old_lanes, lanes = old.get('lanes', {}), candidate.get('lanes', {})
    if {k: v for k, v in old_lanes.items() if k != 'requires'} != {k: v for k, v in lanes.items() if k != 'requires'}:
        raise run.Invalid('existing lane policy must be preserved')
    if any(lanes.get('requires', {}).get(k) != v for k, v in old_lanes.get('requires', {}).items()):
        raise run.Invalid('existing lane dependencies must be preserved')
    parsed = [dict(part) for part in p.pieces]
    ids = {part['id'].lower() for part in parsed}
    sets = {s for part in parsed for s in part['texture_sets']}
    added = []
    for value in pieces:
        fields = value.split(':')
        if len(fields) != 3:
            raise run.Invalid('equipment piece requires ID:KIND:SET1,SET2')
        pid, kind, names = fields
        texture_sets = names.split(',')
        if not run.SAFE_ID.fullmatch(pid) or pid.lower() in ids or kind not in ('garment', 'hard_part'):
            raise run.Invalid('equipment requires a unique safe ID and garment/hard_part kind')
        if kind not in candidate.get('kinds', {}):
            raise run.Invalid('equipment kind missing from candidate recipe')
        stages = candidate['kinds'][kind].get('stages', [])
        if not stages or stages[0].get('id') not in ('source', 'high'):
            raise run.Invalid('equipment must begin with a separate source/high stage')
        if (not all(run.SAFE_ID.fullmatch(s) for s in texture_sets) or len(set(texture_sets)) != len(texture_sets)
                or sets & set(texture_sets)):
            raise run.Invalid('equipment texture sets must be distinct safe names')
        part = {'id': pid, 'kind': kind, 'texture_sets': texture_sets}
        added.append(part)
        parsed.append(part)
        ids.add(pid.lower())
        sets.update(texture_sets)
    if not added:
        raise run.Invalid('at least one equipment piece required')
    assembly = candidate.get('assembly_kind')
    if not assembly or not candidate.get('assembled_high_checkpoint'):
        raise run.Invalid('equipment extension requires an assembled-high checkpoint')
    if not old.get('assembly_kind'):
        if 'assembly' in ids:
            raise run.Invalid('Assembly ID already used')
        parsed.append({'id': 'Assembly', 'kind': assembly, 'texture_sets': []})
    new_refs = dict(p.refs)
    for item in refs:
        name, sep, value = item.partition('=')
        target = (p.creature / value).resolve()
        if (not sep or not run.SAFE_ID.fullmatch(name) or name in new_refs
                or not target.is_relative_to(p.creature / 'Concept') or not target.is_file()):
            raise run.Invalid('new references require unique safe names and files inside Concept/')
        new_refs[name] = str(target.relative_to(p.creature)).replace('\\', '/')
    if not set(candidate.get('required_refs', [])) <= set(new_refs):
        raise run.Invalid('candidate recipe has missing required references')
    na = p.events[0]['data'].get('not_applicable', {})          # init's reasoned exemptions, as recipe adoption reads them
    for kind, names in candidate.get('required_pieces', {}).items():
        for name in names:
            if not any(part['kind'] == kind and name in part['id'].lower() for part in parsed) and len(na.get(name, '').strip()) < 8:
                raise run.Invalid(f'candidate requires missing equipment: {kind}/{name}')
    sources = candidate.get('owner_pre_slice_sources', {})
    if any(sources.get(kind) != stage for kind, stage in old.get('owner_pre_slice_sources', {}).items()):
        raise run.Invalid('existing pre-slice authorization must be preserved')
    for kind, stage in sources.items():
        if old.get('owner_pre_slice_sources', {}).get(kind) == stage:
            continue
        definitions = candidate.get('kinds', {}).get(kind, {}).get('stages', [])
        if kind not in ('garment', 'hard_part') or not definitions or stage not in ('source', 'high') or definitions[0]['id'] != stage:
            raise run.Invalid('pre-slice equipment authorization permits source/high only')
    original = p.recipe, p.pieces, p.refs
    try:
        p.recipe, p.pieces, p.refs = candidate, parsed, new_refs
        p.extending_equipment = True
        p.assembled_config()
    finally:
        p.recipe, p.pieces, p.refs = original
        p.extending_equipment = False
    previous = next(e['data'] for e in reversed(p.events) if e['action'] == 'references' and e['data'].get('passed'))
    if run.sha256(path) != candidate_hash:
        raise run.Blocked('equipment recipe changed during validation')
    p.append('decision', by='owner', quote=quote, attempts=0, hours=0,
             recipe=run.rel(path), recipe_sha256=candidate_hash, recipe_snapshot=candidate,
             equipment_extension={'pieces': parsed, 'refs': new_refs,
                                  'refs_sha256': {k: run.sha256(p.creature / v) for k, v in new_refs.items()},
                                  'added_ids': [part['id'] for part in added],
                                  # a checkpoint introduced here gates only the added equipment
                                  'scoped_checkpoint': not old.get('assembled_high_checkpoint'),
                                  'previous_references': previous})
    return 'EQUIPMENT SCOPE EXTENDED: existing evidence retained; register expanded references before any generation'


def additive_references(production, package, previous):
    """Only a new manifest adding equipment may retain the unchanged body evidence."""
    extensions = [e for e in production.events if e['action'] == 'decision' and e['data'].get('equipment_extension')]
    if not extensions:
        return False
    extension = extensions[-1]['data']['equipment_extension']
    if extension['previous_references']['hashes'] != previous['hashes']:
        return False
    old_path = production.creature / previous['manifest']
    try:
        import sys
        run = sys.modules[production.__class__.__module__]
        if any(run.sha256(production.creature / name) != sha for name, sha in previous['hashes'].items()):
            return False
        old = json.loads(old_path.read_text(encoding='utf8'))
        new = package['package']
        if {k: v for k, v in old.items() if k != 'pieces'} != {k: v for k, v in new.items() if k != 'pieces'}:
            return False
        if any(new.get('pieces', {}).get(k) != v for k, v in old.get('pieces', {}).items()):
            return False
        return set(new.get('pieces', {})) - set(old.get('pieces', {})) == set(extension['added_ids'])
    except (OSError, ValueError, KeyError):
        return False
