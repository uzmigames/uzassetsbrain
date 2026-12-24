<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-texels-projection-resolution",
 "title": "Separate detail, projection and delivery resolution",
 "stages": [
  "low_uv",
  "painting",
  "export"
 ],
 "archetypes": [
  "hand-accessory",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "texels per size of the detail, filtering, direction and projection, and mips at the delivery resolution, in close-up and at viewing distance"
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
# Separate detail, projection and delivery resolution

**Symptom.** Lost definition was blamed on the resolution of the map, again and again.

**Cause.** The nominal resolution was the explanation because nobody had measured how many texels a detail has.

**Fix.** Measure texels per size of the detail, then projection, direction and filtering at the delivery resolution. Keep the authoring map apart from the final game map. More pixels do not repair a bad UV or a lost construction.

**Check.** Close-up and viewing distance, at the final resolution and with real mipmaps.

**Limit.**
- A line of about one texel breaks up; give it several.
- A source several times denser than the target turns into stippling: filter it to the final texel size before projecting it, and test that per source.
- On one book, 4K instead of 2K brought little character with scale, light and camera kept. That says nothing about another piece: measure texels per centimetre (`Pipeline/environment/texel.py` for props).
