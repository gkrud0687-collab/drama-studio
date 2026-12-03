"""v1.51 저장·백업: 휴지통 기간·영구 삭제, 백업 파일, 원고 버전, 저장 위치 변경 (synthetic data only)."""
import io, json, tempfile, unittest, zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
from storage import EMPTY_PHRASE, copy_data_folder, remove_old_data, plan_move


def act(t): return [{'id': None, 'kind': 'action', 'body': t, 'speaker': None, 'label': ''}]


class Storage(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = Path(self.t.name) / 'data'; self.root.mkdir()
        FolderPassword.initialise(self.root, 'pw-a'); self.r = StudioCatalog(self.root, 'pw-a')
        self.a = self.r.create('가상 작품 가', '숏드라마'); self.b = self.r.create('가상 작품 나', '웹드라마')
        w = self.r.open(self.a); e = w.add_episode('1회'); self.s = w.add_scene(e, 'S#1'); w.sync_scene(self.s, act('가상 원문')); w.save(); w.close()

    def tearDown(self): self.t.cleanup()

    def _trash(self, id):
        w = self.r.open(id); w.trash(True); w.save(); w.close()

    def test_trash_retention_and_permanent_delete(self):
        r = self.r; self._trash(self.b)
        rows, _ = r.trash_rows(30); self.assertEqual([x['title'] for x in rows], ['가상 작품 나']); self.assertFalse(rows[0]['expired']); self.assertTrue(rows[0]['until'])
        later = datetime.now(timezone.utc) + timedelta(days=31); self.assertTrue(r.trash_rows(30, later)[0][0]['expired'])
        self.assertIsNone(r.trash_rows(0)[0][0]['until'], '무기한')
        with r.write_guard(self.b): r.manual_backup(self.b)
        with self.assertRaises(PermissionError): r.permanent_delete(self.b, '가상 작품 나')
        with self.assertRaises(ValueError): r.permanent_delete(self.b, '가상 작품', confirmed=True)
        with self.assertRaises(PermissionError): r.permanent_delete(self.a, '가상 작품 가', confirmed=True)   # not in trash
        r.permanent_delete(self.b, '가상 작품 나', confirmed=True)
        self.assertFalse(r.path(self.b).exists()); self.assertTrue(any('.manual-' in n for n in r.backups(self.b)), 'backups kept')
        self._trash(self.a)
        with self.assertRaises(ValueError): r.empty_trash('비우기', confirmed=True)
        self.assertEqual(r.empty_trash(EMPTY_PHRASE, confirmed=True), (['가상 작품 가'], []))

    def test_package_roundtrip_other_password_and_conflicts(self):
        r = self.r; pkg = r.export_package([self.a], include_namebook=False)
        z = zipfile.ZipFile(io.BytesIO(pkg)); self.assertEqual(sorted(z.namelist()), ['manifest.json', f'works/{self.a}.vault'])
        self.assertNotIn('가상'.encode(), pkg, 'no plaintext title in package')
        # other PC with a different folder password
        other = Path(self.t.name) / 'other'; other.mkdir(); FolderPassword.initialise(other, 'pw-b'); r2 = StudioCatalog(other, 'pw-b')
        bad = r2.inspect_package(pkg, 'wrong'); self.assertFalse(bad['works'][0]['ok'])
        res = r2.import_package(pkg, 'pw-a'); self.assertEqual(res[0][1], self.a)
        w = r2.open(self.a); self.assertEqual(w.blocks(self.s)[0][4], '가상 원문'); w.close()
        # same id again, same content -> default skip (v1.78 중복 안내); explicit new id, replace makes safety backup, skip
        res = r2.import_package(pkg, 'pw-a'); self.assertEqual((res[0][1], res[0][2]), (None, '내용이 같아 건너뜀'))
        res = r2.import_package(pkg, 'pw-a', {self.a: 'new'}); new = res[0][1]; self.assertNotEqual(new, self.a); self.assertEqual(r2.open(new).info()['title'], '가상 작품 가')
        res = r2.import_package(pkg, 'pw-a', {self.a: 'replace'}); self.assertEqual(res[0][1], self.a); self.assertEqual(len(r2.backups(self.a)), 1)
        self.assertIsNone(r2.import_package(pkg, 'pw-a', {self.a: 'skip'})[0][1])
        # tampering / unsafe zips refused before writing
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z2:
            z2.writestr('manifest.json', z.read('manifest.json')); z2.writestr(f'works/{self.a}.vault', z.read(f'works/{self.a}.vault')[:-1] + b'x')
        self.assertFalse(r2.inspect_package(buf.getvalue(), 'pw-a')['works'][0]['ok'])
        for names in ((['manifest.json', '../evil.vault']), (['manifest.json', f'works/{self.a}.vault', 'extra.txt'])):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as z3:
                for n in names: z3.writestr(n, z.read('manifest.json') if n == 'manifest.json' else b'x')
            with self.assertRaises(ValueError): r2.inspect_package(buf.getvalue(), 'pw-a')
        with self.assertRaises(ValueError): r2.inspect_package(b'not zip', 'pw-a')

    def test_verify_backup_and_last_time(self):
        with self.r.write_guard(self.a): n = self.r.manual_backup(self.a)
        self.assertTrue(self.r.verify_backup(self.a, n)[0]); self.assertIsNotNone(self.r.last_backup_time())
        (self.r.root / n).write_bytes(b'broken'); self.assertFalse(self.r.verify_backup(self.a, n)[0])

    def test_manuscript_versions(self):
        w = self.r.open(self.a); c = w.add_character('가상인물')
        w.sync_scene(self.s, act('첫 문장') + [{'id': None, 'kind': 'dialogue', 'body': '대사 하나', 'speaker': c, 'label': ''}])
        v1 = w.save_version('1차 원고', '가상 메모')
        w.sync_scene(self.s, act('고친 문장'))
        d = w.compare_versions(v1); self.assertEqual(len(d), 1); self.assertIn('-첫 문장', d[0][3]); self.assertIn('+고친 문장', d[0][3])
        safety = w.restore_version_scene(v1, self.s)
        self.assertEqual([b[4] for b in w.blocks(self.s)], ['첫 문장', '대사 하나']); self.assertEqual(w.blocks(self.s)[1][2], c)
        self.assertEqual([v['name'] for v in w.versions()][0][:5], '복원 전 '); self.assertEqual(w.compare_versions(v1), [])
        self.assertEqual(len(w.compare_versions(safety)), 1)
        with self.assertRaises(ValueError): w.save_version('')
        with self.assertRaises(PermissionError): w.delete_version(v1)
        w.delete_version(safety, confirmed=True); self.assertEqual(len(w.versions()), 1)
        w.save(); raw = self.r.path(self.a).read_bytes(); self.assertNotIn('첫 문장'.encode(), raw); w.close()

    def test_move_data_folder(self):
        dst = Path(self.t.name) / 'new place'
        with self.assertRaises(ValueError): plan_move(self.root, self.root / 'inner')
        names = copy_data_folder(self.root, dst, 'pw-a', FolderPassword.verify)
        self.assertIn('drama-studio.folder', names); self.assertIn(self.a + '.vault', names)
        self.assertTrue(all((self.root / n).exists() for n in names), 'original untouched')
        r2 = StudioCatalog(dst, 'pw-a'); self.assertEqual(len(r2.listing()[0]), 2)
        with self.assertRaises(ValueError): copy_data_folder(self.root, dst, 'pw-a', FolderPassword.verify)   # not empty
        with self.assertRaises(IOError): copy_data_folder(self.root, Path(self.t.name) / 'x', 'wrong', FolderPassword.verify)
        self.assertFalse(any((Path(self.t.name) / 'x').iterdir()), 'failed copy cleaned up')
        (self.root / 'user_note.txt').write_text('x')
        with self.assertRaises(PermissionError): remove_old_data(self.root, dst, names)
        removed = remove_old_data(self.root, dst, names + ['user_note.txt'], confirmed=True)
        self.assertEqual(sorted(removed), sorted(names)); self.assertTrue((self.root / 'user_note.txt').exists(), 'unknown files never deleted')


if __name__ == '__main__':
    unittest.main()
