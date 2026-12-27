<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-hair-scatter-set-on-black-turns-pale-hair-black",
 "title": "One scatter number for every hair colour: what keeps a black mane black turns a cream mane black too",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "hypothesis",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every colour variant beside the viewer's picture of the same variant, same camera, same saddle: mean colour of the mane on both sides; the palest and the darkest variant first"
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
# One scatter number for every hair colour: what keeps a black mane black turns a cream mane black too

**Symptom.** An animal with four coats in Unreal, mane and tail as cards with the shading model Hair. The brown and the black one matched the viewer. The white one had a black mane where the viewer shows cream, the grey one a mane and tail far too dark. A sheet of the engine's pictures alone was passed as good: a white animal with a black mane looks natural.

**Cause (hypothesis, not yet proven by a second picture).** The texture was right (mean 177/169/159) and so was the material instance. In the shading model Hair the input Metallic is the scatter, and the light it adds goes with the square root of the colour times this number. At .3 a black mane had a grey haze, so it was set to .03 for all coats. Pale hair gives back nearly all its light that way and lost it.

**Fix (pending).** Scatter is a number of each coat, not of the material: start near the square root of the linear brightness of the hair, keep .03 where black was accepted.

**Check.** A number set on one variant is looked at on the palest and on the darkest before the rest is made, each beside the viewer's picture and not alone. Give both programs the same film curve first, or the difference of the curves hides the one of the hair. A check of names and versions of the pieces does not see this.
