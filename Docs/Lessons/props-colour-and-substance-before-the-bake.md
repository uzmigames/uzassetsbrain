<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "props-colour-and-substance-before-the-bake",
 "title": "Try colours and look at substances on the raw high, before the first bake of a batch",
 "stages": [
  "generation",
  "bake",
  "painting"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "flat colours on the high beside its picture; the substances of every piece from two sides"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-24"
}
LESSON_JSON_END -->
# Try colours and look at substances on the raw high, before the first bake of a batch

**Symptom.** Blue edges on iron, salmon-coloured cliffs, a bar of a door in limestone, bands of a barrier in wood: all seen only on the painted piece. Two pieces were baked twice for it.

**Cause.** The ID picture shows one side and is a first guess, and the bake reads the ID: a wrong band costs the bake and the paint. The match of the tones multiplies the weak blue of a warm colour.

**Fix.** Two looks before any bake, for the whole batch in one go (`Pipeline/environment/props/`): `prop_look.py id` from both sides; what is regular (bars, bands, plates, rivets) is measured on the mesh and written as a rule. `try_paint.py` draws the flat colours on the raw high beside the picture, in about ten seconds for three pieces; a paint made twice costs three to five minutes.

**Check.** Every finished piece beside its picture, never alone: alone, a salmon cliff looks good.
