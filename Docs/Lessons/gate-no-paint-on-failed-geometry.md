<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "gate-no-paint-on-failed-geometry",
 "title": "Do not start the paint before the geometry gate passes",
 "stages": [
  "geometry",
  "fit",
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the geometry and fit gate is \"pass\" in the version's manifest before the paint project is created"
  },
  {
   "check": "render-ref-view-crops",
   "cost": "medium",
   "scope": "render of the saved piece from the calibrated cameras of the reference views, next to the reference"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Do not start the paint before the geometry gate passes

**Symptom.** A belt, shoulder pads and a tunic were painted over a deformed or badly fitted mesh. One of them had to be redone from scratch, and the painting done before was lost.

**Cause.** The next stage started without the written check of the previous one against the reference. A passing technical number (UV, bake) was treated as if the shape were right.

**Fix.** Each stage starts only with the previous stage's gate recorded: geometry, then low/UV, then bake, then paint, always under `ref_match`. If the gate fails, the piece goes back to the stage that caused the problem.

**Check.** The geometry gate in the version's manifest, with render evidence in the reference views, before the paint project is created.

**Limit.**
- Fidelity of a low to its own high only measures the transport of that high. A rebuilt high can improve the error (buckles, 6.72 → 4.39) and still have lost the strap that runs through the buckle. If the high changed, compare the same region with the reference.
- A generated high can carry ridges and lumps on its inside; a faithful low carries them too, and paint or a smoother normal map does not hide them. Repair the cavity on a derived copy, then make low and UV again.
