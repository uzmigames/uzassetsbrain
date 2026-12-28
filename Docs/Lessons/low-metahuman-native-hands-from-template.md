<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-metahuman-native-hands-from-template",
 "title": "Hands longer than the MetaHuman's: give the donor the high's hands by the skeleton and conform it back From Template, never a surface wrap",
 "stages": [
  "low_uv"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "low/hand-template.json (similarity residual, untangle crossing pairs 0, template posed vs high p95), low/hand-adopt.json, qa/pose-fit-report.json hands p95"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "review/hands-{left,right}-{over-high,low}-{dorsal,palmar,front}.png and a flexion/fist range of motion of both hands"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-13"
}
LESSON_JSON_END -->
# Hands longer than the MetaHuman's: give the donor the high's hands by the skeleton and conform it back From Template, never a surface wrap

**Symptom.** A high had fingers 10-16 mm longer than the MetaHuman's. The hand residual after the pose fit was 22-33 mm. A nearest-surface wrap of the hand skin pulled finger vertices onto neighbouring fingers and collapsed them.

**Cause.** Nearest-surface projection has no correspondence: past a few millimetres of residual, a vertex lands on whichever surface is closest, and that may be another finger. The MetaHuman parametric body cannot reach the shape by itself either: the head-only conform leaves the archetype hands.

**Fix.** Use Epic's From Template route (export the MetaHuman, edit it in a DCC, conform it back) with the DCC edit automated. `Pipeline/archive/blender/engine/mh_hand_native_blender.py template` does the following:
- it finds the high's fingertips and joints;
- it stretches each phalanx along its own axis and aims it at them, so the donor's own weights carry the vertices and correspondence comes from the skeleton;
- it fits the remaining offset as a membrane-smooth field;
- it re-derives the MCP joints from the fitted surface, with the metacarpals carrying the move;
- it untangles web crossings.

`Pipeline/engine/ue_mh_template_conform.py` then conforms a MetaHuman to that template with `estimate_joints_from_mesh`. In the pilot it reproduced the template exactly (0.0 mm) and solved the finger joints itself, within 2 mm of the template's. `adopt` gives the low that shape, its hand-subtree bone matrices and its weights. The template's own aim pose is the bake pose: hands p95 went from 21.8 mm (old fit) to 3.9 mm. The generic finger fit reached only 10 mm.

**Traps met on the way.**
- FBX-imported MetaHuman bone tails do not follow the bones. Phalanx axes come from the joint heads; fingers run along local X and flex about local Z.
- Compare the MetaHuman's fingertip on its own mesh with the high's, never bone lengths.
- Independent nearest points make fins at the knuckles; the membrane field does not.
- Blending per-phalanx maps folds the finger webs when the MCP moves. The metacarpals must carry the move, and remaining crossings take a harmonic fill.
- MetaHuman helper groups carry several name segments (`index_01_side_out_l`). Match them with `^stem(_[A-Za-z]+)*_side$` (`mh_hand_math.owns`); a one-segment pattern dropped 22 weighted helpers.

**Check.** The two checks above. The donor must be the base's own donor: the template refuses a similarity residual above 0.5 mm.

**Limit, not solved.** The template matches the high in rest, but the posed low crosses itself at the thenar and the finger webs. Linear skinning without the MetaHuman RBF helpers gives 254 crossing pairs, dual quaternion 274; a collision backoff reaches 0 only by losing the high (hands p95 3.0 → 10.3 mm). The next method needs a correspondence made for the webs.
