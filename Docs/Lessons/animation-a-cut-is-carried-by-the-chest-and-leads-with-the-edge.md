<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-a-cut-is-carried-by-the-chest-and-leads-with-the-edge",
 "title": "A cut whose numbers pass can still look like a blow with the pommel",
 "stages": [
  "rig"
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
   "scope": "share of the way with the pommel ahead, frames that carry the turn of the blade, way of the tip against the way of the hand, beside the same numbers of a reference cut"
  },
  {
   "check": "manual-review",
   "cost": "cheap",
   "scope": "silhouettes of wind-up, contact and run-out beside the reference from the camera of the game, then the clip at full speed by somebody who did not make it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A cut whose numbers pass can still look like a blow with the pommel

**Symptom.** The first sword cut of a fighter passed speed of the tip and direction of the edge. The owner of the project saw a blow with the pommel, not a cut.

**Cause.** The numbers were taken at the contact only. Before it the hand pushed forward with the pommel ahead for 0.88 m, and the blade was turned in three frames at the end. The arm did the work and the chest stood still.

**Fix, accepted by the owner of the project.**
1. The wind-up is set as it looks from the chest: elbow out, hand beside the head, blade down the back, shield low in front of the body.
2. The chest turns first and carries arm and blade. The blade turns from the moment the hand moves.
3. The tip runs a long arc over several frames and runs out on the other side; there the camera of the game sees the flat of the blade, not its thin edge.
4. The clip starts and ends on the exact base pose of the weapon, and hands and shield leave and reach it evenly ([animation-guard-blend-over-moving-keys-is-a-jump](animation-guard-blend-over-moving-keys-is-a-jump.md)).

**What else the picture of a good cut needs.** The same clip was first shown on a figure whose upper arms had no bones for their roll, and on a shoulder cloth that buzzed. The arm looked broken although the clip was right. Clip, weights and cloth are accepted together, on the dressed figure.

**Check.** Measure the whole way, from the first move of the hand to the run-out, beside a reference cut. Lay the silhouettes of wind-up, contact and run-out beside the reference. Then a second person sees it at full speed from the camera of the game before the owner does. A measuring tool prints the number of frames it read: it has to be that of the candidate, not of the clip already in the game.

**For the next blows.** One accepted cut is the start of the others: same base pose, same way in and out, same checks. Second and third cuts that stopped short in the run-out failed by the same cause.

See also [animation-strike-goes-where-the-clip-looks](animation-strike-goes-where-the-clip-looks.md).
