<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-wet-flesh-is-told-by-where-the-shine-lies",
 "title": "Wet, bloody flesh is told by where the dark and the shine lie, not by how much a sheet changes",
 "stages": [
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "Pipeline/creature/paint_bar.py FOLDER --wet",
   "cost": "cheap",
   "scope": "bare flesh that has to look wet: darkest tenth, lightest tenth, roughness against occlusion"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Wet, bloody flesh is told by where the dark and the shine lie, not by how much a sheet changes

**Symptom.** Two paints of a bare demon were refused as dry and even, without blood and without detail. The second one had passed the bar of flat paint in every band.

**Cause.** The bands count how much colour and roughness change, not where. Three things were wrong in both paints and right in every accepted one:
1. The shine was laid by occlusion, in the folds alone. No lamp reaches a fold, so nothing shone; the open forms, where the highlight falls, were matt.
2. The folds were a little darker than the skin in place of nearly black, so the whole body had one tone.
3. Blood, slime and char were tints spread over a region by a soft mask. Fluid without a source, a path and an end reads as a stain.

The inside of the mouth had the opposite fault: a throat mask made from low occlusion covered nine tenths of it with black, on top of the occlusion baked with the jaws closed and the shadow of the lamp.

**Fix.**
1. Dark first: folds near black red, light flesh only where the form comes forward, one bright thing on the whole creature (its eye).
2. Shine in islands with hard edges, also on the open forms: brow, cheek, lip, runs of blood, vesicles. Damp skin around them, dry crust beside them.
3. Every run of blood starts at a source (gum, wound, root of a horn), walks down by weight, gets thinner and ends in a bead with relief of its own. Old blood is a second material: brown black, matt, cracked.
4. In a mouth that opens in a clip the occlusion of the closed pose counts by half, and the dark of the throat comes from depth alone. It is looked at with the mouth open.
5. An eye is dull when its highlight is a point: a cornea a little flatter than a ball, with a faint ripple in the normal, gives a highlight that is seen at the distance of the game.

**Check.** `--wet` prints three numbers. Accepted flesh: darkest tenth 4 to 11 L, lightest tenth 38 to 45 L, roughness against occlusion -.41 to .04. The two refused paints: 14 and 12, 42 and 44, .33 and .15.

**Limit.** Seven accepted demons and one refused twice. Hair and dry hide are not held to it. The third paint, with a dry charred back over much of the sheet, reads dark and wet beside the accepted ones and still misses two of the three (lightest tenth 31, roughness .08): the char is counted with the flesh. The numbers find a dry paint, the picture beside the accepted ones decides.
