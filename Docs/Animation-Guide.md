# How clips of a game creature are timed and spread

State: **measured** on some fifty thousand moving clips of a finished action game (the AAA reference of this repository); **not yet proved** on a set of clips made from it alone. Only summed-up numbers are
here, over many kinds of creature. No pose, key or curve of that game was taken, and none may be: clips are authored by us, on our own skeletons.

What every creature needs and how clips connect: [Production-Spec.md](Production-Spec.md), step 9. Mistakes already paid for: the cards `animation-*` in [Lessons](Lessons/README.md). This page says **how long, how far and in which order**.

## 1. Before a clip is written, and after

```
python Pipeline/rig/clip_bands.py --show attack --body quadruped --size large      the bands for the clip you are about to write
python Pipeline/rig/clip_bands.py FILE.glb --body quadruped                        your clips beside them; only what lies outside
```

- Three numbers are always the 10th, the 50th and the 90th percentile over kinds of creature: one that has a hundred clips counts as much as one that has two. The data is `Pipeline/rig/clip_bands.json`.
- **Outside is a question, not a fault.** Name the reason (a ceremonial walk, a heavy door-breaker) or change the clip. A real animal kept natural lies low in pelvis and shoulders on purpose; a monster does not.
- **Inside proves nothing about weight, contact or beauty.** That is judged in motion, in consecutive frames.
- Start from the middle number, then move away from it with intent. Two attacks of one creature should lie at two ends of the band, not both in the middle.

## 2. The six rules that the numbers show

1. **The blow has one length at every size; weight lies before and after it.** From dog to giant the fast part of an attack (faster than a quarter of its top speed) takes 0.27 to 0.30 s. The wind-up grows from 0.35 to 0.7 s, the recovery from 0.57 to 0.9 s. To make a creature heavier
   lengthen the wait and the way back, never slow the blow down.
2. **The top speed of the blow lies at 44 % of the clip** (32 to 58 %). In clips that carry a mark for the hit, the mark lies 0.05 s after the fastest moment of the hand, foot or jaw (median of 89 clips; two of
   three within 0.1 s): put the event of the damage one to two frames behind the top speed.
3. **The whole body goes into the blow, and the hips a touch earlier.** The hips turn fastest 0.03 to 0.05 s before the hand; chest, shoulder and elbow within a frame of it. A long wave from hip to hand, joint by joint, is not what these clips do: it
   reads as soft at this distance. The hips turn 47 degrees and travel 19 % of the body height forward, in an attack where the feet may stand.
4. **A reaction has no wind-up, and a wind-up has no stop.** Flinch, death and knockdown are fastest in their first two frames and spend the rest coming to rest; a flinch that swells is late. In an attack the body still turns at 44 % of its top
   speed just before the blow begins (29 to 59 %): the wind-up flows over into the blow, it does not freeze and then start.
5. **Most combat clips begin and end on the first frame of the idle,** to the degree, so that every attack, cast and knockdown can follow any other. Whole-body hits do the same. Death and spawn have a free end.
6. **Nothing is ever quite still, except the dead.** Attack: 7 % of the time at rest. Idle, walk, run: 0 %. Death: 38 % of the clip is the body lying there.

## 3. Times

Seconds; `at` is the share of the clip.

| Clip | Length | What happens in it |
|---|---|---|
| Attack | 1.0 / 1.5 / 2.5 | wind-up 0.15 / 0.50 / 1.01, blow 0.20 / 0.27 / 0.45, recovery 0.37 / 0.70 / 1.13, top speed at 0.32 / 0.44 / 0.57 |
| Cast | 1.0 / 2.2 / 4.3 | release at 0.21 / 0.46 / 0.72; the gathering has no usual length, the release 0.33 |
| Flinch, hit | 0.5, nearly always | fastest in the first frame, back at the end |
| Knockdown | 2.3 / 2.9 / 5.6 | hips on the ground after 0.38; the rest is lying and getting up |
| Death | 1.0 / 1.75 / 5.4 | hips under half their height after 0.33, body at rest after 1.2; hips end at 19 % of their height |
| Spawn | 1.0 / 2.2 / 5.8 | |
| Dodge | 0.7 / 1.4 / 3.7 | |
| Emote, idle break | 1.0 / 2.2 / 6.1 | |
| Idle | 1.3 / 3.3 / 9.1 | one breath in the shortest loop |

**By size** (height at rest; middle numbers):

| | under 1.2 m | man, to 2.4 m | large, to 4.5 m | giant |
|---|---|---|---|---|
| Attack: length | 1.2 | 1.5 | 1.7 | 1.9 |
| wind-up | 0.35 | 0.53 | 0.60 | 0.73 (12 kinds only) |
| blow | 0.30 | 0.27 | 0.27 | 0.30 |
| recovery | 0.57 | 0.70 | 0.77 | 0.88 |
| Cast: length | 1.9 | 2.2 | 2.7 | 3.4 |
| Knockdown: length | 2.5 | 2.8 | 3.8 | 5.0 |
| Death: length | 1.4 | 1.5 | 3.0 | 6.2 |
| Death: hips down after | 0.30 | 0.32 | 1.2 | few of them fall |
| Idle: chest moves, share of the height | 0.08 | 0.05 | 0.04 | 0.02 |

## 4. How far the joints turn

The largest turn of a joint away from its own middle pose in the clip, in degrees, any body.

| | Attack | Cast | Hit, whole body | Death | Knockdown | Idle | Walk | Run |
|---|---|---|---|---|---|---|---|---|
| Hips | 47 | 39 | 18 | 88 | 69 | 8 | 21 | 20 |
| Spine | 31 | 27 | 16 | 37 | 38 | 7 | 16 | 17 |
| Neck | 33 | 30 | 21 | 47 | 44 | 8 | 11 | 12 |
| Head | 47 | 42 | 31 | 57 | 60 | 13 | 13 | 14 |
| Shoulder | 81 | 70 | 36 | 96 | 90 | 15 | 30 | 35 |
| Elbow | 67 | 62 | 26 | 70 | 72 | 12 | 23 | 29 |
| Leg | 61 | 54 | 25 | 84 | 83 | 13 | 45 | 60 |
| Tail | 40 | 35 | 21 | 54 | 64 | 20 | 22 | 23 |
| Wing | 67 | 56 | 32 | 87 | 78 | 42 | 19 | 40 |

- **There are two kinds of hits, and they are not to be mixed.** The whole-body hit (the column above) takes the hips 5 % of the height back and 3 % down. The other is only a jolt that the game lays over whatever plays: head 21 degrees,
  neck 18, hips 3, shoulders 3, the rest nothing. In `clip_bands.py` it is `--clip NAME=hit_over`. Four of ten hit clips are of this kind.
- **The usual fault of a first own clip is hips that hardly turn.** Arms and legs move, the trunk is carried like a tray. Look at `turn_pelvis` first.
- Nine of ten joints of the body move in every clip of combat and gait; in an idle eight of ten.
- **How sharp a clip is:** its fastest moment against its mean speed. Run 1.3, walk 1.4, idle 1.6, attack 2.4, cast 2.6, death 3.5, knockdown 4.0. An attack under 1.9 is a swing without a blow.

## 5. Loops

- **Gait** (an earlier study of the same game, one-cycle clips only, checked against the speed that belongs to each clip):

| | Cycle s | Foot on the ground, share | Way of one cycle, in leg lengths |
|---|---|---|---|
| Biped, walk | 0.90 / 1.23 / 1.60 | 0.59 | 1.5 |
| Biped, run | 0.60 / 0.67 / 1.14 | 0.48 | 2.6 |
| Quadruped, walk | 0.56 / 1.00 / 1.97 | 0.59, four beats | 1.55 |
| Quadruped, run | 0.47 / 0.67 / 1.36 | 0.50, mostly a trot | 2.4 |
| Many legs, walk and run (few clips) | 0.77 and 0.57 | 0.56 and 0.46, groups in turn | 1.2 and 1.3 |

- Speed = way of one cycle / length of the cycle; it is declared beside the clip, and the foot on the ground moves back at exactly that speed.
- **Hips rise and fall twice a cycle, a tail swings once.** Height of that: walk 5 to 6 % of the body height, run 9 % (small creatures 14 %, large ones 5 %).
- **A tail is a wave that runs out:** each link about 20 degrees of the cycle behind the one before it, the tip swinging two to two and a half times as far as the root.
- A loop closes without a seam: the last frame is the first one.

## 6. What a set holds

367 creatures with at least six clips: 16 / 26 / 44 clips each. How many have the kind, and how many versions then:

| Idle | Flinch, hit | Death | Attack | Knockdown | Run | Spawn | Cast | Walk | Emote |
|---|---|---|---|---|---|---|---|---|---|
| 99 %, 1 | 97 %, 8 | 96 %, 4 | 93 %, 4 | 83 %, 2 | 80 %, 1 | 65 %, 2 | 55 %, 2 | 44 %, 1 | 17 %, 1 |

Flinches are many because each side has its own. This repository asks for more variety where the player looks long (step 9 of the spec) and for one death, well made.

## 7. The way to a new clip

1. **One sentence of intent:** who hits with what, from where to where, and what it costs the body.
2. **The times** from `--show` for body and size: four moments, begin of the blow, top speed, end of the blow, back in the idle.
3. **Four poses of our own** for these moments, from the anatomy of our creature, a photograph, a film we may use or our own acting. Never from another game's clip.
4. **Hips first:** their turn, their way, their drop. Then spine, head, limbs, tail and loose parts last.
5. **In between:** slow out of the idle, the wind-up slower towards its top but never still, the blow in 8 to 9 frames at 30 a second, a small overshoot, the way back.
6. **Measure:** `clip_bands.py`, `motion_continuity.py` (jerks, feet), the surfaces that can meet.
7. **Look** at speed and in consecutive frames, half a figure filling the picture, beside an accepted clip of ours.

## 8. What these numbers do not say

- **Camera:** that game is seen from far. For a camera behind the shoulder expect finer idles and longer recoveries; this is a reading, not measured.
- **Feet on the ground were measured badly in the new run** (0.35 for a run where the earlier, checked study has 0.48), so the gait numbers above are the earlier ones. The bands hold no value for it.
- **The order of the joints in a blow** is known to one frame (1/30 s), over all attacks together, not for each weapon.
- Hands, faces, cloth, hair and the way over the ground were not measured. Nor was what makes a clip beautiful.
- The kind of a clip was taken from its name; some are filed wrong, which is why percentiles over kinds of creature are used and not means.

## 9. How this page is proved, and grows

A blind test, no result yet. One clip of ours stands among three studio clips of the same kind, drawn by lot, as the same plain figure of eighteen joints, unmarked. A judge says which one is ours and which is the best.

- **Who makes the clip sees none of the others** and works with this page alone. What the maker had to know and did not find here is written down.
- **Passed** when ours is picked out no more often than by chance (one in four) and is not named the worst. A handful of answers is a hint, not a proof; the count is given with the verdict.
- **After each round** what ours lacked goes into this page as a number or a step, and the next round starts from it.
