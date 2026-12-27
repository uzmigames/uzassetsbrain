<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-in-a-renderer-without-hair-light-looks-wet",
 "title": "A dark coat looks wet in a scene: the data map of the hair was read as roughness and metal, and the short hair that broke the shine was left out",
 "stages": ["render", "engine"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "in the step that puts a coated animal into a scene: median roughness of the coat at least .66, of every part made of strands at least .8, reflection at the 99.5 percentile at most .05; the step stops otherwise"},
  {"check": "manual-measurement", "cost": "cheap", "scope": "in the rendered picture, on the croup against the sun: brightest hundredth divided by the median, both in linear light, for the dark coat beside photographs of a dark animal and beside a light coat in the same light"},
  {"check": "visual", "cost": "cheap", "scope": "the darkest coat against a low sun, whole, beside a photograph; the light coat never shows this fault first"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A dark coat looks wet in a scene: the data map of the hair was read as roughness and metal, and the short hair that broke the shine was left out

**Symptom.** The same animal is right in the model view and looks oiled, or cast in bronze, in a level: hard white strokes on croup and shoulder, mane and tail that flash in broad strips. The dark coats show
it, the white one hardly does, so it is taken for a matter of the exposure or of the paint. On the black coat in a low sun the brightest hundredth of the mane
stood at .38 to .76 of white against the sky, in flat strips.

**Cause.** Three things that add up, each read out of the files.
1. The third map of hair is not a surface map. Where a material has a hair light, its green and blue channels carry data of the strand (root to tip, a number for each hair), and the factors of the material
   switch them off as metal. A level with a plain renderer that takes the picture and drops the factors reads the same channels as roughness and metal: tips like a mirror, every second lock of metal.
2. A plain renderer throws back .04 of the light from everything that is not metal. Black hair has a colour of .004, so the reflection is ten times the coat: what is seen of a black animal is the reflection
   alone. Smooth, it is oiled; made only rougher, it is grey clay (seen: the first cure, roughness .76 and metal 0, turned the black coat olive grey, its croup rose from .05 to .12).
3. The short hair is left out of a level because it is millions of triangles. It was what broke the shine. The body map under it was painted for a skin that is covered (median roughness .46 black, .56 brown,
   .67 white) and stands bare.
A white coat hides all three: its own colour is as bright as the shine. On a black one the shine is all that is seen.

**Fix.** Not in the exposure, which darkens everything else too, and not in the accepted paint. The step that brings the animal into the scene makes its own copy of the map, with two levers.
1. Roughness: the coat moved to a middle of .72 with half of the painted differences kept, inside .64 to .86; mane and tail .9, long hair at the feet .92, hair of the face .85, as even values.
2. Reflection by the brightness of the hair itself: .04 from a brightness of .03 upward, falling to .015 at black. Where the renderer has a value for it, set that; where it only mixes `.04` and the colour
   by the metal, the metal that gives it is (.04 - goal) / (.04 - brightness): on black hair metal makes the shine dimmer, not stronger. Pale coats keep metal 0. Brown horses get it at legs, mane and tail.
What was painted wet stays wet: a mask from the places where the short hair grows, less everything painted smoother than about .25 (eyes, nostrils, mouth), and hooves and muzzle as they are. The factors of a
material are part of the material: multiply them in, or do not take the map. Save the copy without colour subsampling: with it, a neighbouring part bled .24 of metal over the border.

**Check.** Before a picture is taken, in the step itself: median roughness of every part, and what it throws back, with a stop. Then in the picture, a box on the croup without tack and without background, in
linear light: brightest hundredth divided by the median, and the median too. Photographs of black animals in sun gave 10 to 14 there, brown ones 4 to 10. The ratio alone does not tell oil from hair: the oiled
black coat gave 9 to 11 on mane and tail and the cured one 11 to 14, but its brightest hundredth fell from .38 and .28 to .33 and .18, and its median from .042 and .026 to .023 and .016. A median that rises is
clay. The box has to lie on the coat: a strap or a piece of sky in it spoils the number.

**Where it ends.** A renderer with a light for hair, fed with the map it was made for, needs none of this. For close pictures the bare body has no hair at the outline; there the thinned short hair is brought along.
