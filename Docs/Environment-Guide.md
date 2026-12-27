# Levels, open maps and their props: from an idea to a place one can walk

How a level of rooms, an open map and the pieces that fill them are made. The order of the work for a session is the skill [environment-production](../.claude/skills/environment-production/SKILL.md);
the props have their own guide, [Props-Guide.md](Props-Guide.md).

"The owner" is the person who orders the work and accepts it. Your places live in `Environments/<Name>/` ([what goes where](../Environments/README.md)).

## Which work is it

| The order | Route |
|---|---|
| a dungeon, an interior, an arena | blocks that connect: "A level of blocks" below |
| a country to roam, an open map | the country first, then stretches: "Open map" below |
| props, or the pieces of a new biome | "Pieces and props" below |
| a place for the photographs of one creature | [Screenshots-Guide.md](Screenshots-Guide.md) |

None of them goes through the production runner, a recipe or the panel.

## A level of blocks

| | |
|---|---|
| **Objective** | a level of connected blocks, seen from the game camera, that a party can walk from the entrance to the boss |
| **Trigger** | the owner asks for a level, an arena or a place for a photo session |
| **Responsible** | the session that makes it takes the open decisions; the owner chooses the concept and plays the level |
| **Goes in** | concept image, theme, creatures that live there, the game's camera and party size |
| **Comes out** | a level and its block Blueprints in `/Game/<Level>/`, the scripts that build them, photos of every room, a plan document |
| **Done when** | the plan check and the walk check pass, every room has a photo from the game camera that was looked at, and the owner has walked it from start to boss |

### The idea in one paragraph

The level is **written, not placed by hand**. A small grammar says how stones become walls, stairs and arches; each room is a function that uses it; a plan says which room meets which.
Scripts check the plan, walk it and build it in Unreal. So a note like "too narrow" is a number changed in one place, and the whole level is built again.

### Steps

Each step ends with something that is looked at. A step that fails is fixed before the next one starts.

| # | Step | How | Evidence |
|---|---|---|---|
| 1 | **Concept** | a few images of the place from the game camera, made by GPT like every picture ("Concept pictures" below); the owner picks one | the chosen image and its prompt |
| 2 | **Numbers of the game** | write them down before the first stone: camera angle and distance, party size, width of a road and of a door, step between levels, size of the boss floor | a table in the plan document |
| 3 | **Kit of stones** | a few dozen pieces with worn edges, several variants of each; large natural pieces with Direct3D-V3 1.1 on your own computer, like the props ("Pieces and props" below); every piece in metres | the kit in clay |
| 4 | **Block standard** | grid, heights, and two or three kinds of doorway (sockets). Two blocks join when their sockets meet at the same point and level, are of the same kind and face each other | the table in the plan document |
| 5 | **The road** | the rooms in order, each with a level, a size and **one thing that happens there**; a main road, branches with a reward at the end | the table of rooms and a map with heights |
| 6 | **Blocks** | one function per room, written with the grammar. Walls tall on the sides far from the camera, low on the near sides | grey preview from the game camera |
| 7 | **Check the plan** | sockets meet, rooms do not share ground, no room is cut off, no door opens to nothing | the check prints no fault |
| 8 | **Walk it** | a script follows every walk line in small steps (25 cm): floor underfoot, nothing between knee and head, and the free width | blocked points: 0; list of the narrowest places, each on purpose or fixed |
| 9 | **Build in Unreal** | one Blueprint per block, stones as instances, lights inside the block, one arrow per socket | the level opens and every block is in its place |
| 10 | **Hero and camera early** | a base character with the real game camera, before any decoration | the owner walks |
| 11 | **Light** | see below | brightness measured on the photos |
| 12 | **Clear the view** | what stands between the camera and the hero disappears; what is built above the hero disappears whole | photos from under the bridge and behind walls |
| 13 | **Props** | rooms get objects that say what they were for; ruin strewn over open floor, away from the walk lines | each prop looked at in the engine |
| 14 | **Creatures** | the blocks carry marks (pack, elite, nest, boss); a script stands creatures on them, traced to the floor | none floating, none in a wall |
| 15 | **Review** | a photo of every room from the game camera, on one sheet; then the owner plays | the sheet, and the owner's notes answered one by one |

Never touch the level or its assets while someone is playing it: the scripts wait for the end of the session.

One folder per level, in `/Game` and in `Environments/`: a room or an arena of it never gets a folder of its own.

### The plan as a file

Everything that shows, checks or builds a level reads one file, `Project/level/level.json`, metres, Z up:

| Key | Holds |
|---|---|
| `blocks` | name: `{"placements": [{"mesh", "loc": [x, y, z], "rot": [w, x, y, z], "scale": [x, y, z], "group"}], ...}`; a block may also carry its lights, marks, walk lines and sockets |
| `instances` | `[{"name", "block", "at": [x, y, z]}]`: which block stands where |
| `ground` | how high the ground lies that the pieces are partly sunk into. Without it the viewer puts its ground under the lowest point, and the house hovers |
| `rock`, `lava` | placements beside the rooms, optional |

The meshes are `SM_<Name>.npz` in the kit folder, with `v` (points), `f` (triangles), `n` (normals) and `c` (cavity, worn edge, heat). The whole level in UzCatalog:

```bash
Tools/mesh-venv/Scripts/python.exe Pipeline/panel/level_scene.py --out SCENE.glb --level Environments/<Name>/Project/level/level.json --kit Environments/<Name>/Project/level/kit --props Environments/<Name>/Props
```

### Numbers that worked

Camera about 19 m away and 52 degrees down, party of five.

| What | Value | Why |
|---|---|---|
| Doorway, common and great | 7.2 m and 10.8 m clear | a doorway drawn by eye is too narrow for a party |
| Open floor, walk line to the nearest solid thing | 3.7 m | five people side by side do not get stuck on a pillar |
| Narrow on purpose | 3.5 to 4.5 m, short, few | tension on a stair or on a broken bridge |
| Boss floor | 64 m across | room to dodge |
| Grid; step between levels | 4 m cells, 2 m snap; 2 m | a single stair block joins any two neighbouring levels |
| Shape of the road | 14 main stops, 5 dead-end branches | a main road is easy to follow and a branch is a reward |

**Heights are what make it a place.** The road goes down all the way, the great bridge passes over ground that is walked later, and the boss can be seen from above long before the player reaches it.

Lessons with the details: [the room is written and measured for the party](Lessons/level-written-room-measured-for-the-party.md), [what covers the hero disappears](Lessons/level-hide-what-covers-the-hero.md).

### Light

1. **Measure what you want to look like.** `python Pipeline/environment/level/measure.py PICTURE ...` reads median, darkest and brightest part of a picture, and how the light falls from the centre to the edge. Run it on
   the references, then on your own photos. For a dark dungeon a median of 12 to 25 (of 255) was right.
2. **Dark first, then islands.** Weak neutral fill, a faint cold light from behind to cut the shapes, manual exposure. Then fires, each lighting only its own patch.
3. **The hero carries a light.** A soft shadowed one above the head: the player is always readable and the edge of the screen falls into the dark.
4. **What glows lights only what is near it.** Lava that tints everything reads as a filter.
5. **Dirt and air:** ash, soot, damp patches, thin mist, embers. A puddle is flat: remove the relief of the stone under it.

Lesson: [light is measured, and it is islands](Lessons/level-light-is-measured-islands.md).

### Concept pictures

- **One picture of the whole place first.** It is approved, and then goes with every other view as its reference: rooms made one by one from words do not belong together.
- **Proposals to choose from are pairs:** the place from outside, then its main room made with that picture as reference. Three pairs that differ in one strong idea each were enough for a choice at the first look; the chosen
  pair is the reference of all pictures of detail.
- **Three parts in every prompt:** what this view shows; what is the same in all of them (materials, age, light, palette), word by word; the camera, from the game's angle, and the line that it is
  built from a kit of repeating pieces, so that what is drawn can be built.
- **The command:** `python Pipeline/generation/generators_3d.py gpt-image`; the 3D generators never make pictures.

## Pieces and props

**Sort the list before a picture is made.** What it saves is time and paints, in this order:

| Where a piece comes from | For what | Example |
|---|---|---|
| **Reuse** | what a kit or `SmartMaterials/` already has | a second biome takes blocks, chains and crates from the first |
| **Script** | what is square or repeats, and what is small and many | wall sections, gate leaves; boulders, slabs, grass, twigs |
| **Generator** | what is grown, broken or bent | trees, cliffs, bones, a wagon, statues |

**The generator is Direct3D-V3 1.1 on your own computer,** then TRELLIS.2, a paid service last. It costs no credits, so each piece gets its own pictures and a generation of its own, with the whole detail for itself. On broken stone and bark look at the surface first: TRELLIS.2 was the sharper one there (`--again --trellis`). How to install it, its limits and its
faults: [local3d](../Pipeline/generation/local3d/README.md).

**Before it, the pre-high:** the whole place stands in UzCatalog as a sketch before the first high, each piece a stand-in of its true size in flat colours, the houses with their rooms, the animals. The owner
judges the composition before the graphics card has worked an hour, and every piece is then replaced there by its newest state until the finished one (`level_scene.py --sketched`).

**What made the sketch of a large building pass** (a castle of 58 rooms, about 7,700 placed pieces, accepted at once; the version before it, 26 rooms and plain boxes for furniture, was called too simple):
- **The map is one table** (rooms with their box, floor and height; passages with their place and width). Walls, doors, roofs, drawing and checks are all built from it, so more rooms are more lines.
- **A thing without a picture gets its own shape,** not a box: some 80 pieces of furniture from boxes, turned bodies and rods in one file. A picture is cut out and given depth only for what is seen from the front, against a wall or hanging (cabinets, mirrors, banners, tombstones); a bed, a table or a chair cut from its picture is a solid block when the rooms are seen from above, and keeps its own shape. Check: all stand-ins drawn on one sheet from half above, before the place is built.
- **Rooms are furnished twice:** the few things that tell what the room is, by hand; then a list per room that fills every free stretch of wall and leaves out doors, stairs and what already stands.
- **Three views in the viewer:** whole; opened like a doll's house (no roofs, no chandeliers, all walls cut to one even height of about 10 m); what lies under the ground. Without the cut nobody sees the rooms.
- **Miniatures from one sheet are the best stand-ins,** once the pictures exist: twenty pieces cut out onto one plain sheet (5 by 4, wide gaps), one paid generation without texture, parted by the cell in which the
  middle of each connected body lies, coloured from the sheet itself. 94 pieces came from five sheets, none missing or grown together. Each is set to its true size on every axis, which only a stand-in may be.
  From one front picture the back is flat: what is seen from all sides (towers, pillars, bushes) is mirrored behind its front, set upright first; a table top or a figure is not. Run the check of supports again
  afterwards: roofs of towers now lie behind their parapets, piers end in a point. Never the finished piece: that is made alone, on your own computer.
- **A stand-in that looks like a mistake is left out:** cut-out rock slabs against a cliff read as pieces that hang there. The colours are a little lighter than the pictures, because the studio throws no light back between walls.
- **The checks of [level-touching-is-not-standing](Lessons/level-touching-is-not-standing.md) with every build,** and a look at each room by itself before it is shown.

**The order that costs least:**

1. One picture per piece by GPT (`pictures.py`), the object alone and whole on plain light ground, shown to the owner. Nothing is generated before the yes; geometry only.
   Look at the image mode of every file that comes back: some come cut out, with an alpha channel, and look black with a glow. They are laid on the plain light grey of the others by script, not paid for twice. The words name what must not be there: "curtain in the wind" brought its whole window; "only the curtain and its rod, no window, no wall" is asked for from the start.
   After it GPT makes the other sides of a thing that does not look alike from all of them; then all four are straight, level views ([local3d](../Pipeline/generation/local3d/README.md), "Make a prop").
2. Its line in `props_tables.py`, then `make_props.py NAME ...`: high in metres, front to -Y, low with one UV island per physical part, substances. One command, about 10 minutes a piece, half of it on the graphics card.
3. **Look at the form from four sides.** The generator invents what the picture does not show: a bent axle, a leg too many. Generate it again from clearer pictures, or build it by script. It must also **stand level**
   (`TURN` in the table), and what a house is built of must have its module along every axis (`FIT`): the table's line sets only one measure, and beams came twice as thick as asked.
4. Stand-in paint on the vertices, called a stand-in: the place is laid out and lit with it while the rest is made.
5. **Two looks before the first bake,** all pieces in one go: the substances from two sides (`areas.py`), the flat colours on the raw high beside the picture (`try_paint.py`, ten seconds for three pieces). Found after the
   paint, the same mistake costs three to five minutes, and the bake too when it is a substance.
6. Bake and paint in lanes: `finish_all.py` bakes, paints and delivers what is ready and gives the turn back after each piece; the file `Temp/finish.stop` stops it.
7. Each finished piece beside its picture (`publish.py`), and it shows in UzCatalog at once.
8. Its materials into `SmartMaterials/<Biome>/`.

**One package at a time:** a package is a group of pieces that belong together (table `PACKS`), and every piece of it is finished before the next one starts, its generation included. `make_all.py` and `finish_all.py`
work on the open package only.

**Faults of the generator that a script takes out.** Look for them before the bake; each one costs a paint otherwise.

| Seen | Cause | Cure |
|---|---|---|
| Lines like the rings of wood on cloth and other almost flat sheets | the surface climbs the cells of the generator in steps of a few millimetres | `soft.py NAME cloth` on the high |
| Twigs and pins that hang in the air beside a tree or a cart | parts the generator left loose | `loose.py NAME`, then `--drop`; only `prop_final.py` and the picture are due again |
| A low of hay or straw full of thorns | the low is laid back on stalks finer than its triangles | the name in `COMBED` of `props_tables.py`: a smooth body, the stalks stay in the bake |
| Grain that lies across a ledge, a brace or a shingle | the way of the wood is read on the form, and a board that lies on others takes theirs | the way said by measure: the function `way` in `props_tables.py` |
| Hoops, cranks and backs in the wrong substance | the picture shows one side only | rules in metres, the function `rules` in `props_tables.py`, read on `close_view.py` and `grid_view.py` |
| Posts, a drum or a wall crumpled in the low, though the high is good | they are hollow with a skin inside, and half of the triangles go there ([lesson](Lessons/generation-local-mesh-is-hollow-inside.md)) | the name in `HOLLOWS`: solid everywhere but round the points named (the shaft of a well, a bucket) |
| A hole in the side of a low that is whole in the high | the form reached the edge of the grid it is computed on, and the surface stays open there | cured in `prop_high.py`: three cells at every side of the grid are kept empty. To find one, count the edges with a single face: a closed prop has none |
| A line straight across a leg or a post, with other wood above and below it | where a brace meets the leg the form is no bar any more, and the way of the grain falls back on that of the whole region | cured in `paint.py`: such a point goes on as the nearest sure one of its region. To see it, look at one leg with `rule_view.py` |
| Wood like corduroy, in patches, on short logs or a pile | a short log has no clear long side, so the way of the grain was guessed face by face | give the ways by hand (the logs lie along y, the posts stand); a sawn end gets rings round its heart, seen in the colour and only a little in the relief |
| Grain across a post, a rung or the rim of a wheel, found only after the paint | a short or bent part falls back on its neighbour | before the paint of every wooden piece one picture with a colour for each direction, from five sides; what is wrong is set right by hand |
| Upright stripes across the top of a wheel's rim | the rust of the tyre was drawn running down, and a wheel turns | on a piece whose iron turns the rust lies round the iron, not under it |
| Fine lines across a post, seen in the relief and not in the colour | the grid of the generator cuts a slanting post into steps, and the bake keeps every step | average the high only along the post, so that its corners stay; averaging in every direction broke up thin rails. Take out the faces it crushes: a point without a normal stops the bake |
| Outlines with corners: rope, buckets, round stones | too few triangles: edges of 6 to 19 cm | `TRIS` in `props_tables.py` so that an edge is about 3 cm where the form is round; a well went from 24,000 to 40,000 and only then had round hoops |

**A sheet of 4096 is not yet a sharp paint.** A paint exported at 4096 looks like one of 2048 when its masks were computed at 2048 and its photographs laid at 512, and when many flat colours, one on the other, bury the
photograph. The scripts compute everything at the size of the sheet and lay the fine grain of the photograph over the flat colours, darker in its hollows, lighter on its tips. Compare two paints at arm's length in the
Render mode, not at full view: there they look the same.

**At least 10 pixels a centimetre** for what is sold or seen from close: `Tools/mesh-venv/Scripts/python.exe Pipeline/environment/texel.py <Name>` names the dullest pieces first. From about 10 m2 of surface on, a piece has two
layers: its own map for form and large wear, and a tiling detail of its substance (`AGENTS.override.md` section 3).

Commands, budgets and the files of `Final/`: [Props-Guide.md](Props-Guide.md). Every script with its command: [Pipeline/environment/README.md](../Pipeline/environment/README.md).

## Every piece fixed to what carries it

Nothing floats. A plan knows where a piece stands, not how its finished underside looks: on one farm 133 of 324 pieces were more than 2 cm off, whole roofs of shingles hung 5 to 15 cm over their beams, and all fences
19 cm, because the finished fence has its feet above its origin. So nobody looks for it by eye: a script does it.

[`Pipeline/environment/settle.py`](../Pipeline/environment/settle.py) is the last step of the plan, before the catalogue and before the engine. It reads the real meshes and knows seven ways:

| Way | For |
|---|---|
| `rest` | furniture, barrels, carts: down until it touches, tilted a little until it stands on three points |
| `root` | posts, trees, boulders, heaps: upright, as deep as it needs |
| `hang` | under a beam |
| `hook` | a lantern, on an iron hook of its own |
| `wall` | a rack, sideways to the wall |
| `lay` | shingles on their rafters |
| `fixed` | carpentry and masonry: only pulled together where it misses by less than 15 cm |

Then it goes from the ground along everything that touches and names what it does not reach, and what stands half over an edge. A map says in a table which piece has which way. The plan stays as it was written; a piece with
a new form finds its place again when it is run again. **A level with a fault left in the list is not shown.**

For a level written as a plan, with the ways in `Project/level/settle.json` (its docstring shows the keys):

```bash
Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/settled.py Environments/<Name>
```

It writes `level-settled.json` beside the plan, the file for the catalogue and the engine, and ends with 1 while a fault is left. It takes the ground of each block as flat; on hills call the module with a ground of your own:
`rows, faults, moved = settle.settle(rows, shape, ground, how, iron, beside)`.

## Open map

### The base comes first

An open map is played with the camera behind the character. Dressed ground that is almost flat has no depth, no limits and no way to be read; so the base of the whole map is made, checked and walked before the first prop.

- **Storeys:** three to five in every region, clearly parted, with cliffs between them and ramps that join them. A road joins two storeys, large ground has two ways out, and nobody walks endlessly in a straight line.
- **Open ground has storeys too,** like a rice field: wide terraces that follow the land, low steps between them, high cliffs between the great storeys, in harmony with the land.
- **Each level is flat:** nothing in the ground higher than a hand. Movement is easier, breaks less, and spells look better. Height is gained on ramps and nowhere else.
- **Built from reusable blocks on a grid,** so that the map is changed by changing a number. No ground is sculpted for one place.
- **Finished cliffs:** scree at the foot, a face with shelves, an edge at the top.
- **Where the player can and cannot go is decided by the ground,** and computed on the whole map: nobody leaves the country, falls into the void or gets stuck in a hole.
- **Depth in every direction:** something near, at half distance, far, and ranges beyond the edge of the map.

| What | How it is built | How it is judged, on the whole map |
|---|---|---|
| Storeys | the great shape is a number of storeys of 24 m, cut by water; every place has its storey in the table | levels of more than 3 % of the ground in every region |
| Terraces | the ground is a number for every corner of a grid of 8 m: how many steps of 4 m it lies up. Six steps are a storey. Two edges never run closer than 48 m, or they come together to one higher cliff. A terrace smaller than a hectare goes to its neighbour | metres one walks straight on before the ground steps up or down |
| Flat ground | squares of 8 to 64 m with bumps of a hand's height | - |
| Ways | few and natural: bent slopes of rubble, broad fans, paths and rock steps, 18 kinds from one to six steps high, at the angle the cliff has there; nowhere steeper than 1 : 2.9. First what joins the fields, then another only between large fields and 420 m from the first. What still hangs together with nothing gets a stair of terraces | every place and gate reached on foot; the number of them |
| Cliffs | blocks of 4 and 12 m, straight, corner outwards, corner inwards, several rocks of each shape, a foot of scree of its own. Over them stand real rocks: walls, corners, rubble at the foot, stones on the edge, crags in the mountains. The block stays under them: it is what one stands on and what closes every gap | nobody climbs them |
| Edge of the country | a cliff of 52 m right round without a ramp, a second one behind it, then mountains of 54 degrees at most, whose lower border lies hidden in the rock; valleys only at the passes, 850 m long | no ground one gets to that has nothing beside it |
| Holes | filled up, or a stair | ground one falls into and cannot leave |
| Water | lies 0.6 m under the next step, so that one swims to the shore and climbs out; roads cross it on decks | - |
| Horizon | tables and towers of rock every 360 m or more, mountains of the edge, ranges outside the map up to 16 km | layers one behind the other, from 600 points in 16 directions |

**The blocks:** where two blocks meet, every cliff has the same profile, so any piece fits beside, over and under any other; what a piece has of its own lies further in. A cliff may cross the side of its
block 2, 4 or 6 m along it: with 27 shapes instead of three a wall winds like a real one and still stands on the grid. One material wears them all: it takes rock and ground from the place in the country, so a block can be
moved anywhere. Each piece has a hem that runs in behind its neighbour, because far away Unreal's Nanite draws every piece a little smaller and daylight comes through between them.

**The rocks over the cliffs:** every step of cliff is followed along its edge. Pieces overlap by a fifth, the kind of rock changes every 40 to 110 m, landmarks stand 240 m or more apart, and a rock is sunk by a tenth to
three tenths of its height. Rocks are moved, turned and scaled as a whole, never bent.

**A mountain is never steeper than its grid can draw:** on points every 4 m a wall of 70 degrees or more becomes a row of saw teeth. What is steeper is built from blocks and rocks.

**The check** lays the real meshes of the blocks and looks at the ground they make, a point every metre. It does not read the plan, so it finds what the plan got wrong, such as a ramp whose foot stands in the mountains of
the edge. A player in it walks up what rises 0.75 m in a metre, falls from any height, swims, climbs out of water that lies less than 0.8 m under the shore, and never climbs a cliff.

**The order:** the country, the check, the owner walks it in Unreal with a character and the camera behind it, yes; then stretches, props and detail.

### How it is made

- **Two layers.** The country, made from tables of regions, places and roads and made again when a table changes; 8 x 8 km is the widest single landscape of Unreal at 1 m. Then the dressing, one stretch at a time at its true
  place, each shown to the owner before the next.
- **Every region has its own ground, colour and pieces,** and one landmark stands in the middle of all of them. Every place has one thing that happens there, like a room.
- **Roads** are looked for on the finished blocks, over flat ground and ramps, and join a road that is already there; a deck where there is water or nothing. Mountains keep away from places.
- **Along a road a thing is placed by metres from its start and metres from its middle:** when the road moves, its lamps and walls move with it.
- **Plants** are real blades and leaves or cards, made once for every engine; in Unreal heavy vegetation goes through Foliage or PCG, never as single actors (`AGENTS.override.md` section 2). Scripts: `Pipeline/environment/foliage/README.md`.
  A generator makes a good trunk and no usable leaf: the trunk stays as generated, everything thin is grown from sheets that all plants of a biome share, and a species is one entry with numbers in the recipe book. Look at plants in the running
  game, not in pictures of the editor: those have neither wind nor the temporal filter, and far grass looks like noise in them. On an RTX 4090 at 1920 x 1080 the plants of a meadow with the edge of a wood took 1.6 to 3.4 ms a frame, shadows
  included; a weaker card has not been measured.

## Mistakes already paid for

| What was seen | Cause | What to do |
|---|---|---|
| An open map with thousands of pieces that still felt empty | it was dressed while its ground was a plain one could leave | "The base comes first": storeys, limits and horizon, computed and walked, before the first prop |
| A finished-looking dungeon nobody could walk in | the hero came after the scenery | step 10 comes early, and is tested in play |
| Places too narrow to pass | rooms were drawn by eye | the party's width is written down first, and the walk check measures it |
| The player hidden under a bridge | a bridge over a road covers the hero | step 12; mark every block built over a walkable level |
| Light that is not that of the reference | tuned by taste | measure reference and photo with the same script |
| Props that look stylised instead of realistic | the brief of the pictures asked for a sculpture | [Props-Guide.md](Props-Guide.md), section 1 |
| Finished pieces, and the scene still shows the temporary paint | the list of the catalogue still named the stand-ins | each piece goes into it as soon as it is finished |
| Walls and gates that fall to one side | a generator takes the perspective of the picture into square shapes | square and repeating architecture is built by script; the generator makes what is grown or broken ([lesson](Lessons/props-square-by-script-grown-by-generator.md)) |
| Blue edges, a bar in stone, a band in wood after the paint | colours and substances were first looked at on the painted piece | both are looked at before the first bake ([lesson](Lessons/props-colour-and-substance-before-the-bake.md)) |
| The maps part of the catalogue shows only the props | the catalogue lists only the scenes it is told about | write `Environments/<Name>/catalog.json`: the level and every kind of piece ([README](../Pipeline/panel/README.md)) |
| The number of triangles of a level did not fall after the lows were made | the list named the sculptures, not the meshes of the game | `low` and `props` in `catalog.json`; one level read 4.1 billion triangles before and 44.7 million after |
| Houses that hover over the ground in the viewer | the plan did not say how high its ground lies | `ground` in the plan |

## Limits

- **The grammar of a level is written for the level.** The steps, numbers and checks above are the method; the scripts that lay the stones of the rooms, the timber of the houses and the blocks of an open map, and those that
  build them in Unreal, are not in this repository. The plan format, `settle.py`, `settled.py`, `texel.py`, `measure.py` and the catalogue are.
- Frames per second of a whole level were not measured.
- The plan is written by hand. A generator that draws other levels from the same blocks does not exist yet; the sockets already carry what it needs.
