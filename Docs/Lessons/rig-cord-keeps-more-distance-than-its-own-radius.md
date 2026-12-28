<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-cord-keeps-more-distance-than-its-own-radius",
 "title": "A cord solved to stay 14 mm off the plates lay in them everywhere: its own radius was 17",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped",
  "leather-strap-belt",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "largest radius of the drawn cord, measured on the mesh, beside the distance that the solver is asked to keep: the distance is larger by the margin that shall be seen"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after each solve: file date and one track compared with the version before; equal numbers mean that nothing was written"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A cord solved to stay 14 mm off the plates lay in them everywhere: its own radius was 17

**Symptom.** The rein of a dressed mount was solved over all clips to stay 14 mm away from the plates. The solver met its limit, and the count of cut edges hardly fell. The same cord still touched iron from end to end.

**Cause.** The solver moves the middle line of the cord. The cord that is drawn is a tube round it with a radius of 17 mm. At 14 mm of distance 3 mm of it are inside the plate everywhere.

**Fix.** Measure the radius of the mesh first, then ask for radius plus margin. For a flat strap take half of the thickness where it lies flat, and half of the width where it may turn on edge.

**A second trap of the same day.** One solve gave the same figures as the one before it to the last digit. It had not been written at all. When a new solve measures exactly like the old one, look first whether the file is new.

**Check.** Count the drawn surface against the plate, never the line against the plate.

**Limit.** More distance needs more slack. A cord that is already taut takes it from the hand or from the bit, so its length is checked after the change.
