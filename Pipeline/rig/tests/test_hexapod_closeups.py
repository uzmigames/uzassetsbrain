import unittest
from pathlib import Path

from PIL import Image

from Pipeline.rig import hexapod_closeups as closeups


class CloseUps(unittest.TestCase):
    def setUp(self):
        self.folder = Path(__file__).parent                 # two small files, removed after each test
        w, h = closeups.TILE
        sheet = Image.new('RGB', (closeups.FRAMES * w, closeups.TITLE + 2 * h))
        for i in range(closeups.FRAMES):                     # side view black, three-quarter view a grey of its own per frame
            sheet.paste((20 * (i + 1),) * 3, (i * w, closeups.TITLE + h, (i + 1) * w, closeups.TITLE + 2 * h))
        sheet.save(self.folder / 'anim-closeup_test.png')

    def tearDown(self):
        for name in ('anim-closeup_test.png', 'closeup_test.jpg'):
            (self.folder / name).unlink(missing_ok=True)

    def test_the_twelve_three_quarter_frames_in_order(self):
        out = self.folder / 'closeup_test.jpg'
        closeups.sheet(self.folder, ['closeup_test'], closeups.HEAD, (170, 140), 6, out)
        with Image.open(out) as image:
            seen = [image.getpixel((i % 6 * 170 + 85, 18 + i // 6 * 140 + 70))[0] for i in range(12)]
        for i, value in enumerate(seen):
            self.assertAlmostEqual(value, 20 * (i + 1), delta=3)

    def test_a_sheet_run_py_would_shrink_is_refused(self):
        with self.assertRaises(SystemExit):
            closeups.sheet(self.folder, ['closeup_test'] * 4, closeups.HEAD, (170, 140), 6, self.folder / 'closeup_test.jpg')


if __name__ == '__main__':
    unittest.main()
