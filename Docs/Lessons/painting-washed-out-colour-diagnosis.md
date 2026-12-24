<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-washed-out-colour-diagnosis",
 "title": "Diagnose washed-out colour before adjusting the material",
 "stages": [
  "painting",
  "render"
 ],
 "archetypes": [
  "cloth-tunic",
  "hand-accessory"
 ],
 "cause": "hypothesis",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "display, HDRI and BaseColor first, then normal, roughness and specular, in equal close-ups under a fixed light"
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
# Diagnose washed-out colour before adjusting the material

**Symptom.** "Washed-out colour", treated by turning exposure, contrast and roughness at random.

**Cause.** Display transform, HDRI, normal, roughness and specular can all give the same look. Which one it is has to be isolated each time.

**Fix.** Confirm the display and the HDRI, then the BaseColor unlit. If the colour is right there, switch normal, roughness and specular one at a time. Change the material only when the diagnosis and the reference both say so.

**Check.** Equal close-ups under a fixed light, one change at a time.

**Limit.** The colour of a photo contains its light and camera; it is not a measured albedo, and ratios between regions of a photo are a diagnosis, never a target. Two known causes have their own cards: [felt](painting-felt-specular-veil.md) and [a wide thin sheet](painting-wide-thin-sheet-is-rough.md).
