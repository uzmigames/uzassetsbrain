"""Several sessions in one folder: who holds a program that only one may use at a time, and short messages between them. Standard library only.

  python Pipeline/collab/collab.py lock acquire --resource unreal --owner WHO [--task TEXT] [--minutes 120] [--wait 0]
  python Pipeline/collab/collab.py lock release --resource unreal --token TOKEN
  python Pipeline/collab/collab.py lock status [--resource unreal]
  python Pipeline/collab/collab.py say --from WHO --to WHO|all TEXT        or --file FILE in place of TEXT
  python Pipeline/collab/collab.py inbox --for WHO [--keep]                what is new for WHO; --keep leaves it new

One session alone never needs this file: the scripts that open Unreal take the lock and give it back by themselves (Pipeline/engine/engine_check.py).
With two sessions, the one that works in the open editor by hand takes `unreal` first, and the scripts of the other then say who has it.
A lock never stays behind: one that a program took ends with that program, one that was taken by hand ends after its --minutes (the owner takes it
again to go on). UzPainter and Blender need none: Pipeline/creature/uz_paint.py and Pipeline/render/gpu_turn.py queue by themselves.
Every answer is one line of JSON: {"ok": true, "result": ...} or {"ok": false, "error": ...}, and the exit code is 0 or 1. The state is in .collab/.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOME = Path(__file__).resolve().parents[2] / '.collab'
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_./-]{0,79}\Z')


class Refused(ValueError):
    """What was asked cannot be done now; the text says why."""


def plain(value, what):
    if not isinstance(value, str) or not NAME.match(value) or '..' in value:
        raise Refused(f'{what}: letters, digits, _ . / - only, got {value!r}')
    return value.lower()


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f'{path.name}.{secrets.token_hex(4)}.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(temp, path)


@contextmanager
def alone(seconds=5):
    """One writer at a time. A lock of the system on an open file: a program that is killed gives it back."""
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME / 'mutex', 'a+b') as f:
        end = time.monotonic() + seconds
        while True:
            try:
                f.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= end:
                    raise Refused('another session is writing to .collab; try again') from None
                time.sleep(0.025)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == 'nt':
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)


def born(pid):
    """When the process began, as a text that no later process with the same number shares; None when it does not run."""
    if os.name != 'nt':
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return None
        except PermissionError:
            pass
        stat = Path(f'/proc/{pid}/stat')
        return stat.read_text().rpartition(')')[2].split()[19] if stat.is_file() else 'runs'
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        code, times = wintypes.DWORD(), [wintypes.FILETIME() for _ in range(4)]
        if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != 259:       # STILL_ACTIVE
            return None
        kernel.GetProcessTimes(handle, *map(ctypes.byref, times))
        return str(times[0].dwHighDateTime << 32 | times[0].dwLowDateTime)
    finally:
        kernel.CloseHandle(handle)


def now():
    return datetime.now(timezone.utc)


def holder(path):
    """The lock in this file while it holds, else None: its program has ended, or its time is over."""
    held = read(path)
    if not held:
        return None
    if held.get('pid'):
        return held if born(held['pid']) == held.get('born') else None
    return held if now() < datetime.fromisoformat(held['until']) else None


def shown(held):
    return {k: v for k, v in held.items() if k not in ('token', 'born')}


def acquire(resource, owner, task='', minutes=120, wait=0, pid=None):
    """Take the resource; returns the record with its token. pid: the lock ends with that process, else after `minutes`. wait: seconds to queue."""
    resource, owner = plain(resource, 'resource'), plain(owner, 'owner')
    path, end = HOME / 'locks' / (resource.replace('/', '-') + '.json'), time.monotonic() + wait
    while True:
        with alone():
            held = holder(path)
            if held is None:
                mine = {'resource': resource, 'owner': owner, 'task': task, 'since': now().isoformat(timespec='seconds'), 'token': secrets.token_hex(12)}
                mine.update({'pid': pid, 'born': born(pid)} if pid else
                            {'until': (now() + timedelta(minutes=minutes)).isoformat(timespec='seconds')})
                write(path, mine)
                return mine
        if time.monotonic() >= end:
            raise Refused(f'{resource} is taken by {held["owner"]} since {held["since"]}' + (f' ({held["task"]})' if held.get('task') else '')
                          + (f', until {held["until"]}' if held.get('until') else f', process {held["pid"]}'))
        time.sleep(min(5, max(0.05, end - time.monotonic())))


def release(resource, token):
    path = HOME / 'locks' / (plain(resource, 'resource').replace('/', '-') + '.json')
    with alone():
        held = read(path)
        if held is None:
            return {'released': resource, 'note': 'it was free'}
        if held['token'] != token:
            raise Refused(f'{resource} is held by {held["owner"]} under another token; nothing was changed')
        path.unlink()
    return {'released': resource}


def status(resource=None):
    files = [HOME / 'locks' / (plain(resource, 'resource').replace('/', '-') + '.json')] if resource else sorted((HOME / 'locks').glob('*.json'))
    return [shown(held) for held in map(holder, files) if held]


def say(sender, to, text):
    sender, to = plain(sender, '--from'), plain(to, '--to')
    if not text.strip():
        raise Refused('the message is empty')
    with alone():
        number = 1 + max((int(p.stem) for p in (HOME / 'messages').glob('*.json')), default=0)
        message = {'number': number, 'from': sender, 'to': to, 'at': now().isoformat(timespec='seconds'), 'text': text.strip()}
        write(HOME / 'messages' / f'{number:06d}.json', message)
    return message


def inbox(who, keep=False):
    who = plain(who, '--for')
    mark = HOME / 'read' / (who.replace('/', '-') + '.json')
    with alone():
        seen = (read(mark) or {}).get('upto', 0)
        new = [m for m in map(read, sorted((HOME / 'messages').glob('*.json')))
               if m and m['number'] > seen and m['to'] in (who, 'all') and m['from'] != who]
        if new and not keep:
            write(mark, {'upto': new[-1]['number']})
    return new


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('lock')
    p.add_argument('action', choices=('acquire', 'release', 'status'))
    p.add_argument('--resource')
    p.add_argument('--owner')
    p.add_argument('--task', default='')
    p.add_argument('--minutes', type=float, default=120, help='a lock taken by hand ends by itself after this time')
    p.add_argument('--wait', type=float, default=0, help='seconds to wait for it when it is taken')
    p.add_argument('--token')
    p = sub.add_parser('say')
    p.add_argument('--from', dest='sender', required=True)
    p.add_argument('--to', required=True)
    p.add_argument('--file')
    p.add_argument('text', nargs='?')
    p = sub.add_parser('inbox')
    p.add_argument('--for', dest='who', required=True)
    p.add_argument('--keep', action='store_true')
    a = parser.parse_args(argv)
    try:
        if a.command == 'say':
            if bool(a.file) == bool(a.text):
                raise Refused('give the text, or --file, not both')
            result = say(a.sender, a.to, Path(a.file).read_text(encoding='utf-8') if a.file else a.text)
        elif a.command == 'inbox':
            result = inbox(a.who, a.keep)
        elif a.action == 'status':
            result = status(a.resource)
        elif not a.resource:
            raise Refused('--resource is missing')
        elif a.action == 'acquire':
            if not a.owner:
                raise Refused('--owner is missing')
            result = acquire(a.resource, a.owner, a.task, a.minutes, a.wait)
        else:
            if not a.token:
                raise Refused('--token is missing: the one that acquire answered')
            result = release(a.resource, a.token)
    except (Refused, OSError) as error:
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=True))
        return 1
    print(json.dumps({'ok': True, 'result': result}, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
