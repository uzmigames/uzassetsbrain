<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-contact-longer-than-the-reach-whips-the-leg",
 "title": "A foot that stays on the ground longer than the leg can reach whips at lift-off",
 "stages": [
  "animation"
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
   "scope": "distance from hip or shoulder to the planted foot in every frame of the contact, beside the length of the leg: no frame asks for more than the leg has"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "largest change of turn from one frame to the next at lift-off, beside the hardest one in an accepted clip of the same gait"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A foot that stays on the ground longer than the leg can reach whips at lift-off

**Symptom.** Trot, canter and gallop of a heavy animal with short legs were written at the speed planned for it. The planted feet did not slip, but the hind leg snapped straight and shot forward in the frames where it left the ground.

**Cause.** Speed times the time of contact is the way that the body travels over the planted foot. That way was longer than the leg can span from the height of the hip. The solver stretched the leg to its limit, held it there, and let it go in one frame.

**Fix.** Carry the body a little lower, shorten the contact, and take some of the rise and fall out of the back. What still does not fit is speed: a short-legged animal is slower at the same gait, or takes more steps.

**Check.** No frame of the contact misses the reach, and the hardest snap at lift-off stays within that of an accepted clip of the same gait. Then the strip of consecutive frames from the side.

**Limit.** Seen on one animal, in three gaits. A lower body also shortens the room under the belly for the knees.
