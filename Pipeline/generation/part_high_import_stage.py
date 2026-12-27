"""python Pipeline/generation/part_high_import_stage.py --out OUT --piece PIECE --manifest PARTS-PLAN.json --submit-only|--finish|--generate
The stage `source` of a new recipe: part_high_stage.py as it is (plan entry, repair record, generation once, boards, report), with the GLB imported by part_high_import.py, without Blender.
A file of its own because the runner refuses a stage whose tool changed after it was opened: recipes that name part_high_stage.py go on as they are. `mirror_pair` is refused before
anything is generated; `donor` and `modeled` entries still start anatomy_detail_high_blender.py. Docs/analysis/blender-free/11-high-import.md."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.generation import part_high_stage as stage  # noqa: E402

OLD, NEW = (ROOT / 'Pipeline/generation' / name for name in ('part_high_import_blender.py', 'part_high_import.py'))
check_item, run_bounded = stage.check_item, stage.run_bounded


def checked(item):
    if item.get('mirror_pair'):
        raise ValueError('mirror_pair is not carried over to the import without Blender: mirror the GLB first and name it as authored_glb')
    return check_item(item)


def bounded(argv, env, log, timeout):
    """The import by the new tool, with the arguments that the stage has for the old one; any other script as it was."""
    argv = [str(a) for a in argv]
    if str(OLD) in argv:
        argv = [sys.executable, str(NEW), *argv[argv.index('--') + 1:]]
    return run_bounded(argv, env, log, timeout)


def main(argv=None):
    stage.check_item, stage.run_bounded = checked, bounded
    return stage.main(argv)


if __name__ == '__main__':
    raise SystemExit(main())
