<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-a-clip-is-judged-in-the-running-map",
 "title": "Whether a clip moves a creature in the engine is judged in the running map, not in the editor's own world",
 "stages": [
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
   "scope": "three clips that differ (a fast gait, a slow one, an attack) played in the running map: every bone at four moments within 5 mm of the build, and at least one bone 5 cm from the rest"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-27"
}
LESSON_JSON_END -->
# Whether a clip moves a creature in the engine is judged in the running map, not in the editor's own world

**Symptom.** A creature of several parts, photographed by script in an editor without a window: the standing clip was right in every picture, the gallop showed the rest pose. The component said that it held the gallop at the right second; the bones stood 79.6 cm off, exactly at rest. Four ways of setting the pose changed nothing, and it looked as if the clip was broken.

**Cause.** The picture, not the clip. In the editor's own world, off screen, the component does not go on by itself; it showed the clip that its Blueprint starts with, or the rest, whatever clip was set on it. The keys, the import and the skeleton were right: in the running map the same clip on the same mesh stood within a millimetre of the build.

**Fix.** Measure and photograph in the running map (`editor_request_begin_play`, then the actors of the game world): `play_animation`, speed 0 and `set_position` hold a second for a picture; the player's view goes to a camera, `HighResShot` writes the file, and the player's own body (a grey ball) is taken out. Taking it out gives the view back to a camera of the map, so first the body goes, then `auto_manage_active_camera_target` off, then the view is set. No trick with the mesh or the parts is needed there, and the picture of the standing creature stays the same.

**Check.** Let each clip run, read all bones and the second in the same frame, and compare with the build at that second. Between two frames of the clip turn each bone against its parent; a straight line between two places cuts the corner by up to centimetres on a fast leg. Ask too that some bone is far from the rest: a creature that stands still also agrees with a clip that stands still. For a picture ask also where the eye of the player stands and whether the mesh was drawn: a picture of the empty floor ended without an error, and one from the wrong camera looked right.
