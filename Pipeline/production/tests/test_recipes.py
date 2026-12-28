"""The recipe of a new creature: the runner takes it, what it names exists, and nothing in it starts Blender."""
import json
import re
import unittest

import test_run as fixture
from test_run import HERE, image, run

RECIPES = sorted((HERE.parents[1] / 'recipes').glob('*.json'))
REPO = HERE.parents[3]
STAGES = ['source', 'regions', 'low_uv', 'bake', 'paint', 'rig', 'engine_check', 'final']


def strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [text for item in value for text in strings(item)]
    return [value] if isinstance(value, str) else []


class RecipeFilesCase(unittest.TestCase):
    def setUp(self):
        self.recipes = {path.stem: json.loads(path.read_text(encoding='utf8')) for path in RECIPES}

    def stages(self):
        for name, recipe in self.recipes.items():
            for stage in recipe['kinds']['body']['stages']:
                yield name, recipe, stage

    def test_one_recipe_for_every_archetype_with_eight_stages(self):
        self.assertEqual(set(self.recipes), {'creature'})
        for name, recipe in self.recipes.items():
            self.assertEqual((recipe['archetype'], recipe['reviews']), (name, 'lean'))
            self.assertEqual([s['id'] for s in recipe['kinds']['body']['stages']], STAGES, name)

    def test_every_file_they_name_exists(self):
        for name, recipe in self.recipes.items():
            for path in set(re.findall(r'(?:Pipeline|Docs|SmartMaterials|\.claude)/[\w./-]+\.\w+', json.dumps(recipe))):
                self.assertTrue((REPO / path).is_file(), f'{name}: {path}')

    def test_no_script_of_blender(self):
        for name, recipe in self.recipes.items():
            self.assertEqual(re.findall(r'[\w/]*blender[\w/]*\.py', json.dumps(recipe)), [], name)

    def test_no_pinned_hash_no_place_of_one_computer(self):
        for name, recipe in self.recipes.items():
            text = json.dumps(recipe)
            self.assertIsNone(re.search(r'[0-9a-f]{40}|\b[A-Z]:[/\\]', text), name)

    def test_every_placeholder_is_filled(self):
        for name, recipe, stage in self.stages():
            before = recipe['kinds']['body']['stages'][:STAGES.index(stage['id'])]
            made = {f"{s['id']}.{key}" for s in before for key in s['outputs']}
            for text in strings(stage):
                for kind, key in re.findall(r'\{(in|param|ref):([\w.]+)\}', text):
                    known = {'in': made, 'param': set(stage.get('params', {})), 'ref': set(recipe['required_refs'])}[kind]
                    self.assertIn(key, known, f"{name}/{stage['id']}")

    def test_every_option_of_a_command_is_known_to_its_script(self):
        for name, _, stage in self.stages():
            commands = [' '.join(stage['argv'])] if 'argv' in stage else \
                [c for text in stage['instructions'] for c in re.findall(r'\{python\} Pipeline/.*?(?= \. |$)', text)]
            for command in commands:
                script = re.search(r'Pipeline/[\w/]+\.py', command)[0]
                source = (REPO / script).read_text(encoding='utf8')
                if re.search(r'/body_(rig|rom|anim)_stage\.py$', script):       # the stage of the body named first reads the options
                    source += ''.join(p.read_text(encoding='utf8') for p in sorted((REPO / 'Pipeline/rig').glob('*_stage.py')))
                for module in re.findall(r'^\s*(?:from Pipeline\.\w+ )?import (\w+)', source, re.M):
                    handed = (REPO / script).with_name(f"{module}.py")          # a stage may hand its options on to a neighbour
                    source += handed.read_text(encoding='utf8') if handed.is_file() else ''
                for option in re.findall(r' (--[a-z][a-z0-9-]*)', command):
                    self.assertIn(f"'{option}'", source, f"{name}/{stage['id']}: {script} {option}")


class RecipeInitCase(unittest.TestCase):
    setUp = fixture.RunCase.setUp
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe

    def test_the_runner_starts_a_creature_with_each_recipe(self):
        run.RECIPES = HERE.parents[1] / 'recipes'
        for path in RECIPES:
            creature = self.dir / 'Creatures/Test' / path.stem.title()
            refs = {}
            for index, view in enumerate(('canonical', 'front', 'back', 'left', 'right')):
                refs[view] = f'Concept/{view}.png'
                image(creature / refs[view], (index * 30, 0, 0))
            for name in ('parts_plan', 'contract'):
                refs[name] = f'Concept/{name}.json'
                (creature / refs[name]).write_text('{"construction_counts": {"legs": 4}}', encoding='utf8')
            run.init(str(creature), path.stem, ['00-Body:body:Body'], [f'{k}={v}' for k, v in refs.items()])
            p = run.Production(creature)
            self.assertEqual([(piece, stage) for piece, stage, _ in p.available()], [('00-Body', 'source')], path.stem)
            out = p.attempt_dir('00-Body', 'source', 1)
            argv = [p.expand(a, '00-Body', 'source', out, {}) for a in p.stage_def('00-Body', 'source')['argv']]
            self.assertEqual(argv[argv.index('--manifest') + 1], str(creature / 'Concept/parts_plan.json'))
            self.assertEqual(p.review_def('00-Body', 'source')['reviewers'], ['claude-fable-5-2'])
            self.assertEqual(p.events[0]['data']['recipe'], f'Pipeline/production/recipes/{path.name}')


if __name__ == '__main__':
    unittest.main()
