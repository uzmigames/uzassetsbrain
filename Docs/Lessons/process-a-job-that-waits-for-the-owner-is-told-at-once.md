<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "process-a-job-that-waits-for-the-owner-is-told-at-once",
 "title": "A job that waits because the owner uses the computer looks like a slow job: say it at once and show the cheap state first",
 "stages": [
  "process",
  "painting"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the queue of the graphics card is read when a step shows nothing new for three minutes: who holds it, who waits, and whether it waits for a program in front"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->
# A job that waits because the owner uses the computer looks like a slow job: say it at once and show the cheap state first

**Symptom.** The owner sat in front of the viewer waiting for the first colour of a model and asked three times in half an hour why nothing came. The bake had not begun.

**Cause.** Long jobs on the graphics card give way while the owner has a 3D program in front. The program in front was the viewer, opened to watch that very job. Nobody was told; the line "now the owner, who works in ..." stood only in a log. Small picture jobs of other agents went first as well.

**Fix.**
1. The yes to run beside the open viewer is asked before the first long job of a piece that the owner is watching, for that piece alone.
2. The base tones of all materials come first and go onto the model at once; they need no long bake. Masks that need one follow.
3. The job of the piece that the owner is waiting for goes to the front of the queue.

Seen: with the yes the bake began at once; the base tones, which do not need it, were on the model in the viewer three minutes later.

**Check.** Nothing new to look at for three minutes: read the queue, not the log of the job.
