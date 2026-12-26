# 3D from pictures on this computer: Direct3D-V3 1.1 and TRELLIS.2

Every high is generated here, without credits, and without internet once it is installed. The rule: `AGENTS.override.md` section 2.

| What | First | When that is not enough |
|---|---|---|
| Creatures, characters, equipment, hand items | **Direct3D-V3 1.1** from four views, about 22 minutes | TRELLIS.2, then Meshy |
| Props and scenery pieces | **Direct3D-V3 1.1** too, from four views or one picture, 2 to 7 minutes in the test | TRELLIS.2, then Meshy |

Why these two, from tests on the same pictures:

- **Props:** six pieces (wheel, broken block, hollow tree, chest, chain anchor, wrecked engine of war). TRELLIS.2 had nails, grooves, wood grain, stone that breaks like stone and bark all round; Pixal3D and Direct3D-V3 left stone soft or
  lost the back. Against Meshy it was the better one on all six, though Meshy keeps a long straight axle and a round rim better.
- **Creatures:** four views instead of one picture took away every fault of the back, the tail and the pose. Hands came out with five fingers apart, knuckles and nails, straps and buckles clean. The face stays the weak place.
- **Left out:** Hunyuan3D (its licence forbids the use of the results in the European Union, the United Kingdom and South Korea), models under CC BY-NC (not for commercial work).

The way of a prop from the idea to the engine: [Props-Guide](../../../Docs/Props-Guide.md).

## Install

`setup/install.ps1 -Props3D` or `-Creatures3D` does it ([INSTALL.md](../../../INSTALL.md)). What it calls, and what it needs:

| Needs | Measured |
|---|---|
| Windows, an NVIDIA card with a driver for CUDA 13 | RTX 4090, 24 GB. The highest use of the whole card, other programs included, was 16 to 21 GB per object. A smaller card was not tried |
| Memory | 127 GB; the generator lends about 10 GB of it to the card. Less was not tried |
| Disk | 13 GB of weights for TRELLIS.2, 33 GB more for Direct3D-V3, 5 GB of programs; a raw mesh is 300 to 800 MB |
| Git Bash, [uv](https://docs.astral.sh/uv/) (`winget install -e --id astral-sh.uv`) and the system Python 3.13 with the packages of `setup/requirements.txt` | |

From the root of the repository, in Git Bash:

```bash
bash Pipeline/generation/local3d/install.sh code      # ComfyUI at a fixed version and its own Python
bash Pipeline/generation/local3d/install.sh models    # the weights of TRELLIS.2, 13 GB; run it again after a broken download
bash Pipeline/generation/local3d/install.sh others    # Direct3D-V3 1.1 with the Pixal3D it starts from, 33 GB more: needed for every high, props and creatures
```

Everything lies in `Tools/local3d/`, which git ignores; to remove it, delete that folder. The steps after the generator also use `Tools/mesh-venv` and `Tools/uv-relax-lib`; `code` makes them when they are missing.

TRELLIS.2 takes one picture only. Pixal3D and Direct3D-V3 also take the other sides of the object. `--models direct` alone is enough, it makes its Pixal3D mesh itself.

**Licences** (read in December 2026, read them again before you sell): Direct3D-V3, Pixal3D and TRELLIS.2 are MIT, and so is BiRefNet, which cuts the object out of the picture. The picture encoder DINOv3 has Meta's own licence: free of
charge, commercial use allowed, not for military use; its notice is owed by who passes on the weights, not by who sells a model. This is a reading by the authors, not a lawyer's.

## Make the high of a creature

1. **Four views** by GPT, in the rest pose, approved by the owner: front, left, back, right, each a true side of the same posed creature and named by its own left and right. No hair, no hand item, hands
   open with the palm toward the thigh, the gaps between the fingers seen in the side views. The script brings them to one scale.
2. **The same four in clay,** again by GPT: one matte grey, the outline untouched, only the colour taken away. A text that works, given together with the coloured view:

   > Turn this picture into an unpainted clay sculpture of exactly the same creature. Keep the outline, the pose, the proportions, the camera and the size in the frame pixel for pixel. One matte light-grey clay everywhere, no colour, no
   > texture, no pattern. The form stays exactly as deep, as soft and as calm as the picture shows it: nothing deeper, nothing sharper, nothing added, no rib, vein, furrow or line that the picture does not show. Paint, stains and shadows disappear. Soft even studio light, plain light background, no
   > ground shadow, nothing added.

3. **Generate and clean,** in Git Bash from the root of the repository:

```bash
P=Tools/local3d/venv/Scripts/python.exe; G="Creatures/<Family>/<Name>"; C="$G/Concept/<Name>-03-Clay"
$P Pipeline/generation/local3d/local3d.py --out "$G/Temp/high" --models direct --left "$C-Left-v1.png" --back "$C-Back-v1.png" --right "$C-Right-v1.png" "$C-Front-v1.png"
$P Pipeline/generation/local3d/clean.py --resolution 1536 --triangles 3000000 "$G/Temp/high/<Name>-03-Clay-Front-v1-direct.glb"
```

   The first writes `<picture>-direct.glb`, geometry only and not decimated, and `times.json`; the second `<picture>-direct-clean.npz`, one closed surface with Z up. Measured on a humanoid of 2 to 3 m: 1323 s, 9.60 million triangles raw,
   2.66 million cleaned.
   **A body that is longer than tall:** set `fov` of the four-view conditioning in `local3d.py` to 4 in place of 20, or the hind legs come out thin and off the ground. After every generation from four views run
   `$P Pipeline/generation/local3d/view_check.py RAW.glb FRONT.png BACK.png LEFT.png`; card [generation-long-body-perspective-shrinks-hind-legs](../../../Docs/Lessons/generation-long-body-perspective-shrinks-hind-legs.md).
4. **Look at the whole and up close,** in this order: face, eyes, ears, hands, hooves, back, tail. In a picture of the whole creature the face is only about 110 pixels wide, so it is the weakest place.

| What is wrong | Cure |
|---|---|
| Something small too much, such as a hook on the cheek | cut it off by script. `--again 1` (another starting number) is a new throw for the whole body: once it took the hooks away and gave torn ears, a beak and no tail |
| Eyes small or shut | none here: separate spheres go into the sockets (`Pipeline/creature/eyes_blender.py`) |
| A wrong form that the views do show | `--again 1`, once |
| A wrong form that the views do not show, or show differently from each other | a clearer view |
| Still not enough | TRELLIS.2 from the front picture (`--models trellis`, without the other sides); after that Meshy, the credits told to the owner first |

Nothing heavy beside it: for Direct3D-V3 the script keeps 15 GB more of the memory free, after a run had fallen at its last stage beside two paints.

## Make a prop

1. **Picture:** `<biome>/Concept/Props/<Name>.png`, by GPT: the object alone and whole, on a plain light ground, filling the frame, front and one side visible. With several substances also `<Name>-ID.png`: the same picture, each substance
   one flat colour (`INK` in [props_id.py](../../environment/props/props_id.py)), the ground grey 128. [pictures.py](../../environment/props/pictures.py) makes both.
   **The other sides,** for a thing that does not look alike from all of them: `<Name>-left.png`, `<Name>-back.png`, `<Name>-right.png`, made by GPT from the approved picture and named by the object's own sides.
   The model sets its four cameras a quarter turn apart and level with the object. So all four pictures are straight views from that height, the front included; a three-quarter front contradicts the sides. Where the
   approved picture is a three-quarter one, GPT makes the straight front from it too, and that one is `<Name>.png`. Four views are proven on a creature, not yet on a prop.
2. **Line in `<biome>/Project/props_tables.py`:** `P = {'Chest': ('Chest', 0, 'l', 1.10, 0, 'wood iron', {})}` = name, 0, `h` height or `l` longest side, metres, quarter turns that bring the front
   to -Y, substances, paint options. Every key with its meaning: [examples/props_tables.py](../../environment/props/examples/props_tables.py).
   Only that one measure is set; the other two come from the picture, and they are often too thick: a beam asked 3.0 x 0.20 m came 0.40 m wide. So what a house is **built of** (beams, boards, roof,
   wall pieces) also gets `FIT = {'Beam': (3.0, .20, .20)}`: long, deep, high in metres, its origin in the middle. Furniture, trees and rocks never: they keep their proportions, and the place is laid out by their true size.
3. **Run** in Git Bash:

```bash
PROPS_HOME=Environments/<Biome> python Pipeline/generation/local3d/make_props.py Chest Barrel
```

   It takes the other sides when they lie beside the front picture, and says so when they do not. A piece that is there already is not made again, whatever made it.

4. **Look** at `<biome>/Project/local/look-high.jpg`, `look-id.jpg`, `look-low.jpg` and `look-islands.jpg`, four sides each. Is the form right? Is it level? Does the front look to -Y? Is every
   substance the right one?

| What is wrong | Cure |
|---|---|
| Size, turn, list of substances | correct the table, then `make_props.py NAME --high` (`--sheet=redo` beside a run that is still going, so that the pictures do not mix) |
| It lies askew | `TURN = {'Chest': 12}`, degrees; then `--high` |
| The low tears holes between boards | more triangles in `TRIS`: a wall of ten boards tore at 3500; then `--low` |
| One place has the wrong substance | `rules()` in `props_tables.py` says it by measure; helpers in [areas.py](../../environment/props/areas.py) and [prop_id.py](../../environment/props/prop_id.py) |
| `the cut does not open the part to a disk`, hundreds of tunnels in the line `MID` | wider `CLOSE` (cells of the grid) for stones, straw and leaves; `BOTTOMLESS = ('Boulder',)` for a solid thing that came as a skin with nothing underneath |
| A flat piece that was pictured on a slope | its name in `TILT` lays it down |
| Straight lines like the rings of wood on a wide smooth surface | `soft.py NAME SUBSTANCE` takes the steps of the generator's grid out of the high |
| Twigs or pins that hang in the air | `loose.py NAME` names them, `--drop` takes them out |
| The form | clearer pictures, or the other sides, and `--again`; what is square, or round and regular, is built by script; else TRELLIS.2: `make_props.py NAME --again --trellis`, from the front picture only |
| Broken stone or bark came out soft | `--again --trellis` |

5. **Bake, paint, `Final/`:** as for every prop, [Props-Guide](../../../Docs/Props-Guide.md).

**Time.** From the picture to the low, a chest: generation 128 s, cleaning and filling 230 s, high in metres 196 s, low, UV and pictures 40 s: about 10 minutes, the first two steps on the card. From there on, a wheel at 2K:
bake 123 s, paint 68 s, files 25 s. Generation of six different objects: 70 to 194 s.

### Faults of TRELLIS.2 and what the scripts do about them

| Fault | Measured | Cure |
|---|---|---|
| The raw mesh is open and turned | a wheel: 802,360 open edges, 12.9 % of neighbouring faces turned, 20,152 loose bodies | remesh, `clean.py` |
| Many parts are hollow shells with leaks | walls of 2 to 3 mm; the low kept 298 tunnels, the paint took the inner walls for edges and came out in grit | what cannot see the open is filled, `shell.py`: 298 tunnels became 10 |
| Every piece comes out turned by some angle | six pieces, six angles (85 to 345 degrees) | the camera is searched all round; the front is a number in the table |
| A form can be wrong | an axle with an elbow behind the hub | none by script: look from four sides, generate again from a clearer picture |
| Stone cut off straight | the piece touched the border of its picture | the object stands whole in the picture, with ground round it |

## What each file does

| File | What it does | Python |
|---|---|---|
| `make_props.py` | the whole way from the picture to the low in one command | system |
| `local3d.py` | pictures to raw mesh (`--models trellis`: 16 to 45 million triangles; `direct`: about 9 million), ComfyUI without a window | `Tools/local3d/venv` |
| `clean.py` | raw mesh to one closed high of 2 million triangles; the walls nobody sees go | `Tools/local3d/venv` |
| `shell.py` | what is outside and what is inside: a hollow leg or axle becomes a full one | both |
| `prop_high.py` | size, foot, front, substances from the ID picture; the files the prop scripts start from | `Tools/mesh-venv` |
| `uv_halves.py` | a long part that leaves the sheet empty, or lies on itself, is made into halves | system |
| `soft.py`, `loose.py` | cures by hand, see the table above | system |
| `card_guard.py` | keeps the other programs alive, see below | |

## The other programs come first

An editor went down while a generation started beside Unreal; the memory Windows can promise was nearly spent. Therefore:

- An object starts only when the card has 14 GB and Windows 45 GB to give. Else it waits, half an hour at most.
- 5 GB of the card stay free. When less than 2.5 GB are left there, or 12 GB in Windows, the object is interrupted and made again at 1280, then at 1024.
- One generator at a time, below normal priority, in the queue of `Pipeline/render/gpu_turn.py` together with the renders of Blender. A second run
  waits by itself until the first has ended (`alone()` in `local3d.py`): two sessions may both call it. A raw high of more than 30 million triangles is thinned to the grid of the cleaning first.
- **To stop it, create the file `Tools/local3d/work/stop`.** Never kill it: after a forced end the graphics driver logged an error (event 153).
