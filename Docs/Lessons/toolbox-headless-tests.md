<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "toolbox-headless-tests",
 "title": "Tools and tests never show a window: headless by default, a hidden test mode, pixel captures marked as pending",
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
   "scope": "the test asserts that no window is visible and that the foreground window is not its own"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# Tools and tests never show a window: headless by default, a hidden test mode, pixel captures marked as pending

**Symptom.** Test runs opened windows on the desktop of the person who was working on the machine. A window placed "off screen" still took the focus.

**Cause.** The program opened its window when started without arguments, and the tests moved windows away instead of never showing them.

**Fix.** Without arguments a tool prints its usage and ends with 0; a window opens only on an explicit command. The test mode never shows or activates a window and refuses dialogs. A picture that a hidden window cannot give is recorded as pending, not faked. No test and no agent moves the mouse, the keyboard or the focus of the machine.

**Check.** An assertion in the test itself: no visible window, and the foreground is not the tool.
