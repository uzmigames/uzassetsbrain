"""Pinned equipment inputs across runner creatures; never grants target stage acceptance.

Sources remain read-only. Recursive validation takes stable ledger snapshots instead
of nested locks, so opposing registrations cannot deadlock. A changed source needs
explicit re-registration even if its old artifact bytes later return.
"""
import json
import re
from pathlib import Path


KINDS = {'garment', 'hard_part'}
NAME = re.compile(r'[A-Za-z0-9_-]+\Z')


def bindings(p):
    return {e['data']['name']: e for e in p.events if e['action'] == 'shared_equipment'}


def stale(p, binding):
    return any(e['action'] == 'shared_equipment_invalidated'
               and e['data'].get('binding_hash') == binding['hash'] for e in p.events)


def inside(path, folder, api):
    path, folder = Path(path).resolve(), Path(folder).resolve()
    if not path.is_relative_to(folder) or path == folder:
        raise api.Invalid(f'shared equipment path escapes allowed directory: {path}')
    return path


def load_source(creature, api):
    path = inside(api.ROOT / creature, api.ROOT, api)
    ledger = inside(path / 'Project/production.json', path, api)
    before = api.sha256(ledger)
    raw = json.loads(ledger.read_text(encoding='utf8'))
    api.Production.check_chain(raw)
    recipes = [e['data']['recipe'] for e in raw['events']
               if e['action'] in ('init', 'decision') and e['data'].get('recipe')]
    inside(api.ROOT / recipes[-1], api.ROOT, api)
    p = api.Production(str(path))
    if api.sha256(ledger) != before:
        raise api.Blocked('shared source ledger changed while loading; retry')
    return p, before


def snapshot(creature, piece, stage, api, trail=()):
    p, before = load_source(creature, api)
    key = str(p.creature)
    if key in trail:
        raise api.Invalid('shared equipment dependency cycle')
    trail = (*trail, key)
    p.guard_recipe()
    p.require_references()
    if p.kind(piece) not in KINDS:
        raise api.Invalid('shared source must be garment or hard_part equipment')
    for binding in bindings(p).values():
        check_binding(p, binding, api, trail)
    # A stale predecessor must not remain hidden by an old downstream PASS.
    stages = [s['id'] for s in p.stages(piece)]
    for earlier in stages[:stages.index(stage) + 1]:
        state = p.state(piece, earlier)
        if state['status'] != 'done' or state.get('owner_continued'):
            raise api.Blocked(f'shared source {piece}/{earlier} is not currently accepted; '
                              'owner continuation is excluded by this binding policy')
    p.require_assembled(piece, stage)
    state = p.state(piece, stage)
    artifacts = state['artifacts']
    if not artifacts or any(not files for files in artifacts.values()):
        raise api.Invalid('shared source has no complete registered artifacts')
    # Validate all registered source artifacts, including upstream inputs, without
    # mutating the source ledger or trusting an unbounded artifact path.
    checked = []
    for source_piece, source_stage in p.order():
        for files in p.state(source_piece, source_stage)['artifacts'].values():
            for entry in files:
                path = inside(api.ROOT / entry['path'], p.creature / 'Project', api)
                if not path.is_file() or api.sha256(path) != entry['sha256']:
                    raise api.Blocked(f'shared source artifact changed: {entry["path"]}')
                checked.append((path, entry["sha256"]))
    attempt_dir = inside(p.attempt_dir(piece, stage, state['attempt']), p.creature / 'Project', api)
    for files in artifacts.values():
        for entry in files:
            inside(api.ROOT / entry['path'], attempt_dir, api)
    accepted = [e['hash'] for e in p.history(piece, stage)
                if e['action'] in ('open', 'result', 'review', 'owner_continue')]
    result = {'creature': api.rel(p.creature), 'piece': piece, 'stage': stage,
              'attempt': state['attempt'], 'acceptance_events': accepted,
              'recipe_sha256': api.sha256(p.recipe_path), 'artifacts': artifacts}
    if any(not path.is_file() or api.sha256(path) != digest for path, digest in checked):
        raise api.Blocked('shared source artifact changed during validation; retry')
    if api.sha256(p.path) != before:
        raise api.Blocked('shared source ledger changed during validation; retry')
    return result


def check_binding(p, binding, api, trail):
    if stale(p, binding):
        raise api.Blocked('shared binding is stale; explicit share-equipment registration required')
    source = binding['data']['source']
    current = snapshot(source['creature'], source['piece'], source['stage'], api, trail)
    if current != source:
        raise api.Blocked('shared source attempt, acceptance, recipe or artifacts changed')


def invalidate_from(p, piece, stage, reason, name):
    order = p.order()
    affected = set(order[order.index((piece, stage)):])
    # Body lanes precede equipment in order(), although their rig/export may
    # depend on its assembly. Reuse the runner's assembled-checkpoint boundary.
    setting = p.assembled_config()
    if setting:
        config, assembly = setting
        ids = [s['id'] for s in p.stages(piece)]
        prerequisite = config['prerequisites'].get(p.kind(piece))
        if prerequisite and ids.index(stage) <= ids.index(prerequisite):
            for part in p.pieces:
                steps = [s['id'] for s in p.stages(part['id'])]
                start = p.checkpoint_downstream_start(part, config, assembly)
                affected.update((part['id'], step) for step in steps[start:])
    # Explicit shared placeholders can be consumed by another piece after its
    # own gates. Invalidate those consumers and their later stages as well.
    for part in p.pieces:
        steps = p.stages(part['id'])
        for index, definition in enumerate(steps):
            if '{shared:' + name + '.' in json.dumps(definition):
                affected.update((part['id'], step['id']) for step in steps[index:])
    for item, step in order:
        if (item, step) in affected and p.history(item, step):
            p.append('invalidated', item, step, reason=[reason])


def validate(p, api):
    """Invalidate once, retain every prior event and budget, return blocking reasons."""
    problems = []
    for name, binding in bindings(p).items():
        try:
            check_binding(p, binding, api, (str(p.creature),))
        except (api.Invalid, api.Blocked, OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
            reason = f'shared equipment {name}: {exc}'
            problems.append(reason)
            if not stale(p, binding):
                invalidate_from(p, binding['piece'], binding['stage'], reason, name)
                p.append('shared_equipment_invalidated', binding['piece'], binding['stage'],
                         name=name, binding_hash=binding['hash'], reason=reason)
    return problems


def require(p, api):
    problems = validate(p, api)
    if problems:
        raise api.Blocked('; '.join(problems))


try:
    from .writer_ownership import mutator
except ImportError:
    from writer_ownership import mutator


@mutator
def register(p, piece, stage, name, creature, source_piece, source_stage, api):
    if not NAME.fullmatch(name):
        raise api.Invalid('shared equipment name must contain letters, digits, _ or -')
    if p.kind(piece) not in KINDS:
        raise api.Invalid('shared target must be garment or hard_part equipment')
    p.stage_def(piece, stage)
    p.require_references()
    p.guard_recipe()
    if p.changed_artifacts():
        p.verify(quiet=True)
    if p.state(piece, stage)['status'] in ('open', 'awaiting_review'):
        raise api.Blocked('finish or invalidate the active target attempt before binding shared equipment')
    old = bindings(p).get(name)
    if old and (old['piece'], old['stage']) != (piece, stage):
        raise api.Invalid('shared name already belongs to another target stage')
    source = snapshot(creature, source_piece, source_stage, api, (str(p.creature),))
    if old and old['data']['source'] == source and not stale(p, old):
        return f'SHARED EQUIPMENT {name}: already registered'
    # Recheck the complete source snapshot immediately before committing. No
    # source lock is held while appending to the independently locked target.
    if snapshot(creature, source_piece, source_stage, api, (str(p.creature),)) != source:
        raise api.Blocked('shared source changed before registration; retry')
    invalidate_from(p, piece, stage, f'shared equipment {name} registered or replaced', name)
    p.append('shared_equipment', piece, stage, name=name, source=source)
    return f'SHARED EQUIPMENT {name}: {source["creature"]}/{source_piece}/{source_stage} a{source["attempt"]}'


def artifact(p, ref, piece, stage, api):
    name, dot, output = ref.partition('.')
    if not dot or not NAME.fullmatch(name) or not NAME.fullmatch(output):
        raise api.Invalid('shared input must be NAME.output')
    binding = bindings(p).get(name)
    if binding is None:
        raise api.Invalid(f'no registered shared equipment named {name}')
    stages = [s['id'] for s in p.stages(piece)]
    if piece == binding['piece'] and stages.index(stage) < stages.index(binding['stage']):
        raise api.Invalid('shared input cannot be consumed before its registered target stage')
    require(p, api)
    files = binding['data']['source']['artifacts'].get(output, [])
    if len(files) != 1:
        raise api.Invalid(f'shared output {name}.{output} must contain exactly one registered file')
    source_dir = api.ROOT / binding['data']['source']['creature']
    return inside(api.ROOT / files[0]['path'], source_dir / 'Project', api)
