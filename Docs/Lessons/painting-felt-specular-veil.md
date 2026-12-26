<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-felt-specular-veil",
 "title": "Felt with default specular gets a grey veil: washed out, too light and plastic-looking",
 "stages": [
  "painting",
  "render",
  "export"
 ],
 "archetypes": [
  "cloth-tunic",
  "wrapped-cloth-sash",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the same view under ref_match with Specular IOR Level 0 (diagnostic only): RGB median, L p10/p50/p90 and saturation per region against the normal render and the reference; if the albedo matches without specular, the veil is the cause"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "reference beside render: the felt reads as saturated and matte, with no grey film on the areas facing the light"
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
# Felt with default specular gets a grey veil: washed out, too light and plastic-looking

**Symptom.** A dark red felt looked washed out, too light and like plastic. Its albedo was already dark and saturated (median sRGB 66/23/22), but the render came out 88/56/55 with saturation 0.37, against 77/41/40 and 0.49 in the reference.

**Cause.** The default dielectric specular (F0 about 4 %) under a large, soft studio puts a grey film of +20 to +30 on G and B. That desaturates the red and lifts the darks. Real felt reflects little, because the fibres scatter the light:

| Felt, front | sRGB median | L p10/p50/p90 | saturation |
|---|---|---|---|
| reference | 77/41/40 | 27/53/82 | 0.49 |
| default specular | 82/49/48 | 39/60/70 | 0.42 |
| no specular (diagnostic) | 72/26/25 | 23/41/55 | 0.66 |
| specular weight 0.5 (F0 about 2 %) | 82/44/42 | 35/56/74 | 0.48 |

**Fix.**
- A specular weight per material: felt 0.5, leather and iron 1.0. In Blender the Specular IOR Level is 0.5 × weight; glTF carries it in `KHR_materials_specular`; in Unreal the Specular pin is 0.5 × weight.
- Do not compensate by lowering the G and B of the albedo or by changing the light.

**Check.** The render with the weight landed in the range of the reference (table).

**Again, on black hair (2026-12-26).** The black lower legs of a bay animal looked grey-brown, paler towards the hoof: L 14 to 24 in the picture with sRGB 32/21/16 in the map. Roughness .67, and .86 where a layer of road dust made it matt, gave a haze as strong as the colour. A darker colour alone took off 2 to 3 L.
Roughness .56 and a metallic of .42 (it lowers the 4 % of a dielectric when the colour is black; for a material without a specular map) brought L 10 to 17, matt and black; roughness .46 looked like rubber on the joints. So on anything black measure the picture, not the map, and look at the shine first.

**Limit.** A sheen over the whole felt (weight 0.7) washed it out again. The velvety look of the reference is local, on ridges and worn edges, and comes from the light fibres. An engine material that ignores the specular map gets the veil back.
