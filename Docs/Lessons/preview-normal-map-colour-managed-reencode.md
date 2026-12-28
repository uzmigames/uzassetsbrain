<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "preview-normal-map-colour-managed-reencode",
 "title": "A normal map scaled inside Blender and re-encoded by the glTF exporter goes through the view transform: sawtooth patches per UV island",
 "stages": [
  "bake",
  "export",
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "re-import the exported GLB in Blender and render the same raking-light close as the source low with its baked normal map; the two must match"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# A normal map scaled inside Blender and re-encoded by the glTF exporter goes through the view transform: sawtooth patches per UV island

**Symptom.** In a 3D preview the baked boots of a character showed bright flat triangles and sawtooth patches on the toes, shaped like the UV islands. Turning the normal map off removed them.

**Cause.** The bake was right: the source low with its 4K normal map, rendered in Blender under raking light, is smooth. The exporter of the preview called `image.scale()` on the maps, which makes the glTF exporter re-encode the pixels, and the re-encode goes through the scene's view transform (AgX by default). That bends tangent-space normals non-linearly; since every UV island has its own tangent frame, the error jumps at island borders.

**Fix.** Downsize maps outside Blender (PIL, no colour management: the normal as lossless 8-bit PNG, the AO as JPEG) and let the exporter copy them unchanged (`export_image_format='AUTO'`); set the scene's view transform to Standard before any export.

**Check.** Import the exported GLB again and render the same raking-light close as the source low; the two must match.

**Rule of thumb.** Never resize or save a normal map through Blender's image pipeline with a display transform. When Blender must write it, use an isolated Raw scene, as `Pipeline/archive/blender/painting/bake_normal_pair.py` does.
