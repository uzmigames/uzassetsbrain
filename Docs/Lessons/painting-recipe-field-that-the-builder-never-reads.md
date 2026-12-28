<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-recipe-field-that-the-builder-never-reads",
 "title": "A builder that skips a field of its recipe without a word makes a wrong picture that looks finished",
 "stages": [
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every field that occurs in the recipes, by kind of layer, against the fields that the builder reads: none is left over, or the report names it"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "preview of every metal beside a real metal and beside the preview before"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A builder that skips a field of its recipe without a word makes a wrong picture that looks finished

**Symptom.** Nine smart materials of iron and bronze looked dull on their preview balls. Nobody took it for a fault. Another program that read the same recipes found it: 112 colour layers name how metallic they are.

**Cause.** The builder of the previews switched the metal channel of those layers on and never gave it the value. Colour and roughness had their line, metal had none. The painter of the creatures, a second script for
the same recipes, had it: the two had grown apart. Nothing failed, because a field that nobody reads raises no error.

**Fix.** One line gives the channel its value. The count of all fields against those that the builder reads found two more in a second: the turn of a swatch (one layer) was ignored too, and is now applied; the
relief drawn from a map of the creature (three layers) cannot be made on the ball, and the report now names it as left out.

**Check.** Run that count whenever a recipe gets a new field or a second program begins to read the recipes.

**Limit.** The count shows that a field is read, not that it is used rightly. Seen on five previews beside the old ones: three irons shine as metal, the turned swatch lies turned.
