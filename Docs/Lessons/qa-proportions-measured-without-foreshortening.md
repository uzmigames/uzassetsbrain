<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "qa-proportions-measured-without-foreshortening",
 "title": "Proportion hypotheses in a review need a comparable measurement",
 "stages": [
  "qa",
  "geometry"
 ],
 "archetypes": [
  "humanoid",
  "plate-armour",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the claimed proportion as a ratio with the same denominator on both sides of the comparison"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the same view without foreshortening; shape told apart from a reading caused by shadow or contrast"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Proportion hypotheses in a review need a comparable measurement

**Symptom.** A review reported pointed fingers, small teeth and a narrow jaw. Measured, the fingers were as blunt as the reference and the jaw was wider.

**Cause.** The board was an oblique view of 800 px: foreshortening and few pixels were read as proportion.

**Fix.** A claim about size, width or taper is a hypothesis until it is measured in a view without foreshortening, as a ratio that both pictures share (width near the tip over the shaft, jaw over the widest part of the skull).

**Check.** The ratio on both sides, then the same view by eye.

**Limit.** Measuring does not replace the look, and a finding about shadow or dirt needs no measurement of size.
