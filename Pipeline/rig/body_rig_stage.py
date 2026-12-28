"""python Pipeline/rig/body_rig_stage.py BODY --out OUT --low LOW.blend [--document LOW.uzsource] ... (the arguments of <BODY>_rig_stage.py)
The rig stage of a new recipe: the stage of that body as it is (checks, poses, range of motion, boards, report), with the rig built by body_rig.py, without Blender.
BODY: hexapod, dome_quadruped, serpent, hooked_serpent, chain_quadruped, winged_biped or tailed_biped. A file of its own because the runner refuses a stage whose tool changed after it was opened: recipes
that name <BODY>_rig_stage.py go on as they are. The check of the range of motion comes with body_rom_stage.py, the same call; this file alone ends at that check.
--document: the same low as low_from_packed.py writes it (from PACKED.npz and the arguments of finalize.py); the rig is then built from it and not from LOW.blend. It is taken only when
export.blend makes of it LOW.blend, byte for byte; a low that was saved by Blender has no such document. Without it UzToolbox reads LOW.blend.
Docs/analysis/blender-free/12-rigs.md."""
import filecmp
import importlib
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path[:0] = [str(ROOT / 'Pipeline/creature'), str(ROOT / 'Pipeline/scene')]
import low_from_packed  # noqa: E402
import toolbox  # noqa: E402
from Pipeline.rig import rig_stage as common  # noqa: E402

NEW, OLD = ROOT / 'Pipeline/rig/body_rig.py', '_rig_blender.py'
STAGES = ('hexapod', 'dome_quadruped', 'serpent', 'hooked_serpent', 'chain_quadruped', 'winged_biped', 'tailed_biped')
by_blender = common.blender
document = None


def build(blend, script, script_args, log, timeout_min):
    """The build by body_rig.py, with the arguments that the stage has for the old builder; any other script goes to `by_blender`."""
    script = Path(script)
    if not script.name.endswith(OLD):
        return by_blender(blend, script, script_args, log, timeout_min)
    argv = [sys.executable, str(NEW), '--body', script.name.removesuffix(OLD), *map(str, script_args)]
    if document:
        argv[argv.index('--low') + 1] = str(document)
    started = time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(argv) + '\n')
        stream.flush()
        run = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        try:
            run.wait(timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':                                    # with the measuring script that it started
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(run.pid)], capture_output=True)
            run.kill()
            raise common.Failed(f'body_rig.py timed out after {timeout_min} min')
    if run.returncode:
        raise common.Failed(f'body_rig.py failed (exit {run.returncode}): ' + ' | '.join(Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-8:]))
    return time.time() - started


def is_the_low(given, low, work):
    """Whether export.blend makes of the document `given` the file `low`, byte for byte."""
    with toolbox.working(work) as folder:
        made = folder / 'again.blend'
        low_from_packed.write(toolbox.uzsource.read(given), made)
        return filecmp.cmp(made, low, shallow=False)


def main(argv=None):
    global document
    body, *rest = sys.argv[1:] if argv is None else argv
    if body not in STAGES:
        print(f'BAD INPUT: {body} is no body of {", ".join(STAGES)}')
        return 2
    document = None
    if '--document' in rest:
        at = rest.index('--document')
        document = Path(rest[at + 1]).resolve()
        del rest[at:at + 2]
        if not is_the_low(document, rest[rest.index('--low') + 1], Path(rest[rest.index('--out') + 1]) / 'document'):
            print(f'BAD INPUT: {document} is not the document of the low')
            return 2
    stage = importlib.import_module(f'Pipeline.rig.{body}_rig_stage')
    common.blender = build
    try:
        return stage.main(rest)
    finally:
        common.blender = by_blender


if __name__ == '__main__':
    raise SystemExit(main())
