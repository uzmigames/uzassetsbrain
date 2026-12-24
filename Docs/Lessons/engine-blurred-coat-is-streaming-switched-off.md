<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-blurred-coat-is-streaming-switched-off",
 "title": "A blurred coat in an engine picture: r.TextureStreaming 0 keeps the texture at its 64 x 64 step",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "console command listtextures in the running session: for each map of the creature the size in memory against the allowed size"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-24"
}
LESSON_JSON_END -->
# A blurred coat in an engine picture: r.TextureStreaming 0 keeps the texture at its 64 x 64 step

**Symptom.** In the first pictures of three colour variants of an animal in Unreal, one had no detail in coat and eye while the other two were sharp. Taken again in a new session, from the assets on disk, all three were blurred.

**Cause.** The script switched streaming off (`r.TextureStreaming 0`) so that the picture would get the whole maps and not their small steps. It does the opposite for a map that is loaded after the switch: nothing streams it any more. `listtextures` after the pictures: allowed 2048 x 2048, in memory 64 x 64, streaming NO, for every map of the animal. The asset was right all the time (source 4096 x 4096).

**Fix.** Leave streaming on, wait until nothing is being loaded or compiled, call `set_force_mip_levels_to_be_resident(600.0)` on every map of the creature, wait three seconds, take the picture. `listtextures` after it: 2048 x 2048 in memory for every map.

**Check.** Before calling a texture bad or importing it again, run `listtextures` and compare the two sizes of its line. Without the running engine, the size of the `.uasset` and the line "Building texture ... 4096x4096" in the log tell what was imported.

**Limit.** Why one variant was blurred first is not proven: the other two had just been imported in the same session and were probably still whole in memory. So a sharp picture does not prove that the script is right.
