<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-test-hurries-a-thread-that-may-drop",
 "title": "A test failed only on a busy computer: it hurried a thread that is allowed to leave work out",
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
   "scope": "a test of a program with a thread of its own runs several times, four at once, before it counts as steady"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A test failed only on a busy computer: it hurried a thread that is allowed to leave work out

**Symptom.** The test of the film recorder passed alone five times of five and failed in the full run, each time at other pictures: a picture showed the colour of the one before it.

**Cause.** The recorder leaves a picture out when its encoding thread is late; that is meant so. The test sent two seconds of film in half a second, with a fixed pause of 4 ms between pictures. With other programs at work the thread did not get on in that pause.

**Fix.** The recorder says whether it has room for a picture (`room()`), and the test waits for that, not for a time. What the test holds the film against did not change.

**Check.** Run the single test twelve times, four at once: all passed. "It passed when I ran it again alone" is no cure, it only shows that the load matters.

**Limit.** The full run after it was not finished when this was written. The test no longer says how much the recorder leaves out under load.
