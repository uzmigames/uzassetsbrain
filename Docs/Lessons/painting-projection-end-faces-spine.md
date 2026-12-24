<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-projection-end-faces-spine",
 "title": "Side projection can collapse on the end face",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the end face and the chamfer in the mask, the BaseColor and the PBR render, in close-up and at viewing distance"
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
# Side projection can collapse on the end face

**Symptom.** The weave of a book's spine was stretched into lines on the end face.

**Cause.** A side projection with V = z collapses on faces where z is constant.

**Fix.** A smooth change to the XY projection on the end faces, weighted by the normal and at the same physical scale. Triplanar projection does this by itself.

**Check.** End face and chamfer in the mask, the BaseColor and the lit render.

**Limit.** Blur and contrast do not repair a collapsed coordinate. The cure was recommended and not proven on that piece.
