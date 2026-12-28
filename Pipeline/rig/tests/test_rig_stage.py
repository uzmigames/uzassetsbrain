"""How the stages start their tools: Blender is refused with the name of what does it now, a Python tool gets the document in place of the .blend.
Run: python -m unittest discover -s Pipeline/rig/tests -p test_rig_stage.py"""
import importlib.util
import shutil
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
spec = importlib.util.spec_from_file_location('rig_stage_alone', HERE.parents[1] / 'rig_stage.py')      # a copy of its own: body_anim_stage.py puts its tools into the shared one
rig_stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rig_stage)

ROOT = HERE.parents[3]
NOW = {'chain_quadruped_rig_blender.py': 'body_rom_stage.py', 'hexapod_rig_blender.py': 'body_rom_stage.py', 'tailed_biped_rig_blender.py': 'body_rom_stage.py', 'winged_biped_rig_blender.py': 'body_rom_stage.py',
       'quadruped_rom_blender.py': 'body_rom_stage.py', 'chain_quadruped_anim_blender.py': 'body_anim_stage.py', 'tailed_biped_anim_blender.py': 'body_anim_stage.py',
       'hexapod_anim_review_blender.py': 'body_anim_stage.py', 'winged_biped_review_blender.py': 'body_anim_stage.py', 'hooked_serpent_looks_blender.py': 'hooked_serpent_looks.py',
       'something_of_a_creature.py': 'Pipeline/archive/blender/README.md'}


class RigStage(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/test-rig-stage'
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)

    def test_an_archived_tool_is_refused_with_the_name_of_the_new_one(self):
        for name, now in NOW.items():
            with self.subTest(name), self.assertRaises(rig_stage.Failed) as why:
                rig_stage.blender(None, HERE.parents[1] / name, ['--out', self.out], self.out / 'log', 1)
            self.assertIn(name, str(why.exception))
            self.assertIn(now, str(why.exception))
            self.assertTrue((HERE.parents[1] / now).is_file() or (ROOT / now).is_file(), now)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_a_python_tool_reads_the_document_beside_the_blend(self):
        tool = self.out / 'tool.py'
        tool.write_text('import sys\nprint(sys.argv[1:])\nsys.exit(sys.argv[-1] == "no")', encoding='utf8')
        for name in ('with.blend', 'with.uzsource', 'without.blend'):
            (self.out / name).write_text('x')
        seconds = rig_stage.python(tool, ['--rig', self.out / 'with.blend', '--log', self.out / 'without.blend', 'yes'], self.out / 'log', 1)
        told = (self.out / 'log').read_text(encoding='utf8')
        self.assertGreater(seconds, 0)
        self.assertIn('with.uzsource', told)
        self.assertIn('without.blend', told)
        with self.assertRaises(rig_stage.Failed):
            rig_stage.python(tool, ['--rig', self.out / 'without.blend', 'no'], self.out / 'log', 1)


if __name__ == '__main__':
    unittest.main()
