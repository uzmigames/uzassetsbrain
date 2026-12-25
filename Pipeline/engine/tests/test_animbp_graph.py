"""animbp_graph: the text of the Animation Blueprint is whole, and it chooses what it should. The event graph and the state
machine are read back by a small interpreter of the DSL and driven by a pawn that moves as Unreal's character movement
does, so a passage that is never reached, skipped or left at the wrong end is found here and not in the game. What the
engine makes of the text is only proven in the editor (ue_animbp_live.py)."""
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import animbp_graph as g  # noqa: E402

LOOPS = {'idle': 120, 'walk': 27, 'run': 15, 'walk_backward': 30, 'walk_turn_left': 27, 'walk_turn_right': 27, 'run_turn_left': 15,
         'run_turn_right': 15, 'turn_left': 24, 'turn_right': 24, 'jump_loop': 24, 'sleep_loop': 120, 'swim_idle': 60, 'swim_forward': 40}
SHOTS = {'stretch': 100, 'idle_look': 90, 'jump_start': 10, 'jump_land': 15, 'sleep_enter': 90, 'sleep_exit': 60, 'death_start': 20,
         'death_start_right': 20, 'death': 90, 'death_right': 90, 'walk_start': 33, 'run_start': 31, 'attack_bite': 40}


def manifest():
    clips = []
    for name, frames in {**LOOPS, **SHOTS}.items():
        speed, turn = g.DEFAULTS.get(name, (0.0, 0.0))
        clips.append({'name': name, 'frames': frames, 'loop': name in LOOPS, 'speed_cm_s': speed, 'turn_rate_deg_s': turn, 'joins': None, 'passage': None})
    for base, start, end, length, push in (('walk_stop', 'walk', 'idle', 35, 186), ('run_stop', 'run', 'idle', 42, 444),
                                           ('walk_to_run', 'walk', 'run', 25, 444), ('run_to_walk', 'run', 'walk', 26, 444)):
        for k in range(4):
            clips.append({'name': base + (f'_{k + 1}' if k else ''), 'frames': length, 'loop': False, 'speed_cm_s': 0.0, 'turn_rate_deg_s': 0.0,
                          'joins': {'start': [start, round(LOOPS[start] * k / 4) + 1], 'end': [end, 0]}, 'passage': {'acceleration_cm_s2': push}})
    for c in clips:
        if c['name'] in ('walk_start', 'run_start'):
            c['joins'] = {'start': ['idle', 0], 'end': [c['name'][:-6], 0]}
            c['passage'] = {'acceleration_cm_s2': 186 if c['name'] == 'walk_start' else 444}
        elif c['name'] in ('stretch', 'idle_look', 'jump_land', 'sleep_exit'):
            c['joins'] = {'end': ['idle', 0]}
        elif c['name'] == 'sleep_enter':
            c['joins'] = {'end': ['sleep_loop', 0]}
    return {'clips': clips}


def known(without=(), declared=True):
    m = manifest()
    names = [c['name'] for c in m['clips'] if c['name'] not in without]
    return g.Clips({n: f'/Game/X/A_X_{n}.A_X_{n}' for n in names}, {c['name']: c['frames'] / 30 for c in m['clips']}, m if declared else None)


def flyer(without=(), sweeps=False):
    """The set of a creature that flies and has no passages on the ground. sweeps: it has those of the air."""
    m = manifest()
    m['clips'] = [c for c in m['clips'] if not c['passage']]
    for name, frames, start, end in (('hover', 44, None, None), ('fly', 24, None, None), ('fly_turn_left', 24, None, None), ('fly_turn_right', 24, None, None),
                                     ('fly_fast', 18, None, None), ('glide', 90, None, None), ('fly_up', 22, None, None), ('dive', 30, None, None),
                                     ('death_air_loop', 30, None, None), ('takeoff', 60, 'idle', 'hover'), ('land', 66, 'hover', 'idle'),
                                     ('death_air_start', 24, 'hover', 'death_air_loop'), ('death_air_land', 66, None, None)):
        speed, turn = g.DEFAULTS.get(name, (0.0, 0.0))
        m['clips'].append({'name': name, 'fps': 30, 'frames': frames, 'speed_cm_s': speed, 'turn_rate_deg_s': turn, 'passage': None,
                           'markers': [{'name': 'touch_ground', 'frame': 30}] if name == 'land' else [],
                           'joins': {'start': [start, 0], 'end': [end, 0]} if end else None})
    if sweeps:                                                     # out of the hover by the beat, of which its loop has two
        for base, src, end, length, entries, more in (('fly_start', 'hover', 'fly', 44, (1, 6, 12, 17), {'repeats': 2}), ('fly_stop', 'fly', 'hover', 44, (1, 7, 13, 19), {}),
                                                      ('glide_start', 'fly', 'glide', 36, (1, 7, 13, 19), {}), ('glide_stop', 'glide', 'fly', 38, (0,), {})):
            m['clips'] += [{'name': base + (f'_{k + 1}' if k else ''), 'fps': 30, 'frames': length, 'speed_cm_s': 0.0, 'turn_rate_deg_s': 0.0, 'markers': [],
                            'joins': {'start': [src, at], 'end': [end, 0]}, 'passage': {'acceleration_cm_s2': 750, **more}} for k, at in enumerate(entries)]
    m['clips'] = [c for c in m['clips'] if c['name'] not in without]
    return g.Clips({c['name']: f"/Game/X/A_X_{c['name']}.A_X_{c['name']}" for c in m['clips']}, {c['name']: c['frames'] / 30 for c in m['clips']}, m)


def spaces(clips):
    if clips.flies():
        return {'locomotion': '/Game/X/BS_L', 'swim': '/Game/X/BS_S', 'fly': '/Game/X/BS_F'}
    return {**({k: f'/Game/X/BS_{k}' for k in ('walk', 'run')} if clips.gaited() else {'locomotion': '/Game/X/BS_L'}), 'swim': '/Game/X/BS_S'}


def read(text):
    """The forms of a DSL text as nested lists; strings keep their quotes, numbers are numbers."""
    stack = [[]]
    for quoted, name, word in re.findall(r'("[^"]*")|(:?`[^`]*`)|([()]|[^\s()]+)', text):
        if word == '(':
            stack.append([])
        elif word == ')':
            done = stack.pop()
            stack[-1].append(done)
        elif quoted or name:
            stack[-1].append(quoted or name.replace('`', ''))
        else:
            stack[-1].append(float(word) if re.fullmatch(r'-?\d+(\.\d+)?', word) else word)
    if len(stack) != 1:
        raise ValueError('unbalanced parentheses')
    return stack[0]


class Game:
    """The two graphs at work on a pawn. order(t) -> (wanted direction -1, 0 or 1, speed limit, turn rate deg/s)."""

    def __init__(self, clips, dt=1 / 60):
        self.clips, self.dt, self.v = clips, dt, 0.0
        self.vars = {n: False if k == 'bool' else 0 for n, k in g.variables(clips)}
        self.walker = {'MaxAcceleration': 2048.0, 'BrakingDecelerationWalking': 2048.0, 'BrakingFrictionFactor': 2.0}
        self.events = {e[1]: e[2:] for e in read(g.event_graph(clips))}
        machine = read(g.Machine(clips, spaces(clips)).text()[0])[0][2:]
        self.states = {f[1]: f[2:] for f in machine if f[0] == 'state'}
        self.alias = {f[1]: f[4][1:] for f in machine if f[0] == 'alias'}
        self.moves = []
        for f in machine:
            if f[0] == 'transition':
                keys = dict(zip(f[3:-1:2], f[4:-1:2]))
                self.moves += [(keys[':PriorityOrder'], src, f[2], f[-1][1], keys) for src in self.alias.get(f[1], [f[1]])]
        self.moves.sort(key=lambda m: m[0])
        self.state, self.clock, self.inside, self.trace = next(f[1] for f in machine if f[0] == 'entry'), 0.0, 0.0, []
        self.yaw, self.now = 0.0, 0.0
        self.falling, self.flying, self.vz = False, False, 0.0
        self.do(self.events['self.BlueprintInitializeAnimation'], {})

    def pose(self):
        """(length s, play rate, loops) of what the state plays."""
        node = self.states[self.state][0][2]
        keys = dict(zip(node[1::2], node[2::2]))
        rate = self.vars[keys[':PlayRate'][0].split('|')[1]] if ':PlayRate' in keys else 1.0
        if node[0] == 'BlendSpacePlayer':
            return (self.clips.seconds[{'BS_walk': 'walk', 'BS_run': 'run', 'BS_F': 'fly'}.get(keys[':BlendSpace'].split('/')[-1].strip('"'), 'idle')], rate, True)
        return self.clips.seconds[keys[':Sequence'].split('A_X_')[-1].strip('"')], rate, keys[':bLoopAnimation'] == 'true'

    def ask(self, e, env):
        if not isinstance(e, list):
            return env[e] if e in env else {'true': True, 'false': False}.get(e, e)
        head, args = e[0], e[1:]
        if head.startswith('self.') and not args:
            return {'self.TryGetPawnOwner': 'pawn'}.get(head, self.vars.get(head[5:]))
        if head.startswith('TransitionGetter|'):
            length, _, _ = self.pose()
            return {'TimeRemaining': length - self.clock, 'CurrentTimeRatio': self.clock / length, 'ElapsedStateTime': self.inside}[head.split('|')[1].split('@')[0]]
        if head in ('.yaw', '.z'):
            return self.yaw if head == '.yaw' else self.vz
        a = [self.ask(x, env) for x in args if not str(x).startswith(':!')]
        plain = {'and': lambda: all(a), 'or': lambda: any(a), 'not': lambda: not a[0], '<': lambda: a[0] < a[1], '>': lambda: a[0] > a[1],
                 '>=': lambda: a[0] >= a[1], '==': lambda: a[0] == a[1], '!=': lambda: a[0] != a[1], '+': lambda: a[0] + a[1],
                 '-': lambda: a[0] - a[1], '/': lambda: a[0] / a[1], 'cast': lambda: ('walker', True)}
        if head in plain:
            return plain[head]()
        return {'IsValid': lambda x: True, 'VSizeXY': lambda x: abs(x), 'Dot_VectorVector': lambda x, y: x * y, 'Abs': lambda x: abs(x),
                'GetActorForwardVector': lambda x: 1.0, 'K2_GetActorRotation': lambda x: 'rot', 'GetVelocity': lambda x: self.v,
                'CalculateDirection': lambda x, y: 0.0, 'NormalizeAxis': lambda x: (x + 180) % 360 - 180, 'FMax': lambda *x: max(x),
                'FInterpTo': lambda now, to, dt, k: now + (to - now) * min(1, dt * k), 'GetMovementComponent': lambda x: 'move',
                'VSize': lambda x: math.hypot(x, self.vz), 'IsFlying': lambda x: self.flying, 'SelectInt': lambda x, y, w: x if w else y,
                'IsFalling': lambda x: self.falling, 'IsSwimming': lambda x: False, 'RandomIntegerInRange': lambda lo, hi: lo,
                'RandomFloatInRange': lambda lo, hi: lo, 'Percent_IntInt': lambda x, y: x % y, 'GetCurrentAcceleration': lambda x: self.accel,
                'GetMaxSpeed': lambda x: self.limit, 'SelectFloat': lambda x, y, w: x if w else y, 'FClamp': lambda x, lo, hi: min(max(x, lo), hi),
                'Add_VectorVector': lambda x, y: x + y, 'Multiply_VectorFloat': lambda x, y: x * y}[head.split('.')[-1]](*a)

    def do(self, body, env):
        for s in body:
            if s[0] == 'bind':
                value = self.ask(s[2], env)
                env.update(zip(s[1], value) if isinstance(s[1], list) else [(s[1], value)])
            elif s[0] == 'set' and s[1].startswith('self.'):
                self.vars[s[1][5:]] = self.ask(s[2], env)
            elif s[0] == 'set':
                self.walker[s[1].split('.')[1]] = self.ask(s[3], env)
            elif s[0] == 'if':
                body, other = s[2:], []
                if body[-1][0] in ('elif', 'else'):                 # the other branch is the last form of the body, and only that
                    other = body.pop() if body[-1][0] == 'else' else ['else', ['if', *body.pop()[1:]]]
                if any(x[0] in ('elif', 'else') for x in body):
                    raise ValueError('else-not-last')               # the editor refuses it
                self.do(body if self.ask(s[1], env) else other[1:], env)
            elif s[0] != 'params':
                raise ValueError(s[0])

    def run(self, seconds, order, **given):
        """Play. Returns the states it went through, [(state, when)], and what was asked of a clip that had already ended."""
        t0 = self.now
        for k in range(int(round(seconds / self.dt))):
            self.now = t0 + (k + 1) * self.dt
            want, self.limit, turn = order(self.now - t0)
            self.falling = bool(given.get('falling', lambda t: False)(self.now - t0))
            self.flying, self.vz = bool(given.get('flying', lambda t: False)(self.now - t0)), given.get('rise', lambda t: 0.0)(self.now - t0)
            self.vars.update(given.get('told', lambda t: {})(self.now - t0))
            self.accel = want * self.walker['MaxAcceleration']
            over = abs(self.v) > self.limit + 1e-6
            if want and not over:                                  # CharacterMovementComponent::CalcVelocity
                self.v = max(-self.limit, min(self.limit, self.v + self.accel * self.dt))
            else:
                self.v = math.copysign(max(abs(self.v) - self.walker['BrakingDecelerationWalking'] * self.dt, self.limit if want else 0.0), self.v)
            if 'speed' in given:                                   # in the air the test flies it
                self.v = given['speed'](self.now - t0)
            self.yaw += turn * self.dt
            self.do(self.events['self.BlueprintUpdateAnimation'], {'DeltaTimeX': self.dt})
            for _, src, dst, rule, keys in self.moves:
                if src == self.state and self.ask(rule, {}):
                    self.trace.append((src, dst, round(self.now, 3), round(self.clock, 3), keys, self.v))
                    self.state, self.clock, self.inside = dst, 0.0, 0.0
                    break
            length, rate, loops = self.pose()
            self.clock, self.inside = self.clock + self.dt * rate, self.inside + self.dt
            self.clock = self.clock % length if loops else min(self.clock, length)
        return [m[1] for m in self.trace]


class AnimBlueprintText(unittest.TestCase):
    def test_every_name_exists_and_the_parentheses_close(self):
        for clips in (known(), known(declared=False), known(without=('walk_start',)), known(without=('jump_loop', 'sleep_enter', 'walk_backward', 'death_start'))):
            text, states, _ = g.Machine(clips, spaces(clips)).text()
            machine = read(text)[0][2:]
            self.assertEqual(len(states), len(set(states)))
            aliases = {f[1]: f[4][1:] for f in machine if f[0] == 'alias'}
            self.assertEqual({s for of in aliases.values() for s in of} - set(states), set())
            for f in machine:
                if f[0] == 'transition':
                    self.assertIn(f[1], {*states, *aliases})
                    self.assertIn(f[2], states)
            arrived = {f[2] for f in machine if f[0] == 'transition'} | {f[1] for f in machine if f[0] == 'entry'}
            self.assertEqual(set(states) - arrived, set())          # no state that nothing leads to
            read(g.event_graph(clips))
            read(g.ANIMGRAPH)

    def test_nothing_is_mixed_by_weight(self):
        machine = read(g.Machine(known(), spaces(known())).text()[0])[0][2:]
        for f in machine:
            if f[0] == 'transition':
                keys = dict(zip(f[3:-1:2], f[4:-1:2]))
                self.assertEqual(set(keys), {':CrossfadeDuration', ':PriorityOrder'})       # the DSL refuses any other
        self.assertIn('`DeadBlending`', g.ANIMGRAPH)

    def test_the_cut_is_only_between_clips_that_join(self):
        clips = known()
        cuts = {(f[1], f[2]) for f in read(g.Machine(clips, spaces(clips)).text()[0])[0][2:] if f[0] == 'transition' and f[4] == 0}
        self.assertIn(('WalkStart', 'Walk'), cuts)
        self.assertIn(('RunStop3', 'Idle'), cuts)
        self.assertIn(('SleepEnter', 'SleepLoop'), cuts)
        self.assertNotIn(('JumpStart', 'JumpLoop'), cuts)           # these two do not join
        bare = known(declared=False)
        self.assertFalse([f for f in read(g.Machine(bare, spaces(bare)).text()[0])[0][2:] if f[0] == 'transition' and f[4] == 0])

    def test_without_the_passages_there_is_one_blend_space(self):
        clips = known(without=('run_stop',))
        states = g.Machine(clips, spaces(clips)).text()[1]
        self.assertIn('Locomotion', states)
        self.assertNotIn('Idle', states)
        self.assertNotIn('Gait', g.event_graph(clips))
        self.assertEqual(g.variables(clips), g.VARIABLES)

    def test_the_windows_cover_the_loop_once(self):
        places = [1 / 27, 8 / 27, 15 / 27, 21 / 27]
        game = Game(known())
        game.state = 'Walk'
        for k in range(1000):
            game.clock = k / 1000 * 27 / 30
            on = [n for n in range(4) if all(game.ask(read(t)[0], {}) for t in g.Machine.window(places, n))]
            self.assertEqual(len(on), 1, k)
            near = min(range(4), key=lambda n: abs((k / 1000 - places[n] + 0.5) % 1 - 0.5))
            self.assertLess(abs((k / 1000 - places[on[0]] + 0.5) % 1 - 0.5) - abs((k / 1000 - places[near] + 0.5) % 1 - 0.5), 1e-3)


class AnimBlueprintAtWork(unittest.TestCase):
    def test_walk_and_stop(self):
        game = Game(known())
        states = game.run(6.0, lambda t: (1 if t < 3 else 0, 130.0, 0.0))
        self.assertEqual(states[:2], ['WalkStart', 'Walk'])
        self.assertTrue(states[2].startswith('WalkStop') and states[3] == 'Idle' and len(states) == 4, states)
        self.assertAlmostEqual(game.trace[1][3], 33 / 30, delta=0.021)      # the start is played to its last frame
        self.assertEqual((game.walker['MaxAcceleration'], game.walker['BrakingFrictionFactor']), (186.0, 0.0))

    def test_run_and_stop(self):
        states = Game(known()).run(6.0, lambda t: (1 if t < 3 else 0, 400.0, 0.0))
        self.assertEqual(states[:2], ['RunStart', 'Run'])
        self.assertTrue(states[2].startswith('RunStop') and states[3] == 'Idle' and len(states) == 4, states)

    def test_the_gait_changes_through_its_passage(self):
        states = Game(known()).run(9.0, lambda t: (1, 400.0 if 3 < t < 6 else 130.0, 0.0))
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['WalkStart', 'Walk', 'WalkToRun', 'Run', 'RunToWalk', 'Walk'])

    def test_the_variant_follows_the_stride(self):
        seen = set()
        for k in range(12):
            states = Game(known()).run(6.0, lambda t: (1 if t < 3 + k * 0.075 else 0, 130.0, 0.0))
            seen.add(states[2])
        self.assertEqual(seen, {'WalkStop', 'WalkStop2', 'WalkStop3', 'WalkStop4'})

    def test_a_tap_and_a_change_of_mind(self):
        self.assertEqual(Game(known()).run(3.0, lambda t: (1 if t < 0.2 else 0, 130.0, 0.0)), ['WalkStart', 'Idle'])
        states = Game(known()).run(6.0, lambda t: (0 if 3 < t < 3.3 else 1, 400.0, 0.0))
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['RunStart', 'Run', 'RunStop', 'Run'])
        states = Game(known()).run(6.0, lambda t: (0 if 3 < t < 3.8 else 1, 400.0, 0.0))
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['RunStart', 'Run', 'RunStop', 'RunStart', 'Run'])

    def test_back_turn_jump_and_a_wall(self):
        self.assertEqual(Game(known()).run(4.0, lambda t: (-1 if t < 2 else 0, 70.0, 0.0)), ['WalkBackward', 'Idle'])
        self.assertEqual(Game(known()).run(4.0, lambda t: (0, 130.0, 60.0 if t < 2 else 0.0)), ['TurnRight', 'Idle'])
        game = Game(known())
        states = game.run(4.0, lambda t: (1, 400.0, 0.0), falling=lambda t: 2 < t < 2.8)
        self.assertEqual(states, ['RunStart', 'Run', 'JumpStart', 'JumpLoop', 'JumpLand', 'Run'])
        self.assertEqual(Game(known()).run(3.0, lambda t: (1, 0.0, 0.0))[-1], 'Idle')      # it pushes and does not move

    def test_a_clip_says_how_long_its_blend_takes(self):
        fades = lambda clips: {(f[1], f[2]): float(f[4]) for f in read(g.Machine(clips, spaces(clips)).text()[0])[0][2:] if f[0] == 'transition'}
        usual, asked = fades(known()), known()
        asked.records['turn_left']['blend_s'] = 0.4
        changed = {way: fade for way, fade in fades(asked).items() if fade != usual[way]}
        self.assertEqual(changed, {('Idle', 'TurnLeft'): 0.4, ('TurnLeft', 'Idle'): 0.4})

    def test_a_flyer_says_how_long_the_air_the_water_and_its_death_take(self):
        fades = lambda clips: {(f[1], f[2]): float(f[4]) for f in read(g.Machine(clips, spaces(clips)).text()[0])[0][2:] if f[0] == 'transition'}
        usual, asked = fades(flyer(sweeps=True)), flyer(sweeps=True)
        for clip, seconds in (('dive', 0.55), ('hover', 0.5), ('land', 0.45), ('swim_idle', 0.65), ('death_air_start', 0.6)):
            asked.records[clip]['blend_s'] = seconds
        changed = {way: fade for way, fade in fades(asked).items() if fade != usual[way]}
        self.assertEqual(changed, {('NotDive', 'Dive'): 0.55, ('NotHover', 'Hover'): 0.5, ('JumpStart', 'Hover'): 0.5, ('JumpLoop', 'Hover'): 0.5,
                                   ('Land', 'Hover'): 0.5, ('Aloft', 'Land'): 0.45, ('Grounded', 'Swim'): 0.65, ('Swim', 'Locomotion'): 0.65,
                                   ('KilledInTheAir', 'DeathAirStart'): 0.6})

    def test_an_idle_break_ends_where_the_idle_begins(self):
        game = Game(known())
        states = game.run(25.0, lambda t: (0, 130.0, 0.0))
        self.assertEqual(states[1::2], ['Idle'] * len(states[1::2]))
        self.assertGreaterEqual(len(set(states[::2])), 2)
        self.assertEqual({m[4][':CrossfadeDuration'] for m in game.trace if m[1] == 'Idle'}, {0.0})

    def test_the_old_graph_still_works(self):
        states = Game(known(without=('walk_stop',))).run(6.0, lambda t: (1 if t < 2 else 0, 130.0, 0.0))
        self.assertEqual(states, [])                                # one blend space: it never leaves it


STILL = lambda t: (0, 900.0, 0.0)


class AnimBlueprintInTheAir(unittest.TestCase):
    def test_every_name_exists_and_what_does_not_fly_stays_as_it_was(self):
        for clips in (flyer(), flyer(sweeps=True), flyer(('takeoff', 'dive', 'glide_stop'), True), flyer(('fly_up', 'fly_fast', 'dive', 'land'), True), flyer(('takeoff', 'dive')), flyer(('land',)), flyer(('death_air_start', 'jump_loop', 'jump_start')), flyer(('glide', 'fly_up', 'fly_fast'))):
            text, states, _ = g.Machine(clips, spaces(clips)).text()
            machine = read(text)[0][2:]
            self.assertEqual(len(states), len(set(states)))
            aliases = {f[1]: f[4][1:] for f in machine if f[0] == 'alias'}
            self.assertEqual({s for of in aliases.values() for s in of} - set(states), set())
            moves = [f for f in machine if f[0] == 'transition']
            for f in moves:
                self.assertIn(f[1], {*states, *aliases})
                self.assertIn(f[2], states)
                self.assertNotIn(f[2], aliases.get(f[1], []))      # an alias never leads to one of its own states
            self.assertEqual(set(states) - {f[2] for f in moves} - {f[1] for f in machine if f[0] == 'entry'}, set())
            read(g.event_graph(clips))
        bare = known()
        self.assertNotIn('IsFlying', g.event_graph(bare))
        self.assertNotIn('Aloft', g.Machine(bare, spaces(bare)).text()[0])

    def test_up_forward_fast_glide_dive_climb(self):
        speed = lambda t: 0 if t < 4 else 900 if t < 6 else 1500 if t < 8 else 900 if t < 12 else 1300 if t < 14 else 400 if t < 16 else 0
        rise = lambda t: 0 if t < 10 else -200 if t < 12 else -1500 if t < 14 else 300 if t < 16 else 0
        game = Game(flyer())
        states = game.run(18.0, STILL, flying=lambda t: t > 0.5, speed=speed, rise=rise)
        self.assertEqual(states, ['Takeoff', 'Hover', 'Fly', 'FlyFast', 'Fly', 'Glide', 'Dive', 'FlyUp', 'Hover'])
        self.assertAlmostEqual(game.trace[1][3], 2.0, delta=0.021)         # the take-off is played to its last frame
        self.assertEqual(game.trace[1][4][':CrossfadeDuration'], 0)

    def test_it_takes_off_into_flight(self):
        states = Game(flyer()).run(4.0, STILL, flying=lambda t: True, speed=lambda t: 0 if t < 1 else 900)
        self.assertEqual(states, ['Takeoff', 'Fly'])

    def test_it_does_not_flutter_between_two(self):
        states = Game(flyer()).run(8.0, STILL, flying=lambda t: True, speed=lambda t: 0 if t < 2.5 else 1230 + 60 * math.sin(20 * t))
        self.assertEqual(states[:2], ['Takeoff', 'Hover'])
        self.assertLessEqual(len(states), 5, states)

    def test_gliding_when_asked(self):
        states = Game(flyer()).run(8.0, STILL, flying=lambda t: True, speed=lambda t: 900 if t > 1 else 0, told=lambda t: {'bGlide': 4 < t < 6})
        self.assertEqual(states, ['Takeoff', 'Fly', 'Glide', 'Fly'])

    def test_landing_announced_and_by_surprise(self):
        up = lambda until: {'flying': lambda t: t < until, 'speed': lambda t: 0}
        game = Game(flyer())
        self.assertEqual(game.run(8.0, STILL, told=lambda t: {'bLanding': 3 < t < 4.2}, **up(4.0)), ['Takeoff', 'Hover', 'Land', 'Locomotion'])
        self.assertAlmostEqual(game.trace[-1][3], 66 / 30, delta=0.021)
        self.assertEqual(Game(flyer()).run(8.0, STILL, **up(4.0)), ['Takeoff', 'Hover', 'TouchDown', 'Locomotion'])
        self.assertEqual(Game(flyer()).run(5.0, STILL, told=lambda t: {'bLanding': 3 < t < 3.5}, **up(9.0)), ['Takeoff', 'Hover', 'Land', 'Hover'])

    def test_the_wings_give_up_and_catch_it_again(self):
        flying = lambda t: t < 3 or t > 4
        self.assertEqual(Game(flyer()).run(6.0, STILL, flying=flying, falling=lambda t: not flying(t), speed=lambda t: 0),
                         ['Takeoff', 'Hover', 'JumpLoop', 'Hover'])

    def test_killed_in_the_air_and_on_the_ground(self):
        for dies, before in ((3.0, []), (3.5, ['JumpLoop'])):       # struck while it flies, and while it already falls
            states = Game(flyer()).run(9.0, STILL, flying=lambda t: t < 3, falling=lambda t: 3 <= t < 5, speed=lambda t: 0,
                                       told=lambda t: {'bIsDead': dies <= t < 8.5})
            self.assertEqual(states, ['Takeoff', 'Hover', *before, 'DeathAirStart', 'DeathAirLoop', 'DeathAirLand', 'Locomotion'])
        states = Game(flyer()).run(3.0, STILL, told=lambda t: {'bIsDead': t > 1})
        self.assertTrue(states[0].startswith('Death') and 'Air' not in states[0] and len(states) == 1, states)

    def test_hover_flight_and_glide_are_left_through_their_passages(self):
        game = Game(flyer(sweeps=True))
        states = game.run(16.0, STILL, flying=lambda t: True, speed=lambda t: 900 if 4 < t < 12 else 0, told=lambda t: {'bGlide': 6.5 < t < 9})
        self.assertEqual([re.sub(r'\d', '', s) for s in states],
                         ['Takeoff', 'Hover', 'FlyStart', 'Fly', 'GlideStart', 'Glide', 'GlideStop', 'Fly', 'FlyStop', 'Hover'])
        for src, dst, when, clock, keys, _ in game.trace:
            if src.startswith(('FlySt', 'GlideSt')):               # played to its last frame, and cut there
                self.assertEqual(keys[':CrossfadeDuration'], 0)
                self.assertAlmostEqual(clock, game.clips.seconds[re.sub(r'(?<!^)([A-Z]|\d)', r'_\1', src).lower()], delta=0.021)

    def test_the_passage_follows_the_wing_beat(self):
        for speed, base, beat in ((lambda at: lambda t: 0 if t < at else 900, 'FlyStart', 22 / 30), (lambda at: lambda t: 900 if t < at else 0, 'FlyStop', 24 / 30)):
            seen = {}
            for k in range(12):
                game = Game(flyer(sweeps=True))
                states = game.run(8.0, STILL, flying=lambda t: True, speed=speed(4.5 + k * beat / 6))
                out = next(m for m in game.trace if m[1].startswith(base))
                self.assertIn(out[0], ('Hover', 'Fly'))
                seen.setdefault(out[1], set()).add(round(out[3] / beat % 1, 2))
            self.assertEqual(set(seen), {base, base + '2', base + '3', base + '4'})
            for state, places in seen.items():
                made = {'': 1, '2': 6 if base == 'FlyStart' else 7, '3': 12 if base == 'FlyStart' else 13, '4': 17 if base == 'FlyStart' else 19}[state[len(base):]] / 30 / beat
                for at in places:
                    self.assertLess(at - made, 2.6 / 30 / beat, (state, at, made))
                    self.assertGreater(at - made, -0.03, (state, at, made))

    def test_a_change_of_mind_in_the_air_and_a_landing_out_of_a_passage(self):
        states = Game(flyer(sweeps=True)).run(8.0, STILL, flying=lambda t: True, speed=lambda t: 900 if 4 < t < 4.6 else 0)
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['Takeoff', 'Hover', 'FlyStart', 'Hover'])
        states = Game(flyer(sweeps=True)).run(9.0, STILL, flying=lambda t: t < 6, speed=lambda t: 900 if t < 5 else 0, told=lambda t: {'bLanding': 5.5 < t < 6})
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['Takeoff', 'FlyStart', 'Fly', 'FlyStop', 'Land', 'Locomotion'])
        states = Game(flyer(sweeps=True)).run(9.0, STILL, flying=lambda t: True, speed=lambda t: 0 if t < 4 else 900 if t < 4.8 else 1500)
        self.assertEqual([re.sub(r'\d', '', s) for s in states], ['Takeoff', 'Hover', 'FlyStart', 'FlyFast'])

    def test_no_idle_break_while_it_hovers(self):
        game = Game(flyer())
        game.run(40.0, STILL, flying=lambda t: True, speed=lambda t: 0)
        self.assertEqual(game.vars['IdleTime'], 0.0)


if __name__ == '__main__':
    unittest.main()
