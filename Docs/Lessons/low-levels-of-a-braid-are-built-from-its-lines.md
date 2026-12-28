<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-levels-of-a-braid-are-built-from-its-lines",
 "title": "The levels of detail of a braid are built again from its lines, not thinned from the strips of loose hair",
 "stages": ["geometry", "low_uv"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "every level of the braid in the viewer, at the distance of that level"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# The levels of detail of a braid are built again from its lines, not thinned from the strips of loose hair

**Symptom.** The far levels of a mane are made by leaving out cards and thinning strips to two points a row. A braid is not made that way.

**Cause.** That way fits loose strips; it does not fit three strands wound round one another.

**Fix.** Build each level from the lines again, with fewer strands, rows and points (`Pipeline/hair/plait.py`).

**Check.** Look at every level. A piece that has levels of its own keeps them; the common level step joins them with the levels of the loose hair.
