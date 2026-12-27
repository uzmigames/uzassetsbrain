<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-viewer-takes-a-light-shell-for-skin",
 "title": "A viewer that guesses skin by colour lights a pale shell like skin",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the piece in the viewer beside its approved render, same light"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every rule by which the viewer guesses a material, asked against the colours and the packed map of the piece"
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
# A viewer that guesses skin by colour lights a pale shell like skin

**Symptom.** A light, warm shell of hard matter looked soft and lit from within in one viewer, and right in every other.

**Cause.** The viewer had no mark for skin. It took every light, warm colour for skin unless the metal channel of the packed map (blue) was at least 70 of 255. The shell was no metal, so it fell under the rule.

**Fix.** In the copy made for that viewer the blue channel of the shell is lifted to the threshold; the delivered maps stay as they are. Better, where the viewer is ours: a mark for skin in the material in place of the guess.

**Check.** Read the rule of the viewer before the colours are blamed, and look at the piece in it beside the approved render.
