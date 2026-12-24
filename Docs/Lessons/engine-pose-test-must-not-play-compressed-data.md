<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-pose-test-must-not-play-compressed-data",
 "title": "A pose test in the engine plays compressed data: the error of the codec can be larger than the limit of the test",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "review/render-receipt.json: every pose of rom.actor_samples within 0.001 rad, rom.compression names the recorder setting"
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
# A pose test in the engine plays compressed data: the error of the codec can be larger than the limit of the test

**Symptom.** A range-of-motion test in Unreal failed (`MRQ actor pose readback failed`) on a rig that was right. The same pose read from the asset (`rom.checks`) was right to a millionth; only `rom.actor_samples` was off, in the rotation of short bones, in one pose of several.

**Cause.** An actor in Unreal never plays the keys that were written: it plays the compressed copy. The project's default codec (ACL) accepts 0.01 cm of error measured 3 cm from the bone, so it may turn a short bone by 0.0033 rad. The test accepts 0.001 rad. A rig with many short bones (rib hooks, claws, fingers) can therefore fail while it is right.

**Fix.** The test animation is stored with the engine's recorder setting (every key, full rotation); the limit stays. The delivered clips keep the default codec: that error is not visible.

**Check.** Before blaming a rig or widening a limit, compare the value read from the asset with the value read from the actor. If only the second is off, it is the playback.
