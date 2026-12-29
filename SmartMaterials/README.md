# SmartMaterials

Recipes of painted materials: one folder per theme, and in it one folder per material with its `material.json`. A paint starts from here and leaves its new
materials here. The recipes come from finished models; the swatches, the UzPainter projects and the previews are not in the repository (about 9 MB per swatch), and are made
on your computer when you want them.

**To choose a material:** find it in the [index](#index), by kind of surface or by theme, read "Not for", then open its `material.json`, which
has every layer. The materials of another theme may be used too. Prefer "approved", then "passed the gate"; "not judged" means that nobody but its producer looked at it.
A mask in the column "Masks the creature gives" has to be made on the creature: without it the layer that needs it stays black.

## Use a material

1. Open `material.json`. The layers stand from bottom to top; every size (`tile_cm`) is in real centimetres. `extent_cm` is the size of the model it was made on: on a much bigger or smaller one the
   tiles of skin and muscle grow or shrink with it, the tiles of wood, cloth and iron do not.
2. Copy the layers into the region of your paint, `stack.json` of `Pipeline/creature/uz_paint.py`. The method is `.claude/skills/pbr-painting/SKILL.md`.
3. Make the swatches the layers name (below) and the masks under `slots`.
4. Set the colours to those of your own approved concept. The layers, masks and roughness are what is worth copying.

## The swatches

A layer of type `swatch` needs three pictures with the same name: `<swatch>_tile.png` (colour, seamless), `<swatch>_rough.png` and `<swatch>_height.png` (16 bit). Where the layer has `base_darken`, only the relief of
the swatch is seen.

- **Plain substances** (iron, stone, wood, rope, cloth, bone, wax, clay, bronze, resin, crust, hide, horn ...): `Pipeline/environment/props/swatches.py` asks GPT for one flat photograph and makes the three files from it. It needs one
  of the two image routes of `INSTALL.md`:

  ```bash
  PROPS_HOME="Environments/<Name>" python Pipeline/environment/props/swatches.py stone wood iron      # into Environments/<Name>/Concept/Swatches/
  ```

- **Skin, muscle, membrane, burnt crust of a creature:** the prompt of a swatch in `.claude/skills/pbr-painting/REFERENCE.md`, with a crop of the approved concept, into `Creatures/<Family>/<Name>/Concept/Swatches/`; the same script makes the
  relief and the roughness when the substance is written into the table `SWATCHES` it describes.
- **The size must be true:** the picture shows as many centimetres as `tile_cm` says.

## Where a new material goes

`SmartMaterials/<Theme>/<Name>/`, one level of themes and nothing below it but the material.

| Theme | Holds the materials made for |
|---|---|
| `Demon` | creatures of flesh, hide, claws, burnt plates and embers |
| `Volcanic` | scorched stone, wood, sulphur and ash of a burnt land |
| `Animals` | farm and wild animals: coats, horn, hooves, feathers, eyes |
| `Common` | no world in particular: plain iron, wood, wool, leather and the like, that any theme can use as they are |

- **Which theme:** the world the material was made for, as the catalogue groups it (`Environments/biomes.json`). A new world gets its own folder and its own line here.
- **When it is `Common`:** nothing in it tells the world it came from. Blood or soot that comes only through a mask the model gives does not count.
- **A second theme uses it:** the material moves to `Common`, whole and with the same name. Search the old path in the guides, then run
  `make_index.py`.
- **Name:** two or three English words for the surface, `Like_This`, never the creature or the theme; one name only once in the whole library,
  because the scripts find a material by its name in any theme.
- **What a `material.json` holds:** `name`, `title`, `group`, `use`, `not_for`, `status`, `region`, `extent_cm`, `slots`, `layers`; optional `starts_from`, `note`, `variants`, `own_masks`.
- **Kind of surface:** `group`, one of `Skin and hide`, `Membranes and wings`, `Flesh and mouth`,
  `Teeth, horn and claws`, `Plates, shell and crust`, `Metal`, `Wood`, `Stone`, `Cloth and leather`, `Glow`.
- **`status`:** `approved` (the owner said so), `passed the gate` (the review of the painted model), `not judged`.

## Files

In `SmartMaterials/<Theme>/`:

| File | What it is | In git |
|---|---|---|
| `<Name>/material.json` | the source: layers bottom to top, masks, sizes in centimetres, what each slot is | yes |
| `<Name>/swatches/` | the pictures of its layers, unless they stay with a creature | no |
| `<Name>/<Name>.uzp` | the same material as a UzPainter project: one group of editable layers, the swatches inside the file | no |
| `<Name>/preview.png` | the material on our shader ball, picture taken by UzCatalog | no |
| `<Name>/<Name>.glb` | the painted ball, to turn in the viewer: `UzCatalog.exe --model SmartMaterials/<Theme>/<Name>/<Name>.glb` | no |
| `<Name>/uzp-report.json` | the layers made, and those left out with the reason | yes |

At the root: `build_uzp.py`, `make_index.py` and `_ball/`, the shader ball.

- **The ball, once:** `Tools/mesh-venv/Scripts/python.exe SmartMaterials/_ball/make_ball.py` makes the mesh and its bake with UzToolbox. A `symbol.png` of your own beside the script is raised in the medallion.
- **Project and preview of a material:** `python SmartMaterials/build_uzp.py Name [Name ...]`, the name without its theme, one at a time, no window. It looks for the swatches in `<Name>/swatches/`, or in the folder given with
  `--swatches DIR`, and names the ones that are missing.
- **What a `.uzp` cannot do yet:** go into another project. UzPainter has no smart material format; a creature is painted from `material.json`.
- **Grunges:** everything these recipes ask for, `cracks_leather`, `noise_clouds`, the ambient occlusion generator and the blur over a mask included, is accepted under the production profile `uzp-production-1`. A mask that a build does not know
  leaves its layer black, and `uzp-report.json` names it.
- **Slots** (`[slot root] Dark gum at the talons`): masks only a creature can give. In the project they are black, so the preview does not show them.
- **Index:** `python SmartMaterials/make_index.py` writes it from the `material.json` files; `build_uzp.py` runs it at its end. It stops when a
  material lies outside a theme folder. `--check` tells whether it is up to date.

## Index

<!-- index: written by make_index.py, do not edit by hand -->

### By kind of surface

| Kind | Materials (theme) |
|---|---|
| Skin and hide | [`Greasy_Fleece_Locks`](Animals/Greasy_Fleece_Locks/material.json) (Animals), [`Layered_Feathers`](Animals/Layered_Feathers/material.json) (Animals), [`Pebbled_Muzzle`](Animals/Pebbled_Muzzle/material.json) (Animals), [`Ragged_Long_Coat`](Animals/Ragged_Long_Coat/material.json) (Animals), [`Red_Comb_Skin`](Animals/Red_Comb_Skin/material.json) (Animals), [`Rusty_Bristle_Hide`](Animals/Rusty_Bristle_Hide/material.json) (Animals), [`Scaly_Bird_Leg`](Animals/Scaly_Bird_Leg/material.json) (Animals), [`Shaggy_Dark_Coat`](Animals/Shaggy_Dark_Coat/material.json) (Animals), [`Short_Black_Coat`](Animals/Short_Black_Coat/material.json) (Animals), [`Short_Patched_Coat`](Animals/Short_Patched_Coat/material.json) (Animals), [`Soft_Pored_Skin`](Animals/Soft_Pored_Skin/material.json) (Animals), [`Wet_Pig_Snout`](Animals/Wet_Pig_Snout/material.json) (Animals), [`Ashen_Skin`](Demon/Ashen_Skin/material.json) (Demon), [`Cold_Ash_Hide`](Demon/Cold_Ash_Hide/material.json) (Demon), [`Folded_Burnt_Hide`](Demon/Folded_Burnt_Hide/material.json) (Demon), [`Newborn_Skin`](Demon/Newborn_Skin/material.json) (Demon), [`Pale_Veined_Hide`](Demon/Pale_Veined_Hide/material.json) (Demon), [`Violet_Net_Hide`](Demon/Violet_Net_Hide/material.json) (Demon), [`Wet_Flesh`](Demon/Wet_Flesh/material.json) (Demon) |
| Membranes and wings | [`Hairy_Ear_Skin`](Animals/Hairy_Ear_Skin/material.json) (Animals), [`Blood_Ear_Membrane`](Demon/Blood_Ear_Membrane/material.json) (Demon), [`Blood_Red_Wing`](Demon/Blood_Red_Wing/material.json) (Demon), [`Brood_Egg_Shell`](Demon/Brood_Egg_Shell/material.json) (Demon), [`Brood_Membrane`](Demon/Brood_Membrane/material.json) (Demon), [`Brood_Resin_Web`](Demon/Brood_Resin_Web/material.json) (Demon), [`Taut_Membrane`](Demon/Taut_Membrane/material.json) (Demon), [`Wing_Skin`](Demon/Wing_Skin/material.json) (Demon) |
| Flesh and mouth | [`Amber_Level_Eye`](Animals/Amber_Level_Eye/material.json) (Animals), [`Dark_Animal_Eye`](Animals/Dark_Animal_Eye/material.json) (Animals), [`Orange_Bird_Eye`](Animals/Orange_Bird_Eye/material.json) (Animals), [`Black_Wet_Eye`](Demon/Black_Wet_Eye/material.json) (Demon), [`Mouth_Lining`](Demon/Mouth_Lining/material.json) (Demon), [`Pit_Rim`](Demon/Pit_Rim/material.json) (Demon), [`Small_Pale_Eye`](Demon/Small_Pale_Eye/material.json) (Demon), [`Twisted_Sinew`](Demon/Twisted_Sinew/material.json) (Demon), [`Wet_Gum`](Demon/Wet_Gum/material.json) (Demon), [`Wet_Muscle`](Demon/Wet_Muscle/material.json) (Demon) |
| Teeth, horn and claws | [`Pale_Grained_Horn`](Animals/Pale_Grained_Horn/material.json) (Animals), [`Ringed_Dark_Horn`](Animals/Ringed_Dark_Horn/material.json) (Animals), [`Worn_Cloven_Hoof`](Animals/Worn_Cloven_Hoof/material.json) (Animals), [`Old_Dry_Bone`](Common/Old_Dry_Bone/material.json) (Common), [`Blood_Ivory`](Demon/Blood_Ivory/material.json) (Demon), [`Bloody_Claw`](Demon/Bloody_Claw/material.json) (Demon), [`Bloody_Fangs`](Demon/Bloody_Fangs/material.json) (Demon), [`Burnt_Banded_Horn`](Demon/Burnt_Banded_Horn/material.json) (Demon), [`Burnt_Broken_Rib`](Demon/Burnt_Broken_Rib/material.json) (Demon), [`Clean_Dark_Claw`](Demon/Clean_Dark_Claw/material.json) (Demon), [`Crowded_Bloody_Teeth`](Demon/Crowded_Bloody_Teeth/material.json) (Demon), [`Dark_Horn`](Demon/Dark_Horn/material.json) (Demon), [`Old_Clean_Ivory`](Demon/Old_Clean_Ivory/material.json) (Demon), [`Ringed_Copper_Horn`](Demon/Ringed_Copper_Horn/material.json) (Demon), [`Weathered_Wing_Bone`](Demon/Weathered_Wing_Bone/material.json) (Demon), [`Giant_Split_Bone`](Volcanic/Giant_Split_Bone/material.json) (Volcanic) |
| Plates, shell and crust | [`Brood_Nest_Crust`](Demon/Brood_Nest_Crust/material.json) (Demon), [`Burnt_Crust`](Demon/Burnt_Crust/material.json) (Demon), [`Charred_Leaf_Scales`](Demon/Charred_Leaf_Scales/material.json) (Demon), [`Charred_Skull`](Demon/Charred_Skull/material.json) (Demon), [`Chipped_Slate_Plate`](Demon/Chipped_Slate_Plate/material.json) (Demon), [`Cracked_Charcoal_Slab`](Demon/Cracked_Charcoal_Slab/material.json) (Demon), [`Dark_Chitin`](Demon/Dark_Chitin/material.json) (Demon), [`Young_Charred_Plate`](Demon/Young_Charred_Plate/material.json) (Demon) |
| Metal | [`Butcher_Blade_Iron`](Common/Butcher_Blade_Iron/material.json) (Common), [`Rusted_Iron_Plate`](Common/Rusted_Iron_Plate/material.json) (Common), [`Rusty_Forged_Iron`](Common/Rusty_Forged_Iron/material.json) (Common), [`Tarnished_Bronze`](Common/Tarnished_Bronze/material.json) (Common), [`Iron_Gate_Sheet`](Volcanic/Iron_Gate_Sheet/material.json) (Volcanic) |
| Wood | [`Bloody_Grip_Wood`](Common/Bloody_Grip_Wood/material.json) (Common), [`Old_Dry_Planks`](Common/Old_Dry_Planks/material.json) (Common), [`Dark_Tree_Sap`](Volcanic/Dark_Tree_Sap/material.json) (Volcanic), [`Petrified_Bark`](Volcanic/Petrified_Bark/material.json) (Volcanic), [`Scorched_Planks`](Volcanic/Scorched_Planks/material.json) (Volcanic) |
| Stone | [`Old_Fired_Clay`](Common/Old_Fired_Clay/material.json) (Common), [`Old_Hewn_Stone`](Common/Old_Hewn_Stone/material.json) (Common), [`Black_Fluted_Rock`](Volcanic/Black_Fluted_Rock/material.json) (Volcanic), [`Fen_Ash_Clods`](Volcanic/Fen_Ash_Clods/material.json) (Volcanic), [`Red_Bedded_Rock`](Volcanic/Red_Bedded_Rock/material.json) (Volcanic), [`Sawn_Sulphur_Block`](Volcanic/Sawn_Sulphur_Block/material.json) (Volcanic), [`Sooted_Limestone`](Volcanic/Sooted_Limestone/material.json) (Volcanic), [`Sulphur_Curtain_Crust`](Volcanic/Sulphur_Curtain_Crust/material.json) (Volcanic) |
| Cloth and leather | [`Butcher_Leather`](Common/Butcher_Leather/material.json) (Common), [`Coarse_Wool`](Common/Coarse_Wool/material.json) (Common), [`Frayed_Hemp_Rope`](Common/Frayed_Hemp_Rope/material.json) (Common), [`Greasy_Grip_Wrap`](Common/Greasy_Grip_Wrap/material.json) (Common), [`Grimy_Leather_Strap`](Common/Grimy_Leather_Strap/material.json) (Common), [`Ashen_Canvas`](Volcanic/Ashen_Canvas/material.json) (Volcanic) |
| Glow | [`Dripped_Tallow`](Common/Dripped_Tallow/material.json) (Common), [`Ember_Throat`](Demon/Ember_Throat/material.json) (Demon), [`Furnace_Core`](Demon/Furnace_Core/material.json) (Demon) |

### Animals

| Material | Kind | Use it for | Not for (use instead) | Masks the creature gives | Status |
|---|---|---|---|---|---|
| [`Greasy_Fleece_Locks`](Animals/Greasy_Fleece_Locks/material.json) | Skin and hide | Wool on a living animal: cream, dirty yellow with grease, dark in the furrows between the locks, soiled below. | Woven cloth (Coarse_Wool). | `spinerelief`, `occ`, `spinebreak`, `spinelight`, `belly`, `rump`, `woolrim`, `mudthin`, `wild` | not judged |
| [`Layered_Feathers`](Animals/Layered_Feathers/material.json) | Skin and hide | Any bird: russet as it is, and golden, grey-brown and near black feathers by three masks with one value per feather. | Down and fur. | `featherrelief`, `c_gold`, `c_grey`, `c_dark`, `tonedark`, `tonelight`, `streak`, `goldtip`, `barbdark`, `barblight`, `root`, `band`, `rim_rust`, `rim_gold`, `rim_grey`, `rim_dark`, `shaftdark`, `shaftlight`, `split`, `sheen`, `occ`, `groove`, `ridge`, `under`, `dust`, `soil`, `splash`, `crevice` | not judged |
| [`Pebbled_Muzzle`](Animals/Pebbled_Muzzle/material.json) | Skin and hide | Nose and lips of cattle, goats, sheep, deer: small pebbles, wet in the middle, dark nostrils. | Hairy skin. | `occ`, `nostril`, `lip` | not judged |
| [`Ragged_Long_Coat`](Animals/Ragged_Long_Coat/material.json) | Skin and hide | Pale half-long hair in ragged locks with a dark stripe along the spine and dark lower legs, both with a hairy border. | Locks that are not sculpted on the high (Shaggy_Dark_Coat draws them). | `hairrelief`, `mottle`, `mottle_cold`, `pale`, `lockdark`, `clumpdark`, `clumplight`, `hairdark`, `hairlight`, `yellow`, `occ`, `groove`, `ridge`, `belly`, `rump`, `dust`, `stripehalo`, `stripe`, `stripelight`, `legshade`, `blackleg`, `legstreak`, `knee`, `kneecrack`, `scab`, `wild`, `mudthin`, `splash`, `mudrelief`, `mud`, `crevice` | not judged |
| [`Red_Comb_Skin`](Animals/Red_Comb_Skin/material.json) | Skin and hide | Combs, wattles, bare necks and faces of birds. | Wet flesh (Wet_Flesh). | `combrelief`, `combblot`, `combpale`, `combtip`, `pore`, `combvein`, `occ`, `groove`, `ridge`, `combroot`, `scurf`, `scab`, `edge`, `crevice` | not judged |
| [`Rusty_Bristle_Hide`](Animals/Rusty_Bristle_Hide/material.json) | Skin and hide | Pigs, boars, any thick skin that shows through short stiff hair. | Dense coats (Short_Patched_Coat, Shaggy_Dark_Coat). | `skincell`, `greyhead`, `legdark`, `spine`, `tuftdark`, `tuftlight`, `clumpdark`, `clumplight`, `tuftroot`, `tuftend`, `tuftunder`, `bristle`, `bristledark`, `occ`, `groove`, `ridge`, `belly`, `mudthin`, `splash`, `mudrelief`, `mud` | passed the gate |
| [`Scaly_Bird_Leg`](Animals/Scaly_Bird_Leg/material.json) | Skin and hide | Shanks and toes of birds: two rows of plates in front, small round scales elsewhere. | Reptile skin. | `scalerelief`, `scaletone`, `scalepale`, `scaleblush`, `scalegap`, `scalerim`, `occ`, `groove`, `ridge`, `sole`, `hock`, `grime`, `mudthin`, `splash`, `mudrelief`, `mud`, `crevice` | not judged |
| [`Shaggy_Dark_Coat`](Animals/Shaggy_Dark_Coat/material.json) | Skin and hide | Long shaggy hair of a large animal: overlapping locks with a dark root and a dusty rust-red point, a pale stripe with a hairy border. | Short sleek coats (Short_Patched_Coat). | `headdark`, `legpale`, `lockshade`, `occ`, `ridge`, `white`, `cream`, `w_lockroot`, `w_lockshade`, `w_locktip`, `w_hairdark`, `w_hairlight`, `w_occ`, `w_groove`, `w_ridge`, `belly`, `rump`, `knee`, `kneecrack`, `scab`, `tailend` | not judged |
| [`Short_Black_Coat`](Animals/Short_Black_Coat/material.json) | Skin and hide | Short dark hair on the face and legs of an animal. | Long hair (Ragged_Long_Coat, Shaggy_Dark_Coat). | `occ`, `ridge`, `fringe` | not judged |
| [`Short_Patched_Coat`](Animals/Short_Patched_Coat/material.json) | Skin and hide | Short hair of a farm animal in two colours: fox-red and dirty white, with a hairy border between them, a grey-brown tail and soiled legs. | Long shaggy hair (Shaggy_Dark_Coat). | `headdark`, `lockshade`, `occ`, `legpale`, `w_lockshade`, `w_locktip`, `w_hairlight`, `w_occ`, `w_groove`, `w_ridge`, `strayred`, `tailhair`, `taildark`, `taillight`, `belly`, `rump`, `knee`, `kneecrack`, `scab`, `tailend` | not judged |
| [`Soft_Pored_Skin`](Animals/Soft_Pored_Skin/material.json) | Skin and hide | Bare soft skin of an animal: udder, belly, inner thigh; pores, wide faint veins, some dirt. | Wet or raw flesh (Wet_Flesh). | `occ`, `teat`, `teattip`, `udderhair` | not judged |
| [`Wet_Pig_Snout`](Animals/Wet_Pig_Snout/material.json) | Skin and hide | The disc of a pig or a boar: pores, fine wrinkles, wet, soil on its rim. | Pebbled noses of cattle and dogs (Pebbled_Muzzle). | `occ`, `groove`, `ridge`, `lip`, `nostril` | passed the gate |
| [`Hairy_Ear_Skin`](Animals/Hairy_Ear_Skin/material.json) | Membranes and wings | Inside of an animal ear. | Wing skin (Wing_Skin). | `eardeep`, `occ` | not judged |
| [`Amber_Level_Eye`](Animals/Amber_Level_Eye/material.json) | Flesh and mouth | Eyes of goats and sheep on a separate ball that stands free, without lids in the mesh. | Dark eyes (Dark_Animal_Eye), pale milky eyes (Small_Pale_Eye). | `eyewhite`, `eyered`, `eyeiris`, `eyestreak`, `eyedarkstreak`, `eyering`, `eyepupilrim`, `eyepupil`, `lidshade`, `lidballrelief`, `lidball`, `lidwet` | not judged |
| [`Dark_Animal_Eye`](Animals/Dark_Animal_Eye/material.json) | Flesh and mouth | Eyes of cattle, sheep, goats, horses on a separate ball. | Pale milky eyes (Small_Pale_Eye), glowing eyes. | `eyeiris`, `eyestreak`, `eyedarkstreak`, `eyering`, `eyepupilrim`, `eyepupil`, `eyewhite`, `eyered`, `eyetop` | not judged |
| [`Orange_Bird_Eye`](Animals/Orange_Bird_Eye/material.json) | Flesh and mouth | Birds; a separate ball without lids of its own. | Mammals (Dark_Animal_Eye). | `eyeiris`, `eyestreak`, `eyedarkstreak`, `eyeinner`, `eyering`, `eyepupil`, `eyetop`, `lidrelief`, `lidskin`, `lidfold`, `lidrim` | not judged |
| [`Pale_Grained_Horn`](Animals/Pale_Grained_Horn/material.json) | Teeth, horn and claws | Horns of cattle: cream at the root, brown in the middle, dark smooth point, grain along the horn and cracks part of the way round it. | Claws and burnt horns (Dark_Horn, Burnt_Banded_Horn). | `ringtone`, `hornmid`, `horntip`, `occ`, `ringgap`, `ringlip`, `horncrack`, `hornroot` | not judged |
| [`Ringed_Dark_Horn`](Animals/Ringed_Dark_Horn/material.json) | Teeth, horn and claws | Horns with growth rings: dark gaps, worn pale lips, a smooth dark point, a rough foot in the hair. | Smooth horns of cattle (Pale_Grained_Horn), claws (Dark_Horn). | `ringrelief`, `hornwarm`, `ringtone`, `hornline`, `hornlight`, `occ`, `ringgap`, `ringlip`, `hornworn`, `horntip`, `horncrack`, `grime`, `hornroot`, `crevice`, `edge` | not judged |
| [`Worn_Cloven_Hoof`](Animals/Worn_Cloven_Hoof/material.json) | Teeth, horn and claws | Hooves and dewclaws: growth rings parallel to the hair, chipped rim, dried mud. | Claws (Dark_Horn). | `hoofring`, `coronet`, `occ`, `sole`, `hoofcrack`, `hoofchip`, `mudrelief`, `mud`, `coronetline` | not judged |

### Common

| Material | Kind | Use it for | Not for (use instead) | Masks the creature gives | Status |
|---|---|---|---|---|---|
| [`Old_Dry_Bone`](Common/Old_Dry_Bone/material.json) | Teeth, horn and claws | Skeletons, skulls and bone heaps that lie or hang in a dungeon. | Fresh teeth and fangs: Blood_Ivory, Bloody_Fangs. | `under` | not judged |
| [`Butcher_Blade_Iron`](Common/Butcher_Blade_Iron/material.json) | Metal | Cleavers, axes and thick blades of about a metre: dark hammered iron, bright steel only at the edge. | Small pieces of a few centimetres (Rusty_Forged_Iron). | `hollow`, `crevice`, `hammer`, `chiprelief`, `chipface`, `chipline`, `forge`, `forgepale`, `soot`, `collar`, `steelpale`, `grind`, `bevel`, `rusthalo`, `rust`, `edgerust`, `rustline`, `pit`, `scratch`, `ironedge`, `edgebright`, `bloodhalo`, `blood`, `blood_deep`, `blood_wet` | passed the gate |
| [`Rusted_Iron_Plate`](Common/Rusted_Iron_Plate/material.json) | Metal | Cages, gates, bands, plates and tools of 10 cm to 3 m. | Buckles and rivets of a few centimetres: Rusty_Forged_Iron. Blades: Butcher_Blade_Iron. | `wet` | not judged |
| [`Rusty_Forged_Iron`](Common/Rusty_Forged_Iron/material.json) | Metal | Buckles, hooks, staples, rivets and chains: small thick pieces of old iron. | Blades and large plates: the rust and pits are sized for pieces of a few centimetres. | `rust`, `pit`, `groove`, `crevice`, `ironedge`, `ironblood` | passed the gate |
| [`Tarnished_Bronze`](Common/Tarnished_Bronze/material.json) | Metal | Bells, bowls, fittings and ornaments. | Polished gold or brass. | `run` | not judged |
| [`Bloody_Grip_Wood`](Common/Bloody_Grip_Wood/material.json) | Wood | Handles and shafts of tools and weapons. | Planks and beams of a building: the grain is sized for a handle. | `hollow`, `crevice`, `grain`, `graindark`, `grainlit`, `woodblood`, `split` | passed the gate |
| [`Old_Dry_Planks`](Common/Old_Dry_Planks/material.json) | Wood | Planks, beams, crates, wheels and furniture. Lay the swatch along the grain of every plank, per texel (`along()` of `Pipeline/environment/props/prop_paint.py`). | Bark and living wood. The three-way projection of the preview runs across some planks: on a piece the grain comes from the plank. | `plank`, `burnt`, `check`, `rustwater`, `foot` | not judged |
| [`Old_Fired_Clay`](Common/Old_Fired_Clay/material.json) | Stone | Urns, jars, tiles and lamps. | Glazed pottery. | `pot`, `dust` | not judged |
| [`Old_Hewn_Stone`](Common/Old_Hewn_Stone/material.json) | Stone | Altars, columns, statues, tombs and walls of dark stone, from 1 to 6 m. | Small stones in the hand: the clouds are 20 to 90 cm wide. | `bloom`, `soot`, `lime` | not judged |
| [`Butcher_Leather`](Common/Butcher_Leather/material.json) | Cloth and leather | Large sheets of old brown leather with folds, a stitched edge and blood that soaked in and ran down. | Narrow straps and belts with rivets (Grimy_Leather_Strap). | `lmottle`, `loil`, `scuff`, `lcrack`, `groove`, `ridge`, `ledge`, `crevice`, `apronblood`, `apronblood_deep`, `blooddrip`, `stitch`, `stitchhole` | passed the gate |
| [`Coarse_Wool`](Common/Coarse_Wool/material.json) | Cloth and leather | Skirts, sashes and rags of thick cloth seen from a few metres. | Fine cloth or anything with a sheen. | `weave`, `weavegap`, `thread`, `wooldirt`, `woolblood`, `groove`, `ridge`, `fray`, `crevice` | passed the gate |
| [`Frayed_Hemp_Rope`](Common/Frayed_Hemp_Rope/material.json) | Cloth and leather | Ropes and bindings of 2 to 8 cm. Lay the swatch along the rope, per texel (`along()` of `Pipeline/environment/props/prop_paint.py`). | Cloth: Coarse_Wool. | none | not judged |
| [`Greasy_Grip_Wrap`](Common/Greasy_Grip_Wrap/material.json) | Cloth and leather | Grips, bandages and straps of cloth wound round something held in a hand. | Large cloth (Coarse_Wool). | `hollow`, `crevice`, `weave`, `weavegap`, `thread`, `wrapfold`, `wrapgrease`, `wrapedge`, `wrapblood`, `wrapblood_deep` | passed the gate |
| [`Grimy_Leather_Strap`](Common/Grimy_Leather_Strap/material.json) | Cloth and leather | Harness, belts, arm guards and bands: narrow dark leather with worn cut edges and rivets. | Large hanging sheets (Butcher_Leather). | `lmottle`, `loil`, `scuff`, `lcrack`, `groove`, `ridge`, `ledge`, `crevice`, `apronblood`, `rivet`, `rivetring` | passed the gate |
| [`Dripped_Tallow`](Common/Dripped_Tallow/material.json) | Glow | Candles and the wax that ran from them. The flame side writes Emissive through the slot. | Clean church wax. | `flame` | not judged |

### Demon

| Material | Kind | Use it for | Not for (use instead) | Masks the creature gives | Status |
|---|---|---|---|---|---|
| [`Ashen_Skin`](Demon/Ashen_Skin/material.json) | Skin and hide | Thin grey-brown skin drawn over muscle and bone: necks, legs, starved bodies. | Blown-up skin (Taut_Membrane). | `inner`, `blood`, `root` | passed the gate |
| [`Cold_Ash_Hide`](Demon/Cold_Ash_Hide/material.json) | Skin and hide | Pale skin of small demons, close and wet: crease net, capillaries, veins, and the ragged border where it is burnt to char. | Large bodies seen from far (Pale_Veined_Hide). | `skinrelief`, `mottle`, `mottle_cold`, `pale`, `sore`, `skinnet`, `capillary`, `groove`, `occ`, `ridge`, `finepore`, `vein_halo`, `veins`, `vein_relief`, `grime`, `lipred`, `gum`, `singe`, `burn`, `burndark`, `burncells`, `burnplates`, `rawedge`, `gumline`, `crevice`, `eyebag`, `eyelid`, `edge`, `grease`, `wet` | not judged |
| [`Folded_Burnt_Hide`](Demon/Folded_Burnt_Hide/material.json) | Skin and hide | Skin of a giant with deep folds: one pale burnt middle tone, fine creases along the folds, red veins, burnt red-brown patches on knuckles and knees. | Thin skin over bone (Pale_Veined_Hide), blown-up skin (Taut_Membrane). | `pale`, `mottle`, `mottle_cold`, `skinnet`, `scale`, `wrinkle`, `wrinkle_relief`, `fibre`, `sore`, `skinfold`, `vein_halo`, `veins`, `vein_relief`, `scorch`, `scab`, `burn`, `dirt`, `raw`, `nail` | not judged |
| [`Newborn_Skin`](Demon/Newborn_Skin/material.json) | Skin and hide | Skin of a pup, a larva or a worm just born: pale pink, wet, thin, red vessels, raw flesh in the folds. | Old or burnt hide (Pale_Veined_Hide), blown-up skin (Taut_Membrane). | `cord`, `gaphalo`, `gap`, `blood`, `root` | passed the gate |
| [`Pale_Veined_Hide`](Demon/Pale_Veined_Hide/material.json) | Skin and hide | Skin sucked in on ribs, legs and a jaw: pale burnt pink, red vessels, dark furrows. | Blown-up skin (Taut_Membrane), grey dry skin (Ashen_Skin). | `ribgap`, `blood`, `root` | passed the gate |
| [`Violet_Net_Hide`](Demon/Violet_Net_Hide/material.json) | Skin and hide | Pale skin of large demons beside burnt plates: dark violet folds and veins, raw streaks along the crust, wet only in broad patches and in the folds. | Small bodies seen close (Cold_Ash_Hide). | `occ`, `lipred`, `gum`, `gumline`, `singe`, `burn`, `burndark`, `burncells`, `burnfacets`, `rawedge`, `eyebag`, `eyelid`, `edge`, `wet` | not judged |
| [`Wet_Flesh`](Demon/Wet_Flesh/material.json) | Skin and hide | Skin of a wet, skinned or slimy creature: dark red, violet in the recesses, mucus in patches. | Dry or taut skin (Taut_Membrane, Ashen_Skin). | none | approved |
| [`Blood_Ear_Membrane`](Demon/Blood_Ear_Membrane/material.json) | Membranes and wings | Ears, fins and small wings that grow out of pale skin: deep red membrane, darker at the root, torn burnt rim. | Dry wings (Wing_Skin). | `skinrelief`, `earlight`, `eardry`, `mottle`, `mottle_cold`, `earfold`, `skinnet`, `capillary`, `eardeep`, `earstrut`, `groove`, `occ`, `ridge`, `vein_halo`, `veins`, `vein_relief`, `earpale`, `earpalenet`, `earpaleocc`, `earscorch`, `earburn`, `crevice`, `edge` | not judged |
| [`Blood_Red_Wing`](Demon/Blood_Red_Wing/material.json) | Membranes and wings | Whole wing skin between bones, both faces: folds pulled from the wrist, vessels out of the struts, scorched rim, roughness 0.8. | Torn wings (Wing_Skin), wet membranes (Taut_Membrane). | `wingdeep`, `wingnear`, `occ`, `wingscorch`, `wingburn`, `edge` | not judged |
| [`Brood_Egg_Shell`](Demon/Brood_Egg_Shell/material.json) | Membranes and wings | Eggs of 15 to 80 cm, alone or in a web. | Dry bird eggs. | `vein`, `inner` | not judged |
| [`Brood_Membrane`](Demon/Brood_Membrane/material.json) | Membranes and wings | A glassy skin over a pit or an egg, with something alive curled up behind it and a low ember seen through it. | Skin blown up over the whole body (Taut_Membrane). | `memhaze`, `embertint`, `pup`, `pup_light`, `memvein`, `streak`, `memrim` | approved |
| [`Brood_Resin_Web`](Demon/Brood_Resin_Web/material.json) | Membranes and wings | Webs, strands and sheets that the brood spins over stone, eggs and the dead. | Skin of a creature: Taut_Membrane, Wing_Skin. | `thin` | not judged |
| [`Taut_Membrane`](Demon/Taut_Membrane/material.json) | Membranes and wings | Skin blown up from inside: sacs, bellies, throats; a vessel net and veins under it, wet. | Dry leather (Wing_Skin). | `limb`, `furnace`, `waist`, `lip`, `lip_relief`, `lip_dark`, `root` | approved |
| [`Wing_Skin`](Demon/Wing_Skin/material.json) | Membranes and wings | Wings, ears, fins, webs: dry leather in dried-blood red with a vessel net and veins. | Wet skin (Wet_Flesh, Taut_Membrane). | `flesh`, `wrinkle`, `scorch`, `burn`, `rim_relief` | passed the gate |
| [`Black_Wet_Eye`](Demon/Black_Wet_Eye/material.json) | Flesh and mouth | Small eyes in the shade of a brow that must be found at game distance: black wet ball, an amber iris that fades before its rim, a weak glow. The light socket and the wet red lid belong to the skin. | Pale or blind eyes (Small_Pale_Eye). | `eyeiris`, `eyeember`, `eyestreak`, `eyehot`, `eyering`, `eyepupil`, `eyespot`, `eyerim`, `eyeglow` | not judged |
| [`Mouth_Lining`](Demon/Mouth_Lining/material.json) | Flesh and mouth | The inside of a mouth that is seen: folded dark burgundy, wet, black towards the throat. | Outer muscle (Wet_Muscle). | `tongue`, `throat` | passed the gate |
| [`Pit_Rim`](Demon/Pit_Rim/material.json) | Flesh and mouth | Swollen ring of flesh round a hole: muscle on the outside, a pale segmented lip on the crest, dark foot at the opening. | Lips with teeth (Wet_Gum). | `ridge`, `tendon`, `groove`, `net`, `pale`, `seg`, `foot`, `crevice`, `web` | not judged |
| [`Small_Pale_Eye`](Demon/Small_Pale_Eye/material.json) | Flesh and mouth | Small eyes under a heavy brow that must still read as eyes at game distance. | Glowing eyes. | `eyepink`, `eyevessel`, `eyeiris`, `eyestreak`, `eyering`, `eyepupil`, `eyetop`, `eyerim` | passed the gate |
| [`Twisted_Sinew`](Demon/Twisted_Sinew/material.json) | Flesh and mouth | Tails, tentacles and cords of bare flesh: three wound strands with pale fibres, wet. | Flat flesh (Wet_Flesh). | `strand`, `tailroot`, `spade`, `groove`, `strandgap`, `occ`, `sinew`, `ridge`, `spaderib`, `vein_halo`, `veins`, `vein_relief`, `spaderim`, `grime`, `crevice`, `edge` | not judged |
| [`Wet_Gum`](Demon/Wet_Gum/material.json) | Flesh and mouth | Gums around large teeth: wet dark red with a black-red line at the tooth. | - | `root`, `gumline`, `throat`, `inner` | passed the gate |
| [`Wet_Muscle`](Demon/Wet_Muscle/material.json) | Flesh and mouth | Bare muscle, tendons, open flesh, the inside of a wound. | - | `root` | approved |
| [`Blood_Ivory`](Demon/Blood_Ivory/material.json) | Teeth, horn and claws | Teeth, fangs, bare bone: warm ivory, dark roots, dried blood in the grooves, fresh leaks. | Dark claws (Dark_Horn). | none | approved |
| [`Bloody_Claw`](Demon/Bloody_Claw/material.json) | Teeth, horn and claws | Claws of fingers and toes: striated grey-brown horn at the root, a ragged change to deep blood, one narrow worn line on the ridge. | Claws that stay clean (Dark_Horn). | `clawstria`, `clawdark`, `clawpale`, `clawroot`, `clawblood`, `clawdeep`, `clawblack`, `clawridge`, `clawcrack`, `crevice` | not judged |
| [`Bloody_Fangs`](Demon/Bloody_Fangs/material.json) | Teeth, horn and claws | Large teeth seen close: ivory with dentine, enamel lines, and blood that starts at the gum and at the point. | Small or distant teeth (Blood_Ivory costs less). | `enamel`, `warm`, `back`, `amber`, `bleed`, `root`, `tip`, `deep` | passed the gate |
| [`Burnt_Banded_Horn`](Demon/Burnt_Banded_Horn/material.json) | Teeth, horn and claws | Rib hooks, walking claws, spikes: pale bone, a charred band above the root, wet blood on the last part. | Teeth (Bloody_Fangs, Blood_Ivory), horn that is dark all over (Dark_Horn). | `enamel`, `crack`, `warm`, `burn`, `claw`, `amber`, `tip`, `deep`, `root` | passed the gate |
| [`Burnt_Broken_Rib`](Demon/Burnt_Broken_Rib/material.json) | Teeth, horn and claws | Large bare ribs, tusks or stumps of burnt bone: brown lengthwise grain, long cracks, charred broken ends, raw flesh climbing the root. | Smooth horn (Dark_Horn), banded horn (Burnt_Banded_Horn), claws. | `ribpale`, `ribgrain`, `ribrelief`, `ribcrack`, `ribtip`, `ribrootdark`, `ribroot` | not judged |
| [`Clean_Dark_Claw`](Demon/Clean_Dark_Claw/material.json) | Teeth, horn and claws | Large claws and talons without blood: soft change from root to point, striation, growth rings, one worn tan line on the ridge, chips. | Claws with blood (Bloody_Claw). | `clawtip`, `clawring`, `clawridge`, `clawdent`, `clawgum` | not judged |
| [`Crowded_Bloody_Teeth`](Demon/Crowded_Bloody_Teeth/material.json) | Teeth, horn and claws | Mouths with many short teeth in a row, seen close: clear ivory on the outer two thirds, blood in lengthwise streaks from the gum, a red point on about half, some teeth nearly clean. | A few large fangs (Bloody_Fangs). | `toothenamel`, `toothdark`, `toothpale`, `toothwarm`, `toothback`, `toothcrack`, `toothshelf`, `crevice`, `toothamber`, `toothbleed`, `toothline`, `toothtip`, `toothdeep`, `toothwet` | not judged |
| [`Dark_Horn`](Demon/Dark_Horn/material.json) | Teeth, horn and claws | Claws, talons, beaks, horns, wing struts: dark horn with soot in the grooves. | Ivory teeth (Blood_Ivory). | `root`, `tip` | passed the gate |
| [`Old_Clean_Ivory`](Demon/Old_Clean_Ivory/material.json) | Teeth, horn and claws | Large tusks of a beast that is not feeding: root to point in one soft change with long brown tongues, grain, chips, a wet point. | Bloody teeth (Bloody_Fangs, Blood_Ivory). | `tuskdeep`, `tusktip`, `tuskdent`, `tuskgum` | not judged |
| [`Ringed_Copper_Horn`](Demon/Ringed_Copper_Horn/material.json) | Teeth, horn and claws | Long bent horns with sculpted rings. | Smooth horns (Dark_Horn). | `hornroot`, `horntip`, `ringgap`, `occ`, `ringlip`, `hornfoot`, `edge` | not judged |
| [`Weathered_Wing_Bone`](Demon/Weathered_Wing_Bone/material.json) | Teeth, horn and claws | Wing struts, spines and bare rods of bone: grain along the rod, pale knuckles, dark points; with a flesh part for an arm that carries muscle. | Broken burnt bone (Burnt_Broken_Rib). | `occ`, `struttip`, `strutflesh`, `fleshnet`, `fleshocc`, `strutsinew`, `strutroot`, `edge` | not judged |
| [`Brood_Nest_Crust`](Demon/Brood_Nest_Crust/material.json) | Plates, shell and crust | Nest walls, spires and ribs grown over stone. | Plates of a living creature: Burnt_Crust, Chipped_Slate_Plate. | none | not judged |
| [`Burnt_Crust`](Demon/Burnt_Crust/material.json) | Plates, shell and crust | Burnt plates, scorched shell, charcoal and basalt rock on a creature. | Shiny chitin (Dark_Chitin). | none | approved |
| [`Charred_Leaf_Scales`](Demon/Charred_Leaf_Scales/material.json) | Plates, shell and crust | Burnt leaves and plates in layers over skin on large bodies: dry, matte, faceted like burnt wood, some scales darker or browner than their neighbours, dark between the layers, a dull worn lip only here and there. | Wet or oily shells (Oily_Carapace). | `occ`, `ridge`, `facetlip`, `edge` | not judged |
| [`Charred_Skull`](Demon/Charred_Skull/material.json) | Plates, shell and crust | Overlapping plates of burnt bone: cold charcoal, cracked cells, copper dried on the plate edges only. | Glowing or loose crust (Burnt_Crust), shiny chitin (Dark_Chitin). | `rim`, `root` | passed the gate |
| [`Chipped_Slate_Plate`](Demon/Chipped_Slate_Plate/material.json) | Plates, shell and crust | Large flat charred slabs that overlap: stone-like layers that broke off step by step along the slab, worn pale lips, copper on the rim. | Small plates in a row (Young_Charred_Plate), shiny chitin (Dark_Chitin). | `grain`, `strata`, `strata_dark`, `strata_lit`, `rim`, `edgewear`, `root` | passed the gate |
| [`Cracked_Charcoal_Slab`](Demon/Cracked_Charcoal_Slab/material.json) | Plates, shell and crust | Thick charred slabs on a giant: warm charcoal cut into long flat pieces by angular cracks, worn brown lips, a little ember deep in some cracks. | Creatures below about 4 m: the pieces are half a metre long (Chipped_Slate_Plate, Young_Charred_Plate). | `piece`, `soot`, `ash`, `grain`, `strata`, `strata_dark`, `strata_lit`, `slabside`, `rimstep`, `rimcrack`, `cell_relief`, `cells`, `glint`, `crackember`, `rim`, `wet` | not judged |
| [`Dark_Chitin`](Demon/Dark_Chitin/material.json) | Plates, shell and crust | Shell, plates and horn that shine: near black, blood-red in the recesses, worn edges. | Burnt or cracked crust (Burnt_Crust). | none | approved |
| [`Young_Charred_Plate`](Demon/Young_Charred_Plate/material.json) | Plates, shell and crust | Small cold-charcoal plates in a row on a back: leathery cells, copper on the edges. | Shiny chitin (Dark_Chitin), old basalt crust (Burnt_Crust). | `rim`, `root` | passed the gate |
| [`Ember_Throat`](Demon/Ember_Throat/material.json) | Glow | Throat pouches, bellies and sacs that hold fire: skin at the edge, a hot heart low in the middle, dark seams in front of the light. | Open fire and lava (Furnace_Core). | `skinrelief`, `mottle`, `mottle_cold`, `pale`, `sore`, `skinnet`, `capillary`, `groove`, `occ`, `ridge`, `finepore`, `vein_halo`, `veins`, `vein_relief`, `grime`, `lipred`, `gum`, `pouchin`, `pouchnet`, `emberhalo`, `ember`, `embercore`, `embercrack`, `gumline`, `crevice`, `eyebag`, `eyelid`, `edge`, `grease`, `wet` | not judged |
| [`Furnace_Core`](Demon/Furnace_Core/material.json) | Glow | The glowing core of a burning creature; it writes Emissive. Its light on the parts around it is a separate layer of the creature. | - | `char` | approved |

### Volcanic

| Material | Kind | Use it for | Not for (use instead) | Masks the creature gives | Status |
|---|---|---|---|---|---|
| [`Giant_Split_Bone`](Volcanic/Giant_Split_Bone/material.json) | Teeth, horn and claws | Ribs, tusks and long bones from 3 m on that lay in the open for centuries. | Bones of human size: Old_Dry_Bone. Fresh teeth: Blood_Ivory, Bloody_Fangs. | `crack`, `band`, `under` | not judged |
| [`Iron_Gate_Sheet`](Volcanic/Iron_Gate_Sheet/material.json) | Metal | Great gates, doors and wall plates clad with iron sheets, seen from 3 m on. | Small forged things in the hand: Rusty_Forged_Iron, Rusted_Iron_Plate. | `joint`, `rustrun` | not judged |
| [`Dark_Tree_Sap`](Volcanic/Dark_Tree_Sap/material.json) | Wood | Wounds, runs, drops and pools of sap on trees and roots. Keep dust and the splashed foot off it: they turn it matt and grey. | Webs and sheets that let light through: Brood_Resin_Web. Blood on skin or iron. | none | not judged |
| [`Petrified_Bark`](Volcanic/Petrified_Bark/material.json) | Wood | Dead trees, roots, trunks and stumps from 2 to 12 m. Lay the swatch along the grain of the trunk; its size grows with the tree (40 cm on a stump of 2 m, 144 cm on a tree of 12 m). | Sawn wood: Scorched_Planks, Old_Dry_Planks. | `check`, `foot` | not judged |
| [`Scorched_Planks`](Volcanic/Scorched_Planks/material.json) | Wood | Wagons, wheels, posts, hoists and siege engines left in a burnt land, from 1 to 9 m. Lay the swatch along the grain of every plank, per texel (`along()` of `Pipeline/environment/props/prop_paint.py`). | Sound or indoor wood: Old_Dry_Planks. The three-way projection of the preview runs across some planks: on a piece the grain comes from the plank. | `check`, `rustwater`, `foot` | not judged |
| [`Black_Fluted_Rock`](Volcanic/Black_Fluted_Rock/material.json) | Stone | Spires, horns and columns of black rock, from 20 to 100 m; the sizes grow with the piece. | Beds and cliffs: Red_Bedded_Rock. | `charcoal`, `rustvein` | not judged |
| [`Fen_Ash_Clods`](Volcanic/Fen_Ash_Clods/material.json) | Stone | Mounds, banks and the ground round what stands in the ash, from 1 to 10 m. | Solid black rock: Black_Fluted_Rock. | none | not judged |
| [`Red_Bedded_Rock`](Volcanic/Red_Bedded_Rock/material.json) | Stone | Cliffs, ledges, rock stacks and fallen blocks of an iron-red land, from 2 to 12 m. The black crust belongs on the beds that stand out and on the open top, the red in the hollows between them. | Cut stone: Sooted_Limestone, Old_Hewn_Stone. | `blackbed`, `opentop`, `thinrun` | not judged |
| [`Sawn_Sulphur_Block`](Volcanic/Sawn_Sulphur_Block/material.json) | Stone | Blocks, bricks and lumps of sulphur as the miners stack them, from 20 cm to 1 m. | The living rims and chimneys: Sulphur_Curtain_Crust. | none | not judged |
| [`Sooted_Limestone`](Volcanic/Sooted_Limestone/material.json) | Stone | Walls, plinths, milestones and gate stones of pale limestone near fire, from 1 to 8 m. | Small stones in the hand: the clouds are 45 to 150 cm wide. | `sootrun`, `thinrun` | not judged |
| [`Sulphur_Curtain_Crust`](Volcanic/Sulphur_Curtain_Crust/material.json) | Stone | Terraces, chimneys and rims of hot springs, from 1 to 7 m. For the drier chimneys take the pale tone up to (232, 219, 198) and the yellow down to a third. | Sawn blocks of sulphur: Sawn_Sulphur_Block. | `curtain`, `opentop` | not judged |
| [`Ashen_Canvas`](Volcanic/Ashen_Canvas/material.json) | Cloth and leather | Tents, awnings, wagon covers and sacks left in a burnt land. | Worn wool of a figure: Coarse_Wool. | `hem` | not judged |

### Details

#### Greasy_Fleece_Locks

Greasy fleece in locks. 25 layers. For the region Wool; the sizes in cm fit a model of 1.6 m.

- **Take care:** The locks are sculpted on the high; the paint darkens their furrows and lights their tips. spinebreak, spinelight and spinerelief hide the mirror line of a high whose halves meet on the spine; leave them out where there is none. On the ball the fibres of grunge_humidity stand in for the hair, all in one direction, and the same fibres, placed wider, for the tones of the locks: there are no locks, no curl and no furrow between them. The masks lockdark, clumpdark, clumplight, hairrelief and groove of the creature give them.
- **Mask `spinerelief`:** their height
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `spinebreak`:** dirtier tufts over the spine, which break a mirror line of the high
- **Mask `spinelight`:** pale tufts over it
- **Mask `belly`:** dirt from below
- **Mask `rump`:** dirt round the root of the tail
- **Mask `woolrim`:** the wool where it meets face and legs
- **Mask `mudthin`:** dried mud, thinner upwards
- **Mask `wild`:** single light hairs, in patches

#### Layered_Feathers

Overlapping feathers with shaft, vane and pale rim. 30 layers. For the region BodyFeathers; the sizes in cm fit a model of 0.7 m.

- **Take care:** Every mask is asked per feather (root to tip, across, distance to the own rim, distance to the feather above), and the feathers are the ones of the high. The shadow next to the feather above does more than any colour.
- **Mask `featherrelief`:** fine height inside each feather: barbs, shaft, splits (the feather itself is in the baked normal)
- **Mask `c_gold`:** which feathers are golden (one value per feather)
- **Mask `c_grey`:** which are grey-brown
- **Mask `c_dark`:** which are near black
- **Mask `tonedark`:** feathers of a darker tone, one tone per feather
- **Mask `tonelight`:** feathers of a lighter tone
- **Mask `streak`:** middle of the long hackle feathers
- **Mask `goldtip`:** the ends of golden feathers
- **Mask `barbdark`:** barbs, drawn from the shaft outwards and forwards
- **Mask `barblight`:** the light ones
- **Mask `root`:** the first third of each feather
- **Mask `band`:** a band inside the rim
- **Mask `rim_rust`:** the rim of russet feathers, distance to the own edge
- **Mask `rim_gold`:** of golden feathers
- **Mask `rim_grey`:** of grey feathers
- **Mask `rim_dark`:** of near black feathers
- **Mask `shaftdark`:** both sides of the shaft, or the thin shaft of a small feather
- **Mask `shaftlight`:** the shaft of long feathers
- **Mask `split`:** where the vane has come apart
- **Mask `sheen`:** long dark feathers, in patches
- **Mask `occ`:** baked AO, broken by noise in the transition
- **Mask `groove`:** furrows of the high at three sizes; on laid feathers the baked curvature
- **Mask `ridge`:** crests of the high
- **Mask `under`:** on a feather, next to the edge of the one that lies on it
- **Mask `dust`:** what looks up, in patches
- **Mask `soil`:** belly and thighs from below
- **Mask `splash`:** splashes of 3 mm to 6 mm on what is low
- **Mask `crevice`:** the darkest baked AO

#### Pebbled_Muzzle

Bare pebbled muzzle. 15 layers. For the region Muzzle; the sizes in cm fit a model of 2.7 m.

- **Take care:** Only the front of the nose is wet (roughness 0.15, broken by noise); the rest stays at 0.42 to 0.50. The hair of the lips grows over the border by a mask of the coat. On the ball the cells of veins stand in for the pebbles: they are uneven cells, not round pebbles of one size. The masks pebble and pebblerelief of the creature give them, and the masks nostril and lip the openings.
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `nostril`:** AO inside the bare skin
- **Mask `lip`:** round the corner of the mouth

#### Ragged_Long_Coat

Dry ragged coat with a dark stripe. 32 layers. For the region Coat; the sizes in cm fit a model of 1.4 m.

- **Take care:** Strands follow the lie of the hair measured on the locks of the high. Stripe and legs: the three widths of strands move the border, the widest most.
- **Mask `hairrelief`:** height of the hair: three widths of strands drawn out along the lie of the hair
- **Mask `mottle`:** noise of 6 cm, warm patches
- **Mask `mottle_cold`:** noise of 8.5 cm, cold patches
- **Mask `pale`:** noise of 5 cm, pale patches
- **Mask `lockdark`:** locks of a darker tone
- **Mask `clumpdark`:** dark clumps, strands of 3 to 4 mm
- **Mask `clumplight`:** light clumps, strands of 3 to 4 mm
- **Mask `hairdark`:** dark strands of 1.2 mm
- **Mask `hairlight`:** light strands of 1.2 mm
- **Mask `yellow`:** patches of 7.5 cm, more towards the ground
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `groove`:** furrows of the high at three scales
- **Mask `ridge`:** crests of the high
- **Mask `belly`:** dirt from below
- **Mask `rump`:** dirt round the root of the tail
- **Mask `dust`:** what looks up
- **Mask `stripehalo`:** the pale coat beside the stripe
- **Mask `stripe`:** the stripe along the spine: distance to the middle, its border moved by the strands, so it is hairy
- **Mask `stripelight`:** light strands inside it
- **Mask `legshade`:** a shade above them
- **Mask `blackleg`:** the lower legs, with a hairy upper border
- **Mask `legstreak`:** light strands inside them
- **Mask `knee`:** patch on the front of the knee and the back of the hock
- **Mask `kneecrack`:** cracks inside it
- **Mask `scab`:** small rubbed spots of the lower legs
- **Mask `wild`:** single light hairs, in patches
- **Mask `mudthin`:** dried mud, thinner upwards
- **Mask `splash`:** splashes of 6 mm
- **Mask `mudrelief`:** its height
- **Mask `mud`:** caked mud
- **Mask `crevice`:** the darkest baked AO

#### Red_Comb_Skin

Matte red warty skin. 15 layers. For the region Comb; the sizes in cm fit a model of 0.7 m.

- **Take care:** Matte: roughness 0.46 to 0.62, never wet. Blotches, vessels and dry scurf keep the red from being one tone.
- **Mask `combrelief`:** height of warts of 1.3 mm
- **Mask `combblot`:** noise of 7 mm
- **Mask `combpale`:** noise of 5 mm
- **Mask `combtip`:** away from the feathers
- **Mask `pore`:** pores and a fine net
- **Mask `combvein`:** fine vessels
- **Mask `occ`:** baked AO, broken by noise in the transition
- **Mask `groove`:** furrows of the high at three sizes; on laid feathers the baked curvature
- **Mask `ridge`:** crests of the high
- **Mask `combroot`:** the first millimetres at the feathers
- **Mask `scurf`:** dry skin in patches
- **Mask `scab`:** few small old wounds
- **Mask `edge`:** convex baked curvature, broken by noise
- **Mask `crevice`:** the darkest baked AO

#### Rusty_Bristle_Hide

Rusty hide with sparse bristles and soft dark spots. 34 layers. For the region Hide; the sizes in cm fit a model of 2.0 m.

- **Take care:** Locks must be thin (7 mm) and their ends must fray along the single hairs: the first version had locks of 12 mm with a dark line under and a pale tip on each, and close up they read as broad leaves. Ask rust and spots at the root of each lock, then their border is made of hair. Dry: roughness 0.6 to 0.9. On the ball grunge_leaks stands in for the hairs; a creature needs its own masks along the lie of the hair.
- **Mask `skincell`:** net of 3 mm, the cells of the skin
- **Mask `greyhead`:** the head, faded over 15 cm
- **Mask `legdark`:** the lower legs, faded
- **Mask `spine`:** the ridge of the back
- **Mask `tuftdark`:** tufts of a darker tone, one tone per tuft
- **Mask `tuftlight`:** tufts of a lighter tone
- **Mask `clumpdark`:** clumps of some hairs
- **Mask `clumplight`:** the light ones
- **Mask `tuftroot`:** the first part of each tuft
- **Mask `tuftend`:** the outer half of each lock, frayed along the single hairs
- **Mask `tuftunder`:** next to a lock that lies higher, frayed along the single hairs
- **Mask `bristle`:** sparse long bristles, pale
- **Mask `bristledark`:** sparse long bristles, dark
- **Mask `occ`:** baked AO, broken by noise in the transition
- **Mask `groove`:** furrows of the high at three sizes
- **Mask `ridge`:** crests of the high
- **Mask `belly`:** dirt from below
- **Mask `mudthin`:** thin mud above it
- **Mask `splash`:** splashes of 3 mm to 6 mm on what is low
- **Mask `mudrelief`:** height of the caked mud
- **Mask `mud`:** caked mud from the ground up, with a ragged upper line

#### Scaly_Bird_Leg

Leg of a bird under horny plates. 18 layers. For the region Shank; the sizes in cm fit a model of 0.7 m.

- **Take care:** The plates follow the shank and every toe, not a direction in space. Dirt sits in the gaps, mud only low down.
- **Mask `scalerelief`:** height of plates and round scales
- **Mask `scaletone`:** plates of a darker tone, one tone per plate
- **Mask `scalepale`:** of a lighter tone
- **Mask `scaleblush`:** noise of 14 mm
- **Mask `scalegap`:** between the plates
- **Mask `scalerim`:** the lower rim of each plate
- **Mask `occ`:** baked AO, broken by noise in the transition
- **Mask `groove`:** furrows of the high at three sizes; on laid feathers the baked curvature
- **Mask `ridge`:** crests of the high
- **Mask `sole`:** what looks down
- **Mask `hock`:** the first millimetres under the feathers
- **Mask `grime`:** hollows of the baked curvature, broken by noise
- **Mask `mudthin`:** thin mud above it
- **Mask `splash`:** splashes of 3 mm to 6 mm on what is low
- **Mask `mudrelief`:** height of the caked mud
- **Mask `mud`:** caked mud from the ground up, with a ragged upper line
- **Mask `crevice`:** the darkest baked AO

#### Shaggy_Dark_Coat

Long dry dark coat in locks. 38 layers. For the region Coat; the sizes in cm fit a model of 3.4 m.

- **Take care:** The locks are computed: strewn roots, a tapering lock along the lie of the hair, the one from further ahead on top. On a body of 3.35 m: locks of 16 and 8.5 cm; shorter ones turned to noise at game distance. Every colour patch is asked at the root of the hair. On the ball the fibres of grunge_humidity stand in for the hair, all in one direction, and the same fibres, placed wider, for the tones of the locks: there are no overlapping locks with a dark root and a pale point. The masks lockroot, lockshade and locktip of the creature give them.
- **Mask `headdark`:** the head, faded over 20 cm
- **Mask `legpale`:** the lower legs, faded
- **Mask `lockshade`:** beside and under a lock that lies higher
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `ridge`:** crests of the high
- **Mask `white`:** the colour patches: a signed distance in 3D asked at the root of each hair, so the border is hairy
- **Mask `cream`:** yellowed patches in the white
- **Mask `w_lockroot`:** the first half of each lock, inside the white
- **Mask `w_lockshade`:** beside and under a lock that lies higher, inside the white
- **Mask `w_locktip`:** the last half of each lock, by strand, inside the white
- **Mask `w_hairdark`:** strands of a darker tone, inside the white
- **Mask `w_hairlight`:** strands of a lighter tone, inside the white
- **Mask `w_occ`:** baked AO with strands in the transition, inside the white
- **Mask `w_groove`:** furrows of the high at 5, 14 and 35 mm, inside the white
- **Mask `w_ridge`:** crests of the high, inside the white
- **Mask `belly`:** dirt from below
- **Mask `rump`:** dirt round the root of the tail
- **Mask `knee`:** patch on the front of the knee and the back of the hock
- **Mask `kneecrack`:** cracks inside it
- **Mask `scab`:** small rubbed spots of the lower legs
- **Mask `tailend`:** the last 10 cm of the tail, by strand

#### Short_Black_Coat

Short black hair, dry. 16 layers. For the region FaceCoat; the sizes in cm fit a model of 1.6 m.

- **Take care:** Never painted pure black: the base is a dark warm grey and the light strands carry the form, or the shape of the face is lost at game distance. On the ball the fibres of grunge_humidity stand in for the hair, all in one direction, and the same fibres, placed wider, for the tones of the locks: there are no locks and the hair follows no body. The masks of the creature give both.
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `ridge`:** crests of the high
- **Mask `fringe`:** wool that hangs over the short hair at the border

#### Short_Patched_Coat

Short dry coat with white patches. 43 layers. For the region Coat; the sizes in cm fit a model of 2.7 m.

- **Take care:** Paint the dark coat to its end, lay the white over it and give the white its own strands (the masks w_*). On a body of 2.75 m: locks of 10 and 5.5 cm on the trunk, half of that on head and legs. On the ball the fibres of grunge_humidity stand in for the hair, all in one direction, and noise_clouds_1 for the white patches: there are no locks, the border of the white is a cloud and not hair, and the white has only part of its own strands. The masks white, w_* and lock* of the creature give them.
- **Mask `headdark`:** the head, faded over 20 cm
- **Mask `lockshade`:** beside and under a lock that lies higher
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `legpale`:** the lower legs, faded
- **Mask `w_lockshade`:** beside and under a lock that lies higher, inside the white
- **Mask `w_locktip`:** the last half of each lock, by strand, inside the white
- **Mask `w_hairlight`:** strands of a lighter tone, inside the white
- **Mask `w_occ`:** baked AO with strands in the transition, inside the white
- **Mask `w_groove`:** furrows of the high at 5, 14 and 35 mm, inside the white
- **Mask `w_ridge`:** crests of the high, inside the white
- **Mask `strayred`:** dark hairs in the white
- **Mask `tailhair`:** the tail
- **Mask `taildark`:** its dark strands
- **Mask `taillight`:** its light strands
- **Mask `belly`:** dirt from below
- **Mask `rump`:** dirt round the root of the tail
- **Mask `knee`:** patch on the front of the knee and the back of the hock
- **Mask `kneecrack`:** cracks inside it
- **Mask `scab`:** small rubbed spots of the lower legs
- **Mask `tailend`:** the last 10 cm of the tail, by strand

#### Soft_Pored_Skin

Soft pink pored skin. 16 layers. For the region Udder; the sizes in cm fit a model of 2.7 m.

- **Take care:** Dry: roughness 0.42 to 0.54. Veins stay faint, they are under the skin. On the ball the cells of veins stand in for the grain of the skin, specks for the pores and veiny for the vessels. The masks of the creature give the real pores, the teats and the hair at the border.
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `teat`:** the teats
- **Mask `teattip`:** their ends
- **Mask `udderhair`:** hair growing in from the coat

#### Wet_Pig_Snout

Leathery wet snout. 14 layers. For the region Snout; the sizes in cm fit a model of 2.0 m.

- **Take care:** Wet only on the disc, broken by noise; the skin round it is dry. Inside the nostrils keep the relief flat and the roughness near 0.5: at 0.2 with pores they sparkle. On the ball veiny stands in for the net of pores.
- **Mask `occ`:** baked AO, broken by noise in the transition
- **Mask `groove`:** furrows of the high at three sizes
- **Mask `ridge`:** crests of the high
- **Mask `lip`:** round the corner of the mouth
- **Mask `nostril`:** inside the nostrils

#### Hairy_Ear_Skin

Thin ear skin with hair from the rim. 11 layers. For the region EarInner; the sizes in cm fit a model of 2.7 m.

- **Take care:** The fringe is hair drawn along the ear that grows in from the border with the coat. Keep the roughness near 0.80: dark and smooth together mirror the light as a flat blue-grey sheen. On the ball the fibres of grunge_humidity stand in for the hair, spread over the whole face: the fringe that grows in from the rim and the dark depth of the ear come only from the masks of the creature.
- **Mask `eardeep`:** the middle of the ear
- **Mask `occ`:** baked AO with strands in the transition

#### Amber_Level_Eye

Amber eye with a level bar and lids on the ball. 14 layers. For the region Eye; the sizes in cm fit a model of 1.6 m.

- **Take care:** The ball outside an almond opening is painted as lid, so a bare dome does not read as a bead; the rest of the lids is on the skin. Turn such an eye at most about 10 degrees. On the ball it is one plain colour: iris, pupil and lid need a real mask of the creature, no generic one can stand in for them.
- **Mask `eyewhite`:** outside the iris
- **Mask `eyered`:** the outer end of it
- **Mask `eyeiris`:** disc of 80 degrees round the axis on which the eye looks
- **Mask `eyestreak`:** streaks from the pupil outwards
- **Mask `eyedarkstreak`:** dark streaks
- **Mask `eyering`:** dark ring round the iris
- **Mask `eyepupilrim`:** shade round the pupil
- **Mask `eyepupil`:** level bar, 46 by 16 degrees
- **Mask `lidshade`:** shadow under the upper lid
- **Mask `lidballrelief`:** height: the lid stands over the ball
- **Mask `lidball`:** the ball outside an almond opening (27 degrees over the axis, 31 to 40 under it), which becomes lid
- **Mask `lidwet`:** the moist edge of the opening

#### Dark_Animal_Eye

Dark wet eye with a level pupil. 11 layers. For the region Eye; the sizes in cm fit a model of 2.7 m.

- **Take care:** A bare ball reads as a bead. Three things make it an eye: the ball nearly black brown with the shadow of the upper lid on it; an iris that fills almost all of the ball that shows, with no pale white beside it; and lids painted on the body round it: a wet black almond 1.5 times as wide as the ball with its front corner drawn forward and down, a lit roll, creases, lashes, each with relief. On the ball it is one plain colour: iris, pupil and lid need a real mask of the creature, no generic one can stand in for them.
- **Mask `eyeiris`:** disc of 68 degrees round the axis on which the eye looks
- **Mask `eyestreak`:** streaks from the pupil outwards
- **Mask `eyedarkstreak`:** dark streaks
- **Mask `eyering`:** dark ring round the iris
- **Mask `eyepupilrim`:** shade round the pupil
- **Mask `eyepupil`:** level oval, 62 by 26 degrees
- **Mask `eyewhite`:** only the two corners
- **Mask `eyered`:** the ends of the corners
- **Mask `eyetop`:** shadow of the upper lid, and a little of the lower

#### Orange_Bird_Eye

Orange-brown eye with a round pupil. 13 layers. For the region Eye; the sizes in cm fit a model of 0.7 m.

- **Take care:** No white. The lids are painted on the outer band of the ball, with relief, because the socket has none.
- **Mask `eyeiris`:** disc round it
- **Mask `eyestreak`:** streaks from the pupil outwards
- **Mask `eyedarkstreak`:** dark streaks
- **Mask `eyeinner`:** ring round the pupil
- **Mask `eyering`:** dark ring round the iris
- **Mask `eyepupil`:** round disc on the axis on which the eye looks
- **Mask `eyetop`:** shadow of the upper lid
- **Mask `lidrelief`:** height of the lids over the ball
- **Mask `lidskin`:** the outer band of the ball, painted as lids
- **Mask `lidfold`:** folds of the lids
- **Mask `lidrim`:** their rim

#### Pale_Grained_Horn

Pale horn with a dark point. 18 layers. For the region Horn; the sizes in cm fit a model of 3.4 m.

- **Swatches to make:** `bone`
- **Take care:** Root, middle and point follow the way over the surface of the horn, not a direction in space. On the ball the fibres of grunge_humidity stand in for the lengthwise grain: there are no growth rings, no cracks round the horn and no dark point. The masks ringrelief, ringtone, ringgap, ringlip, hornmid and horntip of the creature give them.
- **Mask `ringtone`:** one tone per ring
- **Mask `hornmid`:** the middle of the horn, by the way over its surface
- **Mask `horntip`:** its last third
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `ringgap`:** cracks that run part of the way round
- **Mask `ringlip`:** their worn lower lips
- **Mask `horncrack`:** short splits
- **Mask `hornroot`:** the first centimetres at the hair

#### Ringed_Dark_Horn

Ringed horn of a goat. 17 layers. For the region Horn; the sizes in cm fit a model of 1.4 m.

- **Swatches to make:** `bone`
- **Take care:** The rings follow the way along the horn and lie closer to each other towards the point; every ring has its own tone.
- **Mask `ringrelief`:** height of the rings, 21 on the length of the horn
- **Mask `hornwarm`:** noise of 4 cm
- **Mask `ringtone`:** one tone per ring
- **Mask `hornline`:** dark grain drawn along the horn
- **Mask `hornlight`:** light grain
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `ringgap`:** the gaps between them
- **Mask `ringlip`:** their worn lips
- **Mask `hornworn`:** the front
- **Mask `horntip`:** its last third
- **Mask `horncrack`:** short splits
- **Mask `grime`:** hollows of the baked curvature, broken by noise
- **Mask `hornroot`:** the first centimetres at the hair
- **Mask `crevice`:** the darkest baked AO
- **Mask `edge`:** convex baked curvature, broken by noise

#### Worn_Cloven_Hoof

Worn hoof with dried mud. 18 layers. For the region Hoof; the sizes in cm fit a model of 2.7 m.

- **Take care:** Lighter, cooler and glossier than the hair over it (roughness 0.32 to 0.46), with a dark line of half a centimetre at the coronet: with the tone and the mud of the leg it read as a part of the leg. The rings lie at a constant distance from the hair line. Mud stays thin, or the horn is lost. On the ball the fibres of grunge_humidity stand in for the grain: there are no growth rings, no dark line at the coronet and no caked mud. The masks hoofrelief, hoofring, coronetline and mud of the creature give them.
- **Mask `hoofring`:** rings at a constant distance from the hair
- **Mask `coronet`:** the rim under the hair
- **Mask `occ`:** baked AO with strands in the transition
- **Mask `sole`:** what looks down
- **Mask `hoofcrack`:** splits from the ground up
- **Mask `hoofchip`:** the lowest centimetre
- **Mask `mudrelief`:** its height
- **Mask `mud`:** caked mud
- **Mask `coronetline`:** a dark line of half a centimetre under the hair

#### Old_Dry_Bone

Old dry bone, stained by earth. 8 layers. For the region bone; the sizes in cm fit a model of 2.3 m.

- **Swatches to make:** `bone`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `under`:** the lower third, darker from the ground

#### Butcher_Blade_Iron

Heavy forged blade with a ground edge, rust and dried blood. 32 layers. For the region Iron; the sizes in cm fit a model of 1.4 m.

- **Swatches to make:** `iron`
- **Take care:** Metallic 1 on steel, 0 on rust, grime and blood. The bright steel stays a narrow band at the edge: over the whole blade it looks like plastic. At game distance the blade reads a little dark.
- **Mask `hollow`:** recesses between the parts
- **Mask `crevice`:** contact with the next piece
- **Mask `hammer`:** height of the hammer dents
- **Mask `chiprelief`:** height of the flakes broken off at the edge
- **Mask `chipface`:** fresh steel in those flakes
- **Mask `chipline`:** their dark rims
- **Mask `forge`:** black skin left by the forge
- **Mask `forgepale`:** grey scale where that skin is thin
- **Mask `soot`:** broad soot
- **Mask `collar`:** the collar at the handle
- **Mask `steelpale`:** ground steel towards the edge
- **Mask `grind`:** grinding marks across the edge
- **Mask `bevel`:** the bevel
- **Mask `rusthalo`:** soft bloom round the rust
- **Mask `rust`:** rust patches
- **Mask `edgerust`:** rust along the edges
- **Mask `rustline`:** hairline cracks
- **Mask `pit`:** small pits
- **Mask `scratch`:** long scratches
- **Mask `ironedge`:** edges rubbed bright
- **Mask `edgebright`:** the cutting edge
- **Mask `bloodhalo`:** thin film round the blood
- **Mask `blood`:** dried blood
- **Mask `blood_deep`:** clots
- **Mask `blood_wet`:** wet blood

#### Rusted_Iron_Plate

Rusted iron of bars, bands and plates. 9 layers. For the region iron; the sizes in cm fit a model of 1.5 m.

- **Swatches to make:** `iron`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `wet`:** where water stays: recesses and sides without sky

#### Rusty_Forged_Iron

Forged iron with rust and worn bright edges. 12 layers. For the region Buckle; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `iron`
- **Take care:** Metallic 1 on the iron, 0 on rust, grime and blood. In BaseColor alone it looks too pale; judge it lit.
- **Mask `rust`:** rust patches from the recesses outwards
- **Mask `pit`:** small pits
- **Mask `groove`:** recesses of the baked normal
- **Mask `crevice`:** contact with leather or skin
- **Mask `ironedge`:** edges rubbed bright
- **Mask `ironblood`:** fresh blood

#### Tarnished_Bronze

Tarnished bronze with green runs. 8 layers. For the region bronze; the sizes in cm fit a model of 3.2 m.

- **Swatches to make:** `bronze`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `run`:** green runs down the upright faces

#### Bloody_Grip_Wood

Old dark wood polished by the hand. 11 layers. For the region Wood; the sizes in cm fit a model of 1.4 m.

- **Swatches to make:** `bone`
- **Take care:** The grain runs along the handle and is drawn by the mask; the swatch gives only a little relief.
- **Mask `hollow`:** recesses between the parts
- **Mask `crevice`:** contact with the next piece
- **Mask `grain`:** height of the grain
- **Mask `graindark`:** dark lines of the grain
- **Mask `grainlit`:** pale lines of the grain
- **Mask `woodblood`:** old blood
- **Mask `split`:** splits at the end

#### Old_Dry_Planks

Old dry planks, silvered and stained. 12 layers. For the region wood; the sizes in cm fit a model of 1.5 m.

- **Swatches to make:** `wood`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `plank`:** one tone per plank
- **Mask `burnt`:** charred parts
- **Mask `check`:** the checked skin of the charcoal
- **Mask `rustwater`:** rust water in the 28 cm below an iron part
- **Mask `foot`:** the lowest 22 cm, damp and dark

#### Old_Fired_Clay

Old fired clay with throwing marks. 8 layers. For the region clay; the sizes in cm fit a model of 1.4 m.

- **Swatches to make:** `clay`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `pot`:** one tone per pot
- **Mask `dust`:** dust on the faces that look up

#### Old_Hewn_Stone

Old hewn stone, sooted and chipped. 9 layers. For the region stone; the sizes in cm fit a model of 2.7 m.

- **Swatches to make:** `stone`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `bloom`:** brown bloom of the iron in the stone, stronger in the lowest 30 cm
- **Mask `soot`:** soot that ran down, on upright faces
- **Mask `lime`:** pale lime runs, on upright faces, never as hard lines

#### Butcher_Leather

Blood-soaked apron leather with gut stitches. 21 layers. For the region Apron; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `leather`
- **Take care:** Keep the blood to about a third of the sheet by percentile, more at the hem and near the wound: the first version was red all over and no longer read as leather.
- **Mask `lmottle`:** large dark old patches
- **Mask `loil`:** soft patches of oil and sweat
- **Mask `scuff`:** scuffed grain on the raised areas
- **Mask `lcrack`:** fine dry cracks
- **Mask `groove`:** folds of the baked normal
- **Mask `ridge`:** crests of the baked normal
- **Mask `ledge`:** cut edges of the leather
- **Mask `crevice`:** contact with the next piece
- **Mask `apronblood`:** old blood, soaked in, large soft patches
- **Mask `apronblood_deep`:** clots inside those patches
- **Mask `blooddrip`:** runs downwards
- **Mask `stitch`:** raised gut stitches along the seams
- **Mask `stitchhole`:** the holes beside them

#### Coarse_Wool

Coarse dirty wool with a drawn weave. 13 layers. For the region Wool; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `cloth`
- **Take care:** The weave is a mask drawn round the body, not the swatch: it needs threads several texels wide, or it turns to noise at game distance. Torn hems are geometry; the mask only lightens them.
- **Mask `weave`:** height of the threads
- **Mask `weavegap`:** gaps between the threads
- **Mask `thread`:** worn pale threads
- **Mask `wooldirt`:** mud and grease, more to the hem
- **Mask `woolblood`:** dried blood
- **Mask `groove`:** folds of the baked normal
- **Mask `ridge`:** crests of the baked normal
- **Mask `fray`:** the last centimetres of the hem
- **Mask `crevice`:** contact with the next piece

#### Frayed_Hemp_Rope

Frayed hemp rope. 5 layers. For the region rope; the sizes in cm fit a model of 3.2 m.

- **Swatches to make:** `rope`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.

#### Greasy_Grip_Wrap

Cloth strips wound round a grip, greased and bloody. 16 layers. For the region Wrap; the sizes in cm fit a model of 1.4 m.

- **Swatches to make:** `cloth`
- **Take care:** Each turn needs its own dark fold and one worn edge, or the grip reads as one tube.
- **Mask `hollow`:** recesses between the parts
- **Mask `crevice`:** contact with the next piece
- **Mask `weave`:** height of the threads
- **Mask `weavegap`:** gaps between the threads
- **Mask `thread`:** worn pale threads
- **Mask `wrapfold`:** wrinkles along the strip
- **Mask `wrapgrease`:** grease of the hand
- **Mask `wrapedge`:** worn edges of the strips
- **Mask `wrapblood`:** dried blood
- **Mask `wrapblood_deep`:** blood soaked in

#### Grimy_Leather_Strap

Worn strap leather with iron rivets. 18 layers. For the region Strap; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `leather`
- **Take care:** Rivets only where the high has one: a detector on the relief also finds belt edges and hems.
- **Mask `lmottle`:** large dark old patches
- **Mask `loil`:** soft patches of oil and sweat
- **Mask `scuff`:** scuffed grain on the raised areas
- **Mask `lcrack`:** fine dry cracks
- **Mask `groove`:** folds of the baked normal
- **Mask `ridge`:** crests of the baked normal
- **Mask `ledge`:** cut edges of the leather
- **Mask `crevice`:** contact with the next piece
- **Mask `apronblood`:** a little dried blood
- **Mask `rivet`:** heads of the rivets
- **Mask `rivetring`:** grease ring round each rivet

#### Dripped_Tallow

Dripped tallow of candles. 7 layers. For the region wax; the sizes in cm fit a model of 1.5 m.

- **Swatches to make:** `wax`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `flame`:** the top of a burning candle, where the light comes through

#### Ashen_Skin

Ashen skin over sinew. 20 layers. For the region Skin; the sizes in cm fit a model of 4.7 m.

- **Swatches to make:** `membrane2`, `muscle`
- **Mask `inner`:** skin that touches the furnace: burnt
- **Mask `blood`:** raw blood creeping in from the flesh next to the skin
- **Mask `root`:** the first millimetres around claws, hooks, horns or teeth: dark gum

#### Cold_Ash_Hide

Cold ash-pink hide with a dark crease net and a burnt border. 38 layers. For the region Skin; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `carapace`, `membrane2`, `skin`
- **Starts from:** Pale_Veined_Hide, ashen
- **Mask `skinrelief`:** height of the skin between the creases, and pores
- **Mask `mottle`:** warm patches
- **Mask `mottle_cold`:** cold patches
- **Mask `pale`:** pale patches
- **Mask `sore`:** sore patches, under the belt first
- **Mask `skinnet`:** net of creases, two sizes
- **Mask `capillary`:** hair-thin vessels
- **Mask `groove`:** furrows of the sculpture
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `ridge`:** crests of the sculpture
- **Mask `finepore`:** pores and hair wrinkles
- **Mask `vein_halo`:** bruise beside the veins
- **Mask `veins`:** branching veins
- **Mask `vein_relief`:** height of the veins
- **Mask `grime`:** dirt in the cavities
- **Mask `lipred`:** red skin round the mouth
- **Mask `gum`:** gum at the teeth
- **Mask `singe`:** singed skin before the border
- **Mask `burn`:** burnt skin, ragged border
- **Mask `burndark`:** darker plates of the burnt skin
- **Mask `burncells`:** cracks of the burnt skin
- **Mask `burnplates`:** height of the burnt plates
- **Mask `rawedge`:** raw flesh at the burnt border
- **Mask `gumline`:** line at the tooth
- **Mask `crevice`:** contact shadow
- **Mask `eyebag`:** hollow round the eye
- **Mask `eyelid`:** rim of the lid at the ball
- **Mask `edge`:** worn edges
- **Mask `grease`:** greasy patches
- **Mask `wet`:** lips and deep folds

#### Folded_Burnt_Hide

Burnt hide in thick folds. 30 layers. For the region Skin; the sizes in cm fit a model of 11.5 m.

- **Swatches to make:** `membrane2`, `skin`
- **Take care:** On deep folds keep the dark layers weak (0.1 to 0.35, colour about 112,70,62): the baked relief and shadow already darken them, and the usual strength reads as zebra stripes. The creases and their relief fade out inside the folds. The light of the ember on the material is left out: light belongs in the Emissive map. Gloss 0.67 and stronger vessels; at 0.60 the skin looked dry.
- **Mask `pale`:** noise of 36 cm
- **Mask `mottle`:** noise of 55 cm
- **Mask `mottle_cold`:** noise of 72 cm
- **Mask `skinnet`:** net of 21 and 8.5 cm, lines about 1 cm
- **Mask `scale`:** relief of the small net
- **Mask `wrinkle`:** creases of 6 and 3 cm drawn out along the folds, a third as strong inside a fold
- **Mask `wrinkle_relief`:** their relief, flat inside a fold
- **Mask `fibre`:** pale threads between them
- **Mask `sore`:** skin near raw flesh and slabs
- **Mask `skinfold`:** the lowest 15% of the relief of the high
- **Mask `vein_halo`:** bruise round the veins
- **Mask `veins`:** vessels that branch over the surface, 0.6 to 2.2 cm
- **Mask `vein_relief`:** their relief
- **Mask `scorch`:** burnt patches: fists, knees, some elsewhere
- **Mask `scab`:** dark scabs inside them
- **Mask `burn`:** scorched patches, more near the slabs
- **Mask `dirt`:** the lowest metre of fists and feet
- **Mask `raw`:** raw flesh at lips, ribs and, weaker, at the slabs
- **Mask `nail`:** the first centimetres round a claw

#### Newborn_Skin

Wet newborn skin. 25 layers. For the region Skin; the sizes in cm fit a model of 1.2 m.

- **Swatches to make:** `membrane2`, `muscle`
- **Take care:** Pale_Veined_Hide, pinker, wetter and at the scale of a creature of 1.2 m.
- **Mask `cord`:** the pale cords that run along the body on each ring
- **Mask `gaphalo`:** the raw flesh that climbs a ring out of the groove between two rings
- **Mask `gap`:** the wet bottom of that groove
- **Mask `blood`:** raw flesh round plates and hooks
- **Mask `root`:** dark flesh in the first millimetres round the hooks

#### Pale_Veined_Hide

Pale hide with red vessels over sinew. 22 layers. For the region Skin; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `membrane2`, `muscle`
- **Take care:** Built on Taut_Membrane and Wing_Skin, much paler. The vessels are best drawn on the creature; the library ones replace them here.
- **Mask `ribgap`:** the sunk skin between the ribs
- **Mask `blood`:** raw blood creeping in from the flesh next to the skin
- **Mask `root`:** the first millimetres around teeth and claws: dark flesh

#### Violet_Net_Hide

Pale mauve hide with blue-violet veins and raw red streaks. 39 layers. For the region Skin; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `carapace`, `membrane2`, `skin`
- **Starts from:** Pale_Veined_Hide and Cold_Ash_Hide, darker and greyer, with the raw red streaks of the concept beside the crust
- **Take care:** On the ball the cells of veins stand in for the creases and veiny for the vessels; they follow no body. The burnt scales, the raw edge at the crust, lips and lids come only from the masks of the creature.
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `lipred`:** red skin round the mouth
- **Mask `gum`:** gum at the tusks
- **Mask `gumline`:** line at the tusk
- **Mask `singe`:** soot on the skin before the crust
- **Mask `burn`:** burnt scales on the skin, bordered by their own cracks
- **Mask `burndark`:** darker facets of those scales
- **Mask `burncells`:** cracks of those scales
- **Mask `burnfacets`:** height of those scales
- **Mask `rawedge`:** raw flesh along the crust
- **Mask `eyebag`:** hollow round the eye
- **Mask `eyelid`:** rim of the lid at the ball
- **Mask `edge`:** worn edges
- **Mask `wet`:** lips and deep folds

#### Wet_Flesh

Wet dark red flesh. 9 layers. For the region Skin; the sizes in cm fit a model of 2.5 m.

- **Swatches to make:** `muscle`

#### Blood_Ear_Membrane

Blood red membrane with ribs in skin colour. 27 layers. For the region Ear; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `membrane2`
- **Starts from:** Wing_Skin, paler at the root
- **Mask `skinrelief`:** height of the skin between the creases, and pores
- **Mask `earlight`:** thin membrane
- **Mask `eardry`:** leathery patches
- **Mask `mottle`:** warm patches
- **Mask `mottle_cold`:** cold patches
- **Mask `earfold`:** tension folds
- **Mask `skinnet`:** net of creases, two sizes
- **Mask `capillary`:** hair-thin vessels
- **Mask `eardeep`:** deep blood at the root and between the ribs
- **Mask `earstrut`:** ribs
- **Mask `groove`:** furrows of the sculpture
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `ridge`:** crests of the sculpture
- **Mask `vein_halo`:** bruise beside the veins
- **Mask `veins`:** branching veins
- **Mask `vein_relief`:** height of the veins
- **Mask `earpale`:** thick edge and root
- **Mask `earpalenet`:** creases on that skin
- **Mask `earpaleocc`:** shadow on that skin
- **Mask `earscorch`:** scorched towards the torn rim
- **Mask `earburn`:** burnt torn rim
- **Mask `crevice`:** contact shadow
- **Mask `edge`:** worn edges

#### Blood_Red_Wing

Deep red dry wing skin with an open vessel net. 22 layers. For the region Membrane; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `membrane2`
- **Starts from:** Wing_Skin, deeper red, dry
- **Take care:** On the ball fibres stand in for the folds: they are not pulled from a wrist, and there is no darker skin at the bones and no scorched rim. The masks wingfold, wingdeep, wingnear, wingscorch and wingburn of the creature give them.
- **Mask `wingdeep`:** darker at the struts
- **Mask `wingnear`:** the vessels again, only beside the struts, darker
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `wingscorch`:** scorched towards the free rim
- **Mask `wingburn`:** the free rim
- **Mask `edge`:** worn edges

#### Brood_Egg_Shell

Veined shell of a brood egg. 8 layers. For the region egg; the sizes in cm fit a model of 3.4 m.

- **Swatches to make:** `egg`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `vein`:** raised veins of the high and the dark blood along them
- **Mask `inner`:** light from inside; it writes Emissive, weak: about a fiftieth of the coal of the braziers in the level

#### Brood_Membrane

Sealed brood membrane with a curled pup. 13 layers. For the region Membrane; the sizes in cm fit a model of 4.2 m.

- **Swatches to make:** `membrane2`
- **Take care:** Taut_Membrane made glassy: the pup curled round a round ember with streaks round it, over a warm red brown skin. A larger pup, no ember in the middle and a greyer skin were tried and refused.
- **Mask `memhaze`:** pale haze on the upper half of the bulge
- **Mask `embertint`:** warm glow round the ember, falling off towards the rim
- **Mask `pup`:** dark outline of the curled pup
- **Mask `pup_light`:** its plates and rings
- **Mask `memvein`:** fine veins from the rim inwards
- **Mask `streak`:** stretch marks round the ember
- **Mask `memrim`:** blood ring where the skin meets the rim

#### Brood_Resin_Web

Amber resin web of the brood. 7 layers. For the region resin; the sizes in cm fit a model of 3.4 m.

- **Swatches to make:** `resin`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.
- **Mask `thin`:** thin places and free edges, where light comes through; it also writes a weak Emissive

#### Taut_Membrane

Taut membrane skin with vessels. 24 layers. For the region Skin; the sizes in cm fit a model of 0.8 m.

- **Swatches to make:** `membrane2`, `muscle`
- **Take care:** The veins here come from the library of UzPainter. Veins drawn on the creature (M_veins, M_vein_halo, M_vein_relief) follow its anatomy and replace them when the mask folder has them.
- **Mask `limb`:** the limbs: striated relief and grey-violet skin where the skin lies on muscle instead of being blown up
- **Mask `furnace`:** where the furnace behind the skin glows through it
- **Mask `waist`:** raw blood creeping in from the flesh next to the skin
- **Mask `lip`:** the torn lip of an opening
- **Mask `lip_relief`:** the swollen lip of an opening
- **Mask `lip_dark`:** the burnt inner side of an opening
- **Mask `root`:** the first millimetres around claws, hooks, horns or teeth: dark gum

#### Wing_Skin

Dry dried-blood wing skin. 19 layers. For the region WingSkin; the sizes in cm fit a model of 4.7 m.

- **Swatches to make:** `membrane2`
- **Mask `flesh`:** raw flesh from the arm onto the wing
- **Mask `wrinkle`:** tension folds that run from the struts
- **Mask `scorch`:** scorched stretches towards the rim
- **Mask `burn`:** the burnt rim of the cuts
- **Mask `rim_relief`:** the shrunken rim of the cuts

#### Black_Wet_Eye

Black wet eye with an ember for an iris. 12 layers. For the region Eye; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `bone`
- **Starts from:** Small_Pale_Eye for the build; here a black wet ball with an ember for an iris
- **Mask `eyeiris`:** disc of the iris
- **Mask `eyeember`:** the iris as an ember: lighter below, gone before the rim
- **Mask `eyestreak`:** streaks from the pupil outwards
- **Mask `eyehot`:** the light spot under the pupil
- **Mask `eyering`:** dark ring round the iris
- **Mask `eyepupil`:** the pupil
- **Mask `eyespot`:** one small spot of light, on the same side of both balls
- **Mask `eyerim`:** where the ball meets the lids
- **Mask `eyeglow`:** the weak glow of the iris

#### Mouth_Lining

Wet mouth lining. 14 layers. For the region Lining; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `muscle`
- **Take care:** Bake the occlusion with the mouth open. The top layer keeps the median roughness at 0.43: at 0.16 the lining mirrored a blue sky in Unreal, even with the mouth closed.
- **Mask `tongue`:** the raised middle of the mouth floor
- **Mask `throat`:** the depth of the throat, towards black

#### Pit_Rim

Raw rim of a pit with a bony lip. 18 layers. For the region Rim; the sizes in cm fit a model of 4.2 m.

- **Swatches to make:** `muscle`
- **Take care:** Wet_Muscle with a lip after Blood_Ivory. The pale lip is what separates one pit from the next at game distance.
- **Mask `ridge`:** crests of the baked normal
- **Mask `tendon`:** strands across the ring
- **Mask `groove`:** furrows of the baked normal
- **Mask `net`:** vessel net
- **Mask `pale`:** crest of the lip
- **Mask `seg`:** dark cuts between the segments of the lip
- **Mask `foot`:** the first centimetres next to the membrane
- **Mask `crevice`:** contact with the next ring
- **Mask `web`:** mucus strings

#### Small_Pale_Eye

Small pale eye with a milky iris. 10 layers. For the region Eye; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `membrane2`
- **Take care:** No relief on the ball and roughness 0.05 over all of it. The iris must be clearly darker than the white, with a dark ring and a small pupil: the first version had neither, and was refused. The masks are circles round a centre measured in 3D; a moist red lid belongs to the skin.
- **Mask `eyepink`:** pink towards the corners
- **Mask `eyevessel`:** thin red vessels
- **Mask `eyeiris`:** disc of the iris
- **Mask `eyestreak`:** streaks from the pupil outwards
- **Mask `eyering`:** dark ring round the iris
- **Mask `eyepupil`:** the pupil
- **Mask `eyetop`:** shadow of the upper lid
- **Mask `eyerim`:** where the ball meets the lids

#### Twisted_Sinew

Wet red strands wound round each other. 21 layers. For the region Tail; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `muscle`
- **Starts from:** Wet_Flesh and Wet_Muscle, wound in strands as on the concept
- **Mask `strand`:** height of three strands wound round the tail
- **Mask `tailroot`:** darker root
- **Mask `spade`:** the spade
- **Mask `groove`:** furrows of the sculpture
- **Mask `strandgap`:** dark between the strands
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `sinew`:** pale fibres along the strands
- **Mask `ridge`:** crests of the sculpture
- **Mask `spaderib`:** ribs of the spade
- **Mask `vein_halo`:** bruise beside the veins
- **Mask `veins`:** branching veins
- **Mask `vein_relief`:** height of the veins
- **Mask `spaderim`:** scorched rim of the spade
- **Mask `grime`:** dirt in the cavities
- **Mask `crevice`:** contact shadow
- **Mask `edge`:** worn edges

#### Wet_Gum

Wet gum collar. 14 layers. For the region Gum; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `muscle`
- **Mask `root`:** the first millimetres around teeth and claws: dark flesh
- **Mask `gumline`:** a thin line where the tooth leaves the gum
- **Mask `throat`:** the depth of the throat, towards black
- **Mask `inner`:** the gum towards the back of the mouth: less mirror, so it does not reflect the sky; the front gum stays wet

#### Wet_Muscle

Raw muscle and tendon. 11 layers. For the region Muscle; the sizes in cm fit a model of 0.8 m.

- **Swatches to make:** `muscle`
- **Take care:** The fibre follows the size of the creature: tiles of 8 cm on a body of 0.6 m, 12 to 15 cm on bodies of 2 to 4 m.
- **Mask `root`:** the first millimetres around claws, hooks, horns or teeth: dark gum

#### Blood_Ivory

Ivory teeth and bone with blood. 7 layers. For the region Bone; the sizes in cm fit a model of 2.5 m.

- **Swatches to make:** `bone`

#### Bloody_Claw

Dark horn claw that turns to wet blood. 16 layers. For the region Claw; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `bone`
- **Starts from:** Dark_Horn, with blood; every claw its own reach
- **Take care:** Goals, measured on the region of the final maps, 8 texels inside at 4096: L* median 16 to 22, p95 over 45, chroma under 18 in the root third. Refused before: a warm red-brown middle with pale sides and polished edges over a quarter of the claw, which reads as a finger of flesh; and a pale band along the ridge, which reads as a stripe. The paint it comes from measured L* 5.4 / 14.4 / 35.9 and was accepted by eye: reach the p95 with pale horn at the root, never with a wider ridge. The striation shows in the colour and in the normal; every claw has its own reach.
- **Mask `clawstria`:** lengthwise striation of the horn, as height
- **Mask `clawdark`:** the dark lines of the striation
- **Mask `clawpale`:** the pale lines of the striation, near the root
- **Mask `clawroot`:** the first tenth at the flesh
- **Mask `clawblood`:** from the first third to the point, ragged, each claw with its own reach
- **Mask `clawdeep`:** the thick part of the blood
- **Mask `clawblack`:** the very point of some claws
- **Mask `clawridge`:** one narrow line on the outer ridge, broken up
- **Mask `clawcrack`:** fine splits along the horn
- **Mask `crevice`:** contact shadow

#### Bloody_Fangs

Fangs with blood of their own. 16 layers. For the region Teeth; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `bone`
- **Take care:** The blood must differ from tooth to tooth (reach, edge, streaks): one recipe repeated on every tooth was refused. The per-tooth masks come from the creature.
- **Mask `enamel`:** lines along each tooth, from root to tip
- **Mask `warm`:** the root half of each tooth: dentine
- **Mask `back`:** the small rear teeth
- **Mask `amber`:** a wider stain under the blood of each tooth
- **Mask `bleed`:** streaks that run from the gum down each tooth, each with its own length
- **Mask `root`:** the first millimetres around teeth and claws: dark flesh
- **Mask `tip`:** the point of each tooth, each with its own reach
- **Mask `deep`:** the thick middle of the blood

#### Burnt_Banded_Horn

Bone horn with a burnt band and a blood tip. 17 layers. For the region Hook; the sizes in cm fit a model of 3.6 m.

- **Swatches to make:** `bone`
- **Take care:** Keep Polished edges at 3%: the smart mask covers the whole of a thin horn, and at 12% it washed out the band and the blood. Bands and tips are drawn along each horn, so the ball does not show them.
- **Mask `enamel`:** soft lines along the horn
- **Mask `crack`:** thin dark grain along the horn
- **Mask `warm`:** from the root to the middle, fading
- **Mask `burn`:** the charred band: starts at 8 to 16% of the length and ends at 42 to 60%, different on each horn, ragged edges
- **Mask `claw`:** a whole claw that is raw flesh to the tip (the mandibles)
- **Mask `amber`:** a thin stain where the blood ends
- **Mask `tip`:** blood on the last part of the horn
- **Mask `deep`:** clots inside the blood
- **Mask `root`:** raw flesh at the root

#### Burnt_Broken_Rib

Burnt broken rib. 17 layers. For the region Rib; the sizes in cm fit a model of 11.5 m.

- **Swatches to make:** `bone`
- **Take care:** Grain and cracks need the axis of each rib; samples along it must be closer than the width of a line, or the lines turn into rows of dots. The light of the ember on the material is left out: light belongs in the Emissive map.
- **Mask `ribpale`:** pale bone in stretches along the grain
- **Mask `ribgrain`:** dark grain of 6 and 3 cm, 84 and 44 cm long along the axis
- **Mask `ribrelief`:** its relief
- **Mask `ribcrack`:** cracks round pieces of 24 cm drawn out along the axis
- **Mask `ribtip`:** the last third, charred
- **Mask `ribrootdark`:** stain above the flesh
- **Mask `ribroot`:** flesh climbing up to 85 cm in tongues

#### Clean_Dark_Claw

Dark horn claw, grey at the root, black and wet at the point. 18 layers. For the region Claw; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `bone`
- **Starts from:** Dark_Horn with the striation of Bloody_Claw and no blood; every claw its own reach
- **Take care:** On the ball fibres stand in for the striation: there is no grey root, no black wet point, no growth ring and no worn line on the ridge (Edges Uber in its place gave camouflage). The masks clawroot, clawtip, clawring and clawridge of the creature give them.
- **Mask `clawtip`:** darker by degrees from the middle to the point
- **Mask `clawring`:** growth rings
- **Mask `clawridge`:** one worn line on the outer ridge, broken up
- **Mask `clawdent`:** height of the horn round the chips; from nothing at the root
- **Mask `clawgum`:** line at the skin

#### Crowded_Bloody_Teeth

Many short teeth, every one with its own blood. 21 layers. For the region Tooth; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `bone`
- **Starts from:** Bloody_Fangs: its layers and blood; for short teeth with wider lengthwise streaks, a wet film down the outer face and blood tooth by tooth
- **Take care:** Goals, measured on the region of the final maps, 8 texels inside at 4096: L* median 44 to 50, p5 under 12, p95 over 60; gloss (1 - roughness) p10 under 0.73, p90 at least 0.90. Refused before: an even red band at the gum, the same on every tooth; dentine over most of the tooth; one gloss value. The paint it comes from measured L* 5.8 / 41.6 / 66.6 and gloss .765 / .855 / .937 and was accepted by eye. The masks go tooth by tooth: five kinds (blood on both ends, only the point, down one side, dirty root, nearly clean), never two of a kind side by side.
- **Mask `toothenamel`:** fine lines along each tooth, from root to point
- **Mask `toothdark`:** warm streaks along each tooth, colour and relief
- **Mask `toothpale`:** pale streaks between them, outer two thirds
- **Mask `toothwarm`:** dentine: the third of the tooth at the gum, ragged
- **Mask `toothback`:** the small teeth
- **Mask `toothcrack`:** fine lengthwise cracks, broken up
- **Mask `toothshelf`:** the ledge of gum between two teeth, where the tooth piece holds it
- **Mask `crevice`:** contact shadow
- **Mask `toothamber`:** a wider stain under the blood of each tooth
- **Mask `toothbleed`:** streaks that run from the gum along each tooth, each with its own length and edge
- **Mask `toothline`:** the first tenth at the gum, ragged
- **Mask `toothtip`:** the point of about half of the teeth, each with its own reach
- **Mask `toothdeep`:** the thick middle of the blood
- **Mask `toothwet`:** the wet film down the outer face of each tooth: one sharp highlight

#### Dark_Horn

Dark horn claw. 10 layers. For the region Bone; the sizes in cm fit a model of 4.7 m.

- **Swatches to make:** `bone`
- **Mask `root`:** the first millimetres around claws, hooks, horns or teeth: dark gum
- **Mask `tip`:** the points of claws and teeth: blood
- **Variant, Burnt strut:** colour 23,17,16 and roughness 0.40 in the layer "Dark horn of the claws"

#### Old_Clean_Ivory

Old ivory tusk without blood, brown at the root. 19 layers. For the region Tusk; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `bone`
- **Starts from:** Blood_Ivory without its blood, as on the concept: the change from root to tip is soft and runs in long tongues
- **Take care:** On the ball fibres stand in for the grain and clouds for the brown of the root: there is no way from root to point. The masks tuskroot, tuskdeep and tusktip of the creature give it.
- **Mask `tuskdeep`:** the same, shorter and darker
- **Mask `tusktip`:** the polished point, coming in slowly
- **Mask `tuskdent`:** height of the horn round the chips, so that these lie deeper; from nothing at the root
- **Mask `tuskgum`:** wet line at the gum

#### Ringed_Copper_Horn

Ringed horn with copper lips, burnt at the root. 21 layers. For the region Horn; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `bone`
- **Starts from:** Dark_Horn with the copper lips of Charred_Skull
- **Take care:** On the ball fibres stand in for the grain: there are no rings, no burnt root and no polished point. The masks ringgap, ringlip, hornroot and horntip of the creature give them.
- **Mask `hornroot`:** burnt third at the root, soft
- **Mask `horntip`:** paler, polished half at the point, soft
- **Mask `ringgap`:** gaps between the rings
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `ringlip`:** worn lips of the rings
- **Mask `hornfoot`:** dark foot at the brow
- **Mask `edge`:** worn edges

#### Weathered_Wing_Bone

Weathered brown bone with pale knuckles. 20 layers. For the region Strut; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `bone`
- **Starts from:** Burnt_Broken_Rib, as weathered bone; the wing arm carries flesh and sinew
- **Take care:** On the ball the fibres of grunge_humidity stand in for the grain, all in one direction, and clouds for the pale knuckles. The dark point and the flesh of an arm come only from the masks of the creature.
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `struttip`:** free point of the rod
- **Mask `strutflesh`:** where the bone carries flesh
- **Mask `fleshnet`:** creases on that flesh
- **Mask `fleshocc`:** shadow on that flesh
- **Mask `strutsinew`:** pale sinews along that flesh
- **Mask `strutroot`:** skin that climbs from the membrane
- **Mask `edge`:** worn edges

#### Brood_Nest_Crust

Crust of the brood nest. 6 layers. For the region crust; the sizes in cm fit a model of 3.0 m.

- **Swatches to make:** `crust`
- **Take care:** On a piece most masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Edges and depths there: edges that stand open, from the curvature of the bake; depths, from the occlusion of the bake.

#### Burnt_Crust

Burnt basalt crust. 8 layers. For the region Carapace; the sizes in cm fit a model of 0.8 m.

- **Swatches to make:** `crust2`
- **Variant, Burnt wood carapace:** the same crust at 34 cm with height_op 0.3, plus a Height-only fill of the carapace swatch at 14 cm, op 0.16, that breaks the grain; worn edges 150,108,78 at 0.14. Too close to this one for a material of its own.

#### Charred_Leaf_Scales

Dry warm brown-black leaf scales, every scale its own tone. 25 layers. For the region Crust; the sizes in cm fit a model of 5.3 m.

- **Swatches to make:** `carapace`, `crust2`
- **Starts from:** Charred_Skull and Chipped_Slate_Plate, dry and matte like burnt wood
- **Take care:** On the ball clouds stand in for the tone of every scale and the cells of veins for the facets: there are no layers and no lips. The masks scaledark, scalewarm, scalepale, layerdark and leaflip of the creature give them.
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `ridge`:** crests of the sculpture
- **Mask `facetlip`:** thin worn lip beside a crack
- **Mask `edge`:** worn edges

#### Charred_Skull

Charred bone plates. 16 layers. For the region Carapace; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `carapace`, `crust2`
- **Take care:** Copper stays on the edges: spread over the plates it reads as rust.
- **Mask `rim`:** the edges of the plates
- **Mask `root`:** the first millimetres around teeth and claws: dark flesh

#### Chipped_Slate_Plate

Chipped slate plate. 23 layers. For the region Plate; the sizes in cm fit a model of 3.6 m.

- **Swatches to make:** `carapace`, `crust2`
- **Take care:** The first pass used leather cells and the slabs read as leather; the chipped layers replaced them and the cells stay at a third. The cells (2 cm and 0.85 cm) and the strata are drawn on the creature: the library grunge stands in for the cells, and the strata stay black, so the ball shows the slab without its layers.
- **Mask `grain`:** fine burnt grain along the slab
- **Mask `strata`:** relief of the broken layers: contours of a long noise (cells of 2.6 x 17 x 3 cm, long along the slab; 4.6 levels plus finer noise): each level rises over 86% of its step and drops in the last 14%
- **Mask `strata_dark`:** the first 13% of each step, under the drop
- **Mask `strata_lit`:** the lip of each step, 62% to 93% of it, broken by noise
- **Mask `rim`:** the edge of each slab, where the copper dries
- **Mask `edgewear`:** worn parts of that edge
- **Mask `root`:** raw flesh where the slab leaves the skin or the gum

#### Cracked_Charcoal_Slab

Charcoal slab cut by long cracks. 29 layers. For the region Plate; the sizes in cm fit a model of 11.5 m.

- **Swatches to make:** `carapace`, `crust`, `crust2`
- **Take care:** The cracks lead, not the relief: the first pass had strong swatch heights and round cells and read as brown pebbles. Pieces are cells whose distance counts 0.4 times along the slab. The baked grooves of the high stay at 0.3, or its knobs show as spots. The light of the ember on the material is left out: light belongs in the Emissive map.
- **Mask `piece`:** one value per piece, so neighbours differ a little
- **Mask `soot`:** broad noise of 85 cm
- **Mask `ash`:** noise of 17 cm in patches of 90 cm
- **Mask `grain`:** fine burnt grain, 2.6 cm across, 32 cm long along the slab
- **Mask `strata`:** relief of the broken layers: contours of a long noise (cells of 42 cm drawn out over 150 cm along the slab, 3.6 levels): rises over 84% of a step, drops in the last 16%
- **Mask `strata_dark`:** the first 17% of each step
- **Mask `strata_lit`:** the lip of each step, 56% to 95%, broken by noise of 6 cm
- **Mask `slabside`:** the broken side below a free edge, 2 to 17 cm from it
- **Mask `rimstep`:** relief of two steps there, at 7.5 and 20 cm
- **Mask `rimcrack`:** a crack that follows the edge at 6.6 and 19 cm
- **Mask `cell_relief`:** each piece a little higher or lower, bevelled at its cracks
- **Mask `cells`:** the cracks: pieces of 50 cm (width 1.9 cm) and, in patches, 25 cm (1.1 cm), drawn out along the slab
- **Mask `glint`:** a thin band 2.1 cm beside a crack, in stretches of 32 cm
- **Mask `crackember`:** the inner 1 cm of some cracks: head first, then the shoulders and what stands near the bowl
- **Mask `rim`:** the first 2 cm of a long outer edge that is not in shadow
- **Mask `wet`:** raw flesh where the slab leaves flesh or skin

#### Dark_Chitin

Polished dark chitin. 7 layers. For the region Carapace; the sizes in cm fit a model of 2.5 m.

- **Swatches to make:** `carapace`

#### Young_Charred_Plate

Young charred plate. 17 layers. For the region Plate; the sizes in cm fit a model of 1.2 m.

- **Swatches to make:** `carapace`, `crust2`
- **Take care:** Charred_Skull at the scale of plates of a few centimetres, colder. The cells are drawn on the creature; the library grunge replaces them here.
- **Mask `rim`:** the edge of each plate, where the copper dries
- **Mask `root`:** raw flesh where the plate leaves the skin or the gum

#### Ember_Throat

Thin throat skin with an ember behind it. 40 layers. For the region Pouch; the sizes in cm fit a model of 1.6 m.

- **Swatches to make:** `membrane2`, `skin`
- **Starts from:** Taut_Membrane and Furnace_Core over the skin of the creature
- **Mask `skinrelief`:** height of the skin between the creases, and pores
- **Mask `mottle`:** warm patches
- **Mask `mottle_cold`:** cold patches
- **Mask `pale`:** pale patches
- **Mask `sore`:** sore patches, under the belt first
- **Mask `skinnet`:** net of creases, two sizes
- **Mask `capillary`:** hair-thin vessels
- **Mask `groove`:** furrows of the sculpture
- **Mask `occ`:** soft shadow of the folds, with grain
- **Mask `ridge`:** crests of the sculpture
- **Mask `finepore`:** pores and hair wrinkles
- **Mask `vein_halo`:** bruise beside the veins
- **Mask `veins`:** branching veins
- **Mask `vein_relief`:** height of the veins
- **Mask `grime`:** dirt in the cavities
- **Mask `lipred`:** red skin round the mouth
- **Mask `gum`:** gum at the teeth
- **Mask `pouchin`:** the whole pouch, soft at its border
- **Mask `pouchnet`:** net of dark seams
- **Mask `emberhalo`:** warmth, 4 cm wide
- **Mask `ember`:** the glow behind the skin, 3 cm, cut by the seams
- **Mask `embercore`:** hot middle, 2 cm
- **Mask `embercrack`:** the seams where the glow is behind them
- **Mask `gumline`:** line at the tooth
- **Mask `crevice`:** contact shadow
- **Mask `eyebag`:** hollow round the eye
- **Mask `eyelid`:** rim of the lid at the ball
- **Mask `edge`:** worn edges
- **Mask `grease`:** greasy patches
- **Mask `wet`:** lips and deep folds

#### Furnace_Core

Furnace (emissive). 4 layers. For the region Core; the sizes in cm fit a model of 0.8 m.

- **Swatches to make:** `core`
- **Mask `char`:** the burnt rim of the furnace, where it meets the crust

#### Giant_Split_Bone

Giant bone split along its length by the weather. 10 layers. For the region bone; the sizes in cm fit a model of 8.0 m.

- **Swatches to make:** `bone`
- **Take care:** On the rib the cracks, the dark bands and the rust run along its bent axis; here they are slots, because only a piece has an axis. The sizes are given for a rib of 8 m.
- **Mask `crack`:** narrow dark cracks along the length, about 11 cm apart and 3.5 m long on the rib
- **Mask `band`:** broad darker bands along the length, 40 cm wide
- **Mask `under`:** the lowest quarter, darker from the ground

#### Iron_Gate_Sheet

Lapped iron sheets with rust that runs from the bands. 9 layers. For the region iron; the sizes in cm fit a model of 10.0 m.

- **Swatches to make:** `iron_sheet`
- **Take care:** On the gate every sheet has its own tone and dark joints, found from its place; here the joints and the runs are slots.
- **Mask `joint`:** the joints between two sheets, 4 cm wide
- **Mask `rustrun`:** rust that runs down from a band, 80 cm long, fading

#### Dark_Tree_Sap

Dark red sap that bleeds from a dead tree. 5 layers. For the region resin; the sizes in cm fit a model of 2.9 m.

- **Swatches to make:** `resin_sap`
- **Take care:** On the trees the light places come from open edges and clouds of 30 cm, the dark ones from the occlusion of the bake. The swatch is made from the one of Brood_Resin_Web with its relief flattened: the photographed one turned pink with white sparkles.

#### Petrified_Bark

Petrified bark with rust brown ridges and dark furrows. 10 layers. For the region wood; the sizes in cm fit a model of 12.2 m.

- **Swatches to make:** `wood_char`
- **Take care:** On the trees the ridges and the furrows come from the curvature and the occlusion of the bake; here the smart masks stand for them. Every tree shifts all the tones together to those of its plate; the ones here are those of one piece. The spots are wide on purpose: at the size they have on a chair they went across a branch like rings.
- **Mask `check`:** the checked skin of the charcoal
- **Mask `foot`:** the lowest 22 cm of a tree of 2.5 m, damp and dark; it grows with the tree

#### Scorched_Planks

Grey planks burnt by a passing fire. 11 layers. For the region wood; the sizes in cm fit a model of 3.5 m.

- **Swatches to make:** `wood_char`
- **Take care:** On a piece the masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Every piece shifts all the tones together to those of its plate; the ones here are those of one piece.
- **Mask `check`:** the checked skin of the charcoal
- **Mask `rustwater`:** rust water in the 28 cm below an iron part
- **Mask `foot`:** the lowest 22 cm, damp and dark

#### Black_Fluted_Rock

Charcoal rock with rust veins down its flutes. 7 layers. For the region stone; the sizes in cm fit a model of 100.0 m.

- **Swatches to make:** `stone_black`
- **Take care:** On the spire the veins and the charcoal streaks run along its curved axis; here they are slots, because only a piece has an axis. The spire is 100 m high: its sizes are given for that.
- **Mask `charcoal`:** streaks of charcoal along the flutes, about 6 m wide and 110 m long on the spire
- **Mask `rustvein`:** rust veins along the flutes, about 9 m wide and 175 m long, a quarter of the surface

#### Fen_Ash_Clods

Damp charcoal ash in clods. 5 layers. For the region stone; the sizes in cm fit a model of 4.0 m.

- **Swatches to make:** `stone_black`
- **Take care:** Colours measured on the plate; the first version was lighter and turned mauve in the light.

#### Red_Bedded_Rock

Rust red rock with hard black beds. 10 layers. For the region stone; the sizes in cm fit a model of 8.0 m.

- **Swatches to make:** `stone_rust`
- **Take care:** On the rocks the crust is found on the shape itself: how far a bed stands out of the wall round it; here that place is the slot blackbed and clouds stand for the rest. Every rock shifts all the tones together to those of its plate; the ones here are those of one piece.
- **Mask `blackbed`:** the beds that stand out by more than about 5 cm, and the upper tenth of the rock
- **Mask `opentop`:** faces that look up under the open sky
- **Mask `thinrun`:** thin dark runs, on upright faces only

#### Sawn_Sulphur_Block

Sawn block of raw sulphur. 6 layers. For the region crust; the sizes in cm fit a model of 2.0 m.

- **Swatches to make:** `crust_block`
- **Take care:** The yellow is ochre, not lemon: under a red sky a clean yellow glows.

#### Sooted_Limestone

Pale limestone under old soot. 9 layers. For the region stone; the sizes in cm fit a model of 1.5 m.

- **Swatches to make:** `stone_lime`
- **Take care:** On a piece the masks come from the place of every texel in space (`Pipeline/environment/props/`); here clouds of the same size stand for them, and what only a piece can give is a slot. Every piece shifts all the tones together to those of its plate; the ones here are those of one piece.
- **Mask `sootrun`:** soot that ran down, on upright faces only, streaks up to six times as long as wide
- **Mask `thinrun`:** thin dark runs a few centimetres wide, on upright faces only

#### Sulphur_Curtain_Crust

Pale mineral curtains with sulphur and rust. 8 layers. For the region crust; the sizes in cm fit a model of 6.0 m.

- **Swatches to make:** `crust_mineral`
- **Take care:** The colours are clusters measured on the plate and stand as they are: matched afterwards, the blue of a yellow stone was doubled, its pale places turned blue and the brown ones olive.
- **Mask `curtain`:** pale runs that hang down upright faces, about 10 cm wide and 130 cm long
- **Mask `opentop`:** faces that look up under the open sky, in broad patches

#### Ashen_Canvas

Pale canvas soiled by ash and smoke. 7 layers. For the region cloth; the sizes in cm fit a model of 3.3 m.

- **Swatches to make:** `cloth_canvas`
- **Take care:** On the tent the soiled hem comes from the height above the ground and the dirt in the folds from the occlusion of the bake; here clouds of the same size and the smart masks stand for them, and what only a piece can give is a slot. The first swatch, a red cloth, gave the tent a camouflage: the canvas has one of its own.
- **Mask `hem`:** the lowest 40 percent of the cloth, soaked and dark

<!-- end of index -->
