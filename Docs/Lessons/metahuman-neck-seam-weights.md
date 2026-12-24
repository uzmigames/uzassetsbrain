<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "metahuman-neck-seam-weights",
 "title": "The MetaHuman body/head seam coincides at rest but its two sides carry different weights: average them or it opens in every pose",
 "stages": [
  "low_uv",
  "rig"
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
   "scope": "neck_seam in the low report (pairs, largest move, largest weight difference before); the gap between the border vertices of body and head on the posed copy"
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
# The MetaHuman body/head seam coincides at rest but its two sides carry different weights: average them or it opens in every pose

**Symptom.** On a MetaHuman low posed onto its high, the border vertices of the body and of the head at the base of the neck sat 0.17-0.54 mm apart (median 0.32), an open crack that the 0.1 mm weld leaves, with 10 crossings between the two borders.

**Cause.** At rest the 93 seam pairs coincide (within 0.0001 mm). Their weights do not: up to 0.039 apart (median 0.015) on spine_04, the clavicle and the shoulder correctives, because the MetaHuman body and head are separate meshes weighted separately. The pose fit turned the clavicles a few degrees, and the two sides followed different blends. In the engine the same happens in every animation.

**Fix.** Before the UV chain, each head border vertex and the body border vertex at its position (with the body's UV-seam duplicates) take their midpoint and the mean of their two weight sets (`stitch_seam`). Later weight steps lock the mesh borders, so the seam stays matched.

**Check.** `neck_seam` in the prepare report and the gap of the seam on the posed copy.
