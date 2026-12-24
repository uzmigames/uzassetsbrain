<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-restart-carries-repairs",
 "title": "A restart keeps the repairs of the old run",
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
   "scope": "the list of repairs of the old run against the entries of the new plan, before the new plan is used"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-11-02"
}
LESSON_JSON_END -->
# A restart keeps the repairs of the old run

**Symptom.** A character was started again with new references. Its new plan listed a method for the eyes that the tool refuses, the same one on which the old run had already failed twice, and an attempt was lost.

**Cause.** The old run had cured it with a repair. The repairs were archived together with the old run, and nobody carried them into the new plan.

**Fix.** Before a restart writes the new plan, list the repairs of the old run and fold into it every one that is not a defect of the old references: a method, a donor, a fallback for a pair. A restart means new references, not a return of cured tool errors.

**Check.** The list of old repairs against the new plan, entry by entry.
