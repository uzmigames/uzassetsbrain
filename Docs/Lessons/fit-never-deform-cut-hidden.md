<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-never-deform-cut-hidden",
 "title": "Fit by placement and by cutting the hidden layer, never by deformation",
 "stages": [
  "fit",
  "coverage"
 ],
 "archetypes": [
  "humanoid",
  "cloth-tunic",
  "plate-armour",
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the approved piece used in the assembly has the same sha256 as the baseline of the pieces index"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "assembled copy compared with the baseline: transforms, shape keys, UV and painting equal; cuts only in the identified derivative"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Fit by placement and by cutting the hidden layer, never by deformation

**Symptom.** A tunic cinched under its belt and stretched to clear the body, and shoulder pads and a belt warped to fit: all three pieces failed, although each had been approved before.

**Cause.** Nothing separated the fit from the shape. Deformation fields, a cinch under the bands and the transfer of the fit to the low changed an already approved form. On the belt, z had been scaled 1.6 times more than x and y.

**Fix.**
- Each layer keeps its approved shape. The fit uses only position, rotation and uniform scale.
- Geometry that stays hidden under the outer layer is removed: body under the tunic, tunic under the shoulder pad.
- The cut is made in a derived, identified variant. The approved piece does not change.

**Check.** The hash of the original file is not enough. Compare the copy that is in the assembly with the baseline: transforms, shape keys, UV and painting. Cuts may appear only in the derivative. Compare against the accepted state, never against a version that was already wrong.

**Limit.** A coverage cut that exposes a cut surface, makes visible anatomy vanish or breaks the clothing's construction fails the geometry gate. The rule and its one exception (a soft garment computed for another body or for the layers of its set, on a copy; never a plate) are in `AGENTS.override.md` section 2; the way of a whole set is in the [Equipment-Guide](../Equipment-Guide.md).
