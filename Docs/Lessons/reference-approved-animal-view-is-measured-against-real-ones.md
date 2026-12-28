<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-approved-animal-view-is-measured-against-real-ones",
 "title": "The straight hind leg was in the approved picture: measure an animal view against photographs before it goes to the generator",
 "stages": [
  "references",
  "generation"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "angle at the hock, dip of the back under the line from withers to croup, stifle to hock, and the place of the hock against the buttock, in the side view, beside at least four photographs of the same type of animal"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the prompts of concept, rest view and clay read together: no word that asks for calm or smooth in more than one of them"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# The straight hind leg was in the approved picture: measure an animal view against photographs before it goes to the generator

**Symptom.** The body of a horse was plain, its back dipped and its hind leg was straight like a post. The rig complained of the leg, and the paint was asked for the missing form. The mesh matched the approved picture (3.1 % of outline from the side), so every check passed.

**Cause.** The faults were in the picture. Measured beside photographs of heavy horses, in heights at the withers:

| What | Approved view | Real animals |
|---|---|---|
| bend at the hock | 18 degrees | 23 to 33 (5 photographs) |
| back under the line from withers to croup | .070 | .031 to .044 (4) |
| hock in front of the point of the buttock | .058 | .00 to -.02 (2) |

Three prompts in a row (concept, rest view, clay) had asked for "calm, nothing deepened, when in doubt smoother". Each took form away.

**What did not help.** The front of the body was generated alone, at the same size. It gained only 1.19 times the pixels, because the front with its legs is nearly as tall as the whole animal, and the same soft picture gave the same soft form. More detail does not come from cutting the same view into regions.

**Fix, proposed.** Correct the side view first: an outline drawn from the measured ranges as a guide, then a new picture from it, then one generation of the whole body with a head of its own. The guide and the prompts were made; no body has been made from them.

**Check.** The four measures take minutes on a picture and cost a high, a low and a rig afterwards.

**Limit.** Marks by eye are good to some 3 degrees. The hip joint cannot be seen on a photograph, so no angle of the stifle is given.
