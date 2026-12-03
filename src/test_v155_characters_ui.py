"""v1.55 인물 편의 화면 (03-11). 가상 데이터만 사용."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class CharactersUi(unittest.TestCase):
    def test_character_conveniences(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charextras, ui_storage
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QInputDialog, QFileDialog, QDialog, QApplication
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        app = app_main.make_app(['x'])
        texts = []; items = []; opened = []; dialogs = []
        saved = {(QMessageBox, 'question'): QMessageBox.question, (QMessageBox, 'information'): QMessageBox.information, (QInputDialog, 'getText'): QInputDialog.getText,
                 (QInputDialog, 'getItem'): QInputDialog.getItem, (QFileDialog, 'getOpenFileName'): QFileDialog.getOpenFileName,
                 (ui_storage, 'ask_save_path'): ui_storage.ask_save_path}
        for cls in (ui_charextras.CompareDialog, ui_charextras.BulkAddDialog, ui_charextras.UnregisteredDialog, ui_charextras.BackupDialog, ui_charextras.RestoreDialog):
            saved[(cls, 'exec')] = cls.exec
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: dialogs.append(a[2]) or QMessageBox.Ok)
        QInputDialog.getText = staticmethod(lambda *a, **k: (texts.pop(0), True))
        QInputDialog.getItem = staticmethod(lambda *a, **k: (items.pop(0), True))
        try:
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            wid = r.create('가상 인물 편의 작품', '웹드라마'); w = r.open(wid)
            a = w.add_character('가상 가람'); b = w.add_character('가상 가온'); c = w.add_character('가상 나래')
            e = w.add_episode('1회'); s1 = w.add_scene(e, 'S#1. 가상 거리'); s2 = w.add_scene(e, 'S#2. 가상 카페')
            w.sync_scene(s1, [{'kind': 'dialogue', 'body': '가상 대사', 'speaker': a}, {'kind': 'dialogue', 'body': '가상 행인 대사', 'label': '가상 행인'}])
            w.sync_scene(s2, [{'kind': 'dialogue', 'body': '가상 대사 둘', 'speaker': a}])
            m = w.add_rel_map('가상 관계도'); w.add_node(m, a); w.add_node(m, b); w.add_edge(m, a, b)
            w.update_profile(a, {'A:나이': '30', 'A:성별': '여', 'C:직업': '가상 작가'}); w.update_profile(b, {'A:나이': '30', 'A:성별': '남'})
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data); settings.set('char_display', 'list'); settings.set('char_group', 'none'); settings.set('last_work', wid)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.go('characters'); pg = mw.characters; app.processEvents()
            names = lambda: [pg.list.item(i).text().split('   ')[0] for i in range(pg.list.count())]
            self.assertEqual(names(), ['가상 가람', '가상 가온', '가상 나래'])
            # 고정·즐겨찾기 → 위로
            pg.list.setCurrentRow(2); pg.pin_cb.setChecked(True); self.assertEqual(names()[0], '가상 나래'); self.assertIn('[고정]', pg.list.item(0).text())
            # 보기 필터
            pg.view.setCurrentIndex(pg.view.findData('unused')); self.assertEqual(sorted(names()), ['가상 가온', '가상 나래'])
            pg.view.setCurrentIndex(pg.view.findData('norel')); self.assertEqual(names(), ['가상 나래'])
            pg.view.setCurrentIndex(pg.view.findData('all'))
            # 여러 명 선택 → 일괄 보관 (우클릭 메뉴와 같은 동작)
            pg.list.clearSelection()
            for i in range(pg.list.count()):
                if names()[i] in ('가상 가온', '가상 나래'): pg.list.item(i).setSelected(True)
            self.assertEqual(len(pg.selected_ids()), 2); self.assertIn('2명 선택', pg.count.text())
            pg.batch(archived=True); self.assertEqual(names(), ['가상 가람'])
            pg.view.setCurrentIndex(pg.view.findData('archived')); self.assertEqual(sorted(names()), ['가상 가온', '가상 나래'])
            mw.grab().save(os.path.join(out, 'characters_archive.png'))
            for i in range(pg.list.count()): pg.list.item(i).setSelected(True)
            pg.batch_role('조연')
            for i in range(pg.list.count()): pg.list.item(i).setSelected(True)
            pg.batch(archived=False); pg.view.setCurrentIndex(0)
            self.assertEqual(mw.work.profile(b)['A:역할'], '조연'); self.assertEqual(len(names()), 3)
            # 비교 창 (2명 기본)
            got = []
            def cmp_exec(d):
                got.append([r[2] for r in d.w.compare_characters(d.selected(), ['A:나이', 'A:성별'])]); d.resize(1100, 600)
                d.show(); app.processEvents(); d.grab().save(os.path.join(out, 'character_compare.png')); d.hide(); return 0
            ui_charextras.CompareDialog.exec = cmp_exec
            pg.list.clearSelection(); [pg.list.item(i).setSelected(names()[i] in ('가상 가람', '가상 가온')) for i in range(pg.list.count())]
            pg.compare(); self.assertEqual(got[-1], ['같음', '다름'])
            # 여러 명 등록 · 미등록 화자 등록 · 템플릿
            def bulk_exec(d): d.text.setPlainText('가상 하나\n가상 가람\n\n가상 둘'); d.temp.setChecked(True); return QDialog.Accepted
            ui_charextras.BulkAddDialog.exec = bulk_exec; pg.bulk_add(); self.assertIn('2명을 등록', dialogs[-1]); self.assertIn('가상 가람', dialogs[-1])
            def unreg_exec(d): d.list.item(0).setSelected(True); return QDialog.Accepted
            ui_charextras.UnregisteredDialog.exec = unreg_exec; pg.from_unregistered()
            self.assertIn('가상 행인', [x['name'] for x in mw.work.characters()])
            self.assertEqual([bk[4] for bk in mw.work.blocks(s1)], ['가상 대사', '가상 행인 대사'])        # 원고 글자 그대로
            pg.view.setCurrentIndex(pg.view.findData('all')); pg.cid = a; pg.refresh()
            texts.append('가상 작가 틀'); pg.save_template()
            items.append('가상 작가 틀'); texts.append('가상 틀 인물'); pg.add_from_template()
            new = pg.cid; self.assertEqual(mw.work.profile(new)['C:직업'], '가상 작가')
            # 작성 현황·빈 칸으로 이동
            pg.tabs.setCurrentWidget(pg.completion); app.processEvents()
            self.assertGreater(pg.completion.list.count(), 0); pg.completion.jump(pg.completion.list.item(0))
            mw.grab().save(os.path.join(out, 'character_completion.png'))
            # 메모·할 일
            pg.cid = a; pg.refresh(); pg.tabs.setCurrentWidget(pg.memo)
            pg.memo.todo_text.setText('가상 인물 할 일'); pg.memo.due.setText('2026-12-10'); pg.memo.prio.setCurrentIndex(0); pg.memo.add_todo()
            self.assertEqual(pg.memo.todos.rowCount(), 1); self.assertEqual(pg.memo.todos.item(0, 3).text(), '높음')
            pg.memo.todos.setCurrentCell(0, 1); pg.memo.toggle_hidden(); self.assertEqual(pg.memo.todos.rowCount(), 0)
            pg.memo.show_hidden.setChecked(True); self.assertEqual(pg.memo.todos.rowCount(), 1)
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_memo.png'))
            # 등장 씬 → 원고 이동
            pg.tabs.setCurrentWidget(pg.scenes); self.assertEqual(pg.scenes.list.count(), 2)
            mw.grab().save(os.path.join(out, 'character_scenes.png'))
            pg.scenes.go(pg.scenes.list.item(1)); self.assertIs(mw.stack.currentWidget(), mw.editor); self.assertEqual(mw.editor.scene, s2)
            # 개별 백업 저장·불러오기
            mw.go('characters'); pg.cid = a; pg.refresh()
            bpath = Path(tempfile.mkdtemp()) / '가상_백업.dschar'
            ui_storage.ask_save_path = lambda *a_, **k: bpath
            ui_charextras.BackupDialog.exec = lambda d: QDialog.Accepted
            pg.export_backup(); self.assertTrue(bpath.is_file()); self.assertNotIn('가상 가람'.encode('utf-8'), bpath.read_bytes())
            QFileDialog.getOpenFileName = staticmethod(lambda *a_, **k: (str(bpath), ''))
            def restore_exec(d): d.mode.setCurrentIndex(d.mode.findData('new')); return QDialog.Accepted
            ui_charextras.RestoreDialog.exec = restore_exec
            n_before = len(mw.work.characters()); pg.import_backup(); self.assertEqual(len(mw.work.characters()), n_before + 1)
            self.assertNotEqual(pg.cid, a)
            # 단축키: F2 이름 칸, Ctrl+F 검색창(인물 화면에서는 찾기·바꾸기 대신)
            mw.activateWindow(); mw.raise_(); app.processEvents(); pg.list.setFocus(); app.processEvents(); QTest.keyClick(pg.list, Qt.Key_F2); app.processEvents(); self.assertTrue(pg.name.hasFocus())
            mw.find_dispatch(); self.assertTrue(pg.search.hasFocus())
            # 최근 열람·작업 위치 기억 (ID만)
            pg.cid = None; pg.list.setCurrentRow(0); last = pg.cid; mw.flush_all()
            self.assertEqual(settings.get('char_last')[wid], last); self.assertIn(last, settings.get('char_recent')[wid])
            pg.view.setCurrentIndex(pg.view.findData('recent')); self.assertEqual(pg.list.item(0).data(Qt.UserRole), last); pg.view.setCurrentIndex(0)
            mw.close(); settings.save()
            mw2 = app_main.MainWindow(r, DeviceSettings()); mw2.go('characters'); self.assertEqual(mw2.characters.cid, last); mw2.close()
            dev = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            for t in ('가상', '할 일', '작가 틀'): self.assertNotIn(t, dev)
        finally:
            for (cls, name), fn in saved.items(): setattr(cls, name, fn)


if __name__ == '__main__':
    unittest.main()
