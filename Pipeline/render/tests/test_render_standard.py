"""The one light of every comparison: it makes itself where it is missing, and a grey card of 18 % comes out as sRGB 118."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')


@unittest.skipUnless(BLENDER.is_file(), 'Blender is not installed')
class RenderStandard(unittest.TestCase):
    def test_the_light_is_made_and_the_card_is_exact(self):
        (ROOT / '_tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / '_tmp') as folder:
            config = Path(folder) / 'standard.json'
            shutil.copy2(HERE.parent / 'Render-Comparison-Standard.json', config)
            picture = Path(folder) / 'card.png'
            run = subprocess.run([str(BLENDER), '-b', '--factory-startup', '--python-exit-code', '2', '--python',
                                  str(HERE / 'render_standard_fixture.py'), '--', str(config), str(picture)],
                                 capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr[-2000:])
            self.assertTrue((Path(folder) / 'HDRI/ref-match.exr').is_file())
            evidence = json.loads(next(l for l in run.stdout.splitlines() if l.startswith('EVIDENCE '))[9:])
            self.assertEqual((evidence['preset'], evidence['environment']['camera_relative']), ('ref_match', True))
            image = np.asarray(Image.open(picture))
            code = image[8, 8, 0] / (257 if image.dtype == np.uint16 else 1)
            self.assertAlmostEqual(float(code), 118, delta=1)


if __name__ == '__main__':
    unittest.main()
