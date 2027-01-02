<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-one-closed-wrap-is-nearer-in-millimetres-and-worse-to-the-eye",
 "title": "One closed wrap over a whole high is nearer in millimetres and worse to the eye: teeth, claws and fins stay bodies of their own",
 "stages": ["low_uv"],
 "archetypes": ["serpent"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "the new low beside the best one so far, same count, same places: head, teeth, fins, scales; a smaller distance does not pass it"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 2,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-02"
}
LESSON_JSON_END -->
# One closed wrap over a whole high is nearer in millimetres and worse to the eye: teeth, claws and fins stay bodies of their own

**Symptom.** The high of a sea serpent, 21 million triangles in 25 parts, was wrapped in one closed skin and reduced to 156,000 triangles in about 4 minutes. By numbers it beat the low built by hand of parts (159,940 triangles): mean distance from the outside of the high .21 mm against 1.38, a better outline from all four sides, fewer folds. Side by side it was worse: small front teeth torn, teeth melted into the gum, soft eyelids, creases and dark pits in half-kept scales, ragged rays where the fin meets the skin.

**Cause.**
1. The reduction spends triangles where the surface bends, so the scales got them and the head did not. The other low gave 34,310 to half a skull alone.
2. A wrap joins what stands close together: a tooth and its gum become one surface.
3. The distance rewards half-kept scales. In the better low they were left to the normal map on purpose, and that raises the distance.

**Fix.** Not one way for everything, but one for each kind of part. The skin is built (command below); the way by kind of part is proposed, not tried as a whole:

| Part | Way |
|---|---|
| trunk, head, gum, bones of a fin | wrapped together into one closed skin |
| scales, belly plates, small feathers | lift the skin a little, are calmed, and go into the normal map |
| teeth, claws, eyes, whiskers, spines | closed bodies of their own, each reduced by itself, the foot sunk into the skin |
| skin of a fin, large feathers | thin closed bodies, both sides with the same cuts |
| hair and feathers in number | strips with alpha |

**Check.** Distance and outline are measured, but they only refuse, they never accept. A low is accepted beside the best one so far, at the same count and from the same places.

**Limit.** Seen on one creature. No UV and no bake were made from the wrapped low.

**What the skin command is good for** (`skin.wrap --cell 5 --mirror x`, then `mesh.reduce`): one closed mesh of even triangles round many parts that lie in and over each other. What is hidden leaves nothing, a slit under a cell closes, a thin sheet stays whole, both halves are exact images. On 25 parts of 21.1 million triangles: one body of 2.4 million, no open edge, 13 s, 1.9 GB.

**What tears with it:** teeth of one or two cells at the root, small cones and claws, lids, rims of small scales. They stay bodies of their own beside the skin, or want a smaller cell. In a crease the skin lies up to about two cells off (9.6 mm at most). No regions or edge loops come with it.

**Its check:** the command fails (exit 2) when the skin lies on the back of an old surface over more than one cell, or a mirrored half has surface without a partner. The tool's page: `docs/wrap.md` of the sculpting project.
