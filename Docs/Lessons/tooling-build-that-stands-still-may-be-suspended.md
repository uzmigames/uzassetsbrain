<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-build-that-stands-still-may-be-suspended",
 "title": "A build that stands still without an error may have been suspended from outside: read the state of its threads before waiting or changing the code",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "hypothesis",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a compiler run whose log and processor time have not moved for two minutes"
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
# A build that stands still without an error may have been suspended from outside: read the state of its threads before waiting or changing the code

**Symptom.** Several times in one night a compiler run stood still for up to an hour: no error, no processor time, the log at the same line. The build tool above it was alive.

**Cause.** Every thread of the compiler and of its helper programs was in the state "suspended", which a program does not do to itself. What suspends them was not found; the machine was loaded by
another project's builds at the time. The code that was being built had nothing to do with it.

**Fix.** Let go on only the processes that belong to the own build folder, found by the chain of parents; never touch the build of another project. A small watcher did it for the rest of the work
and wrote down each case with the programs that were new since the last look.

**Check.** Thread states of the stopped process (`Threads | Select ThreadState, WaitReason` in PowerShell). All of them `Suspended`: this case. Any other reason: an ordinary wait, look for a lock
or a question on the screen.
