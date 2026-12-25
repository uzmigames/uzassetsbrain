"""catalog.py on a small tree of its own: what it finds, what it refuses, and that it runs nothing. python -m unittest Pipeline.catalog.test_catalog"""
from copy import deepcopy
import contextlib
import io
import json
from pathlib import Path
import shutil
import unittest
from uuid import uuid4

from Pipeline.catalog import catalog

CONTRACT = {'schema': 2, 'id': 'fit-shoulder', 'stages': ['fit', 'qa'], 'status': 'candidate', 'runtime': 'Python 3',
            'inputs': {'mesh': 'surface in mètres'}, 'outputs': {'file': 'position of the piece'}, 'effects': {'files': 'output only'},
            'usage': 'python tool.py # rigid fit of the shoulder pad', 'limits': ['a silhouette does not approve depth']}
LESSON = {'schema': 2, 'id': 'fit-shoulder-depth', 'title': 'Shoulder pad without depth', 'stages': ['fit'], 'archetypes': ['plate-armour'],
          'cause': 'confirmed', 'fix': 'validated', 'checks': [{'check': 'visual', 'scope': 'from the side', 'cost': 'cheap'}], 'rule': None,
          'sources': [], 'recurrences': 1, 'status': 'active', 'author': 'test', 'date': '2026-01-02'}


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.root = catalog.ROOT / '_tmp/catalog-tests' / uuid4().hex
        self.addCleanup(shutil.rmtree, self.root)
        self.tool('fit/pad.py', CONTRACT)
        self.tool('fit/plain.py')
        self.lesson()
        self.write('SmartMaterials/Common/Old_Iron/material.json', json.dumps({'title': 'Rusted iron', 'use': 'hinges', 'not_for': 'blades'}))
        self.write('Pipeline/production/recipes/quadruped.json', '{}')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def tool(self, name, contract=None, block=None):
        block = block if block is not None else json.dumps(contract) if contract else None
        header = f'CATALOG_JSON_BEGIN\n{block}\nCATALOG_JSON_END\n' if block is not None else ''
        self.write(f'Pipeline/{name}', f'"""Seats a pad.\n\nCloses the gap at the collar.\n{header}"""\nraise AssertionError("a tool that is listed must not run")\n')

    def lesson(self, name='fit-shoulder-depth', body='**Symptom.** The pad floats.', **changes):
        self.write(f'Docs/Lessons/{name}.md', f'<!-- LESSON_JSON_BEGIN\n{json.dumps({**LESSON, **changes})}\nLESSON_JSON_END -->\n{body}\n')

    def problems(self):
        return [p['message'] for p in catalog.build(self.root)['problems']]

    def found(self, *terms, **how):
        return [r['id'] or r['path'] for r in catalog.search(catalog.build(self.root), terms, **how)]

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = catalog.main(list(args), root=self.root)
        return code, out.getvalue()

    def test_counts_and_no_problem(self):
        code, out = self.run_main('build')
        self.assertEqual((code, out.strip()), (0, '2 tools; 1 lessons; 1 materials; 1 recipes; 0 problems'))
        self.assertFalse(list(self.root.glob('**/catalog.json')))

    def test_search_by_words_accents_type_and_stage(self):
        self.assertEqual(self.found('SHOULDER', 'metres'), ['fit-shoulder'])
        self.assertEqual(self.found('collar', 'gap'), ['fit-shoulder', 'Pipeline/fit/plain.py'])       # the whole docstring counts
        self.assertEqual(self.found('floats'), ['fit-shoulder-depth'])
        self.assertEqual(self.found('hinges', kind='material'), ['Old_Iron'])
        self.assertEqual(self.found(kind='recipe'), ['quadruped'])
        self.assertEqual(set(self.found(stage='fit')), {'fit-shoulder', 'Pipeline/fit/plain.py', 'fit-shoulder-depth'})   # without a header the stage is the folder
        self.assertEqual(self.found('shoulder', 'nowhere'), [])

    def test_history_only_when_asked(self):
        self.lesson(status='superseded')
        self.assertEqual(self.found('floats'), [])
        self.assertEqual(self.found('floats', history=True), ['fit-shoulder-depth'])

    def test_one_line_per_result_and_json(self):
        self.tool('fit/pad.py', {**CONTRACT, 'usage': 'first\nsecond'})
        code, out = self.run_main('search', 'shoulder', '--type', 'tool')
        self.assertEqual((code, len(out.splitlines())), (0, 1))
        self.assertEqual(json.loads(self.run_main('search', 'shoulder', '--type', 'tool', '--json')[1])[0]['id'], 'fit-shoulder')

    def test_a_bad_header_is_a_problem_and_is_not_suggested(self):
        for change, text in (({'usage': ''}, 'usage'), ({'status': 'good'}, 'status'), ({'stages': []}, 'stages'), ({'schema': 1}, 'schema')):
            with self.subTest(text):
                self.tool('fit/pad.py', {**deepcopy(CONTRACT), **change})
                self.assertTrue(any(text in p for p in self.problems()))
                self.assertNotIn('fit-shoulder', self.found('shoulder', kind='tool'))
        self.tool('fit/pad.py', block='{"id": 1, "id": 2}')
        self.assertTrue(any('duplicate JSON key' in p for p in self.problems()))
        self.assertEqual(self.run_main('build')[0], 1)

    def test_the_same_id_twice(self):
        self.tool('fit/other.py', CONTRACT)
        self.assertTrue(any('duplicate id: fit-shoulder' in p for p in self.problems()))

    def test_a_bad_lesson(self):
        for change, text in (({'cause': 'maybe'}, 'cause'), ({'checks': []}, 'checks'), ({'checks': [{'check': 'rm', 'scope': 'x', 'cost': 'cheap'}]}, 'unknown check'),
                             ({'date': '2026-13-01'}, 'date'), ({'id': 'other-name'}, 'slug'), ({'sources': ['Docs/none.md']}, 'missing source')):
            with self.subTest(text):
                self.lesson(**change)
                self.assertTrue(any(text in p for p in self.problems()), self.problems())
        self.lesson(sources=['https://example.org/a'])
        self.assertEqual(self.problems(), [])

    def test_the_lists_of_this_repository_are_well_formed(self):
        self.assertEqual(catalog.build()['problems'], [])


if __name__ == '__main__':
    unittest.main()
