"""Regular cleanup of the scratch folders: scratch expires, records live in Docs/.

Scratch grows to many gigabytes when it is cleaned by memory; a record that matters is moved to Docs/ first.

Scans every Creatures/<Family>/<Name>/Temp/ and the project _tmp/. A file stays when it is
  - modified within --keep-hours (work in progress, default 24 h),
  - a candidate of an open occurrence of that creature (occurrences.py) or a file beside one (the other maps of a set), or
  - in a creature's Temp/ only, a text record (briefs, reports, prompts, logs, scripts) of at most 1 MiB younger than
    --keep-text-days (default 7). A record worth more than that is moved to the creature's Docs/ by whoever wrote it.
Everything else is deleted, text in _tmp/ included, then empty folders are removed. Dry run by default; --apply deletes.
The session hook (occurrences.py hook) names what has expired, so the cleanup does not depend on anybody's memory.
Use --protect-root for active work whose copied files retain old source mtimes.

  python Pipeline/production/temp_cleanup.py [--creature Creatures/<Family>/<Name>] [--keep-hours 24] [--keep-text-days 7] [--apply]
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import occurrences  # noqa: E402

ROOT = occurrences.ROOT
TEXT = {'.md', '.json', '.jsonl', '.txt', '.log', '.py', '.sh', '.ps1', '.csv', '.yaml', '.yml', '.toml'}
TEXT_LIMIT = 1024 * 1024
TEXT_DAYS = 7
REMIND_FILES, REMIND_BYTES = 50, 100 * 1024 * 1024   # less than this is not worth a reminder on every prompt


def protected(creature):
    """Files that open occurrences of this creature still name as candidates, with the files beside them: a register
    entry often names one map of a texture set."""
    keep = set()
    for item in occurrences.state(creature).values():
        if item.get('status') != 'resolved':
            for candidate in item['candidates']:
                for f in candidate['files']:
                    path = (ROOT / f['path']).resolve()
                    keep.add(path)
                    if path.parent.is_dir() and path.parent.name.lower() != 'temp':
                        keep.update(p for p in path.parent.iterdir() if p.is_file())
    return keep


def protection_roots(paths, root=ROOT):
    """Validate every exclusion before cleanup can mutate anything."""
    root = Path(root).resolve()
    valid = []
    for value in paths:
        path = Path(value)
        path = (path if path.is_absolute() else root / path).resolve(strict=True)
        if not path.is_dir() or path == root or not path.is_relative_to(root):
            raise ValueError(f'protected root must be a directory strictly inside the repository: {value}')
        valid.append(path)
    distinct = []
    for path in sorted(set(valid), key=lambda p: len(p.parts)):
        if not any(path.is_relative_to(parent) for parent in distinct):
            distinct.append(path)
    return tuple(distinct)


def inside_protection(path, roots):
    if not roots:
        return False
    lexical = Path(path).absolute()
    resolved = lexical.resolve()
    return any(lexical.is_relative_to(p) or resolved.is_relative_to(p) for p in roots)


def protected_file_count(path):
    count = 0
    for base, dirs, files in os.walk(path, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(base, name).is_symlink()
                   or getattr(Path(base, name), 'is_junction', lambda: False)())]
        count += len(files)
    return count


def plan(folder, keep, cutoff, protect_roots=(), text_cutoff=None):
    """(path, size) of every file in folder that the cleanup removes; text_cutoff is the longer life of text records."""
    doomed = []
    for base, dirs, files in os.walk(folder):
        if inside_protection(base, protect_roots):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if not inside_protection(Path(base, d), protect_roots)]
        for name in files:
            path = Path(base, name)
            if inside_protection(path, protect_roots):
                continue
            try:
                info = path.stat()
            except OSError:
                continue
            changed = datetime.fromtimestamp(info.st_mtime, timezone.utc)
            record = text_cutoff is not None and path.suffix.lower() in TEXT and info.st_size <= TEXT_LIMIT
            if changed >= (text_cutoff if record else cutoff) or path.resolve() in keep:
                continue
            doomed.append((path, info.st_size))
    return doomed


def prune_empty(folder, protect_roots=()):
    visited = []
    for base, dirs, _ in os.walk(folder):
        if inside_protection(base, protect_roots):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if not inside_protection(Path(base, d), protect_roots)]
        if Path(base) != folder:
            visited.append(Path(base))
    for path in reversed(visited):
        try:
            path.rmdir()
        except OSError:
            pass


def run(creatures, keep_hours, apply, root=ROOT, protect_roots=(), keep_text_days=TEXT_DAYS):
    protect_roots = protection_roots(protect_roots, root)
    now = datetime.now(timezone.utc)
    cutoff, text_cutoff = now - timedelta(hours=keep_hours), now - timedelta(days=keep_text_days)
    targets = [(c / 'Temp', protected(c), min(cutoff, text_cutoff)) for c in creatures if (c / 'Temp').is_dir()]
    if (root / '_tmp').is_dir():
        targets.append((root / '_tmp', set(), None))
    report = []
    for folder, keep, texts in targets:
        doomed = plan(folder, keep, cutoff, protect_roots, texts)
        freed = 0
        for path, size in doomed:
            if apply:
                try:
                    path.unlink()
                except OSError:
                    continue
            freed += size
        if apply:
            prune_empty(folder, protect_roots)
        report.append((folder.relative_to(root).as_posix(), len(doomed), freed, len(keep)))
    return report


def expired():
    """One line for the session hook when scratch is past its life, else None. Read only."""
    report = run(sorted(p.parent for p in (ROOT / 'Creatures').glob('*/*/Temp')), 24, False)
    if sum(r[1] for r in report) < REMIND_FILES and sum(r[2] for r in report) < REMIND_BYTES:
        return None
    return ('SCRATCH EXPIRED: ' + '; '.join(f'{folder} {count} files, {size / 1024 ** 2:.0f} MB' for folder, count, size, _ in report if count)
            + '. Run now: python Pipeline/production/temp_cleanup.py --apply (AGENTS.override.md -> Scratch cleanup; move '
            'what must last to Docs/ first).')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--creature', action='append', help='limit to these creature folders (default: all)')
    parser.add_argument('--keep-hours', type=float, default=24.0)
    parser.add_argument('--keep-text-days', type=float, default=TEXT_DAYS, help="life of text records in a creature's Temp/")
    parser.add_argument('--apply', action='store_true', help='delete; without it only the plan is printed')
    parser.add_argument('--protect-root', action='append', default=[],
                        help='active subtree to preserve regardless of mtime; repeatable, strictly inside the repository')
    a = parser.parse_args(argv)
    creatures = ([occurrences.creature_dir(c) for c in a.creature] if a.creature
                 else sorted(p.parent for p in (ROOT / 'Creatures').glob('*/*/Temp')))
    try:
        roots = protection_roots(a.protect_root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    exclusions = []
    for path in roots:
        count = protected_file_count(path)
        exclusions.append({'path': path.relative_to(ROOT).as_posix(), 'files_skipped': count})
        print(f'PROTECTED {exclusions[-1]["path"]}: {count} files skipped')
    record = None
    if exclusions:
        now = datetime.now(timezone.utc)
        record = ROOT / '_tmp/cleanup-records' / (now.strftime('%Y%m%dT%H%M%S%fZ') + '.json')
        record.parent.mkdir(parents=True, exist_ok=True)
        audit = {'utc': now.isoformat(), 'apply': a.apply, 'keep_hours': a.keep_hours,
                 'protected_roots': exclusions, 'status': 'started'}
        record.write_text(json.dumps(audit, indent=2), encoding='utf-8')
    total = 0
    report = run(creatures, a.keep_hours, a.apply, protect_roots=roots, keep_text_days=a.keep_text_days)
    for folder, count, freed, kept in report:
        total += freed
        print(f'{"DELETED" if a.apply else "WOULD DELETE"} {folder}: {count} files, {freed / 1024 ** 3:.2f} GiB '
              f'(files of open occurrences kept: {kept})')
    print(f'TOTAL {"freed" if a.apply else "to free"}: {total / 1024 ** 3:.2f} GiB')
    if record:
        audit.update(status='completed', report=report)
        record.write_text(json.dumps(audit, indent=2), encoding='utf-8')
        print(f'RECORD {record.relative_to(ROOT).as_posix()}')


if __name__ == '__main__':
    main()
