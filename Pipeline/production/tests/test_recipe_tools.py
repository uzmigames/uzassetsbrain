"""The recipes a new model can take name tools that exist: a script that is archived has to leave them in the same step.

A recipe that a creature has registered is held by its hash and stays as it was; its next version is here."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECIPES = ROOT / 'Pipeline/production/recipes'
SCRIPT = re.compile(r'(?<![\w/])Pipeline/[\w/.-]+\.(?:py|sh)\b')


def open_recipes():
    dated = [p for p in RECIPES.glob('*.json') if (m := re.search(r'_(20\d{6})$', p.stem)) and m[1] >= '20261225']
    return [RECIPES / 'creature.json', *sorted(dated)]  # the first is the runner's default


class RecipeToolsCase(unittest.TestCase):
    def test_every_script_that_an_open_recipe_names_exists(self):
        recipes = open_recipes()
        self.assertTrue(recipes)
        for path in recipes:
            text = path.read_text(encoding='utf-8')
            missing = sorted({s for s in SCRIPT.findall(text) if not (ROOT / s).is_file()})
            self.assertEqual(missing, [], path.name)

    def test_every_input_of_a_stage_is_an_output_of_the_stage_it_names(self):
        for path in open_recipes():
            for kind, d in json.loads(path.read_text(encoding='utf-8'))['kinds'].items():
                outputs = {s['id']: s.get('outputs', {}) for s in d['stages']}
                for s in d['stages']:
                    for a, b in re.findall(r'\{in:([^}]+)\}|"input:([^"]+)"', json.dumps(s)):
                        stage, _, name = (a or b).partition('.')
                        self.assertIn(name, outputs.get(stage, {}), (path.name, kind, s['id'], a or b))


if __name__ == '__main__':
    unittest.main()
