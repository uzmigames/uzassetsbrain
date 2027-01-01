<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-guard-blend-over-moving-keys-is-a-jump",
 "title": "A short blend out of the guard over keys that already move is a jump of the hands at both ends of a blow",
 "stages": [
  "rig"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "speed of both hands per frame in the first and last 10 frames of every blow (under 4 m/s, no second rise at the end), and the off hand never faster than the weapon hand in the swing"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A short blend out of the guard over keys that already move is a jump of the hands at both ends of a blow

**Symptom.** A cut that reads well in its main poses jumps in the first five frames: the weapon hand runs 7.2 m/s at frame 2, then 1.2 at frame 13. At the end the other hand hitches (2.2, 3.2, .3 m/s). Stills do not show it.

**Cause.** The whole solved movement was multiplied by a blend of .06 s at the start and .08 s at the end, so that the clip begins and ends exactly in the guard. The first key was already half way into the wind-up, so the blend covered that distance in four frames.

**Fix.**
1. the blend lasts as long as the body needs to leave the guard: about .15 s at the start and .19 s at the end;
2. the first key of the arm comes after the blend (about .22 s) and lies only half way to the wind-up; otherwise blend and movement add up to a hump;
3. the first key of the trunk moves later too, because the trunk carries the hands;
4. the off hand with a shield folds before the chest turns and stays a little behind it. A long arm is flung round by the chest: 13.7 m/s became 7.4, and the bend of the elbow stayed over 95 degrees.

Measured: start of the weapon hand 7.2 to 3.4 m/s, end of the other hand without a second rise.

**Check.** Speeds of both hands per frame at both ends and through the swing, as a test that refuses the clip when it is packed, not as something to look for in pictures.
