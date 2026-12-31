<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-clean-the-border-of-a-cut-before-reduction",
 "title": "a ragged cut in a dense mesh turns into false loops in the low; clean its border before the reduction",
 "stages": [
  "low_uv"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "Euler number and open edges of the cut piece before the reduction, and of the low after it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A ragged cut in a dense mesh turns into false loops in the low; clean its border before the reduction

**Symptom.** A body whose mouth had been cut open came out of the reduction with dozens of small handles (Euler number -98 for two shells of one opening each, which should give 2) along the opening. It looked whole in clay.

**Cause.** The faces were taken away one by one by a distance test, so the border was ragged and touched itself at single points. The reduction welds such points into bridges and holes.

**Fix.** Before the reduction take away, until nothing changes, every triangle with two or more open edges and the fan of every vertex where the border meets itself. In the case seen 805 of 4.8 million triangles; the low then had the number of the source and no edge with more than two faces.

**Check.** Euler number (vertices - edges + faces) and open edges of the piece before and after the reduction; a cut piece keeps one border for each opening.
