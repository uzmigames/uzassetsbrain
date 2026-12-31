<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-mirrored-axes-turn-the-tangent-sign",
 "title": "Relief lit upside down in one engine only: the export mirrors the axes and keeps the tangent sign",
 "stages": [
  "export",
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "in-validation",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the direction of the bitangent of the written file against the picture's rows, measured by a reader that is not the writer: for maps with green down it runs down the picture"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one piece with fine relief in the running engine, light from above: grooves are dark on their upper edge, as in the viewer"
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
# Relief lit upside down in one engine only: the export mirrors the axes and keeps the tangent sign

**Symptom.** Every finished model showed its fine relief as if lit from below in one engine. The same maps were right in the viewer and in the other engine. Nobody saw it for days: the large form is right, only the small relief is turned.

**Cause.** The export for that engine mirrors one axis of the model. The tangent sign had been computed for the model that is not mirrored and was written as it was. A mirror turns the bitangent, so the sign has to turn with it.

**Fix.** The sign is turned where the axes are mirrored. Only the mesh file is made again; pictures and all other formats stay.

**Check.** The two above, the first one for every written file, by code that does not share the writer's.
