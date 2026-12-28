# Rig, weights, poses and clips

What a rig must pass and what every creature needs: [Docs/Production-Spec.md](../../Docs/Production-Spec.md), steps 8 and 9. The scripts start from the finished low; they do not need the paint, so rig and paint run at the same time.

## One set of scripts per body plan

| Body plan | Skeleton and weights | Stage | Clips |
|---|---|---|---|
| Quadruped with chains on its back (tentacles, spines) | `chain_quadruped_skeleton.py` | `chain_quadruped_rig_stage.py` | `chain_quadruped_clips.py`, `_passages.py`, `_variants.py`, stage `chain_quadruped_anim_stage.py` |
| Heavy low quadruped with a dome and rigid plates | `dome_quadruped_skeleton.py` | `dome_quadruped_rig_stage.py` | `dome_quadruped_clips.py`, stage `hexapod_anim_stage.py` |
| Skeletal quadruped (bone and hair cards) | `quadruped_rig_blender.py` | `quadruped_rig_stage.py` | - |
| Biped without arms, big jaw, tail | `tailed_biped_skeleton.py` | `tailed_biped_rig_stage.py` | `tailed_biped_clips.py`, `_passages.py`, stage `tailed_biped_anim_stage.py` |
| Winged biped | `winged_biped_skeleton.py` | `winged_biped_rig_stage.py` | `winged_biped_clips.py`, `_passages.py`, `_falls.py`, `_changes.py`, stage `winged_biped_anim_stage.py` |
| Hexapod with a pressure sac | `hexapod_skeleton.py` | `hexapod_rig_stage.py` | `hexapod_clips.py`, `_passages.py`, stage `hexapod_anim_stage.py` |
| Legless, ringed body | `serpent_skeleton.py` | `serpent_rig_stage.py` | `serpent_clips.py` |
| Legless, on rows of rib hooks | `hooked_serpent_skeleton.py` | `hooked_serpent_rig_stage.py` | `hooked_serpent_clips.py` |
| Any body, without Blender | `body_rig.py` | `body_rig_stage.py`; range of motion `body_rom_stage.py`, clips `body_anim_stage.py` | - |
| Humanoid on the MetaHuman's skeleton | `lbs_weights.py`, `garment_conform_mh_blender.py` (`Pipeline/archive/blender/rig/`) | `rig_stage.py` | - |

**A new creature starts from the nearest plan.** Its landmarks (where hips, knees, jaw and tips lie) are data measured on its own low; bone names, weights and the maths of the clips stay. Clips are authored in Python with physics where a body
falls, and only then keyed in Blender.

## What all plans share

| Script | For |
|---|---|
| `rom_gate.py`, `rom_reference.py`, `rom_reference_humanoid.json`, `rom_skin_metrics.py`, `rom_contacts.py` | range of motion: how much a skin stretches, folds or goes through itself, against limits measured on an approved rig |
| `limb_contacts.py`, `mesh_crossings.py` | does a leg go into the head or the trunk, and how deep |
| `clip_bands.py`, `clip_bands.json` | is a clip as long, as sharp and as wide as clips of a finished action game; `--show attack` gives the numbers before it is written ([guide](../../Docs/Animation-Guide.md)) |
| `motion_continuity.py` | jerks, freezes and sliding feet inside a clip and from one clip to the next |
| `limp_body.py`, `limp_rope.py`, `fall_quality.py` | falls as physics, tentacles as ropes, and whether the fall reads as weight and bones or as rubber |
| `clip_pool.py` | the processes that author clips side by side, below normal priority |
| `rigid_plates.py`, `joint_transition_weights.py`, `geodesic_labels.py` | plates that move as one solid, narrow seams between rigid parts, labels along the surface |
| `Pipeline/archive/blender/rig/fit_pose_to_high.py` (record) | the low posed on its high through the skeleton, for the bake; the rest pose never changes |
| `fbx_check.py`, `export_pose_glb.py`, `render_pose_views.py` | export and import again, a pose as a static model, its pictures |

## Conventions

- Bones with Y along the bone; Z looks forward (-Y of the world) in limbs and spine.
- Local X: thigh and upper arm positive = forward; calf negative = the knee bends; forearm positive = the elbow bends; fingers positive = they close. `upperarm` on local Z positive lifts the arm to the side.
- At most four bones per vertex. Hard parts (claws, teeth, plates, horns) lie 100% on one bone.
- FBX: object `Armature`, bone `root` at the origin, Add Leaf Bones off, Only Deform Bones on. For Unreal that is not enough: in metres its root gets scale 100 and a quarter turn. Export with
  [`export_skm_blender.py`](../engine/export_skm_blender.py) (centimetres on a copy, identity root). Card: [export-skeletal-fbx-root-scale](../../Docs/Lessons/export-skeletal-fbx-root-scale.md).

## Where joints lie

- Dense vertices do not mark a joint. In a finger the joint is a **peak** of the width (bone ends are wider); at the knee the thinnest place lay at another height on each side. Read the height in close pictures with a ruler.
- The middle of a slice is pulled by what lies beside it: the heel pulls the ankle back, the breastbone pulls the spine forward. Cut the slice down to the right bone.
- Hip and shoulder: a sphere fitted to the head of the bone.
- Labels along the surface run over where two bones touch. Put seeds on both sides of the contested place: the rim of the pelvis against the head of the thigh bone, the branch of the jaw against the skull.

## The hand round a handle

- **Measured angles, not a search for contact.** `grip_anat.py` has the finger angles that CT pictures show on hands holding cylinders (Shimawaki 2019, [doi:10.1155/2019/2839648](https://doi.org/10.1155/2019/2839648)). Target = measured flexion;
  local turn = target - flexion at rest; the curve of the study is swept from 10 to 120 mm and the size at which the bones fit the item best is kept.
- **The socket comes from the closed hand,** never the other way round: with a socket placed by eye the staff ran through the fingers.
- Closing a finger joint by joint until it touches gives a claw, not a fist. The three parts of a finger bend together (the last one 0.7 of the middle one), and the item lies about 1.5 cm before the row of knuckles, across the palm.
- The thumb has a target of its own, over the first part of the index finger.
- Look round the whole hand, eight sides and from below: the front view hides the claw. Cards: [rig-pose-coupled-converging-fingers](../../Docs/Lessons/rig-pose-coupled-converging-fingers.md) and the skill `pose-by-reference`.

## Control rig in Blender

Poses of a humanoid are made through controls. Turning bones by number twisted them and flipped the hand. The way is the one of Epic's [UE to Rigify](https://epicgames.github.io/BlenderTools/ue2rigify/introduction/quickstart.html): a Rigify rig
drives the export skeleton with its Unreal names.

1. `fix_dip_roll.py`: the last bone of every finger turned into the plane in which the finger bends.
2. `build_controlrig.py`: the metarig is an exact copy of the bones; Rigify types `basic_spine`, `super_head`, `limbs.arm`, `limbs.leg`, `super_finger`, `super_copy`; then one `EXP-<bone>` below every `DEF-` bone with the roll of the export
   skeleton, which follows it by Copy Transforms. Rigify rolls the limbs anew (arms about 12 degrees, legs 162 to 180): copying `DEF-` directly twists the mesh. Check: the rest pose is the same (0.0007 mm).
3. `pose_to_controls.py`: a pose file onto the controls, in the order of the skeleton. A turn beyond a limit is cut off, which is how a crooked thumb shows itself.
4. Corrections through the controls, then exact crossings of triangles on the posed mesh (`mesh_crossings.py`); the target is 0.

Blender 5.2: `Bone.select` is gone. To bake IK into FK, `armature.convert_space(..., from_space='POSE', to_space='LOCAL')` before the constraints are removed.

## Tests

`python -m unittest discover -s Pipeline/rig/tests` (about five minutes). The clips need `Toolbox/out/Release/uzasset_rig.dll`; tests on a real mesh of a creature are skipped when the mesh is not there.
