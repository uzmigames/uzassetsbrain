<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-long-weapon-is-held-from-the-chest",
 "title": "A long weapon decides the arms: write the fist as seen from the chest, and find the second hand by a scan",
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
   "scope": "twist and swing of BOTH shoulders and both wrists against their limits, in every frame of every clip"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "reach of the blade in the attack against the idle, from the side"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A long weapon decides the arms: write the fist as seen from the chest, and find the second hand by a scan

**Symptom.** With a weapon of 3 m the right arm was wrung (twist 177 degrees, limit 85) as soon as the body went forward, the second wrist bent by 72 degrees, and the first thrust gained 32 cm: the hands moved and the attack did not reach.

**Cause.** The way of the weapon was written in the frame of the world, the second hand was placed by trying, and the search that turned the elbow counted the twist of one shoulder only.

**Fix.**
- The fist is written as a place seen from the chest: the arms stay inside their limits while the trunk turns by 70 degrees. A weapon that is only carried goes along with the body.
- Place of the second hand and turn of its elbow come from one scan over both. 93 cm behind the first hand with the elbow 30 degrees out gave under 50 degrees at the wrist; 75 cm had given 72.
- The second hand comes to the shaft open and closes when it is there.
- An attack has a held wind-up with the chest turned away; hips, chest and arm follow one after the other; the recovery is twice as long as the blow. The blade then gained 135 cm.

**Beside it.** An idle break that moves one arm cannot be told from the idle at game distance: it needs the whole body, a step or the weapon.
