<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-bigger-form-needs-a-new-mesh",
 "title": "A form that grows by centimetres is built new: the old low pushed outward comes out distorted",
 "stages": [
  "geometry",
  "bake"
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
   "scope": "stretch of every face against the old mesh; over 25 % on half of the faces the piece gets a new mesh and UV"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "45 degrees from both sides, from ahead and from the side, nothing covering the place, at rest and in one moving clip"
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
# A form that grows by centimetres is built new: the old low pushed outward comes out distorted

**Symptom.** A chest was to become larger and rounder. The points of the low were pushed up to 50 mm outward by one smooth field, points and UV kept, the maps baked again. From the left front it was plainly distorted.

**Cause.** A field moves points, it does not make any. They stayed about 15 mm apart on a much larger surface: corners in the outline, texture stretched by 38 % on half of the faces and more than 71 % on some. The pattern of the leather had been sculpted for the small form. A new bake cures the light on it and none of this.

**How it got through.** The stretch had been measured and written down as a result; nobody had said from which value on it is a stop. In one view hair covered the place, and the one that showed the fault was not made.

**Fix.** A new part from its own approved picture, with its own mesh and UV, fitted at the shared line.

**Limit.** The 25 % comes from this one case; it is a proposal, not a measured threshold. A shift of a few millimetres is fine with a field.
