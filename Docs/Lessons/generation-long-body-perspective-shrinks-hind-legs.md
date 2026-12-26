<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-long-body-perspective-shrinks-hind-legs",
 "title": "Hind legs thin and off the ground: the generator looks with perspective, and our views have none",
 "stages": [
  "generation"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "python Pipeline/generation/local3d/view_check.py RAW.glb FRONT.png BACK.png LEFT.png: width of each pair of legs against its picture, feet against the ground"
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
# Hind legs thin and off the ground: the generator looks with perspective, and our views have none

**Symptom.** The first body of a horse looked right from the front and in close pictures. From the side the hind legs were thinner than the fore legs, and they floated.

**Cause.** The four pictures were right. The first stage of the generator places the views round the object through a camera that sees 20 degrees. Views without perspective, read through such a camera, make what stands far away smaller and higher. In a biped front and back lie close together and nothing shows; between the fore and hind legs of a horse there are 1.5 m.

**Fix.** The same pictures with a camera of 4 degrees: hind legs 92 % of the width of their picture instead of 66, fore legs 101, feet on the ground instead of 3.3 % of the height above it. In `Pipeline/generation/local3d/local3d.py` it is the `fov` of `Pixal3DMultiViewConditioning`; the version here still has 20, set it to 4 for a body that is longer than tall.

**Check.** Run `view_check.py` after every generation from four views. A body is shown from the side with all four feet before it is called good. A fault that is right in the pictures and wrong in the mesh is not cured by a new picture or another starting number.
