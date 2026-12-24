<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-arachnid-with-a-sac",
 "title": "A round sac over six bent legs: measure every leg against the head and the sac, let the bag yield, and take its roll away when it dies",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "hexapod"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "hexapod_clips.measure(): leg_in_head_mm, leg_in_neck_mm, leg_in_sac_mm and leg_in_leg_mm on every frame of every clip, limits in judge()"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "front close-ups of the idle breaks and the turns in place, and a camera that follows the body for the falls (hexapod_anim_review_blender.py)"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-21"
}
LESSON_JSON_END -->
# A round sac over six bent legs: measure every leg against the head and the sac, let the bag yield, and take its roll away when it dies

**Symptom.** In an idle break a leg went into the eye, and in the turns in place the legs passed through the head. The clip set had passed: stretch, slip and joints were measured, a leg against the head was not.

**Cause.** On a six-legged creature with a round abdomen every leg works close to the head, the neck, the sac and the other legs, and nothing in the checks compared them.

**Fix.**
- **Measure it.** Take the fifth deepest vertex of each leg inside the head, the neck, the sac and the other legs, on every frame. "Inside" needs the eight nearest normals to agree: with one normal the fold at the root of a femur gives false alarms.
- **Head.** A lifted leg swings outward; a planted one stays, and the head turns less. Turning in place sets the front claws 5 cm wider.
- **Knees under the sac.** First the claw slants (the knee moves, the tip stays), then the bag yields where a knee still presses, by moving its pressure bones in.
- **Falls.** A ball rights itself: every death ended upright until the limp bag got rolling resistance. Each fall then needs its own kick.
- **Getting up.** A folded leg that reaches into the ground lifts the whole body: in a knockdown on the back the pelvis rose to 23.2 cm on one rear leg. The leg opens its knee and raises its femur by the least that keeps it over the ground: 10.1 cm.
- **A changed solver changes the falls.** After an update of the shared `Pipeline/rig/limp_body.py` the bag landed first and the head stayed in the air. Tune the blows again, never the limits, and look at the falls of every creature that uses the file.
- **Lying down.** The height comes from the belly on the ground. Lowering the body until something touches stops at the chin.
- **Burst.** The pressure bones go in by half the radius and the top falls further; that skin stretch is wanted, so the clip has its own limit.

**Check.** Judge the falls with a camera that follows the body: with a fixed one the creature leaves the picture and a bad landing is not seen.

**Limit.** The numbers are for a creature 0.6 m high. A limp leg may stand up to 40 mm in the sac: a dead leg pressed under a soft bag looks right there.
