<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-metahuman-fbx-import-layout",
 "title": "MetaHuman FBX exports in Blender: the root joint becomes the armature object, the head skeleton is partial, the FullBody is one clay material",
 "stages": [
  "generation",
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "engine-ue-metahuman-base",
   "cost": "medium",
   "scope": "bind-receipt.json of the base stage: skeleton (every UE body bone and root), identity_root, units (height 1.5-2.1 m, feet on the floor), weights (coverage >= 0.999 on Body, Head, Eyes, Teeth), separate_parts, renders, facing"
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
# MetaHuman FBX exports in Blender: the root joint becomes the armature object, the head skeleton is partial, the FullBody is one clay material

**Symptom.** The first import of a MetaHuman base failed four checks: no `root` bone, armature not at identity, no eyes or teeth objects, and blank renders.

**Cause.** Measured on the default MetaHuman exported by `export_geometry` from Unreal 5.8.3 and read by Blender 5.2.2's FBX importer:

| Export | What Blender makes of it |
|---|---|
| each FBX | an Empty named after the file (the FBX root node, scale 0.01 for centimetres) → an Armature named `root` (Blender turns the UE root joint into the armature object; the bones start at `pelvis`) → one mesh |
| `<name>_Body.fbx` | 341 bones (the whole UE5 body with twists and correctives), one material `M_GrayTexture_Body`, 60,816 tris, 285 vertex groups |
| `<name>_Head.fbx` | 874 bones: spine, clavicles, upper arms, neck and 843 `FACIAL_*` bones, no forearms, hands or legs; materials Head (48,004 tris), Teeth (8,350), two Eyes (1,536 each) and five `M_Hide_N` parts (eyelashes, eye shells, saliva, cartilage) |
| `<name>_FullBody.fbx` | 341 bones, one clay material `M_FullBody_Clay`, 95,330 tris: no parts to split |

Re-parenting the meshes under an armature that still had its Empty parent shrank them to 1 % (the blank renders): `matrix_world` is stale until the view layer updates, so the bounding box read before the save looked right.

**Fix.** `Pipeline/archive/blender/engine/ue_metahuman_base.py` with `base_probe_blender.py`: import Body and Head, clear every parent keeping the world transform, apply location, rotation and scale (metres, identity), delete the Empties, keep the body armature and merge into it only the bones the head has and the body lacks (the facial bones, re-parented by name: `FACIAL_C_FacialRoot` under `head`), add a weightless `root` bone at the origin pointing +Y with roll 0 as the parent of `pelvis`, bind both meshes to that armature, split the head by material into Head, Eyes (both eyes joined), Teeth and Hidden_1..5, and update the view layer before measuring. The FullBody export is not used.

**Check.** The bind receipt: 1,185 bones (341 + 843 + root), height 1.7207 m, feet at −0.8 mm, weight coverage 1.0 on every part, front axis −Y, three renders.

**Limit.** The five hidden head parts are named by order, not by what they are. The numbers are of the default MetaHuman.
