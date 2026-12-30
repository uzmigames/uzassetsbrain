<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-hair-scatter-set-on-black-turns-pale-hair-black",
 "title": "A pale mane is black in the engine: first the lamp that does not reach it, then the hair shading model",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every colour variant beside the viewer's picture of the same variant, same camera, same saddle: mean colour of the mane on both sides; the palest and the darkest variant first"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A pale mane is black in the engine: first the lamp that does not reach it, then the hair shading model

**Symptom.** An animal with four coats in Unreal, mane and tail as cards with the shading model Hair. The brown one matched the viewer. The white one had a black mane, forelock and tail where the viewer shows cream, the grey one a mane far too dark; dark specks stood on the white jaw.
A sheet of the engine's pictures alone was passed as good: a white animal with a black mane looks natural.

**Causes (each proven by switching one thing in one editor run).**
1. *The lamps did not reach the hair.* Each animal of the preview map had its own lighting channel. Setting a variable of a Blueprint builds its components again, and all but the body came back on channel 0: mane, saddle and short coat of two animals got no lamp at all. With the sky light off they were pure black. The unlit short coat over the lit skin was the specks.
2. *One scatter number for all colours.* In the shading model Hair the input Metallic is the scatter. At .03, set to keep black manes black, a grey mane that did get light stayed near black; at .40 it was grey.
3. *The model itself has no cream.* It gives back the square root of the colour, so a pale mane turns grey at every scatter (.63 and .90 tried), and the locks run together.

**Fix.**
- No lighting channels for a row of variants: set them so far apart that the reach of a lamp ends before the next one.
- Black and brown manes keep the shading model Hair with scatter .03, if the picture beside the viewer agrees. A red-brown mane came out nearly black in it on the next animal; the matt material of the pale manes, brightness 1.55 for mane and tail and 1 for belly and fetlocks, gave its brown back. Pale manes get a parent material with the default lit model, matt, masked, two-sided, the normal multiplied by the sign of the side so that the back of a card is lit like its front, and a brightness of their own (about 1.6).
- A number tried on a material instance in the editor stays for the next trial. Put it back first, or the winner is judged with a number that nobody wrote down.

**Check.** The palest and the darkest variant beside the viewer's picture, same camera, same saddle, mean colour of cheek, neck, mane and tail on both sides. Before any number of a material is touched: one picture with the sky light off. What is pure black there gets no lamp, and no material number cures it.
