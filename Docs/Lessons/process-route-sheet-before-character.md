<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-route-sheet-before-character",
 "title": "A new character moves only through the production runner; a stage without a proven tool blocks",
 "stages": [
  "process"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "production-run",
   "cost": "cheap",
   "scope": "python Pipeline/production/run.py status <Creature> at the start of every work block and before every report"
  },
  {
   "check": "qa-gate-rigid-fit",
   "cost": "cheap",
   "scope": "every placed garment or part against its source"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-12"
}
LESSON_JSON_END -->
# A new character moves only through the production runner; a stage without a proven tool blocks

**Symptom.** About 20 hours of work on one character ended with a body painted on a bake that at first had no high, an outfit with a shattered belt, and no rig. Every one of these failures was already forbidden in the written rules.

**Cause.** No route was fixed before the generation, so the method of each stage was invented on the spot; no rest pose was chosen; gate verdicts were reports that nothing consumed; the limit on repairs started again with every new session; a tool that already existed for the belt was found and not used. Rules in prose are not read at the moment of the decision.

**Fix.** `Pipeline/production/run.py` owns the state (a hash-chained `Project/production.json`) and runs a recipe: one current stage per piece, one method with fixed parameters, gates, a fixed checklist for the review, a limited number of attempts and a time box per stage. A stage without a proven tool blocks. The hook `Pipeline/production/guard_hook.py` refuses writes into a character in production outside the runner.

**Check.** `run.py status` at the start of every work block and before every report.

**Limit.** Scripts of your own can go past the runner; what they make is diagnosis until it is registered. Exporting, converting or showing a model that is ready needs no runner.
