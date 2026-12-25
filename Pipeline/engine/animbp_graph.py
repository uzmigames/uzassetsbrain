"""The text of a creature's Animation Blueprint: its state machine, AnimGraph and event graph in the DSL of Unreal 5.9's
AnimBlueprintToolset, from the clips that exist. Pure Python, so what the graph says is tested without the editor
(tests/test_animbp_graph.py); ue_animbp.py writes it into the asset.

The passages between clips:
  - No two clips are ever mixed by weight. Where a clip ends on the exact frame another begins with (joins of the
    manifest) the machine cuts there, on its last frame: the movement simply goes on. Everywhere else the transition is of
    the kind Inertialization and the Dead Blending node after the slot carries the old movement on with the speed it had
    while the new one takes over (measured against Inertialization: smaller jumps, paws carried a third as far).
  - Standing, walking and running are states of their own, joined by the start, stop and gait-change clips of
    Pipeline/rig/chain_quadruped_passages.py. A loop is left through the variant made for the quarter of the stride it is in.
  - Gait is what the creature is asked to do (-1 back, 0 stand, 1 walk, 2 run), read from the input and the speed limit of
    its movement, with a margin between going up and coming down, so it does not hesitate between two gaits.
  - The passages are made for a constant acceleration. The Blueprint gives the movement component those numbers in every
    update (MaxAcceleration, BrakingDecelerationWalking, BrakingFrictionFactor 0) unless bOwnMovement is set.
A creature without the passages keeps one blend space from idle to run (state Locomotion).

A creature that has the clips hover and fly also flies. Its movement component is in
the mode Flying (bIsFlying). Air is what it does up there, a place in AIR, read from its speed: hovering, beating its wings
forward or faster, gliding (bGlide asks for it; a shallow descent does it by itself), climbing or diving; a new one has to be
wanted for AIR_HOLD seconds, so it does not flutter between two. Gameplay sets bLanding while it brings the creature down (the
clip's rise_cm in the manifest is the height of every frame) and the whole landing plays; a contact nobody announced plays it
from its touch_ground marker. Killed in the air it plays death_air_start, falls in death_air_loop (gameplay changes the
movement to Falling) and death_air_land when it is down. With the clips fly_start, fly_stop, glide_start and glide_stop
(Pipeline/rig/winged_biped_passages.py) the hover, the flight and the glide are left through them, on the frames of
the wing beat they were made for."""
import json
from pathlib import Path

DEFAULTS = {
    'idle': (0.0, 0.0), 'walk': (130.0, 0.0), 'run': (400.0, 0.0), 'walk_backward': (-70.0, 0.0),
    'walk_turn_left': (130.0, 60.0), 'walk_turn_right': (130.0, -60.0),
    'run_turn_left': (400.0, 90.0), 'run_turn_right': (400.0, -90.0), 'turn_left': (0.0, 60.0), 'turn_right': (0.0, -60.0),
    'swim_idle': (0.0, 0.0), 'swim_forward': (150.0, 0.0),
    'swim_turn_left': (150.0, 60.0), 'swim_turn_right': (150.0, -60.0),
    'hover': (0.0, 0.0), 'fly': (900.0, 0.0), 'fly_fast': (1500.0, 0.0), 'fly_up': (500.0, 0.0), 'glide': (1000.0, 0.0), 'dive': (2000.0, 0.0),
    'fly_turn_left': (900.0, 45.0), 'fly_turn_right': (900.0, -45.0), 'glide_turn_left': (1000.0, 35.0), 'glide_turn_right': (1000.0, -35.0),
}                                                                  # speed cm/s, turn deg/s positive to the creature's LEFT
DEATHS = ['', '_right', '_forward', '_back', '_collapse']          # DeathVariant 1 to 5, after death and after death_start
CHANGES = ('walk_stop', 'run_stop', 'walk_to_run', 'run_to_walk')  # one clip for each place of the loop they leave

IDLE_SPEED = 10.0        # cm/s under which the creature counts as standing
TURN_IN_PLACE = 30.0     # deg/s of standing turn that enters TurnLeft/TurnRight (leaves under half of it)
IDLE_BREAK_S = (8.0, 14.0)   # seconds of standing still before an idle break plays, drawn anew every time
TURN_SMOOTH = 10.0       # FInterpTo speed of the measured turn rate
END_BLEND = 0.2          # seconds before a one-shot phase ends that the next phase starts, where the two do not join
CUT = 0.008              # seconds before its end at which a clip that joins the next one hands over: half a frame at 60 a second (at 0.02 a whole one was skipped)
SLOWING = 60.0           # cm/s2 of lost speed that means stopping when nobody says so (a pawn moved without input)
AIR = ('hover', 'fly', 'fly_fast', 'glide', 'fly_up', 'dive')      # the values of Air, in this order
AIR_CHANGES = (('fly_start', 'hover', 'fly'), ('fly_stop', 'fly', 'hover'), ('glide_start', 'fly', 'glide'), ('glide_stop', 'glide', 'fly'))
LEAVING = 2.0            # frames after its place in the loop within which a passage in the air may still take over
AIR_HOLD = 0.25          # seconds something else has to be wanted before a flyer changes what it does
GOING = 0.6              # share of a gait's speed from which it is left by its stop clip, and not straight to standing

VARIABLES = [('Speed', 'real'), ('ForwardSpeed', 'real'), ('Direction', 'real'), ('TurnRate', 'real'),
             ('IdleTime', 'real'), ('LastYaw', 'real'), ('bIsFalling', 'bool'), ('bIsSwimming', 'bool'),
             ('bIsSleeping', 'bool'), ('bIsDead', 'bool'), ('bFullDeath', 'bool'), ('NextBreak', 'real'),
             ('IdleBreak', 'int'), ('LastBreak', 'int'), ('DeathVariant', 'int'), ('DeathPick', 'int')]
GAIT_VARIABLES = [('Gait', 'int'), ('Stride', 'int'), ('StrideRate', 'real'), ('TurnScale', 'real'), ('LastSpeed', 'real'),
                  ('HeldTime', 'real'), ('bOwnMovement', 'bool')]
FLIGHT_VARIABLES = [('bIsFlying', 'bool'), ('bLanding', 'bool'), ('bGlide', 'bool'), ('VerticalSpeed', 'real'), ('Air', 'int'),
                    ('AirTime', 'real'), ('FlapRate', 'real')]


class Clips:
    """What is known of the clips. paths: clip -> asset path; seconds: clip -> length; manifest: a creature-clips-v1 file,
    its dict, or None (then DEFAULTS and no joins)."""

    def __init__(self, paths, seconds, manifest=None):
        if manifest and not isinstance(manifest, dict):
            manifest = json.loads(Path(manifest).read_text(encoding='utf-8'))
        self.paths, self.seconds = dict(paths), dict(seconds)
        self.records = {c['name']: c for c in (manifest or {'clips': []})['clips']}

    def __contains__(self, clip):
        return clip in self.paths

    def __iter__(self):
        return iter(self.paths)

    def place(self, clip):
        """(turn to the right deg/s, speed cm/s)"""
        r = self.records.get(clip)
        speed, left = (r.get('speed_cm_s') or 0.0, r.get('turn_rate_deg_s') or 0.0) if r else DEFAULTS[clip]
        return -float(left), float(speed)

    def leads_to(self, clip, other):
        """The clip ends on the first frame of the other one."""
        return ((self.records.get(clip) or {}).get('joins') or {}).get('end') == [other, 0]

    def blend_s(self, clip, usual):
        """Seconds of the Dead Blending into and out of the clip: what its record asks for (blend_s), or the usual ones."""
        return float((self.records.get(clip) or {}).get('blend_s') or usual)

    def passage(self, clip):
        return (self.records.get(clip) or {}).get('passage') or {}

    def variants(self, base):
        """[(clip, the place of the loop it takes over from, 0..1)] in the order of the loop."""
        out = []
        for clip in self.paths:
            if clip == base or clip.startswith(base + '_') and clip[len(base) + 1:].isdigit():
                loop, frame = self.records[clip]['joins']['start']
                out.append((clip, frame / self.records[loop]['frames']))
        return sorted(out, key=lambda v: v[1])

    def gaited(self):
        """Every passage is there and says what it joins."""
        need = ('idle', 'walk', 'run', 'walk_start', 'run_start', *CHANGES)
        return all(c in self for c in need) and all(self.passage(c) for c in need[3:])

    def flies(self):
        return 'hover' in self and 'fly' in self

    def sweeps(self):
        """The ways between hovering, flying and gliding are there and say what they join."""
        return self.flies() and 'glide' in self and all(base in self and self.passage(base) for base, _, _ in AIR_CHANGES)

    def marker(self, clip, name):
        """Seconds at which the clip has the marker, or None."""
        r = self.records.get(clip) or {}
        return next((m['frame'] / r.get('fps', 30) for m in r.get('markers') or [] if m['name'] == name), None)


V = lambda n: f'(`self.{n}`)'
NOT = lambda e: f'(not {e})'
AND = lambda *e: f'(and {" ".join(e)})' if len(e) > 1 else e[0]
LEFT = lambda seconds: f'(< (`TransitionGetter|TimeRemaining@Clip`) {seconds})'
GAIT = lambda n: f'(== {V("Gait")} {n})'
FASTER = lambda v: f'(> {V("Speed")} {v:.1f})'


def seq_state(state, path, loop, rate=None, start=None):
    rate = f' :`PlayRate` (`PropertyAccess|{rate}`)' if rate else ''
    if start:
        rate += f' :`StartPosition` {start:.3f}'
    return (f'(state `{state}`\n'
            f'  (bind Clip (`SequencePlayer` :`Sequence` "{path}" :`bLoopAnimation` {"true" if loop else "false"}{rate}))\n'
            f'  (bind Out (`StateResult` :`Result` Clip)))')


def bs_state(state, bs_path, y_var=None, rate=None):
    y = f' :`Y` (`PropertyAccess|{y_var}`)' if y_var else ''
    rate = f' :`PlayRate` (`PropertyAccess|{rate}`)' if rate else ''
    return (f'(state `{state}`\n'
            f'  (bind Blend (`BlendSpacePlayer` :`BlendSpace` "{bs_path}" :`X` (`PropertyAccess|TurnRate`){y}{rate}))\n'
            f'  (bind Out (`StateResult` :`Result` Blend)))')


def tr(src, dst, rule, prio=1, fade=0.2):
    """fade: seconds in which the Dead Blending node takes the old movement out; 0 is the cut between clips that join. The DSL
    has no word for the kind of a transition: ue_animbp.py sets Inertialization on every node that has a fade."""
    return f'(transition `{src}` `{dst}` :`CrossfadeDuration` {fade} :`PriorityOrder` {prio} (rule {rule}))'


def title(clip):
    return ''.join(w.capitalize() for w in clip.split('_'))


def breaks(clips):
    return sorted(c for c in clips if c == 'stretch' or c.startswith('idle_'))


def deaths(clips, base):
    """[(DeathVariant number, clip)] of the deaths that exist, the first one first."""
    return [(k, base + v) for k, v in enumerate(DEATHS, 1) if base + v in clips]


def ending(clips, src, dst, prio=1, *also, clip=None, joins=None, fade=END_BLEND):
    """The transition at the end of a one-shot: the cut on its last frame where the two clips join, a blend otherwise."""
    if clips.leads_to(clip, joins):
        return tr(src, dst, AND(LEFT(CUT), *also), prio, 0)
    return tr(src, dst, AND(LEFT(END_BLEND), *also), prio, fade)


class Machine:
    def __init__(self, clips, spaces):
        """spaces: {'locomotion': path} or {'walk': path, 'run': path}, and 'swim' when there is one."""
        self.clips, self.spaces, self.gaited = clips, spaces, clips.gaited()
        self.states, self.transitions, self.from_groups, self.aliases = [], [], [], []
        self.home = 'Idle' if self.gaited else 'Locomotion'

    def back(self, src, rule, prio=1, fade=0.3):
        """The transitions of a state that returns to the ground: to standing, or straight into the gait it is asked for."""
        if not self.gaited:
            return [tr(src, self.home, rule, prio, fade)]
        there = [('Idle', '(< {} 1)'.format(V('Gait'))), ('Walk', GAIT(1)), ('Run', GAIT(2))]
        return [tr(src, dst, AND(rule, gait), prio, fade) for dst, gait in there]

    def alias(self, name, states):
        self.aliases.append(f'(alias `{name}` :`bGlobalAlias` false (of {" ".join(f"`{s}`" for s in states)}))')

    def gaits(self):
        """Standing, the loops, and the passages between them. Returns their states."""
        c, add, go = self.clips, self.states.append, self.transitions.append
        speed = {g: c.place(g)[1] for g in ('walk', 'run')}
        fast = {g: FASTER(GOING * v) for g, v in speed.items()}
        add(seq_state('Idle', c.paths['idle'], True))
        for g in ('walk', 'run'):
            add(bs_state(title(g), self.spaces[g], rate='StrideRate'))
            add(seq_state(title(g) + 'Start', c.paths[g + '_start'], False))
            go(ending(c, title(g) + 'Start', title(g), 3, clip=g + '_start', joins=g))
            go(tr('Idle', title(g) + 'Start', GAIT(1 if g == 'walk' else 2), 1, 0.25))
        # a start that is called off: enough speed for the stop clip, or straight back to standing
        go(tr('WalkStart', 'WalkStop', AND(GAIT(0), fast['walk']), 1))
        go(tr('WalkStart', 'Idle', AND(GAIT(0), NOT(fast['walk'])), 2, 0.3))
        early = '(< (`TransitionGetter|CurrentTimeRatio@Clip`) 0.35)'
        go(tr('WalkStart', 'RunStart', AND(GAIT(2), early), 1))
        go(tr('WalkStart', 'WalkToRun', AND(GAIT(2), NOT(early)), 2))
        go(tr('RunStart', 'RunStop', AND(GAIT(0), fast['run']), 1))
        go(tr('RunStart', 'WalkStop', AND(GAIT(0), NOT(fast['run']), fast['walk']), 2))
        go(tr('RunStart', 'Idle', AND(GAIT(0), NOT(fast['walk'])), 3, 0.3))
        go(tr('RunStart', 'Walk', GAIT(1), 4, 0.25))
        groups = {}
        for base, src, dst, joined, rule, fade in (
                ('walk_stop', 'Walk', 'Idle', 'idle', GAIT(0), 0.2), ('run_stop', 'Run', 'Idle', 'idle', '(< {} 1)'.format(V('Gait')), 0.15),
                ('walk_to_run', 'Walk', 'Run', 'run', GAIT(2), 0.15), ('run_to_walk', 'Run', 'Walk', 'walk', GAIT(1), 0.15)):
            made = c.variants(base)
            groups[base] = [title(clip) for clip, _ in made]
            for k, (clip, at) in enumerate(made):
                add(seq_state(title(clip), c.paths[clip], False))
                go(ending(c, title(clip), dst, 5, clip=clip, joins=joined))
                go(tr(src, title(clip), AND(rule, *self.window([p for _, p in made], k)), 1, fade))
        self.alias('WalkStopping', groups['walk_stop'])
        self.alias('RunStopping', groups['run_stop'])
        self.alias('SpeedingUp', groups['walk_to_run'])
        self.alias('SlowingDown', groups['run_to_walk'])
        for src in ('WalkStopping', 'RunStopping'):               # asked to go again before it stands
            if src == 'RunStopping':
                go(tr(src, 'Run', AND(GAIT(2), fast['run']), 1))
            go(tr(src, 'RunStart', AND(GAIT(2), *([NOT(fast['run'])] if src == 'RunStopping' else [])), 2))
            go(tr(src, 'Walk', AND(GAIT(1), fast['walk']), 3))
            go(tr(src, 'WalkStart', AND(GAIT(1), NOT(fast['walk'])), 4, 0.25))
        for src, other, g in (('SpeedingUp', 'Walk', 1), ('SlowingDown', 'Run', 2)):
            go(tr(src, 'RunStop', AND('(< {} 1)'.format(V('Gait')), fast['run']), 1))
            go(tr(src, 'WalkStop', AND('(< {} 1)'.format(V('Gait')), NOT(fast['run'])), 2))
            go(tr(src, other, GAIT(g), 3, 0.25))
        states = ['Idle', 'Walk', 'WalkStart', 'Run', 'RunStart', *sum(groups.values(), [])]
        if 'walk_backward' in c:
            add(seq_state('WalkBackward', c.paths['walk_backward'], True, 'StrideRate'))
            for src in ('Idle', 'Walk', 'WalkStart', 'WalkStopping', 'RunStopping'):
                go(tr(src, 'WalkBackward', GAIT(-1), 5, 0.3))
            go(tr('WalkBackward', 'Idle', GAIT(0), 1, 0.3))
            go(tr('WalkBackward', 'WalkStart', GAIT(1), 2, 0.3))
            go(tr('WalkBackward', 'RunStart', GAIT(2), 3, 0.3))
            states.append('WalkBackward')
        return states

    @staticmethod
    def window(places, k):
        """The part of the loop that is nearest to places[k] (0..1, in order, the loop goes round), as terms of a rule."""
        n, now = len(places), '(`TransitionGetter|CurrentTimeRatio@Blend`)'
        if n == 1:
            return []
        middle = lambda a, b: ((a + b + (1 if b < a else 0)) / 2) % 1.0
        lo, hi = middle(places[k - 1], places[k]), middle(places[k], places[(k + 1) % n])
        since, until = f'(>= {now} {lo:.4f})', f'(< {now} {hi:.4f})'
        return [since, until] if lo < hi else [f'(or {since} {until})']

    def phases(self, group, cond):
        """A start -> hold -> end group (jump, sleep). cond: the expression that holds the group. Returns the first state's
        name, or None when the group has no holding clip."""
        clips = self.clips
        start, loop, end = (f'{group}_{p}' for p in (('start', 'loop', 'land') if group == 'jump' else ('enter', 'loop', 'exit')))
        hold = loop if loop in clips else (start if start in clips else None)
        if hold is None:
            return None
        seq = [c for c in (start, loop, end) if c in clips]
        self.states += [seq_state(title(c), clips.paths[c], c == loop) for c in seq]
        after_hold = [tr(title(hold), title(end), NOT(cond))] if end in clips else self.back(title(hold), NOT(cond), fade=0.25)
        self.transitions += after_hold
        if hold == loop and start in clips:                    # the start runs into the hold, or skips it when it is called off
            self.transitions.append(ending(clips, title(start), title(loop), 2, clip=start, joins=loop))
            self.transitions += [tr(title(start), title(end), NOT(cond))] if end in clips else self.back(title(start), NOT(cond), fade=0.25)
        if end in clips:
            self.transitions.append(ending(clips, title(end), self.home, 1, clip=end, joins='idle', fade=0.25))
            if self.gaited and group == 'jump':                    # it lands running: a landing on the spot would slide
                for dst, g in (('Walk', 1), ('Run', 2)):
                    self.transitions.append(tr(title(end), dst, AND(GAIT(g), '(> (`TransitionGetter|ElapsedStateTime`) 0.1)'), 2, 0.25))
        return title(seq[0])

    def leaving(self, base, loop):
        """[(clip, terms of its rule)] of the passages out of a flying loop. A wing goes a metre in three frames, so it leaves
        only on the frames a passage was made for (LEAVING), a sixth of a second later at the most."""
        made, beats = self.clips.variants(base), self.clips.passage(base).get('repeats', 1)
        now = '(`TransitionGetter|CurrentTimeRatio@{}`)'.format('Blend' if loop in self.spaces else 'Clip')
        out = []
        for clip, at in made:
            moments = []
            for b in range(beats):
                lo = at + b / beats
                hi = lo + LEAVING / self.clips.records[loop]['frames']
                moments.append(AND(f'(>= {now} {lo:.4f})', f'(< {now} {hi:.4f})') if hi < 1 else f'(or (>= {now} {lo:.4f}) (< {now} {hi - 1:.4f}))')
            out.append((clip, [] if len(made) == 1 else moments if beats == 1 else [f'(or {" ".join(moments)})']))
        return out

    def flight(self):
        """Taking off, what it does in the air, landing, and dying up there. Returns (its states of the living, which of the
        living die in the air, states of that death)."""
        c, add, go, home = self.clips, self.states.append, self.transitions.append, self.home
        falling, air = V('bIsFalling'), [a for a in AIR if a in c]
        up, down = AND(V('bIsFlying'), NOT(V('bLanding'))), AND(NOT(V('bIsFlying')), NOT(falling))
        doing = lambda a: f'(== {V("Air")} {AIR.index(a)})'
        for a in air:
            rate = 'FlapRate' if a in ('fly', 'fly_fast') else None
            add(bs_state(title(a), self.spaces[a], rate=rate) if a in self.spaces else seq_state(title(a), c.paths[a], True, rate))
        ways = [(title(clip), base, src, dst, terms, clip) for base, src, dst in (AIR_CHANGES if c.sweeps() else ()) for clip, terms in self.leaving(base, src)]
        swept = {(src, dst) for _, _, src, dst, _, _ in ways}
        for a in air:                                              # out of a passage too, when something else is wanted meanwhile
            others = [title(b) for b in air if b != a and (b, a) not in swept] + [state for state, _, _, dst, _, _ in ways if dst != a]
            self.alias('Not' + title(a), others)
            go(tr('Not' + title(a), title(a), AND(up, doing(a)), 4, c.blend_s(a, 0.35)))
        for state, base, src, dst, terms, clip in ways:
            add(seq_state(state, c.paths[clip], False))
            go(tr(title(src), state, AND(up, doing(dst), *terms), 4, 0.15))
            go(ending(c, state, title(dst), 5, clip=clip, joins=dst))
        aloft, first, landing = [title(a) for a in air] + [w[0] for w in ways], 'Hover', []
        if 'takeoff' in c:
            add(seq_state('Takeoff', c.paths['takeoff'], False))
            aloft.append('Takeoff')
            first = 'Takeoff'
            if ways:                                               # it ends as the hover begins, where the first way out of it starts
                go(tr('Takeoff', ways[0][0], AND(LEFT(CUT), NOT(doing('hover'))), 3, 0.1))
            else:
                go(tr('Takeoff', 'Fly', AND(LEFT(END_BLEND), NOT(doing('hover'))), 3, 0.3))
            go(ending(c, 'Takeoff', 'Hover', 4, clip='takeoff', joins='hover'))
        self.from_groups.append(tr('Grounded', first, up, 1, 0.2))
        if 'swim' in self.spaces:
            go(tr('Swim', first, AND(up, NOT(V('bIsDead'))), 0, 0.3))
        jumps = [title(j) for j in ('jump_start', 'jump_loop') if j in c]
        for j in jumps:                                            # the wings catch it
            go(tr(j, 'Hover', AND(up, NOT(V('bIsDead'))), 0, c.blend_s('hover', 0.3)))
        self.alias('Aloft', aloft)
        if 'land' in c:
            add(seq_state('Land', c.paths['land'], False))
            landing.append('Land')
            go(tr('Aloft', 'Land', V('bLanding'), 1, c.blend_s('land', 0.3)))
            go(tr('Land', 'Hover', up, 1, c.blend_s('hover', 0.35)))                   # called off
            go(ending(c, 'Land', home, 2, clip='land', joins='idle', fade=0.25))
        touch = c.marker('land', 'touch_ground')
        if touch is not None:
            add(seq_state('TouchDown', c.paths['land'], False, start=touch))
            landing.append('TouchDown')
            go(tr('Aloft', 'TouchDown', down, 2, 0.15))
            go(ending(c, 'TouchDown', home, 2, clip='land', joins='idle', fade=0.25))
        else:
            self.transitions += self.back('Aloft', down, 2)
        if jumps:                                                  # it stops flying high up
            go(tr('Aloft', jumps[-1], falling, 2, 0.35))
        fall = [f'death_air_{p}' for p in ('start', 'loop', 'land')]
        if not all(f in c for f in fall):
            return aloft + landing, [], []
        dying = [title(f) for f in fall]
        for f in fall:
            add(seq_state(title(f), c.paths[f], f.endswith('loop')))
        self.alias('KilledInTheAir', aloft + jumps)
        self.from_groups.append(tr('KilledInTheAir', dying[0], V('bIsDead'), 0, c.blend_s(fall[0], 0.15)))
        go(ending(c, dying[0], dying[1], 3, clip=fall[0], joins=fall[1]))
        for d in dying[:2]:
            go(tr(d, dying[2], down, 2, 0.1))
        return aloft + landing, aloft + jumps, dying

    def text(self):
        clips, turn = self.clips, V('TurnRate')
        if self.gaited:
            grounded, standing = self.gaits(), GAIT(0)
        else:
            self.states.append(bs_state('Locomotion', self.spaces['locomotion'], 'ForwardSpeed'))
            grounded, standing = ['Locomotion'], f'(< {V("Speed")} {IDLE_SPEED})'
        home, resting = self.home, []
        for side, clip, sign in (('TurnLeft', 'turn_left', '<'), ('TurnRight', 'turn_right', '>')):
            if clip not in clips:
                continue
            thr = -TURN_IN_PLACE if sign == '<' else TURN_IN_PLACE
            self.states.append(seq_state(side, clips.paths[clip], True, 'TurnScale' if self.gaited else None))
            resting.append(side)
            fade = clips.blend_s(clip, 0.2)
            self.transitions.append(tr(home, side, f'(and {standing} ({sign} {turn} {thr}))', 2, fade))
            done = f'({">" if sign == "<" else "<"} {turn} {thr * 0.5})'
            self.transitions.append(tr(side, home, done if self.gaited else f'(or (not {standing}) {done})', 4, fade))
        for k, clip in enumerate(breaks(clips), 1):
            state = title(clip)
            self.states.append(seq_state(state, clips.paths[clip], False))
            resting.append(state)
            self.transitions.append(tr(home, state, f'(== {V("IdleBreak")} {k})', 5, 0.4))
            self.transitions.append(ending(clips, state, home, 5, clip=clip, joins='idle', fade=0.3))
            turning = f'(> (`KismetMathLibrary.Abs` {turn}) {TURN_IN_PLACE})'
            self.transitions.append(tr(state, home, turning if self.gaited else f'(or (not {standing}) {turning})', 6, 0.3))
        if self.gaited and resting:                                # called away from a turn or an idle break
            self.alias('Resting', resting)
            for g, dst in ((1, 'WalkStart'), (2, 'RunStart'), (-1, 'WalkBackward')):
                if g > 0 or 'walk_backward' in clips:
                    self.transitions.append(tr('Resting', dst, GAIT(g), 1, 0.25))
        grounded += resting
        alive = list(grounded)
        if 'swim' in self.spaces:
            self.states.append(bs_state('Swim', self.spaces['swim'], 'Speed'))
            alive.append('Swim')
            self.from_groups.append(tr('Grounded', 'Swim', V('bIsSwimming'), 1, clips.blend_s('swim_idle', 0.3)))
            self.transitions += self.back('Swim', NOT(V('bIsSwimming')), fade=clips.blend_s('swim_idle', 0.3))
        airborne = AND(V('bIsFalling'), NOT(V('bIsSwimming')))
        for group, cond, prio, fade in (('jump', airborne, 2, 0.15), ('sleep', V('bIsSleeping'), 3, 0.4)):
            before = len(self.states)
            first = self.phases(group, cond)
            if not first:
                continue
            alive += [s.split('`')[1] for s in self.states[before:]]
            self.from_groups.append(tr('Grounded', first, cond, prio, fade))
            if group == 'jump' and 'swim' in self.spaces:          # falling into water
                self.transitions.append(tr('JumpLoop' if 'jump_loop' in clips else 'JumpStart', 'Swim', V('bIsSwimming'), 0, 0.3))
        dead = []
        if clips.flies():
            living, up_there, dead = self.flight()
            alive = [s for s in alive + living if s not in up_there]
        starts, falls = deaths(clips, 'death_start'), deaths(clips, 'death')
        for group, other, full in ((starts, falls, NOT(V('bFullDeath'))), (falls, starts, V('bFullDeath'))):
            for n, (k, clip) in enumerate(group):
                picked = [f'(== {V("DeathPick")} {k})'] if n else [f'(!= {V("DeathPick")} {o})' for o, _ in group[1:]]
                self.states.append(seq_state(title(clip), clips.paths[clip], False))
                self.from_groups.append(tr('Alive', title(clip), AND(V('bIsDead'), *([full] if other else []), *picked), 0, 0.15))
                dead.append(title(clip))
        self.transitions += [tr(d, home, NOT(V('bIsDead')), 1, 0.3) for d in dead]
        if self.from_groups:
            self.alias('Grounded', grounded)
        if dead:
            self.alias('Alive', alive)
        body = '\n'.join([f'(entry `{home}`)'] + self.states + self.aliases + self.from_groups + self.transitions)
        names = [s.split('`')[1] for s in self.states]
        return f'(statemachine `Main`\n{body})', names, [t.split(' :`')[0][len('(transition '):] for t in self.from_groups + self.transitions]


ANIMGRAPH = """(animgraph `AnimGraph`
  (bind Machine (`StateMachine` :`Machine` `Main`))
  (bind Actions (`Slot` :`Source` Machine :`SlotName` "DefaultSlot"))
  (bind Smooth (`DeadBlending` :`Source` Actions))
  (bind Output (`Root` :`Result` Smooth)))"""


def variables(clips):
    return VARIABLES + (GAIT_VARIABLES if clips.gaited() else []) + (FLIGHT_VARIABLES if clips.flies() else [])


def gait_block(clips):
    """What the creature is asked to do, and what its movement is given so that the passages fit the ground."""
    walk, run = clips.place('walk')[1], clips.place('run')[1]
    back = abs(clips.place('walk_backward')[1]) if 'walk_backward' in clips else walk
    push = {g: clips.passage(g + '_start')['acceleration_cm_s2'] for g in ('walk', 'run')}
    turn = abs(clips.place('turn_left')[0]) if 'turn_left' in clips else 60.0
    pick = lambda a, b, when: f'(`KismetMathLibrary.SelectFloat` {a} {b} {when})'
    clamp = lambda v: f'(`KismetMathLibrary.FClamp` {v} 0.5 1.6)'
    return f"""
      (bind (walker walks) (cast `CharacterMovementComponent` move :!pure true))
      (if walks
        (bind accel (`CharacterMovementComponent.GetCurrentAcceleration` walker))
        (bind most (`MovementComponent.GetMaxSpeed` walker))
        (bind pushed (> (`KismetMathLibrary.VSizeXY` accel) 1.0))
        (bind gain (/ (- (`self.Speed`) (`self.LastSpeed`)) (`KismetMathLibrary.FMax` DeltaTimeX 0.001)))
        (bind pace {pick('most', '(`self.Speed`)', 'pushed')})
        (bind ahead (`KismetMathLibrary.Dot_VectorVector` (`KismetMathLibrary.Add_VectorVector` vel (`KismetMathLibrary.Multiply_VectorFloat` accel 0.1)) (`Actor.GetActorForwardVector` pawn)))
        (if (and pushed (< (`self.Speed`) {IDLE_SPEED}))
          (set `self.HeldTime` (+ (`self.HeldTime`) DeltaTimeX))
          (else (set `self.HeldTime` 0.0)))
        (if (not (or (and pushed (< (`self.HeldTime`) 0.3)) (and (not pushed) (> (`self.Speed`) {IDLE_SPEED}) (> gain {-SLOWING}))))
          (set `self.Gait` 0)
          (elif (< ahead -1.0) (set `self.Gait` -1)
          (elif (> pace {pick(f'{walk + 0.35 * (run - walk):.1f}', f'{walk + 0.55 * (run - walk):.1f}', '(== (`self.Gait`) 2)')}) (set `self.Gait` 2)
          (else (set `self.Gait` 1)))))
        (if (!= (`self.Gait`) 0) (set `self.Stride` (`self.Gait`)))
        (set `self.StrideRate` {clamp(f"(/ (`self.Speed`) {pick(f'{run:.1f}', pick(f'{back:.1f}', f'{walk:.1f}', '(< (`self.Stride`) 0)'), '(== (`self.Stride`) 2)')})")})
        (set `self.TurnScale` {clamp(f'(/ (`KismetMathLibrary.Abs` (`self.TurnRate`)) {turn:.1f})')})
        (set `self.LastSpeed` (`self.Speed`))
        (if (not (`self.bOwnMovement`))
          (bind push {pick(f"{push['run']:.1f}", f"{push['walk']:.1f}", f'(or (== (`self.Stride`) 2) (> (`self.Speed`) {1.15 * walk:.1f}))')})
          (set `CharacterMovementComponent.MaxAcceleration` walker push)
          (set `CharacterMovementComponent.BrakingDecelerationWalking` walker push)
          (set `CharacterMovementComponent.BrakingFrictionFactor` walker 0.0)))"""


def flight_block(clips):
    """What a flyer does in the air. Every limit is wider for the thing it is already doing."""
    speed = {a: clips.place(a)[1] for a in AIR if a in clips}
    real = lambda keep, take, a: f'(`KismetMathLibrary.SelectFloat` {keep:.1f} {take:.1f} (== (`self.Air`) {AIR.index(a)}))'
    fly, rules = speed['fly'], []
    if 'dive' in speed:
        rules.append(('dive', f"(< (`self.VerticalSpeed`) {real(-0.25 * speed['dive'], -0.4 * speed['dive'], 'dive')})"))
    if 'fly_up' in speed:
        rules.append(('fly_up', f"(> (`self.VerticalSpeed`) {real(60, 150, 'fly_up')})"))
    if 'glide' in speed:
        rules.append(('glide', f"(and (or (`self.bGlide`) (< (`self.VerticalSpeed`) {real(-20, -80, 'glide')})) (> (`self.Speed`) {real(0.4 * speed['glide'], 0.6 * speed['glide'], 'glide')}))"))
    if 'fly_fast' in speed:
        rules.append(('fly_fast', f"(> through {real(fly + 0.35 * (speed['fly_fast'] - fly), fly + 0.55 * (speed['fly_fast'] - fly), 'fly_fast')})"))
    rules.append(('fly', f"(> through {real(0.35 * fly, 0.2 * fly, 'hover')})"))
    want = '0'
    for a, when in reversed(rules):
        want = f'(`KismetMathLibrary.SelectInt` {AIR.index(a)} {want} {when})'
    beat = f"(`KismetMathLibrary.SelectFloat` {speed['fly_fast']:.1f} {fly:.1f} (== (`self.Air`) 2))" if 'fly_fast' in speed else f'{fly:.1f}'
    return f"""
      (set `self.bIsFlying` (`NavMovementComponent.IsFlying` move))
      (set `self.VerticalSpeed` (.z vel))
      (if (`self.bIsFlying`)
        (bind through (`KismetMathLibrary.VSize` vel))
        (bind want {want})
        (if (== want (`self.Air`))
          (set `self.AirTime` 0.0)
          (elif (> (`self.AirTime`) {AIR_HOLD})
            (set `self.Air` want)
            (set `self.AirTime` 0.0)
            (else (set `self.AirTime` (+ (`self.AirTime`) DeltaTimeX)))))
        (set `self.FlapRate` (`KismetMathLibrary.FClamp` (/ through {beat}) 0.75 1.35))
        (else
          (set `self.Air` 0)
          (set `self.AirTime` 0.0)))"""


def event_graph(clips):
    """The variables of every update. An idle break is named for one update only (IdleBreak, then 0 again): the machine
    leaves for it, and the next draw starts from the last one, so no break follows itself."""
    names = breaks(clips)
    draw = ''
    if names:
        n, longest = len(names), max(clips.seconds[c] for c in names)
        draw = f"""
      (if (> (`self.IdleTime`) (`self.NextBreak`))
        (set `self.IdleBreak` (+ (`KismetMathLibrary.Percent_IntInt` (+ (`self.LastBreak`) (`KismetMathLibrary.RandomIntegerInRange` 0 {max(n - 2, 0)})) {n}) 1))
        (set `self.LastBreak` (`self.IdleBreak`))
        (set `self.NextBreak` (+ (`self.IdleTime`) (`KismetMathLibrary.RandomFloatInRange` {longest + IDLE_BREAK_S[0]:.2f} {longest + IDLE_BREAK_S[1]:.2f})))
        (else (set `self.IdleBreak` 0)))"""
    draws = []
    for base in ('death', 'death_start'):
        group = deaths(clips, base)
        draws.append(f'(set `self.DeathPick` (`KismetMathLibrary.RandomIntegerInRange` 1 {group[-1][0] if group else 1}))')
    first = f'(set `self.NextBreak` (`KismetMathLibrary.RandomFloatInRange` {IDLE_BREAK_S[0]} {IDLE_BREAK_S[1]}))'
    return f"""(event `self.BlueprintInitializeAnimation`
  {first}
  (bind owner (`self.TryGetPawnOwner`))
  (if (`KismetSystemLibrary.IsValid` owner)
    (set `self.LastYaw` (.yaw (`Actor.K2_GetActorRotation` owner)))))
(event `self.BlueprintUpdateAnimation`
  (params (DeltaTimeX))
  (if (> (`self.DeathVariant`) 0)
    (set `self.DeathPick` (`self.DeathVariant`))
    (elif (not (`self.bIsDead`))
      (if (`self.bFullDeath`) {draws[0]} (else {draws[1]}))))
  (bind pawn (`self.TryGetPawnOwner`))
  (if (`KismetSystemLibrary.IsValid` pawn)
    (bind vel (`Actor.GetVelocity` pawn))
    (bind rot (`Actor.K2_GetActorRotation` pawn))
    (set `self.Speed` (`KismetMathLibrary.VSizeXY` vel))
    (set `self.ForwardSpeed` (`KismetMathLibrary.Dot_VectorVector` vel (`Actor.GetActorForwardVector` pawn)))
    (set `self.Direction` (`KismetAnimationLibrary.CalculateDirection` vel rot))
    (set `self.TurnRate` (`KismetMathLibrary.FInterpTo` (`self.TurnRate`)
      (/ (`KismetMathLibrary.NormalizeAxis` (- (.yaw rot) (`self.LastYaw`))) (`KismetMathLibrary.FMax` DeltaTimeX 0.001))
      DeltaTimeX {TURN_SMOOTH}))
    (set `self.LastYaw` (.yaw rot))
    (bind move (`Pawn.GetMovementComponent` pawn))
    (if (`KismetSystemLibrary.IsValid` move)
      (set `self.bIsFalling` (`NavMovementComponent.IsFalling` move))
      (set `self.bIsSwimming` (`NavMovementComponent.IsSwimming` move)){gait_block(clips) if clips.gaited() else ''}{flight_block(clips) if clips.flies() else ''})
    (if (and (< (`self.Speed`) {IDLE_SPEED}) (< (`KismetMathLibrary.Abs` (`self.TurnRate`)) {TURN_IN_PLACE})
             (not (`self.bIsDead`)) (not (`self.bIsSleeping`)){' (not (`self.bIsFlying`))' if clips.flies() else ''})
      (set `self.IdleTime` (+ (`self.IdleTime`) DeltaTimeX)){draw}
      (else
        (set `self.IdleTime` 0.0)
        (set `self.IdleBreak` 0)
        {first}))))"""
