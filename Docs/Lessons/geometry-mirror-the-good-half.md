<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-mirror-the-good-half",
 "title": "Symmetric piece: mirror the good half instead of accepting the generator's asymmetry",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "plate-armour",
  "shoulder-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "assembly-piece-world-ops",
   "cost": "cheap",
   "scope": "mirror with y0 at the apex, where the surface is tangent to the plane; the seam in a close-up"
  },
  {
   "check": "render-ref-view-crops",
   "cost": "cheap",
   "scope": "silhouette in the front, back and side views after the mirror and the proportion"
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
# Symmetric piece: mirror the good half instead of accepting the generator's asymmetry

**Symptom.** A generated shoulder pad had one good half and the other crooked. Adjusting the silhouette only made the bad side worse.

**Cause.** The generator does not guarantee symmetry.

**Fix.** Cut the piece at the symmetry plane and mirror the good half with `Pipeline/archive/blender/assembly/piece_world_ops.py mirror`. Then apply the per-axis proportion computed in the views with `proportion`. This is for a new piece, never for deforming an approved one.

**Check.** The y0 plane sits at the apex, where the surface is tangent to it; away from it the seam becomes a hard corner. Look at the seam in a close-up and at the silhouette in the calibrated views.
