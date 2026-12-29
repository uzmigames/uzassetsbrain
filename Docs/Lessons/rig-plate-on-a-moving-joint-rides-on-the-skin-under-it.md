<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-plate-on-a-moving-joint-rides-on-the-skin-under-it",
 "title": "Plates grown on shoulder and haunch gape in the walk when each hangs on one bone of the leg: let every plate ride on the skin under it and its neighbours",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "stretched edges of every frame of the walk in four heaps, each for itself: inside a plate (must be 0), wall between two plates, plate to skin, skin alone; beside each heap the most growth in millimetres"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "plates in one colour and skin in another, 12 frames in a row at half the figure's size, the rest pose beside them, because strips of skin seen at rest are no gap"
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
# Plates grown on shoulder and haunch gape in the walk when each hangs on one bone of the leg: let every plate ride on the skin under it and its neighbours

**Symptom.** Horn plates that belong to the body of an animal lay over the joint of shoulder and haunch. In the walk 450 to 660 edges a frame stretched over double and slits opened between plates that lie on each other at rest, up to 112 mm wide.

**Cause.** Three, one on top of the other.
- Each plate had a bone of its own (right), but the bone hung on one bone of the leg, while the skin under the plate is carried by a mix of trunk, shoulder blade and upper arm. Plate and skin went different ways.
- Points had been given to plates by nearness, not by the labels of the mesh, so some of the wall of one plate went with the other.
- The skin beside a plate changed to its own weights at once. A point 2 cm away was held by the plate to 45 % only.

**Fix.** Weights and tracks only, the mesh stays.
1. Take the plates from the labels of the triangles. A border point goes to the lower plate.
2. In every frame each plate bone gets the best rigid fit (least squares, turn and place) to where the soft weights of the body would carry the points of the plate **and of the plates near it**, falling off as a bell of 22 cm. Neighbours then move nearly alike. The result is keyed into the clip.
3. The skin beside a plate begins wholly with the plate and passes to its own weights within 18 cm; the pull to its own weights is zero at the plate's edge and grows outward.

**Result.** Walk, before and after: walls between plates over double in the middle frame 698 and 53, most growth 112 and 35 mm; plate to skin 78 and 1; inside a plate 0 and 0.

**Check.** The heaps and the picture above. One number for all edges hides which of the four is at fault.

**Mind.** A plate that is fitted alone, without its neighbours, is right for itself and gapes against the next one.

**Mind.** Weights of a body that is accepted are stored with it and copied to every later version of the mesh with the same numbering. When a head is sewn on, only the neck's last 10 cm and the plates that lie on the head are fitted again.

**Limit.** The slit that is left lies where two plates sit on different sides of the joint. Only skin with a colour of its own under the free edge closes it, not weights. A clip made without the ride has the old gaps, so the ride belongs into every bake of the clips.
