"""v1.51 저장·백업 화면·휴지통 관리 창·원고 버전 창 (synthetic data only)."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


def act(t): return [{'id': None, 'kind': 'action', 'body': t, 'speaker': None, 'label': ''}]


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class StorageUi(unittest.TestCase):
    def test_backup_trash_versions_move(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_storage
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QFileDialog, QInputDialog, QDialog
        picks, texts, said = [], [], []
        saved = {(QFileDialog, n): getattr(QFileDialog, n) for n in ('getSaveFileName', 'getOpenFileName', 'getExistingDirectory')}
        saved.update({(QMessageBox, n): getattr(QMessageBox, n) for n in ('question', 'information', 'warning')})
        saved[(QInputDialog, 'getText')] = QInputDialog.getText
        saved.update({(c, 'exec'): c.exec for c in (ui_storage.PackageDialog, ui_storage.ImportDialog, ui_storage.TrashDialog, ui_storage.VersionsDialog)})
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(picks.pop(0)), ''))
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(picks.pop(0)), ''))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(picks.pop(0)))
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: said.append(a[2]) or QMessageBox.Ok)
        QMessageBox.warning = staticmethod(lambda *a, **k: said.append('!' + a[2]) or QMessageBox.Ok)
        QInputDialog.getText = staticmethod(lambda *a, **k: (texts.pop(0), True))
        from PySide6.QtCore import Qt
        only = []
        def pick_only(dlg):
            for i in range(dlg.list.count()):
                it = dlg.list.item(i); it.setCheckState(Qt.Checked if not only or it.data(Qt.UserRole) in only else Qt.Unchecked)
            return QDialog.Accepted
        ui_storage.PackageDialog.exec = pick_only
        ui_storage.ImportDialog.exec = lambda self: QDialog.Accepted
        for c in (ui_storage.TrashDialog, ui_storage.VersionsDialog): c.exec = lambda self: 0
        try:
            app = app_main.make_app(['x'])
            base = Path(tempfile.mkdtemp()); data = base / 'data'; data.mkdir(); FolderPassword.initialise(data, 'pw-synthetic')
            r = StudioCatalog(data, 'pw-synthetic')
            a = r.create('가상 백업 작품', '일반 방송 드라마'); b = r.create('가상 휴지통 작품', '웹드라마')
            w = r.open(a); e = w.add_episode('1회'); s1 = w.add_scene(e, 'S#1 가상 거실'); w.sync_scene(s1, act('가상 처음 문장')); w.save(); w.close()
            w = r.open(b); w.trash(True); w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', str(data))
            self.assertEqual((settings.get('trash_days'), settings.get('trash_auto_delete')), (30, False), '자동 영구 삭제 기본 꺼짐')
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(a, go_editor=False); mw.go('backup'); app.processEvents(); pg = mw.backup
            self.assertEqual(pg.tabs.currentIndex(), 0, 'C안 안전 관리 기본')
            self.assertIn('꺼짐', pg.cards['sync'].text()); self.assertIn('1개', pg.cards['trash'].text()); self.assertEqual(Path(pg.cards['folder'].text().replace('\u200b', '')).resolve(), data.resolve(), 'Windows 짧은 이름(8.3)도 같은 폴더')   # v1.98: 화면 표시에는 줄바꿈 자리(보이지 않는 글자)가 들어감
            self.assertTrue(pg.advice.text())
            mw.grab().save(os.path.join(out, 'backup_dashboard.png'))
            # manual backup -> detail table with tag, verify, restore
            pg.manual(); self.assertNotEqual(pg.cards['backup'].text(), '-')
            pg.tabs.setCurrentIndex(1); app.processEvents(); self.assertEqual(settings.get('backup_view'), 'detail')
            self.assertGreaterEqual(pg.table.rowCount(), 1); pg.table.selectRow(0); pg.verify(); self.assertIn('정상', pg.verify_label.text())
            mw.grab().save(os.path.join(out, 'backup_detail.png'))
            mw.work.sync_scene(s1, act('가상 바뀐 문장')); mw.changed(); mw.flush_all()
            pg.refresh(); idx = next(i for i, x in enumerate(pg.rows) if x['kind'] == 'manual'); pg.table.selectRow(idx); pg.restore()
            self.assertEqual(mw.work.blocks(s1)[0][4], '가상 처음 문장')
            self.assertTrue(any(x['kind'] == 'snapshot' for x in r.backup_details(a)), '복원 전 안전 백업')
            pg.tabs.setCurrentIndex(2); app.processEvents(); mw.grab().save(os.path.join(out, 'backup_device.png')); pg.tabs.setCurrentIndex(0)
            # package export -> import as new copy (default for existing id)
            pkg = base / 'out' / '백업.dsbackup'; pkg.parent.mkdir()
            only.append(a); picks.append(pkg); pg.export_package(); self.assertTrue(pkg.exists())
            self.assertNotIn('가상 백업 작품'.encode(), pkg.read_bytes(), '백업 파일에 제목 평문 없음')
            n_before = len(r.listing()[0]); picks.append(pkg); texts.append('pw-synthetic'); pg.import_package()
            self.assertEqual(len(r.listing()[0]), n_before, '같은 작품·같은 내용은 기본으로 건너뜀 (v1.78)')
            picks.append(pkg); texts.append('wrong-password'); pg.import_package()
            self.assertTrue(any('암호가 다르거나' in x or '복원' in x for x in said))
            # trash dialog: list, restore, typed-title delete, empty with phrase
            td = ui_storage.TrashDialog(mw); self.assertEqual([x['title'] for x in td.rows], ['가상 휴지통 작품'])
            self.assertIn('꺼짐', td.note.text())
            td.search.setText('없는제목'); self.assertEqual(len(td.shown), 0); td.search.setText('')
            td.resize(900, 500); td.show(); app.processEvents(); td.grab().save(os.path.join(out, 'trash_dialog.png'))
            td.table.selectRow(0); texts.append('가상 휴지통'); td.delete(); self.assertTrue(r.path(b).exists(), '제목 불일치 시 삭제 안 함')
            td.table.selectRow(0); td.restore(); self.assertEqual(td.rows, []); self.assertIn(b, [x['id'] for x in r.listing()[0]])
            w = r.open(b); w.trash(True); w.save(); w.close(); td.load()
            td.table.selectRow(0); texts.append('가상 휴지통 작품'); td.delete(); self.assertFalse(r.path(b).exists())
            td.days.setCurrentIndex(td.days.findData(90)); self.assertEqual(settings.get('trash_days'), 90); td.close()
            # versions dialog: save, compare, restore scene, delete
            vd = ui_storage.VersionsDialog(mw); vd.save('가상 1차 원고', '가상 메모'); self.assertEqual(vd.list.count(), 1)
            mw.editor.load_scene(s1); mw.editor.editor.set_rows([(None, 'action', None, '', '가상 수정 문장', None)]); mw.editor.flush(); mw.flush_all()
            vd.list.setCurrentRow(0); vd.compare(); self.assertEqual(vd.tree.topLevelItemCount(), 1)
            vd.tree.setCurrentItem(vd.tree.topLevelItem(0)); self.assertIn('가상 처음 문장', vd.text.toPlainText()); self.assertTrue(vd.restore_btn.isEnabled())
            vd.resize(1000, 600); vd.show(); app.processEvents(); vd.grab().save(os.path.join(out, 'versions_dialog.png'))
            vd.restore(); self.assertEqual(mw.work.blocks(s1)[0][4], '가상 처음 문장'); self.assertEqual(mw.editor.editor.rows()[0]['body'], '가상 처음 문장', '편집기도 정본으로 다시 읽음')
            self.assertEqual(vd.list.count(), 2, "'복원 전 자동 보관' 버전 추가")
            vd.list.setCurrentRow(1); vd.delete(); self.assertEqual(vd.list.count(), 1); vd.close()
            # storage location move: copy -> verify -> switch -> confirmed removal
            dst = base / 'new-data'; picks.append(dst); pg.move_folder()
            self.assertEqual(Path(mw.store.root).resolve(), dst.resolve()); self.assertEqual(settings.get('data_folder'), str(dst))
            self.assertEqual(mw.work.id, a); self.assertEqual(mw.work.blocks(s1)[0][4], '가상 처음 문장')
            self.assertFalse(any(p.name.endswith('.vault') for p in data.iterdir()), '확인 후 원래 위치 파일 정리')
            self.assertFalse(any('!' in x for x in said if '저장 위치' in x))
        finally:
            for (c, n), v in saved.items(): setattr(c, n, v)


if __name__ == '__main__':
    unittest.main()
