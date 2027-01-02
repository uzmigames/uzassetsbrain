<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it",
 "title": "A long skirt is a simulated sheet with the seen mesh bound to it, not chains of bones",
 "stages": [
  "rig",
  "engine"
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
   "scope": "number of seen triangles of which only some corners are bound to the net: it has to be 0"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "walk, run, crouch, stop, turn, mounting and seat, the same frames old above new, from the side and from behind"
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
# A long skirt is a simulated sheet with the seen mesh bound to it, not chains of bones

**Symptom.** The split skirt of a coat, carried by chains of bones, stood out from the legs like boards, kept the folds of the sculpt in every frame and lay like a shelf over the thighs in the saddle.

**Cause.** A chain knows only its own line: there is no cloth between two chains, so nothing can fold, gather or hang over a knee, and the goal that holds a chain to the clip turns it with the thigh.

**Fix.**
1. A net of points about 2.3 cm apart for each panel, cut from the seen mesh without its small waves; the slits stay open, the waist is sewn on, nothing below it follows the clip by a spring. The seen mesh, lining included, is bound to three points of the net.
2. Small steps (300 a second) with one round each. The order inside a step matters: links, leash to the sewn point, layers, limbs, **a limit on the length of the links, and the limbs once more**. With the limit last the knee came through; without it the hem stretched to double.
3. One push out of a limb is limited (a few millimetres and the way of the limb); a point that starts deep inside is otherwise shot out of the other side.
4. **The binding grows over whole triangles.** The search for the nearest triangle left 240 of 39,000 seen vertices on their bones; each tore a shard up to 75 cm long out of the cloth, while every measure of the net was good.
5. The sewn row follows one bone or the same weights as the piece it is sewn to; with weights of the thigh in it the waist itself went through the hip.
6. Damping 2 a second. With 0.6 the hem still swung 15 mm four seconds after the stop, and the links were pulled 1.85 times as long in the run instead of 1.34.
7. **In the saddle the leash to the clip gets short** (a tenth of its length on foot, taken up within half a second). Left long, the skirt was turned inside out over the cantle while the rider swung the leg over.

**Check.** Depth against the real trousers and boots, not against the cones of the solver, which are thicker near the hip: 0.005 % of the cloth below the hip is more than 5 mm deep in the walk, 0.05 % in the run.

**Limit.** One coat with a red layer under it, 3,700 points, about 2 ms a picture on one core of a busy computer. Two layers pressed between thigh and calf in a deep crouch still cross by some millimetres; it is not seen.
