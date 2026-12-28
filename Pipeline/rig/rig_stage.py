"""Helpers the rig and clip stages share (`import rig_stage as common`): one call of a script with its log and its limit of time.
The humanoid is rigged by body_rig_stage.py and body_rom_stage.py; the old stage of this name lies in Pipeline/archive/blender/rig/."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')


class Failed(Exception):
    pass


def blender(blend, script, script_args, log, timeout_min):
    argv = [str(BLENDER), '-b'] + ([str(blend)] if blend else []) + ['--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, script_args)]
    started = time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(str(a) for a in argv) + '\n')
        stream.flush()
        proc = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, text=True,
                                creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        try:
            proc.wait(timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            proc.kill()
            raise Failed(f'Blender timed out after {timeout_min} min on {Path(script).name}')
    if proc.returncode != 0:
        tail = Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'{Path(script).name} failed (exit {proc.returncode}): ' + ' | '.join(tail))
    return time.time() - started
