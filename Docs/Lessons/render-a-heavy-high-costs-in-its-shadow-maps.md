<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-a-heavy-high-costs-in-its-shadow-maps",
 "title": "A high of many millions of triangles is slow because of its shadow maps, not because of the picture",
 "stages": [
  "render",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "time of each pass of one frame, before anything is made faster"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# A high of many millions of triangles is slow because of its shadow maps, not because of the picture

**Symptom.** Turning a bare high of tens of millions of triangles took 30 to 33 ms a frame, and up to 37 ms close to it.

**Cause.** The mesh was drawn once for the picture and once more for the shadow map of each of eight lamps. Everybody first looked at the picture, which was the cheap part.

**Fix.** The high is drawn once into dots that every lamp can light. While something moves, a coarse version of the mesh casts the shadows; standing still, the whole one does. Measured: 4 to 6 ms, and 11 ms close to it with a third step between.

**Check.** Measure every pass before one is changed. The picture with the coarse shadow beside the one with the whole shadow: no difference seen at the edge of a shadow on the form.

**Limit.** Measured in a trial build of the viewer; its full suite of tests had not been seen to the end on that day.
