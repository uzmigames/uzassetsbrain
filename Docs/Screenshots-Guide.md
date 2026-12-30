# Screenshots: photographs of a finished creature in a set of its own

How the pictures of the tab `screenshots` of UzCatalog are made. They are for advertising and for the stores, so the bar is the graphic quality of a finished product: a mini level built for the photographs,
several angles, a different set for every model. The owner gets the pictures and the live 3D set they were taken in: a click on a picture moves the camera there, and from there they can walk round, change the set and
take pictures of their own.

The order of the work is the skill [creature-screenshots](../.claude/skills/creature-screenshots/SKILL.md); the method is here.

| | |
|---|---|
| **When** | the creature is `finished` in UzCatalog and its biome has a map in `Environments/biomes.json`; or the owner asks for it, also with one named biome |
| **Goes in** | the delivered mesh with its clips (`Docs/sources/anim/animations.blend`), the 4K maps of `Final/master/`, the kit and the props of the biome |
| **Comes out** | `Creatures/<Family>/<Name>/Screenshots/`: `scene.json` (the set and its list of pictures) and about ten pictures: 1920x1080 by the viewer at once, 3840x2160 by Blender at the end |
| **And** | one 3D set for each picture, `Pipeline/panel/cache/sets/<Family>/<Name>/<picture>.uzset`: what the tab shows live. Made from `scene.json` at any time, so git does not keep it |
| **Tool** | **UzCatalog** puts the set together, lights it, changes it and takes the quick pictures. Blender only for the final 4K picture of a set that is ready |
| **Done when** | every picture was looked at in full size, the tab shows them, and the owner has seen them |

The final pictures are path-traced in Blender, not taken in the engine. Say so wherever a store asks for pictures of the game itself.

## Files

| File | What it is |
|---|---|
| `Pipeline/screenshots/stage.py` | the studio, the same for every model: ground, lava, rocks, props, air, sparks, lamps, camera, picture |
| `Pipeline/screenshots/photograph.py` | reads the file of a creature and puts its set on the stage: the final pictures in Blender |
| `Pipeline/screenshots/compose.py` | the same set for the catalogue, laid out without Blender in about two seconds (`noblender.py` stands in for it), then the quick pictures by the viewer |
| `Pipeline/screenshots/change.py` | what was changed in the tab goes into `scene.json` |
| `Pipeline/screenshots/set_parts.py` | what a set is written with: the form of a corner, small pictures, relief, which shader draws a surface |
| `Pipeline/screenshots/examples/scene.json` | a small example of the file below: a beast in a smithy, two pictures |
| `Creatures/<Family>/<Name>/Screenshots/scene.json` | the file of a creature: its set and its table of pictures (below) |
| `Pipeline/render/gpu_turn.py` | the turn on the graphics card: one render at a time on the whole PC, whatever session starts it |
| `Pipeline/panel/portal.py`, `photographs` and `photograph` | puts the pictures into the list of the catalogue |

```bash
# the sets and the quick pictures of the list; without names all of them (ten: about 15 seconds for the sets, as much for the pictures), but it stops where pictures exist: --all draws them again
Tools/mesh-venv/Scripts/python.exe Pipeline/screenshots/compose.py "<Family>/<Name>" [03-roar ...] [--sets | --previews] [--all]
# looking without a window: the set alone; with --ui the whole tab, with --edit the controls and one piece chosen
Toolbox/out/catalog/Release/UzCatalog.exe --model "<Family>/<Name>" --shot 03-roar [--ui] [--edit anvil] --size 1920x1080 --screenshot _tmp/shots/look.png
# the final picture in 4K, only of a set that is ready
"$UZ_BLENDER" -b --factory-startup --python-exit-code 1 -P Pipeline/screenshots/photograph.py -- "<Family>/<Name>" 03-roar
python Pipeline/panel/portal.py --index    # the list of the catalogue, after a final picture
```

A final picture is never overwritten by a quick one. `--sets` leaves the pictures of the list as they were: a change that somebody shall see is laid out **without** it, and then
`portal.py --index`.

### What the biome has to bring

| File of `Environments/<Name>/` | For |
|---|---|
| `Props/<Prop>/Final/SM_<Prop>.glb` | a finished prop. Before that its stand-in, `Project/kit/SM_Prop_<Prop>.npz`, made by the props scripts |
| `Project/kit/SM_Paver_0` to `SM_Paver_4` (`.npz`) | the `floor`: slabs, about a metre wide |
| `Project/kit/SM_Block_0` to `SM_Block_5` | the `walls`: blocks of stone |
| `Project/kit/SM_<Any>` | every stone that `pieces` or `rubble` name. A name with `Rock`, `Basalt` or `Gravel` gets the darker rock |
| `Concept/Swatches/stone_{tile,height,rough}.png` and `crust_{tile,height,rough}.png` | the photographs of the stone and of the ground of ash, made by `Pipeline/environment/props/swatches.py`. Both are read for every set |
| `Project/textures/T_Stone_ORMH.png` | a tiling picture whose blue channel is broad dirt, one repeat every 4.7 m |

A stone of the kit is an `.npz` with `v` (points in metres), `f` (triangles), `n` (normals) and `c` (cavity, worn edge, heat; 0 to 1).

## Steps for a model

1. **Read the creature.** Size, which way it faces, its best side, where its eyes are, which clips show its character (threat, attack, rest, walk). Open occurrences: leave out a clip
   that has one that shows.
2. **Invent its place.** One sentence that belongs to this creature alone, from the assets of its biome. Another creature of the same biome gets another place, not the same ground with another model on it. When the
   props of the biome do not tell what this creature does, it gets props of its own (next section).
3. **Write its file** ("The file of a creature"), with a table of about ten pictures, no two with the same angle and the same idea.
4. **Lay them out** (`compose.py`) and look at each one in the catalogue; correct it there (below) or in the file, until each one is right. This is where the quality is made: count on
   about five rounds the first time.
5. **Show the tab to the owner.** The set is live in it.
6. **Then the 4K pictures,** in Blender and in the background: one first, looked at in pieces of its real size; then the others, each looked at.

### A place with props of its own

A creature with a trade or a habit deserves a place that shows it, and what the biome already has may not tell it.

1. **One picture of the place and one of each prop, by GPT,** shown before anything is generated. They lie with the biome, never with the creature, or they show on its page: the place in `Environments/<Name>/Concept/`, a prop in `Environments/<Name>/Concept/Props/<Prop>.png` (its other sides `<Prop>-left.png`, `-right`, `-back`). The picture of the place is the target of mood and arrangement; the pictures of the props decide the shape of each piece.
2. **The set is built with the stand-ins** (`Project/kit/SM_Prop_<Name>.npz`), as soon as shape and substances exist. Bake and paint go on beside it. `prop()` takes the painted piece by itself when its
   `Final/` exists; then the sets are laid out again.
3. **Big things to the back and to the sides, turned to the middle:** the one that glows where the space beside the creature's arm leaves it free, the tables on the other side,
   what hangs above the shoulders and never behind the head.
4. **Fire in three places at most,** each with flames, a lamp and a few sparks, and cold light from above on the other side.

### What the ten pictures are

| Kind | For example |
|---|---|
| the hero picture: whole, in three quarters, on something | on a block of rock over the drop |
| the face, very near | the eyes |
| the threat, from a low camera | front legs up |
| a place where only this creature goes | head down on a column |
| an attack in the air | the pounce |
| the size, beside something known | beside a giant skull, a door, a cart |
| the group | the pack |
| its life | at its nest, asleep, eating |
| as the player sees it | the camera of the game, from above |
| the back, and the part that makes it special | what the front does not show |

## The file of a creature

`Creatures/<Family>/<Name>/Screenshots/scene.json`, format `uz.photo-set/1`: the whole set and all its pictures, no program. Metres, degrees and watts; the ground is at height 0; the
camera usually stands on the side of -Y. The program keeps its form (one thing on a line, `change.text`), so a change made in the tab shows as a few lines in git. A new creature is a copy of the file of the one it is
most like, or of [the example](../Pipeline/screenshots/examples/scene.json): a built place has a paved floor, walls, things that hang and candles; a natural one has `crust`, lava and things to climb.

It is JSON because a set is data; what needs a program is the same for all creatures and lies in `stage.py`.

**The set**

| Field | Meaning |
|---|---|
| `model`, `biome`, `environment` | `<Family>/<Name>`, the biome of `biomes.json`, and the folder in `Environments/` that the stones and props come from |
| `place` | the one sentence that says what this place is |
| `creature` | `clips` and `maps` (`{}` stands for BaseColor, Normal ...), from the creature's folder; `tools`: object name and maps of each hand item; `wet`, `flesh`, `glow`, `inside` (metres of light inside the flesh); `skin_from`: colours darker than this are stone or iron and get no light inside |
| `size` | how big the creature is: 1 for a small one (about a metre), 4 for one of three to four metres. Moves stones and sparks away from it |
| `room` | how far from the middle the camera of the tab may go |
| `ground` | `kind` `crust` (with `stream`, `cracks`, `stand`), `floor` (paved, `half` = half its side) or `earth` (trodden earth with hoof prints: `texture` from the swatches of the environment, `half`, `foot` = radius of a print, `marks` = old prints, `hills` = `[x, y, radius, height]`) |
| `straw`, `grass` | only on `earth`; lists of ovals: `at`, `radius`, `count` (stalks, blades). Straw: `heap`. Grass: `high` (lowest, highest), `wide`, `clump` (blades in a tuft), `eared`, `trod` = ways `[x0, y0, x1, y1, half width]` where feet keep it short, `keep` = boxes without grass, such as a house |
| `houses`, `lanterns` | a building of the biome as its level has it (`what` = a block of `Project/level/catalog/houses.json`, `at`, `turn`, `z`, `tone`, `without` = pieces left out); lanterns with a candle, `[x, y, z, turn]`, whose light stands in `fires` |
| `cast` | other models in the same set, by name: `model` and the fields of `creature`; `own_maps` for a colour of its own. A creature of a picture says `who` it is; without it, it is the model of the set |
| `fur` (in `creature` or `cast`) | the strands of its groom (`Docs/sources/groom/lod0.npz`); the tint comes from `Docs/hair.json`, `fur_tint` overrides it. They must lie on the mesh of the clips, which is checked |
| `walls` | walls of stone blocks: `from`, `to`, `height`, `low` |
| `pieces` | groups of named pieces. Each: `what` (a prop, or `SM_...` for a stone of the kit), `at`, `turn`, `scale`, `sink` or `z`, `tilt`, `tone`, `heat`. `hang`: height of its lower end, on a chain; `head_down`; `candles`: watts of its flames; `flames`: open fire on it, beds of `[x, y, z, width, depth, height, how many tongues]` in metres of the piece as it is made (their light is a lamp of `fires`, best with the name of the piece: then it goes where the piece goes); `may_go`: left out when a creature stands there |
| `hooks`, `coals`, `blood` | `[x, y, height, turn]`, `[x, y, radius]`, `[x, y, radius, drops]` |
| `rubble` | loose stones: `what`, `count`, `ring` (nearest and farthest), `scale`, `seed`, `near` for the small ones that may lie at the feet |
| `sparks`, `flakes`, `flakes_in` | where sparks rise from (points, or `"stream"`), and the floating ash |
| `fires`, `lamps` | lights that belong to the set: a flame at a point; a lamp `at`, `to`, `size`, `power`, `colour`, `spread` |
| `footlights` | the lights at the edge of the stage: `[turn from the camera, distance, size, watts, colour]` |
| `lights` | lamps round the creature that every picture has; the picture adds its own or sets one to `null` |
| `air`, `air_size`, `world`, `haze`, `reach`, `tone` | density of the air and its box, light from everywhere, how much the lamps show in the air (0 in a closed room), how far the lamps stand, how dark the props are |
| `daylight` | a set under the open sky, only for the live set of `compose.py`: `zenith`, `horizon`, `ground` (what is seen, three numbers each), `returns` (colour the ground throws back), `sun` `[turn, height, size in degrees, light, colour]`. A white sheet under light 1 is white. Of the plan or of one picture. Without it nothing changes |
| `mood` | the lamps' share (`lamps`: `key`, `rim`, `edge`, `fill`), `exposure`, `saturation`, `vignette` in place of the dark ones. By day the lamps go down to .1 or .2 and `haze` to about .3, or mist lies over the creature |
| `strands` (in `creature`) | object name and one roughness (about .9) of hair cards: their third map tells of the strands, not of a surface, and is not read. The alpha of the colour cuts them out, in the picture and in the shadow |
| `wear` (in a creature of a picture) | which of the pieces with a `choice` is worn, `{"saddle": "Noble"}`; without it the first. In `tools` a piece with two materials takes `"Object"` and `"Object/Material"` |

**A picture**, in `shots`. Any field of the set can stand here too and then holds for this picture alone.

| Field | Meaning |
|---|---|
| `name`, `title` | file name with its number, and what the catalogue shows |
| `creatures` | on the ground: `clip`, `frame`, `at`, `turn`, `scale`, `glow`. **Turn is counted from the camera: 0 looks into the lens,** -30 and 30 are three quarters. On a piece: `on` (its name), `near` (the place near which to look), `turn` or `facing`, `up` for a wall, `search` |
| `pieces`, `moved`, `without` | pieces of this picture alone, pieces of the set that stand elsewhere, pieces or groups left out |
| `clear` | places kept free of loose stones and of what `may_go`: x, y, radius |
| `lift`, `pitch` | only for a creature in the air: height, and how far the head goes down (plus) or up (minus) |
| `camera` | `at`, `target`, `lens` in mm, `stop` (aperture), `focus`: the point that is sharp |
| `lights` | per lamp: angle round the target counted from the camera, height angle, distance, size, watts, colour. `rim` and `edge` stand behind |
| `exposure` | only when a picture needs it |

Colours have names: `white`, `cold`, `sky`, `warm`, `fire`, `lava`, `amber`; or three numbers.

- **`perch` finds the footing.** It tries hundreds of places round the point, lets a ray down from every claw that carries weight, leans the creature with the surface, and takes the
  place where the claws are nearest to it. The pose itself never changes. It prints how far the worst claw is off and how many points of the body are inside the surface: accept
  up to about 20 mm and 0 points. It ends with `no place for ...` when the piece is too small or too round for that pose; take another pose or a bigger piece.
- **On the ground** the claws press the ash a little and stand on the height of the crust under them.

## Light

- **Dark fantasy is the mood** (`DARK` in `stage.py`): the light comes from the side and from behind, hardly any from the camera; colour only where something burns; deep shadows, dark corners.
  It is one setting for all pictures: how much of each lamp is left, the exposure, the saturation, the corners, the colour curve. A picture that gets too dark, so that the face is lost,
  gets more power in its own lamps (a view against a wall and one from above need it), never a brighter mood.
- **Four lamps:** a white key from the front side at 45 degrees, a strong cold rim from behind, a weaker cold edge from the other side, almost no fill. The warm light comes from what burns in the set
  and from the creature itself. Cold against warm is what separates it from the background.
- **Footlights:** two small amber lamps low on the ground in front of the creature, one stronger than the other, and two cold ones behind it that draw its outline. They are weak beside the
  key: they lift belly, chin and the inside of the arms out of the black, and must not turn the shadows over.
- **One or two more on the backdrop,** warm and low, one cold from above. Without them the background is a black wall.
- **The numbers that hold:** lava 1.5, glow of the creature 1.7, density of the air .012 (.003 for a picture from above), colour `AgX High Contrast`, saturation .86, exposure -.15, a little
  bloom. The melt is deep red and only its hottest part orange. Few sparks: a cloud of them looks like confetti.
- **The set stays behind the model:** the props of the set are darkened to between .28 and .5 of their colour.

## Pale and black coats, night and day

Learned on one animal with several coats, some white and some black, photographed in a building at night and in a yard by day. The owner kept nine pictures of the first and five of the second. The numbers belong to a body of about
2.5 m and to lamps 3 to 6 m away; for another size begin with them and look.

**The set is cut from what exists.** One spot of a finished level goes into one scenery file per shot (240 to 400 MB each, made again by a script, not in git). An empty meadow with one picture was refused; a place with a door, a wall and a lantern was kept.

**The lamps belong to the coat, not to the set.** One table of power for every coat burns the white or loses the black.

| | By night, in a building | By day |
|---|---|---|
| White hair, white legs | against the dark wall, beside a visible lantern; lower the key until the white star of the head has no pixel at 240 or above (seen: 142 such pixels, then none at 2,100 W) | key at most about 5,500 W: above it the white burns |
| Black | against the pale blue door, so that the outline reads; rim and edge 450 and 340 W, large (3.5 m). 900 and 700 W gave wet strips along the back | key 14,000 to 22,000 W, large |
| Head, any coat | 460 W at 3.4 m, 1 m wide, 38 degrees high, on a dark brown background | long lens (135 mm, f/2.8), lens and animal on the same side of a rail |

- **Night:** the set dark and warm, the animal the brightest thing in it, the source of the light seen in the picture (a lantern), the only cold light in the door.
- **Day:** the sun from the side. Thin air (.0025) and exposure 0 take the milk away. Sharp crowns of trees read as pasted leaves: stop 1.4 to 2 and air of .004 to .006 behind the animal.
- **The lamp of the eye is a narrow disc that gathers its watts:** 1 to 1.5 W is its whole range. 60 W burnt the head; 6 W beside the lens lit the cheek with it and made the head flat. Unproven: a crisp point in the eye did not come on two of the pictures, with two aims each.
- **A rim straight behind a saddle** burns its metal edge: move it to the side.
- **Dust and thrown sand are geometry:** puffs of triangles smaller than a pixel, in a very light sand colour, behind the feet. Grains of a pixel or more read as dirt on white legs.

**Kept:** the whole animal in three quarters between two lanterns; the head on dark brown; rearing in the door; walking out of the dark towards the lens; a black outline against the pale door; the saddle near; and by day a gallop from the side, one towards the lens,
a hard stop with thrown sand, two animals side by side. **Refused:** a bare foot near the lens; milky air by day; a rope or a rail that crosses the animal.

**Before a picture counts:**

1. **Every worn piece and every coat has all its maps in the set.** The script that writes the set asserts that the folder of each coat holds every map the base has: without its normal map a coat turns dark and glitters ([lesson](Lessons/render-narrow-eye-light-and-missing-map-of-a-coat.md)).
2. **After any new paint the set is laid out again:** a bridle painted afterwards stood there in the wrong material, because the set keeps the maps of the day it was made.
3. **The still and the live set are both looked at.** They can differ: one coat had a pale mane in the picture and a dark one in the live set.
4. **No lamp in the frame:** project every lamp into the picture after each move of a lamp or camera. One at the edge is a glowing dot in the sky, first seen at 4K.
5. **The 4K file** (3840x2160) at 100 %, in pieces: eye, feet, edge of the hair, corners. The set drawn at that size by UzCatalog, about 20 seconds a picture, was accepted here in place of a path-traced one.

## Picture

3840x2160, at most 512 samples, noise limit .015, OpenImageDenoise, depth of field of a real lens (f/7 to f/9). Sparks are kept out of the line between the lens and the face.

## Mistakes already paid for

| What went wrong | What it looks like | Cure |
|---|---|---|
| Bad poses and places | flat side view, body cut by the frame, standing on nothing in particular | the whole body in the frame, head and eyes to the camera, always on or beside something that says where it lives |
| Everything too bright | milky picture, lava without drawing, glowing parts a white spot | the numbers above; the air was five times too dense |
| Still too bright and too colourful, though the picture was good | clean blue light everywhere, orange lava, many sparks | the mood `DARK`: a third of the key, almost no fill, less colour |
| Lamps too near | the ground beside the creature burns out | lamps 1.7 times farther, narrow beam |
| A column or an arch right behind the creature | its outline is lost | nothing within its outline except the far, dark background |
| The creature in the air looked like a balloon | it floats, seen from the side | camera near and at its height, head down towards the lens |
| Camera from below on a creature whose head is low | a belly without a face | camera at the height of the eyes or a little above |
| The creature on top of a big prop | the prop is the subject, the creature is a dot | the creature in front, near the lens; the prop behind it |
| Large smooth pieces near the lens | they look like clay | finer relief added by `toned`; keep them small in the picture |
| The rim of the lava cracks | a saw in full size, invisible in the draft | the ground is evened out along the rims, the rim is dark, the glow comes from below it |
| Judging a picture by the draft alone | see the line above | one 4K picture first, looked at in pieces of its real size, and only then the others |
| A window full of pictures instead of the set | nobody can move the camera or take another angle | the 3D set in the tab |
| Five renders at the same time | 23.7 of 24.5 GB of video memory, the memory of the PC used up (16 GB for each Cycles job), exports of another session killed, the PC frozen | one render at a time: `gpu_turn.py` makes every other one wait. At most two Blenders of this work open at once, because the one that waits holds its memory too |
| Lamps standing in dense air inside a closed room | blurred bright spots beside the creature | `haze` 0, and the shafts of light come from high above. Cycles needs the lamp taken out of the volume (`visible_volume_scatter`), which `stage.py` does; no final picture has been made since that change |
| Shaft of light gone after the wall was made higher | flat dark back wall | the lamp of a shaft stands inside the room, in front of the wall and below its top |
| Flames like pink paper | fire brighter than the picture can show loses its colour | a strength of its own (`ember('Fire', ...)`) and a more golden ramp (`FIRE`) than the melt |
| Set changed, pictures of the list not | the live set is new, its picture in the list old | lay out without `--sets`; an open window watches the folder `Screenshots` and renews pictures and set by itself (tested in parts, not seen in an open window) |
| Lava as bright noise in a set of `compose.py` | the bottom of the river bed shows | the sheet of melt is a mesh of the set too |
| A piece painted after the set was made | it stands there in an old or wrong material | lay the set out again after every paint |
| A coat whose folder lacks a map | dark, with glitter | every coat has every map the base has, asserted by the script that writes the set |
| One lamp table for all coats | the white burns, the black is a hole | power by coat ("Pale and black coats, night and day") |
| A lamp just inside the frame | a glowing dot in the sky, seen only at 4K | project every lamp into the picture |
| The floor measured with the creature already standing in the set | it floats or sinks | `photograph.py` hides it while the floor is measured |
| Flames where the wax is only bright | candles that do not burn | the flames stand where the `Emissive` map glows |

## Limits

- **Props that are not finished yet** come with a stand-in paint on their vertices. `prop()` takes the delivered one by itself
  as soon as `Environments/<Map>/Props/<Name>/Final/` exists; the sets have to be laid out again to show it.
- **Three grounds:** `crust` with its lava, the paved `floor`, and `earth` with straw and grass. Snow or sand needs a ground of its own in `stage.py`. The rest of it (props, perch, lamps, camera, air, picture) does not
  depend on the biome.
- **The light of `compose.py` is the live one,** a little softer than that of a final picture. The older sets with the light measured by Blender are no longer made.
- **A creature with cloth** has not been tried.
- **A creature on a piece** (`on`): UzToolbox finds its place (`geometry.footing`). With three claws on the ground many places are equally good and the smallest rounding chooses between them, so a place that has to stay is kept in the file: `search: {"stands": [[...4], [...4], [...4]]}`, turn and move without the scale. A change of its pose, start or size in the tab takes it out again.
- **Lava needs two pictures of its place,** `T_Melt_near.jpg` and `T_Melt_far.jpg` in `Environments/<name>/Project/arena/textures/`; nothing draws them for a new place yet.
- The tab does not appear for a creature that is not finished, whose biome has no map, or that has no `scene.json` with a set made.

## Animals together, with fur, in a building

**Pictures for a post or a store always come from a `scene.json` with its own light, path-traced at the end or drawn at 4K by the catalogue from that live set,** never from the viewer's plain mode Render: such pictures were refused. `Pipeline/screenshots/outdoors.py` (props, houses and creatures in one
scene for the mode Render, stills and films) is for looking, not for a post.

- **A house stands on the stage as the level has it.** The lamps counted from the camera (`lights`, `footlights`) pass through its walls and roof; the lamps of the place (`lamps`: the moon, `fires`: the lanterns) are stopped by them, which gives
  the beams through the gaps of the boards.
- **Leave out what is a stand-in,** and measure afterwards what the rest stands on: with the floor of a barn left out, its posts hung 4 cm above the earth.
- **What is seen through a gate is part of the set.** Mud up to an empty fog was refused. What stood it: a field with a trodden way that fades from mud to turf to tall tufts, a fence, an old tree and the rise of a hill in the mist, with the moon
  behind them, so that they stand as shadows. Straw is heaped at the feet of the posts.
- **Grass is blades, not cards,** in tufts, one patch for each distance: about 650,000 blades in the final picture and three tenths of them, each wider, in the catalogue. Light from behind comes through a blade in Blender; in the catalogue it does not.
- **Flakes** of ash are black dots against a bright door: none there.
- **Two animals near each other:** compute the distance between their real meshes for every picture, also to house and props.

## In the catalogue

The tab stands beside `model` and `process`. In the middle is the set of a picture, live, in the frame of the photograph; on the right are the pictures.

| What | How |
|---|---|
| go to a picture | a click on it: the camera flies there, on the set of that picture |
| turn, move, come nearer | left button, right button, wheel. The camera stays above the ground and inside the room |
| focus | a double click on what must be sharp |
| lens, aperture, light | the controls above the picture |
| take a picture | the button: it is kept at once as it is seen (1920x1080), as `My view N`; the final one is then path-traced in 4K in the background and takes its place |
| see a picture in full size | a double click on it in the list, or `open the picture` |
| change the set | `change the scene` (next section) |

- **The views taken there** are kept in `Screenshots/views.json`, the pictures beside it (`view-<date>-<time>.png`). `portal.py --photograph CREATURE VIEW` makes the final one; the viewer runs
  it by itself, one at a time, also later when it was closed in between. The log is `Pipeline/panel/cache/photograph.log`.
- **The live set is the same set:** `compose.py` runs the code of the final picture on plain arrays, so every stone lies in the same place. The viewer lights it itself: shadows, light thrown
  back by the room, reflections, beams in the air. It is there at once and gets finer for about a second and a half. What differs from the final picture: small shadows and reflections are coarser,
  stones far away have fewer faces.
- `portal.py` writes `screenshots` into the entry of every finished creature whose biome has a map and whose scene is set up: the pictures of `scene.json` and of `views.json` whose set or
  picture exists. Without the sets the tab shows the pictures alone.

### Changing the set in the tab

`change the scene` opens the controls on the right; the light follows every change while the mouse moves.

| What | How |
|---|---|
| choose | a click on a piece or a creature, or on its name in the list; it gets a bright edge. Escape: nothing |
| move | drag what is chosen: it slides on the ground. A drag anywhere else turns the camera |
| turn | shift and the wheel, or the slider |
| size, height, candles | sliders of the piece. Delete or `take away` removes it from this picture, `bring back` returns it |
| one more, a new one | `one more` beside the chosen piece or creature; `add a piece` lists the props of the biome |
| the creature | its clip, the frame, turn (0 looks into the lens), size, glow |
| the lamps | colour and watts of each; the arrow opens the rest: round it, height, distance, softness, beam. Footlights can be added and taken away |
| the camera of the picture | `the picture is taken from here`: with its lens, focus and light. Lamps and creature stay as they are seen |
| keep it | `keep the changes`: into `scene.json`, **for this picture alone**; the set is laid out again (about three seconds) and the picture of the list taken again. `as it was` throws the changes away |

- What was not kept yet is still there after a look at another picture or another tab, until the window is closed. The file before the last change is `cache/sets/<Family>/<Name>/scene.before.json`.
- The fire of a brazier, its sparks and the coals under a cauldron go where it goes, and go out with it. Flames are part of their piece.
- A set that was laid out again by somebody else comes into the open window by itself, seen from where the camera is; what was not kept yet is put back on it.
- `one more`, `add a piece` and `take a picture` keep the changes too: they need the file.
- Something that shall change in all pictures (a wall, a pillar) is changed in the set part of `scene.json`, then `compose.py` for all.

Tests: `Tools/mesh-venv/Scripts/python.exe -m unittest discover -s Pipeline/screenshots/tests`. Those of a whole set run only where a creature has a `scene.json` and its biome has its kit.
