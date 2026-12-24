<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-apose-from-metahuman-base-renders",
 "title": "MetaHuman-derived humanoids: generate the A-pose references over renders of the base and its skeleton",
 "stages": [
  "references",
  "generation",
  "fit"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "each A-pose view overlaid on its base render at one scale (sole and eye lines): arm axis, cuff at the base wrist, equal sides, palm direction, head and foot size, before run.py references"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "shoulder-to-cuff length and arm angle of each sleeve against the base arm, on the overlay or on the generated garment"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-27"
}
LESSON_JSON_END -->
# MetaHuman-derived humanoids: generate the A-pose references over renders of the base and its skeleton

**Symptom.** The A-pose picture of a clothed character had the arms well above the A-pose of its base body, palms down and fingers flat. Everything after it inherited that: generated hands came out small and odd; hands of the base had to be turned to reach the cuffs; at last a tool had to deform the garments onto the arms. The head was 12 % too large and the boots 31 % too long.

**Cause.** The pose was given as words ("45 degrees") and by a picture of another character, before the base body existed. The cuffs sat 0.389 m and 0.454 m from the shoulder joint against 0.504 m on the base, and the arms 11-12 degrees off. A rigid fit cannot reconcile a hand in the base pose with a sleeve on another arm.

**Fix.** Before the A-pose step, render the exact base body in its rest pose: front, back, true left, true right, front three-quarter, plus front and left with the skeleton drawn over the body. Send the matching render and overlay with every view as the authority for the pose; never an angle in words. Human hands are the hands of the base, placed by translation to the base wrist, never turned to follow a sleeve.

**Check.** Lay each view over its render before the package is registered. An arm, cuff, side, palm, head or foot visibly off is one limited correction of that view.

**Limit.** An image model may still drift from the render: the overlay proves the pose, not the brief. The house route for players has a body of its own as base (`Docs/Player-Character-Guide.md`); the rule is the same for it.
