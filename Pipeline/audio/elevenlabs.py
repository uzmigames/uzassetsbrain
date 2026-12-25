"""Sound effects from ElevenLabs, made from a plan file.

  python Pipeline/audio/elevenlabs.py status                                      plan, credits used and left; costs nothing
  python Pipeline/audio/elevenlabs.py make PLAN.json --cost                       what the plan would still cost; sends nothing
  python Pipeline/audio/elevenlabs.py make PLAN.json [--only roar,bite] [--max-credits 500]
  python Pipeline/audio/elevenlabs.py measure FILE.wav [...]                      length, peak, loudness, silence at both ends

PLAN.json: out (folder from the repository, e.g. "Creatures/<Family>/<Name>/Audios"), format (wav_48000 by default), sounds: a list of
  name, text (the prompt, English), seconds (0.5 to 30), and optional takes (1), loop (false), influence (0.3; higher keeps closer to the text). Where each sound goes in the clips is in the same file: level.py
Files: <out>/takes/<name>-<take>.wav, always wav, also when the account only gives mp3. Every request is one line in <out>/requests.jsonl (text, settings, credits, sha256); a take
that is there with the same text and settings is not made again. A changed text replaces the take: the one before it stays as <name>-<take>.old<k>.wav, because it was paid.

The key is ELENVENLABS_API_KEY (spelled like that) in the environment or the root .env; it is never printed or saved. Nothing of the project goes out but the text of the sound:
write no creature or project name into it."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import soundfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.override.md').is_file())
API, MODEL = 'https://api.elevenlabs.io/v1', 'eleven_text_to_sound_v3'
KEYS = 'ELENVENLABS_API_KEY', 'ELEVENLABS_API_KEY'
CREDITS_PER_SECOND = 11                                            # charged on the Creator plan, 11 sounds of 2026-12-24 (the documentation says 40; every plan has its own rate)
AT_ONCE = 4                                                        # the plan allows 6 at the same time


def key():
    for name in KEYS:
        if os.environ.get(name):
            return os.environ[name].strip()
    env = ROOT / '.env'
    for line in env.read_text(encoding='utf-8').splitlines() if env.is_file() else []:
        name, _, value = line.partition('=')
        if name.strip() in KEYS and value.strip():
            return value.strip().strip('"').strip("'")
    raise SystemExit(f'no key: {KEYS[0]} is neither in the environment nor in the root .env')


def call(method, path, body=None, timeout=300):
    """(bytes, headers) of one request; an error of the service ends the program with its message, without the key."""
    request = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={'xi-api-key': key(), 'Content-Type': 'application/json', 'User-Agent': 'python-client/1'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            return r.read(), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        raise SystemExit(f'HTTP {e.code} {method} {path.partition("?")[0]}: {e.read().decode("utf-8", "replace")[:500]}') from None


def subscription():
    s = json.loads(call('GET', '/user/subscription')[0])
    return {'plan': s.get('tier'), 'status': s.get('status'), 'used': s.get('character_count'), 'limit': s.get('character_limit'),
            'left': (s.get('character_limit') or 0) - (s.get('character_count') or 0),
            'renews': time.strftime('%Y-%m-%d', time.localtime(s['next_character_count_reset_unix'])) if s.get('next_character_count_reset_unix') else None,
            'beyond_the_limit': s.get('max_credit_limit_extension')}


def measure(source):
    """Numbers of a sound: no program here can hear it, so they only show an empty, cut or clipped file."""
    x, rate = soundfile.read(source, always_2d=True)
    level = np.abs(x).max(axis=1) if len(x) else np.zeros(1)
    loud = np.flatnonzero(level > 10 ** (-50 / 20))
    db = lambda v: round(float(20 * np.log10(max(v, 1e-6))), 1)
    return {'seconds': round(len(x) / rate, 2), 'rate': rate, 'channels': x.shape[1], 'peak_db': db(level.max()), 'rms_db': db(np.sqrt((x ** 2).mean()) if len(x) else 0),
            'silent_start_s': round(float(loud[0]) / rate, 2) if len(loud) else None, 'silent_end_s': round((len(x) - 1 - float(loud[-1])) / rate, 2) if len(loud) else None}


def wanted(plan, only=None):
    """One request per take, checked before the first credit is spent."""
    names = [s['name'] for s in plan['sounds']]
    if len(set(names)) != len(names):
        raise SystemExit('two sounds of the plan have the same name')
    if only and set(only) - set(names):
        raise SystemExit(f'not in the plan: {sorted(set(only) - set(names))}')
    out = []
    for s in plan['sounds']:
        if only and s['name'] not in only:
            continue
        if not .5 <= s['seconds'] <= 30 or not 0 <= s.get('influence', .3) <= 1:
            raise SystemExit(f'{s["name"]}: seconds must be 0.5 to 30, influence 0 to 1')
        for take in range(1, s.get('takes', 1) + 1):
            ask = {'text': s['text'], 'duration_seconds': s['seconds'], 'loop': bool(s.get('loop')), 'prompt_influence': s.get('influence', .3), 'model_id': plan.get('model', MODEL)}
            out.append({'name': s['name'], 'take': take, 'format': plan.get('format', 'wav_48000'), 'ask': ask,
                        'id': hashlib.sha256(json.dumps([s['name'], take, ask], sort_keys=True).encode()).hexdigest()[:16]})
    return out


def records(out):
    f = out / 'requests.jsonl'
    return [json.loads(line) for line in f.read_text(encoding='utf-8').splitlines() if line.strip()] if f.is_file() else []


def missing(plan, only=None):
    out = ROOT / plan['out']
    last = {(r['name'], r['take']): r['id'] for r in records(out)}
    return [w for w in wanted(plan, only) if last.get((w['name'], w['take'])) != w['id'] or not (out / 'takes' / f'{w["name"]}-{w["take"]}.wav').is_file()]


def cost(todo):
    return round(sum(w['ask']['duration_seconds'] for w in todo) * CREDITS_PER_SECOND)


def make(plan, only=None, limit=500):
    out, todo = ROOT / plan['out'], missing(plan, only)
    if cost(todo) > limit:
        raise SystemExit(f'{len(todo)} sounds, about {cost(todo)} credits: more than the limit of {limit} (--max-credits)')
    (out / 'takes').mkdir(parents=True, exist_ok=True)
    failed = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        jobs = {pool.submit(call, 'POST', f'/sound-generation?output_format={w["format"]}', w['ask']): w for w in todo}
        for job in as_completed(jobs):                             # after each sound: what was paid is kept and written down also when another one fails
            try:
                keep(out, jobs[job], *job.result())
            except SystemExit as e:
                failed.append(f'{jobs[job]["name"]}-{jobs[job]["take"]}: {e}')
    if failed:
        raise SystemExit('\n'.join(failed))
    return len(todo)


def keep(out, w, raw, headers):
    if w['format'].startswith('pcm_'):
        x, rate = np.frombuffer(raw, '<i2') / 32768, int(w['format'].split('_')[1])
    else:
        x, rate = soundfile.read(io.BytesIO(raw), always_2d=True)
    target = out / 'takes' / f'{w["name"]}-{w["take"]}.wav'
    if target.is_file():
        target.rename(next(p for p in (target.with_suffix(f'.old{k}.wav') for k in range(1, 999)) if not p.exists()))
    soundfile.write(target, x, rate, subtype='PCM_16')
    spent = headers.get('character-cost')
    line = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), **w, 'file': target.relative_to(ROOT).as_posix(), 'credits': int(spent) if (spent or '').isdigit() else None,
            'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'measure': measure(target)}
    with open(out / 'requests.jsonl', 'a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(line, ensure_ascii=False) + '\n')
    print(target.name, '| credits', line['credits'], '|', json.dumps(line['measure']), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    sub.add_parser('status')
    m = sub.add_parser('make')
    m.add_argument('plan', type=Path)
    m.add_argument('--only', type=lambda t: t.split(','))
    m.add_argument('--cost', action='store_true')
    m.add_argument('--max-credits', type=int, default=500)
    sub.add_parser('measure').add_argument('files', nargs='+', type=Path)
    a = p.parse_args()
    if a.what == 'status':
        print(json.dumps(subscription(), indent=1))
    elif a.what == 'measure':
        for f in a.files:
            print(f.name, json.dumps(measure(f)))
    else:
        plan = json.loads(a.plan.read_text(encoding='utf-8'))
        if a.cost:
            todo = missing(plan, a.only)
            print(f'{len(todo)} sounds to make, about {cost(todo)} credits')
        else:
            print(make(plan, a.only, a.max_credits), 'made')


if __name__ == '__main__':
    sys.exit(main())
