<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-ridden-mount-follows-the-code",
 "title": "A body that is steered is moved by the code and dressed by the clips; the controls are judged by numbers of response before anyone plays",
 "stages": [
  "rig",
  "engine"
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
   "scope": "scripted keys: time from the key to the first reaction, to each speed, to the stop, to 90 and 180 degrees, to the hooves off the ground, against the targets"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "largest turn of a joint per frame during a change against the largest inside the clips (at most twice), shortest stay of a loop, every ride also mirrored"
  },
  {
   "check": "visual",
   "cost": "medium",
   "scope": "consecutive frames of straight into the turn at the run, release, and one side to the other, from behind"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 0,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# A body that is steered is moved by the code and dressed by the clips; the controls are judged by numbers of response before anyone plays

**Symptom.** A ridden horse with good clips was called too slow and hard to control. Pressed to the side at the run it changed abruptly into another animation, on some turns into a wrong one.

**Cause of the slowness.** The clips moved the horse. Every start, stop and change of gait was a passage clip that had to be played to its end, a command waited for the right foot, and the turn rate was that of the turn clips. Each clip had passed its own measure; nobody had measured the time from the key to the effect.

**Cause of the abrupt change.** A turn clip leans the whole body by 15 to 19 degrees and exists only for the lead of its own side. On the other lead the program showed nothing, then cut to a clip that changes the lead and from there to another loop. Straight, half turn, full turn and change of lead were separate states with separate thresholds. A second fault lay under it: a layer that begins at weight 0 has no pose to hand over from, so it came in without a blend.

**Fix.**
- The code owns speed, direction and turn, with an acceleration, a brake and a turn rate for each gait. The travel answers in the same frame. The clips are chosen by the real speed and their rate is fitted to it.
- Weight is shown by lean, neck and pitch, never by delay. The bend goes through the body in a wave: neck first, then the whole body, over about a quarter of a second.
- One phase for all gaits. A new loop starts at the phase of the old one.
- One continuous scale from full left through straight to full right, driven by the turn rate. The clip laid on it keeps the footfalls of the loop below, so the legs do not notice it.
- For the outer lead a clip is derived: the lean of the turn, the hooves solved back onto the footfalls of the straight loop. The lead changes only after a long turn and only in the moment of suspension.
- A loop that was chosen stays for a quarter of a second unless the player's command changes.

**Passages.** This does not take back `animation-passages-are-clips-not-blends`: that holds for a body that nobody steers. Under a player a passage is a short dressing that can be left at any moment.

**Check.** Set the targets in seconds and degrees a second first, run them with scripted keys, and only then let someone play. Every ride of the clip test runs to the right and mirrored to the left, and both must give the same numbers. Then look at every consecutive frame of the change from straight into the turn: it is the first thing a player tries.

**Four ways the measures lied (added after the second round).**
- One ride per side compares two beats of the stride, not two sides: right and left then differ although the clips are mirrored. Ride each side at several phases of the stride and compare the worst.
- A limit taken from the largest step in the clips hides a jump inside a clip. Legs solved frame by frame onto footfalls jump where a leg is nearly straight: solve the whole stride at once with a price on the change from frame to frame, and compare every joint of the made clip with the clip it comes from.
- The slide of a hoof is read at the skin of the sole while it stands. The bone above it rolls over the toe and reads several times too much.
- One set of rider clips on several saddles is measured on every saddle as the game shows it, not solved anew for each. What goes into the leg is moved on the saddle's side, and the stirrup is placed by the top face of its tread: treads are of different thickness.

**Two bodies, one release (added 2026-12-27).** A clip in which two bodies touch, such as getting on, is a pair: the clip of the rider and the clip of the mount, solved against each other.
- The mirrored rider clip on the unmirrored mount clip does not fit: bones, irons and lean are of the other side. The mount gets its own clip of that side first.
- The files of both go live in one step or not at all. The rider's file alone names clips that the live mount does not have, and the action breaks in the game although every measure passed in the trial.
- Up and down are filmed apart, on the side that is meant. A film of the way up from the right showed the way down on the left, and the clip for the right had only been measured. Read in the sheet which clip was played, not only that the picture is good.
