<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-metahuman-conform-pose-fit",
 "title": "A conformed MetaHuman low keeps its own A pose: pose it onto the high through the skeleton before measuring or baking",
 "stages": [
  "low_uv",
  "bake",
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "qa/pose-fit-report.json of the low_uv stage: distance low->high p50/p95/max per region (hands, arms, rest) before and after the fit; hands and arms p95 under 10 mm after"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-12"
}
LESSON_JSON_END -->
# A conformed MetaHuman low keeps its own A pose: pose it onto the high through the skeleton before measuring or baking

**Symptom.** A MetaHuman conformed to a generated high (250k-triangle target, `conform_to_target_meshes` with `estimate_body_joints_from_mesh`, the A pose committed) matched it within 5-11 mm p95 on feet, legs, pelvis, torso and head, but the arms were 28 mm p95 off and the hands 60 mm p95 (p50 42 mm). Measured low->high by BVH nearest point per region.

**Cause.** `commit_posed_state_as_a_pose` commits the MetaHuman's own A pose; the conform takes the body shape from the target but not the exact arm angle, and the generated high's arms (from images that drift from the rest-pose render) were a few degrees lower. Transferring the pose by binding the surface would be a deformation.

**Fix.** Pose the rigged low onto the high through its own skeleton: `Pipeline/archive/blender/rig/fit_pose_to_high.py` fits, chain by chain (clavicle, upper arm, forearm, hand, then each finger phalanx), each bone's local rotation by a pattern search that minimises the mean distance of the vertices the bone's subtree deforms to the high surface, evaluated through the real armature modifier. The rest pose is untouched; the fitted pose is written as `bake-pose.json` and as a posed bare copy (`qa/low-posed.blend`) that the gate measures and the bake uses. Measured: the clavicles took the arm angle (6.6, 2.8, -4.4 degrees), hands p95 60 -> 7.2 mm, arms 28 -> 7.5 mm, whole body p50 6.1 -> 3.8 mm.

**Check.** `qa/pose-fit-report.json`: per-bone delta and mean distance before and after; regions after the fit. Whole-body limits that came from this measurement: p50 5, p95 20, p99 40, max 80 mm.

**Limit.** The residual (p95 17 mm, max 55 mm) sits in the eye and mouth cavities of the MetaHuman head and in hair fused into the generated high; these belong to the route, not to the pose. The fit assumes that the high is a biped in a near-A pose with the UE bone names.
