<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-raw-and-coverage-stages",
 "title": "Preserve the RAW bake and account for every change to used surface",
 "stages": [
  "bake",
  "qa"
 ],
 "archetypes": [
  "plate-armour",
  "leather-strap-belt",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the RAW, invalid, hit, centre, triangle and stage masks exist with their hashes; flagged versus changed texels, centre without hit, the edge ring and every fallback on used texels are counted"
  },
  {
   "check": "visual",
   "cost": "expensive",
   "scope": "compare the RAW and the repaired map from the same cameras, without replacing used vectors to pass the gate"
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
# Preserve the RAW bake and account for every change to used surface

**Symptom.** A repair step of the normal map changed used surface, wrapped around the border of the sheet through `np.roll` and kept neither the RAW nor a mask: 144,983 texels on a belt, 4,103 on a sash, 3,866 on a bracer. The fidelity it reported had not been shown.

**Cause.** A low Z was treated as an invalid normal; the mask by texel centre left out pixels touched by thin triangles; and the report counted only the final repair, not the fallback of the hit stage.

**Fix.** The bake tools keep the RAW, the masks and their hashes, repair padding without wrapping, tell apart texels covered by a triangle, by its centre, by a hit and by the edge ring, and record the replacements of all stages in `used_surface_summary`. A new asset is checked again with its own recipe.

**Check.** Account for flagged versus changed texels, centre without hit, the extended edge ring and every fallback on a used texel. Compare the RAW and the derivative from the same cameras.

**Limit.**
- Z < 0.15 only flags a texel for inspection: a legitimate Z of 0.14 must stay bit-identical. `--repair-scope all` is for diagnosis.
- Texel centres miss slivers: on one mesh 191 centres against 254 texel squares in the same two triangles. Dilating an empty mask does not help; test the triangle against the square.
- Blender's bake with margin 0 only produces hits at the texel centre, so the ring around an island is not a miss. A first version of the count confused the two.
- With the RAW kept, coverage can be counted again without a new bake.
