<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-level-matched-by-place-not-by-uv",
 "title": "A level of detail is put on the finished model by place: the finished piece may have other UVs than its low",
 "stages": [
  "low_uv",
  "export"
 ],
 "archetypes": [
  "quadruped",
  "tailed_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "levels.py wear: the triangles of every node at every level; a node with the number of LOD0 at a later level was left whole"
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
# A level of detail is put on the finished model by place: the finished piece may have other UVs than its low

**Symptom.** The levels of a mount were made and counted, but in the finished file the mane and three of four saddles had the triangles of LOD0 at every level. The error said that the level belongs to another low.

**Cause.** The step that lays a level on the finished mesh looked for its corners by place and UV together. Between the low and the finished file the UV had been changed on purpose, twice:

- **Hair:** the mane shares an atlas with the hair of the feet, so its cards were moved to the lower half: v is .5 larger. 113,628 of 233,874 corners did not match.
- **Fringes:** the cards of a fringe had got a strand map and a material of their own, so all their UVs were new. One triangle that is not found refuses the whole piece, and 288 fringe triangles kept 13,426 of leather whole.

Every place agreed to 0.00 mm.

**Fix.** Match by place alone, still refused when it is more than 0.1 mm off. The UV only chooses between points that lie on one place (a seam), and what is drawn keeps the UV of the finished file.

**Check.** Read the triangles of every node at every level after the step, not only those of the level files. When something does not match, compare place and UV apart before the low is suspected.
