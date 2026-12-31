<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-clip-off-the-thirtieth-stops-the-editor",
 "title": "A clip whose length is no multiple of 1/30 s stops the editor, and again at every start while the file lies there",
 "stages": [
  "engine"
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
   "scope": "before the import: keys at 60 per second are odd in number (an even number of intervals) in every clip"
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
# A clip whose length is no multiple of 1/30 s stops the editor, and again at every start while the file lies there

**Symptom.** Clips written by script at 60 keys a second: the editor ends with an assertion in the animation compression (`AnimCompressionTypes.cpp`). After the script is corrected it ends in the same place.

**Cause.** The compression works at 30 frames a second; an odd number of intervals at 60 leaves half a frame. The bad clips were already saved: at the next start they are loaded and compressed before the script replaces them.

**Fix.** Repeat the last key where the number of intervals is odd and play the clip by its true length in seconds, which stands in the data beside it. Take your own bad files off the disk before the next run.

**Check.** 24 clips made, no failure, no track refused; the count of keys is looked at before the import.
