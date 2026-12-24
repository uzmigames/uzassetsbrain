<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-clip-ends-inherit-the-solved-pose",
 "title": "Clips that share a pose must also share what the solver chose in it",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "winged_biped",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "joins_m of every clip: distance of every bone head between the clip end and the pose it joins, at most 4 mm"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Clips that share a pose must also share what the solver chose in it

**Symptom.** On a winged biped, 51 clip ends missed the idle by the same 6.1 mm and one attack by 78 mm, although every control had the value of the idle.

**Cause.** The leg has one joint more than its foot needs, so a solver picks the bend. The idle is a loop and took the bend from the way through the loop; the other clips took the best bend of the single pose. Only the knee and the hock differed. The 78 mm were another thing: the lag of the wing came from `np.gradient`, which is not zero at the first frame.

**Fix.** The snapshot of a pose carries the turn the solver chose, and a clip that joins it starts or ends its solution there. Anything derived from a speed is faded in from zero over the first frames.

**Check.** The same small number on many clips means one cause in the solver: list which bones miss before touching any clip.
