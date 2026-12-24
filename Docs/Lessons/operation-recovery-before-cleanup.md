<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-recovery-before-cleanup",
 "title": "Clean up only after preserving and testing recovery",
 "stages": [
  "operation",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "every input of the piece has a durable copy before any cleanup; nothing in a record points into a scratch folder"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "regenerate the whole chain only from durable files and compare byte by byte with the outputs in use before deleting the caches"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Clean up only after preserving and testing recovery

**Symptom.** After a cleanup, recipe, seeds, inputs or evidence existed only in a chat, a cache or nowhere.

**Cause.** A final image or a list of layer names does not reproduce the state of a piece.

**Fix.** Before a cleanup, move the sources, masks and the recipe to a durable place, and prove the recovery: make the maps again from those files alone and compare.

**What the first test found.** The masks of three pieces were generated again only from durable files. The first result differed in 4 of 15 masks: the recipe left out `--iterations 40`, and the tool's default is 120. With the parameter written down, all of them were identical byte by byte. The review of the deletion list had also found two construction inputs without a copy, reports that pointed into the scratch folder and a checkpoint cited from inside a scene.

**Check.** Opening the scene and checking hashes does not prove that a recipe is complete. Only a compared regeneration does. Every parameter that is not the default goes into the recipe.

**Limit.** A hash identifies content, it does not store it.
