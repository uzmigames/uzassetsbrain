<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-shared-lines-per-panel",
 "title": "The rows of a low are shared by the whole panel, not chosen per column",
 "stages": [
  "low_uv",
  "bake"
 ],
 "archetypes": [
  "wrapped-cloth-sash"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "in the bake report and the RAW: texels with Z < 0 per part, mapped to the face (inner or outer), before painting"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# The rows of a low are shared by the whole panel, not chosen per column

**Symptom.** Black blotches (inverted normal) on the inner face of two flaps of a cloth sash, 587 texels on one of them.

**Cause.** The middle row of the low was placed, column by column, at the point of greatest deviation from the high. It jumped between neighbouring columns (15 % and 85 % of the height), twisted the face and inverted the smoothed normal used by the cage.

**Fix.** Equal row heights for every column of the panel, chosen by the summed deviation (greedy, until <= 0.8 mm per column).

**Check.** A bake per part with a count of Z < 0 per part and face; low with normal against high in closes of the flaps.

**Limit.** More rows cost triangles; write them down against the budget. Too few are no better: a flap with 2 rows was a straight chord up to 5 mm inside the high.
