<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-tone-each-sample-before-coverage",
 "title": "Light hair against the light had a white staircase and dots in motion: tone each sample first, then lay it over the background",
 "stages": [
  "render"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "white hair before a dark background with a lamp behind it: at rest, moving, and moving with upscaling, the same crop enlarged"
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
# Light hair against the light had a white staircase and dots in motion: tone each sample first, then lay it over the background

**Symptom.** A white horse was fine in the still picture. While a clip played, the outline of its mane was a hard white staircase and the short hairs at chin and neck were bright dots; upscaling made them larger. Dark coats had hidden it.

**Cause.** The samples of a pixel were averaged as light and only the sum went through the film curve. A hair lit from behind is many times as bright as the film can show: where it covers a quarter of a pixel, the quarter is still white.
The antialiasing was there and had no effect. The hairs are also thinner than a pixel, so that four samples meet them here and there.

**Fix.**
- Divide by what is covered, put each sample through the film curve, average what is seen then, and lay it over the background in the share that it covers. For a picture gathered from many rounds the same with its sum.
- Only for models with hair and only at the outline, in motion: look through a wider window (a bell of .75 pixel over 5 x 5 pixels), the more of the background lies in it. What is inside stays sharp.

**Mind.** Look at a new light colour of hair in motion too, not only in a screenshot at rest: the two go through different code.
