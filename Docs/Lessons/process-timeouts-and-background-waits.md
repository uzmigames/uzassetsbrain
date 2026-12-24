<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-timeouts-and-background-waits",
 "title": "Every tool runs under its own timeout; long jobs run in the background, never in a foreground wait loop",
 "stages": [
  "operation",
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "run.py status: no stage shows a timeout count above 0 without a recorded cause"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-12"
}
LESSON_JSON_END -->
# Every tool runs under its own timeout; long jobs run in the background, never in a foreground wait loop

**Symptom.** An agent waited 7 of its 15 active hours. A projection hung and was run four times for 10 minutes each until a fault trace showed the hang, then took 6 s; a bake hung for 51 minutes, while the same sets baked one at a time in 88 s. 31 waits in the foreground (`sleep` and `until` loops) kept the agent from doing anything else.

**Cause.** A hang looks like work. Without a timeout of the size of the step, the only signal is the end of the time box; and a poll loop in the foreground turns a background wait into the agent's own idle time.

**Fix.**
- Each tool and each gate has a `timeout_min` of the size its pilot measured. The runner uses the smaller of that and the rest of the time box; a gate has 60 min by default. On timeout the whole process tree is killed, and the attempt is recorded as a failure of the infrastructure with the tail of its log. The attempt is spent: do not start it again with the same inputs.
- Long jobs run in the background with a notice at the end. The guard hook refuses, in the foreground, a shell loop that sleeps and any single sleep over 60 s.
- Before an attempt is opened, compare the whole expected run, with check and review, with the time that is left. An attempt with 7 minutes left for a tool of 8 minutes is lost, although its result was good.

**Check.** `run.py status` shows the clock of every started stage: wall time, tool time, attempts, timeouts, time box.

**Limit.** The hook reads the text of the command: a wait inside a Python one-liner is not seen, and a loop inside a quoted string is refused.
