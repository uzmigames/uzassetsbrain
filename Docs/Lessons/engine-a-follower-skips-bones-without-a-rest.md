<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-follower-skips-bones-without-a-rest",
 "title": "A second body that follows is torn by twist bones that the shared skeleton keeps without a rest",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "print every bone of the follower that stands over 6 cm from where its parent puts it: only pelvis, spine and feet may"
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
# A second body that follows is torn by twist bones that the shared skeleton keeps without a rest

**Symptom.** A person of other make follows the armoured figure bone by bone (own rest * our rest inverted * our pose). With a slot bare, dark spikes run from the arms to the ground.

**Cause.** No clip and no worn part carries the twist bones of the arms, and the shared skeleton holds them without a rest: the engine reports them at the origin. The baked clips nailed them there (120 to 139 cm off), and without a track they fall back to the same place. The rest in the merged mesh is right, so a check of that rest finds nothing. The follower has skin on just those bones.

**Fix.** Twist bones do not lead: they go with the arm of the follower. A bone that the engine reports without a rest gets no track in the baked clips, and one that is not in the list of computed bones does not lead either.

**Check.** Log the distance first, guess after: one run named the six bones, two guesses before it had cured nothing. Then all slots bare, seen in walk and stand: no point leaves the body.

**Same skeleton, same kind of fault.** An import adds bones and never moves them: a bone that got another parent in a new pack keeps the old one in the engine. Tell its track on the parent that it has there.

**Beside it.** A map that exists cannot be deleted and made anew under its name by script: the save answers `false` and the old map stays, so that changes of light seem to do nothing. Empty it and fill it again; an unsaved map is a failure of the step.
