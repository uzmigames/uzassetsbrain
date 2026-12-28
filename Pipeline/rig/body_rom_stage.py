"""python Pipeline/rig/body_rom_stage.py BODY [the arguments of body_rig_stage.py]
The rig stage of a new recipe with nothing left in Blender: body_rig_stage.py as it is, and in it the check of the range of motion by body_rom.py in place of quadruped_rom_blender.py.
A file of its own because the runner refuses a stage whose tool changed after it was opened. Any other script the stage starts runs as before. Docs/analysis/blender-free/13-clips.md."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.rig import body_rig_stage as stage  # noqa: E402
from Pipeline.rig import rig_stage as common  # noqa: E402

OLD, NEW = ROOT / 'Pipeline/rig/quadruped_rom_blender.py', ROOT / 'Pipeline/rig/body_rom.py'
in_blender = common.blender


def checked(blend, script, args, log, minutes):
    if Path(script).resolve() != OLD:
        return in_blender(blend, script, args, log, minutes)
    args, started = [str(a) for a in args], time.time()
    rig = args.index('--rig') + 1
    document = Path(args[rig]).with_suffix('.uzsource')
    args[rig] = str(document if document.is_file() else args[rig])
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        try:
            done = subprocess.run([sys.executable, str(NEW), *args], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=minutes * 60, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        except subprocess.TimeoutExpired:
            raise common.Failed(f'body_rom.py timed out after {minutes} min')
    if done.returncode:
        raise common.Failed('body_rom.py failed: ' + ' | '.join(Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-4:]))
    return time.time() - started


def main(argv=None):
    held, stage.by_blender = stage.by_blender, checked
    try:
        return stage.main(argv)
    finally:
        stage.by_blender = held


if __name__ == '__main__':
    raise SystemExit(main())
