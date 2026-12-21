#!/usr/bin/env python3
"""Unit tests for rec: storage limits, frame choice, index, lookup. Only temp folders the tests create."""
import atexit, json, os, re, shutil, sys, tempfile, time, unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rec  # noqa: E402

rec.CACHE = Path(tempfile.mkdtemp(prefix='rec-test-cache-'))   # the pipeline lock lives here, never in ~/.cache
atexit.register(shutil.rmtree, rec.CACHE, True)

GB = 1e9


def make(root, rid, size=1000, state='processed', pinned=False, used_days_ago=1, part=False):
    d = rec.rec_dir(root, rid)
    d.mkdir(parents=True)
    used = time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime(time.time() - used_days_ago * 86400))
    rec.write_json(d / 'meta.json', {'id': rid, 'state': state, 'pinned': pinned, 'processed': used})
    (d / ('video.part.mp4' if part else 'video.mp4')).write_bytes(b'x' * size)
    (d / 'note.md').write_text(f'# Recording {rid}\n\n- Video: somewhere\n')
    return d


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cleanup(self, free=100.0, **limits):
        return rec.cleanup(self.root, limits={**rec.LIMITS, **limits}, free=lambda p: free)

    def test_size_cap_drops_least_recently_used_first_and_keeps_notes(self):
        old = make(self.root, '20261101-000000-a', size=600, used_days_ago=5)
        new = make(self.root, '20261102-000000-b', size=600, used_days_ago=1)
        gone = self.run_cleanup(video_gb=1000 / GB)
        self.assertEqual([g[0] for g in gone], ['20261101-000000-a'])
        self.assertFalse((old / 'video.mp4').exists())
        self.assertTrue((old / 'note.md').exists())
        self.assertIn('Video: deleted', (old / 'note.md').read_text())
        self.assertTrue((new / 'video.mp4').exists())
        self.assertIn('video_deleted', json.loads((old / 'meta.json').read_text()))

    def test_pinned_video_is_never_deleted(self):
        p = make(self.root, '20261101-000000-a', size=5000, pinned=True, used_days_ago=90)
        self.assertEqual(self.run_cleanup(video_gb=1 / GB, free=0.0), [])
        self.assertTrue((p / 'video.mp4').exists())

    def test_age_limit(self):
        make(self.root, '20261001-000000-a', used_days_ago=31)
        make(self.root, '20261101-000000-b', used_days_ago=2)
        self.assertEqual([g[0] for g in self.run_cleanup()], ['20261001-000000-a'])

    def test_free_space_floor_deletes_until_satisfied_by_caller(self):
        make(self.root, '20261101-000000-a')
        make(self.root, '20261102-000000-b')
        self.assertEqual(len(self.run_cleanup(free=1.0)), 2)

    def test_video_being_recorded_or_not_yet_processed_is_kept(self):
        make(self.root, '20261101-000000-a', state='saved', used_days_ago=90)
        make(self.root, '20261102-000000-b', state='recording', used_days_ago=90)
        self.assertEqual(self.run_cleanup(free=0.0), [])

    def test_stale_part_file_goes_but_live_one_stays(self):
        d = make(self.root, '20261101-000000-a', part=True)
        os.utime(d / 'video.part.mp4', (time.time() - 2 * 86400,) * 2)
        live = make(self.root, '20261102-000000-b', part=True)
        os.utime(live / 'video.part.mp4', (time.time() - 2 * 86400,) * 2)
        rec.write_json(self.root / 'control' / 'state.json', {'state': 'recording', 'id': '20261102-000000-b'})
        self.assertEqual([g[0] for g in self.run_cleanup()], ['20261101-000000-a'])
        self.assertTrue((live / 'video.part.mp4').exists())

    def test_dry_run_deletes_nothing(self):
        d = make(self.root, '20261001-000000-a', used_days_ago=60)
        self.assertEqual(len(rec.cleanup(self.root, dry=True, free=lambda p: 100.0)), 1)
        self.assertTrue((d / 'video.mp4').exists())


class ReviewFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_floor_deletes_only_the_shortfall_and_keeps_recent(self):  # review H5
        a = make(self.root, '20261101-000000-a', size=int(0.6e9), used_days_ago=5)
        b = make(self.root, '20261102-000000-b', size=int(0.6e9), used_days_ago=3)
        new = make(self.root, '20261103-000000-c', size=int(0.6e9), used_days_ago=0.1)
        gone = rec.cleanup(self.root, limits=rec.LIMITS, free=lambda p: 11.5)
        self.assertEqual([g[0] for g in gone], ['20261101-000000-a'])
        self.assertTrue((b / 'video.mp4').exists() and (new / 'video.mp4').exists())
        self.assertEqual(rec.cleanup(self.root, limits=rec.LIMITS, free=lambda p: 1.0, dry=True)[-1][0], '20261102-000000-b')

    def test_pin_set_while_processing_is_kept(self):  # review M1
        d = make(self.root, '20261101-000000-a', state='saved')
        saved = {k: getattr(rec, k) for k in ('probe', 'step_transcript', 'step_frames', 'step_summary', 'deliver', 'cleanup')}
        try:
            rec.probe = lambda v: {'duration': 5.0, 'audio': False, 'size': '10x10'}
            rec.step_transcript = lambda d_, m, i: m.update(transcript={'by': None, 'segments': [], 'why': 'x'})
            rec.step_frames = lambda d_, m, i: m.update(frames=[])
            def summary(d_, m, i):   # the user pins it while the summary runs
                disk = rec.read_json(d_ / 'meta.json'); disk['pinned'] = True; rec.write_json(d_ / 'meta.json', disk)
                m['summary'] = {'by': 'test', 'text': '## Summary\nok'}
            rec.step_summary = summary
            rec.deliver = lambda m, d_: None
            rec.cleanup = lambda r: []
            rec.process(self.root, '20261101-000000-a')
        finally:
            for k, v in saved.items():
                setattr(rec, k, v)
        self.assertTrue(json.loads((d / 'meta.json').read_text())['pinned'])

    def test_failing_recording_does_not_block_the_rest(self):  # review M5
        make(self.root, '20261101-000000-a', state='saved')
        make(self.root, '20261102-000000-b', state='saved')
        (self.root / 'jobs').mkdir()
        for i in ('20261101-000000-a', '20261102-000000-b'):
            (self.root / 'jobs' / f'{i}.json').write_text('{}')
        done = []
        old = rec.process
        def fake(r, rid):
            if rid.endswith('-a'):
                raise RuntimeError('boom')
            done.append(rid)
        rec.process = fake
        os.environ['REC_ROOT'] = str(self.root)
        try:
            rec.cmd_process(type('A', (), {'pending': True, 'id': None})())
        finally:
            rec.process = old
            del os.environ['REC_ROOT']
        self.assertEqual(done, ['20261102-000000-b'])
        meta = json.loads((rec.rec_dir(self.root, '20261101-000000-a') / 'meta.json').read_text())
        self.assertEqual((meta['state'], meta['attempts']), ('partial', 1))


class RoundTwo(unittest.TestCase):
    def test_partial_that_keeps_failing_counts_attempts(self):  # round 2 F6
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            d = make(root, '20261101-000000-a', state='partial')
            (root / 'jobs').mkdir()
            (root / 'jobs' / '20261101-000000-a.json').write_text('{}')
            old = rec.process
            rec.process = lambda r, rid: (_ for _ in ()).throw(TimeoutError('claude'))
            os.environ['REC_ROOT'] = str(root)
            try:
                for _ in range(2):
                    rec.cmd_process(type('A', (), {'pending': True, 'id': None})())
            finally:
                rec.process = old
                del os.environ['REC_ROOT']
            self.assertEqual(json.loads((d / 'meta.json').read_text())['attempts'], 2)


class FramesCap(unittest.TestCase):
    def test_oldest_unpinned_keep_three_frames_and_notes_lose_only_those_lines(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            old = make(r, '20261101-000000-a'); new = make(r, '20261102-000000-b'); pin = make(r, '20261031-000000-p', pinned=True)
            for d in (old, new, pin):
                (d / 'frames').mkdir()
                names = [f'00-0{i}.jpg' for i in range(6)]
                for n in names:
                    (d / 'frames' / n).write_bytes(b'x' * 1000)
                meta = json.loads((d / 'meta.json').read_text()); meta['frames'] = [{'t': i, 'file': f'frames/{n}'} for i, n in enumerate(names)]
                (d / 'meta.json').write_text(json.dumps(meta))
                (d / 'note.md').write_text('# n\n' + ''.join(f'- [00:0{i}] {d}/frames/{n}\n' for i, n in enumerate(names)))
            gone = rec.thin_frames(r, {**rec.LIMITS, 'frames_gb': 15000 / 1e9})
            self.assertEqual({g[0] for g in gone}, {'20261101-000000-a'})
            self.assertEqual(len(list((old / 'frames').glob('*.jpg'))), 3)
            self.assertEqual(len(list((pin / 'frames').glob('*.jpg'))), 6)
            self.assertEqual(len(json.loads((old / 'meta.json').read_text())['frames']), 3)
            self.assertEqual((old / 'note.md').read_text().count('frames/'), 3)


class Frames(unittest.TestCase):
    def test_start_speech_and_merge(self):
        self.assertEqual(rec.frame_times(18.9, [], [0, 2.4, 5.1, 9.0]), [0.5, 2.9, 5.6, 9.5])

    def test_every_30_s_without_speech_or_scenes(self):
        self.assertEqual(rec.frame_times(95, [], []), [0.5, 30.0, 60.0, 90.0])

    def test_cap_keeps_ends(self):
        t = rec.frame_times(3600, list(range(0, 3600, 7)), [])
        self.assertEqual(len(t), rec.MAX_FRAMES)
        self.assertLess(t[0], 1)
        self.assertGreater(t[-1], 3500)

    def test_never_past_end(self):
        self.assertLessEqual(max(rec.frame_times(3.0, [2.9], [2.95])), 3.0)


class Index(unittest.TestCase):
    def test_replace_by_id_and_resolve(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            rec.update_index(r, {'id': '20261101-000000-a', 'state': 'saved'})
            rec.update_index(r, {'id': '20261101-000000-a', 'state': 'processed'})
            rec.update_index(r, {'id': '20261102-000000-b', 'state': 'processed'})
            rows = rec.load_index(r)
            self.assertEqual([(x['id'], x['state']) for x in rows], [('20261101-000000-a', 'processed'), ('20261102-000000-b', 'processed')])
            make(r, '20261102-000000-b')
            make(r, '20261101-000000-a')
            self.assertEqual(rec.resolve(r, 'latest'), '20261102-000000-b')
            self.assertEqual(rec.resolve(r, '20261101'), '20261101-000000-a')


def make_new(root, rid, agent='dune', layout='agents', **kw):
    """A recording in the per-agent layout (agents/<agent>/YYYY-MM/<id>) or saved/<agent>/<id>."""
    d = root / layout / agent / (f'{rid[:4]}-{rid[4:6]}' if layout == 'agents' else '') / rid
    d.mkdir(parents=True)
    return make_into(d, rid, **kw)


def make_into(d, rid, size=1000, state='processed', pinned=False, used_days_ago=1, saved=False, agent=None):
    used = time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime(time.time() - used_days_ago * 86400))
    meta = {'id': rid, 'state': state, 'pinned': pinned, 'processed': used, 'by': 'user', 'target': 'Dune v1.0',
            'started': used, 'agent': agent or {'name': 'Dune', 'version': 'v1.0'}}
    if saved:
        meta['saved'] = True
    rec.write_json(d / 'meta.json', meta)
    (d / 'video.mp4').write_bytes(b'x' * size)
    (d / 'frames').mkdir()
    names = [f'00-0{i}.jpg' for i in range(6)]
    for n in names:
        (d / 'frames' / n).write_bytes(b'x' * 1000)
    meta['frames'] = [{'t': i, 'file': f'frames/{n}'} for i, n in enumerate(names)]
    rec.write_json(d / 'meta.json', meta)
    (d / 'note.md').write_text(f'# Recording {rid}\n\n- Video: {rec.wsl_to_win(d / "video.mp4")} ({d / "video.mp4"})\n\n## Key frames\n'
                               + ''.join(f'- [00:0{i}] {d / "frames" / n}\n' for i, n in enumerate(names)), encoding='utf-8')
    return d


def note_paths(text):
    """Every absolute path in a note, as WSL paths."""
    out = [rec.win_to_wsl(m) for m in re.findall(r'[A-Za-z]:\\[^\s()]+', text)]
    return out + [Path(m) for m in re.findall(r'(?<![\w:\\])(/[^\s()]+)', text)]


def scratch_root():
    """A temp root on the Windows drive when there is one (the real rename and both path forms), else /tmp."""
    base = Path('/mnt/c/Users/demch/AppData/Local/Temp')
    return tempfile.TemporaryDirectory(prefix='rec-test-', dir=base if base.is_dir() else None)


class Layout(unittest.TestCase):
    def test_old_new_and_saved_layouts_resolve_and_list(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            old = make(r, '20261101-000000-a')
            new = make_new(r, '20261216-100000-b')
            sav = make_new(r, '20261215-100000-c', layout='saved')
            self.assertEqual(rec.all_ids(r), ['20261216-100000-b', '20261215-100000-c', '20261101-000000-a'])
            self.assertEqual([rec.rec_dir(r, i) for i in rec.all_ids(r)], [new, sav, old])
            self.assertEqual(rec.resolve(r, 'latest'), '20261216-100000-b')
            self.assertEqual(rec.rec_dir(r, '20261216-999999-z'), r / '2026-12' / '20261216-999999-z')

    def test_slug_matches_core_js_and_agent_names(self):
        self.assertEqual(rec.slug('../..'), 'unassigned')
        self.assertEqual(rec.slug('a/b\\c:d'), 'a-b-c-d')
        self.assertEqual(rec.slug('CON'), 'con-agent')
        self.assertEqual(rec.slug('x' * 39 + '-y'), 'x' * 39)
        self.assertEqual(rec.agent_name({'by': 'user', 'target': 'Dune v1.0'}), 'Dune')
        self.assertEqual(rec.agent_name({'by': 'Mica v1.0', 'target': 'Dune v1.0'}), 'Mica')
        self.assertEqual(rec.agent_name({'agent': {'name': 'Gully', 'version': None}, 'by': 'x'}), 'Gully')
        self.assertIsNone(rec.agent_name({'by': 'user'}))

    def test_index_row_has_agent_dir_saved_title(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            d = make_new(r, '20261216-100000-b')
            meta = {**json.loads((d / 'meta.json').read_text()), 'saved': True, 'title': 'login bug'}
            row = rec.index_line(meta, {'duration': 5.0}, r, d)
            self.assertEqual((row['agent'], row['dir'], row['saved'], row['title']),
                             ('Dune', 'agents/dune/2026-12/20261216-100000-b', True, 'login bug'))


class ListFor(unittest.TestCase):
    def test_for_is_the_whole_agent_name_any_case_version_ignored(self):
        row = {'id': 'x', 'agent': 'Dune', 'by': 'Dune v1.0', 'target': 'Dune v1.0'}
        hill = {'id': 'y', 'agent': 'Dunehill', 'by': 'Dunehill v2', 'target': 'Dunehill v2'}
        old = {'id': 'z', 'by': 'user', 'target': 'Dune v1.0'}   # an index row from before agents were stored
        for name in ('Dune', 'dune', 'DUNE v1.1'):
            self.assertTrue(rec.for_matches(row, name))
            self.assertTrue(rec.for_matches(old, name))
            self.assertFalse(rec.for_matches(hill, name))
        self.assertFalse(rec.for_matches(row, 'Dun'))

    def test_list_command_output(self):
        import contextlib, io
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            for rid, ag in (('20261216-100000-a', 'Dune'), ('20261216-100001-b', 'Dunehill')):
                rec.update_index(r, {'id': rid, 'agent': ag, 'by': ag, 'target': ag, 'state': 'processed', 'video': True,
                                     'started': '2026-12-16T10:00:00+00:00', 'summary': ag})
            os.environ['REC_ROOT'] = str(r)
            out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out):
                    rec.main(['list', '--for', 'Dune'])
            finally:
                del os.environ['REC_ROOT']
            self.assertIn('20261216-100000-a', out.getvalue())
            self.assertNotIn('20261216-100001-b', out.getvalue())


class Save(unittest.TestCase):
    def setUp(self):
        self.tmp = scratch_root()
        self.root = Path(self.tmp.name)
        self.delivered = []
        self.old_deliver = rec.deliver
        rec.deliver = lambda meta, d, saved=False: self.delivered.append((d, saved))   # never a real pin

    def tearDown(self):
        rec.deliver = self.old_deliver
        self.tmp.cleanup()

    def test_save_moves_and_every_note_path_exists(self):
        rid = '20261216-100000-dune-v1-0'
        d = make_new(self.root, rid)
        m = json.loads((d / 'meta.json').read_text()); m['delivered_to'] = 'Dune v1.0'; rec.write_json(d / 'meta.json', m)
        rec.update_index(self.root, rec.index_line(m, {'duration': 5.0}, self.root, d))
        dest, how = rec.save(self.root, rid, title='login bug')
        self.assertEqual((dest, how), (self.root / 'saved' / 'dune' / rec.saved_name(rid, 'login bug'), 'moved'))
        self.assertEqual(dest.name, '2026-12-16_login-bug__20261216-100000-dune-v1-0')
        self.assertFalse(d.exists())
        self.assertEqual(rec.rec_dir(self.root, rid), dest)
        text = (dest / 'note.md').read_text(encoding='utf-8')
        paths = note_paths(text)
        self.assertGreaterEqual(len(paths), 8)   # video twice (Windows and WSL form) + 6 frames
        for p in paths:
            self.assertTrue(p.exists(), f'{p} in note.md does not exist')
        meta = json.loads((dest / 'meta.json').read_text())
        self.assertTrue(meta['saved'] and meta['saved_at'] and meta['title'] == 'login bug')
        row = [x for x in rec.load_index(self.root) if x['id'] == rid][0]
        self.assertEqual((row['saved'], row['dir'], row['title'], row['agent']), (True, f'saved/dune/2026-12-16_login-bug__{rid}', 'login bug', 'Dune'))
        self.assertEqual(self.delivered, [(dest, True)])
        self.assertEqual(rec.save(self.root, rid)[1], 'already saved')

    def test_rename_refused_marks_saved_in_place(self):
        rid = '20261216-100000-x'
        d = make_new(self.root, rid, used_days_ago=40)
        def refuse(a, b):
            raise PermissionError(13, 'Permission denied')
        dest, how = rec.save(self.root, rid, rename=refuse)
        self.assertEqual(dest, d)
        self.assertTrue(how.startswith('kept in place'))
        meta = json.loads((d / 'meta.json').read_text())
        self.assertTrue(meta['saved'] and meta['saved_in_place'])
        self.assertEqual(rec.cleanup(self.root, limits={**rec.LIMITS, 'video_gb': 0}, free=lambda p: 0.0), [])
        self.assertTrue((d / 'video.mp4').exists())

    def test_refused_while_recording_or_halo(self):
        rid = '20261216-100000-x'
        make_new(self.root, rid)
        rec.write_json(self.root / 'control' / 'state.json', {'state': 'recording', 'id': rid})
        with self.assertRaises(SystemExit):
            rec.save(self.root, rid)
        rec.write_json(self.root / 'control' / 'state.json', {'state': 'idle'})
        rec.write_json(self.root / 'jobs' / f'{rid}.json', {'id': rid, 'wait': 'halo'})
        with self.assertRaises(SystemExit):
            rec.save(self.root, rid)
        self.assertFalse((self.root / 'saved').exists())


class SavedSurvives(unittest.TestCase):
    def test_saved_40_days_old_over_cap_under_floor_survives_cleanup_and_thinning(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            sav = make_new(r, '20261101-000000-s', layout='saved', size=5000, used_days_ago=40)
            inplace = make_new(r, '20261102-000000-i', size=5000, used_days_ago=40, saved=True)
            plain = make_new(r, '20261103-000000-p', size=5000, used_days_ago=40)
            gone = rec.cleanup(r, limits={**rec.LIMITS, 'video_gb': 1 / GB, 'frames_gb': 1 / GB, 'keep_days': 1e9}, free=lambda p: 0.0)
            self.assertEqual({g[0] for g in gone}, {'20261103-000000-p'})
            for d in (sav, inplace):
                self.assertTrue((d / 'video.mp4').exists())
                self.assertEqual(len(list((d / 'frames').glob('*.jpg'))), 6)
            self.assertFalse((plain / 'video.mp4').exists())
            self.assertEqual(len(list((plain / 'frames').glob('*.jpg'))), 3)
            for rid in ('20261101-000000-s', '20261102-000000-i', '20261103-000000-p'):
                self.assertTrue((rec.rec_dir(r, rec.resolve(r, rid)) / 'note.md').exists())

    def test_unsaved_recordings_go_whole_after_keep_days_saved_and_pinned_stay(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            old = make_new(r, '20261101-000000-o', size=500)
            pinned = make_new(r, '20261101-000001-k', size=500)
            sav = make_new(r, '20261101-000002-s', layout='saved', size=500)
            new = make_new(r, '20261219-000000-n', size=500)
            for d, started in ((old, '2026-11-01T00:00:00Z'), (pinned, '2026-11-01T00:00:00Z'), (sav, '2026-11-01T00:00:00Z'), (new, datetime.now(timezone.utc).isoformat())):
                m = rec.read_json(d / 'meta.json'); m['started'] = started; m['pinned'] = d == pinned; rec.write_json(d / 'meta.json', m)
            gone = rec.cleanup(r, limits={**rec.LIMITS, 'keep_days': 10}, free=lambda p: 1e9)
            self.assertEqual([g[0] for g in gone if g[1] == '(whole recording)'], ['20261101-000000-o'])
            self.assertFalse(old.exists())
            for d in (pinned, sav, new):
                self.assertTrue((d / 'note.md').exists())

    def test_saved_name_is_found_by_id(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            d = r / 'saved' / 'dune' / rec.saved_name('20261220-184946-dune-v1-0', 'Knox window · 10 s sample')
            d.mkdir(parents=True)
            self.assertEqual(d.name, '2026-12-20_knox-window-10-s-sample__20261220-184946-dune-v1-0')
            self.assertEqual(rec.rec_dir(r, '20261220-184946-dune-v1-0'), d)
            self.assertIn('20261220-184946-dune-v1-0', rec.all_recs(r))

    def test_du_counts_saved_apart(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            make_new(r, '20261101-000000-s', layout='saved', size=5000)
            make(r, '20261102-000000-o', size=700)
            u = rec.du(r)
            self.assertEqual((u['saved']['n'], u['saved']['videos'], u['saved']['frames']), (1, 5000, 6000))
            self.assertEqual((u['kept']['n'], u['kept']['videos']), (1, 700))


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs ffmpeg')
class FrameCap(unittest.TestCase):
    def size(self, p):
        return rec.probe(p)['size']

    def test_frames_capped_at_1568_never_upscaled_and_crop_in_video_px(self):
        import contextlib, io
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            for rid, s in (('20261216-100000-big', '2560x1440'), ('20261216-100000-small', '1280x720')):
                d = r / 'agents' / 'dune' / '2026-12' / rid
                d.mkdir(parents=True)
                rec.ff('-y', '-f', 'lavfi', '-i', f'testsrc2=s={s}:d=2', '-pix_fmt', 'yuv420p', str(d / 'video.mp4'))
            os.environ['REC_ROOT'] = str(r)
            try:
                got = {}
                for rid, extra in (('20261216-100000-big', []), ('20261216-100000-small', []), ('20261216-100000-big', ['--crop', '100,50,640,360'])):
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        rec.main(['frame', rid, '0:01', *extra])
                    got[(rid, bool(extra))] = self.size(Path(out.getvalue().strip()))
                with self.assertRaises(SystemExit):
                    rec.main(['frame', '20261216-100000-small', '0:01', '--crop', '1,2,3'])
            finally:
                del os.environ['REC_ROOT']
            self.assertEqual(got, {('20261216-100000-big', False): '1568x882', ('20261216-100000-small', False): '1280x720',
                                   ('20261216-100000-big', True): '640x360'})


class Paths(unittest.TestCase):
    def test_round_trip(self):
        p = '/mnt/c/Users/x/AppData/Local/AgentEditor/recordings/2026-11/a/video.mp4'
        self.assertEqual(rec.wsl_to_win(p), 'C:\\Users\\x\\AppData\\Local\\AgentEditor\\recordings\\2026-11\\a\\video.mp4')
        self.assertEqual(str(rec.win_to_wsl(rec.wsl_to_win(p))), p)

    def test_mmss(self):
        self.assertEqual(rec.mmss(65), '01:05')
        self.assertEqual(rec.mmss(3725), '1:02:05')
        self.assertEqual(rec.parse_mmss('1:05'), 65)


if __name__ == '__main__':
    unittest.main(verbosity=1)
