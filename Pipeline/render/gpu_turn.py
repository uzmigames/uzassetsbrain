"""One Blender at a time on the graphics card: every Cycles or EEVEE render and every bake on the GPU waits for its turn.

Why: five photographs of the screenshots session ran side by side, the RTX 4090 stood at 100% with 23.7 of its 24.5 GB
taken, and the PC was unusable. Side by side they are not faster: they share the same card.

In a Blender script, at the place that switches the GPU on (Pipeline/render must be in sys.path):

    import gpu_turn
    gpu_turn.queue()

From there on Blender takes the turn when a render begins and gives it back when it ends; building the scene, saving files and
work on the processor never wait. A bake is called with gpu_turn.bake(...) in place of bpy.ops.object.bake(...), with the same options:
Blender raises no event for a bake that a script starts. The turn is a lock of Windows on LOCK, so a Blender that is killed gives it back by itself: there is
nothing to clean up. Who has it now: python Pipeline/render/gpu_turn.py
"""
import json
import msvcrt
import os
import sys
import time
from pathlib import Path

LOCK = Path(__file__).resolve().parent / '__pycache__' / 'gpu-turn.lock'
BYTE = 1 << 20                  # the locked byte lies behind the text, so that the others can read who has the turn
held = None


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


def take(path=LOCK, every=2.):
    """Waits for the turn. Twice in the same program is once."""
    global held
    if held:
        return
    start = said = time.time()
    held = grab(path)
    if not held:
        print('GPU: waiting for', told(holder(path)), flush=True)
    while not held:
        time.sleep(every)
        held = grab(path)
        if not held and time.time() - said > 60:
            said = time.time()
            print(f'GPU: {said - start:.0f} s in the queue, now', told(holder(path)), flush=True)
    me = {'pid': os.getpid(), 'since': time.strftime('%H:%M:%S'), 'session': os.environ.get('CLAUDE_CODE_SESSION_ID', ''), 'command': ' '.join(sys.argv[1:])[-300:]}
    held.seek(0)
    held.truncate()
    held.write(json.dumps(me).encode('utf8'))
    held.flush()


def give():
    global held
    if held:
        held.seek(BYTE)
        msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)
        held.close()
        held = None


def told(who):
    return f'pid {who.get("pid")} since {who.get("since")}, session {who.get("session") or "?"}: {who.get("command")}' if who else 'another program'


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
    print('free' if grab() else told(holder()))
