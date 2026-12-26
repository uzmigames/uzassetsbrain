<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-partial-transfer-reopens-landmarks",
 "title": "A better grip copied into another pose opens its landmarks again: solve depth, grip and elbow together",
 "stages": [
  "rig",
  "qa"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "error of every landmark in the frozen camera after the transfer, beside the pose before"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "crossing triangles of the posed mesh for every pair, left and right, with the pairs written down"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-11"
}
LESSON_JSON_END -->
# A better grip copied into another pose opens its landmarks again: solve depth, grip and elbow together

**Symptom.** A right arm with a better grip was copied into a pose that already matched its reference. The grip stayed good; shoulder, elbow, wrist and the axis of the staff no longer matched. Three rounds did not pass every check.

**Cause.** Making a tall item upright with its foot on the ground changes the depth of the grip. The old turn of the hand then brings the wrist too near the shoulder, and the elbow that fits the lengths leaves the reference. A smaller distance of contact says nothing about the landmarks.

**What to do.**
- Freeze camera and landmarks. Solve depth, allowed uniform scale, grip and elbow together, and keep the lengths. Copy only the controls that are meant, and compare all the others exactly.
- An order in centimetres can contradict the landmarks. Work out both, do what was ordered, and write the conflict down; do not move landmarks, limits or camera until it passes.
- A hat is fitted with the collision inside the search. A free fit of the outline goes through the skull; lifting it afterwards makes it float.
- Look at both sides. No crossing on the right says nothing about the left.

**How the numbers lie.**
- The smallest distance between points is an upper limit of the contact, not its measure: compute point to face both ways and edge to edge as well.
- No crossing triangles does not prove that one piece does not lie wholly inside the other.
- Matrices from Blender's `mathutils` hold 32 bits. Small differences for a solver vanish in them; compute with 64.
- The settings of a check belong to a version of the pose. One audit had been run with the grip of the next version.
