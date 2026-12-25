"""Occurrence register: one current state per piece, shared by every session and model.

Without it one session fixes a hand while another shows the work without the fix.

Each creature keeps an append-only log Creatures/<Family>/<Name>/Docs/occurrences.jsonl (never in Temp/). An occurrence
is a correction or open problem on a piece: who opened it, the owner's words, every in-progress candidate (path +
sha256), and its resolution (the integrated file, never a Temp path).

  python Pipeline/production/occurrences.py open CREATURE --piece P --title T [--owner-quote Q] [--by SESSION]
  python Pipeline/production/occurrences.py wip CREATURE --id OCC-0001 --path FILE [--path FILE ...] --note N [--by S]
  python Pipeline/production/occurrences.py resolve CREATURE --id OCC-0001 --result FILE [...] --note N [--by S]
  python Pipeline/production/occurrences.py show CREATURE [--piece P] [--all]
  python Pipeline/production/occurrences.py current CREATURE --piece P
  python Pipeline/production/occurrences.py hook        (SessionStart/UserPromptSubmit: open items of every creature)

`current` answers "which file shows this piece now": the newest candidate of its open occurrences (checked against its
recorded hash), else its resolved result, else the runner's registered artifacts (run.py status). Before rendering,
showing or reviewing a piece, every session runs `current` for it.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
LOG = 'Docs/occurrences.jsonl'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def creature_dir(value):
    path = (ROOT / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
    if not (path / 'Docs').is_dir() or not path.is_relative_to(ROOT / 'Creatures'):
        raise SystemExit(f'not a creature folder with Docs/: {value}')
    return path


def events(creature):
    log = creature / LOG
    return [json.loads(line) for line in log.read_text(encoding='utf8').splitlines() if line.strip()] if log.exists() else []


def append(creature, event):
    event = {'utc': now(), **event}
    with (creature / LOG).open('a', encoding='utf8') as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + '\n')
    return event


def state(creature):
    items = {}
    for e in events(creature):
        item = items.setdefault(e['id'], {'id': e['id'], 'candidates': [], 'results': []})
        if e['action'] == 'open':
            item.update(piece=e['piece'], title=e['title'], owner_quote=e.get('owner_quote'), opened=e['utc'],
                        by=e.get('by'), status='open')
        elif e['action'] == 'wip':
            item['candidates'].append(e)
            item['status'] = 'in_progress'
        elif e['action'] == 'resolve':
            item['results'] = e['files']
            item['status'] = 'resolved'
            item['resolved'] = e['utc']
            item['resolution'] = e.get('note')
    return items


def files_record(creature, paths, allow_temp):
    out = []
    for value in paths:
        path = (ROOT / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
        if not path.is_file():
            raise SystemExit(f'missing file: {value}')
        if not path.is_relative_to(ROOT):
            raise SystemExit(f'file outside the project: {value}')
        if not allow_temp and (creature / 'Temp') in path.parents:
            raise SystemExit(f'a resolution is the integrated file, never Temp/: {value}')
        out.append({'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(path)})
    return out


def freshness(record):
    path = ROOT / record['path']
    if not path.is_file():
        return 'MISSING'
    return 'ok' if sha(path) == record['sha256'] else 'CHANGED since registered'


def cmd_open(a):
    creature = creature_dir(a.creature)
    ids = [int(i.split('-')[1]) for i in state(creature)]
    oid = f'OCC-{max(ids, default=0) + 1:04d}'
    append(creature, {'action': 'open', 'id': oid, 'piece': a.piece, 'title': a.title, 'owner_quote': a.owner_quote,
                      'by': a.by})
    return oid


def cmd_wip(a, resolve=False):
    creature = creature_dir(a.creature)
    items = state(creature)
    if a.id not in items or items[a.id].get('status') == 'resolved':
        raise SystemExit(f'{a.id} is not an open occurrence')
    files = files_record(creature, a.result if resolve else a.path, allow_temp=not resolve)
    append(creature, {'action': 'resolve' if resolve else 'wip', 'id': a.id, 'files': files, 'note': a.note, 'by': a.by})
    try:                                   # the project preview follows every new state (project_preview.py)
        import project_preview
        project_preview.build(creature)
    except Exception as error:             # a preview failure never loses the register entry
        print(f'preview not rebuilt: {error}', file=sys.stderr)
    return f'{"RESOLVED" if resolve else "CANDIDATE"} {a.id}: ' + ', '.join(f['path'] for f in files)


def describe(item, full=True):
    lines = [f"{item['id']} [{item.get('status')}] {item.get('piece')}: {item.get('title')}"]
    if item.get('owner_quote'):
        lines.append(f"    owner: \"{item['owner_quote']}\"")
    if item['candidates']:
        last = item['candidates'][-1]
        lines.append(f"    current candidate ({last['utc']}, {last.get('by') or '?'}): {last.get('note') or ''}")
        lines += [f"      {f['path']}  [{freshness(f)}]" for f in last['files']]
    if item['results']:
        lines.append(f"    result ({item.get('resolved')}): {item.get('resolution') or ''}")
        lines += [f"      {f['path']}  [{freshness(f)}]" for f in item['results']]
    return lines if full else lines[:1]


def cmd_show(a):
    creature = creature_dir(a.creature)
    items = [i for i in state(creature).values() if (a.piece is None or i.get('piece') == a.piece)
             and (a.all or i.get('status') != 'resolved')]
    if not items:
        return 'no open occurrences' + (f' for {a.piece}' if a.piece else '')
    return '\n'.join(line for i in items for line in describe(i))


def cmd_current(a):
    creature = creature_dir(a.creature)
    items = [i for i in state(creature).values() if i.get('piece') == a.piece]
    open_items = [i for i in items if i.get('status') != 'resolved' and i['candidates']]
    if open_items:
        latest = max(open_items, key=lambda i: i['candidates'][-1]['utc'])
        last = latest['candidates'][-1]
        others = [i for i in items if i.get('status') != 'resolved' and i is not latest]
        return '\n'.join([f'{a.piece}: IN PROGRESS {latest["id"]} ({latest.get("title")}); show this candidate:'] +
                         [f"  {f['path']}  [{freshness(f)}]" for f in last['files']] +
                         [f"{a.piece}: also open {i['id']} [{i.get('status')}] {i.get('title')}" for i in others])
    pending = [i for i in items if i.get('status') == 'open']
    resolved = [i for i in items if i.get('status') == 'resolved']
    lines = []
    if pending:
        lines.append(f'{a.piece}: OPEN without a candidate yet: ' + '; '.join(f"{i['id']} {i.get('title')}" for i in pending))
    if resolved:
        last = max(resolved, key=lambda i: i['resolved'])
        lines += [f'{a.piece}: last resolution {last["id"]} ({last.get("title")}):'] + \
                 [f"  {f['path']}  [{freshness(f)}]" for f in last['results']]
    lines.append(f'{a.piece}: otherwise the runner registered artifacts (python Pipeline/production/run.py status {a.creature})')
    return '\n'.join(lines)


def cmd_hook():
    """Hook output: open and in-progress occurrences of every creature, bounded; fails open."""
    try:
        payload = json.loads(sys.stdin.read(65536) or '{}')
    except ValueError:
        payload = {}
    event = payload.get('hook_event_name', 'SessionStart')
    blocks = []
    for log in sorted((ROOT / 'Creatures').glob('*/*/' + LOG)):
        creature = log.parents[1]
        items = [i for i in state(creature).values() if i.get('status') != 'resolved']
        if items:
            rel = creature.relative_to(ROOT).as_posix()
            blocks.append(f'{rel}: {len(items)} open occurrence(s)')
            for i in items[:8]:
                blocks += describe(i, full=False)
    if not blocks:
        return
    text = ('Occurrence register (Pipeline/production/occurrences.py; AGENTS.override.md "Occurrence register"). Before '
            'rendering, showing or reviewing a piece run `occurrences.py current CREATURE --piece P` and use that file; '
            'register every new candidate with `wip`.\n' + '\n'.join(blocks))[:2500]
    print(json.dumps({'hookSpecificOutput': {'hookEventName': event, 'additionalContext': text}}, ensure_ascii=True))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    o = sub.add_parser('open')
    o.add_argument('creature'); o.add_argument('--piece', required=True); o.add_argument('--title', required=True)
    o.add_argument('--owner-quote'); o.add_argument('--by')
    w = sub.add_parser('wip')
    w.add_argument('creature'); w.add_argument('--id', required=True); w.add_argument('--path', action='append', required=True)
    w.add_argument('--note', required=True); w.add_argument('--by')
    r = sub.add_parser('resolve')
    r.add_argument('creature'); r.add_argument('--id', required=True); r.add_argument('--result', action='append', required=True)
    r.add_argument('--note', required=True); r.add_argument('--by')
    s = sub.add_parser('show')
    s.add_argument('creature'); s.add_argument('--piece'); s.add_argument('--all', action='store_true')
    c = sub.add_parser('current')
    c.add_argument('creature'); c.add_argument('--piece', required=True)
    sub.add_parser('hook')
    a = p.parse_args(argv)
    if a.cmd == 'hook':
        try:
            cmd_hook()
        except Exception as error:            # a broken register never blocks a session
            print('occurrences hook: ' + str(error), file=sys.stderr)
        return
    out = {'open': cmd_open, 'wip': cmd_wip, 'resolve': lambda x: cmd_wip(x, resolve=True), 'show': cmd_show,
           'current': cmd_current}[a.cmd](a)
    print(out)


if __name__ == '__main__':
    main()
