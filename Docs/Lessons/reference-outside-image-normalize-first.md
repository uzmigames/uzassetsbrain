<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-outside-image-normalize-first",
 "title": "An outside reference is normalized to the project standard before it becomes the canonical",
 "stages": [
  "references"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "each saved reference view beside an accepted reference of another project: background, light, pose"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# An outside reference is normalized to the project standard before it becomes the canonical

**Symptom.** The first A-pose picture of a new character had a coloured background, toy-like light and raised arms, unlike the references of every other project.

**Cause.** An image from outside (T-pose, lavender background) was taken as the canonical concept as it was, the brief copied its background, and neither brief nor check compared the result with the project standard.

**Fix.**
1. Keep the outside image unchanged in `Concept/source/`.
2. Make the canonical picture again in the project standard ([References-3D-Normalizer](../References-3D-Normalizer.md)): plain uniform light-grey background, soft neutral light with gentle fill, minimal contact shadow, level orthographic-like camera. Design, style and proportions stay.
3. Every brief quotes that standard and shows the rest pose of the engine's own mannequin as a picture. It never gives an angle in words.
4. A declared style, such as stylized, is written in the contract and drops only the words of the standard that contradict it; background, light, camera and pose stay.

**Check.** Before a view is shown, put it beside an accepted reference of another project.
