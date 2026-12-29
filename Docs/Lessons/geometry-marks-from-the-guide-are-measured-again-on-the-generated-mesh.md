<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-marks-from-the-guide-are-measured-again-on-the-generated-mesh",
 "title": "Marks taken from the guide body cut the generated mesh in the wrong place",
 "stages": [
  "generation",
  "geometry"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every mark of a cut (a tooth, the corner of the mouth, an eye) against the same feature on the generated and placed mesh, before the cut runs"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the kept and the removed faces in two colours: every tooth lies whole in the kept part"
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
# Marks taken from the guide body cut the generated mesh in the wrong place

**Symptom.** A cut that takes the inside of a mouth out of a head was to spare the fangs. Its marks stood 1 to 2 cm too far forward: it would have taken half of each fang away.

**Cause.** The marks had been read off the simple guide body from which the pictures were drawn. The generated head does not have its features exactly there. A rehearsal on the guide body passes, because there the marks fit.

**Fix.** Measure the marks again on the generated mesh, after it has been placed, with a script that prints them, and write those numbers into the settings of the cut. The size of an eye that fitted an earlier version of the head is measured again in the same way.

**Check.** Colour the kept and the removed faces before the cut and look at each feature that has to stay.

**Limit.** Seen on one head. The marks were corrected before the cut ran, so the cut itself has not been seen with them yet.
