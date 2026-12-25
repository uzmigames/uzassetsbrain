"""The takes of elevenlabs.py made ready for the game: silence cut, one common loudness, and where each sound hits.

  python Pipeline/audio/level.py PLAN.json              level them and write where they go
  python Pipeline/audio/level.py PLAN.json --final      and put them into the creature's Final/Audios

Reads <out>/takes/<name>-<take>.wav, which stay as they came. Writes <out>/<name>-<take>.wav and <out>/sounds.json, which UzCatalog plays:
  files   per file: sound, seconds, hit_s (its loudest moment), gain_db, loop
  clips   per clip: a list of {sound, loop, takes: [{file, start}]}; start is the second of the clip at which the file begins, so that its loudest moment falls on the mark
A sound of the plan may have level_db (0): how much quieter or louder than the rest it is meant to be, a breath about -8;
and lowpass_hz: above it the sound is taken away softly (12 dB an octave), so that it is duller and heavier; one number beside "sounds" holds for all that name none.
Where the sounds go is in the plan too: timing (the clips.json of the creature), clips {clip: [cue]} and everywhere [cue], for all clips that have the mark. A cue is
{"sound": "bite", "mark": "contact"} (every mark whose name begins so), {"sound": "roar", "at": 1.1} (a second), {"sound": "sniff", "from": 1.2} (the file begins at that second, wherever its loudest moment is), or {"sound": "breath"} for a loop, from the first frame on.
Loudness is the loudest 0.4 s of the sound as the ear hears it at an ordinary volume (B curve: 100 Hz counts 6 dB less than 1 kHz, 50 Hz 12 dB less), brought to TARGET; the peak never passes PEAK:
a short hard crack that would keep the whole sound quiet is held down for its few milliseconds, by HELD dB at the most. A loop is not cut: its ends join.
The takes of a sound that is set on a mark or a second all have their loudest moment at the same place, with silence before the earlier ones: any engine may pick one at random."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import soundfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.override.md').is_file())
TARGET, PEAK, FLOOR = -18.0, -1.0, -45.0                           # dBFS; the floor counts from the peak of the sound
HELD = 9.0                                                         # dB


def muffled(x, rate, hz, loop=False):
    """Without what lies above hz; nothing moves in time, and the ends of a loop still join."""
    n = len(x) if loop else len(x) + rate // 10                    # a loop goes round by itself; the rest gets silence to ring out in
    f = np.fft.rfftfreq(n, 1 / rate)[:, None]
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) / np.sqrt(1 + (f / hz) ** 4), n, axis=0)[:len(x)]


def as_heard(x, rate):
    n = len(x) + rate // 10
    f = np.fft.rfftfreq(n, 1 / rate)[:, None]
    curve = 1.02 * 12194 ** 2 * f ** 3 / ((f ** 2 + 20.6 ** 2) * np.sqrt(f ** 2 + 158.5 ** 2) * (f ** 2 + 12194 ** 2))
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * curve, n, axis=0)[:len(x)]


def held(x, rate):
    """Nothing over PEAK: the volume dips smoothly round a crack, 5 ms before and after it, and the rest stays as it is."""
    top, width = 10 ** (PEAK / 20), int(.005 * rate) | 1
    dip = np.minimum(1, top / np.maximum(np.abs(x).max(axis=1), 1e-9))
    return x * uniform_filter1d(minimum_filter1d(dip, 2 * width + 1), width)[:, None]


def ready(x, rate, loop=False, level_db=0.0, lowpass_hz=None):
    """(sound, gain in dB, second of the loudest moment)"""
    came = x                                                       # a blow is where it was, also when its sharp part is taken away
    if lowpass_hz:
        x = muffled(x, rate, lowpass_hz, loop)
    level = np.abs(x).max(axis=1)
    if not level.max():
        raise SystemExit('the sound is empty')
    if not loop:
        heard = np.flatnonzero(level > level.max() * 10 ** (FLOOR / 20))
        part = slice(max(0, heard[0] - int(.005 * rate)), heard[-1] + int(.03 * rate))
        x, came = x[part].copy(), came[part]
        fade = min(len(x), int(.02 * rate))
        x[-fade:] *= np.linspace(1, 0, fade)[:, None]

    def mean(x, seconds):                                          # over the whole window also when the sound is shorter: a click is not as loud as a roar of the same height
        power = np.concatenate([[0], np.cumsum((x ** 2).mean(axis=1))])
        n = min(len(x), int(seconds * rate))
        return (power[n:] - power[:-n]) / (seconds * rate)
    most, gain = PEAK + (0 if loop else HELD) - 20 * np.log10(np.abs(x).max()), 0.0
    for _ in range(6):                                             # the loudness counts as it is after the crack was held down
        y = x * 10 ** (gain / 20)
        y = y if loop else held(y, rate)
        gain = min(gain + TARGET + level_db - 10 * np.log10(mean(as_heard(y, rate), .4).max()), most)
    y = x * 10 ** (gain / 20)
    return y if loop else held(y, rate), round(float(gain), 1), round(int(mean(came, .01).argmax()) / rate + .005, 3)


def aligned(takes, rate):
    """[(sound, hit)]: silence before the takes that hit earlier than the last one."""
    last = max(hit for _, hit in takes)
    return [(np.concatenate([np.zeros((round((last - hit) * rate), x.shape[1])), x]), last) for x, hit in takes]


def cues(plan, files):
    """{clip: [{sound, loop, takes}]}: the plan's cues on the marks of the clips."""
    if 'timing' not in plan:
        return {}
    clips = {c['name']: c for c in json.loads((ROOT / plan['timing']).read_text(encoding='utf-8'))['clips']}
    known = {s['name'] for s in plan['sounds']}
    wrong = sorted(set(plan.get('clips', {})) - set(clips)) + sorted({q['sound'] for q in [*plan.get('everywhere', []), *(q for l in plan.get('clips', {}).values() for q in l)]} - known)
    if wrong:
        raise SystemExit(f'the plan names what does not exist: {wrong}')
    out = {}
    for name, clip in clips.items():
        length = clip['frames'] / clip['fps']
        for q in [*plan.get('everywhere', []), *plan.get('clips', {}).get(name, [])]:
            takes = {f: r for f, r in files.items() if r['sound'] == q['sound']}
            if not takes:                                          # planned, not made yet
                continue
            loop = next(iter(takes.values()))['loop']
            hits = [0] if loop else [q['from']] if 'from' in q else [q['at']] if 'at' in q else [m['frame'] / clip['fps'] for m in clip.get('markers') or [] if m['name'].startswith(q['mark'])]
            for hit in hits:
                begin = lambda r: 0.0 if loop else hit if 'from' in q else hit - r['hit_s']
                starts = {f: begin(r) + (length if begin(r) < 0 and clip.get('loop') else 0) for f, r in takes.items()}      # before the first frame: at the end of the round before
                out.setdefault(name, []).append({'sound': q['sound'], 'loop': loop, 'takes': [{'file': f, 'start': round(max(0.0, t), 3)} for f, t in starts.items()]})
    return out


def deliver(out):
    """What sounds.json names, into Final/Audios beside the folder of the sounds; what is there and no longer named goes."""
    final = out.parent / 'Final/Audios'
    final.mkdir(parents=True, exist_ok=True)
    names = {*json.loads((out / 'sounds.json').read_text(encoding='utf-8'))['files'], 'sounds.json'}
    for f in final.iterdir():
        if f.name not in names:
            f.unlink()
    for name in names:
        shutil.copy2(out / name, final / name)
    print(len(names), 'files in', final)


def main(plan_file, *more):
    plan = json.loads(Path(plan_file).read_text(encoding='utf-8'))
    out, files = ROOT / plan['out'], {}
    begun = {q['sound'] for q in [*plan.get('everywhere', []), *(q for l in plan.get('clips', {}).values() for q in l)] if 'from' in q}      # these begin with their file
    for s in plan['sounds']:
        made = {}
        for take in range(1, s.get('takes', 1) + 1):
            name = f'{s["name"]}-{take}.wav'
            if not (out / 'takes' / name).is_file():
                print('not made yet:', name)
                continue
            x, rate = soundfile.read(out / 'takes' / name, always_2d=True)
            made[name] = rate, *ready(x, rate, bool(s.get('loop')), s.get('level_db', 0), s.get('lowpass_hz', plan.get('lowpass_hz')))
        if made and not s.get('loop') and s['name'] not in begun:
            rate = next(iter(made.values()))[0]
            same = aligned([(y, hit) for _, y, _, hit in made.values()], rate)
            made = {name: (rate, y, m[2], hit) for (name, m), (y, hit) in zip(made.items(), same)}
        for name, (rate, y, gain, hit) in made.items():
            soundfile.write(out / name, y, rate, subtype='PCM_16')
            files[name] = {'sound': s['name'], 'seconds': round(len(y) / rate, 3), 'hit_s': hit, 'gain_db': gain, 'loop': bool(s.get('loop'))}
            print(name, files[name]['seconds'], 's | hit', hit, '| gain', gain)
    (out / 'sounds.json').write_text(json.dumps({'files': files, 'clips': cues(plan, files)}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    if '--final' in more:
        deliver(out)


if __name__ == '__main__':
    main(*sys.argv[1:])
