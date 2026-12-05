"""v2.07 인물 사용자 정의 항목(3-2): 30개까지·복제·영구 삭제와 함께·기기 설정에 남지 않음. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 인물 항목', '웹드라마'); self.w = self.r.open(self.wid); self.c = self.w.add_character('가상 하나')

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_fields(self):
        w = self.w; c = self.c
        w.set_char_fields(c, [{'name': '좌우명', 'value': '가상 문구'}, {'name': ' 소지품 ', 'value': ''}])
        self.assertEqual(w.char_fields(c), [{'name': '좌우명', 'value': '가상 문구'}, {'name': '소지품', 'value': ''}])
        for bad in ([{'name': '', 'value': 'x'}], [{'name': 'a\nb', 'value': ''}], [{'name': 'x' * 41, 'value': ''}], [{'name': 'a', 'value': 'v' * 2001}],
                    [{'name': 'a'}], [{'name': 1, 'value': ''}], [{'name': 'a', 'value': ''}] * 31, 'x', None):
            with self.assertRaises(ValueError): w.set_char_fields(c, bad)
        self.assertEqual(len(w.char_fields(c)), 2)                                                           # 실패하면 그대로
        w.set_char_fields(c, [{'name': 'a', 'value': ''}] * 30); self.assertEqual(len(w.char_fields(c)), 30)
        w.set_char_fields(c, [{'name': '좌우명', 'value': '가상 문구'}])
        c2 = w.add_character('가상 둘'); w.set_char_fields(c2, [{'name': '혈액형 메모', 'value': ''}])
        self.assertEqual(w.char_field_names(), ['좌우명', '혈액형 메모'])
        dup = w.duplicate_character(c); self.assertEqual(w.char_fields(dup), w.char_fields(c))
        with self.assertRaises(ValueError): w.set_char_fields('0' * 32, [])
        w.save(); w.close(); w = self.w = self.r.open(self.wid); self.assertEqual(w.char_fields(c)[0]['name'], '좌우명')

    def test_purge_removes(self):
        w = self.w; c = w.add_character('가상 삭제'); w.set_char_fields(c, [{'name': '메모', 'value': '지워질 글'}])
        w.trash_character(c, confirmed=True)
        w.purge_character(c, '가상 삭제', confirmed=True)
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM char_field WHERE cid=?', (c,)).fetchone()[0], 0)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_tab(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 인물 탭', '웹드라마'); w = r.open(wid); a = w.add_character('가상 하나'); b = w.add_character('가상 둘'); w.set_char_fields(b, [{'name': '소지품', 'value': '가방'}]); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        orig = QMessageBox.warning; warned = []; QMessageBox.warning = staticmethod(lambda *a_, **k: warned.append(a_[2]))
        mw = app_main.MainWindow(r, st); mw.resize(1500, 900); mw.show(); app.processEvents()
        try:
            mw.open_work(wid, go_editor=False); mw.go('characters'); app.processEvents(); pg = mw.characters
            pg.cid = a; pg._fill_tabs(); tab = pg.fields_tab
            self.assertEqual(tab.table.rowCount(), 0); tab.load_names(); self.assertEqual(tab.table.item(0, 0).text(), '소지품')
            tab.table.item(0, 1).setText('가상 값'); tab.add_row(); tab.table.item(1, 1).setText('이름 없음'); tab.apply()
            self.assertTrue(warned); self.assertEqual(mw.work.char_fields(a), [])                              # 이름 없는 줄이 있으면 저장 안 함
            tab.table.setCurrentCell(1, 0); tab.remove_row(); tab.apply()
            self.assertEqual(mw.work.char_fields(a), [{'name': '소지품', 'value': '가상 값'}])
            st.save(); text = open(os.path.join(os.environ['DRAMA_STUDIO_SETTINGS_DIR'], 'device.json'), encoding='utf-8').read(); self.assertNotIn('가상 값', text)
        finally:
            QMessageBox.warning = orig; mw.close()


if __name__ == '__main__':
    unittest.main()
