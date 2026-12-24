<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-contact-measure-on-open-skin",
 "title": "A ray count says nothing about inside and outside when the skin is an open sheet: use the winding number",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "winged_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "depth of the free legs and the wing struts inside trunk, neck, head and thighs over the clip set, beyond what the rest pose has"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the deepest frames of the list"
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
# A ray count says nothing about inside and outside when the skin is an open sheet: use the winding number

**Symptom.** A contact measure that worked for four-legged creatures did not finish on a winged one: seven clips ran past 200 seconds.

**Cause.** The measure counts how often a ray crosses a closed skin. The wing is one single sheet, so the count is wrong behind it, and the 98,000 triangles make every ray long.

**Fix.** Leave the sheet out, take only trunk, neck, head and thighs as the body, and ask for the generalized winding number (`igl.fast_winding_number`, inside above one half) at every third vertex of the limbs near it. Eight clips take about a minute.

**What it found.** No attack puts a limb more than 2 cm into the body. In the falls the toes went 9.0 cm into the trunk: the simulated foot ended at the ball and the trunk was too thin; with toes and true thickness 5.3 cm are left.

**Check.** The deepest frames of the list, by eye.

**Limit.** A calf folded against its own thigh counts as contact; read the pairs, not only the depth.
