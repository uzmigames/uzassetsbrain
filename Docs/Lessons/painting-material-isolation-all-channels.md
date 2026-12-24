<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-material-isolation-all-channels",
 "title": "Isolate materials by geometry and in every channel",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "hand-accessory",
  "leather-strap-belt",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the flat ID from the front, back, section and cover; then Height, Normal, Roughness and Metallic"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Isolate materials by geometry and in every channel

**Symptom.** Masks spilled from one material into its neighbours: leather, metal, rim and ribs of a book.

**Cause.** Elliptical and rectangular borders and a projection from the front alone ignored the construction.

**Fix.** Take the borders from the geometry: steps, height and radius measured on the mesh, or the region ID of the high.

**Check.** The flat ID from every side, then every channel, not only the colour: a mask can be right in BaseColor and wrong in Height or Roughness.

**Limit.** A mask that isolates iron is not yet the Metallic map of iron with rust.
