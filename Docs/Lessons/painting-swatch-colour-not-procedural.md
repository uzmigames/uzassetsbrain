<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-swatch-colour-not-procedural",
 "title": "The material's colour comes from a swatch made from the reference, not from procedural noise",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "plate-armour",
  "leather-strap-belt",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "render-board-ref-vs-render",
   "cost": "medium",
   "scope": "reference beside render in the calibrated views, and L p10/p50/p90 in the shared area (diagnostic)"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "close-up at the scale of the reference enlarged 4x: the character of the material matches (hammering, pores, fibres)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# The material's colour comes from a swatch made from the reference, not from procedural noise

**Symptom.** Metal plates painted with procedural dirt stayed shallow and were rejected twice.

**Cause.** Generic noise does not have the character of the material in the reference: the hammering, the stains, the spot rust.

**Fix.**
1. Read the enlarged reference.
2. Have the image model (GPT) make flat, continuous BaseColor swatches from it, without light in them.
3. Project the swatches in 3D onto the piece.
4. Build the masks per feature in 3D.

The recipe and the swatch with its provenance go into `SmartMaterials/`, for the next model.

**Check.** Reference beside render under `ref_match`. The measured tone is a diagnostic; the verdict is visual.

**Limit.** A swatch is a visual approximation and may carry apparent light; it is not a measured albedo. Relief and roughness stay separate. A rich swatch does not repair geometry, a mask or missing fine relief.
