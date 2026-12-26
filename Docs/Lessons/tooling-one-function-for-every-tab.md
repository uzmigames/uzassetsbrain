<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-one-function-for-every-tab",
 "title": "A function of the viewer that is made for one kind of entry is missing in the others: one common code, looked at in every tab",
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
   "scope": "test_live.test_a_player_goes_the_same_way_as_a_creature and test_portal_model: a player's live row comes from the function of the creatures"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "a new function of the viewer: one entry of every tab opened, and a file changed under each while the window is open"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# A function of the viewer that is made for one kind of entry is missing in the others: one common code, looked at in every tab

**Symptom.** Creatures had a row with the newest state, its time and its own picture; players had a trial entry with a long label and the picture of the concept. An open window did not notice a change of a player at all.

**Cause.** The players were put into the list by a function of their own, written when they had only concepts. Everything made for the creatures afterwards was never carried over. The window watched the folders of creatures and maps only, and that stood in the manual as a remark instead of being cured.

**Fix.** A model of a player has the same folder, the same two notes and the same live row as a creature, made by the same functions; the special way was deleted. The folder of the players goes into the watched ones with the next build of the viewer.

**Check.** The tests named above, and by eye: a new function is not done until it was seen in every tab.

**Limit.** The watching by the open window was not yet seen when this was written.
