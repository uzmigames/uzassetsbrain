<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-a-long-run-writes-each-piece-when-it-is-done",
 "title": "A long export that writes everything at its end lost all of it when the shell that started it reached its limit",
 "stages": [
  "export",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before a chain is started in the background: the sum of its measured steps against the limit of the shell; after it: the time stamps of the files it should have written"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A long export that writes everything at its end lost all of it when the shell that started it reached its limit

**Symptom.** A background chain of three steps (build of a whole set, each piece checked alone, export for the viewer) was stopped after 40 minutes by the time limit of the shell that had started it. Nothing had been written: the viewer still showed the state before, and the faults the run had cured were reported as still there.

**Cause.** Two things together. The export reduced every piece and wrote all files in its last step, so a stop one minute before the end left as little as a stop in the first minute. And the limit had been set from the time of the fast path, while a change of that day sent nearly every piece through the slow reduction: 15 minutes in place of 2.

**Fix.** Each piece is written when it is done, and a second start skips the pieces whose file is newer than their source. The limit of a chain is the sum of its measured steps with a margin, and the three steps are started one by one when each may be needed alone.

**Check.** The time stamps of the output against the start of the run, before anything is said about what the viewer shows.

**Where it stops being true.** A set whose files must change together (one whole that names its pieces) writes those names last; the pieces themselves can still be written one by one.
