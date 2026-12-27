"""python -m unittest discover -s Pipeline/knowledge/tests      without the model: a small stand-in makes the vectors"""
import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import knowledge as K

SCRATCH = K.ROOT / '_tmp/knowledge-test'
CARD = '<!-- LESSON_JSON_BEGIN\n%s\nLESSON_JSON_END -->\n# %s\n\n%s\n'


def card(name, title, body, status='active'):
    head = json.dumps({'id': name, 'title': title, 'stages': ['bake'], 'status': status})
    (SCRATCH / 'cards' / f'{name}.md').write_text(CARD % (head, title, body), encoding='utf-8')


class Stand:
    """Two directions: what speaks of wool, and everything else."""
    def __init__(self):
        self.asked = 0

    def __call__(self, texts, kind):
        import numpy
        self.asked += len(texts)
        return numpy.array([[1, 0] if 'wool' in t or 'ovelha' in t else [0, 1] for t in texts], 'float32')


class KnowledgeTest(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        (SCRATCH / 'cards').mkdir(parents=True)
        self.db = SCRATCH / 'brain.db'
        card('bake-dark-seam', 'A dark seam after the bake', 'The padding was too small.')
        card('hair-wool', 'The wool looks like noodles', 'Curls need a core.')
        card('old-one', 'A dark seam, the old belief', 'Wrong.', status='superseded')
        (SCRATCH / 'cards/README.md').write_text('# Lessons\n\n```\n' + CARD % ('{"id": "example", "title": "x", "status": "active"}', 'x', 'y') + '```\n', encoding='utf-8')

    def tearDown(self):
        shutil.rmtree(SCRATCH, ignore_errors=True)

    def build(self, embed=None):
        return K.build(self.db, SCRATCH / 'cards', embed)

    def test_the_readme_and_overturned_cards_stay_out(self):
        self.assertEqual(self.build()['lessons'], 2)

    def test_words_alone_answer_without_a_model(self):
        self.build()
        know = K.Knowledge(self.db)
        self.assertEqual(know.search('dark seams'), ['bake-dark-seam'])
        self.assertIn('padding', know.read('bake-dark-seam'))
        self.assertIsNone(know.read('nothing'))
        self.assertEqual(know.search('" OR ( * a'), [])

    def test_sense_finds_what_shares_no_word(self):
        stand = Stand()
        self.build(stand)
        self.assertEqual(K.Knowledge(self.db, stand).search('ovelha estranha')[0], 'hair-wool')

    def test_only_changed_text_is_embedded_again(self):
        stand = Stand()
        self.assertEqual(self.build(stand)['new vectors'], 4)
        card('bake-dark-seam', 'A dark seam after the bake', 'The padding was one texel.')
        self.assertEqual(self.build(stand)['new vectors'], 1)

    def test_every_question_names_a_lesson_that_exists(self):
        ids = {c['id'] for c in K.cards()}
        self.assertEqual([q['id'] for q in json.loads(K.QUESTIONS.read_text(encoding='utf-8')) if q['id'] not in ids], [])


if __name__ == '__main__':
    unittest.main()
