<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-time-of-a-frame-before-a-release",
 "title": "Measure the time of a frame in the real window, with a clip playing, before a viewer or a light is released",
 "stages": [
  "render",
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "milliseconds of a frame in the real window with a clip playing, whole figure and close"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "other models drawn by the old and the new program, compared pixel by pixel"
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
# Measure the time of a frame in the real window, with a clip playing, before a viewer or a light is released

**Symptom.** A new light was tested, released and praised. Minutes later the viewer ran at 15 frames a second: about 29 ms on the card, the old light took 4.

**Cause.** All tests drew still pictures. The time of a frame was no condition of the release.

**Fix, being tried.** A quick version for motion, and the full one that comes in over it when the picture is at rest.

**Beside it.** 8.5 ms were written down for the interface and were the cloth, counted in the wrong place. A measure needs a name for every part before it accuses one.
