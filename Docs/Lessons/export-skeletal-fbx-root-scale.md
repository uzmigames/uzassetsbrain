<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-skeletal-fbx-root-scale",
 "title": "A skeletal FBX from Blender in metres gives Unreal a root bone with scale 100 and a 90° roll",
 "stages": [
  "export",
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
   "scope": "import the skeletal FBX in Unreal (headless, Interchange) and read the reference pose: root local transform identity with scale 1; pelvis, head, hands and feet at the Blender rest positions mapped (x, -y, z) x 100 within 0.05 cm"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-11"
}
LESSON_JSON_END -->
# A skeletal FBX from Blender in metres gives Unreal a root bone with scale 100 and a 90° roll

**Symptom.** A rig whose Blender reimport was clean ("81 bones, single root, scale 1") came into Unreal with the `root` bone at scale 100 and roll 90°, and every bone below it with translations in metres. Sockets came out 100 times too small. A root like that breaks retargeting, root motion and physics.

**Cause.** Two things are folded into the root bone by the Unreal importer, which drops the armature object named `Armature`:
- the unit conversion of a Blender scene in metres (scale 100);
- the orientation of the Blender `root` bone, which pointed up (+Z), so its rest matrix is a 90° turn about X.

Five export variants (forward/up axes, `FBX_SCALE_ALL`/`UNITS`/`NONE`, Apply Transform) all gave the same root. Reimporting into Blender does not show it, because Blender undoes its own conversion.

**Fix.** On the exported copy only (the rig blend is not saved):
- scene unit scale 0.01, armature scaled x100 and applied together with its skinned meshes;
- the `root` bone (no skin weights) turned to point +Y with roll 0, so its rest matrix is the identity;
- export with `FBX_SCALE_UNITS`, deform bones only, no leaf bones.

Result: root identity, scale 1; pelvis, head, hands and foot at the Blender rest positions mapped (x, −y, z) × 100 with 0.0 cm error; sockets in centimetres.

**Check.** The Unreal reference pose, not a Blender reimport, is the test of a skeletal export.

**Limit.** Static meshes import at the right size without the fix: the problem is the armature root only. For a check without Unreal an independent FBX reader is needed; the Python binding `ufbx` 0.0.5 is not one (its matrix accessors return views into freed memory and it gave a wrong root for every file).
