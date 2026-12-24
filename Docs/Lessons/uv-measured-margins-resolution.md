<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "uv-measured-margins-resolution",
 "title": "Judge the measured margin, not the pack parameter",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the gap between islands and to the border of the sheet, measured at the declared resolution; authoring density and delivery density named apart"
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
# Judge the measured margin, not the pack parameter

**Symptom.** A layout was questioned because the packer had been given 7 px where the rule asked for 8.

**Cause.** The parameter of the packer was taken for the gap that came out. Measured at 4096, the gap was 17.1 px and the distance to the border 9.2 px.

**Fix.** Measure the gap between islands and to the border on the finished sheet, at the declared resolution, and compare that with the rule. Name the authoring density and the delivery density apart: 33.7 px/cm at 4K says nothing about the delivered map.

**Check.** The measured gap. Packing again is only needed when it fails.

**Limit.** A passing number does not approve the layout, the checker or the direction of the grain.
