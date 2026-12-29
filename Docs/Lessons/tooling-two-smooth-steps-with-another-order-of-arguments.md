<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-two-smooth-steps-with-another-order-of-arguments",
 "title": "A mask for one part that covers the whole piece: two smooth-step helpers count their arguments the other way round",
 "stages": [
  "paint"
 ],
 "archetypes": [
  "all"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "low",
   "scope": "the mean of every mask before the first export: a mask meant for a part of the piece with a mean over 0.6 is looked at"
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
# A mask for one part that covers the whole piece: two smooth-step helpers count their arguments the other way round

**Symptom.** The first paint of a set of whiskers was flat by measure in colour and in roughness, though the recipe had a dark root, wear and grime. Nothing failed: high, bake, masks and export all ran to the end.

**Cause.** One library writes the smooth step as `ss(x, a, b)`, the scripts of the neighbouring pieces as `ss(a, b, x)`. A formula copied from one to the other gives valid numbers between 0 and 1, so nearly every mask lay over the whole piece.

**Fix.** The arguments were turned round and the high, the bake, the masks and the paint were made again. Read the head of the helper before a formula is copied between scripts; name the arguments in the call where the language allows it.

**Check.** Print the mean of each mask, or look at all masks on one sheet, before the first export.

**Limit.** The same mistake the other way round gives an empty mask, which the mean shows as well.
