<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-maps-native-precision",
 "title": "A saved paint project does not prove the delivered maps: compare at native precision",
 "stages": [
  "export",
  "qa"
 ],
 "archetypes": [
  "cloth-tunic",
  "hand-accessory",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "bytes and native pixels of two exports against the delivery frozen by hash; identity told apart from equivalence"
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
# A saved paint project does not prove the delivered maps: compare at native precision

**Symptom.** A paint project opened again and exported gave maps that were not the delivered ones, and the comparison had called them equal.

**Cause.** The comparison was made on a reading reduced to 8 bits, and the saved project was taken as proof of the maps.

**Fix.** Open a byte-identical copy of the project, export with the recorded preset, resolution and bit depth into a new folder, export a second time, and only then compare with the delivery at native precision.

**Check.** Bytes first, then native pixels. Say "identical" only for equal bytes; otherwise name the largest difference.

**Limit.** `PIL.Image.open` reduces an RGB PNG of 16 bits to 8 and hides differences; use a native read, such as `image.pixels.foreach_get` with Non-Color in Blender. Re-exports measured in practice differed by 1 or 2 levels of 255 in about half of the normal map's pixels, or by up to 12 of 65,535 (0.026°), with the other maps identical. These are observations, not tolerances.
