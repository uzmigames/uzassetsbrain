<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-swinging-pieces-print-no-shade",
 "title": "A smaller piece in place of a larger one uncovers the old one's printed shade; hanging pieces stay out of the occlusion bake",
 "stages": [
  "bake",
  "paint"
 ],
 "archetypes": [
  "leather-strap-belt",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "before a piece is swapped: the footprint of the old piece laid over the new one on the sheet of the piece below; every texel between the two with an occlusion under one half will show as a dark wedge"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "colour and occlusion sheet of the piece below: no outline of a flap, stirrup or strap that swings"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A smaller piece in place of a larger one uncovers the old one's printed shade; hanging pieces stay out of the occlusion bake

**Symptom.** A near black wedge with a hard edge on a saddle blanket, beside new, waved flaps. It looked like a cast shadow, but stayed in every light: colour 8 to 9 of 255, occlusion 0 to 4.

**Cause.** The whole tack was baked together, so the flaps, 1 cm above the blanket, took all its light. The paint reads the occlusion twice more, as hollows and as contact shade, and made black wool of it. A third of both flanks was painted so, unseen under the old flat flaps. The new ones are smaller. The same shade shows under any flap as soon as it swings out.

**Fix.** The occlusion of the piece below is made again with the still pieces alone (seat, pad, girth) and short rays, 5 cm. The masks that read it are drawn again and the cloth is painted again by the same layers, in a project of its own; only the texels whose occlusion changed go into the finished sheet. Lifting the dark paint by a factor does not work: at 8 of 255 the weave is gone.

**Check.** Before the swap, lay the footprint of the old piece over the new one on the sheet below. For a new set, leave flaps, stirrups, their leathers, fringes and bells out of the pieces that throw shade; the engine's own shadow does that work.

**Result.** Occlusion under .3: 33.7 % of the flanks before, 13.5 % after, all under the pad. New and old paint are equal beside the changed texels, and none outside the mask changed. Seen on both sides at rest, in the gallop, and with flaps and stirrups left out of the picture: that last one shows every printed shade at once.

**Limit.** Every piece under the hanging ones has it. The pad above the blanket was not in this order and still carries the shade, out of sight behind the upper flap.
