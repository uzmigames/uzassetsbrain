<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-seated-figure-against-the-seat-surface",
 "title": "Seat a rider by the surfaces of leg and saddle, in every clip, and time getting on and off for the game",
 "stages": [
  "rig",
  "engine"
 ],
 "archetypes": [
  "humanoid",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "thigh, calf and foot under the outside of saddle and coat, strap and stirrup in the leg, in the frame of the saddle, every fifth frame of every clip; above 3 mm is looked at"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "film of the game from the side: from the key to the seat and from the key to the ground"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# Seat a rider by the surfaces of leg and saddle, in every clip, and time getting on and off for the game

**Symptom.** The saddle went through the leg of the rider, although the seat had passed its check. Getting on and off took 2.4 seconds and felt bad.

**Cause.** The seat was judged by bones: hip, knee and ankle lay right, and the surfaces showed 5 cm of saddle and strap inside the calf. A seat that is right on the standing animal cuts again when the leg gets longer (jump) or the saddle leans (turn). Getting off was getting on played backwards.

**Fix.**
- Measure surface against surface, seen from the saddle, in every clip. The numbers of the seat belong to the saddle, one row for each.
- In every frame the knee opens only as far as the calf needs. With hip and foot fixed it can only turn about their line, which gives nothing near the ankle; there the foot pushes strap and stirrup out.
- Getting off has keys of its own. In the game control comes back at the mark where the rider sits or lands, not at the end of the clip, and the clip starts on the key: the way from his real place to that of the clip is taken inside its first quarter of a second.
- An arm that flips in one frame passes close to the shoulder with its hand: move the path of the hand, not the elbow.

**Before it goes live.** Count the tracks of every clip against the bones of the straps: a clip that was solved again lacked the two things that hang free, because they have a step of their own, and the whole animal refused that saddle.

**Limit.** Animal, rider and straps are one set: a new clip of one with the old of another looks broken, so they go live together, and no program may be reading the live files during the exchange. A setting that is looked up by the name of a folder is lost without a word when the folder is copied under another name; print the setting in use at the start of a run.

## The leg that goes over the seat (getting on and off)

**Symptom.** Three rounds were passed and the owner still called the leg bad: thrown straight back and up like a kick, the foot at the height of the head.

**Why it passed.** It was judged on a small sheet at the distance of the game, from one side, with nothing real beside it. The numbers did not help either: they were read every fifth frame, and 5 to 8 cm of saddle in the thigh was put down as "not seen at this distance".

**Cause.** The foot had a path and the knee followed by inverse kinematics. To clear the back of the saddle the path was made higher, and a leg whose foot is pulled up and away gets straight. Raising the foot was the fault, not the cure.

**Fix.**
- Between the two contacts the leg is given by directions from the hip (thigh, then shin), not by a target for the foot. Order: the hip opens and the pelvis tips over the standing leg, the thigh rises to the side just over the back of the saddle, the knee is folded 80 to 90 degrees while it passes, the shin follows behind it, then the thigh comes down in front and the shin hangs.
- Inverse kinematics comes back only for the last frames before the foot has its place; the change between the two is eased over 7 to 11 frames.
- The standing leg is nearly straight while the other is in the air; a bent one lowers the hip and the thigh cuts the saddle.
- Getting off needs the pelvis to rise a little before the leg moves, or the thigh is still in the seat.

**Check.**
- One close picture of each contact moment (push, knee over the back of the saddle, foot over the croup, foot to the stirrup), from behind at an angle and from the far side, with the old one above and a film of a real rider below. Then one strip with every frame of the swing.
- Surface against surface in every frame, at most 5 mm; no joint turns more than 25 degrees in a frame.
- When two rows of a comparison look the same, first suspect the tool: worker processes had loaded the keys again from the disk and drew the new ones twice.
- One path does not clear every seat. A saddle with bags and a roll behind it is wider and higher; it needs a clip of its own, further out from the animal, not a higher foot for everybody.

## The foot into the stirrup, the hands on the saddle

**Symptom.** While the free foot looked for its stirrup the knee went up to the armpit, and the twist bone of the thigh turned 133 degrees in one frame. On two saddles the hands hung centimetres in the air from the first push to the seat.

**Cause.** The foot was sent into the stirrup before the hip stood above it. From there the leg can only reach it folded up to the chest, and close to 150 degrees of swing the twist of the thigh flips. The places of the hands were those of another saddle.

**Fix.**
- The foot goes into the stirrup only when the hip is above it: first the pelvis comes over the seat and the leg hangs, then the foot turns in. A knee led a little outwards keeps the calf out of strap and stirrup of a wide saddle.
- Places for the hands belong to the saddle, one row for each: front hand from the push, back hand, back hand after the leg is over, front hand while standing on the ground. They are written down on the standing animal and carried along with the saddle; taken on the first frame of a walking one they are off by the sway of the walk.
- A hand that falls short is measured in reach first. At full length of the arm take a nearer hold for these frames; do not pull the trunk, which carries the legs that were already right.

**Check.** Skin of the palm to the surface of the saddle, every second frame while he should hold: under 3 cm. One close picture for each hold and saddle.

## A rider without a saddle

**Symptom.** On an animal without a saddle thighs and shins lay 13 to 16 cm inside its flank, with the bones up to 9 cm inside, and the knees were nearly straight.

**Cause.** Without irons the foot had a place written down for the average animal, and the knee a fixed angle: the leg went where the saddle would have pushed it out. The check misled as well: it measured level, out to the widest point of the body, and gave 15 to 17 cm to a leg that lay under the belly line and to one that was inside alike.

**Fix.**
- Find the place of the hanging foot on the skin of the animal: try places of the ankle and angles of the knee, take the one where thigh and shin, with the thickness of the limb, touch the skin along their whole length. Do it for the animal at rest and for the back at its highest in the gallop.
- Measure the depth square to the skin, with a sign (inside, outside), at several points along thigh and shin, in frames of every gait.

**Check.** Skin of the leg between 2 cm off and 1 cm in the flank at stand, walk, trot, canter and gallop, the bones outside; knees at 120 to 140 degrees. Seen on two animals of different width.
