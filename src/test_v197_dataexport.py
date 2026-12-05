"""v1.97 자료 출력(09): 인물 프로필 PDF·DOCX·TXT·XLSX·CSV, 작품 기획 PDF·DOCX·TXT.
범위·항목 고르기, 비밀·메모·이미지 기본 제외, CSV 수식 막기, 문서 정보 비우기, 실패 시 작품 그대로. 가상 데이터만."""
import io, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
import dataexport as dx

def png():
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    img = QImage(8, 8, QImage.Format_RGB32); img.fill(QColor('#336699'))
    ba = QByteArray(); b = QBuffer(ba); b.open(QIODevice.WriteOnly); img.save(b, 'PNG'); return bytes(ba)


class Data(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.qapp = QApplication.instance() or QApplication([])
        self.t = tempfile.TemporaryDirectory(); r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.w = r.open(r.create('가상 출력 작품', '웹드라마'))
        self.a = self.w.add_character('가상 하나'); self.b = self.w.add_character('가상 둘')
        self.w.update_profile(self.a, {'A:나이': '27', 'C:직업': '가상 기자', 'F:비밀': '가상 숨긴 과거', 'J:작가 메모': '가상 작가 메모', 'D:성격': '=1+1'})
        self.w.update_profile(self.b, {'A:나이': '30'})

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_char_sections_default_excludes_private(self):
        secs = dx.char_sections(self.w, [self.a, self.b], dx.default_keys())
        self.assertEqual([s['title'] for s in secs], ['가상 하나', '가상 둘'])
        flat = str(secs); self.assertIn('가상 기자', flat); self.assertNotIn('가상 숨긴 과거', flat); self.assertNotIn('가상 작가 메모', flat)
        self.assertIsNone(secs[0]['image'])
        self.assertNotIn('', [v for _, v in secs[0]['rows']])                     # 빈 항목 빼기 기본
        full = dx.char_sections(self.w, [self.b], ['A:나이', 'C:직업'], skip_empty=False)
        self.assertEqual(full[0]['rows'], [('나이', '30'), ('직업', '')])
        both = dx.char_sections(self.w, [self.a], list(dx.default_keys()) + ['F:비밀'])
        self.assertIn('가상 숨긴 과거', str(both))
        self.assertEqual(dx.label('F:성장'), '성장(관계·과거)'); self.assertEqual(dx.label('H:성장'), '성장(서사)')

    def test_table_csv_xlsx(self):
        head, rows = dx.char_table(self.w, [self.a, self.b], ['A:이름', 'A:나이', 'D:성격'])
        self.assertEqual(head, ['이름', '나이', '성격']); self.assertEqual(rows[1], ['가상 둘', '30', ''])
        c = dx.csv_bytes(head, rows); self.assertTrue(c.startswith(b'\xef\xbb\xbf'))
        text = c.decode('utf-8-sig'); self.assertIn("'=1+1", text); self.assertNotIn(',=1+1', text)     # 수식으로 실행 안 됨
        z = zipfile.ZipFile(io.BytesIO(dx.xlsx_bytes(head, rows))); sheet = z.read('xl/worksheets/sheet1.xml').decode()
        self.assertIn('가상 하나', sheet); self.assertNotIn('<f>', sheet)

    def test_txt_docx_pdf(self):
        secs = dx.char_sections(self.w, [self.a], dx.default_keys())
        t = dx.txt_bytes('가상 출력 작품 · 인물', secs).decode('utf-8'); self.assertIn('■ 가상 하나', t); self.assertIn('직업: 가상 기자', t); self.assertIn('\r\n', t)
        raw = dx.docx_bytes('제목', secs); z = zipfile.ZipFile(io.BytesIO(raw))
        core = z.read('docProps/core.xml').decode(); self.assertNotIn('dcterms:created', core); self.assertNotIn('dcterms:modified', core)
        self.assertTrue(all(i.date_time == (2026, 1, 1, 0, 0, 0) for i in z.infolist()))
        from docx import Document
        d = Document(io.BytesIO(raw)); cells = [c.text for t in d.tables for row in t.rows for c in row.cells]
        self.assertIn('가상 기자', cells); self.assertNotIn('가상 숨긴 과거', cells)
        pdf = dx.pdf_bytes('제목', secs); self.assertTrue(pdf.startswith(b'%PDF'))
        with self.assertRaises(ValueError): dx.build('hwp', 'x', secs)

    def test_images_only_when_asked(self):
        self.w.set_main_image(self.a, png())
        self.assertIsNone(dx.char_sections(self.w, [self.a], ['A:나이'])[0]['image'])
        secs = dx.char_sections(self.w, [self.a], ['A:나이'], images=True); self.assertTrue(secs[0]['image'])
        z = zipfile.ZipFile(io.BytesIO(dx.docx_bytes('제목', secs))); self.assertTrue(any(n.startswith('word/media/') for n in z.namelist()))
        self.assertTrue(dx.pdf_bytes('제목', secs).startswith(b'%PDF'))

    def test_plan_sections(self):
        w = self.w; e = w.add_episode('1회')
        w.update_info({'logline': '가상 로그라인'}); w.set_planning_doc('시놉시스', '가상 시놉시스')
        w.update_episode(e, meta={'summary': '가상 1회 줄거리'})
        w.add_material('장소', '가상 카페', '창가'); w.add_material('설정 자료', '가상 비밀 규칙', '숨김', secret=True); w.add_material('자유 메모', '가상 메모', '메모 본문')
        parts = [n for n, on in dx.plan_parts(w) if on]; self.assertNotIn('자유 메모', parts)
        secs = dx.plan_sections(w, parts); flat = str(secs)
        self.assertEqual([s['title'] for s in secs], ['로그라인', '시놉시스', '회차 줄거리', '장소'])
        self.assertNotIn('가상 비밀 규칙', flat); self.assertNotIn('메모 본문', flat)
        secs2 = dx.plan_sections(w, parts + ['자유 메모'], include_secret=True); flat2 = str(secs2)
        self.assertIn('가상 비밀 규칙 (비밀)', flat2); self.assertIn('메모 본문', flat2)
        t = dx.txt_bytes('기획', secs).decode(); self.assertIn('가상 시놉시스', t); self.assertIn('1회: 가상 1회 줄거리', t)
        self.assertTrue(dx.pdf_bytes('기획', secs).startswith(b'%PDF')); dx.docx_bytes('기획', secs)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialogs(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_storage, ui_export
        from app_store import FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 출력 작품', '웹드라마'); w = r.open(wid)
        a = w.add_character('가상 하나'); w.add_character('가상 둘'); w.update_profile(a, {'C:직업': '가상 기자', 'F:비밀': '가상 숨긴 과거'})
        w.add_material('장소', '가상 카페', '창가'); w.add_material('설정 자료', '가상 비밀 규칙', '숨김', secret=True); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); mw.open_work(wid); app.processEvents()
        out = Path(tempfile.mkdtemp()); saved = (QDialog.exec, ui_storage.ask_save_path, QMessageBox.warning, QMessageBox.information, ui_export.safe_write)
        try:
            QDialog.exec = lambda self: 0
            mw.go('characters'); app.processEvents(); cp = mw.characters if hasattr(mw, 'characters') else None
            if cp is None: cp = next(p for p in mw.findChildren(__import__('ui_pages').CharactersPage))
            cp.refresh(); dlg = cp.export_profiles()
            self.assertIn('가상 기자', dlg.view.toPlainText()); self.assertNotIn('가상 숨긴 과거', dlg.view.toPlainText())
            self.assertIn('지금 목록에 보이는 인물 (2명)', [dlg.scope.itemText(i) for i in range(dlg.scope.count())])
            dlg.scope.setCurrentIndex(dlg.scope.count() - 1); self.assertEqual(len(dlg.scope.currentData()), 2)
            self.assertFalse(dlg.images.isChecked())
            dlg.fmt.setCurrentIndex(dlg.fmt.findData('csv')); self.assertFalse(dlg.images.isEnabled()); self.assertIn('2줄', dlg.info.text())
            target = out / '인물.csv'; ui_storage.ask_save_path = lambda *a, **k: target
            self.assertTrue(dlg.save()); text = target.read_text(encoding='utf-8-sig'); self.assertIn('가상 둘', text); self.assertNotIn('가상 숨긴 과거', text)
            shot = os.environ.get('DRAMA_SHOT_DIR')
            dlg.fmt.setCurrentIndex(dlg.fmt.findData('pdf')); dlg.resize(1100, 700); dlg.show(); app.processEvents()
            if shot: dlg.grab().save(os.path.join(shot, 'v197_char_export.png'))
            # 실패: 작품·기존 파일 그대로, 경고
            warned = []; QMessageBox.warning = lambda *a, **k: warned.append(a[2]) or QMessageBox.Ok
            ui_export.safe_write = lambda *a, **k: (_ for _ in ()).throw(OSError('disk full'))
            self.assertFalse(dlg.save()); self.assertTrue(warned and '작품은 바뀌지 않았습니다' in warned[0]); ui_export.safe_write = saved[4]
            # 항목을 직접 고르면 비밀도 넣을 수 있음
            dlg.set_keys(['C:직업', 'F:비밀']); self.assertIn('가상 숨긴 과거', dlg.view.toPlainText())
            infos = []; QMessageBox.information = lambda *a, **k: infos.append(a[2]) or QMessageBox.Ok
            dlg.close()
            # 작품 기획 출력
            mw.go('planning'); app.processEvents()
            from ui_planning import PlanningPage
            pp = next(p for p in mw.findChildren(PlanningPage)); pd = pp.export_plan()
            self.assertIn('가상 카페', pd.view.toPlainText()); self.assertNotIn('가상 비밀 규칙', pd.view.toPlainText())
            pd.secret.setChecked(True); self.assertIn('가상 비밀 규칙 (비밀)', pd.view.toPlainText())
            pd.fmt.setCurrentIndex(pd.fmt.findData('docx')); target2 = out / '기획.docx'; ui_storage.ask_save_path = lambda *a, **k: target2
            self.assertTrue(pd.save()); self.assertTrue(zipfile.is_zipfile(target2))
            if shot: pd.resize(1100, 700); pd.show(); app.processEvents(); pd.grab().save(os.path.join(shot, 'v197_plan_export.png'))
            for i in range(pd.tree.topLevelItemCount()): pd.tree.topLevelItem(i).setCheckState(0, Qt.Unchecked)
            self.assertFalse(pd.save()); self.assertTrue(infos)                         # 내용 없음 안내
            pd.close()
            # 내보내기 화면의 다른 자료 단추
            mw.go('export'); app.processEvents()
            from ui_export import ExportPage
            ep = next(p for p in mw.findChildren(ExportPage)); d1 = ep.export_profiles(); self.assertEqual(len(d1.scope.currentData()), 2); d1.close()
            d2 = ep.export_plan(); self.assertIsNotNone(d2); d2.close()
        finally:
            QDialog.exec, ui_storage.ask_save_path, QMessageBox.warning, QMessageBox.information, ui_export.safe_write = saved
            mw.close()


if __name__ == '__main__':
    unittest.main()
