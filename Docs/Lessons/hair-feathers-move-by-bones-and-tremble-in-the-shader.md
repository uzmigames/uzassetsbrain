<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-feathers-move-by-bones-and-tremble-in-the-shader",
 "title": "Feathers: bones for the large movement, the shader for the trembling of each feather, with its data written when the feather is made",
 "stages": ["low_uv", "rig", "animation"],
 "archetypes": [],
 "cause": "hypothesis",
 "fix": "pending",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "one sheet of feathers in the viewer, still, in light wind and at full speed, with its shadow, before the whole animal"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# Feathers: bones for the large movement, the shader for the trembling of each feather

**State.** Decided for the first flying mount, the movement itself not seen yet. When it has been accepted, the values go in here.

**Symptom.** A feathered animal with moving wings and stiff feathers looks like painted wood; a bone for every feather is thousands of bones and no clip can be written for them.

**Cause.** Two kinds of movement are asked of one tool. Beat, fold and the fan of the flight feathers are large and belong to the clip; the trembling in the air is small, different for every feather and depends on the speed.

**Fix.**
- **Bones:** shoulder, elbow, wrist, the flight feathers in groups, tail. No flutter in the clips.
- **Shader, after the bones:** every feather bends along its normal by `w * x * x * strength`, in time by `sin(t * f + 6.28 * z + place along the wing)`. Strength and `f` come from speed and beat; nearly nothing at rest.
- **Four numbers per vertex,** 0 to 1, 8 bits each, in an attribute of their own (`_FEATHER` in a GLB; as `COLOR_0` they would tint the model): x root 0 to tip 1; y across, 0.5 at the shaft; z the seed of the feather; w how far it may move. All 0 on what is no feather. Seeds have only 256 values, so neighbours get some far apart.
- **They are written when the plates are made,** on every level of detail. Afterwards nobody knows which corner was the root.
- Only place, normal, these numbers, time, wind and speed go into the formula, no texture and no neighbour: so it can run once where the bones are applied, and picture and shadow share the result. Motion vectors run it again with the time of the frame before.
- **The high of a flyer comes with wings spread and tail straight,** together with the points of shoulder, elbow, wrist, tip and the axes of the joints.

**Check.** The low is refused when a feather has no numbers or a level has lost them. Then one sheet of feathers in motion, with its shadow, before the whole.
