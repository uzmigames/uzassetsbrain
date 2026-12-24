<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "assembly-owner-correction-must-be-registered",
 "title": "A correction made outside the runner never reaches the assembly: check every pending correction against the registered sources before assembling",
 "stages": [
  "fit",
  "assembled_high",
  "low_uv"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before opening an assembly attempt: for each correction ordered since the last accepted assembly, the piece, the registered fit attempt that carries it and its hash in assembly-manifest.json"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the state report lists the registered source of every piece and which ordered corrections are in and which are not"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# A correction made outside the runner never reaches the assembly: check every pending correction against the registered sources before assembling

**Symptom.** An accepted assembly still had the hands turned 26 and 13.5 degrees the wrong way, hours after the owner had ordered the correction and a tool had produced the corrected garments and hands.

**Cause.** The corrected files lay in the creature's `Temp/` and were never registered. The runner assembles only registered fit endpoints, so three assembly attempts used the pieces from before the decision, and low/UV started on the last of them. Nothing compared the pending corrections with the sources of the assembly, and the reports did not list them.

**Fix.** Before each assembly attempt, list every correction ordered since the last accepted assembly with the registered source that carries it. A correction with no registered source blocks the assembly until it is registered or reported missing. Reports name the registered fit attempt of every piece.

**Check.** The source list per piece of the assembly manifest against the decisions in `production.json`.

**Limit.** The comparison is made by the producer; the runner does not refuse the assembly by itself.
