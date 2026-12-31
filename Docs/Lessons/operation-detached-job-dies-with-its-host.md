<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-detached-job-dies-with-its-host",
 "title": "A detached job still ends with the program that hosts the session",
 "stages": [
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a long job is started with CREATE_BREAKAWAY_FROM_JOB; a refusal (access denied) means that it ends with the host, and a restart is then planned round it"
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
# A detached job still ends with the program that hosts the session

**Symptom.** A 3D generation was started as a detached process so that it would outlive the session. The editor that hosts the session was restarted, and the generation was gone in the middle, with all watchers and agents.

**Cause.** On Windows the host can put all its children into one job object that ends them together. `DETACHED_PROCESS` and a new process group only separate the console. Only `CREATE_BREAKAWAY_FROM_JOB` leaves the job, and the host may forbid it: starting the process then fails with "access denied".

**Fix.**
- Ask for the breakaway first. When it is refused, start without it and say so in the output: the job lives only as long as the host.
- Give a queue of long jobs a stop note that it reads between two pieces. Before a planned restart, set the note, let the running piece finish, and tell the one who restarts from when it is free.
- Make the queue skip what is already finished, so that after the restart the same command goes on.
- Delete the stop note before the queue is started again.

**Check.** Before a restart, the queue's log ends with the finished piece and "stopped", and every agent has a file with its state. After it, the state command of the queue shows no finished piece as waiting.

**Limit.** The planned stop was used once; a crash of the host still loses the running piece.
