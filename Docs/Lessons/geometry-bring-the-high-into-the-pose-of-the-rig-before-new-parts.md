<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-bring-the-high-into-the-pose-of-the-rig-before-new-parts",
 "title": "Bring the high into the rest pose of the rig before new parts are built on it",
 "stages": [
  "geometry",
  "low_uv"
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
   "scope": "the joints of the rig lie in the middle of the limbs of the high, and a part made on the skeleton meets its limb without a step"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# Bring the high into the rest pose of the rig before new parts are built on it

**Symptom.** A new hand, built on the skeleton in use, seemed to stand 4 to 6 cm beside the wrist of the high.

**Cause.** The high and the skeleton did not share a pose: the body in use had been turned by a few degrees at upper arm, forearm and hand, and the high still stood as it was generated. Added up over the length of an arm that is centimetres.

**Fix.** First measure the angle of each bone in both, turn the limbs of the high into the rest pose of the rig, and save that as the high everything else is built on and measured against. Trunk, head and legs stay when they agree already.

**Check.** Lay the joints of the rig over the high before the first new part; compare left and right after the turn.

**Where it stops.** Only for turns of a few degrees. A high in a really different pose is made again in the right one; a garment is not carried over that way.
