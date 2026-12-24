<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-invalid-when-mesh-or-uv-changes",
 "title": "Tie the bake and masks to the round's mesh and UV",
 "stages": [
  "bake",
  "low_uv",
  "export"
 ],
 "archetypes": [
  "humanoid",
  "plate-armour",
  "cloth-tunic",
  "leather-strap-belt",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "Compare the file/object/UVMap, transforms, triangulation and source of the bake/masks with the current round's dependencies."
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
# Tie the bake and masks to the round's mesh and UV

**Symptom.** A new mesh or UV was painted with the bake or the masks of the one before.

**Cause.** Old derivatives stayed associated with a new source or UV.

**Fix.** Record, for each map, hashes with method and state: the mesh, UVMap, transforms, triangulation and source. A change of any of them invalidates the bake, the masks that depend on it, the fidelity comparison and the old exports.

**Check.** Compare the file, object, UVMap, transforms, triangulation and source of the bake and masks with the current round.

**Limit.** Metrics and maps of one version prove nothing about another, however small the change.
