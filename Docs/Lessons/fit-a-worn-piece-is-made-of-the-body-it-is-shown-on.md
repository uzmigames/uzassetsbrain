<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-a-worn-piece-is-made-of-the-body-it-is-shown-on",
 "title": "A glove made of one hand stands up to 17 mm off the hand of another figure: make close pieces of the body they are shown on, and hide that body inside them",
 "stages": [
  "geometry",
  "fit"
 ],
 "archetypes": [
  "humanoid",
  "equipment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the piece against the body of the whole view, not only against the body it was made of: farthest and nearest point, and points of the body outside the piece"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "close view of hand and face from front and side: skin through the piece, or a piece that stands before the face"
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
# A glove made of one hand stands up to 17 mm off the hand of another figure: make close pieces of the body they are shown on, and hide that body inside them

**Symptom.** A glove built 1.5 mm round the hand of the player's body lay within 4 mm of that hand everywhere, and up to 17 mm off the hand of the figure on which the whole set was put together (thumb and little finger 13 mm apart). A generated face mask, laid on the same figure, stood 27 mm before the nose while its cheeks touched.

**Cause.** Two bodies in the same pose are not the same body: fingers and face differ by more than the thickness of a close piece. A generated piece has the depth of the face in its picture, not of the face that wears it, and one scale cannot bring nose, cheeks and chin together.

**Fix.** A piece that lies on the skin (glove, half mask, cap, wrap) is built out of the body it is worn on: a distance field of that body, a shell a few millimetres off it, cut by the edge lines of the piece. It is then not laid by a picture or a scale, it is where it is worn. In a view on another figure the part of that figure inside the piece is hidden, as in the game.

**Check.** Measure the piece against the body of the view it is shown in: nearest above 1 mm, farthest below a hand's width of play, how far before the nose.

**Where it stops.** Loose pieces (a hood, a mantle, a skirt) take their form from their fall, not from the skin; ornate hard pieces keep their own generated form and are fitted by move, turn and one scale.
