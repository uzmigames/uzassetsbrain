"""One verified owner grant across named stages; never accepts or invalidates work."""
from datetime import datetime, timedelta, timezone
import hashlib
import re


def quote_key(quote):
    return ' '.join(str(quote or '').split()).casefold()


def spent_quote(events, quote):
    key = quote_key(quote)
    return bool(key) and any(
        quote_key(e['data'].get('quote')) == key and
        (e['action'] == 'owner_resume_block' or
         (e['action'] == 'decision' and
          (e['data'].get('attempts', 0) or e['data'].get('hours', 0))))
        for e in events)


def budget_decisions(events, piece, stage, time_box_h):
    """Project a scoped grant into existing budget math without rewriting history."""
    for event in events:
        if event['action'] == 'decision' and (event['piece'], event['stage']) == (piece, stage):
            yield event
        elif event['action'] == 'owner_resume_block' and [piece, stage] in event['data']['stages']:
            data = event['data']
            stage_box = min(time_box_h, data['stage_time_box_h'][f'{piece}/{stage}'])
            deadline = min(utc(data['deadline_utc']), utc(data['started_utc']) + timedelta(hours=stage_box))
            yield dict(event, data={'by': 'owner', 'attempts': 1, 'hours': 0,
                                   'owner_resume_deadline': deadline.isoformat(),
                                   'resume_block_id': event['data']['id']})


def utc(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise ValueError('block timestamps must include UTC (+00:00 or Z)')
    return result.astimezone(timezone.utc)


try:
    from .writer_ownership import mutator
except ImportError:
    from writer_ownership import mutator


@mutator
def register(p, quote, started, deadline, stages, block_id, api):
    if not quote or not api.owner_said(quote):
        raise api.Blocked('block resumption requires verified verbatim owner words')
    if spent_quote(p.events, quote):
        raise api.Blocked('owner quote already funded a grant; cannot spend it again')
    start, end, current = utc(started), utc(deadline), api.now()
    if not start <= current < end or not timedelta(0) < end - start <= timedelta(hours=3):
        raise api.Invalid('block requires started <= now < deadline and a total window of at most 3 hours')
    selected = []
    known = set(p.order())
    for value in stages:
        parts = value.split('/')
        if len(parts) != 2 or tuple(parts) not in known:
            raise api.Invalid(f'unknown block stage: {value!r}; use an existing PIECE/STAGE')
        if parts in selected:
            raise api.Invalid(f'duplicate block stage: {value}')
        selected.append(parts)
    if not selected:
        raise api.Invalid('a block requires at least one explicit stage')
    block_id = block_id or hashlib.sha256(quote_key(quote).encode('utf8')).hexdigest()[:20]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', block_id):
        raise api.Invalid('block ID must be a short alphanumeric slug')
    if any(e['action'] == 'owner_resume_block' and e['data']['id'] == block_id for e in p.events):
        raise api.Blocked('block ID already registered')
    p.guard_recipe()
    p.require_references()
    if p.changed_artifacts():
        raise api.Blocked('registered artifacts changed; resolve integrity before resumption')
    p.append('owner_resume_block', by='owner', quote=quote, id=block_id,
             started_utc=start.isoformat(), deadline_utc=end.isoformat(), stages=selected,
             stage_time_box_h={f'{piece}/{stage}': p.stage_def(piece, stage)['time_box_h']
                               for piece, stage in selected},
             attempts_per_stage=1,
             note='One scoped grant; original history, stage order, gates and acceptance remain unchanged.')
    return f'BLOCK RESUMED {block_id}: {len(selected)} stages, one extra attempt each, hard stop {end.isoformat()}'
