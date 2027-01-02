<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-relief-only-sinks-from-the-mesh",
 "title": "The relief of an engine only sinks from the mesh: limits, slopes and the depth in cm are set at the bake",
 "stages": [
  "bake",
  "painting",
  "engine",
  "render"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "steepest way of the height in cm for 1 cm aside, over the whole map: at most 1"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "the finished model from many cameras round it with the relief on: pixels of the background inside its outline, 0"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a close view along the surface with the relief on and off: no comb of lines at walls, no step at the join of two sheets"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# The relief of an engine only sinks from the mesh: limits, slopes and the depth in cm are set at the bake

**Symptom.** A skin of large scales was drawn with its height map for the first time. Parts of it sank too deep, head and body did not meet at the neck, small holes opened where the skin folds sharply, and along the steep walls of the scales stood a row of fine dark lines like a comb.

**Cause.** Four, and only one of them is in the viewer.
1. Such a relief only goes down from the mesh. What the high has outside the low is lost, or everything else has to sink to make room for it.
2. Each sheet had a range of its own, the one its rays had found. The same grey meant another depth on the other side of the join.
3. The cut of the outline followed the curvature at the point. In a tight fold the curvature says "edge" in the middle of the skin.
4. A wall one texel wide falls more than a centimetre in a fraction of a millimetre, and throws a shadow on itself at every step of the search.

**Fix.**
1. The low lies outside the high, and the limit outwards is small (here 0.5 cm outwards and 1.2 cm inwards were kept). Fins, teeth, eyes and whiskers get 0, and the skin beside them comes down over 2.5 cm.
2. All sheets of a model are baked with the same limits. The depth in cm is written beside the map and travels into the material; what the paint adds is added to it.
3. The relief is cut only at the real outline of the part, and the pass of the light throws away exactly the same pixels as the pass of the depth.
4. The walls are spread until they fall at most 1 cm for each cm aside.

**Check.** 216 cameras round the finished model: no hole. A test of holes that had said 0 before was empty, because both passes threw away different pixels: let the test fail once on purpose before it is believed.

**Limit.** Seen in the viewer of the project. The same map has been exported for the engine, but was not yet looked at there.
