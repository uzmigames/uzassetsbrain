<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-dye-areas-fit-the-alpha-of-the-orm-as-area-and-strength",
 "title": "The map of the dye areas needs no texture of its own: area and strength in one byte, in the alpha of the ORM",
 "stages": [
  "bake"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after the block compression decode the byte again and compare with the mask: mean error of the strength under .025, under 7 % of the texels further off than an eighth, red, green and blue unchanged"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# The map of the dye areas needs no texture of its own: area and strength in one byte, in the alpha of the ORM

**Symptom.** Pieces were painted, delivered and only later given a mask for their colours, some never; and the mask was a fourth picture of four channels for each material.

**Cause.** The mask was no step of the route, so it depended on somebody remembering it. It was kept apart because four areas seem to need four channels.

**Fix.** The areas are named beside the bake, from its regions, and made again after the paint without blood, rust and dirt. Of the byte the upper two bits name one of four areas, the lower six carry its strength, with four free steps at both ends of each area for the error of the compression. Measured on three sheets of 2048 in BC7: same file size, error of the other channels 1.1 to 1.4 before and 1.3 to 1.5 of 255 after, at most 0.2 % of the texels wrong. The normal map cannot take it (BC5 has two channels); the alpha of the colour is already glow or cut-out.

**What does not work.** Averaging the byte: between area 0 and area 3 the mean names area 1 or 2. A shader reads the four texels one by one and mixes what it decoded; smaller levels are made from the strengths, not from the byte. A wide passage from one area into another is lost, the stronger one takes the point, so areas are drawn with narrow borders.

**Check.** Decode after compression and compare with the mask; a level of the picture further away names no area that the first one does not have there.
