<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-control-rig-rigify-offset",
 "title": "Always pose through a control rig (Rigify) with offset bones; rotating bones directly twists and flips",
 "stages": [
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
   "cost": "cheap",
   "scope": "after binding the export skeleton to the control rig: identical rest pose (position < 0.01 mm and rotation < 1e-4 on every bound bone); the bones whose rest orientation differs from the DEF listed (roll of the limbs)"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the final pose: exact triangle crossings of hands against items and of fingers among themselves = 0"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Always pose through a control rig (Rigify) with offset bones; rotating bones directly twists and flips

**Symptom.** Poses made by a solver that rotates bones directly came out with twisted bones and a flipped hand. The thumb had rotations outside its range, and nothing prevented them.

**Cause.** Without controls and limits any combination of rotations is accepted. Besides, when a skeleton is bound to Rigify, Rigify rolls the limb bones again (arms about 12°, legs 162-180° around the axis). Copying the `DEF-` bones directly would twist the mesh.

**Fix.**
- A Rigify control rig generated from a metarig that copies the bones exactly (`Pipeline/archive/blender/rig/build_controlrig.py`).
- `EXP-<bone>` bones as children of the `DEF-` bones with the roll of the export skeleton; the skeleton copies the `EXP-`. The rest pose stays identical.
- IK with a pole on arms and legs.
- Fingers with a hinge limit on one axis (Limit Rotation works well on one or two axes, and badly on three).
- Adjustments on the controls only; exact validation at the end.

**Check.** The rest pose is identical after binding; the final pose has 0 crossings of hands and items and among the fingers.

**Limit.** A bent wrist can still push the bones of the hand out through the edge of a bracer: that is a matter of weights and of the bracer, not of the controls.
