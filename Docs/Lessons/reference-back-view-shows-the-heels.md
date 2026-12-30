<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-back-view-shows-the-heels",
 "title": "On a back view the hind toes point toward the head; claws facing the camera are a foot turned around",
 "stages": [
  "references",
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
   "scope": "crop the two nearer feet of every back view, colour and clay, before the owner sees it and again before the generation: the camera sees the heels; a fan of claws toward the camera fails"
  }
 ],
 "rule": "Docs/Rules/References-and-High.md#references-pictures-parts-high-fitting-eyes",
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# On a back view the hind toes point toward the head; claws facing the camera are a foot turned around

**Symptom.** The back view of a quadruped showed both hind feet with the claws toward the camera. In the side view of the same animal the claws point toward the head. The width check passed, the clay copied the feet, and a whole-body generation was about to start from that set.

**Cause.** The back prompt asked for each hind foot fully seen, with every toe. The model answered by turning the toes to the lens. The check of the four views measures width and how many legs touch the ground. It does not look at which way a foot points. The prompt was written for this animal instead of copied from the accepted back prompt, which asks for the heels.

**Fix.** The third picture, opened by the owner's words, copies the accepted back prompt and asks for the heels toward the camera and the toes toward the head. The crop of the two nearer feet shows the heels. A fan of claws toward the camera is still a fail.

**Check.** Crop the two nearer feet of every back view, colour and clay, before the owner sees it and again before the generation. The camera sees the heels. A fan of claws toward the camera is a fail, and that view is made again before any mesh.

**Limit.** A foot whose toes really point back in the approved side view is not this mistake. The side view decides the direction.
