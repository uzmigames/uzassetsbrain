<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-falls-are-baked-physics",
 "title": "A keyed dead body stays stiff: author the blow, simulate the fall, bake it into the clip",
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
   "scope": "measure()/judge(): physics report of the clip (joint gap, speed at the end), seam_step_m <= 4 % of the height"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "fall_quality.measure()/judge(): trunk bend, joint reversals, rebound, time to rest, energy"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "the last pose from above: limbs half bent, chains lying, nothing held in the air"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "strip of a hoofed animal's death, bare and with its tack: no frame in which it sits on its rump with straight forelegs; skin at most 2 cm in the ground"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# A keyed dead body stays stiff: author the blow, simulate the fall, bake it into the clip

**Symptom.** Four hand-keyed deaths in a row were rejected: the creature stayed stiff on the ground.

**Cause.** Keys hold a pose. A dead body gives way joint by joint and every part stops where the ground stops it; no set of keys says that.

**Fix.** Author the clip up to the blow, then simulate trunk and legs as rigid bodies (`Pipeline/rig/limp_body.py`) and write the result back as the turns of the bones (`let_go`). Mass, inertia and contact points come from the mesh; the muscles are springs toward the authored pose that fade bone by bone. The blow of a knockdown is a speed and a spin of the whole body, and the slide becomes the travel of the clip.

## A first solver can make rubber

**Symptom.** The baked falls looked like a rubber toy.

**Causes, measured on seven falls each of a quadruped with chains on its back and of a winged biped:**

| Suspect | Verdict | Number |
|---|---|---|
| Trunk limits too wide | confirmed | chest against pelvis bent 20 to 68 deg after the impact |
| Masses compressed (`mass ** 0.45`) | confirmed | quadruped, head and limbs over trunk 1.99; from the mesh 0.97 |
| Muscles and slack without the right damping | confirmed | 1.5 to 26 joint reversals over 3 deg per joint; a slack pull of 0.9 Hz is as strong as the weight |
| Joints pulled together afterwards | confirmed, was not on the list | bones came apart by up to 40 mm |
| Depenetration turned into upward speed | minor | energy won after the impact at most 3 % of the fall, one clip 12 % |

**What replaced it.** Reduced coordinates: the unknowns are the speed of the pelvis and one turn per joint, so a joint cannot open and the masses need no compression. One implicit step holds all forces; muscle and slack are critically damped against everything that hangs on the joint; dry friction is a share of the weight on the joint; ground, limbs and joint limits are inequalities on the speeds, they stop and never throw back. Volumes are counted from filled cells of the mesh; an open sheet (a wing skin) weighs nothing.

| Worst of the seven falls, before -> after | Quadruped | Winged biped |
|---|---|---|
| Trunk bend, deg | 67.8 -> 27.7 | 61.4 -> 14.9 |
| Reversals over 3 deg per joint | 25.8 -> 3.9 | 22.2 -> 1.4 |
| Upward speed after contact, m/s | 1.42 -> 0.75 | 1.19 -> 0.97 |
| Impact to rest, s | 2.4 -> 1.6 | 1.9 -> 1.7 |
| Joint gap, mm | 39.8 -> 0 | 5.4 -> 0 |

**What the numbers did not show.** With a rigid trunk the winged biped passed every measure and still looked wrong: it stopped on its knees with the rump up and the tail and neck standing in hoops. Three things cured it, none of them stiffness: the hock folds with the knee (the tendons of a hind leg, `Body.tendons`); everything but the trunk has a third of the ground's friction (`grip`), because a limb that sticks where it lands is a strut; and the blow turns the chest up a little instead of down. Try such changes as a grid of blows and read the height of pelvis and tail at the end, then look.

**A stretch figure needs its skin.** The p99 stretch of all trunk edges hardly moved because most of them carry limb weights (the pose of shoulder and hip: 38 to 52 % on the first sample of the fall). On skin that hangs on trunk bones only it is the useful number: 44 to 74 % before, 10 to 32 % after.

**Legs inside the body need a measure of their own.** The new solver passed `fall_quality` and still put a foreleg 15.0 cm into the rib cage. Measure it at every frame of the clip, not at its contacts. What brought five deaths to 1.15 cm at most, on a dry run: the radius of a trunk bone is the 90th percentile of the distance of its skin, a knee folds 70 degrees at most (beyond that the calf is inside the haunch), and a thrown leg is turned out of the body. Not solved: standing up from a knockdown, the hind leg still went 4.5 cm in.

## A heavy hoofed animal that dies standing

**Symptom.** Two keyed deaths of a riding animal failed the same way: it sat down on its rump like a dog with straight forelegs, then lay on its belly like a sphinx. The second rolled onto the side afterwards, with a hind leg 7 to 9 cm in the ground.

**Cause.** Sitting, lying and rolling were keyed as one pose after the other. A dying animal does not sit: the forelegs give way first and trunk, hindquarters and roll follow in one movement.

**What worked, with the solver above:**

- Only the blow (a short jerk of head and neck) and three quick catching steps are keyed, with the trunk already leaning to the side it will fall to and the knees already giving. The simulation starts a few frames after the last hoof is down.
- The muscles fade in an order: forelegs at once, hindquarters a few frames later, neck last. That order alone gives knees, breast, side, head. One weak kick comes after the body lies.
- The back of a hoofed animal is stiff: 2 to 7 degrees per joint. With the limits of a beast of prey it folds in the middle.
- The legs meet the barrel, not the line of the spine above it: the capsules of the trunk run through the middle of its skin, with the radius of the ribs.
- The ears take no part when the body is lifted out of the ground; one ear 4 cm deep raised the whole animal. They are laid flat afterwards.
- What it wears is something it falls on. A few contact points of the saddle on the trunk brought the saddle from 8.3 to 3.1 cm in the ground. The clip then lies a little high without the saddle.
- What hangs plumb while it stands (stirrups, bags) must not hang plumb through a lying body: fade it to its place at rest during the roll. A stirrup had jumped 60 cm in one frame.
- The tail lies on half the thickness of its hair, not on its bones.
- The mouth opens 1.5 to 4 degrees. A wide mouth makes a roar of a death and shows what is missing inside.

**Limit of this part.** Seen on one animal, one fall, to one side. The reference was film of animals put under anaesthesia (standing to flat on the side in 2 to 3 s), not of animals that were hit.

**Trap at the seam.** Any pose fix that loops until the pose is clean (`clear_head`) has no effect on simulated samples, repeats, and dumps the sum on the first free sample: the mouth jumped 34 cm at the seam. Leave the simulated span out of every pose fix and let what follows set in from zero.

**Check.** `seam_step_m` in `measure`; `fall_quality.judge`; the tests assert the speed at the end of `death`, the limits, the tendons and the masses. Then the frames, from the side and three quarter.

**Limit.** The solver covers trunk and legs of animals with four or two legs. A limp chain needs its own model ([animation-limp-chain-is-a-rope](animation-limp-chain-is-a-rope.md)).
