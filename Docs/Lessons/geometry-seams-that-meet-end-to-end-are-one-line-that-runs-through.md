<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-seams-that-meet-end-to-end-are-one-line-that-runs-through",
 "title": "Seams that meet end to end are one line that runs through, and the third ends in it",
 "stages": [
  "geometry",
  "low_uv"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "each place where three seams meet, close, with the lamp from two sides: no tick, no speck"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# Seams that meet end to end are one line that runs through, and the third ends in it

**Symptom.** Small ticks and torn triangles stood at places where three seams of a panelled body meet.

**Cause.** Each of the three was its own line with its own round end. The ends did not meet to the millimetre, so two round ends and a gap lay upon each other.

**Fix.** Join the two that carry each other on into one smooth line before the mesh is built, and let the third end exactly on it. Where a narrow seam carries on past the end of a wide one, both its walls take the depth of the wide one.

**Check.** Look at every meeting of seams in raking light; count the edges whose middle lies off the designed profile.

**Where it stops.** A real corner, where all three turn sharply, stays a corner of three ends.
