<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-round-trip-normals-microfaces",
 "title": "Reimport to check the export's normals and microfaces",
 "stages": [
  "export",
  "qa"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "reimport the exported copy and compare geometry, UV per corner, triangulation, normals and microfaces with the saved source"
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
# Reimport to check the export's normals and microfaces

**Symptom.** An imported GLB showed shading wedges, or an export had lost its smallest faces.

**Cause.** Custom normals, triangulation and coincident pairs of faces changed on the way through import and export.

**Fix.** Look at the imported normals and triangulation before blaming the UV. Export from copies and reimport to compare geometry, UV and normals; do not allow a silent cleanup of the source mesh.

**Check.** Reimport the exported copy and compare geometry, UV per corner, triangulation, normals and microfaces with the saved source.

**Limit.** One case came from custom normals on long triangles, another from five coincident face pairs whose indices had to be split in the exported copy. The repair belongs to the piece; the round trip belongs to every export.
