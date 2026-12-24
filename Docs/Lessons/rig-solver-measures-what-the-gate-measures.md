<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-solver-measures-what-the-gate-measures",
 "title": "A weight solver must score candidates with the gate's own limits, poses and pass unit, and a reference must not lend its defects",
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
   "scope": "the choice per joint in rig/weights.json (failing_poses, excess, smoothed_baseline) against the range-of-motion report for every pose of that joint"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-13"
}
LESSON_JSON_END -->
# A weight solver must score candidates with the gate's own limits, poses and pass unit, and a reference must not lend its defects

**Symptom.** After a refit of the joints a shoulder at 150 degrees went from 4.6x to 17.7x edge stretch and a knee at 60 degrees from passing to 90 inverted triangles. One elbow then "passed" with 78 inverted triangles where the other failed with 2.

**Cause.**
- The solver scored candidates against other limits than the gate.
- It ranked by the count of failing checks first, and kept a shoulder with one check fewer and twice the excess (37.6 against 17.5).
- It solved on the 120/130-degree poses only, so it broke the 60-degree pose it never saw.
- The limits came from a reference rig, per side, and that reference had defects fused to one arm and one leg: 1,278 inverted triangles and 27x stretch at its right elbow, against 24 and 3.6x at its left.

**Fix.**
- The solver uses `rom_gate.pose_limits` with the reference for each pose and ranks by failing poses (the unit of the gate), then by excess.
- It evaluates every pose of the joint (60/120/140, 60/120/130).
- The reference takes the stricter of its two sides per measure (`stricter_sides`): an accepted reference does not hand down its defects.

**Check.** For each joint, the solver's choice and the gate's verdicts on that joint's poses agree. A side that passes where its mirror fails points to an asymmetric limit.
