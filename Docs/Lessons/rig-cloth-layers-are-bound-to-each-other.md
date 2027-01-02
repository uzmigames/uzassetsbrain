<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-cloth-layers-are-bound-to-each-other",
 "title": "Layers of a skirt simulated apart go through each other: bind them, and let the play grow evenly from the belt",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "share of each layer that lies under the one it should cover, at rest and in idle, walk and run"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "belt, upper edge of each panel and hem up close, at rest and in the clips that move them most"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Layers of a skirt simulated apart go through each other: bind them, and let the play grow evenly from the belt

**Symptom.** Creases and dark strands in a skirt of three layers, and the pattern of the middle panel gone. In idle 87 % of that panel lay under the layer it should cover.

**Causes, three.**
- The layers lie 1.5 to 3 mm apart, each was simulated alone, and the solver has no self-collision.
- The play reached its full width 24 cm below the belt and stayed the same from there. A panel was shifted under its own top and folded at the limit.
- Belt and panel followed two different rules of bones, so that one came through the other.

**Fix.** The outer layer hangs on the simulated sheet of the inner one, or on threads where they lie on each other. The play grows evenly from the belt down (16 cm for every metre), without a flat part, so that a panel swings as a whole. Everything that overlaps at the belt follows one rule of bones by height. Now 0 to 4 % in idle, walk and run.

**What it does not cure.** At a run the calf goes through the back of the skirt with the solver switched off too: the leg has to lift the cloth in the clip itself.

**Where it stops being true.** It is the way for short panels and a solver without contact between layers. A long skirt gets a net for each layer and a solver that holds the layers apart in its own steps: [rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it](rig-a-long-skirt-is-a-sheet-with-the-seen-mesh-bound-to-it.md).

**Not the cause, tried one at a time:** gravity, the capsules of the body, bending, more steps of the solver.
