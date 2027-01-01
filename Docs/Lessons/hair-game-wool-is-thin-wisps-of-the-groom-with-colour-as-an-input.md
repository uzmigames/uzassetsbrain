<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-game-wool-is-thin-wisps-of-the-groom-with-colour-as-an-input",
 "title": "Game wool is thin wisps cut from the groom's own curves over a sunk dark hull, and its colour is an input of its own step",
 "stages": [
  "geometry",
  "texture",
  "render"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "proven",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a patch of the game build beside the strands of the same groom, same camera and light, close and at game distance, on the painted body: crimped locks and dark depth are seen in both, and no wisp is wider than 6 mm"
  },
  {
   "check": "measurement",
   "cost": "cheap",
   "scope": "the tone gate on the lit picture of the whole animal: lightness of the hair against the skin at the line where they meet, contrast between locks, share of white"
  },
  {
   "check": "measurement",
   "cost": "cheap",
   "scope": "the colour step alone runs on the built geometry with another body paint and another tone file, and no file of geometry changes except its corners in the sheet"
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
# Game wool is thin wisps cut from the groom's own curves over a sunk dark hull, and its colour is an input of its own step

**Symptom.** A fleece built as one closed hull with a baked picture of the groom read as plaster or as a paper figure, however good the picture was; cards of 1.5 cm and more read as blades. The same wool was also refused three times for its tone: one cream over the whole animal, lighter than the painted body it grows on.

**Cause.** A hull has one outline and one depth: nothing stands in front of anything, so no lock casts on the next and the edge is a line. And the colour was a constant of the build (one cream and one deep tone for the whole piece), so it could not follow the paint under it, and changing it meant building everything again.

**Fix.**
1. *Geometry from the groom itself.* Every small lock of the settled groom, split across into two, becomes one wisp: the hair of the lock nearest to its middle is the line (six segments keep the crimp; the mean of the hairs smooths it away and gives straight straw), 3 to 5 mm wide, narrowing to the tip, with a cell of 4 to 10 hairs that wave together. About 20,000 wisps a square metre of skin.
2. *The hull stays, as undercoat.* Sunk to under half of the fleece's height, darker and warmer than the wisps. It closes every gap, so no black hole and no skin shows, and it is the whole wool at the last level of detail (there with a second, lighter picture: the mean tone of the wisps).
3. *Lit as one fleece.* The normals of a wisp are three quarters the outward of the body, with almost no lean across the wisp and a small twist (under 20 degrees). With a strong lean and twist every wisp is lit by itself and the wool reads as feathers at game distance.
4. *Colour is its own step.* The build writes the geometry with each wisp's place in its cell; a second step reads the paint of the body under every root and a small file of tones by region (middle and tip per region, depth of the root, dirt by height, share of brown staples), sorts the wisps into 128 ramps of root, middle and tip, and writes only the sheet and the corners in it. At the edge of the wool the three tones go to the paint itself. A colour variant replaces the paint and the tone file and runs that step alone.
5. *Tone is set against the picture.* Wisps of the same number as the skin stand lighter in the lit picture; one gain for all wisps in the tone file takes that out, and the gate is run on the picture of the whole animal.

**Three limits of the tone file, found afterwards.**
- *Contrast between the wisps does not come from their tones.* At game distance a wisp is one and a half to two pixels wide, so lighter and darker staples average out and the contrast of the gate hardly moves however far they are set apart. It comes from dark depth between light hairs: that is a matter of the geometry and of the undercoat, not another round of colours.
- *Chance by lock is lost, streaks are not.* Several locks lie over every place, so a random tone for each averages out. A tone that runs in streaks down the fall, some centimetres wide, is shared by the locks that cover each other and survives. It is a help, not the cure: on a pale fleece, in one round together with other changes, the gate went from .14 to .15 of the .19 it asks for. Streaks toward the dark make depth, streaks toward the light look bleached. Run the tone gate on one trial at the first level before the other levels and colours are built.
- *Black wool under the belly is light, not colour.* Three causes multiply: the main lamp does not reach there, the viewer gives hair about a third of the light from all around that it gives skin, and the depth of the fleece is counted twice, once in the light map of the hull and once in its shade. The hull then stands at about a thirtieth of the skin beside it. Count the depth once and leave the hull out where it looks down; the full cure is in the viewer, hair on a body gets the same light from all around as the skin.

**Check.** The patch beside the strands before the whole animal; the tone gate on the lit picture; the colour step run alone.
