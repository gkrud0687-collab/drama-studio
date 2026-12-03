"""v1.60 작품 편의(2-9): 가상 폴더·상단 고정·여러 작품 일괄 작업·작품 비교 14항목·홈 단축키. 가상 데이터만."""
import os, tempfile, unittest
from datetime import date
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
from workfolders import WorkFolders
import workcompare


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.a = self.r.create('가상 작품 가', '웹드라마'); self.b = self.r.create('가상 작품 나', '웹드라마')

    def test_folders(self):
        f = WorkFolders(self.r)
        top = f.add_folder('가상 공모전'); sub = f.add_folder('가상 1차', top, '#9EADC5'); other = f.add_folder('가상 기타')
        self.assertEqual([(x['name'], d) for x, d in f.folders()], [('가상 공모전', 0), ('가상 1차', 1), ('가상 기타', 0)])
        f.assign([self.a, self.b], sub); f.assign([self.a], other)                                  # 한 작품 여러 폴더
        self.assertEqual(f.works_in(top), {self.a, self.b}); self.assertEqual(f.counts([self.a, self.b])[top], 2)
        self.assertEqual(f.unfiled([self.a, self.b]), [])
        with self.assertRaises(ValueError): f.set_parent(top, sub)                                    # 순환 금지
        with self.assertRaises(ValueError): f.add_folder('')
        with self.assertRaises(ValueError): f.add_folder('x', color='red')
        c = f.copy_structure(top); self.assertEqual(f.works_in(c), set())                              # 구조만 복제
        self.assertEqual([x['name'] for x, _ in f.folders() if x['parent'] == c], ['가상 1차'])
        f.move_folder(other, -5); self.assertEqual(f.folders()[0][0]['id'], other)
        with self.assertRaises(PermissionError): f.delete_folder(top)
        f.delete_folder(top, confirmed=True)
        self.assertEqual(f._get(sub)['parent'], ''); self.assertEqual(f.works_in(sub), {self.a, self.b})   # 하위 폴더는 위로, 작품 그대로
        f.save()
        raw = (Path(self.d) / 'folders.vault').read_bytes(); self.assertNotIn('가상'.encode(), raw)         # 암호화
        g = WorkFolders(self.r); self.assertEqual(sorted(x['name'] for x, _ in g.folders()), sorted(x['name'] for x, _ in f.folders()))
        self.assertEqual(len(self.r.search_index()[0]), 2)                                               # 작품 목록에 영향 없음
        # 손상 파일은 덮어쓰지 않음
        (Path(self.d) / 'folders.vault').write_bytes(b'broken'); h = WorkFolders(self.r); self.assertTrue(h.error)
        with self.assertRaises(IOError): h.save()
        self.assertEqual((Path(self.d) / 'folders.vault').read_bytes(), b'broken')
        import storage
        self.assertTrue(storage.DATA_FILE_RE.fullmatch('folders.vault'))                                # 저장 위치 옮길 때 함께

    def test_pinned_and_compare(self):
        w = self.r.open(self.a)
        try:
            self.assertFalse(w.flags()['pinned']); w.set_pinned(True); self.assertTrue(w.flags()['pinned']); self.assertFalse(w.flags()['favorite'])
            with self.assertRaises(ValueError): w.set_pinned(1)
            w.update_info({'target_episodes': 4, 'target_date': '2027-01-10'})
            e1 = w.add_episode('1회'); w.add_episode('2회'); w.update_episode(e1, meta={'status': '완료'})
            s = w.add_scene(e1, 'S#1'); w.sync_scene(s, [{'kind': 'action', 'body': '가상 지문 열 글자요'}]); w.save()
            row = workcompare.compare_row(w, date(2027, 1, 1))
        finally: w.close()
        self.assertEqual(list(row), list(workcompare.ITEMS)); self.assertEqual(len(row), 14)
        self.assertEqual((row['진행률'], row['작성 회차'], row['완료 회차'], row['목표 회차'], row['씬 수'], row['남은 기간']), ('25%', '2개', '1개', '4개', '1개', '9일 남음'))
        self.assertIn('완료로 지정한 회차', row['계산 기준']); self.assertIn('표시 안 함', row['예상 시간'])
        w = self.r.open(self.b)
        try: row2 = workcompare.compare_row(w, date(2027, 1, 1))
        finally: w.close()
        self.assertEqual(row2['진행률'], '-'); self.assertIn('목표 회차가 없어', row2['계산 기준'])
        self.assertTrue(workcompare.differs([row, row2], '제목')); self.assertFalse(workcompare.differs([row, row2], '유형'))


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class HomeUi(unittest.TestCase):
    def test_home(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_workextras
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QInputDialog
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        saved = (QMessageBox.question, QMessageBox.information, QInputDialog.getText, ui_workextras.WorkCompareDialog.exec, ui_workextras.FolderDialog.exec)
        msgs = []; texts = []; got = []
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a[2]) or QMessageBox.Ok)
        QInputDialog.getText = staticmethod(lambda *a, **k: (texts.pop(0), True))
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            ids = [r.create(f'가상 작품 {n}', '웹드라마') for n in ('가', '나', '다')]
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            hp = mw.home; hp.refresh()
            title = lambda i: hp.works.item(i).text().split('   ')[0]
            byid = lambda wid: next(hp.works.item(i) for i in range(hp.works.count()) if hp.works.item(i).data(Qt.UserRole) == wid)
            # 폴더 관리 (창을 열어 새 폴더)
            def fexec(dlg): texts.append('가상 폴더'); dlg.add(False); return 0
            ui_workextras.FolderDialog.exec = fexec; hp.manage_folders()
            fid = hp.folders().folders()[0][0]['id']
            # 여러 작품 선택 → 일괄: 폴더 넣기·즐겨찾기·고정
            hp.works.clearSelection(); byid(ids[0]).setSelected(True); byid(ids[2]).setSelected(True)
            self.assertEqual(sorted(hp.selected_ids()), sorted([ids[0], ids[2]])); self.assertIn('2개 선택', hp.sel_info.text())
            hp.batch_folder(fid, True); self.assertEqual(hp.folders().works_in(fid), {ids[0], ids[2]})
            hp.folder.setCurrentIndex(hp.folder.findData(fid)); hp.fill(); self.assertEqual(hp.works.count(), 2)
            hp.folder.setCurrentIndex(hp.folder.findData('__unfiled__')); hp.fill(); self.assertEqual([hp.works.item(i).data(Qt.UserRole) for i in range(hp.works.count())], [ids[1]])
            hp.folder.setCurrentIndex(0); hp.fill()
            hp.works.clearSelection(); byid(ids[1]).setSelected(True); hp.works.setCurrentItem(byid(ids[1]))
            hp.toggle_pinned(); self.assertTrue(title(0).startswith('[고정] 가상 작품 나'))                     # 고정은 맨 위
            hp.works.clearSelection(); byid(ids[0]).setSelected(True); byid(ids[2]).setSelected(True)
            hp.batch('즐겨찾기', lambda w: w.set_favorite(True)); self.assertIn('2개 중 2개', msgs[-1])
            for i in (ids[0], ids[2]):
                w = r.open(i); self.assertTrue(w.flags()['favorite']); w.close()
            # 열린 작품은 휴지통 일괄 이동에서 제외하고 이유를 알림
            mw.open_work(ids[0], go_editor=False); mw.go('home'); hp.refresh()
            hp.works.clearSelection(); byid(ids[0]).setSelected(True); byid(ids[2]).setSelected(True)
            hp.trash_many(); self.assertIn('2개 중 1개', msgs[-1]); self.assertIn('지금 열려 있는 작품', msgs[-1])
            self.assertEqual(sorted(x['id'] for x in r.search_index()[0]), sorted([ids[0], ids[1]]))
            # 비교
            def cexec(dlg): got.append([dlg.table.verticalHeaderItem(i).text() for i in range(dlg.table.rowCount())]); dlg.only.setChecked(True); got.append(dlg.shown_items()); return 0
            ui_workextras.WorkCompareDialog.exec = cexec
            hp.works.clearSelection(); byid(ids[0]).setSelected(True); byid(ids[1]).setSelected(True); hp.compare()
            self.assertEqual(len(got[0]), 14); self.assertIn('제목', got[1]); self.assertNotIn('유형', got[1])
            hp.works.setCurrentItem(byid(ids[0])); app.processEvents(); self.assertIn('폴더: 가상 폴더', hp.detail_text.text())
            mw.grab().save(os.path.join(out, 'home_folders.png'))
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QMessageBox.question, QMessageBox.information, QInputDialog.getText, ui_workextras.WorkCompareDialog.exec, ui_workextras.FolderDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
