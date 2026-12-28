---
name: pose-by-reference
description: Process for building the pose of a rigged character from a reference picture, with items in the hands (wand, staff, book, lantern) and a supporting hand. Covers matching landmarks, a fitted camera, least-squares fitting with justified priors, the power grip from a fist model, a hand built on the surface of an item, validation by exact triangle crossing and a board against the picture. Use when posing a character from a picture, when fixing a hand, fingers or a grip, or when reviewing a pose somebody else made. In validation - its steps are measured, but no pose made with it has been accepted by an owner yet.
---

# Pose by reference

**Status: in validation.** The steps below come from the poses of one skeleton with a wand and a book: the measurements are real, the final acceptance is missing. Use it where a pose has to match a picture. The clips of a creature do not need it (`Docs/Production-Spec.md`, the step of the animations).

Expected: 1 hour, at most 3; two attempts. A flaw that is seen only up close is recorded and the work goes on.

**Do not guess.** A place chosen by eye, an IK pole set by hand and "turn the value until it looks right" failed twice. A pose comes from a fit with an error against the picture, and from an exact check on the mesh.

## Main rule: pose through the control rig

- Every pose is made and changed on the **Rigify control rig** (`Pipeline/archive/blender/rig/build_controlrig.py`), never by turning the export bones. Direct turning twists bones and flips hands. Card [rig-control-rig-rigify-offset](../../../Docs/Lessons/rig-control-rig-rigify-offset.md).
- A solver in numpy finds the **targets**: camera, body, where the hand and the item go. The result enters the controls through `Pipeline/archive/blender/rig/pose_to_controls.py`; hand and fingers are finished on the controls (IK with a pole, finger hinge).
- Before the control rig: `Pipeline/archive/blender/rig/fix_dip_roll.py` turns the last bone of each finger into the plane in which the finger bends, or the tip bends sideways.

## Producer and reviewers

- One agent poses. Another one, who did not, looks at the exported GLB in the same views beside the picture and says `pass` or a numbered list of differences. The producer does not define the measuring rule; the reviewer does not produce angles.
- **The views come from the export, not from the working file:** `python Pipeline/rig/render_pose_views.py POSE.glb DIR CAMERA.json` draws `ref.png` through the fitted camera, and the front, three quarters, side and back. The GLB comes from `Pipeline/archive/blender/rig/export_pose_glb.py`.
- When two answers contradict each other ("the hand higher", "the hand lower"), decide with the 50 % overlay of picture and candidate through the fitted camera.

## Procedure

There is no single program for steps 1 to 7: write a small script for the character, in this order. Existing scripts are named where they are.

1. **Skinning in numpy.** Rig, meshes and weights out of Blender; forward kinematics and skinning in numpy, checked against Blender in random poses. Tolerance 0.1 mm; 0.0006 mm was reached.
2. **Matching landmarks.** Card [rig-pose-landmark-semantics](../../../Docs/Lessons/rig-pose-landmark-semantics.md).
   - Read each structure in the picture at 6 times its size, with a grid.
   - Name its kind: joint (head of a bone), tip (end of a bone), surface (a ray on the render of the rest pose at the same scale; the point belongs to the main bone), region (mean of vertices: a buckle, a gem), item (a point in the space of the item).
   - Give it an uncertainty: 4 px when sharp, 6 to 8 when visible, 10 to 20 when hidden.
   - Ask another agent for an independent reading: it finds a wrong identity. The distance between two readings is not a tolerance.
3. **Camera and body first:** an orthographic camera (perspective only if a systematic rest stays), pelvis, spine, head and legs, feet on the ground.
   - One picture does not give the depth. Take priors that can be justified by looking: straight legs, a still pelvis, a studio camera between -5 and 25 degrees. Card [rig-pose-depth-ambiguity](../../../Docs/Lessons/rig-pose-depth-ambiguity.md).
   - A buckle and a jewel on the chest are good landmarks of the torso.
   - **Lock the roll of the camera at 0 and check the balance in 3D:** head over the middle of the feet and over the pelvis, heel and ball of each foot on the ground, a stride a person can make. A free roll of 6 degrees once hid a body that leaned 7 degrees to the side and 18 back: right in 2D, falling over from the front.
4. **Limbs as swing and twist:** bending in the X-Z plane, twist about Y. When several limits are reached at once, the parametrisation is wrong. Card [rig-pose-swing-twist](../../../Docs/Lessons/rig-pose-swing-twist.md).
5. **The power grip on the hand alone,** before the arm. Card [rig-pose-coupled-converging-fingers](../../../Docs/Lessons/rig-pose-coupled-converging-fingers.md); angles measured on real hands (Shimawaki 2019, doi:10.1155/2019/2839648): `Pipeline/rig/grip_angles.py` (the turn of every finger joint, and the axis of the item fitted to the closed hand).
   - Each finger has only the knuckle (MCP), the middle joint (PIP) and the spread; the last joint follows the middle one.
   - Bent fingers converge toward the root of the thumb.
   - Palm, first and middle phalanges lie on the handle, with the real profile of the handle; the thumb closes over it.
   - A dense gap check between neighbouring fingers, metacarpals included.
   - The place of the item follows from the closed hand, not the hand from the item. Sweep the tilt of the handle in the palm; the picture chooses in the next step.
6. **Arms and items,** from several starting points:
   - the item in the hand is locked to the fist of step 5; a book is a rigid body;
   - for a book use only cues without scale: direction of the cover's edges, ratio of width to height, corners of the hinge;
   - the supporting hand has its targets in the coordinates of the cover; the back cover rests on the torso without going in;
   - the wrist comes no closer to the wall of a bracer than at rest;
   - a fit that falls into a wrong minimum starts again from the best earlier pose, converted to the same convention.
7. **The supporting hand is built on the item,** without an optimiser: with least squares every start fell into another minimum, and solved together with the picture the hand hung beside the book.
   - A flat, relaxed hand; the plane of the palm on the cover, pointing from the knuckles to the tips as in the picture.
   - It goes down until the palm touches. Each finger bends only until its pad touches; the thumb is searched on a grid.
   - The arm is then brought to this hand. Result: palm at 1.3 mm, pads at about 1 mm, nothing inside the book. Tips that reach round the spine of the book are not points of the cover.
8. **Export and check:** items by their grip relative to the bone; bones and items compared with numpy; then the **exact crossing of triangles** on the posed mesh: hands and items, fingers and each other, body and bracers, book and clothes. The target is zero. `Pipeline/rig/mesh_crossings.py`; card
   [rig-pose-exact-intersection-validation](../../../Docs/Lessons/rig-pose-exact-intersection-validation.md).
9. **The board:** picture, render through the fitted camera, 50 % overlay under the common light (`Pipeline/render/Render-Comparison.md`), and each hand from 8 sides and from below. Look at it yourself before you show it; then the other agent.

## Pitfalls already paid for

**Hands**
- "One contact per finger" is satisfied by the pad of the tip alone and gives a claw. Demand palm, first and middle phalanx.
- The shape of the fingers solved together with 2D targets gives a claw too. The fist comes from anatomy, its direction from the picture.
- Limits are anatomical (MCP -20 to 90 degrees, PIP 0 to 110) and must be turned into local ones (anatomical minus rest). A hand that rests with 25 degrees of curl and a local limit of -10 can never open.
- On the left hand X is mirrored: the bend at rest comes out with the wrong sign, and the finger curls 50 degrees too much.
- Measure the distance between the knuckles, not only the length of the hand. Fanned metacarpals make a hand look large. Card [rig-hand-fanned-metacarpals](../../../Docs/Lessons/rig-hand-fanned-metacarpals.md).
- After the model of the hand was corrected, the knuckles of the picture are only a check; in the fit of the arm they pull the elbow.
- The front view hides a claw. Look round the whole hand.

**Fit**
- Cylinders, boxes, planes and every second vertex do not prove that nothing crosses.
- The corners of a book that the picture draws too large turn it into profile; cues without scale alone let it turn 90 degrees, so start near the right answer.
- The visible point of the wrist may be the edge of the bracer; the end of a wand may be hidden in the fist.
- A list of errors that changes its length breaks `least_squares`: keep it full, with zeros.
- A start taken from a bad fit carries its fault on (a forearm with a twist of -93 degrees left the arm horizontal). A limb that makes trouble starts from rest.
- Change the scale of an item only after its direction fits and **all** its edges come out smaller. Never use scale against a wrong direction.

**Body and clothes**
- Look at the pose from the side: the front does not show a lean. Correct the spine while head and collarbones keep their direction in the world.
- A rigid shoulder pad cannot bend with the arm: one weight for the whole pad, three quarters collarbone and one quarter upper arm.
- The clothes stand in the rig as they stood in the accepted assembly (skill [character-assembly](../character-assembly/SKILL.md)). They are never bent to help a pose. Card [coverage-multipose-widened-tunic](../../../Docs/Lessons/coverage-multipose-widened-tunic.md).
- An item follows its bone: store it relative to the bone. Stored in the world, a changed spine left a wand 11 cm outside the hand.
