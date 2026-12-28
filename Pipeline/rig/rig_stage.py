"""Helpers the rig and clip stages share (`import rig_stage as common`): one call of a script with its log and its limit of time.
The stages name the scripts they were written for (`*_blender.py`, now in Pipeline/archive/blender/rig/) and call them through `blender`. body_rom_stage.py and body_anim_stage.py answer those
names with the tools that need no Blender; a stage that is started without them ends at its first call with the sentence that says how to start it."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())


class Failed(Exception):
    pass


def blender(blend, script, script_args, log, timeout_min):
    """The call of an archived script. Nothing starts Blender any more: it ends with what does the same work now."""
    name = Path(script).name
    if name == 'hooked_serpent_looks_blender.py':
        how = 'python Pipeline/rig/hooked_serpent_looks.py takes the same arguments'
    elif name.endswith('_rig_blender.py') or name == 'quadruped_rom_blender.py':
        how = 'start the rig stage as python Pipeline/rig/body_rom_stage.py BODY, with the same arguments'
    elif name.endswith(('_anim_blender.py', '_review_blender.py')):
        how = 'start the clip stage as python Pipeline/rig/body_anim_stage.py BODY, with the same arguments; alone, body_clips.py has dump and apply, clip_frames.py clips, jobs and shots'
    else:
        how = 'Pipeline/archive/blender/README.md names what took the place of each script'
    raise Failed(f'{name} ran in Blender, which this pipeline no longer uses: {how}')


def python(script, args, log, minutes):
    """One of the tools that need no Blender, with the arguments of the old one: a document (.uzsource) beside the .blend after --blend or --rig is read in its place. The seconds it took."""
    script, args = Path(script), [str(a) for a in args]
    source = args.index('--blend' if '--blend' in args else '--rig') + 1
    document = Path(args[source]).with_suffix('.uzsource')
    args[source] = str(document if document.is_file() else args[source])
    what = script.name if args[0].startswith('-') else f'{script.name} {args[0]}'
    argv, started = [sys.executable, str(script), *args], time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(argv) + '\n')
        stream.flush()
        try:
            done = subprocess.run(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=minutes * 60, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        except subprocess.TimeoutExpired:
            raise Failed(f'{what} timed out after {minutes} min')
    if done.returncode:
        raise Failed(f'{what} failed: ' + ' | '.join(Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-4:]))
    return time.time() - started
