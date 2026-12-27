<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-hits-foretold-on-the-processor",
 "title": "The hit fraction of a bake can be foretold in a minute on the processor; do it before the card is asked for",
 "stages": [
  "bake",
  "low_uv"
 ],
 "archetypes": [
  "quadruped",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before a bake with thin sheets: samples over the low weighed by their texels, a ray both ways within the span of the baker, the nearest crossing taken and counted as a miss when it shows its back; the fraction by part against the floor of the bake"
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
# The hit fraction of a bake can be foretold in a minute on the processor; do it before the card is asked for

**Symptom.** A set of horse cloths was baked for about 25 minutes, behind other work in the line of the graphics card, and then failed its hit check (0.9872 against a floor of 0.995). The low had to be made again and the whole bake with it.

**Cause.** The distance between low and high was the only thing measured before the bake, and it does not see the fault: a low of a thin sheet can lie 1.7 mm from the high and still find the underside first.

**Fix.** The rule of the baker is simple enough to repeat without it: random points on the low, as many by part as the part has texels, a ray along the normal both ways within the span of the bake, the nearest crossing; no crossing, or a crossing that shows its back, is a miss. On the cured low this foretold 0.9962, give or take 0.0005. The bake then measured 0.9966 and passed. The table by part named the same parts that the failed bake had named.

**Check.** Foretell the fraction before every bake of a set with cloth, ribbons or straps, and start the bake only when it stands over the floor by more than the error of the sample. The parts under the floor are cured first.

**Limit.** It says nothing about a wrong material, a wrong shading normal or a small relief that the texels cannot draw; those need the pictures of the bake. One set was foretold so far.
