# Checks: coverage

Cuts are made on a derived copy only (`Pipeline/qa/covered_regions.py`).

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | body piercing the cloth and still visible after the shoulder pads, straps, belt and sash; new cut edges visible per pose | [coverage-multipose-widened-tunic](../Lessons/coverage-multipose-widened-tunic.md) |
| cheap | measure | minimum distance and points inside the shell, only as a diagnostic with a written scope | [fit-clearance-penetration-scope](../Lessons/fit-clearance-penetration-scope.md) |
| cheap | measure | the approved piece used in the assembly has the same sha256 as the baseline of the pieces index | [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md) |
| cheap | by eye | roots per square centimetre over the skin in flat colours before the first build, then from below and ahead: throat, jaw, armpits, inside of the legs | [hair-where-it-grows-is-chosen-by-place-not-by-the-name-of-the-part](../Lessons/hair-where-it-grows-is-chosen-by-place-not-by-the-name-of-the-part.md) |
| medium | by eye | body in pure green and clothing in grey, with red markers on visible cut edges, at rest and in each test pose: front, back, sides, three-quarters, top, and closes of the chest and armpits | [coverage-multipose-widened-tunic](../Lessons/coverage-multipose-widened-tunic.md) |
| medium | `render-board-ref-vs-render` | textured ref_match render from the reference camera of each pose and in the four rest views next to the reference | [coverage-multipose-widened-tunic](../Lessons/coverage-multipose-widened-tunic.md) |
| medium | `render-ref-view-crops` | front, back, both sides and three-quarters, plus closes of the contact; no piece visibly passing through another | [fit-clearance-penetration-scope](../Lessons/fit-clearance-penetration-scope.md) |
| medium | by eye | assembled copy compared with the baseline: transforms, shape keys, UV and painting equal; cuts only in the identified derivative | [fit-never-deform-cut-hidden](../Lessons/fit-never-deform-cut-hidden.md) |
