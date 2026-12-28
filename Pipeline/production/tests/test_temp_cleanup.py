"""temp_cleanup keeps recent work, the files of open occurrences and, in a creature's Temp/, a week of text records; it
deletes the rest only with apply."""
import json
import os
import shutil
import sys
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import temp_cleanup  # noqa: E402

ROOT = temp_cleanup.ROOT


class TempCleanupCase(unittest.TestCase):
    def setUp(self):
        self.base = ROOT / '_tmp' / ('cleanup-' + uuid.uuid4().hex)
        self.creature = self.base / 'Creatures/Fam/Name'
        (self.creature / 'Docs').mkdir(parents=True)
        self.temp = self.creature / 'Temp'
        (self.temp / 'old').mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.base, True)
        old = time.time() - 3 * 24 * 3600
        self.files = {}
        for name, data in (('old/report.md', b'notes'), ('old/sweep.blend', b'x' * 4096),
                           ('old/huge.log', b'y' * (temp_cleanup.TEXT_LIMIT + 1)), ('open/candidate.png', b'png'),
                           ('open/same-set.png', b'png3'), ('old/render.png', b'png2')):
            path = self.temp / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            os.utime(path, (old, old))
            self.files[name] = path
        fresh = self.temp / 'fresh.glb'
        fresh.write_bytes(b'glb')
        self.files['fresh.glb'] = fresh
        rel = self.files['open/candidate.png'].relative_to(ROOT).as_posix()
        with (self.creature / 'Docs/occurrences.jsonl').open('w') as log:
            log.write(json.dumps({'utc': 'x', 'action': 'open', 'id': 'OCC-0001', 'piece': 'P', 'title': 't'}) + '\n')
            log.write(json.dumps({'utc': 'x', 'action': 'wip', 'id': 'OCC-0001',
                                  'files': [{'path': rel, 'sha256': '0'}]}) + '\n')

    def run_cleanup(self, apply):
        return temp_cleanup.run([self.creature], 24, apply, root=self.base)

    def test_dry_run_deletes_nothing_and_reports_the_plan(self):
        report = dict((r[0], r[1:]) for r in self.run_cleanup(False))
        count, freed, kept = report['Creatures/Fam/Name/Temp']
        self.assertEqual(count, 3)            # sweep.blend, huge.log, render.png
        self.assertEqual(kept, 2)             # the candidate and the map beside it
        self.assertTrue(all(p.exists() for p in self.files.values()))

    def test_apply_keeps_records_candidates_and_recent_work(self):
        self.run_cleanup(True)
        for name in ('old/report.md', 'open/candidate.png', 'open/same-set.png', 'fresh.glb'):
            self.assertTrue(self.files[name].exists(), name)
        for name in ('old/sweep.blend', 'old/huge.log', 'old/render.png'):
            self.assertFalse(self.files[name].exists(), name)

    def test_resolved_occurrence_no_longer_protects_its_candidate(self):
        with (self.creature / 'Docs/occurrences.jsonl').open('a') as log:
            log.write(json.dumps({'utc': 'x', 'action': 'resolve', 'id': 'OCC-0001', 'files': []}) + '\n')
        self.run_cleanup(True)
        self.assertFalse(self.files['open/candidate.png'].exists())

    def test_text_expires_in_a_day_in_tmp_and_in_a_week_in_a_creature(self):
        old, older = time.time() - 3 * 24 * 3600, time.time() - 8 * 24 * 3600
        scratch = self.base / '_tmp/agent/run.log'
        fresh = self.base / '_tmp/agent/now.log'
        scratch.parent.mkdir(parents=True)
        for path in (scratch, fresh):
            path.write_bytes(b'log')
        os.utime(scratch, (old, old))
        self.run_cleanup(True)
        self.assertFalse(scratch.exists())
        self.assertTrue(fresh.exists() and self.files['old/report.md'].exists())
        os.utime(self.files['old/report.md'], (older, older))
        self.run_cleanup(True)
        self.assertFalse(self.files['old/report.md'].exists())

    def test_expired_scratch_is_reported_only_when_it_is_worth_it(self):
        report = [('_tmp', 3, 10, 0), ('Creatures/F/N/Temp', 0, 0, 0)]
        with mock.patch.object(temp_cleanup, 'run', lambda *a, **k: report):
            self.assertIsNone(temp_cleanup.expired())
            report[0] = ('_tmp', temp_cleanup.REMIND_FILES, 10, 0)
            line = temp_cleanup.expired()
        self.assertIn('_tmp 50 files', line)
        self.assertNotIn('Creatures/F/N', line)

    def previews(self, names, age_hours, listed='{"key": "' + 'a' * 40 + '"}'):
        cache = self.base / temp_cleanup.CACHE
        (cache / 'glb/maps').mkdir(parents=True, exist_ok=True)
        (cache / 'catalog.json').write_text(listed)
        (cache / 'glb/last.json').write_text('{"x": {"glb": "glb/' + 'b' * 40 + '.glb"}}')
        (cache / 'glb/build.lock').write_text('')
        when, out = time.time() - age_hours * 3600, {}
        for name in names:
            out[name] = cache / name
            out[name].write_bytes(b'glb')
        for path in (*out.values(), cache / 'glb/build.lock', cache / 'glb/last.json', cache / 'catalog.json'):
            os.utime(path, (when, when))
        return out

    def test_previews_the_catalogue_no_longer_names_go_with_their_maps(self):
        a, b, c = 'a' * 40, 'b' * 40, 'c' * 40
        kept = [f'glb/{a}.glb', f'glb/{a}-LOD1.glb', f'glb/{b}.glb', f'glb/maps/{a}-12345678-ao.jpg']
        gone = [f'glb/{c}.glb', f'glb/{c}.json', f'glb/{c}-LOD1.glb', f'glb/maps/{c}-12345678-ao.jpg', 'catalog.4612.tmp']
        files = self.previews(kept + gone, 30)
        self.run_cleanup(False)
        self.assertTrue(all(f.exists() for f in files.values()))
        self.run_cleanup(True)
        self.assertEqual([n for n, f in files.items() if f.exists()], kept)
        for name in ('catalog.json', 'glb/last.json', 'glb/build.lock'):
            self.assertTrue((self.base / temp_cleanup.CACHE / name).exists(), name)

    def test_a_preview_that_only_a_live_set_names_stays(self):
        c, d = 'c' * 40, 'd' * 40
        files = self.previews([f'glb/{c}.glb', f'glb/{d}.glb'], 30)
        header = json.dumps({'models': [{'glb': f'{temp_cleanup.CACHE}/glb/{c}.glb'}]}).encode()
        one = self.base / temp_cleanup.CACHE / 'sets/Animals/Some Ox/01.uzset'
        one.parent.mkdir(parents=True)
        one.write_bytes(b'UZSET003' + len(header).to_bytes(4, 'little') + header + b'blocks')
        self.run_cleanup(True)
        self.assertEqual([f.exists() for f in files.values()], [True, False])
        files = self.previews([f'glb/{d}.glb'], 30)
        one.write_bytes(b'UZSET003' + (999).to_bytes(4, 'little') + b'{"mod')      # half written: nothing is judged
        self.run_cleanup(True)
        self.assertTrue(files[f'glb/{d}.glb'].exists())

    def test_a_fresh_preview_stays_and_without_a_readable_list_all_stay(self):
        fresh = self.previews([f'glb/{"c" * 40}.glb'], 1)
        self.run_cleanup(True)
        self.assertTrue(all(f.exists() for f in fresh.values()))
        for listed in ('{"half": ', '{}'):
            old = self.previews([f'glb/{"d" * 40}.glb'], 30, listed)
            if listed == '{}':
                (self.base / temp_cleanup.CACHE / 'glb/last.json').write_text('{}')
            self.run_cleanup(True)
            self.assertTrue(all(f.exists() for f in old.values()), listed)

    def test_one_creature_is_cleaned_without_the_shared_folders(self):
        old, scratch = time.time() - 3 * 24 * 3600, self.base / '_tmp/agent/run.log'
        scratch.parent.mkdir(parents=True)
        scratch.write_bytes(b'log')
        os.utime(scratch, (old, old))
        preview = self.previews([f'glb/{"c" * 40}.glb'], 30)[f'glb/{"c" * 40}.glb']
        report = temp_cleanup.run([self.creature], 24, True, root=self.base, shared=False)
        self.assertEqual([r[0] for r in report], [self.temp.relative_to(self.base).as_posix()])
        self.assertTrue(scratch.exists() and preview.exists())
        self.assertFalse(self.files['old/sweep.blend'].exists())

    def test_the_option_creature_leaves_the_shared_folders_out(self):
        with mock.patch.object(temp_cleanup, 'run', return_value=[]) as run, mock.patch('builtins.print'), \
                mock.patch.object(temp_cleanup.occurrences, 'creature_dir', return_value=self.creature):
            temp_cleanup.main(['--creature', str(self.creature)])
            temp_cleanup.main([])
        self.assertEqual([c.kwargs['shared'] for c in run.call_args_list], [False, True])

    def test_held_work_is_neither_deleted_nor_expired_and_is_named_with_its_size(self):
        self.assertIsNone(temp_cleanup.held([self.creature], self.base))
        for text, reason in (('# Paused by the owner\nmore', 'Paused by the owner'), ('', 'no reason written')):
            (self.temp / 'HOLD.md').write_text(text)
            old = time.time() - 30 * 24 * 3600
            os.utime(self.temp / 'HOLD.md', (old, old))
            self.assertEqual(self.run_cleanup(True), [])
            self.assertTrue(all(f.exists() for f in self.files.values()))
            line = temp_cleanup.held([self.creature], self.base)
            self.assertIn('Creatures/Fam/Name/Temp 0.0 GB (' + reason + ')', line)

    def test_empty_folders_are_removed_after_apply(self):
        self.files['old/report.md'].unlink()
        (self.creature / 'Docs/occurrences.jsonl').unlink()
        self.run_cleanup(True)
        self.assertFalse((self.temp / 'old').exists())
        self.assertTrue(self.temp.exists())

    def test_active_copied_files_and_empty_directories_survive(self):
        active = self.base / '_tmp/active'
        nested = active / 'empty/nested'
        nested.mkdir(parents=True)
        sibling = self.base / '_tmp/active-old'
        sibling.mkdir()
        old = time.time() - 3 * 24 * 3600
        paths = [active / 'runtime.dll', active / 'huge.log', sibling / 'discard.blend']
        for path in paths:
            path.write_bytes(b'x' * (temp_cleanup.TEXT_LIMIT + 1))
            os.utime(path, (old, old))
        roots = ['_tmp/active', active / 'empty']
        self.assertEqual(temp_cleanup.protection_roots(roots, self.base), (active.resolve(),))
        temp_cleanup.run([self.creature], 24, False, root=self.base, protect_roots=roots)
        self.assertTrue(all(p.exists() for p in paths))
        temp_cleanup.run([self.creature], 24, True, root=self.base, protect_roots=roots)
        self.assertTrue(paths[0].exists())
        self.assertTrue(paths[1].exists())
        self.assertTrue(nested.is_dir())
        self.assertFalse(paths[2].exists())
        self.assertFalse(self.files['old/sweep.blend'].exists())

    def test_invalid_protection_refuses_before_any_deletion(self):
        invalid = [self.base, self.base.parent, self.base / 'missing', self.files['old/report.md']]
        for path in invalid:
            with self.subTest(path=path):
                with self.assertRaises((OSError, ValueError)):
                    temp_cleanup.run([self.creature], 24, True, root=self.base,
                                     protect_roots=[self.temp, path])
                self.assertTrue(all(p.exists() for p in self.files.values()))

    def test_link_out_of_protected_subtree_is_not_followed_or_removed(self):
        active = self.base / '_tmp/active'
        active.mkdir(parents=True)
        target = self.base / 'outside-protected'
        target.mkdir()
        (target / 'empty').mkdir()
        payload = target / 'keep.dll'
        payload.write_bytes(b'active dependency')
        old = time.time() - 3 * 24 * 3600
        os.utime(payload, (old, old))
        link = active / 'external'
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if os.name != 'nt':
                raise
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        self.assertEqual(temp_cleanup.protected_file_count(active), 0)
        temp_cleanup.run([self.creature], 24, True, root=self.base, protect_roots=[active])
        self.assertTrue(link.is_dir())
        self.assertTrue(payload.exists())
        self.assertTrue((target / 'empty').is_dir())


if __name__ == '__main__':
    unittest.main()
