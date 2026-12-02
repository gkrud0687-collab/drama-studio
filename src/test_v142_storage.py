"""v1.42 storage fixes (D1, D2, D3, D8) and final layer. Synthetic data only."""
import os, tempfile, unittest, multiprocessing
from pathlib import Path
import core
from app_store import StudioCatalog, FolderPassword, cloud_folder_warning, name_match
from draft_recovery import DraftRecovery
from writing import WritingCatalog
from works import Catalog
from protection import BusyVault

PW = 'synthetic-test-password'


def competing(root, id, q):
    r = StudioCatalog(root, PW)
    try:
        with r.write_guard(id): q.put('unexpected')
    except BusyVault:
        q.put('blocked')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = StudioCatalog(self.tmp.name, PW)
        self.id = self.r.create('가상 작품', '숏드라마')
        self.w = self.r.open(self.id)
        self.e = self.w.add_episode('가상 1화')
        self.s = self.w.add_scene(self.e, 'S#1. 가상 장소')
        self.w.save()

    def tearDown(self):
        self.w.close(); self.tmp.cleanup()


class BackupPolicy(Base):
    def test_one_auto_backup_per_day(self):
        for n in range(15):
            self.w.append(self.s, 'action', f'가상 지문 {n}'); self.w.save()
        kinds = [d['kind'] for d in self.r.backup_details(self.id)]
        self.assertEqual(kinds.count('auto'), 1)
        self.assertEqual(len(kinds), 1)

    def test_manual_backup_kept_and_restorable(self):
        self.w.append(self.s, 'action', '가상 원본'); self.w.save()
        with self.r.write_guard(self.id): name = self.r.manual_backup(self.id)
        self.w.update_body(self.w.blocks(self.s)[0][0], '가상 변경'); self.w.save()
        self.r.restore_snapshot(self.id, name); self.w.discard()
        self.assertEqual(self.w.blocks(self.s)[0][4], '가상 원본')
        kinds = [d['kind'] for d in self.r.backup_details(self.id)]
        self.assertIn('manual', kinds); self.assertIn('snapshot', kinds)

    def test_prune_requires_confirmation_and_only_auto(self):
        root = Path(self.tmp.name)
        raw = self.r.path(self.id).read_bytes()
        for d in range(12):
            (root / f'{self.id}.auto-2026010{d % 10}-{core.uid()}').write_bytes(raw)
        with self.r.write_guard(self.id): m = self.r.manual_backup(self.id)
        over = self.r.auto_backups_over_limit(self.id)
        total = sum(1 for d in self.r.backup_details(self.id) if d['kind'] == 'auto')
        self.assertEqual(len(over), total - 10)
        with self.r.write_guard(self.id):
            self.assertRaises(ValueError, self.r.prune_auto_backups, self.id)
            removed = self.r.prune_auto_backups(self.id, confirmed=True)
        self.assertTrue(removed)
        autos = [d for d in self.r.backup_details(self.id) if d['kind'] == 'auto']
        self.assertEqual(len(autos), 10)
        self.assertIn(m, self.r.backups(self.id))


class DraftDiscard(Base):
    def test_new_session_can_discard_old_draft(self):
        d = DraftRecovery(self.w); d.checkpoint(self.s, 'action', '가상 버퍼')
        self.w.close(); self.w = self.r.open(self.id)
        d2 = DraftRecovery(self.w)
        self.assertRaises(RuntimeError, d2.checkpoint, self.s, 'action', '새 버퍼')
        self.assertEqual(d2.inspect()['buffer']['body'], '가상 버퍼')
        self.assertRaises(ValueError, d2.discard)
        self.assertTrue(d2.discard(confirmed=True))
        d2.checkpoint(self.s, 'action', '새 버퍼')
        self.assertEqual(d2.inspect()['buffer']['body'], '새 버퍼')

    def test_discard_refuses_foreign_file(self):
        p = Path(self.tmp.name) / (self.id + '.draft'); p.write_bytes(b'not a draft')
        d = DraftRecovery(self.w)
        self.assertRaises(Exception, d.discard, confirmed=True)
        self.assertTrue(p.exists())


class StrictMode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); core.STRICT = True

    def tearDown(self):
        core.STRICT = False; self.tmp.cleanup()

    def test_lower_layers_refused(self):
        for cls in (core.Repository, Catalog, WritingCatalog):
            self.assertRaises(PermissionError, cls, self.tmp.name, PW)

    def test_save_outside_guard_refused(self):
        r = StudioCatalog(self.tmp.name, PW); id = r.create('가상', '숏드라마'); w = r.open(id)
        try:
            w.rename('가상 수정')
            # calling the unguarded base save directly must fail in strict mode
            from works import Project
            self.assertRaises(PermissionError, Project.save, w)
            w.save()  # guarded path works
            w2 = r.open(id); self.assertEqual(w2.info()['title'], '가상 수정'); w2.close()
        finally:
            w.close()

    def test_restore_outside_guard_refused(self):
        r = StudioCatalog(self.tmp.name, PW); id = r.create('가상', '숏드라마'); w = r.open(id)
        w.rename('b'); w.save(); name = r.backups(id)[0]; w.close()
        from works import Catalog as C
        self.assertRaises(PermissionError, C.restore_snapshot, r, id, name)
        r.restore_snapshot(id, name)


class FinalLayer(Base):
    def test_process_lock(self):
        ctx = multiprocessing.get_context('spawn'); q = ctx.Queue()
        with self.r.write_guard(self.id):
            p = ctx.Process(target=competing, args=(self.tmp.name, self.id, q)); p.start(); p.join(20)
            if p.is_alive(): p.terminate(); self.fail('timeout')
            self.assertEqual(q.get(timeout=3), 'blocked')
        q.close(); q.join_thread()

    def test_sync_scene_roundtrip_keeps_ids(self):
        c = self.w.add_character('가상인물 가')
        ids = self.w.sync_scene(self.s, [
            {'id': None, 'kind': 'action', 'body': '가상 지문 😀\n둘째 줄  공백', 'speaker': None, 'label': ''},
            {'id': None, 'kind': 'dialogue', 'body': '가상 대사', 'speaker': c, 'label': ''},
            {'id': None, 'kind': 'dialogue', 'body': '미등록 화자 대사', 'speaker': None, 'label': '미등록'},
        ])
        self.w.save(); w = self.r.open(self.id)
        try:
            blocks = w.blocks(self.s)
            self.assertEqual([b[0] for b in blocks], ids)
            self.assertEqual(blocks[0][4], '가상 지문 😀\n둘째 줄  공백')
            self.assertEqual((blocks[1][2], blocks[1][3]), (c, '가상인물 가'))
            self.assertEqual(blocks[2][3], '미등록')
            # reorder + delete + edit keeps surviving IDs
            ids2 = w.sync_scene(self.s, [
                {'id': ids[1], 'kind': 'dialogue', 'body': '가상 대사 수정', 'speaker': c, 'label': ''},
                {'id': ids[0], 'kind': 'action', 'body': '가상 지문', 'speaker': None, 'label': ''}])
            self.assertEqual(ids2, [ids[1], ids[0]])
            self.assertEqual(len(w.blocks(self.s)), 2)
        finally:
            w.close()

    def test_sync_scene_atomic_on_error(self):
        self.w.sync_scene(self.s, [{'id': None, 'kind': 'action', 'body': '가상', 'speaker': None, 'label': ''}])
        before = self.w.blocks(self.s)
        self.assertRaises(ValueError, self.w.sync_scene, self.s, [{'id': None, 'kind': 'action', 'body': '가상', 'speaker': core.uid(), 'label': ''}])
        self.assertRaises(ValueError, self.w.sync_scene, self.s, [{'id': None, 'kind': 'bad', 'body': '', 'speaker': None, 'label': ''}])
        self.assertEqual(self.w.blocks(self.s), before)

    def test_duplicate_ids_get_new_ids(self):
        ids = self.w.sync_scene(self.s, [{'id': None, 'kind': 'action', 'body': 'a', 'speaker': None, 'label': ''}])
        ids2 = self.w.sync_scene(self.s, [{'id': ids[0], 'kind': 'action', 'body': 'a', 'speaker': None, 'label': ''},
                                          {'id': ids[0], 'kind': 'action', 'body': 'b', 'speaker': None, 'label': ''}])
        self.assertEqual(ids2[0], ids[0]); self.assertNotEqual(ids2[1], ids[0])

    def test_speaker_candidates_order_and_matching(self):
        a = self.w.add_character('가상인물 가'); b = self.w.add_character('가상인물 나')
        h1 = self.w.add_character('동명'); h2 = self.w.add_character('동명', allow_duplicate=True)
        self.w.add_alias(b, '나별칭', active=True)
        self.w.sync_scene(self.s, [{'id': None, 'kind': 'dialogue', 'body': 'x', 'speaker': b, 'label': ''}])
        c = self.w.speaker_candidates('가상', self.s)
        self.assertEqual([x['id'] for x in c], [b, a])  # current scene speaker first
        self.assertEqual([x['id'] for x in self.w.speaker_candidates('ㄱㅅ', self.s)], [b, a])
        self.assertEqual({x['id'] for x in self.w.speaker_candidates('갓', self.s)}, {a, b})  # composing 가+ㅅ
        self.assertEqual([x['id'] for x in self.w.speaker_candidates('나별', self.s)], [b])
        hom = self.w.speaker_candidates('동명', self.s)
        self.assertEqual(len(hom), 2); self.assertTrue(all(x['homonym'] for x in hom))
        self.assertEqual(self.w.speaker_candidates('', self.s), [])

    def test_name_match_levels(self):
        self.assertEqual(name_match('가상', '가상'), 0)
        self.assertEqual(name_match('가', '강민'), 1)
        self.assertEqual(name_match('민', '강민'), 2)
        self.assertIsNone(name_match('ㅎ', '강민'))


class TrashRestore(Base):
    def test_sections_trash_and_restore_keep_text(self):
        self.w.sync_scene(self.s, [{'id': None, 'kind': 'action', 'body': '가상 본문', 'speaker': None, 'label': ''}])
        self.w.trash_section('scene', self.s, confirmed=True); self.w.trash_section('episode', self.e, confirmed=True)
        self.assertEqual({(x['kind'], x['id']) for x in self.w.trashed_sections()}, {('scene', self.s), ('episode', self.e)})
        self.assertEqual(self.w.episodes(), [])
        self.w.restore_section('episode', self.e); self.w.restore_section('scene', self.s)
        self.assertEqual(self.w.trashed_sections(), [])
        self.assertEqual(self.w.blocks(self.s)[0][4], '가상 본문')
        self.assertRaises(ValueError, self.w.restore_section, 'scene', self.s)
        self.w.save()


class FolderTests(unittest.TestCase):
    def test_password_marker(self):
        with tempfile.TemporaryDirectory() as t:
            FolderPassword.initialise(t, PW)
            self.assertTrue(FolderPassword.verify(t, PW)); self.assertFalse(FolderPassword.verify(t, 'wrong'))
            self.assertRaises(FileExistsError, FolderPassword.initialise, t, PW)
            self.assertNotIn(b'drama-studio-folder', (Path(t) / 'drama-studio.folder').read_bytes())

    def test_marker_refuses_non_empty(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'x.txt').write_text('가상')
            self.assertRaises(ValueError, FolderPassword.initialise, t, PW)

    def test_cloud_warning(self):
        self.assertTrue(cloud_folder_warning('C:/Users/가상/OneDrive/집필'))
        self.assertTrue(cloud_folder_warning('/home/x/Dropbox/a'))
        self.assertFalse(cloud_folder_warning('D:/집필실데이터'))


if __name__ == '__main__':
    unittest.main()
