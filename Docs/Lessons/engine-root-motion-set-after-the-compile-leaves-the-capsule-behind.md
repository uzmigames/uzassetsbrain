<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-root-motion-set-after-the-compile-leaves-the-capsule-behind",
 "title": "Root motion set after the compile leaves the capsule behind",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "serpent"
 ],
 "cause": "probable",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "way of the capsule in cm against the way of the root in the source clip, for every clip that carries one; over 20 % off fails"
  }
 ],
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# Root motion set after the compile leaves the capsule behind

**Symptom.** In the session that built the Animation Blueprint the leap and the rise played with the capsule standing still: the mesh travelled away and came back at the end of the clip.

**Cause, probable.** The root motion mode of the blueprint was set by script after its last compile. The running class kept the old mode.

**Fix.** Compile once more after the mode is set. The capsule then went 405 of 401 cm in the dive and 885 of 876 in the leap.

**Check.** Measure the way of the capsule, not the pose: a still of the mesh looks right in both cases.

**With it.** Texture streaming does not count capture cameras, so a body can come out blurred in one run of three; switch it off for the session that takes the pictures (`r.TextureStreaming 0`).

See also [engine-a-figure-is-judged-by-playing-it](engine-a-figure-is-judged-by-playing-it.md).
