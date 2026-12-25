"""python -m unittest discover -s Pipeline/audio/tests      no request leaves the machine: the service is replaced."""
import io
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.override.md').is_file())
sys.path.insert(0, str(ROOT / 'Pipeline/audio'))
import elevenlabs as tool  # noqa: E402

OUT = '_tmp/test-elevenlabs'


def wav(seconds=1.0, rate=48000):
    f = io.BytesIO()
    soundfile.write(f, .5 * np.sin(np.arange(int(seconds * rate)) * .05), rate, format='WAV', subtype='PCM_16')
    return f.getvalue()


class Sounds(unittest.TestCase):
    def setUp(self):
        self.addCleanup(shutil.rmtree, ROOT / OUT, ignore_errors=True)
        shutil.rmtree(ROOT / OUT, ignore_errors=True)
        self.plan = {'out': OUT, 'sounds': [{'name': 'bite', 'text': 'jaws snap', 'seconds': 1, 'takes': 2}, {'name': 'breath', 'text': 'slow breath', 'seconds': 4, 'loop': True}]}
        self.sent = []

        def call(method, path, body=None, timeout=300):
            self.sent.append((path, body))
            return wav(body['duration_seconds']), {'character-cost': str(body['duration_seconds'] * 40)}
        patch = mock.patch.object(tool, 'call', call)
        patch.start()
        self.addCleanup(patch.stop)

    def test_every_take_is_made_once_and_written_down(self):
        self.assertEqual(tool.make(self.plan), 3)
        self.assertEqual(tool.make(self.plan), 0)
        self.assertEqual(len(self.sent), 3)
        lines = tool.records(ROOT / OUT)
        self.assertEqual(sorted((r['name'], r['take'], r['credits']) for r in lines), [('bite', 1, 40), ('bite', 2, 40), ('breath', 1, 160)])
        self.assertEqual(next(b for _, b in self.sent if b['loop']), {'text': 'slow breath', 'duration_seconds': 4, 'loop': True, 'prompt_influence': .3, 'model_id': tool.MODEL})

    def test_a_changed_text_keeps_the_paid_take(self):
        tool.make(self.plan, ['breath'])
        self.plan['sounds'][1]['text'] = 'slow wet breath'
        self.assertEqual(tool.make(self.plan, ['breath']), 1)
        self.assertEqual(sorted(p.name for p in (ROOT / OUT / 'takes').iterdir()), ['breath-1.old1.wav', 'breath-1.wav'])

    def test_the_limit_stops_before_anything_is_sent(self):
        self.assertEqual(tool.cost(tool.missing(self.plan)), 6 * tool.CREDITS_PER_SECOND)
        with self.assertRaises(SystemExit):
            tool.make(self.plan, limit=60)
        self.assertEqual(self.sent, [])

    def test_one_failure_does_not_lose_the_others(self):
        made = tool.call

        def call(method, path, body=None, timeout=300):
            if body['loop']:
                raise SystemExit('HTTP 500')
            return made(method, path, body)
        with mock.patch.object(tool, 'call', call), self.assertRaises(SystemExit):
            tool.make(self.plan)
        self.assertEqual(sorted((r['name'], r['take']) for r in tool.records(ROOT / OUT)), [('bite', 1), ('bite', 2)])
        self.assertEqual([w['name'] for w in tool.missing(self.plan)], ['breath'])

    def test_a_wrong_plan_sends_nothing(self):
        for wrong in ({'seconds': 31}, {'influence': 2}, {'name': 'breath'}):
            plan = json.loads(json.dumps(self.plan))
            plan['sounds'][0].update(wrong)
            with self.assertRaises(SystemExit):
                tool.make(plan)
        with self.assertRaises(SystemExit):
            tool.make(self.plan, ['roar'])
        self.assertEqual(self.sent, [])

    def test_measure_finds_silence(self):
        x = np.concatenate([np.zeros(24000), .5 * np.sin(np.arange(48000) * .05), np.zeros(12000)])
        f = io.BytesIO()
        soundfile.write(f, x, 48000, format='WAV')
        f.seek(0)
        m = tool.measure(f)
        self.assertEqual((m['seconds'], m['silent_start_s'], m['silent_end_s'], m['peak_db']), (1.75, .5, .25, -6.0))


if __name__ == '__main__':
    unittest.main()
