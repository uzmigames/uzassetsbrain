<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-actual-preset-snapshot",
 "title": "The name of a preset does not bring back the real state",
 "stages": [
  "render",
  "operation"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the real camera, floor, background, environment and light read back from the scene and compared with the saved snapshot"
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
# The name of a preset does not bring back the real state

**Symptom.** A presentation picture could not be repeated from its preset.

**Cause.** The saved preset held the light and left out camera, floor and background. The description beside it said something else.

**Fix.** Save the complete state, read the values back from the scene and check a new picture. Keep a snapshot of a state somebody set up by hand before testing anything on it.

**Check.** Camera, floor, background, environment and light read back from the scene.
