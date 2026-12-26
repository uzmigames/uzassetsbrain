<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-stage-time-and-cycle-budget",
 "title": "Every stage has an expected time, a hard box and a number of attempts",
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
   "scope": "run.py status --times: wall time and attempts per stage against the targets of Docs/Production-Spec.md"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# Every stage has an expected time, a hard box and a number of attempts

**Symptom.** Six days without a painted creature. Low/UV had used 15 attempts (12:21 of wall time), the bake 12 (18:51) and a further day of diagnosis with three failed methods; a paint attempt had stayed open for 120 hours.

**Cause.** The recipe allowed 2 attempts and 2 hours per stage, but the limit was lifted again and again, the recipe was changed 7 times (13 invalidations), and the reviews failed on cosmetic close-ups. Work outside the runner was not counted at all.

**Fix.** Each stage has an expected time, a hard limit and a number of attempts. Diagnosis, tools, reviews and waiting count against it. Two failures of the same kind change the method, never add a third patch. Cosmetic items that only show in close-up are recorded and never block.

**Check.** `run.py status --times` at every report.

**Changed since.** The box holds for diagnosis, low, UV and bake, not for the paint: a paint that was closed by its time and passed the numbers was refused as flat. It ends when it stands beside the approved pieces ([process-start-from-the-approved-piece](process-start-from-the-approved-piece.md)).

**Limit.** The runner does not close an open attempt when its time is over; whoever coordinates has to.
