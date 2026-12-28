<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-cloth-faces-are-wound-with-their-normals",
 "title": "A two-sided cloth whose faces are wound against its normals draws nearly black",
 "stages": ["geometry", "render"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "a test that the faces of every cloth part look the way of their normals"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A two-sided cloth whose faces are wound against its normals draws nearly black

**Symptom.** A knot and two ribbon tails built by script drew nearly black; the band beside them, of the same cloth, was right.

**Cause.** On a two-sided material their faces were wound against their normals.

**Fix.** Wind the faces with the normal.

**Check.** A test that every face of the cloth looks the way of its normals (in `Pipeline/hair/tests/test_plait.py`: `test_cloth_faces_look_the_way_of_their_normals`).
