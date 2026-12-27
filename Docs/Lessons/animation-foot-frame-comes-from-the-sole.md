<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-foot-frame-comes-from-the-sole",
 "title": "Crooked shoes: the frame of the foot is taken from its sole, not from ankle and ball",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid",
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "direction of the sole and its side lean on every frame on which the foot carries, against the sole of the approved body in the same clips: lean at most 3 degrees, both feet of a standing clip alike to 4"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "feet close, front, back and quarter, in idle, walk and run, before the clips are shown"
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
# Crooked shoes: the frame of the foot is taken from its sole, not from ankle and ball

**Symptom.** One shoe of a new body stood crooked in the idle and tipped to its side while it carried. All clips had passed the measures of joints, slide and height of the sole.

**Cause.** The heading of the foot at rest was the line from the ankle joint to the ball joint. On a shoe that line lies 7 to 8 degrees beside the middle of the sole, and unlike on two bodies. The clips put the line right, so the shoe was wrong by the difference. The sources also tip the foot sideways while it stands, up to 13 degrees; on a bare foot it is not seen, on a stiff sole it is.

**Fix.** The heading of the foot at rest is measured on the sole: a middle line through its slices, not the mean of its points (an uneven net pulls that aside). While the foot carries, its lean to the side is taken out, faded in and out; a foot that hangs steeply from its toes is left alone, because a side lean has no meaning there and taking it out makes a snap. In standing clips both feet turn out by the same angle, and each leg turns with its foot about the line hip to ankle, so that the knee still looks where the toes look.

**Check.** A script that goes over all clips, with a limit and an error code: 20 of 60 clips were over the limit before, none after.

**Limit.** The direction is compared with an approved body in the same clips. Without one, only lean and likeness of the two feet can be judged.

See also [animation-knee-looks-where-the-foot-looks](animation-knee-looks-where-the-foot-looks.md).
