<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-coat-counted-from-landmarks",
 "title": "The coat of a smooth animal is one colour field counted in space from landmarks of the body, and its long hair is dyed against that coat",
 "stages": [
  "painting"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the whole animal in two lights beside the coat that was accepted: thin skin at eye, nostril, groin, knee and hock; mane, tail and feet as part of the same animal"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "mean base colour of the hair against that of the coat in linear light, for every coat, before it is shown"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# The coat of a smooth animal is one colour field counted in space from landmarks of the body, and its long hair is dyed against that coat

**What worked.** A white horse on the same mesh, UV, relief and laid hairs as an earlier brown one was accepted at first sight and became the bar for the brown one. Only the colour had been made in another way.

**What made the difference.**
1. The whole colour of the coat is one field, computed for every texel from its distance in space to named landmarks (eye, nostril, elbow, groin, knee, hock, fetlock). No layer ends at a border, and no seam shows.
2. A pale coat is pale hair over dark skin: where the hair is thin or the skin folds, the skin comes through. Lightness is mixed as a share of cover, so the transition stays clean and does not turn into grey paint.
3. Variation in three sizes: wide clouds, patches of a hand's width, single hairs. Every border is broken at the hair, not drawn as a line.
4. Few marks, each at the place where the living animal has them, looked at on photographs first.

**What failed beside it.** The long hair was dyed by itself and never compared with the coat. On the white horse the mane came out about 1.6 times and the hair of the feet about 1.4 times as bright as the coat in linear light, and looked like a wig in cinematic light. On the black one it was the other way round: a warm, lighter body under a cool, darker mane, which read as dark leather and not as a black horse.

**Fix of the hair, seen to work.** The dye gives hue and contrast only; how light the hair is as a whole is counted from the painted coat (mane, forelock and tail about 1.1 times the coat in linear light on the white horse, the feet as light as the cannon above them), the roots take the colour of the skin below, and hue stays within 1 to 2 Lab b of the coat: 5 to 6 looked like straw beside a neutral white. (Corrected later for the white horse: at 1.1 times the mane still read as a bright wig; it now stands below the coat and warmer, measured from photographs, see [hair-white-on-a-white-coat-stands-below-the-coat](hair-white-on-a-white-coat-stands-below-the-coat.md). The feet keep the value and hue of the leg.) The tail has a stain of its own toward the ends. The coloured shine of the strands was lowered as well, because it comes on top. Photographs of the coat may ask for another range (a pale mane on a golden horse); the wanted range stands beside the colours of the coat.

**Check.** The script that dyes the hair prints, for each region, how many times as light and how much yellower than the coat it is, and refuses to build or list a coat outside its range. Count the coat as the laid hairs show it (their dark roots included), not as the painted map: the map alone is about a fifth lighter. Then look at both lights.

**A layer that stops at a material border draws the border.** On the black horse the muzzle read as a cap put on, although colour and roughness ran through without a jump. The cause was a haze layer (some metal, which takes the grey veil off a matt black) that covered the coat and not the bare skin, a relief that changed from hair to creases on the same line, and laid hairs that went from 17 mm to 3 mm within a centimetre. Cure: the shine layer runs over the border, the hair relief fades out over the skin, and downy hairs with length and number falling over about ten centimetres are laid across it. Check: medians of every channel (colour, roughness, metal, height, length and number of hairs) by distance to the border, and the head from the side, close up, in the darkest light, on the first sheet.

**A repaint does not start from the hues of the piece that was refused.** Two trials of a brown coat were anchored to the old colours for safety and kept their fault. Real animals were measured instead (Lab hue, chroma and chroma to lightness at named places on several photographs), and the rendered picture, not the map, was compared with them: the light takes about a third of the chroma away.
