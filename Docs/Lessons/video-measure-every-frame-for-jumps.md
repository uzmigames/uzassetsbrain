<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "video-measure-every-frame-for-jumps",
 "title": "A rendered film is measured frame by frame: jumps of a creature, steps of light, and the colours of the mp4 against the frames",
 "stages": [
  "engine",
  "render"
 ],
 "archetypes": [
  "environment"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "every frame against the one before, in blocks; mean brightness against its neighbours; three frames of the mp4 against the PNGs"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# A rendered film is measured frame by frame: jumps of a creature, steps of light, and the colours of the mp4 against the frames

**Symptom.** A tour video of a level (11,925 frames, one take) looked right on contact sheets with one picture a second. Three faults were only seen by measuring: a creature jumped at the start of its roar and again every 64 frames; the light stepped up three times, by up to 7 % in one frame; the dark tones of the mp4 were 1.5 to 2 levels too low.

**Cause.** Each fault lasts one frame or is a small step in value, so a picture a second cannot show it.

**Fix.**
1. **Jump.** `start_frame_offset` of an animation section in Sequencer cuts the start of *every* loop, not only of the first, so a 4 s idle became a loop of 1.07 s that does not close. To make a loop end on a given frame, start its section whole loops earlier, before the first frame of the film, and leave the offset at zero.
2. **Light.** The lamp that flies with the lens went through the stone of an arch and came out of it at once. Find the step (the mean brightness leaves the trend of its neighbours) and lift the 10 frames before it. Easing over 30 frames made a hump, because the lamp had been dimming for only about 10.
3. **Dark tones.** Left to itself, ffmpeg converts the picture for `overlay` in its own way. Convert once, explicitly, to BT.709 before the first overlay and tag the file, then compare frames of the mp4 with the PNGs.

**One of the tool.** With twenty title cards as `-loop 1` inputs, ffmpeg stopped for good at 14 s, with no error and no more reading. Give each card as one picture and repeat it inside the graph (`loop=...:size=1`); an encode whose read counter stands still is stopped, not waited for.

**Check.** A change measured over the whole picture misses a creature that fills a tenth of it: compare in blocks (16 by 9), and prove the check on a fault that is already known before trusting its silence.
