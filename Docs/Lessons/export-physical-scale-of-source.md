<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-physical-scale-of-source",
 "title": "Review the physical scale after importing or swapping a normalized source",
 "stages": [
  "generation",
  "fit",
  "export"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "bounding box in metres, scene unit/scale_length, matrix/scale and export/reimport axes against the size in the contract and the reference"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "framing and position after the round trip, without compensating with the camera"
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
# Review the physical scale after importing or swapping a normalized source

**Symptom.** Hand items that measured 24-34 cm in the first assembly were near 1.91 m, under an identity matrix, in a later one.

**Cause.** A generator normalizes every model to about the same size. Swapping or importing the source again brought that normalization back without the piece's real size.

**Fix.** After each import, swap or export, measure the piece and give it the size of its contract. Never reuse the dimension of the previous source.

**Check.** Bounding box in metres, scene unit and scale_length, matrix and axes of export and reimport. Then framing and position after the round trip, without blindly compensating with the camera.

**Limit.** Axis convention: glTF (x, y, z) → Blender (x, −z, y). A change of exchange format needs its own measured round trip.
