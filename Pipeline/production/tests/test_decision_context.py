"""Decision context evidence: creature-local coordination record and computed runner state reach the recipe panel."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import decision_evidence as de  # noqa: E402


class ContextEvidence(unittest.TestCase):
    def setUp(self):
        self.creature = Path(tempfile.mkdtemp()) / "Creatures" / "Humanoids" / "Fixture"
        (self.creature / "Temp" / "coordination").mkdir(parents=True)
        (self.creature / "Project").mkdir()
        self.record = self.creature / "Temp" / "coordination" / "fit-context.json"
        self.record.write_text(json.dumps({"assembly_start": "19:40Z", "methods": 2}), encoding="utf8")

    def tearDown(self):
        shutil.rmtree(self.creature.parents[2])

    def test_loads_hashes_and_labels_untrusted(self):
        c = de.load_context_evidence(self.creature, "Temp/coordination/fit-context.json")
        self.assertEqual(c["path"], "Temp/coordination/fit-context.json")
        self.assertEqual(len(c["sha256"]), 64)
        self.assertEqual(c["data"]["methods"], 2)
        self.assertIn("never approval", c["scope"])

    def test_refuses_outside_scope_non_json_and_oversize(self):
        outside = self.creature / "Project" / "x.json"
        outside.write_text("{}", encoding="utf8")
        with self.assertRaises(ValueError):
            de.load_context_evidence(self.creature, "Project/x.json")
        txt = self.creature / "Temp" / "coordination" / "x.txt"
        txt.write_text("{}", encoding="utf8")
        with self.assertRaises(ValueError):
            de.load_context_evidence(self.creature, "Temp/coordination/x.txt")
        big = self.creature / "Temp" / "coordination" / "big.json"
        big.write_text(json.dumps({"x": "a" * 70000}), encoding="utf8")
        with self.assertRaises(ValueError):
            de.load_context_evidence(self.creature, "Temp/coordination/big.json")

    def test_change_is_detectable(self):
        a = de.load_context_evidence(self.creature, "Temp/coordination/fit-context.json")
        self.record.write_text(json.dumps({"assembly_start": "19:40Z", "methods": 3}), encoding="utf8")
        self.assertNotEqual(a, de.load_context_evidence(self.creature, "Temp/coordination/fit-context.json"))

    def test_build_carries_runner_state_and_context(self):
        recipe = {"kinds": {"garment": {"stages": [{"id": "fit", "mode": "missing"}]}}}
        new = {"kinds": {"garment": {"stages": [{"id": "fit", "mode": "interactive"}]}}}
        state = {"pieces": [{"id": "10-Hat", "kind": "garment", "stages": {"source": {"status": "done", "owner_continued": True}}}],
                 "prior_recipe_adoptions": 0}
        ctx = de.load_context_evidence(self.creature, "Temp/coordination/fit-context.json")
        out = de.build(recipe, new, root=self.creature.parents[2], creature=self.creature, piece="10-Hat", stage="fit",
                       history=[], artifacts={}, runner_state=state, context=ctx)
        self.assertEqual(out["record"]["runner_state"], state)
        self.assertEqual(out["record"]["context_evidence"]["sha256"], ctx["sha256"])
        self.assertIn('"owner_continued": true', out["question"])


if __name__ == "__main__":
    unittest.main()
