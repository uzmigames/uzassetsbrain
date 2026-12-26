<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "effect-shown-on-another-stage-looks-worse",
 "title": "An effect shown by another program is drawn on the stage of the program that made it: same light, ground, camera and finish",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one frame of several effects at the same second, the maker's window beside the viewer, before the preview is called done"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the test that the frame drawn through the library is the frame of the maker's own window"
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
# An effect shown by another program is drawn on the stage of the program that made it: same light, ground, camera and finish

**Symptom.** The same effects, played live by the same library, looked poor in the model viewer and good in the program they were made in. The owner saw it at once; the makers had only checked that they moved.

**Cause.** The viewer drew the particles over its own studio: another background, ground, exposure, glow and first camera. An effect is mostly light, so its surroundings are half of the picture. "It plays" had been taken for "it looks as made".

**Fix.** The library of the effects gives out its whole stage and its first view, and the viewer uses them when an effect is shown alone. The viewer's own light stays for an effect that is worn by a model.

**Check.** Both windows beside each other, same effect, same second. A clock that loops is set to the first round before the comparison, or two different rounds are compared.
