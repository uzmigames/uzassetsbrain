<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-cape-in-fast-clips-is-carried-by-the-body",
 "title": "A solved cape flies over the head in a strike and balloons in a run: part of the movement of the body has to carry it, inside every small step",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "one strip per clip of the whole figure from the side, the back and three quarters, the strike and the run first"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "length of the panel against rest within 5 %, depth in the layers below, and the step over the seam of a loop beside the largest step inside the clip"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->

# A solved cape flies over the head in a strike and balloons in a run: part of the movement of the body has to carry it, inside every small step

**Symptom.** Idle and walk were good. In a strike from overhead the panel was thrown over the head, in the run it curled up to the shoulders.

**Cause.** The cloth was solved in the world, with air that stands still. When the body moves fast, the damping against that air works as a strong wind.

**Fix.** One number for each clip, the share of the movement of the chest that carries the cloth; the rest swings it. Run 0.5, strike 0.75, riding at a walk and a gallop 0.4, slow clips 0.

**The trap.** The share was first given once, at the start of a frame. The cloth then ran ahead of the surfaces it collides with, was pushed out, and the balloon stayed. It has to be given in equal parts inside the small steps, in which those surfaces move too.

**Check.** Strips of the whole figure first, then the numbers. Afterwards the panel kept its length within 4 % in all eight clips.

**Limit.** The number is set by eye for each clip. An engine that solves the chains itself needs its own setting for this; that was not run here.
