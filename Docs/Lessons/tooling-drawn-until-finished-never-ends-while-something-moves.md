<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-drawn-until-finished-never-ends-while-something-moves",
 "title": "A loop that draws until the picture is finished never ends while a clip plays",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the picture, the strip and the large photo are asked from a hidden window of its own while a clip plays, in every kind of light, and each answers within seconds"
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
# A loop that draws until the picture is finished never ends while a clip plays

**Symptom.** The assistant inside a viewer asked for a picture of the open model; the window stood still for good and had to be ended from outside. Without a clip, or in another light, the same request worked.

**Cause.** The picture for a file was made by `do draw(); while (unfinished());`. In the portrait light a still picture gathers lamps and samples over many draws; while something moves it takes one short draw each time and calls itself unfinished, because it waits for the movement to end. The movement is steered by the same thread that stands in the loop, so it never ends.

**Fix.** One function for every picture that goes to a file: it takes the scene as standing still for as long as it draws, and puts the state back afterwards. The three places with a loop of their own call it.

Seen: the old program gave no answer, the new one answered in 0.5 s for a picture and 1 s for a strip, in the same scene with the same clip playing.

**Check.** Look for every `while (unfinished())`. Ask the program for a picture through its commands from a script, in a hidden window of its own, with a clip playing and a time limit on the answer.

**Does not hold** for a loop whose end another thread brings about; there a time limit is enough.
