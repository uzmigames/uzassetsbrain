<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-depth-ambiguity",
 "title": "Fitting a pose to one image: crouching seen from above looks like standing seen from the front; use priors that the picture justifies",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after the fit of the body: parameters at their limits (camera, pelvis), and the posture from the side; legs and camera consistent with what the reference shows"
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
# Fitting a pose to one image: crouching seen from above looks like standing seen from the front; use priors that the picture justifies

**Symptom.** The first fit of a standing pose projected well (median of 4 px), but with the camera tilted 41°, the pelvis 10 cm lower and the thighs flexed: a crouch seen from above.

**Cause.** One image does not determine depth; with a free camera and a free pose the optimization trades one for the other.

**Fix.** Priors, each with its reason written down: straight legs and a still pelvis, because the reference shows weight on both straight legs; a studio camera between −5° and 25°, because the instep and the shadow on the floor are visible; a belt buckle and a chest ornament as landmarks of the torso. When the fit falls into a wrong minimum, start it from the best pose so far.

**Second trap.** The camera was free to roll by ±8°. The fit used −6.4°, and the body ended up leaning 7° sideways and 18° backwards, with a step of 37 cm and a heel in the air. Everything matched in the image and fell over in the front view. Lock the roll; head over the feet and over the pelvis; heel and ball on the floor; a step of up to 15 cm.

**Check.** The balance in 3D (world positions of the bones), not just the overlay.
