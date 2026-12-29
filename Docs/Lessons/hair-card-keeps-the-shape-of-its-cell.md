<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-card-keeps-the-shape-of-its-cell",
 "title": "A hair card keeps the shape of its strand cell: a cell drawn 1 to 8 on a card of 1 to 26 is a closed ribbon",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "width over length of the cards by kind against width over height of their cell in the strand sheet; cards in a big lock; beside the same numbers of an accepted hair of the same kind"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the bend between two pieces of every line and of every card: middle value, 95th of a hundred and worst, after every step that smooths or moves the lines"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one group of about thirty lines beside a crop of the picture and a crop of the accepted hair at the same camera and distance, before the whole is built"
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
# A hair card keeps the shape of its strand cell: a cell drawn 1 to 8 on a card of 1 to 26 is a closed ribbon

**Symptom.** Close up a big mane read as flat straw and folded ribbon: closed strips with blunt ends, although the strand sheet showed single hairs with gaps and fine points. More cards, more hairs in a cell and other tones had not changed it over several rounds.

**Cause.** A cell of the sheet is drawn about 1 to 6.4 up to 1 to 8. The card was 1.7 cm wide and 45 cm long, 1 to 26. Across the card the picture is pressed together about fourfold: the gaps between the hairs close and what is left is a strip with a hard edge. Measured beside it, the accepted mane of the same kind: 662 cards of 11.6 cm (middle value), about one and a half cards a big lock. The failing one: 7,031 cards of 1.74 cm, 35 cards a big lock.

**Fix.** Widen the card towards the shape of its cell and lay fewer of them, by kind of line and kind of card in the recipe, so that other hair is not changed. Twice the width (3.1 cm in the middle) and 4,285 cards in place of 7,031 kept the triangles. Narrow the end to .2 to .4 of the width so that a lock ends in a point, and lay thin single cards over the mass.

Seen: the strands inside a card open, the locks end in points, no closed strips. Not reached: the group is still thinner and straighter than the picture and than the accepted mane, which carries a whole wavy lock in one wide card; 35 cards a big lock against one and a half says the same.

**Check.** One group before the whole, with a table by kind of card: width, width at the end, length, rows, length of a piece, bend between two pieces, cards in a big lock. A card whose width over length is under half of that of its cell is a ribbon.

**Mind.**
- A wide card that begins at full width at the root lies there as a plank beside its neighbours. Let it begin narrow (.4 of the width).
- A wide card shows every fold of its line that a narrow one hides: the lines must be calm first (next part).
- A lock that reaches its layer of the mass within a few pieces draws a tight arch of flat faces at the root. Let it climb over a fifth to a third of its length.

**Second round of the fix.** A strand sheet of the creature's own with one whole wavy lock in a cell (30 cells in two rows), on cards of 8.5 cm, 9 cards a big lock in place of 14 at the same triangles, took the flat bands away: the locks read thick, with a ragged outline and points that thin out. Not reached: the wave drawn in the cell (about 19 cm long) on top of the wave of the mesh (34 cm) reads as crimped steps with hard kinks; dark holes stay between wide cards where no closed layer lies under them; a second tone still shows as whole strips. Which of the two waves makes the steps was not separated. Put the wave in one place first, cell or mesh, and look at one group in grey before colour. A new option of a sheet tool is proved harmless by baking the default sheet with the version before and with the new one and comparing the files byte for byte.

## Smoothing a line and marching it again point by point folds it back
- **Symptom:** bends of up to 180 degrees between two pieces, the 95th of a hundred at 85 to 168 degrees in the outer layers; seen as hooks and zigzag.
- **Cause:** after the smoothing each point was set one step from the new point before it, towards the old place of the next one. Where a point had passed the next one, that direction pointed back.
- **Fix:** take the directions of the smoothed line first (the differences, made unit), then add them up from the root with the old lengths of the pieces.
- **Check:** the bend between two pieces of every line: after the fix 9 to 11 degrees at the 95th. Single worst values of 50 to 150 degrees stayed and are not explained.

## A dye that turns along each hair puts a band across a tail
- **Symptom:** a tail that should run from pale on top to dark at the ends was dark in the middle and pale again at the outermost ends.
- **Cause:** every hair turned from pale at its root to dark at its tip. The rings of roots sit at different heights, so the dark tips of the upper rings lay beside the pale roots of the lower ones.
- **Fix:** give the whole hair one tone, chosen by the height at which it ends, with a tone between the two for the middle.
- **Check:** the tail from the side and from behind: the tone changes with the place on the tail, alike for all rings of roots.

## A dark field is not proved a shadow in a mode that ignores the light
- **Symptom:** a black field in the hair under the chin from the front; the suspicion was the cast shadow of the key light.
- **Seen:** five pictures, the key light turned to four sides and one under an overcast sky, differed by under 0.6 of 255 in the middle. The light options of the viewer act only in its mode for painted models; in the clay mode the cards are drawn black.
- **Fix:** pending. Two pictures with different light are compared in numbers before one of them is taken as proof; if they are alike, the option did nothing and the question stays open.
- **Cause found later, by reading the shader and counting:** the viewer multiplies the fill light of hair by the openness counted for every corner of a card (to a power of about .9 for a brown hair); clay gets the same fill without that factor. In the shadow of the key light only the fill is left. Counted on the cards: openness .48 in the middle over the whole hair, .25 to .29 at the throat, the darkest twentieth there .05. So a dense mass in shadow gets about a third of the fill of clay and under a tenth in its depth: the field is the counted depth, not a cast shadow.
- **Check:** before a dark field in hair is called a fault of the light, print the openness of the corners in that place beside that of the whole hair, and read where the shader uses it.
