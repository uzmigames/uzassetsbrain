<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "animation-thick-tentacles-fall-in-joint-angles",
 "title": "Thick tentacles that grow out of a body go limp as chains of joint angles, not as points held by distances",
 "stages": [
  "rig"
 ],
 "archetypes": [],
 "cause": "probable",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "death clip: turn of a joint per frame, lowest point of every tentacle over the ground, distance of tentacle to tentacle on the real mesh"},
  {"check": "visual", "cost": "cheap", "scope": "strip of the fall from two sides: no whip as it lands, no tentacle left standing in the air"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# Thick tentacles that grow out of a body go limp as chains of joint angles, not as points held by distances

**Symptom.** A round body with ten tentacles falls dead. As points with fixed distances the tentacles whipped (120 degrees in one frame); damped more, they stayed up in the air.

**Cause.** Probably the stiffness: with points, bend and the hold at the root are corrections applied after each step, so they are either too weak or lock the chain. How stiff the flesh is cannot be set directly.

**Fix.** Each joint has an angle and a speed of its own; weight, muscle, a bend limit and the contacts are forces on it, solved in 60 small steps a frame. What mattered:
1. the muscle fades within .3 to .8 s, at a different moment for each tentacle, and a little stiffness stays;
2. contacts with ground, body and the other tentacles push softly; the body is taken with averaged normals and without the inside of the mouth;
3. neighbours get a small sideways lean each to its own side, otherwise they fall on one heap and pass through each other.

After it: 35 degrees a frame at the most, nothing under the ground, one touch of two tentacles in passing.

**Not the same case.** Thin chains that lie on a back are ropes: [animation-limp-chain-is-a-rope](animation-limp-chain-is-a-rope.md).

**Check.** The numbers and the strip in the head of this card. Distances from capsules are too strict where flesh is squeezed; the last word is the real mesh.
