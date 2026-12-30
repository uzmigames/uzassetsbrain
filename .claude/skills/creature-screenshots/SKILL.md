---
name: creature-screenshots
description: Process for photographing a finished creature in a set of its own, for advertising and the stores, and for the live 3D set of the screenshots tab of UzCatalog. Use when the owner asks for screenshots, store pictures, promotional renders or a mini level of a creature, when a creature reaches `finished` in a biome that has a map, or when a set, its light or its pictures have to be changed.
---

# Screenshots of a finished creature

The whole method, with the numbers, the table of a picture and the mistakes already paid for, is in **`Docs/Screenshots-Guide.md`**. Read it first; this file is the order of the work.

The standard look is dark fantasy, `DARK` in `Pipeline/screenshots/stage.py`: one setting for all pictures.

1. **Check:** the creature is `finished` in UzCatalog, its biome has a map; `python Pipeline/production/occurrences.py current CREATURE` says which clips not to show.
2. **Know the creature:** size, front, eyes, best side, the clips that show its character. Look at pictures of the clips before choosing frames.
3. **One place that belongs to it alone,** from the props of its biome; never the ground of another creature with this one on it. If those props do not tell what it does, propose props of its
   own: a picture of the place and one of each prop, and nothing is generated before the owner's yes (guide, "A place with props of its own").
4. **`Creatures/<Family>/<Name>/Screenshots/scene.json`:** the set and a table of about ten pictures, as data (guide, "The file of a creature"). Begin with a copy of
   `Pipeline/screenshots/examples/scene.json`, or of the creature it is most like. No program per creature.
5. **Put it together in UzCatalog, never in Blender:** `Tools/mesh-venv/Scripts/python.exe Pipeline/screenshots/compose.py "<Family>/<Name>"` lays out every set and
   takes its quick picture (`--sets` leaves the pictures of the list old: not for a result that is shown). Look at each one, correct it in the tab (`change the scene`) or in the file, until it is right: whole body, eyes to the lens, on or beside something, footlights on.
   **A pale or a black coat, a set by day, dust:** the power of the lamps is in the guide, "Pale and black coats, night and day".
   **Every coat and every worn piece has all its maps in the set,** and after any new paint the set is laid out again; look at the live set too, not only at the still.
6. **Show it to the owner in UzCatalog, only at the level of the best published set.** Lay the new picture beside the best ones at one size: is it the weakest, go on working. Clay, blockouts and technical tests are never shown as photographs, not even as a step.
   The tab hides a set until `scene.json` carries `"released": {"on", "by", "beside"}`, `beside` being the picture it was compared with.
   **The face is looked at alone, at full size, in every picture before it is shown:** its skin has the hue of its base colour, folds have shadow, straps their own colour. For a dark creature 90 % of the pixels of the head stay below about 115 of 255 and no skin is above about 160; only eye point, teeth and flames are brighter (it went wrong twice: `Docs/Lessons/render-narrow-eye-light-and-missing-map-of-a-coat.md`).
7. **Then the 4K pictures** with `photograph.py` in Blender, in the background, through the lock of the card (at most two Blenders open), each looked at in full size; or the live set drawn by
   UzCatalog at 3840x2160, which was accepted once for a set by night and by day. No lamp may stand in the frame.
8. **Write down** what was new in the guide, commit `scene.json` (pictures and sets are not in git), clean `_tmp/`.
