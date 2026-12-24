<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-meshy-clean-worn-photo",
 "title": "Generate the piece from clean photos of the piece as worn",
 "stages": [
  "generation",
  "geometry"
 ],
 "archetypes": [
  "plate-armour",
  "shoulder-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the generator's previews (front, back, sides) compared with the reference views before importing"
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
# Generate the piece from clean photos of the piece as worn

**Symptom.** Attempts at a shoulder pad produced three kinds of failure: shapes that did not match the reference, a piece textured entirely in one brown, and two separate half-shells.

**Cause.** The input picture had straps, lining and body together with the piece, and showed angles that are not those of the equipped character. A generator reproduces what it receives.

**Fix.**
1. With the image model, edit the piece's reference to show only its own material.
2. Make pictures of the piece at the angles in which it appears when worn.
3. Use one view, or front and side. Several views only work when they agree with each other.

**Check.** Compare the previews with the reference views before importing. The final shape goes through the geometry gate as usual.

**Limit.** The back of a piece that no picture shows is an invention of the generator. A new generation replaces an approved source only after comparing what improved and what was lost.
