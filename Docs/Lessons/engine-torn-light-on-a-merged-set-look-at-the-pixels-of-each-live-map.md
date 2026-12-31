<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-torn-light-on-a-merged-set-look-at-the-pixels-of-each-live-map",
 "title": "Torn light on a merged set: read the pixels of each live map before touching the material",
 "stages": [
  "engine"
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
   "scope": "each map of a live instance, raw channels without the empty cells: the normal has a mean near 0.5 in two channels, none in the third and no vector longer than one; the packed map is not the normal; the side of the sheet is the one meant"
  }
 ],
 "rule": null,
 "sources": [
  "https://github.com/anticto/Mutable-Documentation/wiki"
 ],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Torn light on a merged set: read the pixels of each live map before touching the material

**Symptom.** Every surface of the merged armour had torn white and black patches, on metal and cloth alike. Size, colour space and compression of the maps were all as they should be. The sheet was also half the side that was meant.

**Cause.** A script linked the pictures to the pins of the graph by a part of the name. "ORM" lies inside "Normal", so the packed map of occlusion, roughness and metal went into the normal. The object compiled without a word. The half side had another cause: the merge takes the pixels of a grid cell from the reference picture of the pin, and with none set it takes the first picture joined there, which was the smaller one of the body.

**Fix.** Pins are found by their exact name first. Each map pin of the shared section gets an empty reference picture of the full sheet; as the default of the material alone it was not used.

**Check.** The one above, inside the command that measures the live instances. It has to fail when the packed map is given to it as the normal. Leave out the black cells of slots with nothing worn, or a half dressed figure is refused although its maps are right.
