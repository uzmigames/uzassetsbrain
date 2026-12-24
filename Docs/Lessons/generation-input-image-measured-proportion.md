<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-input-image-measured-proportion",
 "title": "Measure the proportions of the input picture before the 3D generation",
 "stages": [
  "generation"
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
   "scope": "on the input picture, two or three ratios of the part (waist to length, base to waist, tip to waist) against the spec, before the generation; Pipeline/generation/measure_figure.py for a whole figure"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-11"
}
LESSON_JSON_END -->
# Measure the proportions of the input picture before the 3D generation

**Symptom.** For a skeleton hand, a middle phalanx came out 34 % too thin, a distal one turned into a needle (5 mm against 7.4 mm in the spec), the distal phalanx came as two bones three times in a row, and one palm copied the crude blockout it had been shown.

**Cause.** The 3D generator reproduces the proportion of its picture, and the assembly accepts only a uniform scale. Image models ignore a proportion asked for in words (they draw a finger bone elongated by default: waist to length 0.22 against 0.44), and copy a bad reference silhouette literally.

**Fix.**
- **Proportion:** give the image model a second reference that shows only the proportion, a silhouette with the measures of the spec, and only when that silhouette has the right shape.
- When a good picture has only the wrong length, **squash the picture** along the axis to the ratio of the spec.
- **Before the 3D:** measure the picture.
- A wide group (a palm) goes in one picture of 3:4, not in several narrow frames that cut it.
- For one isolated bone, a single picture at the highest resolution beat several views; the extra views added nothing and made a spur.

**Check.** The generated part measured against the spec: after squashing the picture the distal phalanx had 93 % of the waist asked for, against half of it before.

**Limit.** One sample per configuration.
