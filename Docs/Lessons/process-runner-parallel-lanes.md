<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-runner-parallel-lanes",
 "title": "Parallel lanes of the runner: one command per piece; a lost result is recovered with submit, never with a new attempt",
 "stages": [
  "process",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "production-run",
   "cost": "cheap",
   "scope": "run.py status: no open attempt whose outputs are complete; no two commands on the same piece"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-15"
}
LESSON_JSON_END -->
# Parallel lanes of the runner: one command per piece; a lost result is recovered with submit, never with a new attempt

**Symptom.** The sources of six parts were started side by side. The runner refused every write that followed another command's write; three commands left empty attempt folders, and two finished a paid generation and lost the result at the last write.

**Cause.** The runner took any change of `production.json` under a running command for a conflict, also when it came from another piece.

**Fix.** It now adopts events that another command appended for other pieces; a change to the same piece, a global event or a rewritten log still blocks. An empty attempt folder is used again. An attempt whose tool has finished (log, every output and every verdict present) is closed with `run.py submit CREATURE --piece P`.

**Rules.**
- Parallel lanes of different pieces are safe; never run two commands on the same piece.
- Recover a lost result with `submit`, never with a new attempt: a new attempt pays for the generation again.
- Look into a production folder with file tools; the guard refuses shell commands that `cd` into `Project/`.

**Check.** `run.py status` before a new attempt is opened.
