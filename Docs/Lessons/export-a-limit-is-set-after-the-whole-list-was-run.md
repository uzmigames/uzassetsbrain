<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-a-limit-is-set-after-the-whole-list-was-run",
 "title": "A limit for a batch is set after the whole list was run into scratch, not after two samples",
 "stages": ["export", "tooling"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "the measured value of every file of the batch, sorted, before the limit is decided and before the first file is replaced"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A limit for a batch is set after the whole list was run into scratch, not after two samples

**Symptom.** 207 finished meshes were converted again to mend the sign of the tangent. The new files were allowed 2 % more vertices. 42 of them went over it, up to 17.5 %, and stayed behind with the old fault although nothing was wrong with them.

**Cause.** The limit came from two samples, both large bodies with few borders between mirrored UV parts. A vertex is split where the sign changes along such a border, so a small prop with many mirrored parts grows far more than a body does. The limit also measured the wrong thing: the count of vertices, not whether the surface is the same.

**Fix.** Run the whole list into a scratch folder first; nothing is replaced. Print the value for every file, sorted. Then set the limit from that list. What decides if a file is good is the comparison corner by corner: position, normal, UV, tangent direction and skin the same bytes, only the sign different. Growth is only a warning for a splitter gone wrong.

**Check.** Before the first file is replaced, the table with every file and its value is there, and the limit has a reason that names the files next to it.

**Limit.** Seen on one conversion. The cost of the added vertices was not measured in the engine.
