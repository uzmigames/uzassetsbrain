<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "reference-hands-seen-from-the-edge",
 "title": "The A-pose is the rest pose of the engine's own mannequin, traced from a render: straight arms and turned hands cannot be rigged",
 "stages": [
  "references",
  "generation"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before any picture is sent: a script reads the text; it refuses a front, back or side view without the block of the engine's rest pose, or one that asks for finger tips apart, gaps or a fan"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "every view laid over the pose render at one scale: arms, hands, each finger, legs; the skeleton measured against the one of the engine, 3 degrees at most"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# The A-pose is the rest pose of the engine's own mannequin, traced from a render: straight arms and turned hands cannot be rigged

**Symptom.** Three times the hands of the references came out wrong: opened like a fan, then narrow and seen from the edge with the fingers hidden. The last time the arms hung straight beside the body as well, and the front view alone did not show it.

**Cause.** The pose was described from memory, and the description was itself wrong ("the palm faces the thigh, front shows the thumb edge"). It was written down as a rule, a program then enforced it, and nobody had read the pose from the engine. A render of a body in the right pose lay in the project the whole time; only its hands were cut out and set on wrong arms.

**The pose, read from the mesh of the engine's mannequin.** Arms 36 degrees out in the front view; elbows bent 39; forearms 40 degrees forward; palms inward and 49 degrees down; fingers 6 to 8 degrees apart and bent 15 to 21; the thumb 26 degrees from the index finger; thighs 3 degrees out; feet turned out 6.

**Fix.** The render of a real body in that pose is the first input of every view and the authority of the pose; the second picture gives the look only, and the text says that its pose is wrong. The block of the view ([Concept-Prompt-Base](../Concept-Prompt-Base.md), section 6) goes into the text whole. The first picture made this way had arms, thumbs and all fingers on the render; the legs still followed the second picture. What ended it: the guide got the BUILD of the figure too (the body made thinner per bone, no angle touched), so that the picture is traced and not adapted, and the wrongly posed hands were painted out of the second picture. A wrong pose in any input picture comes back in the result.

**Check.** Lay every view over the pose render at one scale. Always make the side view: only it shows that the forearm comes forward. A standard of a tool is read from the tool, with numbers, before a rule about it is written.

**If a high was already made with turned hands.** Cut both hands under a wrap or cuff and turn them as rigid pieces; the cuff hides the cut. Straight forearms are not cured that way: go back to the views.
