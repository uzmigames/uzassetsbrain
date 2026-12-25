import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import concept_rest  # noqa: E402


def png(path, size=(1254, 1254)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.zeros((size[1], size[0], 3), np.uint8)).save(path)


class ConceptRestCase(unittest.TestCase):
    def test_prompt_is_filled_from_the_template_and_dry_run_launches_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'a1'
            for name in ('ref', 'f', 'b', 's'):
                png(Path(tmp) / f'{name}.png', (1024, 1536))
            code = concept_rest.main(['--out', str(out), '--character', 'Wanderer', '--ref', f'{tmp}/ref.png', '--rest-front', f'{tmp}/f.png',
                                      '--rest-back', f'{tmp}/b.png', '--rest-side', f'{tmp}/s.png', '--dry-run'])
            self.assertEqual(code, 0)
            prompt = (out / 'codex' / 'prompt.md').read_text(encoding='utf8')
            self.assertIn('character **Wanderer**', prompt)
            self.assertIn(str(out).replace('\\', '/') + '/images/front.png', prompt)
            self.assertNotIn('{out}', prompt)
            self.assertFalse((out / 'images' / 'receipt.json').exists())

    def test_inputs_must_be_pngs(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'x.png').write_bytes(b'nope')
            args = ['--out', tmp, '--character', 'Z', '--ref', f'{tmp}/x.png', '--rest-front', f'{tmp}/x.png',
                    '--rest-back', f'{tmp}/x.png', '--rest-side', f'{tmp}/x.png', '--dry-run']
            self.assertEqual(concept_rest.main(args), 2)

    def test_output_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            images, failures = concept_rest.check_outputs(out)
            self.assertEqual(failures, ['front: missing', 'back: missing', 'side: missing'])
            png(out / 'images' / 'front.png')
            png(out / 'images' / 'back.png', (640, 640))
            (out / 'images' / 'side.png').write_bytes(b'not a png')
            images, failures = concept_rest.check_outputs(out)
            self.assertEqual(failures, ['back: 640x640 is below 1000 px', 'side: not a PNG'])
            self.assertEqual(images['front']['pixel_size'], [1254, 1254])
            self.assertEqual(len(images['front']['sha256']), 64)

    def test_launch_passes_the_stage_from_the_runner_environment(self):
        argv = []
        old_run, old_env = concept_rest.subprocess.run, os.environ.get('UZ_PRODUCTION_STAGE')

        class Done:
            returncode, stdout, stderr = 0, '{"exit": 0}', ''

        concept_rest.subprocess.run = lambda cmd, **kw: argv.extend(cmd) or Done()
        os.environ['UZ_PRODUCTION_STAGE'] = 'Creatures/Undead/Wanderer|00-Body|concept_rest|1'
        try:
            code, log, seconds, timed_out = concept_rest.launch(Path('/x/a1'), Path('/x/a1/codex/prompt.md'), [Path('/r.png')], 1)
        finally:
            concept_rest.subprocess.run = old_run
            if old_env is None:
                os.environ.pop('UZ_PRODUCTION_STAGE', None)
            else:
                os.environ['UZ_PRODUCTION_STAGE'] = old_env
        self.assertEqual(code, 0)
        self.assertIn('--image-gen', argv)
        self.assertEqual(argv[argv.index('--piece') + 1], '00-Body')
        self.assertEqual(argv[argv.index('--stage') + 1], 'concept_rest')
        self.assertEqual(argv[argv.index('--image') + 1], str(Path('/r.png')))


if __name__ == '__main__':
    unittest.main()
