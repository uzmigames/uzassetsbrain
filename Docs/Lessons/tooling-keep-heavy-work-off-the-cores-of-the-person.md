<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-keep-heavy-work-off-the-cores-of-the-person",
 "title": "Heavy work leaves the computer usable when it is kept off half of the cores; find it by its chain of parents and ask again after its starter has ended",
 "stages": [
  "tooling",
  "process"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "load of each half of the processor while the work runs, and a list of the busy programs that are not limited"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Heavy work leaves the computer usable when it is kept off half of the cores; find it by its chain of parents and ask again after its starter has ended

**Symptom.** Several jobs at once (bakes, builds, solvers) took the whole processor and the graphics card, and the person at the computer could not test their own program.

**Cause.** Every job takes all the cores it sees. A setting inside each script does not hold: the next script, or a program started by another program, does not know it. Three faults of the first
limiter, each seen in use:

- A program was judged once, at its start. When the program that started it ended, the chain of parents was broken, and a painter with 20 threads ran unlimited.
- The number of an ended parent is given to a new program. A stranger's program was taken for a child of the work and limited.
- One look with a general process library took 15.7 seconds, more than the work it should save.

**Fix.** One watcher sets the cores and a priority below normal from outside, for everything that descends from the working sessions. A parent only counts when it is older than its child; what has
been recognised as work stays work after its starter has ended; programs with a window of the person stay free. One snapshot of the process table for each look: 0.06 seconds. With all jobs
running, the half of the person stood at 27 to 41 % and the half of the work at 100 %. When the person is away, the work gets all cores.

For the graphics card, a low scheduling priority brought nothing that could be measured, and one case ran out of time. What helped was to begin no new turn while the person has a 3D program in front.

**Check.** Read the load of both halves separately; the total says nothing. Then list the busy programs without a limit: each has to be one of the person's.

**Limit.** A turn on the card that has already begun is not interrupted. A measurement of speed that was frozen or limited half way is void: end it and measure again, do not continue it.
