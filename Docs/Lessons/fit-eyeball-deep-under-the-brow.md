<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-eyeball-deep-under-the-brow",
 "title": "Eyeballs sit deep under the brow, not at the socket rim",
 "stages": [
  "fit",
  "geometry"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "three-quarter and side closes of both eyes: the brow covers the top of the ball, the cheek rim the bottom, no ball in a cup"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "centre of each ball against the socket rim and the eye line of the reference"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-15"
}
LESSON_JSON_END -->
# Eyeballs sit deep under the brow, not at the socket rim

**Symptom.** Four independent placements put the eyeballs with the cornea 4-14 mm behind the front of the socket, centred on the eye line read off the front image, with a radius of 10.5-12.7 mm. All of them read as balls in a cup.

**Cause.** The "eye line" of the image is the visible iris, not the centre of the ball. The brow covers the upper part of the ball and the cheek rim the lower part, so only its lower front shows. With the centre on that line and too far forward the whole sphere shows.

**Fix.** The placement that worked was made by hand, on a small human head (0.67 of a normal one): centre 15 mm **above** the image's eye line and 20 mm behind the socket rim, radius 9.4 mm.
- Put the centre higher than the visible iris, in proportion to the head, and deep enough for the brow to cover the top of the ball.
- A placement somebody makes by hand is the truth: read it from the scene, record its numbers, do not derive it again.

**Check.** Judge an eye in the three-quarter and side closes, never only from the front.

**Limit.** The numbers belong to one head. `Pipeline/creature/eyes_blender.py` places the spheres of a creature in the sockets of its high.
