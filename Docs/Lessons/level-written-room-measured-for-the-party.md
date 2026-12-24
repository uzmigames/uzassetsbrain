<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "level-written-room-measured-for-the-party",
 "title": "A level is written by scripts, sized by the party and walked by a script before anyone plays it",
 "stages": [
  "geometry",
  "engine",
  "qa"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "grey preview of every room from the game camera"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a script that walks every line of the level: blocked points 0; every width under the standard is on purpose"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# A level is written by scripts, sized by the party and walked by a script before anyone plays it

**Symptom.** A first dungeon looked right in pictures. Walked, it was small and too narrow for a party of five.

**Cause.** Rooms were sized by eye. A picture from above does not show width; five bodies do.

**Fix.** Write the party's numbers first: doors of 7.2 m and 10.8 m, 3.7 m from the walk line to the nearest solid thing, 64 m for a boss room. Rooms are functions, the plan is a table, and the level is built from them, so a new width is one number and a rebuild. The plan is checked before Unreal: doors meet, rooms do not share ground, none is cut off, no door opens to nothing.

**Check.** A script walks every line in steps of 25 cm and lists the narrowest places: 2,149 points, 0 blocked, four places under 5 m, all on purpose.

**Limit.** The check knows boxes round the stones, not the engine's collision; a walk by a person stays the last test.
