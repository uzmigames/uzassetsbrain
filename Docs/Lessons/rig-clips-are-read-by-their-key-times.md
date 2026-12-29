<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-clips-are-read-by-their-key-times",
 "title": "Read a clip by the times of its keys, never by their number",
 "stages": [
  "rig",
  "engine",
  "tooling"
 ],
 "archetypes": [
  "quadruped",
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "last key time of every clip against its length as the reader has it, before the first picture; and the clips of an accepted model read by the old and the new reader: equal to the byte"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# Read a clip by the times of its keys, never by their number

**Symptom.** A tool that carries the clips of one model into another place works for the first model and would play the clips of the next one too fast or too slow, or stop because two tracks of one clip have different lengths.

**Cause.** The tool took the number of keys for the number of frames at 30 a second. That holds only for files whose writer lays one key on every frame. Another writer keys at 24 or 60, leaves keys out where nothing moves, or gives a still bone a single key. Nothing fails: the arrays are only shorter or longer.

**Fix.** The length of a clip is the last key time of all its tracks. Lay a row of frames over that length and read every track at these times: turns along the arc between two keys, places in a straight line, before the first and after the last key the value of that key.
Leave a track alone when its times are the frames already, so that a file that was read rightly before stays the same to the byte.

**Check.**
- Compare the last key time of each clip with the length that the reader gives it.
- Prove a change of the reader on an accepted model: all its clips equal to those before.

**Limit.** Tracks with their own curves between the keys (cubic) need those curves; read them with the straight rule only when the keys lie close.
