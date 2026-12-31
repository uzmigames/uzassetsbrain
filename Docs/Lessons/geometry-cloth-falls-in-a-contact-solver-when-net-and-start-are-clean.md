<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "geometry-cloth-falls-in-a-contact-solver-when-net-and-start-are-clean",
 "title": "Cloth laid by a script was stretched up to 43 percent; a contact solver on the card gave real folds in half a minute, once net and start were clean",
 "stages": [
  "high"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "in-validation",
 "checks": [
  {
   "check": "measurement",
   "cost": "cheap",
   "scope": "after the fall: no point in the skin, no crossing of layer and layer, stretch of the edges at the 99th percentile under 2 percent, speed at the end under 10 mm a second"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Cloth laid by a script was stretched up to 43 percent; a contact solver on the card gave real folds in half a minute, once net and start were clean

**Symptom.** Blankets laid over an animal by rules hung like boards, and their weave was stretched with them (23 to 43 % at the 99th percentile). A first garment in a solver did not start three times.

**Cause.** A rule that lays points on a surface does not know the length of the cloth. The solver did not fail by itself: thin triangles, a contact distance larger than half the smallest height of a triangle, and a start that already touched the body or itself stopped it.

**Fix.** Flat outline with real measures; an even net with edges of 10 to 14 mm; contact distance under half the smallest height; a start free of body and of itself; four values of the cloth (weight, stiffness, bending, friction); 1 to 2 s of standing still at the end. A check on the processor finds a bad net or start in seconds, before the turn on the card. Thickness, border and weave come after the fall.

**Check.** Two blankets on an animal: 49 s, stretch 0.6 %. Skirt of a coat over trousers on a body that makes one stride: 33 s, stretch 1.2 %, no crossing before or after.

**Second set, trousers, skirt and shoulder mantle over a clothed figure.** Two more causes of a solver that stands still in one frame for minutes and gives no error. (a) The body it falls on was the mesh of a mould, with sliver triangles: an even net laid 2 mm off the skin took its place. (b) A held ring (the hem inside the boot) was off the skin where it started, but not where it was raised to, because the calf widens there: every goal of a held point is measured against the body at the height of its END. Look at the milliseconds of each frame: a frame ten times slower than its neighbours is a goal inside the body, not a slow computer. And the file of the layer below is deleted before its new run, or the layer above starts on the old one.

**State.** Trial, seen as flat sheets. Not yet used on a finished piece. Sleeves, collars and belts over cloth were not tried. It gives the shape at rest, not the movement in the game.
