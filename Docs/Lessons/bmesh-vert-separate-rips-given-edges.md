<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bmesh-vert-separate-rips-given-edges",
 "title": "bmesh.utils.vert_separate rips every edge it is given: pass an empty list to split only a vertex's disjoint fans",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the topology check's multi_fan_vertices on the low is 0; a two-fan bow-tie test in Blender: the edge list leaves 1 multi-fan vertex and 2 new border edges, the empty list leaves 0 and none"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-13"
}
LESSON_JSON_END -->
# bmesh.utils.vert_separate rips every edge it is given: pass an empty list to split only a vertex's disjoint fans

**Symptom.** Welding the borders of a MetaHuman low merged distinct surfaces at the eye and lip corners into bow-tie vertices (269-321). Splitting them with `bmesh.utils.vert_separate(v, edges)`, where `edges` were the edges inside each extra fan, still left 24 vertices with several fans and re-created crossings between adjacent triangles.

**Cause.** `vert_separate` first rips open every edge it receives that has more than one face, then separates the vertex's disjoint fans. Passing the edges inside a fan cuts that fan along them: new border edges appear, and the far end of a ripped edge, when it already sat on a border, now has two fans of its own. Measured on a two-fan bow-tie in Blender 5.2: with the fan's edges, 9 vertices, 10 border edges and 1 multi-fan vertex remain; with `[]`, 8 vertices, 8 border edges and 0.

**Fix.** Call `bmesh.utils.vert_separate(v, [])` once on each vertex with more than one fan: it gives every disjoint fan its own vertex and touches no edge.

**Check.** The two-fan test above, and `multi_fan_vertices` in the topology report of the low.
