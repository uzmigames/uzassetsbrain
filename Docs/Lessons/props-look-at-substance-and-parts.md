<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "props-look-at-substance-and-parts",
 "title": "Low and UV of a batch: the numbers pass while the substance is wrong, so look at three pictures per prop",
 "stages": [
  "low_uv",
  "qa"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a front view coloured by the substance of each face, and the pictures of the parts and of the UV sheet, for every prop"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Low and UV of a batch: the numbers pass while the substance is wrong, so look at three pictures per prop

**Symptom.** A chest passed every number (45 islands, 0 overlaps, worst stretch 1.57) with the iron straps of its body labelled wood and joined to the planks. Cloth, resin and bone were cut into slivers. One prop had even stopped with an error and was counted as done.

**Cause.** The report measures the UV, not whether a face is iron. Parts are found by creases, and cloth, resin and bone are all crease. The batch script printed the failure and ended as a success.

**Fix.** The script ends with an error when a prop fails. A look at the substance of the faces comes before the bake. Soft things get their parts by shape on the clean mesh (`Pipeline/environment/props/prop_charts.py`), not by creases.

**Objects of many substances.** On a kitchen table with a cleaver and meat on it, both were read as wood: a region between creases votes for one substance, and theirs held the table too. Lay the photograph on the mesh by its inner edges and read the ID picture directly; only clear readings count, and they grow along the surface.

**Check.** Three pictures per prop, by eye. Two dark substances in contact (coal and burnt iron) are told apart by construction, not by the ID picture.
