<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-ribs-and-upper-limbs-keep-their-own-bone",
 "title": "Ribs follow the trunk only and the upper limb takes the skin of its own column: a leg clip is judged only on such weights",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "rig-report.json: rigid.on_a_wrong_bone = 0; vertices owned by upperarm and thigh on both sides after the fold smoothing, not only before it"
  },
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "depth of the legs inside the body per clip (limb_contacts.py), refused over 0.8 % of the height beyond the rest pose"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the leg that crosses the body, from the front, the side and below, before and after"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Ribs follow the trunk only and the upper limb takes the skin of its own column: a leg clip is judged only on such weights

**Symptom.** In a claw attack the paw went through the open rib cage of a quadruped and pulled one rib out of shape. In the run the folded upper arm became a flat strip.

**Cause.** Three, one behind the other.
- The weights are labels spread over the surface, and nothing said that ribs are bone: 1010 of 4073 rib vertices followed a leg by more than 5 %, up to 87 %.
- The skin of a leg column was offered to the forearm and below, never to the upper arm. The fold smoothing then took the little it had: `upperarm_r` owned 77 vertices, and the neck owned most of the skin along its upper half.
- The path was authored without looking at the body. A paw between two ribs touches no skin, so a test of crossing triangles misses it.

**Fix.**
- Name the bone layers of the region ID in the creature's rig plan (`"rigid_layers": [3, 4]`). Rib cages are held on pelvis, spine and chest during the whole spreading, each ring as one; teeth on neck, head and jaw.
- The upper arm and the thigh are candidates for their own column. Folds are smoothed gently everywhere first, strongly only where they stay.
- The leg solve turns the elbow or the knee outward about the line from hip to paw until the skin passes the ribs. The paw does not move. It depends on the pose alone, so clips that join still join.
- The convex hull of the ribs counts as closed (`Pipeline/rig/limb_contacts.py`, `cage`).

**Check.** The checks above. When a contact does not answer to the motion, draw the section and look at who owns the skin: holding the ribs without the second point made the upper arm follow the chest completely (0 vertices), and every gate still passed.

**Limit.** Simulated falls carry the number but are not judged by it: the clip code cannot steer them.
