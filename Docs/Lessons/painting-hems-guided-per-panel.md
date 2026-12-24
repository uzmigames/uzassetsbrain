<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-hems-guided-per-panel",
 "title": "Hems follow the panel's construction, not each tear",
 "stages": [
  "painting"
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
   "scope": "the trim is continuous across the seams and leaves out inner cutouts, in ID, BaseColor and PBR"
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
# Hems follow the panel's construction, not each tear

**Symptom.** Braided trims followed the teeth of each tear and went around holes.

**Cause.** The mask was the distance to the nearest border, so the damage drew the whole line.

**Fix.** One smoothed guide line per panel of the garment, and a trim of constant physical width along it (`Pipeline/painting/regularize_garment_hem.py`, `regularize_garment_trim.py`). Damage cuts the trim; it does not lead it.

**Check.** The trim is continuous across the seams and leaves out inner cutouts, in ID, BaseColor and PBR.
