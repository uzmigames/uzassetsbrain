<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-click-test-uses-mouse-time-and-saving",
 "title": "A test of something to click presses the mouse on the real place, lets time run and keeps the saving on, or it tests nothing",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "each new control of the window, on every graphics backend"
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
# A test of something to click presses the mouse on the real place, lets time run and keeps the saving on, or it tests nothing

**Symptom.** A new row of tiles worked in the window and failed in its test, on every graphics backend; the first thought was to repair the program.

**Cause.** The test was wrong four times over: it drew frames of zero seconds and asked for a clip that had advanced; it looked for the chosen piece outside the picture, because the camera rightly
stays where it was; it set a window size that each frame overwrites; and it asked for the choice after a restart with the saving switched off.

**Fix.** Press the mouse at the place the program itself reports for the tile, draw frames that last, compare model and camera before and after, and start a second time with the saving on.

**Check.** Run the test once against the program without the new control: it must fail there. Before a red test is made green, say in one line whether the program or the test was wrong, and why.
