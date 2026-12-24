<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-python-has-no-numpy",
 "title": "Unreal's own Python has no numpy: record inside the engine, compute outside",
 "stages": [
  "engine",
  "tooling"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the recording ends by itself and its file exists; the report runs in the system Python"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Unreal's own Python has no numpy: record inside the engine, compute outside

**Symptom.** A headless test did nothing for minutes. The script had died on `ModuleNotFoundError: numpy`, and the engine kept running without it.

**Cause.** The Python inside Unreal has the standard library only.

**Fix.** Two halves in one file: the part in the engine writes plain JSON and closes the engine, also on an error; the part that needs numpy runs outside, on that file.

**Check.** Before a long run, look for the first line of the recording. A headless engine without output is stopped, not waited for.

**Limit.** The split was written and compiles; it is not recorded as run in the engine.
