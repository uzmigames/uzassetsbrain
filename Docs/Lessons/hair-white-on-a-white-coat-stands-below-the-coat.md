<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-white-on-a-white-coat-stands-below-the-coat",
 "title": "A white mane set a tenth lighter than its white coat read as a wig: pale long hair stands below a pale coat, warmer, with dark between the locks",
 "stages": ["painting", "render"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "median of a box on the long hair against a box on the coat beside it, in the rendered picture under a key lamp, from the side: 0.85 to 0.97 times the coat in linear light, Lab b 3 to 6 over the coat, beside photographs measured the same way"},
  {"check": "visual", "cost": "cheap", "scope": "side, crest and one frame of the fastest gait beside the tone before, same camera and light; then the same coat under every piece that takes the place of the loose hair"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A white mane set a tenth lighter than its white coat read as a wig: pale long hair stands below a pale coat, warmer, with dark between the locks

**Symptom.** On a white horse the long hair had been counted from the painted coat: mane, forelock and tail 1.11 times as light as the coat in the colour maps, the hue within 1 to 2 Lab b of it. Under a key
lamp the mane then stood 1.20 to 1.28 times as light as the coat from the side (lit strands L 86 on a coat of L 77), as light as the coat at the crest, and nearly as neutral (b 2.3 to 2.9 over it). White lay
on white without a line between them, and the lighter of the two was the hair: it read as a bright wig and the animal as one flat white surface.

**Cause.** Three things, each measured.
1. *The goal was wrong.* "Hair and coat of one animal" had been taken as "the same value, a little above". Photographs of white horses of two breeds, measured the same way (a box on the mane, a box on the coat
   beside it, median in linear light), have the mane at 0.82 to 0.86 times the coat and 4 to 7 Lab b warmer, the tail at 0.23 to 0.66 times. The short coat is a closed sheet that returns the light whole; long
   white hair is stained, lies in locks and is looked into, so it is the darker and the warmer of the two.
2. *The hair light adds to the map.* Cards take the lamp wrapped round the strand and add their shines, so 1.11 in the maps became 1.2 to 1.28 in the picture
   ([hair-tone-is-set-in-the-rendered-picture](hair-tone-is-set-in-the-rendered-picture.md)).
3. *A pale coat gives the dye no dark.* The root is mixed with the coat it grows from, which here is as light as the hair (root L 69, middle 69, end 71), and from hair to hair there were only 14 L. Nothing
   parted the locks, so the mass read as one sheet.

**Fix.** The goal is taken from the photographs and set in the rendered picture, not in the maps.
- The factor of the hair against the coat in the maps went from 1.11 to 0.78. In the lit picture the mane went from 1.20 to 0.93 times the coat seen from the side and from 0.99 to 0.76 at the crest, where the light grazes it; from 2.9 to 5.8 and from 2.3 to 4.8 Lab b warmer than the coat. The tail went from 0.50 to 0.27 times. The hair of the feet stayed at 0.93 times and 1.2 b, with the leg.
- The three tones of the hairs were lowered at the dark end and kept at the light end (sRGB dark 152 to 128, middle 181 to 170, light 203 to 203): the lit strands stay white, and the difference from hair to
  hair grows. A trial that lowered all three alike (factor 0.70, nearly neutral) read as the silver-grey mane of a grey horse.
- Hue toward ivory: the yellow share grows from light to dark and toward the ends, the tail more than the mane.
- Between the locks darker and warmer (the factor of the depth, per channel, from .78 .72 .65 to .70 .64 .56).
- The shine of the strand and the wrap of the hair light were left as they were: with the wrap nearly three times as high the same colours moved the ratio by a few hundredths only. The tone is in the colours.
- The range that the dye script accepts for this coat moved with the factor (0.7 to 0.9 in the maps), or the script refuses the new tone.
- Hair that is the coat grown long (the fringe of the feet, the hairs of the face) was not touched: it keeps the hue and the value of the coat it grows from
  ([hair-grown-from-a-coat-is-lit-as-the-coat](hair-grown-from-a-coat-is-lit-as-the-coat.md)). Ivory there had read as yellow feet on a white leg.

**Check.** Two boxes in the rendered picture under the key lamp, side view: the mane 0.85 to 0.97 times the coat and 3 to 6 Lab b warmer. Over 1.0 it is a wig. Under about 0.8 with less than 3 b it is the
mane of a grey horse. Lay the picture beside the measured photographs and beside the tone before, from the side, at the crest and in one frame of the fastest gait. Then put on every piece that takes the place
of the loose mane (plaits, a cut mane) and look again: they share the dyed sheet, but a narrow plait shows more of its lit side.

**Limit.** The numbers belong to this coat under this key lamp. "Below the coat" is no rule for every pale mane: a golden horse keeps a mane two to three times as light as its coat, and it is right. The rule
is to measure photographs of that colour of animal first and to set the pair in the picture.
The earlier range for this coat in
[painting-coat-counted-from-landmarks](painting-coat-counted-from-landmarks.md) (1.1 times, 1 to 2 b) is replaced by this card.

**The same hair dark in one view only.** In the even daylight of the same viewer this mane stood at 0.1 to 0.2 times the coat, against 0.8 to 1.0 under the lamp. The colour was right and the light path was not.
Cards carry the normal of the lock on both faces; the daylight shader turned that normal round on the back face, as is right for a leaf, so half of the cards looked for their sky inside the neck and found it
shut. With the normal left as it is on hair the shade gave 0.84 to 1.08 times. So: when hair and coat part in one view only, leave the maps alone and render one card from the front and with its winding
reversed; the two have to be equally light, in shade and in sun. Moving the look-out point of the ray away from the card did not help (3 and 8 cm made it darker).
