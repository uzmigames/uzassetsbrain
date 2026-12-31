<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "cloth-cone-folds-need-a-wide-cut-and-bending-resistance",
 "title": "Cone folds need a wide cut at the hem, few starting folds and bending resistance; then look at every free edge",
 "stages": [
  "geometry"
 ],
 "archetypes": [
  "cloth-tunic",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "folds counted and their depth measured by height: the depth 45 cm over the hem is at least half the depth at the hem"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "after a change of the cut: every free edge (the gap between two cloths, a slit, the hem against the legs), not only the folds"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a gathered panel: its width by height (under the pins, at the middle, at the hem) and the speed of 99 % of its points at the end of the fall, under 1 mm/s"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a slit row by row: the left edge left of the right edge; in the hanging part no cloth point rests on a piece worn under it"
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
# Cone folds need a wide cut at the hem, few starting folds and bending resistance; then look at every free edge

**Symptom.** Two hanging cloths of a horse read as boards beside the picture, which had few cones that open toward the hem. Measured: three folds 9.6 cm deep at the hem that fell to 3.5 cm at 45 cm over it.

**Cause.** The cut was narrow (a third more than the body at the hem) and the cloth had almost no bending resistance, so the solver gave many shallow waves that died out upward.

**Fix.** Cut 60 to 70 % wider than the body at the hem, begin with four or five folds, and give the cloth body (a bending resistance seven times the default here). Result: 11.8 cm at the hem and 6.5 cm at 45 cm. Twice that resistance changed nothing more.

**Check.** Count the folds and measure their depth at the hem and 45 cm over it. More fullness moves every free edge: here the gap between the two cloths at the belly got narrower (43 cm to about 30) and a slit for the tail wider (8 cm to 17 to 20), so each free edge is looked at after a change of the cut.

**Limit.** One solver and one weight of cloth; a lighter cloth will want other numbers.

## Second case: a gathered cape panel

A sector cut, its top row pinned in gathers under a shoulder piece, a slit up the middle of the back, a braid on every free edge. Own position-based solver, 16 steps in 1/60 s, the worn pieces as one distance field.

- **Bending needs three points and a real bending length.** With bending as a soft distance between every second point the gathered sector hung as a straight curtain, the hem as wide as the top. As a three-point constraint whose softness comes from the cloth's bending length the gathers stand out as cones. Check: the hem's width against the width under the pins.
- **One pass a step: bending first, the lengths twice, a floor under the softness.** Stiff bending and the edge lengths fought and the cloth never came to rest (0.7 m/s after five seconds). Bending first, the lengths twice after it, and the softness of the bending not under 3 times its gradient sum: 0.1 mm/s. Check: 99 % of the points under 1 mm/s at the end. The floor has a price: where it acts the cloth is softer than the bending length that was asked for (asked 0.05 m: softness 2.8 to 7.7 by the formula, 2.5 to 44 in the run, the floor nearly everywhere). Two runs are compared by the softness the solver prints, not by the length asked for.
- **Pins inside the contact offset stop a contact solver.** Moving pins that lie nearer to the collider than its contact offset: "failed to advance" in the first rows. Check before a run: the clearance of every pin over offset plus gap.
- **How many folds start is the amount of cloth in the gathers; what is left of them below is the bending and the hem.** Three falls of the same panel:
  - 1.4 times the width in the gathers, 0.05 m asked: five or six broad cones from top to hem, the hem 1.39 times the width under the pins. It read as paper.
  - 1.95 times in 18 gathers of unequal width, 0.025 m, each point of a braided edge 15 times as heavy as a bare one: about fourteen folds under the gathers, but a straight curtain: the hem 1.02 times the top, its folds packed 23 cm deep, 7 mm/s at the end.
  - The same cut, 0.03 m, the braid 8 times a bare point, and the braided edges bending as the braid does (bending length 0.04 m along the edge): fine gathers at the top that merge into about ten folds at the middle and broad waves at the hem, the hem 1.22 times the top (0.63 m to 0.78 m), 0.1 mm/s.
  A weight on the hem pulls it plumb, as a chain sewn into a hem does; stiffness along the hem opens it into waves, as a braid or a stiff tape does. Check: the width by height and the picture from behind beside the reference.
- **The two halves of a slit fall over each other.** A distance kept between points did not stop one half from sliding behind the other: the left edge lay to the right of the right edge in all 59 rows, by up to 157 mm. Fix: each half stays on its own side of the plumb plane under the slit's top (3 mm aside, for a dozen columns beside it). Check: row by row the left edge is left of the right edge, and both braids are seen from behind.
- **A hem worn under the cloth prints through as a flat square.** One row of cloth points came to rest on the lower edge of a skirt under the panel, at the hard contact offset (8 mm): a kink 4 cm long with a flat patch under it, seen as a square mark of about 3 cm. Fix: a soft zone outside the hard offset (out to 22 mm, 1.2 % of the shortfall a step), so that two thick cloths give way to each other. Check: list the cloth points of the hanging part that lie at the offset, in groups, with the nearest worn piece; none is left.

**Limit of the second case.** Between the curtain and the good fall three things changed in one run (bending length, weight of the braid, stiffness of the braid); their shares were not told apart. The fold counts are by eye from the picture.
