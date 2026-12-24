<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "review-measured-targets-not-adjectives",
 "title": "A review swings when its target is an adjective; freeze targets measured on the reference",
 "stages": [
  "qa",
  "geometry"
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
   "scope": "the quantity the reviewer describes measured on the reference itself (e.g. tip width over waist at 21 stations), frozen with method and tolerance, before anything is sculpted"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the landmark lines laid over the enlarged reference, each end at the real end of the part; then cross-section, flanges, rings and tip of the piece in closes from 4 sides"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-11"
}
LESSON_JSON_END -->
# A review swings when its target is an adjective; freeze targets measured on the reference

**Symptom.** Over four rounds a skeleton hand was always rejected, and the corrections swung from one extreme to the other: a phalanx "pinched", then "thick"; a tip "button", then "spike", then "block".

**Cause.** The target was the adjective of the reviewer. The sculptor went in the asked direction and overshot. The reference already had the answer: the knuckle of that phalanx is 1.30-1.38 times its waist; one version had 1.6 and another 1.2.

**Fix.**
- Measure the width profile of each part on the reference (21 stations, waist = minimum between 0.35 and 0.65) and freeze it with method and tolerance (±7 % in the middle, ±10 % at the ends; a hidden stretch has no target).
- Measure the piece in the same way.
- A reviewer rejects only for a defect that has a place and that the number does not measure.

**Check, because a wrong target becomes a wrong shape.** In the next round the targets were met to three decimals and the hand got worse: the lines at two tips sat about 20 px before the end of the bone, so the tip became a stump. The meter saw only the width from above; a square cross-section, flanges at the base and rings on the shaft all passed. Lay the lines over the enlarged reference first, add cross-section and largest fold angle to the acceptance, and look at closes before accepting numbers.

**Limit.** After eight rounds of deforming generated meshes the right answer was another construction, not a ninth round.
