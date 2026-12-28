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
 "recurrences": 2,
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
- **Cause:** the node class allows itself only in the AnimGraph and in transition rules, never in an event graph; no way of writing it changes that. The plain function calls (state name or time left by number) are refused by the text writer too.
- **Fix:** let the graph itself say where it is. A Blueprint interface with one function `ReadState(Context, Node)`, both structures by reference, implemented by the animation blueprint and written thread safe; it is set as "On Update" (`update_function`) of the
  players inside the states and copies the state of the tagged machine into a variable. The event graph reads the variable, and the clock of a player through its tag (`AnimNodeReference|<Tag>`, `ConvertToBlendSpacePlayerPure`, `GetAccumulatedTime`, 0 to 1 for a blend space). Tags and bindings are set in Python; the text form has no word for them.
  Bind the players, not the machine: they are updated after the machine has changed its state, so the variable is not a picture late.
- **Check:** before a graph is designed, write one node of each kind into an empty blueprint in the editor.

## A test in the running map passed with an empty list (5.9)
- **Symptom:** the play in the map reported no failure, and the attacks had never been played.
- **Cause:** `EditorAssetLibrary.list_assets` returns nothing while the map is playing, so the loop over the montages had no turn.
- **Fix:** ask the asset registry for the list.
- **Check:** every test writes how many things it tried, and none is a failure.

## A module of the Control Rig that does nothing (5.9)
- **Symptom:** a module of one's own, last in the modular rig, builds without an error and moves nothing.
- **Cause:** two were found, and curing both was not enough: a module taken out of the plan stays in the asset until it is deleted by name; a module whose own connector is not connected is skipped, which is one warning in the log and no error.
- **Fix:** open. Delete the old modules, connect the module's root, then see in a small test if it moves a bone at all.
- **Check:** before a rule is written into a module, one plain Set Transform in it, on the rig loaded and not saved: minutes, where the whole build takes most of an hour. Turn the control, not the bone: the solve writes the bone again.
- **Cause, most likely (5.9):** a module reaches a bone only through a connector of its own, and a new connector exists only after a full `compile_blueprint`, not after `recompile_vm`. A module asset that exists is kept by the build: after a change of the function that writes it, delete the asset first. The working way here was one constraint inside a module that already drives the limb.
- **Check:** turn the control on the rig that is loaded and not saved, 1 to 2 minutes, before a build of 18 to 50 minutes.
