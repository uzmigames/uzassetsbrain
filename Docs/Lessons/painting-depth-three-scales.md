<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-depth-three-scales",
 "title": "Calibrate the real size of the depth masks on the model",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "plate-armour",
  "shoulder-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the mask as it lies on the real low: width and distribution in mm and in texels at the final resolution"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the mask and the relief on the low in close-up and at game distance"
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
# Calibrate the real size of the depth masks on the model

**Symptom.** A shoulder pad had no relief of middle size. A noise mask at scale 0.16 was almost finer than a texel; the same mask at 16 gave broad blotches.

**Cause.** The scale of a procedural mask was read as metres without checking what the paint tool means by it.

**Fix.** Look at the mask on the model and measure it there; do not infer depth from the nominal scale. Relief is needed at three sizes: large wear, middle dents, fine grain ([painting-visual-not-technical-quality](painting-visual-not-technical-quality.md)).

**Check.** Width and distribution in mm and texels in the final export, and the relief channels at both distances.

**Limit.** Tiling is repetition, not a measure of pitting.
