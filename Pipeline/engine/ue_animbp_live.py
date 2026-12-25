"""Inside the Unreal editor (Python, 5.9): does the Animation Blueprint of ue_animbp.py choose what it should while the
game runs? A compiled graph proves nothing about its choices.

  exec this file, then  report = await check('/Game/Walker', 'Walker', out='.../abp-live.json')

A temporary character with the mesh and the ABP stands in a Simulate session of the open level: three minutes of game
time at six times the speed for the idle breaks (longer while a kind has not been drawn: ten draws of four kinds miss
one about once in thirteen runs by chance alone, the 600 s limit less than once in 100 000), then every DeathVariant with and without bFullDeath, then every attack
montage. The character is removed at the end; the level is not saved. Refuses to start over a running game.
Report: breaks [(seconds, state)], repeated (a break right after itself), missing breaks, deaths [(full, variant, state)],
wrong (a variant that played another fall), drawn (states of DeathVariant 0), montages, failures."""
import asyncio
import json
import traceback

import unreal

TAG = 'TMP_ABP_LIVE'
FALLS = ['', 'Right', 'Forward', 'Back', 'Collapse']            # DeathVariant 1 to 5


def _put(inst, name, value):
    tool = 'SetBoolPropertyByName' if isinstance(value, bool) else 'SetIntPropertyByName'
    unreal.get_default_object(unreal.SystemLibrary).call_method(tool, args=(inst, name, value))


async def check(folder, name, out, stand_s=180.0, stand_max_s=600.0, draws=8):
    game = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    stats = unreal.GameplayStatics
    report, actor = {'failures': []}, None
    if game.get_game_world():
        raise RuntimeError('a game is already running in the editor')
    clips = [a.split('.')[-1][len(f'A_{name}_'):] for a in    # the editor lists nothing while a game runs
             unreal.EditorAssetLibrary.list_assets(f'{folder}/Animations', recursive=False) if f'/A_{name}_' in a]
    if not clips:
        raise RuntimeError(f'no A_{name}_* in {folder}/Animations')
    try:
        actor = actors.spawn_actor_from_class(unreal.Character, unreal.Vector(0, -900, 130), unreal.Rotator(0, 0, 0), False)
        actor.set_actor_label(TAG)
        actor.set_editor_property('tags', [TAG])
        body = actor.get_editor_property('mesh')
        body.set_skeletal_mesh_asset(unreal.load_asset(f'{folder}/Meshes/SKM_{name}'))
        body.set_anim_instance_class(unreal.load_object(None, f'{folder}/Blueprints/ABP_{name}.ABP_{name}_C'))
        body.set_editor_property('visibility_based_anim_tick_option',
                                 unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        level.editor_play_simulate()
        for _ in range(60):
            await asyncio.sleep(0.25)
            world = game.get_game_world()
            if world and stats.get_all_actors_with_tag(world, TAG):
                break
        inst = stats.get_all_actors_with_tag(world, TAG)[0].get_editor_property('mesh').get_anim_instance()
        await asyncio.sleep(0.5)
        at = lambda i: str(inst.call_method('GetCurrentStateName', args=(i,)))
        machine = next(i for i in range(200) if at(i) != 'None')   # the index counts every node of the graph
        now, state = lambda: stats.get_time_seconds(world), lambda: at(machine)

        stats.set_global_time_dilation(world, 6.0)
        title = lambda c: ''.join(w.capitalize() for w in c.split('_'))
        wanted = {title(c) for c in clips if c == 'stretch' or c.startswith('idle_')}
        breaks, last, start = [], state(), now()
        while now() < start + stand_s or (wanted - {s for _, s in breaks} and now() < start + stand_max_s):
            s = state()
            if s != last and s not in ('Idle', 'Locomotion'):       # the state in which it stands
                breaks.append((round(now(), 1), s))
            last = s
            await asyncio.sleep(0.03)
        stats.set_global_time_dilation(world, 1.0)
        report['breaks'] = breaks
        report['repeated'] = [b for a, b in zip(breaks, breaks[1:]) if a[1] == b[1]]
        report['missing breaks'] = sorted(wanted - {s for _, s in breaks})

        report['deaths'], report['wrong'], report['drawn'] = [], [], {}
        for full in (True, False):
            base = 'Death' if full or not any(c.startswith('death_start') for c in clips) else 'DeathStart'      # one animated death: no start
            have = [base + f for f in FALLS if base + f in {title(c) for c in clips}]
            _put(inst, 'bFullDeath', full)
            for variant in [1, 2, 3, 4, 5] + [0] * draws:
                _put(inst, 'DeathVariant', variant)
                await asyncio.sleep(0.1)
                _put(inst, 'bIsDead', True)
                await asyncio.sleep(0.25)
                s = state()
                _put(inst, 'bIsDead', False)
                await asyncio.sleep(0.45)
                report['deaths'].append((full, variant, s))
                if variant:
                    right = base + FALLS[variant - 1]
                    if s != (right if right in have else have[0]):
                        report['wrong'].append((full, variant, s))
                else:
                    report['drawn'].setdefault(base, []).append(s)
                if state().startswith('Death'):
                    report['wrong'].append((full, variant, 'did not come back', state()))
        _put(inst, 'bFullDeath', False)

        report['montages'] = {}
        for c in sorted(c for c in clips if c.startswith('attack_')):
            montage = unreal.load_asset(f'{folder}/Animations/AM_{name}_{c}')
            length = inst.montage_play(montage)
            await asyncio.sleep(0.2)
            report['montages'][c] = round(length, 3) if inst.montage_is_playing(montage) else None
            inst.montage_stop(0.1)
            await asyncio.sleep(0.15)
        for key in ('repeated', 'missing breaks', 'wrong'):
            if report[key]:
                report['failures'].append(key)
        if None in report['montages'].values():
            report['failures'].append('montages')
    except Exception:
        report['failures'].append(traceback.format_exc())
    finally:
        if game.get_game_world():
            level.editor_request_end_play()
            await asyncio.sleep(1.5)
        if actor:
            actors.destroy_actor(actor)
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=1, default=str)
    return report
