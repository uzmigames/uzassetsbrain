<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-quadriflow-melts-stylized-features",
 "title": "QuadriFlow melts small stylized features; show the low in clay beside the high",
 "stages": [
  "low_uv"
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
   "scope": "a labelled clay comparison on every low/UV board: the high above, the low below, front, left, three-quarter and back with the same orthographic cameras"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "distance high to low p95, together with a count of ears, fingers and horns on both"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-29"
}
LESSON_JSON_END -->
# QuadriFlow melts small stylized features; show the low in clay beside the high

**Symptom.** The head of a stylized knight lost its ears, and nose, mouth and eyelids had melted. Every numeric gate had passed (UV, high-to-low p95 3.2 mm under the 5 mm limit).

**Cause.** Voxel remesh plus QuadriFlow at a game budget (16k-20k triangles for a head) drops features that are small against its quads; `--preserve-sharp` and more faces did not bring them back. The review board showed only unlabelled checker views, so nobody saw the melted face.

**Fix.** `Pipeline/retopology/part_low_uv_blender.py --method voxel-decimate --voxel 0.0015 --unwrap xatlas --pack-margin 0.005`, then `Pipeline/archive/blender/retopology/low_drop_zero_uv.py` (collapses the zero-UV slivers and removes loose flecks). The head at 19,938 triangles: high-to-low p95 0.46 mm, ears and face kept.

**Check.** Judge a low against its high in clay at game framing before submitting it; a passing distance can hide a lost ear.

**Limit.** Prove a new evidence script on a copy in `Temp/` before running it inside an attempt of the runner: one that crashed spent an attempt.
