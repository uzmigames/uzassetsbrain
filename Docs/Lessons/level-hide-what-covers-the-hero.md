<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "level-hide-what-covers-the-hero",
 "title": "A camera from above needs two ways of hiding: whole for what is built over a road, a hole for what stands in front",
 "stages": [
  "engine"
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
   "scope": "photos under a bridge, behind a wall, a pillar and a rock, from the game camera"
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
# A camera from above needs two ways of hiding: whole for what is built over a road, a hole for what stands in front

**Symptom.** On the low road of a dungeon the bridge above it filled the screen.

**Cause.** The level has roads over roads and the camera looks down.

**Fix.** An opacity mask in every material of the level, fed each frame with the feet of the hero and the camera. Blocks built over a road carry a flag and vanish whole when the hero is under them. Everything else opens only round the hero and only where it stands between the hero and the camera; far walls stay. Shadows and bounced light keep the whole building, so the light does not jump.

**Check.** Every new block over a walkable level gets the flag; look from below.
