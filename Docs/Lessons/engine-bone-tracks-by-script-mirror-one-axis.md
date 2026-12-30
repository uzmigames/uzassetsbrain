<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-bone-tracks-by-script-mirror-one-axis",
 "title": "Bone tracks written by script into the engine: one axis is mirrored, no axes are exchanged",
 "stages": [
  "engine"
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
   "scope": "before the first key is written: one chain of the imported clip computed by the script and compared, bone by bone, with what the engine reads from the same clip"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# Bone tracks written by script into the engine: one axis is mirrored, no axes are exchanged

**Symptom.** Reins are led into the rider's fists by new bone tracks, computed outside the engine from the GLB and written into a copy of the clip that came in as FBX.

**Cause.** A GLB has Y up and the engine Z up, so Y and Z are expected to change places. That holds for the world only. The local transform of a bone, seen from its parent, reaches Unreal through the FBX as (x, -y, z).

**Fix.** With `S = diag(1, -1, 1)`: place `S @ t * 100` (metres to centimetres), rotation `S @ R @ S`. The change of the up axis stays in the root alone. Neighbouring quaternions of a track get the same sign (dot product not below 0).

**A check that must follow.** A test that compares the pose on the screen with the delivered clip fails by design on the bones that were led elsewhere (here about 41 cm on a rein). It has to measure against the clip that really runs; taking the test out would hide a fault in every other bone.

**Check.** Take an existing chain of the imported clip, compute its local transforms by the script and lay them beside those of the engine: equal, before anything new is written. Then one picture of the hand from near in the idle, one in a gait.
