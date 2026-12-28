<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-loose-cloth-needs-length-and-depth-together",
 "title": "Loose cloth is kept out of the legs by a solve that holds its lengths; the stretch of the edges is judged before the depth",
 "stages": [
  "rig"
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
   "scope": "worst edge stretch of every cloth piece over all clips, by name of the piece and beside the state before; first this, then the depth of the cloth in the body"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the hardest clips (jump, rearing, lowered head, fall) in strips beside the state before, seen before the solve of the whole set"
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
# Loose cloth is kept out of the legs by a solve that holds its lengths; the stretch of the edges is judged before the depth

**Symptom.** The long skirts of a horse were cut by the legs in more than half of all frames. A first repair pushed every place of the cloth out of the body, frame by frame. The depth became good (14 % of the frames in place of 55 %), the cloth became crumpled and ragged, and its sewn seam stretched to nineteen times its length.

**Cause.**
- Each place was carried out alone. The held places beside it stayed, so the way out was paid by the edges between them.
- Only the depth was measured. A torn cloth passes it, because its pieces lie outside of the body.
- The tool that measures stretch listed the stiff pieces when no piece was named, so nobody saw the seam in it.
- The older cloth solve had few colliders and none for the trunk. A longer leash to the skinned place (30 cm in place of 14) let the cloth fall into the trunk, 13 cm at the withers.

**Fix.** One solve in which both hold at the same time: a sheet of the cloth is simulated over the clip, and in every small step the links (stretch, shear and three widths of bending) and the push out of the real moving skin take turns, with a last pass that lets no link grow more than 8 %. Held borders and seams keep their skinned place. The solve goes from the rest pose into the first pose, so that a leg that stands out there has already taken the cloth along. A loop is run until it repeats, and its last turn is blended into the one before. Only then the result is fitted onto helper bones: bones spread along the hem first (8.5 cm apart) and wider inside (14 cm), four weights a place, and tassels that count in the fit as stiff riders on the hem, with their weights drawn to the nearest bone. Result: 4 % of the frames with a deep place, the seam as before the repair (220 %), the free cloth stretched about half as much as before.

**Check.** Length of every edge of every cloth piece against the rest over all clips, piece by piece and beside the state before; this gate comes first. Then the depth of the cloth in the body and the pixels of skin that show through. Then the eye: jump, rearing, grazing and fall in strips, before the whole set is solved.

**Limit.** Seen on one horse and one weight of cloth. The tracks are baked per clip; a body that is moved by physics in the engine has no track and needs a cloth or bone simulation there.
