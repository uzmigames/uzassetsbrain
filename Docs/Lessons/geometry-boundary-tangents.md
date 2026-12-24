<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-boundary-tangents",
 "title": "A fixed position at the boundary does not preserve surface continuity",
 "stages": [
  "geometry",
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
   "scope": "dihedral angle per corresponding edge and face orientation in the patch and its transition, not only the global maximum"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "neutral and grazing-light clay in the views of the reference and of the version before"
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
# A fixed position at the boundary does not preserve surface continuity

**Symptom.** Patches on a staff head passed every numeric gate (no crossings, manifold, the border points untouched), but the clay showed incisions and triangular grooves along the border.

**Cause.** Keeping the position of the border points without their tangents changes the fold at every border edge. The crossing test leaves out neighbouring faces, so it does not see it.

**Fix.** When a patch is built, take the outgoing tangents at the border from the valid source as well as the positions, and compare corresponding edges.

**Check.** Dihedral angle per corresponding edge in the patch and the transition: in one candidate a single edge went from 2.3° to 62.4° and 37 pairs from under 15° to over 30°, with 0 crossings. Then neutral and grazing-light clay.

**Limit.** A smooth border does not make the form right: another candidate had no new fold over 90° and still ended in a flat box where the reference shows a short dome.
