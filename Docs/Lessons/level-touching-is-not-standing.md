<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "level-touching-is-not-standing",
 "title": "A piece that touches a wall does not stand, and a door in a wall does not lead anywhere yet",
 "stages": [
  "geometry",
  "qa"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "on points sampled from the placed meshes: the foot of all that stands lies on a floor or on rock; every passage has its arch and a floor on both sides; every closed room has a wall all round"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one picture of every place from outside and one without its roof, before the owner is told"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A piece that touches a wall does not stand, and a door in a wall does not lead anywhere yet

**Symptom.** A castle of 4,800 placed pieces passed its check with no fault. The owner opened it and saw buttresses with their feet over the fall, a door that opened over the cliff, and blank wall where windows were missing.

**Cause.** The check joined pieces that touch each other into chains down to the ground. A buttress leans on its wall, so it was "held" with nothing under it. The plan only asked how far a passage lies from the box of a room; an eight-sided room has no wall in the corner of its box, so its door was moved along the wall and
met nothing. The pattern of a wall dropped a whole storey because the hole of a door was 20 cm higher than the storey below.

**Fix.** Ask three more questions of the placed meshes, not of the plan: is there something under the **foot**; has each passage of the map an **arch at its place and floor on both sides**; is each closed room **closed** all round. The first run found 41 feet in the air, three passages without an arch and four open rooms.
Doors are cut from the list of passages and never placed by hand a second time. Rock keeps a flat rim of 8 m round a building, and a pier goes on down into it.

**Check.** The three questions run with every build and take under a minute. Then one look at every place, from outside and without its roof.

**Limit.** Points about half a metre apart: a gap under one metre is not found.
