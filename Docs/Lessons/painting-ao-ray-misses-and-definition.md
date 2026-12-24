<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-ao-ray-misses-and-definition",
 "title": "The high's AO: check for ray misses before using it, and use it to give definition that does not depend on the light",
 "stages": [
  "bake",
  "painting",
  "export"
 ],
 "archetypes": [
  "cloth-tunic",
  "leather-strap-belt",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "used texels with AO < 0.02 grouped into spots and crossed with the coverage of the normal bake and the distance to the high; hidden faces, ray misses and real holes of the high told apart"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "ref_match render and unlit BaseColor: no dark spot where the AO missed; folds, joints and stitching have definition even without directional light"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# The high's AO: check for ray misses before using it, and use it to give definition that does not depend on the light

**Symptom.** Models looked flat in every viewer with plain ambient light. The one time the AO came into the albedo, it painted a round dark spot of 6 mm on the front of a hat.

**Cause.**
- The AO only fed a few masks. It did not go into the albedo and was not exported.
- The AO bake (cage 8 mm, ray 30 mm) missed on 1.7 % of the used surface, and AO = 0 was read as "full occlusion". Most of it was hidden faces, where it does not matter. On the crown the low passes over a deep crease and the nearest high is 8.26 mm away. On the brim the high has a real tear: there is no surface there.

**Fix.**
- A second AO bake with cage 20 mm and ray 60 mm (`Pipeline/painting/garment_blender_io.py extract`), used **only** on the texels the first one missed. The crown spot went from AO 0 to 0.97. Where both bakes hit, the p5/p95 difference was 0.
- A real tear gets its own mask and is painted as a dark gap with a soft edge.
- The corrected AO goes into three uses:
  1. an AO map delivered with the model (the engine applies it to the ambient light only);
  2. an occlusion layer of its own in the albedo, moderate and editable;
  3. fine cavity in the albedo (negative divergence of the high's normal, per material).

**Check.** The same closes before and after: the spot is gone, and folds and joints have definition in the unlit BaseColor.

**Limit.** AO in the albedo also darkens direct light: keep it moderate there and leave the strong occlusion to the map. Texels that the second bake does not hit either are looked at case by case before they are called hidden.
