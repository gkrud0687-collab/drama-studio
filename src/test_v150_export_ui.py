"""v1.50 대본 출력·양식 화면 (synthetic data only)."""
import os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class ExportUi(unittest.TestCase):
    def test_export_and_templates(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core, ui_export
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        from PySide6.QtCore import Qt
        dest = Path(tempfile.mkdtemp()); picks = []
        orig = (ui_export.QFileDialog.getSaveFileName, ui_export.QFileDialog.getOpenFileName, ui_export.QMessageBox.question, ui_export.QMessageBox.exec)
        ui_export.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(picks.pop(0)), ''))
        ui_export.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(picks.pop(0)), ''))
        ui_export.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        conflict = []
        def fake_exec(box):
            conflict.append(box.text()); box._clicked = box.defaultButton(); return 0
        ui_export.QMessageBox.exec = fake_exec
        orig_clicked = ui_export.QMessageBox.clickedButton
        ui_export.QMessageBox.clickedButton = lambda box: box._clicked
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic')
            r = StudioCatalog(data, 'pw-synthetic'); wid = r.create('가상 출력 작품', '일반 방송 드라마'); w = r.open(wid)
            c = w.add_character('가상인물 가'); e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
            s1 = w.add_scene(e1, '카페 / 내부 / 밤'); s2 = w.add_scene(e2, '옥상 / 외부 / 낮')
            body = [{'id': None, 'kind': 'action', 'body': '가상 지문 문장이 이어진다. ' * 4, 'speaker': None, 'label': ''},
                    {'id': None, 'kind': 'dialogue', 'body': '가상 대사가 길게 이어져 다음 줄로 넘어간다. ' * 3, 'speaker': c, 'label': ''}]
            w.sync_scene(s1, body * 20); w.sync_scene(s2, body * 2); w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(wid, go_editor=False); mw.go('export'); app.processEvents(); pg = mw.export
            before = [mw.work.blocks(s) for s in (s1, s2)]
            self.assertEqual(pg.tree.topLevelItemCount(), 2); self.assertEqual(pg.tpl.currentData(), 'builtin:1')
            pg.preview(); app.processEvents(); full = pg.lay.pages; self.assertGreater(full, 1); self.assertIn(f'{full}쪽', pg.info.text())
            mw.grab().save(os.path.join(out, 'export_preview.png'))
            # select only episode 2
            pg.tree.topLevelItem(0).setCheckState(0, Qt.Unchecked); pg.preview(); self.assertEqual(pg.lay.pages, 1)
            self.assertEqual(pg.selection(), (None, {s2}))
            # PDF / DOCX / TXT to user-picked path, conflict -> new name by default
            for i, (fmt, ext) in enumerate((('pdf', '.pdf'), ('docx', '.docx'), ('txt', '.txt'))):
                pg.fmt.setCurrentIndex(i); picks.append(dest / ('대본' + ext)); pg.export()
                self.assertTrue((dest / ('대본' + ext)).exists())
            self.assertTrue((dest / '대본.pdf').read_bytes().startswith(b'%PDF'))
            self.assertIn('옥상', (dest / '대본.txt').read_text(encoding='utf-8')); self.assertNotIn('카페', (dest / '대본.txt').read_text(encoding='utf-8'))
            self.assertIn('가상 대사', zipfile.ZipFile(dest / '대본.docx').read('word/document.xml').decode())
            pg.fmt.setCurrentIndex(2); picks.append(dest / '대본.txt'); pg.export()
            self.assertTrue(conflict); self.assertTrue((dest / '대본 (2).txt').exists(), 'conflict -> new name default')
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ['대본 (2).txt', '대본.docx', '대본.pdf', '대본.txt'], 'no temp files left, only chosen folder')
            # template tab: builtin read-only, duplicate, edit, save, use, export/import
            pg.tabs.setCurrentIndex(1); app.processEvents()
            self.assertFalse(pg.save_btn.isEnabled())
            pg.dup_template(); new = pg.edit_id; self.assertFalse(new.startswith('builtin:')); self.assertTrue(pg.save_btn.isEnabled())
            self.assertEqual(pg.form_values()['font'], 'Malgun Gothic', 'font name kept even if not installed here')
            pg.fields['name'].setText('가상 내 양식'); pg.fields['font_pt'].setValue(14); pg.fields['speaker_layout'].setCurrentIndex(1); pg.save_template()
            t = mw.work.template(new); self.assertEqual((t['name'], t['font_pt'], t['speaker_layout']), ('가상 내 양식', 14, 'above_left'))
            pg.preview_template(); self.assertFalse(pg.tpl_img.pixmap().isNull())
            mw.grab().save(os.path.join(out, 'template_editor.png'))
            pg.use_template(); self.assertEqual(mw.work.current_template_id(), new)
            tf = dest / 'mine.dstemplate'; picks.append(tf); pg.export_template(); self.assertTrue(tf.exists())
            picks.append(tf); n_before = len(mw.work.templates()); pg.import_template(); self.assertEqual(len(mw.work.templates()), n_before + 1)
            bad = dest / 'bad.dstemplate'; bad.write_text('{"format":"drama-studio-template","version":1,"name":"x","cmd":"run"}', encoding='utf-8')
            warned = []; orig_w = ui_export.QMessageBox.warning; ui_export.QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]))
            picks.append(bad); pg.import_template(); ui_export.QMessageBox.warning = orig_w
            self.assertEqual(len(mw.work.templates()), n_before + 1); self.assertTrue(warned)
            pg.tlist.setCurrentRow([pg.tlist.item(i).data(Qt.UserRole) for i in range(pg.tlist.count())].index(new)); pg.trash_template()
            self.assertNotIn(new, mw.work.templates())
            self.assertEqual([mw.work.blocks(s) for s in (s1, s2)], before, 'manuscript unchanged by output/templates')
            self.assertNotIn('가상', settings.path.read_text(encoding='utf-8'))
            self.assertTrue(mw.flush_all()); mw.close()
        finally:
            (ui_export.QFileDialog.getSaveFileName, ui_export.QFileDialog.getOpenFileName, ui_export.QMessageBox.question, ui_export.QMessageBox.exec) = orig
            ui_export.QMessageBox.clickedButton = orig_clicked
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
