<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-passages-are-clips-not-blends",
 "title": "Two good loops do not make a good change between them: starts, stops and gait changes are clips, the rest keeps its inertia",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "motion_continuity.py passage(): largest change of speed of a joint per frame and slide of a standing paw through every change of the Blueprint, at several moments of the clip that is left"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "judge() on a passage: same pose and at most 1.0 m/s of difference in speed at both joins, no jolt away from a contact, no more than 2 still frames"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "consecutive frames of every change, side and quarter view, never single stills"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Two good loops do not make a good change between them: starts, stops and gait changes are clips, the rest keeps its inertia

**Symptom.** Every clip passed its own measure, but the changes between them looked dead. Between standing and running one paw of a quadruped slid up to 88 cm.

**Cause.** The Blueprint crossfaded standing, walking and running in one blend space. A blend of two poses has no weight shift and no first step. The walk and the run also land their paws in opposite orders, so half of each is a gait that does not exist. A crossfade forgets the speed the body had. No check looked at the change, only at the clips.

**Fix.** Starts, stops and gait changes are clips of their own, made on the ground of the game: constant acceleration, each paw on its place in the world, one phase from one beat to the other, the trunk leaning into the push and settling after the brake. The clips that leave a loop come in four versions, one per quarter of the stride. Where two clips join in pose and speed the Blueprint cuts; everywhere else Dead Blending carries on the movement the body had. The movement component gets the acceleration the clips were made with.

**Where the cut is made.** Run in Unreal with `Pipeline/engine/ue_gait_live.py`, the cut itself skipped a frame: the Blueprint left a clip 0.02 s before its end, a whole frame at 60 a second, and the body jolted by 3.4 m/s at the start of the run (2.35 at most inside the clips). `CUT` is now half a frame, 0.008 s: 1.8 m/s, at 60 and at 30 frames a second.

**Check.** Measure the change, not the clips, and look at consecutive frames. Asking for two paws on the ground in every walk passage found a start that stood on one paw.

**Limit.** Turning in place has no start or stop clip and still slides (12 cm in, 26 cm out). A full-body attack on a moving body is not solved by any blend.
