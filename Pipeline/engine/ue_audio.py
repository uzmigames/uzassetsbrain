"""The sounds of a creature in Unreal, attached to its animations.

  python Pipeline/engine/ue_audio.py "Creatures/<Family>/<Name>" [--check] [--owner WHO] [--limit-min 15]

Reads Final/Audios (Pipeline/audio/level.py --final). In /Game/<Name>, and nowhere else:
  Audios/       SW_<Name>_<file>, every wav; SC_<Name>_<sound>, a cue that picks one of its takes at random; SA_<Name>, how far they are heard
  Blueprints/   ANS_LoopSound, a notify state for a sound without an end (breath, water): it sounds as long as an animation holds it, goes on when the next one holds the same
                sound, and fades when none does. The notify of the engine (Play Sound) never stops such a sound
  Animations/   the tracks `Sounds` and `Loop` of every A_<Name>_<clip>; they are written again on every run, other notifies stay as they are. The blend spaces let only their strongest clip
                speak: with all of them every step would sound twice in a curve
Then it plays clips in a Simulate session and writes down which sounds began, went on and ended; without the speakers (-DeterministicAudio). Report: Docs/analysis/audio/unreal.json of the creature.
--check opens nothing: the files, the clips and that all takes of a sound begin at the same second."""
import json
import os
import sys
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

NEAR_CM, FAR_CM = 400, 3500                                        # full strength up to the first, silent from the sum of both
LOOPS = (('idle', 1.5), ('walk', 2.5), ('walk_stop', .6), ('idle', 1.0), ('swim_idle', 1.5), ('attack_bite', 1.4), ('death', 3.0))      # clip, seconds: what is played to try it


def plan(root, creature):
    """(name, sounds.json, {clip: [(sound, second, loop)]}, problems)"""
    name, folder = Path(creature).name.replace(' ', ''), root / creature / 'Final/Audios'
    book, wrong, out = json.loads((folder / 'sounds.json').read_text(encoding='utf8')), [], {}
    wrong += [f'{f}: missing' for f in book['files'] if not (folder / f).is_file()]
    for clip, cues in book['clips'].items():
        for q in cues:
            starts = [t['start'] for t in q['takes']]
            if max(starts) - min(starts) > .002:
                wrong.append(f"{clip}: the takes of {q['sound']} begin at {starts}; level.py makes them alike")
            out.setdefault(clip, []).append((q['sound'], starts[0], q['loop']))
    return name, book, out, wrong


def launch():
    import argparse
    import subprocess
    import time
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('creature')
    p.add_argument('--check', action='store_true')
    p.add_argument('--owner', default='claude/audio')
    p.add_argument('--limit-min', type=float, default=15)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    name, book, cues, wrong = plan(root, a.creature)
    clips = root / 'Unreal/Content' / name / 'Animations'
    wrong += [f'{clip}: not in /Game/{name}/Animations' for clip in cues if not (clips / f'A_{name}_{clip}.uasset').is_file()]
    print(name, '|', len(book['files']), 'files,', sum(map(len, cues.values())), 'cues in', len(cues), 'clips |', '; '.join(wrong) or 'ready')
    if wrong or a.check:
        return 1 if wrong else 0
    from Pipeline.engine.engine_check import PROJECT, UNREAL, collab_lock
    out, log = root / a.creature / 'Docs/analysis/audio', root / f'_tmp/ue-audio-{name}.log'
    log.parent.mkdir(exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    report = out / 'unreal.json'
    report.unlink(missing_ok=True)
    env, start = dict(os.environ, UE_AUDIO=json.dumps([str(root), a.creature, str(report)])), time.time()
    token = collab_lock('acquire', owner=a.owner)['token']
    try:
        with open(log, 'w', encoding='utf8', errors='replace') as f:
            editor = subprocess.Popen([str(UNREAL), str(PROJECT), '-ExecCmds=py ' + Path(__file__).resolve().as_posix(), '-unattended', '-nop4', '-nosplash', '-RenderOffscreen',
                                       '-DeterministicAudio', '-stdout', '-FullStdOutLogOutput'], stdout=f, stderr=subprocess.STDOUT, env=env,
                                      creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
            try:
                editor.wait(a.limit_min * 60)
            except subprocess.TimeoutExpired:
                print('stopped at its time limit')
            finally:
                if editor.poll() is None:
                    editor.kill()                                  # the editor this program started, no other
                    editor.wait()
    finally:
        collab_lock('release', token=token)
    r = json.loads(report.read_text(encoding='utf8')) if report.is_file() else {'failures': [f'no report: {log}']}
    print(round(time.time() - start), 's |', json.dumps({k: v for k, v in r.items() if k not in ('failures', 'clips')}, ensure_ascii=False)[:3000])
    for f in r['failures']:
        print('FAILED', f.strip()[-900:])
    return 1 if r['failures'] else 0


if unreal is None:
    sys.exit(launch())

import asyncio  # noqa: E402
import traceback  # noqa: E402

ROOT, CREATURE, REPORT = json.loads(os.environ['UE_AUDIO'])
NAME, BOOK, CUES, _ = plan(Path(ROOT), CREATURE)
FOLDER, EAL, LIB, TOOLS = f'/Game/{NAME}', unreal.EditorAssetLibrary, unreal.AnimationLibrary, unreal.AssetToolsHelpers.get_asset_tools()
AR = unreal.AssetRegistryHelpers.get_asset_registry()
report = {'failures': []}

HELD = '(`ActorComponent.ComponentTags` c)'
FIND = """  (bind all (`Actor.K2_GetComponentsByClass` (`ActorComponent.GetOwner` MeshComp) "/Script/Engine.AudioComponent"))
  (for c all
    (if (== (`AudioComponent.Sound` c) (`self.Sound`))"""
BEGIN = f"""(fn `Received_NotifyBegin`
{FIND}
      (`KismetArrayLibrary.Array_Add` {HELD} "held")
      (`AudioComponent.AdjustVolume` :`self` c :`AdjustVolumeDuration` (`self.FadeSeconds`) :`AdjustVolumeLevel` 1.0)
      (return true)))
  (bind made (`GameplayStatics.SpawnSoundAttached` (`self.Sound`) MeshComp :`bStopWhenAttachedToDestroyed` true))
  (if (`KismetSystemLibrary.IsValid` made)
    (`KismetArrayLibrary.Array_Add` (`ActorComponent.ComponentTags` made) "held"))
  (return true))"""
END = f"""(fn `Received_NotifyEnd`
{FIND}
      (if (> (`KismetArrayLibrary.Array_Length` {HELD}) 1)
        (`KismetArrayLibrary.Array_Remove` {HELD} 0)
        (else
          (`KismetArrayLibrary.Array_Clear` {HELD})
          (`AudioComponent.FadeOut` :`self` c :`FadeOutDuration` (`self.FadeSeconds`) :`FadeVolumeLevel` 0.0)))))
  (return true))"""


def keep(asset):
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f'not saved: {asset.get_path_name()}')
    return asset


def new(name, folder, cls, factory):
    path = f'{FOLDER}/{folder}/{name}'
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, f'{FOLDER}/{folder}', cls, factory)


def sounds():
    """{sound: the asset the notifies play}"""
    far = new(f'SA_{NAME}', 'Audios', unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    how = far.get_editor_property('attenuation')
    how.set_editor_property('falloff_distance', FAR_CM)
    how.set_editor_property('attenuation_shape_extents', unreal.Vector(NEAR_CM, 0, 0))
    far.set_editor_property('attenuation', how)
    keep(far)
    tasks = []
    for f in BOOK['files']:
        task = unreal.AssetImportTask()
        for k, v in {'filename': str(Path(ROOT, CREATURE, 'Final/Audios', f)), 'destination_path': f'{FOLDER}/Audios', 'destination_name': f'SW_{NAME}_{Path(f).stem}'.replace('-', '_'),
                     'automated': True, 'replace_existing': True, 'save': True}.items():
            task.set_editor_property(k, v)
        tasks.append(task)
    TOOLS.import_asset_tasks(tasks)
    waves, out = {}, {}
    for f, r in BOOK['files'].items():
        wave = unreal.load_asset(f"{FOLDER}/Audios/{f'SW_{NAME}_{Path(f).stem}'.replace('-', '_')}")
        if wave is None:
            raise RuntimeError(f'{f} did not come in')
        wave.set_editor_property('looping', r['loop'])
        wave.set_editor_property('attenuation_settings', far)
        waves.setdefault(r['sound'], []).append(keep(wave))
        if abs(wave.get_editor_property('duration') - r['seconds']) > .02:
            report['failures'].append(f"{f}: {wave.get_editor_property('duration')} s in Unreal, {r['seconds']} s on disk")
    for sound, takes in waves.items():
        if len(takes) == 1:
            out[sound] = takes[0]
            continue
        path, names = f'{FOLDER}/Audios/SC_{NAME}_{sound}', {w.get_outermost().get_name() for w in takes}
        cue = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        if cue and names != {str(d) for d in AR.get_dependencies(path, unreal.AssetRegistryDependencyOptions()) if '/SW_' in str(d)}:      # another number of takes
            cue = None
            EAL.delete_asset(path)
            unreal.SystemLibrary.collect_garbage()
        if cue is None:
            factory = unreal.SoundCueFactoryNew()
            factory.set_editor_property('initial_sound_waves', takes)
            cue = TOOLS.create_asset(f'SC_{NAME}_{sound}', f'{FOLDER}/Audios', unreal.SoundCue, factory)
        if cue is None:
            raise RuntimeError(f'{path} could not be made again in the session that deleted it: run once more')
        cue.set_editor_property('attenuation_settings', far)
        out[sound] = keep(cue)
    report['sounds'] = {s: len(t) for s, t in waves.items()}
    return out


def loop_state():
    """The class of ANS_LoopSound."""
    factory = unreal.BlueprintFactory()
    factory.set_editor_property('parent_class', unreal.AnimNotifyState)
    bp, tools = new('ANS_LoopSound', 'Blueprints', unreal.Blueprint, factory), unreal.BlueprintToolset
    lib = unreal.BlueprintEditorLibrary
    have = {str(n) for n in lib.list_member_variable_names(bp)}
    if 'Sound' not in have:
        tools.add_object_variable(bp, 'Sound', unreal.SoundBase)
    if 'FadeSeconds' not in have:
        lib.add_member_variable(bp, 'FadeSeconds', lib.get_basic_type_by_name('real'))
    for var in 'Sound', 'FadeSeconds':
        lib.set_blueprint_variable_instance_editable(bp, var, True)
    write = lambda text, scope: unreal.get_default_object(unreal.BlueprintDslToolset).call_method('Write', args=(bp.get_path_name(), text, scope))
    for scope, text in (('Received_NotifyBegin', BEGIN), ('Received_NotifyEnd', END)):
        tools.add_function_graph(bp, scope, None)
        report.setdefault('blueprint_warnings', []).extend(map(str, write(text, scope).warnings))
    report['blueprint_messages'] = list(map(str, tools.compile_blueprint(bp)))
    unreal.get_default_object(bp.generated_class()).set_editor_property('FadeSeconds', .35)
    tools.compile_blueprint(bp)
    keep(bp)
    return bp.generated_class()


def attach(made, state):
    """The notifies of every clip, read back from the sequence."""
    report['clips'] = {}
    for clip, cues in CUES.items():
        seq = unreal.load_asset(f'{FOLDER}/Animations/A_{NAME}_{clip}')
        length = seq.get_play_length()
        for track in 'Sounds', 'Loop', 'Loop 2':      # two states at the same second on one track: the later takes the place of the first
            if LIB.is_valid_anim_notify_track_name(seq, track):
                LIB.remove_animation_notify_events_by_track(seq, track)
            elif track != 'Loop 2' or sum(loop for *_, loop in cues) > 1:
                LIB.add_animation_notify_track(seq, track)
        tracks = iter(('Loop', 'Loop 2'))
        for sound, second, loop in cues:
            if loop:
                n = LIB.add_animation_notify_state_event(seq, next(tracks), 0.0, length, state)
                n.set_editor_property('Sound', made[sound])
            else:
                n = LIB.add_animation_notify_event(seq, 'Sounds', min(second, length - .001), unreal.AnimNotify_PlaySound)
                n.set_editor_property('sound', made[sound])
                n.set_editor_property('follow', True)
        keep(seq)
        got = [str(n.get_editor_property('sound').get_name()) for t in ('Sounds', 'Loop', 'Loop 2') if LIB.is_valid_anim_notify_track_name(seq, t) for e in LIB.get_animation_notify_events_for_track(seq, t)
               for n in [e.get_editor_property('notify') or e.get_editor_property('notify_state_class')]]
        want = [made[s].get_name() for s, _, loop in cues if not loop] + [made[s].get_name() for s, _, loop in cues if loop]
        report['clips'][clip] = got
        if sorted(got) != sorted(want):
            report['failures'].append(f'{clip}: {got} on the sequence, {want} asked')
    for path in EAL.list_assets(f'{FOLDER}/Animations', recursive=False):
        asset = unreal.load_asset(path) if path.rsplit('/', 1)[1].startswith('BS_') else None
        if asset:
            asset.set_editor_property('notify_trigger_mode', unreal.NotifyTriggerMode.HIGHEST_WEIGHTED_ANIMATION)
            report.setdefault('blend_spaces', []).append(keep(asset).get_name())


async def listen():
    """The clips one after another on one body, and the sounds on it at every moment."""
    game, level, actors = (unreal.get_editor_subsystem(s) for s in (unreal.UnrealEditorSubsystem, unreal.LevelEditorSubsystem, unreal.EditorActorSubsystem))
    level.load_level('/Engine/Maps/Templates/Template_Default')
    await asyncio.sleep(2)
    actor = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), False)      # a transient one is not taken into the simulation
    actor.set_editor_property('tags', ['LISTEN'])
    body = actor.skeletal_mesh_component
    body.set_skeletal_mesh_asset(unreal.load_asset(f'{FOLDER}/Meshes/SKM_{NAME}'))
    body.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    level.editor_play_simulate()
    try:
        for _ in range(120):
            await asyncio.sleep(.25)
            world = game.get_game_world()
            if world and unreal.GameplayStatics.get_all_actors_with_tag(world, 'LISTEN'):
                break
        body = unreal.GameplayStatics.get_all_actors_with_tag(world, 'LISTEN')[0].skeletal_mesh_component
        now, out = lambda: unreal.GameplayStatics.get_time_seconds(world), []
        for clip, seconds in LOOPS:
            body.play_animation(unreal.load_asset(f'{FOLDER}/Animations/A_{NAME}_{clip}'), clip in ('idle', 'walk'))
            end, seen, most = now() + seconds, {}, {}
            while now() < end:
                await asyncio.sleep(0)
                on = [c for c in body.get_owner().get_components_by_class(unreal.AudioComponent) if c.get_editor_property('sound') and c.is_playing()]
                names = [c.get_editor_property('sound').get_name().removeprefix(f'SW_{NAME}_').removeprefix(f'SC_{NAME}_') for c in on]
                for c, n in zip(on, names):
                    seen.setdefault(n, set()).add(c.get_name())
                for n in names:
                    most[n] = max(most.get(n, 0), names.count(n))
            out.append({'clip': clip, 'began_or_went_on': {n: len(c) for n, c in seen.items()}, 'at_once': most, 'at_the_end': sorted(names)})
        report['listen'] = out
        sounds_of = lambda clip: {s if len([1 for r in BOOK['files'].values() if r['sound'] == s]) > 1 else f'{s}_1' for s, *_ in CUES[clip]}
        for r in out:
            missing = sounds_of(r['clip']) - set(r['began_or_went_on'])
            if missing:
                report['failures'].append(f"{r['clip']}: silent: {sorted(missing)}")
            r['loops_doubled'] = [s for s, _, loop in CUES[r['clip']] if loop and r['began_or_went_on'].get(f'{s}_1', 0) > 1]
            left = [n for n in r['at_the_end'] if n.removesuffix('_1') in {q[0] for c in CUES.values() for q in c if q[2]} and n not in sounds_of(r['clip'])]
            if r['loops_doubled'] or left:
                report['failures'].append(f"{r['clip']}: begun twice {r['loops_doubled']}, still sounding {left}")
    finally:
        level.editor_request_end_play()
        await asyncio.sleep(1.5)
        actors.destroy_actor(actor)


async def main():
    try:
        await asyncio.sleep(3)
        made = sounds()
        attach(made, loop_state())
        await listen()
    except Exception:
        report['failures'].append(traceback.format_exc())
    Path(REPORT).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding='utf8', newline='\n')


loop = asyncio.new_event_loop()
task = loop.create_task(main())


def tick(_):
    loop.call_soon(loop.stop)
    loop.run_forever()
    if task.done():
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
