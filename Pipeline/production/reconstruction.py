"""Scoped head reconstruction and explicit panel block resumption; no asset acceptance."""
import json
import re
from copy import deepcopy
from datetime import timedelta

try:
    from Pipeline.production import resume_block, reference_gate
except ModuleNotFoundError:
    import resume_block
    import reference_gate


def budget_decisions(events, piece, stage, time_box_h):
    for event in events:
        if event['action'] != 'panel_resume_block':
            yield from resume_block.budget_decisions([event], piece, stage, time_box_h)
        elif [piece, stage] in event['data']['stages']:
            data = event['data']
            end = min(resume_block.utc(data['deadline_utc']), resume_block.utc(data['started_utc']) +
                      timedelta(hours=min(time_box_h, data['stage_time_box_h'][f'{piece}/{stage}'])))
            yield dict(event, data={'by': 'panel', 'attempts': 1, 'hours': 0,
                                   'panel_resume_deadline': end.isoformat(), 'resume_block_id': data['id']})


def deadline_cap(events, piece, stage, time_box_h=None):
    """Routine hour grants cannot silently move an explicit panel stop."""
    grant = next((e for e in reversed(events) if e['action'] in ('owner_resume_block', 'panel_resume_block')
                  and [piece, stage] in e['data']['stages']), None)
    if not grant or grant['action'] != 'panel_resume_block':
        return None
    data = grant['data']
    end = resume_block.utc(data['deadline_utc'])
    if time_box_h is not None:
        end = min(end, resume_block.utc(data['started_utc']) + timedelta(
            hours=min(time_box_h, data['stage_time_box_h'][f'{piece}/{stage}'])))
    return end


try:
    from .writer_ownership import mutator
except ImportError:
    from writer_ownership import mutator


@mutator
def resume(p, started, deadline, stages, block_id, context_evidence, api):
    if not block_id or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', block_id):
        raise api.Invalid('panel block resumption requires an explicit unique --id')
    if any(e['action'] in ('owner_resume_block', 'panel_resume_block') and e['data']['id'] == block_id
           for e in p.events):
        raise api.Blocked('block resumption ID already registered')
    start, end = resume_block.utc(started), resume_block.utc(deadline)
    if not start <= api.now() < end or not timedelta(0) < end - start <= timedelta(hours=3):
        raise api.Invalid('block requires started <= now < deadline and at most 3 hours')
    selected = [s.split('/') for s in stages]
    if not selected or len({tuple(s) for s in selected}) != len(selected) or any(
            len(s) != 2 or tuple(s) not in set(p.order()) for s in selected):
        raise api.Invalid('block requires distinct existing PIECE/STAGE entries')
    if not context_evidence:
        raise api.Blocked('panel resumption requires --context-evidence with original blocker history')
    context = api.load_context_evidence(p.creature, context_evidence)
    images = api.load_context_images(p.creature, context, required=True)
    blocker = context['data'].get('blocker', {}) if isinstance(context['data'], dict) else {}
    if (not isinstance(blocker, dict) or not isinstance(blocker.get('id'), str) or not blocker['id'].strip()
            or type(blocker.get('methods_spent')) is not int or blocker['methods_spent'] < 0
            or not all(isinstance(blocker.get(k), str) and blocker[k].strip()
                       for k in ('first_failure_utc', 'diagnosis', 'changed_input', 'stop_condition'))):
        raise api.Invalid('blocker requires id, first_failure_utc, methods_spent, diagnosis, changed_input, stop_condition')
    if resume_block.utc(blocker['first_failure_utc']) > start:
        raise api.Invalid('original blocker first failure cannot follow the resumption start')
    previous = [e['data'] for e in p.events if e['action'] == 'panel_resume_block'
                and e['data']['blocker']['id'] == blocker['id']]
    if previous:
        prior = previous[-1]['blocker']
        if (resume_block.utc(prior['first_failure_utc']) != resume_block.utc(blocker['first_failure_utc'])
                or blocker['methods_spent'] < prior['methods_spent']):
            raise api.Blocked('same blocker must retain original failure time and spent methods')
        if blocker['changed_input'] == prior['changed_input']:
            raise api.Blocked('another resumption requires a newly diagnosed changed input')

    def inspect():
        p.guard_recipe()
        p.require_references()
        if p.changed_artifacts():
            raise api.Blocked('registered artifacts changed; resolve integrity before resumption')
        return {f'{a}/{b}': {k: p.state(a, b)[k] for k in ('attempts_used', 'attempts_max', 'started', 'deadline')}
                for a, b in selected}

    before = inspect()
    request = {'id': block_id, 'started_utc': start.isoformat(), 'deadline_utc': end.isoformat(),
               'stages': selected, 'attempts_per_stage': 1, 'spent_stage_budgets': before,
               'blocker': blocker, 'scope': 'Explicit bounded resumption of this SAME blocker; no budget history reset.'}
    question = ('Decide this bounded resumption of expired stage/cumulative budgets. Review original failure, spent '
                'methods, changed construction, evidence and stop condition. One extra attempt per named stage, '
                'each capped by its stricter stage box and the fixed deadline. No assets pass, no prerequisite '
                'is waived, and original spent counts remain. Refuse missing evidence.\n' + json.dumps(request) +
                '\nContext evidence:\n' + json.dumps(context))
    passed, votes, differences, out, first = p.panel_decision(
        'character', 'resume_block', question, images, 'resume-block',
        evidence_record={'request': request, 'context': context}, require_unanimous=True)
    if not passed:
        return 'DECISION REFUSED: ' + '; '.join(differences)
    if api.now() >= end:
        raise api.Blocked('resumption deadline expired during panel review')
    if (api.load_context_evidence(p.creature, context_evidence) != context
            or api.load_context_images(p.creature, context, required=True) != images or inspect() != before):
        raise api.Blocked('resumption evidence or budgets changed during panel review')
    p.append('panel_resume_block', by='panel', **request,
             stage_time_box_h={f'{a}/{b}': p.stage_def(a, b)['time_box_h'] for a, b in selected},
             context_evidence=context, verdicts=votes, first_round=first, dir=api.rel(out))
    return f'BLOCK RESUMED BY PANEL {block_id}: fixed hard stop {end.isoformat()}; spent counts retained'


def prepare(p, package, piece, api):
    """Permit only a versioned head/neck reference replacement and explicit attachment dependencies."""
    target = next((x for x in p.pieces if x['id'] == piece), None)
    if not target or target['kind'] != 'anatomy_part' or 'head' not in piece.lower():
        raise api.Invalid('scoped reconstruction currently supports only an existing head anatomy_part')
    if p.changed_artifacts():
        raise api.Blocked('registered artifacts changed; scoped reconstruction cannot bless changed inputs')
    prior = next((e for e in reversed(p.events) if e['action'] == 'references' and e['data'].get('passed')), None)
    if prior is None:
        raise api.Blocked('scoped reconstruction requires a previous registered passing reference package')
    for path, expected in prior['data']['hashes'].items():
        if api.sha256(p.creature / path) != expected:
            raise api.Blocked('previous reference package must remain byte-identical')
    old = reference_gate.validate(p.creature, prior['data']['manifest'], p.creature / p.refs['canonical'],
                                  p.pieces, **p.reference_details())
    if old['hashes'] != prior['data']['hashes']:
        raise api.Blocked('previous reference validation differs from registered evidence')
    if old['manifest'] == package['manifest'] or old['package']['contract'] == package['package']['contract']:
        raise api.Invalid('reconstruction requires new versioned manifest AND contract paths')
    before, after = deepcopy(old['package']), deepcopy(package['package'])
    for data in (before, after):
        data.pop('contract')
        data.pop('anatomy')
        data['details'] = {k: v for k, v in data['details'].items()
                           if not (k == 'face' or k.startswith(('face_', 'hair_')))}
    if before != after:
        raise api.Invalid('scoped reconstruction may change only anatomy, face/hair details and contract path')
    before, after = deepcopy(old['contract']), deepcopy(package['contract'])
    addenda = after.get('source_reconstructions', {})
    spec = addenda.get(piece)
    if not isinstance(spec, dict) or spec.get('reference_scope') != 'head_neck':
        raise api.Invalid('contract requires source_reconstructions[piece].reference_scope = head_neck')
    if not isinstance(spec.get('construction'), str) or not spec['construction'].strip():
        raise api.Invalid('scoped construction addendum requires construction text')
    if after.get('texture_sets', {}).get(piece) != target['texture_sets']:
        raise api.Invalid('contract texture sets must match the already registered piece texture sets')
    dependencies = spec.get('dependent_stages', [])
    if not isinstance(dependencies, list):
        raise api.Invalid('dependent_stages must be a list of [piece, stage] pairs')
    affected = [(piece, s['id']) for s in p.stages(piece)]
    for pair in dependencies:
        if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) for x in pair)
                or tuple(pair) not in set(p.order()) or pair[0] == piece):
            raise api.Invalid('invalid reconstruction attachment dependency')
        ids = [s['id'] for s in p.stages(pair[0])]
        if pair[1] != 'fit':
            raise api.Invalid('attachment dependencies start at fit; unrelated sources remain immutable')
        affected.extend((pair[0], s) for s in ids[ids.index('fit'):])
    for data in (before, after):
        for key in ('piece_split', 'texture_sets', 'source_reconstructions'):
            group = data.get(key, {})
            if not isinstance(group, dict):
                raise api.Invalid(f'contract {key} must be an object')
            group.pop(piece, None)
            if not group:
                data.pop(key, None)
    if before != after:
        raise api.Invalid('contract changed outside the selected head addendum, split or texture sets')
    setting = p.assembled_config()
    if not setting:
        raise api.Invalid('scoped reconstruction requires the assembled-high checkpoint')
    affected.extend((setting[1], s['id']) for s in p.stages(setting[1]))
    return {'piece': piece, 'previous_reference_event': prior['hash'],
            'previous_hashes': prior['data']['hashes'], 'new_hashes': package['hashes'],
            'affected': [list(x) for x in dict.fromkeys(affected)],
            'scope': 'Modeling readiness only; referenced sources and assembly must pass new stage gates.'}


def invalidate(p, record):
    for piece, stage in record['affected']:
        if p.history(piece, stage):
            p.append('invalidated', piece, stage, by='panel', reconstruction=record,
                     reason=['scoped source reconstruction: new head construction or attachment dependency'])
