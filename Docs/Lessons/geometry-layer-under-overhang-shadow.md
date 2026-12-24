<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-layer-under-overhang-shadow",
 "title": "A layer set back under a protrusion renders dark under ref_match even with the right albedo",
 "stages": [
  "geometry",
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the PBR render and the Base Color of the same region side by side; if only the PBR is dark, render without the suspected occluder"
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
# A layer set back under a protrusion renders dark under ref_match even with the right albedo

**Symptom.** A cloth band at the back rendered at a luminance of 12 to 19 where the reference has 77, with a Base Color practically equal to the reference.

**Cause.** The band lay flush with the garment, about 4 mm inward from the face of the belt above it; the top light of `ref_match` left it in the belt's shadow. Without the belt the same band came out right.

**Fix.** Correct the construction as in the reference (the band level with the belt's face), do not lighten the paint to fake light.

**Check.** Base Color and PBR in the same box; a render with the occluder hidden; after the repair, a new clay render and a crossing test.
