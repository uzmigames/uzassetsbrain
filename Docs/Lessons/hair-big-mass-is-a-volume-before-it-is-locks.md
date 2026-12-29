<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-big-mass-is-a-volume-before-it-is-locks",
 "title": "A big mane is a volume first: locks that only fall, or wider cards, never build a mass",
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
   "check": "visual",
   "cost": "cheap",
   "scope": "the volume of the mass in outline over the picture, at the camera of the picture, with a cut from the front and one from above, before any lock is laid"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the lowest and the highest point of the locks against the lower edge and the top of the volume, place by place along the body; how many locks were cut at the edge and how many left the volume"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the cards close, beside a crop of the picture of the same size, and whole at game distance: the close picture shows ribbons and kinks that the whole one hides"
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
# A big mane is a volume first: locks that only fall, or wider cards, never build a mass

**Symptom.** The picture shows a mane like a lion's: a mass a third of a metre thick round head, neck and chest, with a crown that stands over the roots of the horns. Six rounds of locks gave a curtain. Locks that fell by their weight lay flat on the neck. Curves drawn freely from the crest gave a fan with the body showing between them. Cards made wider to close the gaps read as flat ribbons.

**Cause.** A mass has an outside that no single lock knows. Falling hair finds the skin, not the outline of the picture; a drawn curve knows its own course, not its neighbours. Width of a card is no thickness: a wide card is a board seen from the side.

**Fix.** Build the mass before the locks, as a clay volume, and judge it alone:
1. Its outline from the side is a polygon traced on the picture. Across, every horizontal cut is a rounded shape whose half width is given by height and tapers to both ends of the run. The body is taken out of it.
2. Inside the volume a field runs from 0 at the skin to 1 at the outside (distance to the skin over distance to skin plus distance to the air).
3. A lock gets a layer between 0 and 1. It leaves the skin, climbs to its layer, then runs along it in the direction of the flow (swept back high up, hanging low down) with a long wave that neighbours share. Inner layers fill, outer ones carry free ends that break the outline.
4. Lay the volume in outline over the picture and correct it there. Only then are locks made.

Seen on the first try: the hair stood as one mass round head and chest at game distance, which six rounds of falling and drawn locks had not reached. Not reached: close up the cards still read as straw, and the tone and the softness of the picture are far off. The fix stays pending until a mane made this way is accepted.

**Mind.**
- A lock that reaches the lower edge of the volume has nothing under it and hangs on to the ground. Cut every lock at the lower edge of the volume at its place along the body, plus a short free end; drop the few that leave the volume upward or sideways.
- A flow that points mostly down leaves the top of the volume empty: on head and crest the lock has to leave the skin steeply. A push to the layer larger than the step along the flow leaves a zigzag of one step (seen when the push was raised from .8 to 2.5 steps): keep the push under a step, or smooth the marched line before it is cleared of the skin.
- Numbers are examples: cell of the grid 1.6 cm, 1100 locks in four layers, widths 4 cm.

## The turnaround views may carry no hair
- **Symptom:** the outline was to be traced from the approved side, front and back views; they were bald, as the rule for views asks (hair is made after the high).
- **Cause:** only the concept, a three-quarter picture with perspective, shows the hair.
- **Fix:** trace on the concept at its camera. Register it by landmarks of the body (tip of the muzzle, soles, tips of the horns): the scale that fits them was a third larger than the one counted from the height of the picture. Widths across come from judgement and are said so.
- **Check:** the outline of the bald body drawn over the concept at that scale before the polygon is traced.

## The silhouette of a body does not come from the sign of a stored distance field
- **Symptom:** a field of distances to the skin, cut at zero, gave spikes and rays in the open air.
- **Cause:** far from the surface the sign of such a field is not reliable; it was made for points near the skin.
- **Fix:** fill the body from the points of the mesh itself on a grid that holds the whole body (the shell of the points, then its holes filled), and measure distances from that.
- **Check:** the volume of the filled body in litres is that of an animal of its size, and its outline is clean.

## A dye along the lock is beaten by the dark of the depth
- **Symptom:** a tail that was to be pale at the root and dark red at the ends came out brown above and pale below, as if reversed.
- **Cause:** nothing was reversed. Measured at the corners of the cards: the dye changed the colour by a factor of only 1.5 from root to tip, because every hair takes a random share of the tip colour (.7 on average). The counted depth ran the other way, .37 at the closed root and .83 at the open ends, and the closed cards of the root were darkened once more as "depth of the lock".
- **Fix:** for a tone that turns along the lock, every hair takes at least four fifths of the tip colour, and the closed cards keep most of their light. Seen: pale above, red at the ends, from the side and at the camera of the picture.
- **Check:** before a cure, three numbers at the corners of the cards from root to tip: colour of the sheet, counted depth, their product.

## A switch called "shine" was the roughness
- **Symptom:** hair looked wet; the number called shine was lowered and it got wetter.
- **Cause:** the number goes into the roughness of the material: higher is more matt.
- **Fix:** read what a switch feeds before turning it; matt hair stood at .70.
- **Check:** two values beside each other in one sheet before a round is built on the number.

## A black field under the chin was not the counted depth
- **Symptom:** from the front, the hair under the chin and between the forelegs is a black field; white clay in the same shadow stays grey.
- **Cause:** not found. Excluded by pictures side by side: the counted depth (set to 1 everywhere, and with a floor of .30, the field stayed), a dark dye (pale locks there, the field stayed), two numbers of the hair light (no change).
- **Fix:** pending. Next to test: the same cards with the plain matt material, and the cards seen from their back.
- **Check:** every suspect gets its own column in one sheet; a suspicion that was not rendered is not written as the cause.
