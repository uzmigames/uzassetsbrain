<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "uv-garment-sewing-pattern-not-chart-soup",
 "title": "Garment UVs follow the sewing pattern on a retopologised low; automatic chart soup is inadmissible",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the UV layout (islands coloured by panel) and the checker on the low, front, back and sides: few large vertical panels on the seam lines, flow parallel to hems, cuffs and collar, left and right not stacked, no fragmented region"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "number of islands per piece against its panels plus fold repairs; validate_uv_mesh.py: exact overlap, flips, zero area, bounds and stretch p90"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# Garment UVs follow the sewing pattern on a retopologised low; automatic chart soup is inadmissible

**Symptom.** Every garment had passed the numeric gates (0 overlap, 0 flips, low stretch), yet the layouts were hundreds to thousands of tiny islands in random orientation: a hat with 1,533, a tunic with 1,687, boots with 962, trousers with 439. They were refused at first sight.

**Cause.** The low was a plain collapse of the generated high, a triangle soup that keeps the stacked folds, and it was unwrapped with automatic charts. The gate measured only numbers, and nobody looked at the layout.

**Fix.** Clean retopology first, then the UV, with the original high kept as the source of the bake; cuts on the seams of the garment; few large vertical islands; flow parallel to hems, cuffs and collar; left and right not stacked; 40 px of padding at 4096 and away from the border; slight distortion at folds accepted. That is also the practice of Character Creator (https://wiki.reallusion.com/Content_Dev:CC_Clothing_UV_Guidelines) and Marvelous Designer users.
1. A smooth low with `Pipeline/retopology/retopo_voxel_low.py` (voxel about 8 mm, corrective smooth, decimation, shrinkwrap); folds go to the normal bake.
2. A `PATTERN.json` per piece (parts along the body axes, `frontback` split) and `Pipeline/uv/uv_garment_pattern.py`: panels on the seam lines, ANGLE_BASED + SLIM, fold repair, vertical islands, packed without rotation, 40 px margin.
3. `Pipeline/uv/validate_uv_mesh.py`, then the layout and a checker looked at.

**Check.** The trousers became 17 islands (4 main panels, front and back of each leg, plus 13 small fold repairs) against 439; 0 overlap, 0 flips, stretch p90 1.146.

**Limit.** Proven on the trousers. Every other kind of garment needs a pattern of its own.
