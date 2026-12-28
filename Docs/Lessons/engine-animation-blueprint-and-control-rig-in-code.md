<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-animation-blueprint-and-control-rig-in-code",
 "title": "Animation Blueprint and modular Control Rig written from Python: what Unreal 5.9 refuses, and how to prove the result moves",
 "stages": [
  "engine",
  "rig"
 ],
 "archetypes": [
  "winged_biped",
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "Control Rig: turn every control and count the bones that move, with the rest error at 0; Animation Blueprint: a headless run that reaches every state"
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
# Animation Blueprint and modular Control Rig written from Python: what Unreal 5.9 refuses, and how to prove the result moves

**Symptom.** The graph text was refused, or compiled with plain blends where inertial ones were asked for. The Control Rig compiled without an error and half of its controls moved nothing.

**Cause.**
- The graph text of the Unreal 5.9 tools knows only `CrossfadeDuration` and `PriorityOrder` on a transition, and an `elif` or `else` only as the last form of its `if`.
- A primary connector of a rig module takes a socket on the bone, never the bone itself, and a module follows its parent only through its `Parent Control`. A missing link is not a compile error.
- `AnimalSpine` flattens a spine that is not level, and `Shoulder` moved no bone.

**Fix.** Write the blend kind on the transition nodes in Python after the graph; nest the `elif`. Sockets on the parent bones, parent controls set in a second pass after all modules exist, plain chains for an inclined spine. Code: `Pipeline/engine/ue_animbp.py`, `animbp_graph.py`, `ue_creature_control_rig.py`.

**Check.** Compiling proves nothing. Turn each control and count the bones that move; at rest the rig must return the pose with no error. Then a headless editor runs the character through idle, locomotion and death and writes down the states it passes.

**The headless run.** `-ExecCmds="py <script>"` with a path without spaces; `-ExecutePythonScript` closes the editor as soon as the script returns, before a session can play. A flying character placed in the air falls while the session starts: put it back in the air after it has begun to fly, or its "death in the air" is a death on the ground.

## An anim getter is refused in the event graph (5.9)
- **Symptom:** "`AnimGetter|GetCurrentStateName@Main` cannot be placed in graph EventGraph", although the documentation of the text form names the event graph. A dry run of the text does not see it.
- **Cause:** the plain Blueprint writer does not place these nodes there, compiled machine or not; the writer for animation blueprints takes no `event`.
- **Fix:** open. Plan the graph so that only transition rules ask for the state or the time of a player.
- **Check:** before a graph is designed, write one node of each kind into an empty blueprint in the editor.
