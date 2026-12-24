<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-local-mesh-is-hollow-inside",
 "title": "A mesh of a local generator is hollow and leaky inside: fill what cannot see the open before low, bake and paint",
 "stages": [
  "generation",
  "low_uv",
  "painting"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "genus of the closed mid mesh; slices through the thick parts; hit fraction of the bake"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-24"
}
LESSON_JSON_END -->
# A mesh of a local generator is hollow and leaky inside: fill what cannot see the open before low, bake and paint

**Symptom.** The first wheel from TRELLIS.2 looked right from every side. Its low came out in rags and its paint full of grit.

**Cause.** Axle, hub and half of the spokes were not full: they were shells of 2 to 3 mm with small leaks. The remesh kept both walls and every leak became a tunnel (298 in the low). The masks of the paint read hollows and edges on the inner wall and laid dirt and wear in places nobody sees, and that showed through as grain.

**How it was found.** By cutting the mesh into slices and looking at the outlines, not by looking at the surface. The number of tunnels of the closed mesh says it at once: a wheel with ten whole spokes has about ten.

**Fix.** A place is outside only if it sees the open in at least 3 % of 300 directions; pinholes are shut before the test. Everything else is filled (`Pipeline/generation/local3d/shell.py`). 298 tunnels became 10, and the paint was clean. The same clean shell has to be the source of every later mesh: one file still made from the old one brought the grit back.

**Check.** `Pipeline/generation/local3d/make_props.py` does this by itself. For a mesh from any other generator, look at the slices first.
