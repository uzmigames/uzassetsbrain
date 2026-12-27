<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-what-a-long-script-needs-at-its-end-is-made-before-its-start",
 "title": "What a long script needs only at its end is made and checked before it starts: the fit of the weights before the coat",
 "stages": [
  "painting",
  "rig",
  "process"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before a script of more than a few minutes: every file it reads or copies, also in its last lines, exists and is newer than the mesh it belongs to"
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
# What a long script needs only at its end is made and checked before it starts: the fit of the weights before the coat

**Symptom.** The script of a paint round paints for many minutes, and only then copies the weights of the set so that it can photograph the piece on the animal. A new set had no weights yet: their fit belongs to the rig and had not been run. The round would have ended after the paint, without its measure and without one picture.

**Cause.** A script written for sets that were already tied takes the weights for granted. Nothing in the paint itself asks for them, so nobody misses them until the last lines.

**Fix.** The fit of the weights ran first; it took one short step on the processor. Better still, the script itself looks in its first lines for what its last lines need, and refuses with the command that makes it.

**Check.** Before the first run of a long script on a new piece, read its last lines for the files they want. Weights are made again after every change of the low: they count its points.

**Limit.** Read from the script before the run, not suffered: the time it would have cost was not measured.
