"""One Blender at a time on the graphics card: every Cycles or EEVEE render and every bake on the GPU waits for its turn.

Why: five photographs of the screenshots session ran side by side, the RTX 4090 stood at 100% with 23.7 of its 24.5 GB
taken, and the PC was unusable. Side by side they are not faster: they share the same card.

In a Blender script, at the place that switches the GPU on (Pipeline/render must be in sys.path):

    import gpu_turn
    gpu_turn.queue()

From there on Blender takes the turn when a render begins and gives it back when it ends; building the scene, saving files and
work on the processor never wait. A bake is called with gpu_turn.bake(...) in place of bpy.ops.object.bake(...), with the same options:
Blender raises no event for a bake that a script starts. The turn is a lock of Windows on LOCK, so a Blender that is killed gives it back by itself: there is
nothing to clean up. Who has it now, and who comes next: python Pipeline/render/gpu_turn.py

First come, first served. Who waits lays a ticket beside the lock, and only the first of the line tries for the lock. The tickets are an order among those who wait,
never a right to the card: that is the lock alone. A ticket whose program is gone is thrown away, one whose program does not move (paused) is passed over; a program
that knows no tickets takes the lock when it finds it free, as before. After two turns in a row the same one lets the others go first; "the same one" is the name, or
without a name the program that started it.

The person at the computer first: while they work in a 3D program in front (FRONT, or anything that fills a whole screen), no new turn begins; a turn that runs goes on
to its end. GPU_TURN_ALWAYS=1 begins all the same.

    gpu_turn.take(name='hair')
    python Pipeline/render/gpu_turn.py --name hair [--first] COMMAND ...    runs a command whose turns have that name; the command takes them by itself.
                                                                            --first goes before the line: only for jobs that the coordinator names
"""
import ctypes
import json
import msvcrt
import os
import subprocess
import sys
import time
from pathlib import Path

LOCK = Path(__file__).resolve().parent / '__pycache__' / 'gpu-turn.lock'
BYTE = 1 << 20                  # the locked byte lies behind the text, so that the others can read who has the turn
PAUSED = 20.                    # seconds without a sign of life after which a waiting program is passed over
IN_A_ROW = 2
FRONT = ('uzeditor', 'uzengine', 'unrealeditor', 'uzcatalog')
AT_IT, AFTER = 120., 60.        # seconds without mouse and keyboard after which the owner is not at it; seconds that a wait goes on after the last sight
held = None


def born(pid):
    """When this program started, in ticks of Windows; None: it is gone. 0: it runs, but Windows does not tell."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    p = k.OpenProcess(0x100000 | 0x1000, False, int(pid))      # may wait for it, may ask a little about it
    if not p:
        return 0 if ctypes.get_last_error() == 5 else None      # 5: not allowed
    try:
        if k.WaitForSingleObject(ctypes.c_void_p(p), 0) == 0:   # it has ended, only somebody still knows it
            return None
        times = [ctypes.c_ulonglong() for _ in range(4)]
        return times[0].value if k.GetProcessTimes(ctypes.c_void_p(p), *map(ctypes.byref, times)) else 0
    finally:
        k.CloseHandle(ctypes.c_void_p(p))


class LastInput(ctypes.Structure):
    _fields_ = [('size', ctypes.c_uint32), ('at', ctypes.c_uint32)]


def in_front():
    """The name of the 3D program that the owner is working in now, or ''."""
    u, k = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32')
    last = LastInput(8, 0)
    u.GetLastInputInfo(ctypes.byref(last))
    if ((k.GetTickCount() - last.at) & 0xffffffff) / 1000 > AT_IT:
        return ''
    u.GetForegroundWindow.restype = u.MonitorFromWindow.restype = k.OpenProcess.restype = ctypes.c_void_p
    window, pid = ctypes.c_void_p(u.GetForegroundWindow()), ctypes.c_uint32()
    u.GetWindowThreadProcessId(window, ctypes.byref(pid))
    p = ctypes.c_void_p(k.OpenProcess(0x1000, False, pid.value))
    if not p:
        return ''
    path, size = ctypes.create_unicode_buffer(600), ctypes.c_uint32(600)
    k.QueryFullProcessImageNameW(p, 0, path, ctypes.byref(size))
    k.CloseHandle(p)
    name, at, screen = Path(path.value).stem, (ctypes.c_int32 * 4)(), (ctypes.c_int32 * 10)(40)
    u.GetWindowRect(window, at)
    u.GetMonitorInfoW(ctypes.c_void_p(u.MonitorFromWindow(window, 2)), screen)
    whole = list(at) == list(screen)[1:5]
    return name if name.lower().startswith(FRONT) or whole and name.lower() != 'explorer' else ''


def drop(ticket):
    """Another program may be reading it at this moment."""
    for _ in range(100):
        try:
            return ticket.unlink(missing_ok=True)
        except OSError:
            time.sleep(.01)


def line(path=LOCK):
    """Who waits, the next one first. Throws away the tickets of programs that are gone."""
    found = []
    for f in Path(str(path) + '.line').glob('*.json'):
        try:
            t = json.loads(f.read_text(encoding='utf8'))
            seen = f.stat().st_mtime
        except (OSError, ValueError):       # taken away just now, or only half written
            continue
        now = born(t['pid'])
        if now is None or (now and t['born'] and now != t['born']):     # gone; or the number belongs to another program by now
            drop(f)
        elif time.time() - seen < PAUSED:
            found.append(t)
    last = holder(path)
    rests = last.get('who') if last.get('row', 0) >= IN_A_ROW else None
    return sorted(found, key=lambda t: (not t['first'], not t['first'] and t['who'] == rests, t['at'], t['pid']))


def holder(path=LOCK):
    """Who took the turn last: {} when nobody did."""
    try:
        return json.loads(Path(path).read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def grab(path=LOCK):
    """The open file that is the turn, or None when another program has it."""
    Path(path).parent.mkdir(exist_ok=True)
    f = os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_BINARY), 'r+b')
    f.seek(BYTE)
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return None
    return f


def take(path=LOCK, every=2., name=None, first=None):
    """Waits for the turn, first come, first served. Twice in the same program is once. `every`: how often it looks, in seconds, at most."""
    global held
    if held:
        return
    name = name or os.environ.get('GPU_TURN_NAME', '')
    first = os.environ.get('GPU_TURN_FIRST') == '1' if first is None else first
    me = {'pid': os.getpid(), 'since': time.strftime('%H:%M:%S'), 'session': os.environ.get('CLAUDE_CODE_SESSION_ID', ''), 'command': ' '.join(sys.argv[1:])[-300:],
          'name': name, 'who': name or f'started by {os.getppid()}'}
    start = said = signed = time.time()
    gate, seen, front = Path(path) == LOCK and os.environ.get('GPU_TURN_ALWAYS') != '1', 0., ''
    folder = Path(str(path) + '.line')
    folder.mkdir(parents=True, exist_ok=True)
    ticket = folder / f'{time.time_ns()}-{os.getpid()}.json'
    ticket.write_text(json.dumps({**me, 'at': time.time_ns(), 'born': born(os.getpid()), 'first': bool(first)}), encoding='utf8')
    waits = False
    try:
        while True:
            ahead = line(path)
            place = next((i for i, t in enumerate(ahead) if t['pid'] == me['pid']), 0)     # its own ticket is not there: it was paused for long; the lock decides
            sight = in_front() if gate and not place else ''
            if sight:
                seen, front = time.time(), sight
            yields = time.time() - seen < AFTER
            if not place and not yields:
                before = holder(path)
                held = grab(path)
                if held:
                    break
            if not waits or time.time() - said > 60:
                now = f'GPU: {time.time() - start:.0f} s in the queue, now' if waits else 'GPU: waiting for'
                print(now, f'the owner, who works in {front}' if yields and not place else told(holder(path)) + (f'; {place} before it in the line' if place else ''), flush=True)
                waits, said = True, time.time()
            time.sleep(min(every, .5 if place else .2))
            if time.time() - signed > 2:
                signed = time.time()
                try:
                    os.utime(ticket)
                except OSError:
                    pass
        me['row'] = before.get('row', 1) + 1 if before.get('who') == me['who'] else 1
        me['since'] = time.strftime('%H:%M:%S')
        held.seek(0)
        held.truncate()
        held.write(json.dumps(me).encode('utf8'))
        held.flush()
    finally:
        drop(ticket)


def give():
    global held
    if held:
        held.seek(BYTE)
        msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)
        held.close()
        held = None


def told(who):
    return (who['name'] + ', ' if who.get('name') else '') + f'pid {who.get("pid")} since {who.get("since")}, session {who.get("session") or "?"}: {who.get("command")}' if who else 'another program'


def uses_card(scene, preferences):
    """Whether a render of this scene works on the card. Workbench takes a moment and little memory: it never waits."""
    if scene.render.engine == 'CYCLES':
        return scene.cycles.device == 'GPU' and preferences.addons['cycles'].preferences.compute_device_type != 'NONE'
    return scene.render.engine != 'BLENDER_WORKBENCH'


def bake(**options):
    """bpy.ops.object.bake in its turn."""
    import bpy
    if bpy.app.background and uses_card(bpy.context.scene, bpy.context.preferences):
        take()
    try:
        return bpy.ops.object.bake(**options)
    finally:
        give()


def queue():
    """Blender takes the turn at the start of every render of this program and gives it back at the end. In a Blender with a window it
    does nothing: there the wait would freeze the window."""
    import bpy
    if not bpy.app.background:
        return
    on = bpy.app.handlers

    @on.persistent
    def gpu_turn_begin(*_):
        if uses_card(bpy.context.scene, bpy.context.preferences):
            take()

    @on.persistent
    def gpu_turn_end(*_):
        give()
    for event, do in ((on.render_init, gpu_turn_begin), (on.render_complete, gpu_turn_end), (on.render_cancel, gpu_turn_end)):
        if not any(f.__name__ == do.__name__ for f in event):
            event.append(do)


if __name__ == '__main__':
    todo, more = sys.argv[1:], dict(os.environ)
    while todo and todo[0] in ('--name', '--first'):
        if todo.pop(0) == '--first':
            more['GPU_TURN_FIRST'] = '1'
        else:
            more['GPU_TURN_NAME'] = todo.pop(0)
    if todo:
        sys.exit(subprocess.run(todo, env=more).returncode)
    print('free' if grab() else told(holder()))
    for i, t in enumerate(line(), 1):
        print(f'  {i}. ' + told(t) + (', goes first' if t['first'] else ''))
