<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-dome-with-collision-keeps-a-ragdoll-moving",
 "title": "A backdrop dome with collision round a ragdoll keeps it creeping, swinging or throws it apart",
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
   "scope": "in the running map, before the push: an overlap query round the body; nothing but the floor may answer, everything else is named as a failure"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the pushed body recorded for nine seconds: speed peak, last second of movement, stretch and bend of every joint against its limits"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A backdrop dome with collision round a ragdoll keeps it creeping, swinging or throws it apart

**Symptom.** A four-legged body pushed over in Unreal never comes to rest: it creeps over the floor at an even speed, one thin leg swings on for ever, and with continuous collision on it flies apart at many hundred metres a second. Masses, inertia, damping, friction and joint order are changed one after the other and none cures it.

**Cause.** The studio backdrop, a sphere scaled up until it holds the whole scene, still had its simple collision: a solid ball. Every body stands inside it from the first step, and the solver pushes it out at the cap of the depenetration speed, in every step. The leg that swings is only the lightest one.

**Fix.** The dome gets the collision profile `NoCollision` by name. Setting only the enabled state from Python held in the open editor and was gone in the saved map, so the fault came back with the next build.

**Two faults of the plan that hid behind it.**
- A hinge that opens more than it folds (fetlock, some wrists) had its range mirrored, since the sign was taken from the larger side. Take the sign from the axis and test one joint of each kind.
- The bodies had been fitted on an older dump of the rig and stood up to 18 cm off. Fit them from the delivered mesh itself, and let the build fail when a body does not lie on its bone.

**Proof.** The same four bodies with the dome solid: peak 954 m/s and never still. Without its collision: peak 4.7 to 8.8 m/s, still after 6 to 8 s, 0.1 cm at most in the last second, no joint longer than 2.2 cm in the fall and 0.0 at rest.

**Pictures of it.** A paused world does not move its camera: every picture shows the view of the one before. Slow the world to 0.0001 of its speed instead, move the camera, take the picture, and set it back.
