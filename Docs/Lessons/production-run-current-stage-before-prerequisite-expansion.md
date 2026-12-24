<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "production-run-current-stage-before-prerequisite-expansion",
 "title": "References come before the 3D of a character, even when the runner offers the next stage",
 "stages": [
  "references",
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
   "scope": "run.py references: the package of pictures and the contract are registered before the first 3D stage"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-13"
}
LESSON_JSON_END -->
# References come before the 3D of a character, even when the runner offers the next stage

**Symptom.** A character's base body was started although its reference package did not exist. The concept showed it fully dressed and said nothing about the anatomy below.

**Cause.** The runner offered a next step, and an available command was taken for permission. Before that, time had gone into finishing the tools of the last stages while the character had no base.

**Fix.** Make and review the reference package first, then run the stage the runner permits and look at its saved result. `run.py references` checks the package and the contract; missing or changed evidence blocks the stages. A stage without a tool stays blocked; its tool is built to the minimum that the current stage needs.

**What the package must hold.** Front, back and side in the rest pose, face and hands where they are seen, reusable equipment by itself. **Not** the anatomy that is never seen: a monster whose clothes never come off needs head, neck and hands with a hidden overlap, not a body under the robe.

**Check.** `run.py references CREATURE` before the first `next`.
