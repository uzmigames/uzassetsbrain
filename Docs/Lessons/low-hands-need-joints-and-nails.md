<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-hands-need-joints-and-nails",
 "title": "A hand that counts five fingers can still have neither joints nor nails",
 "stages": [
  "geometry",
  "low_uv",
  "rig"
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
   "scope": "the hand up close, open and closed round its item, clay and edges, before the points of the low are frozen"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "rings of points at every finger joint; triangles of each hand"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A hand that counts five fingers can still have neither joints nor nails

**Symptom.** Fingers with corners when the fist closed, nails that were only paint.

**Cause.** The plan gave a hand 2,200 triangles, and the gate counted fingers, which passed. The hand was not looked at in the pose it has in nearly every clip.

**Fix.** Fingers as tubes of 14 columns laid on the high, three rings at every joint, a palm of even triangles sewn to the old points of the wrist, nails as plates with fold, groove and edge. Before the low is frozen: afterwards weights, UV, bake and clips stand on it.

**Limit.** A good mesh is not yet a good hand: its form is judged by [body-legs-and-hands-before-uv](body-legs-and-hands-before-uv.md).
