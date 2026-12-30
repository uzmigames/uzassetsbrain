<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-a-queue-asks-its-interpreter-before-each-job",
 "title": "A long queue whose Python stops starting fails every job after it in a minute each: build the environment on an installed Python and stop the queue at the first job that cannot start",
 "stages": ["tooling", "generation"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "confirmed",
 "checks": [
  {"check": "script", "cost": "cheap", "scope": "before each job the queue runs its interpreter with --version; no answer ends the queue with one line in the log"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->

# A queue asks its interpreter before each job

**Seen.** A queue of fourteen generations made the first one; then its cleaning and the next two pieces ended with "Unable to create process", code 101, in under a minute each. Left alone it would have run through all the rest and ended as if the night had been worked.

**Cause.** The environment stood on the Python of the Windows Store. Its address is an alias that belongs to the app, not a program file, and it stopped starting while the queue ran. Why it stopped was not found; the package still said "Ok".

**Fix.** The line `home` in `pyvenv.cfg` was pointed at an ordinary installed Python of the same minor version (3.12 for 3.12); the installed packages worked at once, nothing was installed again. Keep the old file beside it.

**Check.** No long job stands on an environment whose `home` contains `WindowsApps`. The queue starts its interpreter once before each job and ends itself when that fails: what stopped is then seen at the first job, and nothing is counted as tried.
