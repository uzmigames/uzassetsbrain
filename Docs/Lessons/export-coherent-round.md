<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-coherent-round",
 "title": "The project, maps and derivatives must identify the same round",
 "stages": [
  "export",
  "qa"
 ],
 "archetypes": [
  "humanoid",
  "cloth-tunic",
  "plate-armour",
  "leather-strap-belt",
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "paths, hashes and rounds of the paint project, .blend, maps, GLB/FBX and review pictures in the manifest"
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
# The project, maps and derivatives must identify the same round

**Symptom.** The paint project had moved ahead while the .blend, the maps and the GLB/FBX stayed old, and all of them were delivered together.

**Cause.** The delivery record did not say which round each derivative came from.

**Fix.** Record the real round of every file and name the derivatives that are still old. Do not overwrite files another session is working on to make the record look clean.

**Check.** Paths, hashes and rounds of the paint project, .blend, maps, GLB/FBX and review pictures in the manifest.

**Limit.** A coherent delivery does not approve the painting. An equivalent re-export may well have the same hash: verify the round and compare the pixels, do not demand a different hash.
