# How clips of a game creature are timed and spread

State: **measured** on some fifty thousand moving clips of a finished action game (the AAA reference of this repository); **on the way to a proof:** the first clips
made from it alone were picked out by every judge, the second ones by seven votes of twelve (section 10); what they lacked is in section 5. Only summed-up numbers are here, over many kinds of creature. No pose, key or curve of that game was taken, and none may be: clips are authored by us, on our own skeletons.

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

The largest turn of a joint away from its own middle pose in the clip, in degrees, any body. Trunk and neck are the bend of the whole chain, so it does not matter whether a spine has two joints or five: share it out.

| | Attack | Cast | Hit, whole body | Death | Knockdown | Idle | Walk | Run |
|---|---|---|---|---|---|---|---|---|
| Hips | 47 | 39 | 18 | 88 | 69 | 8 | 21 | 20 |
| Trunk, chest against hips | 49 | 42 | 22 | 56 | 63 | 9 | 22 | 23 |
| Neck, head against chest | 55 | 53 | 34 | 70 | 73 | 13 | 15 | 18 |
| Head | 47 | 42 | 31 | 57 | 60 | 13 | 13 | 14 |
| Shoulder | 81 | 70 | 36 | 96 | 90 | 15 | 30 | 35 |
| Elbow | 67 | 62 | 26 | 70 | 72 | 12 | 23 | 29 |
| Leg | 61 | 54 | 25 | 84 | 83 | 13 | 45 | 60 |
| Tail | 40 | 35 | 21 | 54 | 64 | 20 | 22 | 23 |
| Wing | 67 | 56 | 32 | 87 | 78 | 42 | 19 | 40 |

- **There are two kinds of hits, and they are not to be mixed.** The whole-body hit (the column above) moves the hips by 5 % of the height along the way he looks and 3 % down. The other is only a jolt that the game lays over whatever plays: head 21 degrees,
  neck 18, hips 3, shoulders 3, the rest nothing. In `clip_bands.py` it is `--clip NAME=hit_over`. Four of ten hit clips are of this kind.
- **The usual fault of a first own clip is hips that hardly turn.** Arms and legs move, the trunk is carried like a tray. Look at `turn_pelvis` first, then at `hips_speed`: hips that turn far enough but slowly are the same fault.
- Nine of ten joints of the body move in every clip of combat and gait; in an idle eight of ten.
- **How sharp a clip is:** its fastest moment against its mean speed. Run 1.3, walk 1.4, idle 1.6, attack 2.4, cast 2.6, death 3.5, knockdown 4.0. An attack under 1.9 is a swing without a blow.

## 5. What gives a clip weight

Measured after the first blind test, on the things its judges missed. Lengths in heights of the body (a man: times 1.8 for metres), times in seconds, 10th / 50th / 90th percentile, any body.

**A blow by the hand**

| | | |
|---|---|---|
| Top speed of hips, chest, shoulder, elbow, hand | 1.3, 1.8, 2.4, 6.0, 9.2 a second | hips 0.63 / 1.3 / 4.5, hand 4.1 / 9.2 / 16.5 |
| When, against the hand | hips, chest and shoulder one frame before it, the elbow with it | hips -0.13 / -0.03 / 0.03 |
| Trunk, turned before the blow and through it | 37 degrees back, 54 degrees through | 9 / 37 / 66 and 18 / 54 / 92 |
| Hips sink in the blow, lowest after the hand's top speed | 0.07, 0.10 s later | 0.01 / 0.07 / 0.18 |
| Hand goes on after the blow | 0.19 | 0.07 / 0.19 / 0.36 |
| A foot steps, and is lifted | 0.24, 0.09 | 0.05 / 0.24 / 0.62 |

- **The hips are thrown into the blow, not carried through it.** They reach their top speed inside the blow. Hips that are fastest 0.2 s before the hand and at half this speed leave an arm that strikes alone.
- The two arms do not do the same: they lie 0.31 of the body height away from being mirrored.

**A hit, whole body:** hips 0.06 away from their place, farthest after 0.10 s; chest 0.10 after 0.10 s; head 0.20 after 0.13 s, one frame after the rest; the nearer hand 0.11 after 0.13 s. The feet stay (0.00).

- **The first frame is the largest.** In one frame the hips have two thirds of their way behind them and the head 0.41 (0.23 / 0.41 / 0.69; man-sized kinds). A hit that swells over two or three equal steps was the mark by which ours was found.
- **He bends over his hips, he is not pushed away.** Fifteen man-sized kinds, the hit that throws the body back: head 0.18 back, hips anywhere from 0.10 back to 0.10 forward, the middle at nothing. In the hit that folds him forward the head goes 0.11
  forward and the hips 0.02 back.
- **The side in the name of a clip can be the way the body goes, not where the blow comes from.** Look at which way the head goes before two clips are compared.

**A death that falls**

| | Middle | Band |
|---|---|---|
| Hips from nine tenths of their height to the ground | 0.23 s | 0.13 / 0.23 / 0.80 |
| Top speed of the hips downward; of the head | 3.1 and 5.5 a second | 1.5 / 3.1 / 6.9 and 3.0 / 5.5 / 11.2 |
| Hips spring up again after they land | 0.04 | 0.01 / 0.04 / 0.14 |
| Trunk bent when he lands, against the start | 44 degrees | 18 / 44 / 79 |
| Head reaches the ground after the hips | 0.27 s | 0.03 / 0.27 / 0.57 |
| Feet are thrown up by the landing, and are down again after | 0.19, 0.20 s | up to 0.38, 0.53 s |
| Hands are down after the landing | 0.25 s | 0 / 0.25 / 1.13 |
| The body still moves after the landing | 0.62 s | 0.35 / 0.62 / 1.70 |
| Nothing moves any more at the end of the clip | 0.27 s | 0.03 / 0.27 / 0.99 |

- **He is thrown down, he does not drop.** Three of four man-sized kinds fall faster than a thing that is let go: the top speed of the hips is 1.26 times that of free fall (0.72 / 1.26 / 1.79) and the way down takes 0.6 of its time. A fall that obeys gravity is right and still
  looks slow beside them. Two ways: hand the speed of the blow to the fall, or let the solver fall with one and a half times the gravity.
- **Between blow and fall there is no pause.** The speed that the hit gave to the chest is the speed the fall begins with. An arched pose held for a fifth of a second before he goes down says that two clips were joined.
- **He lands in pieces:** hips, then head and hands, then feet. A body whose parts all arrive in one frame is a plank, whatever a solver says about it.
- **He does not come to rest tidily.** One rebound, then still; one knee or elbow bent. Limbs that creep into straight lines for a third of a second read as laid down.
- **An arm in the air is not part of the trunk.** It stays behind the trunk, then drops faster and faster and slaps once.
- **The clip ends a quarter of a second after the last motion.** The engine holds the last frame; a second of a still body in the clip is waste.

**Told by the maker of the first clips, from mechanics** (not measured on that game):

- **Weight has its own clock.** Hips move only as fast as the feet push. A step of half a metre needs 0.4 to 0.6 s of falling into it. Test: weight plus acceleration points into the soles.
- **Every part has its own key times.** Key frames shared by the whole body give a puppet, however good the poses are.
- **Between wind-up and blow the parts disagree:** the hips already go forward while chest and arm still go back. That keeps the wind-up alive, not noise.
- **Balance and throw are two things.** The push under the soles is the test for a guard, a step and a recovery. In a throw the body leaves its feet and the front foot catches it: there the foot has to land as the hips are fastest.
- **Pace is a layer of its own.** Set the poses, then change the map of time; moving the keys to change the pace breaks the order of the parts.
- **An upright trunk over sinking hips reads as a chair.** In a fall the hips tip back and turn on the way down.
- **A solver with dead contacts gives a sack.** One push for the whole body at the landing, about a third of the speed of the fall, brings the rebound and throws the legs up.
- **The fist of a man reaches about 15 to 20 metres a second** in a heavy blow; the bands do not catch an impossible one.
- **The elbow leads, the forearm lags** and opens last; the free arm goes against the blow. After it the body sinks on for about 0.15 s, and the way back costs a step, not a slide.
- **Muscles do not switch off:** in a death they fade over 0.3 to 0.7 s, arms first, then legs, then neck.

**Small bones: hands, wrists, toes, eyes** (told by the maker of eight clips of a small clawed biped, written from this page alone and measured bone by bone; the owner has judged the first four, before these rules):

- **A pose that is held is not a stop.** With hips and head written well, fingers stood for 3.4 s of a 4 s idle and toes for all of it. Fingers, toes, wrist, eyes, ears and belly each need a curve of their own.
  Check: the longest stretch of every bone under 1.5 degrees a second. After the rules it was 0.03 to 0.6 s (a dead body aside), and 1.0 s for one finger that carries weight.
- **One curl for the hand moves the fingers as one.** Every finger gets its own delay, size and slow drift, and is dragged by the speed of the wrist: opened by a fast hand, closed when it stops.
  Check: likeness of the speeds of the fingers of a hand. It fell from .8 to .98 down to .2 to .75; a hand that swings at the side of a blow stayed at .9.
- **A hand on the ground is set by its claws, not by its wrist:** the wrist low and near enough that every claw reaches the ground with the elbow still bent. A stretched arm locks, and then neither elbow nor fingers can live.
- **Eyes are aimed at places in the room** and arrive before the head; between two places they jump and do not glide. In a hit they shut out the target for a moment, in a turn they are the last to leave it and the first back on it.
- **Toes answer weight:** they spread and grip as the hips come over the foot, and roll off one after the other.

**A body that is not a man's** (same clips):

- **Weigh it first.** A head of two fifths of the body is what a bite throws, what a hit leaves behind and what falls first. The hips throw it and stop; the head goes on by itself.
- **Write an arm knowing which frame it is in.** An aim in the frame of the chest is carried across by the turn of the trunk: a follow-through written as if the chest stood still ends behind the back.
- **The room of the hand comes before its way.** With a head as wide as the shoulders the arm goes round it by the outside, low; test arm against head, ear and pouch in every frame, and look for the frame where the solver moved it by more than 10 degrees.
- **A tail that strikes needs the back turned:** the hips turn about 110 degrees, wind-up the other way first, and every link goes through the blow a frame behind the one before it. The eyes stay on the target over the shoulder. The arm on the side of the blow is folded, or it reaches for the target and tells another story.
- **The fastest point is not always the weapon.** A long tail outruns the jaws in a bite, and the times of the blow are then read from the tail. Name the weapon, and still the other loose parts before the times are measured.

**A body on the ground** (same clips): contact holds both ways, nothing in the ground and nothing that should lie on it above it; a solver that only lifts leaves the hips in the air. The hands get places on the ground, each with its own time of landing and a rebound.
A wide soft part, an ear or a membrane, is laid flat on purpose: its chain of bones can be above the ground while its edge stands 15 cm in it. A strip of cloth between the legs is thrown ahead when the hips stop; left to hang it goes into the ground in a crouch, and between two knees it needs stiffness or its loop does not close.

## 6. Loops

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

## 7. What a set holds

367 creatures with at least six clips: 16 / 26 / 44 clips each. How many have the kind, and how many versions then:

| Idle | Flinch, hit | Death | Attack | Knockdown | Run | Spawn | Cast | Walk | Emote |
|---|---|---|---|---|---|---|---|---|---|
| 99 %, 1 | 97 %, 8 | 96 %, 4 | 93 %, 4 | 83 %, 2 | 80 %, 1 | 65 %, 2 | 55 %, 2 | 44 %, 1 | 17 %, 1 |

Flinches are many because each side has its own. This repository asks for more variety where the player looks long (step 9 of the spec) and for one death, well made.

## 8. The way to a new clip

1. **One sentence of intent:** who hits with what, from where to where, and what it costs the body.
2. **The times** from `--show` for body and size: four moments, begin of the blow, top speed, end of the blow, back in the idle.
3. **Four poses of our own** for these moments, from the anatomy of our creature, a photograph, a film we may use or our own acting. Never from another game's clip.
4. **Hips first:** their turn, their way, their drop and their speed (section 5). Then spine, head, limbs, tail and loose parts last, each with times of its own. Fingers, toes and eyes are a step of the work and not a finish (section 5, "Small bones").
5. **In between:** slow out of the idle, the wind-up slower towards its top but never still, the blow in 8 to 9 frames at 30 a second, a small overshoot, the way back.
6. **Measure:** `clip_bands.py`, `motion_continuity.py` (jerks, feet), the surfaces that can meet.
7. **Look** at speed and in consecutive frames, half a figure filling the picture, beside an accepted clip of ours.

## 9. What these numbers do not say

- **Camera:** that game is seen from far. For a camera behind the shoulder expect finer idles and longer recoveries; this is a reading, not measured.
- **Feet on the ground were measured badly in the new run** (0.35 for a run where the earlier, checked study has 0.48), so the gait numbers above are the earlier ones. The bands hold no value for it.
- **The order of the joints in a blow** is known to one frame (1/30 s), over all attacks together, not for each weapon.
- **Movement after a landing** is counted down to 5 % of the fastest moment. A body that creeps along at that edge jumps from one side of the band to the other: look at it.
- Fingers, faces, cloth, hair and the way over the ground were not measured in that game; what section 5 says of the small bones comes from one creature of ours. Nor was what makes a clip beautiful.
- The kind of a clip was taken from its name; some are filed wrong, which is why percentiles over kinds of creature are used and not means.

## 10. How this page is proved, and grows

A blind test. One clip of ours stands among three studio clips of the same kind, drawn by lot, as the same plain figure of eighteen joints, unmarked. A judge says which one is ours and which is the best.

- **Who makes the clip sees none of the others** and works with this page alone. What the maker had to know and did not find here is written down.
- **Passed** when ours is picked out no more often than by chance (one in four) and is not named the worst. A handful of answers is a hint, not a proof; the count is given with the verdict.
- **After each round** what ours lacked goes into this page as a number or a step, and the next round starts from it.
- **Look for what gives ours away besides its quality:** the same limb lengths in every row, a way over the ground where the others stay on the spot, a longer clip, a name in the history of the repository. A judge who finds such a mark has judged nothing.

| Round | Clips | Found | Place of ours among four |
|---|---|---|---|
| 1 | blow from above, hit from the front, death on the back; three judges, from stills and numbers | 9 of 9: **not passed** | blow 2, 4, 3; hit 4, 3, 3; death 3, 4, 4 |

| 2 | the same three, made anew from section 5; nine judges with one row each, new studio clips for every judge | 6 of 9: blow 2 of 3, hit 1 of 3, death 3 of 3 | blow 2, 1, 3; hit 1, 3, 1; death 4, 3, 4 |
| 2, in motion | the same, all on one mannequin of ours; the owner of the project | 1 of 3: the blow; "nearly at the level" | |

**Not passed yet, and near:** by chance it would be three of twelve. In three votes ours was called the best of four. The death is what still gives it away, and always by the same thing: a fall at the pace of nature.

- **A whole set on a creature, from this page alone (eight clips of a small winged biped), is not deliverable yet.** Verdict of the owner of the project: some came out good, some with many errors, the death worst. Take a death from a reference in motion or from a simulation, not from the page, and look at it in motion before the rest of its set.
- **Judge on a finished figure, in motion.** On eighteen sticks the owner could not judge at all; on a mannequin with a mesh he could at once. Lay every clip on the same mannequin by the same way, and leave out clips that do not sit well on it: a dead man who
  floats a hand above the ground makes the other side look worse than it is.
- **One judge, one row, one lot.** The guard from which every clip of ours starts names it as soon as somebody sees two rows.

Round 1 had some of those marks, so its count is too hard on ours; its criticism held when it was measured: slow hips in the blow, a slow fall, a dead landing, a second of stillness at the end. Two things the judges asked for were not borne out: in a hit
the hips are not driven far back and the feet do not step. And the row of the hit was unfair: ours went back, the studio clips beside it folded forward.
