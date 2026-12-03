"""v1.78 다른 PC에서 가져오기(2-8): 같은 ID·같은 내용 중복 안내(기본 건너뜀), 같은 ID·다른 내용 충돌과 양쪽 버전 정보, 제목 같은 다른 작품은 별개 등록,
작업 위치 함께 담기·복원 선택(새 ID로 옮김), 원본 백업 파일 불변, 자동 덮어쓰기·병합 없음. 가상 데이터만."""
import io, json, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


def pc(root, pw):
    root.mkdir(); FolderPassword.initialise(root, pw); return StudioCatalog(root, pw)


def make(r, title='가상 이동 작품'):
    id = r.create(title, '웹드라마'); w = r.open(id); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
    w.sync_scene(s, [{'kind': 'action', 'body': '가상 첫 문장'}]); w.save(); w.close(); return id, e, s


class Data(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); base = Path(self.t.name)
        self.a = pc(base / 'a', 'pw-a'); self.b = pc(base / 'b', 'pw-b')
        self.id, self.e, self.s = make(self.a)

    def tearDown(self): self.t.cleanup()

    def test_positions_in_package(self):
        pos = {self.id: {'menu': 'write', 'scene': self.s, 'episode': self.e, 'pos': 3, 'scroll': 0}, 'f' * 32: {'menu': 'write'}, 'x': {'menu': 'evil'}}
        pkg = self.a.export_package([self.id], positions=pos)
        man = json.loads(zipfile.ZipFile(io.BytesIO(pkg)).read('manifest.json'))
        self.assertEqual(list(man['positions']), [self.id])                                                         # 담은 작품 것만, ID·숫자·메뉴 키만
        self.assertNotIn('가상'.encode(), pkg)
        info = self.b.inspect_package(pkg, 'pw-a'); it = info['works'][0]
        self.assertEqual((it['exists'], it['same_content'], it['same_title']), (False, False, False))
        self.assertEqual((it['facts']['episodes'], it['facts']['scenes']), (1, 1))
        res = self.b.import_package(pkg, 'pw-a'); self.assertEqual(self.b.package_positions(info, res), {self.id: pos[self.id]})
        bad = json.loads(zipfile.ZipFile(io.BytesIO(pkg)).read('manifest.json')); bad['positions'] = {self.id: {'menu': 'x', 'pos': -5, 'scene': '../'}}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z, zipfile.ZipFile(io.BytesIO(pkg)) as src:
            z.writestr('manifest.json', json.dumps(bad)); z.writestr(f'works/{self.id}.vault', src.read(f'works/{self.id}.vault'))
        self.assertEqual(self.b.inspect_package(buf.getvalue(), 'pw-a')['positions'], {})                           # 잘못된 위치 값은 버림

    def test_duplicate_and_conflict(self):
        pkg = self.a.export_package([self.id]); before = bytes(pkg)
        self.b.import_package(pkg, 'pw-a')
        it = self.b.inspect_package(pkg, 'pw-a')['works'][0]
        self.assertEqual((it['exists'], it['same_content']), (True, True))                                          # 중복
        self.assertEqual(self.b.import_package(pkg, 'pw-a')[0][1:], (None, '내용이 같아 건너뜀'))
        w = self.b.open(self.id); e2 = w.add_episode('2회'); w.add_scene(e2, 'S#1'); w.save(); w.close()            # 이 PC에서 더 씀
        info = self.b.inspect_package(pkg, 'pw-a'); it = info['works'][0]
        self.assertEqual((it['exists'], it['same_content']), (True, False))                                         # 충돌
        self.assertEqual((it['facts']['episodes'], it['local']['episodes']), (1, 2))                                # 양쪽 버전 정보
        res = self.b.import_package(pkg, 'pw-a'); self.assertNotEqual(res[0][1], self.id)                           # 기본: 새 ID 별개 복원
        w = self.b.open(self.id); self.assertEqual(len(w.episodes()), 2); w.close()                                 # 기존 작품 그대로 (자동 덮어쓰기 없음)
        res = self.b.import_package(pkg, 'pw-a', {self.id: 'replace'}); self.assertEqual(res[0][1], self.id)
        self.assertTrue(self.b.backups(self.id))                                                                    # 교체 전 백업
        self.assertEqual(pkg, before)                                                                               # 원본 백업 파일 불변

    def test_same_title_other_id(self):
        make(self.b, '가상 이동 작품')
        info = self.b.inspect_package(self.a.export_package([self.id]), 'pw-a'); it = info['works'][0]
        self.assertEqual((it['exists'], it['same_title']), (False, True))
        self.assertEqual(self.b.import_package(self.a.export_package([self.id]), 'pw-a')[0][1], self.id)            # 별개 작품으로 등록
        self.assertEqual(len(self.b.listing()[0]), 2)

    def test_new_id_moves_position(self):
        pos = {self.id: {'menu': 'characters', 'scene': self.s}}
        pkg = self.a.export_package([self.id], positions=pos); self.b.import_package(pkg, 'pw-a')
        w = self.b.open(self.id); w.add_episode('바뀜'); w.save(); w.close()
        info = self.b.inspect_package(pkg, 'pw-a'); res = self.b.import_package(pkg, 'pw-a')
        new = res[0][1]; self.assertEqual(self.b.package_positions(info, res), {new: pos[self.id]})


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_import_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_storage
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QFileDialog, QInputDialog, QDialog
        app = app_main.make_app(['x'])
        t = tempfile.TemporaryDirectory(); base = Path(t.name)
        a = pc(base / 'a', 'pw-a'); b = pc(base / 'b', 'pw-b')
        x, e, s = make(a, '가상 충돌 작품'); y, _, _ = make(a, '가상 같은 작품'); z, _, _ = make(a, '가상 새 작품')
        pkg = base / '이동.dsbackup'; pkg.write_bytes(a.export_package([x, y], positions={x: {'menu': 'write', 'scene': s, 'episode': e, 'pos': 2}}))
        b.import_package(pkg.read_bytes(), 'pw-a', None)
        w = b.open(x); w.add_episode('가상 이 PC 회차'); w.save(); w.close()
        make(b, '가상 새 작품')
        pkg.write_bytes(a.export_package([x, y, z], positions={x: {'menu': 'write', 'scene': s, 'episode': e, 'pos': 2}}))
        saved = (QFileDialog.getOpenFileName, QInputDialog.getText, QMessageBox.information, ui_storage.ImportDialog.exec); said = []
        QFileDialog.getOpenFileName = staticmethod(lambda *k, **kw: (str(pkg), '')); QInputDialog.getText = staticmethod(lambda *k, **kw: ('pw-a', True))
        QMessageBox.information = staticmethod(lambda *k, **kw: said.append(k[2]) or QMessageBox.Ok)
        try:
            st = DeviceSettings(); st.set('data_folder', str(base / 'b')); st.set('open_last_work', False)
            mw = app_main.MainWindow(b, st); mw.resize(1400, 900); mw.show(); app.processEvents(); mw.go('backup')
            def ex(dlg):
                rels = [dlg.table.item(i, 2).text() for i in range(3)]
                self.assertIn('충돌', rels[0]); self.assertIn('이 PC: ', rels[0]); self.assertIn('중복', rels[1]); self.assertIn('별개 작품', rels[2])
                self.assertEqual(dlg.combos[x].currentData(), 'new'); self.assertEqual(dlg.combos[y].currentData(), 'skip')
                self.assertTrue(dlg.restore_pos.isChecked())
                dlg.grab().save(os.path.join(out, 'import_other_pc.png')); dlg.combos[x].setCurrentIndex(1); return QDialog.Accepted   # 교체 선택
            ui_storage.ImportDialog.exec = ex
            mw.backup.import_package()
            self.assertTrue(any('기존 작품을 백업한 뒤 교체' in m for m in said))
            self.assertEqual(st.get('work_pos')[x]['scene'], s)                                                     # 작업 위치 복원
            self.assertTrue(b.backups(x))
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QFileDialog.getOpenFileName, QInputDialog.getText, QMessageBox.information, ui_storage.ImportDialog.exec = saved
            t.cleanup()


if __name__ == '__main__':
    unittest.main()
