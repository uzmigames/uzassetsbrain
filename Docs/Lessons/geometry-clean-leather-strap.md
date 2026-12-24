<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-clean-leather-strap",
 "title": "Leather strap: rebuild as a clean band, do not remap an irregular mesh",
 "stages": [
  "geometry",
  "low_uv"
 ],
 "archetypes": [
  "leather-strap-belt"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "retopology-strap-band-builder",
   "cost": "cheap",
   "scope": "constant rectangular section, no twist, UV in a straight strip along the real length"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "close-up of the junction with the central piece (gem or buckle) with the checker and with the paint"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Leather strap: rebuild as a clean band, do not remap an irregular mesh

**Symptom.** Chest straps came out twisted and wavy, and the texture was stretched where they meet the central piece.

**Cause.** The old irregular mesh was repositioned and the UV was transferred from it. Its irregularities came along.

**Fix.**
- Make the strap again with `Pipeline/retopology/strap_band_builder.py`: a constant rectangular section that passes under the central piece and follows the support's surface without twisting.
- The UV is laid out in straight strips along the real length.
- The central piece keeps its UV and paint.
- Stitching and wear follow the long edges in 3D, at physical scale. A mask by distance to the whole border of the strap also follows its end and its tongue and draws a line across it.

**Check.** Checker and a close-up of the junction before any paint. In the paint: no solid line in place of stitching, no stitching only at the ends, no perfect ring around the holes.
