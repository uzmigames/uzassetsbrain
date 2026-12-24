<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-clip-keeps-the-place-of-the-clip-before",
 "title": "A clip that never moves the pelvis is exported at the place of the clip before it: clear the pose before every clip",
 "stages": [
  "export",
  "rig",
  "engine"
 ],
 "archetypes": [
  "winged_biped",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "height of the pelvis on the first key of every exported FBX against the same clip in the .blend; loops in the air have the same height as the hover they join"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "engine_check.py on the delivered FBX files: bone positions of every clip, not only their rotations"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-23"
}
LESSON_JSON_END -->
# A clip that never moves the pelvis is exported at the place of the clip before it: clear the pose before every clip

**Symptom.** 96 of 98 clips of a winged biped passed the import check in Unreal. The dive was 2.65 cm and the loop of the fall in the air 15.79 cm off, with a rotation error of 0. The clip set itself had passed every measure, and its pictures were right.

**Cause.** The clip writer leaves out the location keys of the pelvis when a clip has no travel. Blender then keeps the pose the bone already has, and in a loop over all clips that is the last pose of the clip exported before. The error depends on the order of the clips, so a clip exported alone is right.

**Fix.** `clear_pose(arm)` before each action is set, in the exporter and in the review renderer. After it the pelvis height of both clips was that of the hover they join, and the curves of the other 96 did not change. Do not write a tiny false travel to force the keys: that hides the fault in one clip and leaves it for every other channel without keys.

**Check.** Compare positions of the exported files, not only rotations, and not only the scene they came from. The same fault can hit any bone channel that a clip leaves without keys.
