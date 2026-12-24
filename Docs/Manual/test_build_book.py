"""Smoke test of build_book.py: part order, missing-file detection, output assembly.
python -m unittest discover -s Docs/Manual -p "test_*.py"
"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(module_dir):
    spec = importlib.util.spec_from_file_location('build_book_under_test', HERE / 'build_book.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.HERE = module_dir
    mod.OUT = module_dir / 'out.md'
    return mod


class BuildBook(unittest.TestCase):
    def make(self, chapters, appendices=True, front=True):
        scratch = HERE.parents[1] / '_tmp'                      # inside the project, never the system temp folder
        scratch.mkdir(exist_ok=True)
        d = Path(tempfile.mkdtemp(dir=scratch))
        self.addCleanup(shutil.rmtree, d, True)
        if front:
            (d / '00-apresentacao.md').write_text('# Livro\n' + 'x' * 300, encoding='utf-8')
        for n in chapters:
            (d / f'{n:02d}-cap.md').write_text(f'# Capítulo {n}\n' + 'y' * 300, encoding='utf-8')
        if appendices:
            for a in ('A-glossario.md', 'B-checklists.md', 'C-ferramentas.md'):
                (d / a).write_text('# Apêndice\n' + 'z' * 300, encoding='utf-8')
        return d

    def test_order_and_output(self):
        d = self.make([1, 2, 3])
        mod = load(d)
        self.assertEqual([p.name for p in mod.parts()][:4], ['00-apresentacao.md', '01-cap.md', '02-cap.md', '03-cap.md'])
        self.assertEqual(mod.main([]), 0)
        text = (d / 'out.md').read_text(encoding='utf-8')
        self.assertLess(text.index('# Capítulo 1'), text.index('# Capítulo 2'))
        self.assertEqual(text.count('page-break-after'), 6)

    def test_gap_in_numbering_fails(self):
        d = self.make([1, 3])
        with self.assertRaises(SystemExit):
            load(d).parts()

    def test_only_the_unused_number_may_be_left_out(self):
        self.assertEqual(len(load(self.make([n for n in range(1, 25) if n != 22])).parts()), 1 + 23 + 3)
        with self.assertRaises(SystemExit):
            load(self.make([n for n in range(1, 25) if n not in (21, 22)])).parts()

    def test_missing_appendix_fails(self):
        d = self.make([1], appendices=False)
        with self.assertRaises(SystemExit):
            load(d).main(['--check'])

    def test_real_folder_check(self):
        self.assertEqual(load(HERE).main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
