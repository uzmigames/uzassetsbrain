<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-orientation-between-engines",
 "title": "Calibrate the real orientation of light and camera between two render programs",
 "stages": [
  "render"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "a diffuse card and a mirror sphere in both programs after converting the whole camera and the orientation of the environment"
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
# Calibrate the real orientation of light and camera between two render programs

**Symptom.** Two programs with the same HDRI and seemingly equal light gave different reflections.

**Cause.** They do not agree on the orientation of the environment and of the camera.

**Fix.** Put a diffuse card and a mirror sphere in both and adjust until they match. For the common standard the Blender side needs `World Normal → diag(1,1,-1) → Environment Texture`; turning the environment by 180° about Z was the wrong guess. Convert the whole camera, do not copy its Euler angles.

**Check.** Card and sphere side by side. Residuals of about 8/255 on the diffuse card and 1/255 on the sphere are what a correct match left (`Pipeline/render/Render-Comparison.md`).
