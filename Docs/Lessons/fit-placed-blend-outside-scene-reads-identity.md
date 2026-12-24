<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-placed-blend-outside-scene-reads-identity",
 "title": "A fit placed.blend saved without a scene reads back with an identity matrix_world: the rigid gate passes trivially and the assembly loses the placement",
 "stages": [
  "fit",
  "assembled_high"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "open each fit/placed.blend headless: the object must be in a scene, or matrix_world must equal matrix_basis for an unparented object"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# A fit placed.blend saved without a scene reads back with an identity matrix_world: the rigid gate passes trivially and the assembly loses the placement

**Symptom.** Every fit of a character passed the rigid gate, yet the assembly read the legs as 1.54 m wide and the head as 1.88 m: the raw coordinates of the generator. Headless, each `fit/placed.blend` object had `users_scene == []`, `matrix_world` = identity and the real placement only in `matrix_basis`.

**Cause.** The fit script wrote the placed object with `bpy.data.libraries.write` without linking it to a scene. Blender does not evaluate `matrix_world` for an object outside every scene, so it reads back as identity. The gate then compared identity against identity and passed whatever placement was saved, and the assembly would have placed every piece at its raw coordinates.

**Fix.** Link the placed object to a scene before writing it. `Pipeline/qa/gate_rigid_fit.py` and `Pipeline/assembly/assembled_high_blender.py` now link an object without a scene and update the view layer before they read its matrix.

**Check.** Open the `placed.blend` headless and print `users_scene`, `matrix_world` and `matrix_basis` before trusting a verdict of any other tool that reads `matrix_world`.
