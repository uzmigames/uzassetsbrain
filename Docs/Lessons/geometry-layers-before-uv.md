<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-layers-before-uv",
 "title": "UV and normals do not recover lost layers",
 "stages": [
  "geometry",
  "low_uv",
  "bake"
 ],
 "archetypes": [
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "lapel, lining, ruffle, openings and thickness in clay from several views; low with its normal map against the approved high and the reference"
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
# UV and normals do not recover lost layers

**Symptom.** Three versions of a tunic passed the UV check and had lost the lapel, the lining, the ruffle and the right opening.

**Cause.** The low was one radial shell; it cannot carry the layered construction of its source.

**Fix.** Check the construction before the UV, and low with normal map against high after the bake, in clay and in several matching views. A radial grid of one shell does not represent overlapping layers. A normal map does not bring back silhouette or thickness.

**Check.** Lapel, lining, ruffle, openings and thickness in clay from several views.
