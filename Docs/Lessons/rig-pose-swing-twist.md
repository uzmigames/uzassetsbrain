<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-swing-twist",
 "title": "Limb rotation as a single vector: anatomical limits lose meaning at large angles; use swing-twist",
 "stages": [
  "rig"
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
   "scope": "after the fit, the parameters of each bone that ended at a limit; several at once (forearm twist, humerus rotation, clavicle) mean a wrong parametrization, not a hard pose"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Limb rotation as a single vector: anatomical limits lose meaning at large angles; use swing-twist

**Symptom.** In every fit of a pose the right arm hit its limits at the same time: forearm twist −80°, humerus rotation −70°, clavicle ±25°, and the wrist twisting the opposite way. The elbow sat 60-94 px from the reference.

**Cause.** Each bone was a single rotation vector with limits per component. With the elbow at 125° and the twist at −80°, the components of the vector are no longer flexion or twist, so the limits stand for no anatomical range.

**Fix.** On the limbs, swing and twist: flexion in the X/Z plane of the bone, followed by the twist around its own Y axis. Each limit then means what it says. A starting pose from elsewhere is taken apart in the same way (quaternion → twist in Y and swing).

**Check.** The list of parameters at a limit after the fit.
