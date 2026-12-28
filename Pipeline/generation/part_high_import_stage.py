"""python Pipeline/generation/part_high_import_stage.py --out OUT --piece PIECE --manifest PARTS-PLAN.json --submit-only|--finish|--generate
The name by which the newer recipes start the stage `source`: part_high_stage.py, which imports the GLB with part_high_import.py, without Blender."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.generation import part_high_stage as stage  # noqa: E402

if __name__ == '__main__':
    raise SystemExit(stage.main())
