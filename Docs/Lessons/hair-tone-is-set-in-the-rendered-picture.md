<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-tone-is-set-in-the-rendered-picture",
 "title": "Hair dyed to the number of the limb stood lighter than it: the tone of cards is set in the rendered picture, light by light",
 "stages": [
  "painting",
  "render"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "median brightness of the hair and of the skin beside it, in the rendered picture, in every light the piece is shown in"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "hair and limb side by side from behind and close, in the light with a key lamp and in the even light"
  },
  {
   "check": "automated-test",
   "cost": "cheap",
   "scope": "the lit picture from three sides: hair at most 9 L* lighter than the skin at their common edge, contrast between locks at least .19 of their lightness, at most 6 % white; the viewer marks the piece as failed"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 4,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Hair dyed to the number of the limb stood lighter than it: the tone of cards is set in the rendered picture, light by light

**Symptom.** Long hair on a limb was dyed from the paint under its roots, and the two colour maps agreed to the number. In the picture the hair stood about a third lighter than the limb under a key lamp, and
more beside the shaded side of the limb; a pale coat showed it as a white tuft on a cream leg. In the even light of the same viewer the same hair stood darker than the limb.

**Cause.** The two surfaces are not lit by the same rule. The skin is a closed surface: it takes the lamp by its angle and turns dark where it faces away. A hair card takes the lamp wrapped round the strand,
lets part of it through, and adds its own shines, so it stays light on the side where the limb is already in shadow. The light round about reaches the cards only through their counted depth and the shadow
baked in the sheet, so there the same cards are darker than the skin. Measured on one pale coat, in linear light: with one colour factor f the hair stood at 1.3 to 1.75 times f times the limb under the key
lamp, and at .7 to .8 times f times the limb in the even light. Equal numbers in the maps therefore say nothing about the picture, and no single factor makes both lights equal.

**Fix.** The factor between hair and skin is a number per coat, set from the picture and not from the map: render the limb with its hair in the light the piece is judged in, measure both in the same
picture, move the factor until they meet (the picture follows the factor about in proportion), and write the measure of the other light beside it. A check that accepts a coat by the ratio of its maps gets
its range moved together with the factor. The coloured shine of the strand lifts both lights alike and is no second knob; the mirrored light round about changed nothing that could be measured.

**Check.** Two boxes in the rendered picture, one on the hair and one on the skin beside it, median brightness of each, from behind and close, in every light; a coat passes when they agree in the light it is
judged in and the other light is named with its number.

**Where it ends.** For hair that is the coat grown long the factor was not the cure: set for one light it was wrong in the other on the next coat too. Such hair takes the light of the coat itself ([hair-grown-from-a-coat-is-lit-as-the-coat](hair-grown-from-a-coat-is-lit-as-the-coat.md)); the factor from the picture stays the way for hair that keeps the hair light.

**Third time, on a coat of two tones (2026-12-29).** On another creature the cards stood in one pale tone everywhere, far lighter than the painted body, although the approved picture shows pale hair only as the smaller share.
Measured on that picture, the share of hair more than twice as light as the paint beside it ran from a twentieth (the ends of the tail) to four fifths (the crown of the mane), and the mane on the neck stood at three quarters
of the paint. The cause was not the factor: the sheet had no dark tone of the paint's family at all, and nearly every outer lock lay on a pale cell. One factor over the sheet cannot cure that. The sheet gets a dark base
tone, a darker one for the depth and pale cells with a dark root, and every lock is dealt its tone by region, layer and the bone under its root, with the share of pale locks of each place taken from the picture, not by feel.
Whether a place has arrived is said by the check in the rendered picture, never by the dye.

**The check is a tool now:** `Pipeline/hair/tone_check.py`, the places and ranges of a creature in `Pipeline/hair/tones/`. What its first version taught:
- **A box fixed in the picture measured the empty background** on several places and called it good. A place is named by the bones its hair rides and found in a flat render of the same camera (the body one colour, that hair
  another); too little hair or paint there is a refusal, not a pass.
- **Ranges set by feel** (.2 to 3) let a pale hair through and failed an accepted black mane. Ranges are taken from the accepted piece's own picture, or from the ratios of the approved concept, with a band round them.
- **The median does not see streaks:** the share of hair pixels more than twice as light as the paint is a second number for each place.
- **A body without its paint is refused:** a tone judged on a grey body says nothing about the painted one.

**Third time.** Wool on a tan body came out as one cream, 32 L* lighter than the coat at the rump, 11 % of it white, and its locks differed half as much as on two approved mounts. The rule and this lesson existed; nothing measured it, and each worker judged the hair beside its own strands and not beside the body.
Two things changed: the root takes the colour of the painted skin under it, and only then come dark depth and light tips; and a check that draws the model once lit and once with hair and skin in signal colours marks it as failed in the viewer, so that nobody hands it over as good. Contrast is measured between neighbouring locks in the lit part: light and shadow of the whole body gave a high number for a flat fleece.
