<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-sculpted-weave-under-four-texels-reads-as-plaster",
 "title": "A weave sculpted finer than the texels can draw reads as plaster; leave the weave to the material",
 "stages": [
  "bake",
  "geometry",
  "painting"
 ],
 "archetypes": [
  "cloth-tunic",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "pitch of the finest sculpted pattern times the texel density: under about 8 texels a wave it is not sculpted"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a clay close-up of a hand of cloth and the baked normal of the same place: cloth, or plaster and beaten metal"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A weave sculpted finer than the texels can draw reads as plaster; leave the weave to the material

**Symptom.** The cloths of a set read in clay and in the baked normal like rough plaster or beaten metal, not like cloth, although folds, seams and braid were right.

**Cause.** A herringbone weave 0.22 mm high at a pitch of 3.4 mm was sculpted into the high, over a noise of 0.7 mm. At 10 texels a centimetre that is 3.5 texels a wave with about 22 degrees of tilt: the bake cannot draw a thread at that size, it draws grain of high contrast, and the ambient occlusion and the curvature pick the grain up as dirt.

**Fix.** No weave in the high. The cloth keeps a broad unevenness of 0.2 mm; folds, seams, quilting and braid carry the form. The weave comes from the material of the paint, at its own scale in millimetres on the model. Baked again without the weave, the cloths read as cloth: smooth folds, clear seams, no grain in the occlusion.

**Check.** Multiply the pitch of the finest sculpted pattern by the texel density of the piece before the high is built; look at one close clay view and at the baked normal of the same place.

**Limit.** A weave that is meant to be felt at arm's length, such as a coarse sackcloth of 8 mm, is large enough to sculpt.
