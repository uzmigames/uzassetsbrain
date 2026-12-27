<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-frozen-mesh-keeps-its-own-bind-pose",
 "title": "Bones were turned to a standard after the mesh was frozen: bind the skin to the pose the mesh lies in",
 "stages": [
  "rig"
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
   "scope": "points of the skinned file in its bind pose against the frozen mesh: no point may move"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the frozen mesh over the skinned file, same camera"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Bones were turned to a standard after the mesh was frozen: bind the skin to the pose the mesh lies in

**Symptom.** The mesh, its UV and its normal map were finished, and then the arms of the skeleton were turned by some degrees to the rest pose of the engine. Bound to the new rest pose, the skin is wrong by just that turn.

**Cause.** One pose was asked to be two things: where the points lie, and where the skeleton rests.

**Fix.** The rig file holds both: place and turn of every bone in the pose of the frozen mesh (the inverse of these is the bind matrix) and the rest pose of the skeleton. The points are left as they were frozen, so UV and bake stay valid. The standard pose comes out through the skinning.

**Check.** Put every bone in its bind pose: the skinned points are the frozen ones.
