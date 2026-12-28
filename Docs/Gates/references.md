# Checks: references

The package is checked by `run.py references` (`Pipeline/production/run.py`). The order of the views is in `.claude/skills/reference-package/SKILL.md`.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | the table of heights and girths in Docs/Near-Human-Guide.md, section 4, on the bare clay | [body-legs-and-hands-before-uv](../Lessons/body-legs-and-hands-before-uv.md) |
| cheap | by eye | clay beside photographs of real legs and hands from the same sides, point by point of the look list | [body-legs-and-hands-before-uv](../Lessons/body-legs-and-hands-before-uv.md) |
| cheap | `production-run` | run.py references: the package of pictures and the contract are registered before the first 3D stage | [production-run-current-stage-before-prerequisite-expansion](../Lessons/production-run-current-stage-before-prerequisite-expansion.md) |
| cheap | by eye | the picture before it is sent; the clay model beside it | [props-from-photographs-of-real-objects](../Lessons/props-from-photographs-of-real-objects.md) |
| cheap | by eye | each A-pose view overlaid on its base render at one scale (sole and eye lines): arm axis, cuff at the base wrist, equal sides, palm direction, head and foot size, before run.py references | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | measure | shoulder-to-cuff length and arm angle of each sleeve against the base arm, on the overlay or on the generated garment | [reference-apose-from-metahuman-base-renders](../Lessons/reference-apose-from-metahuman-base-renders.md) |
| cheap | by eye | each clay view beside its colour view, before the generation: same depth, same softness, no new vein, rib or furrow | [reference-clay-view-only-takes-the-colour-away](../Lessons/reference-clay-view-only-takes-the-colour-away.md) |
| cheap | by eye | front view: thumb nearest, the other fingers behind it; back view: little finger nearest; side views: the whole back of the hand, a gap between every two fingers | [reference-hands-seen-from-the-edge](../Lessons/reference-hands-seen-from-the-edge.md) |
| cheap | measure | before a form is fitted to a board: height of kneecap, crotch, navel, seat, ankle bone, elbow, wrist and fingertip on form, joint and survey in one table; more than 2 cm apart is settled first | [reference-heights-from-a-survey-before-the-fit](../Lessons/reference-heights-from-a-survey-before-the-fit.md) |
| cheap | by eye | the owner named a model ("like X"): a picture of X from the same view lies beside the text before it is sent, and beside ours on the sheet | [reference-like-x-starts-from-a-picture-of-x](../Lessons/reference-like-x-starts-from-a-picture-of-x.md) |
| cheap | measure | from the front the ankle joint lies within 5 mm of the line hip to knee, before any width is measured | [reference-heights-from-a-survey-before-the-fit](../Lessons/reference-heights-from-a-survey-before-the-fit.md) |
| cheap | by eye | each saved reference view beside an accepted reference of another project: background, light, pose | [reference-outside-image-normalize-first](../Lessons/reference-outside-image-normalize-first.md) |
| cheap | by eye | one sheet of every round: concept, ours, the reference human, same camera and light; face, eye, hair, hand | [review-near-human-beside-a-reference-human](../Lessons/review-near-human-beside-a-reference-human.md) |
| cheap | measure | python Pipeline/creature/skin_check.py BASE.png ORM.png NORMAL.png MASK.png --ppc N on the maps of the skin | [review-near-human-beside-a-reference-human](../Lessons/review-near-human-beside-a-reference-human.md) |
| cheap | measure | before a missing piece is built: the names of the parts and the switches of the builder, and what the brief puts out of scope | [references-piece-that-seems-missing-is-looked-up-in-the-switches-first](../Lessons/references-piece-that-seems-missing-is-looked-up-in-the-switches-first.md) |
| cheap | measure | angle at the hock, dip of the back under the line from withers to croup, stifle to hock, and the place of the hock against the buttock, in the side view, beside at least four photographs of the same type of animal | [reference-approved-animal-view-is-measured-against-real-ones](../Lessons/reference-approved-animal-view-is-measured-against-real-ones.md) |
| cheap | by eye | the prompts of concept, rest view and clay read together: no word that asks for calm or smooth in more than one of them | [reference-approved-animal-view-is-measured-against-real-ones](../Lessons/reference-approved-animal-view-is-measured-against-real-ones.md) |
