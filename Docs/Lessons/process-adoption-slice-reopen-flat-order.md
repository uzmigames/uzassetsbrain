<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-adoption-slice-reopen-flat-order",
 "title": "After a recipe change, compare the runner's status before and after: only the changed stages and what follows them may reopen",
 "stages": [
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "run.py status before and after the change of the recipe"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-28"
}
LESSON_JSON_END -->
# After a recipe change, compare the runner's status before and after: only the changed stages and what follows them may reopen

**Symptom.** A new version of a recipe changed only the low/UV review of one piece. Adopting it reopened the accepted source and fit of three other pieces and the assembled high.

**Cause.** The runner reopened every stage after the first change in one flat list of all pieces' stages. That order is right only when the other pieces need the changed one (`lanes.requires` in the recipe).

**Fix.** The runner now applies the rule across pieces only when some lane requires the changed piece; otherwise each piece reopens from its own first changed stage. `run.py restore-adoption CREATURE` undoes invalidations that an adoption should not have made.

**Check.** Before a recipe changes, list the stages whose definition changes, then compare `run.py status` before and after. Only those stages, and the later stages of the same pieces, may change state.
