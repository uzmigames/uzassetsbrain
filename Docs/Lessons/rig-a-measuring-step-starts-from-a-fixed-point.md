<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-measuring-step-starts-from-a-fixed-point",
 "title": "A step that measures the joints starts from a fixed point, never from its own last result",
 "stages": [
  "rig"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "the whole rig built twice in a row from the low: the joint files and the weights are the same to the last digit"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# A step that measures the joints starts from a fixed point, never from its own last result

**Symptom.** Nothing had been changed, yet each new build of the rig gave other axes for the eyelids, about one degree apart, and with them other weights. The pictures that had been looked at belonged to a rig that could not be built again.

**Cause.** The measure of the opening of the eye improves a first guess in a few rounds. The step before it kept the last result in the joint file to save time, so every build began where the last one had ended and moved on a little.

**Fix.** The step that writes the joints writes the plain first guess each time and carries nothing over. The measure gets enough rounds from there (12 in place of 4). Two builds then gave the same files and the same weights.

**Check.** Build everything twice before the rig is handed on and compare the files. Look again at the poses that hang on what changed.
