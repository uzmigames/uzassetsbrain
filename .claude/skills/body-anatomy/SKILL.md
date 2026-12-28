---
name: body-anatomy
description: Process for getting the body of an animal or human right before and after the 3D generator - heights, girths and angles of real ones measured on the approved view, calm muscles without a bodybuilder look, clay views that add nothing, legs, knees, hooves and hands judged bare in clay beside photographs. Use when approving a view or a high of an animal, creature or near-human, when legs look like pipes, muscles like cords, a back too hollow, a head too big, hands or hooves wrong, or when somebody asks whether a body is anatomically right.
---

# Anatomy of a body

A wrong body is born in the picture, and every later stage only makes it dearer. So: **measure the picture before the generator, look at the bare high before the low.** The table was used on one heavy horse whose body was accepted; the method for
humans is in use, its figure not finished. For another animal the numbers have to be measured first, the way is the same.

## 1. Numbers of real ones, first

1. **10 to 12 photographs of the real animal** of that build: exactly from the side, standing calm, the lens far away, several individuals. Add published measures with a tape where they exist. An invented creature takes the animal its legs and trunk come from.
2. **One unit:** W, the height at the withers (human: the body height). Write lengths, heights, girths as a share of W, and angles in degrees, as a range from the smallest to the largest animal. A mark set by hand is good to 1.5 to 2 % of W.
3. **Human:** heights and girths from a survey (ANSUR II), not from art books: on a figure of 1.80 m the middle of the kneecap lies at .503 m, a board from memory had .612.
   Card: [reference-heights-from-a-survey-before-the-fit](../../../Docs/Lessons/reference-heights-from-a-survey-before-the-fit.md).

**A heavy horse (baroque build), share of W**

| Measure | Real | Measure | Real |
|---|---|---|---|
| head, poll to lip | .40-.42 | cannon, width from the side | .050-.058 |
| depth of head / its length | .45-.52 | knee / hock, width | .072-.090 / .10-.12 |
| neck at the throat / head | .58-.67 | girth of cannon, fore / hind | .145-.155 / .160-.170 |
| neck at its base / head | .95-1.11 | girth of chest / belly | 1.25-1.32 / 1.36-1.43 |
| withers to breastbone | .46-.50 | width of the breast | .27-.31 |
| point of shoulder to buttock | 1.08-1.15 | bend of the hock | 23-33 degrees |
| forearm under the elbow | .115-.14 | back below the line withers-croup | .031-.044 |

One published source for tape measures of horses: Brooks et al. 2010, Animal Genetics 41 (Suppl. 2). A light riding horse, a pony or an ox has other values.

## 2. The approved view against them

- **Lay the marks on the side view and compare every row.** A view that pleased had the hock at 18 degrees, the back .070 deep and the hock .058 W out of its place under the buttock: it looked wrong and nobody could say why. Correct the picture, then approve.
  Card: [reference-approved-animal-view-is-measured-against-real-ones](../../../Docs/Lessons/reference-approved-animal-view-is-measured-against-real-ones.md).
- **Do not measure proportions in a front, back or quarter view:** two such views of one animal differed by 13 %. Compare ratios without foreshortening: [card](../../../Docs/Lessons/qa-proportions-measured-without-foreshortening.md).
- **Outline against the picture is not enough:** the side matched to 3.1 % while the picture itself was wrong.

## 3. Calm muscles

- On ten real horses standing still **the ribs are seen on none, no vein is read at full view,** and there is one fold, before the thigh. Muscles are broad bellies with soft borders; cords come from a prompt.
- **The clay view only takes the colour away.** "Sculpted deep and crisp, raised veins" made a bodybuilder out of a good colour view. Lay each clay view beside its colour view at shoulder, belly and flank:
  [card](../../../Docs/Lessons/reference-clay-view-only-takes-the-colour-away.md). Asked three times to be calm, it came out plain; so say it once and compare.
- A furrow can be measured under a rolling ball of 6 cm: the refused high had 17 to 19 mm. What a real one has is not known; the eye beside photographs decides.
- **Human:** the form comes from a real free body, never from strokes: [card](../../../Docs/Lessons/body-form-from-a-real-body-not-from-strokes.md).

## 4. The generator

- **A long body turned by 20 degrees of perspective loses its hind legs:** with a field of view of 4 degrees in the input they kept 92 % of their size instead of 66: [card](../../../Docs/Lessons/generation-long-body-perspective-shrinks-hind-legs.md).
- **Body in one piece or in parts? Look at the joints first.** Here trunk and legs joined from parts failed twice (a groove at the flank, legs like pipes, 10 cm too long), and one whole body with a separate head was accepted. A richly shaped body
  came out too plain in one: [card](../../../Docs/Lessons/geometry-whole-body-in-one-generation-is-too-plain.md). The head is always apart.

## 5. The bare high, before low and UV

In grey clay, nothing worn, no hair, each picture beside a photograph of a real one from the same side. Somebody who did not make it judges.

1. **The rows of section 1 again,** now on the mesh; girths as slices.
2. **Legs from the front and from behind:** shoulder or hip, knee and fetlock on one line; left and right equally thick and long. **From the side:** the forearm goes down straight; the knee is a flat box wider than the cannon; the cannon is one even bone with
   the tendon behind it as a second line; the fetlock is a round joint, the pastern leans about as the hoof does; the hock has a point, and the leg below it stands nearly upright. A leg that has the same width from elbow to hoof is a pipe.
3. **Hooves or paws:** all of one height and all on the ground (14 and 10 mm of difference had to be cured); toes counted.
4. **Trunk:** withers, back and croup as one line; breast from the front; belly without steps.
5. **Human:** stance first (hip, knee, ankle on one line), then knees, calves and hands as [Near-Human-Guide, section 4](../../../Docs/Near-Human-Guide.md) and the cards on [legs and hands](../../../Docs/Lessons/body-legs-and-hands-before-uv.md)
   and [joints and nails](../../../Docs/Lessons/low-hands-need-joints-and-nails.md). The rest pose comes from the engine's mannequin.
6. **Then the question of the house rules:** can this body still reach the piece that is the bar? If not, back to the picture, not on to the low.

Scripts: `Pipeline/creature/check_views.py`, `body_check.py`, `body_sheet.py`, `thickness.py`, `mesh_check.py`; what each one needs stands at its top.

**Not proven:** the table for any animal but this one, and the depth of muscle in numbers. The shapes of the leg bones in section 5 are common anatomy, not measured here: the photographs decide.
