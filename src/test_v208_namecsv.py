"""v2.08 이름 모음집 CSV 가져오기(03-10): 내보낸 CSV 되읽기·인코딩·한도·수식 방지 표시 제거. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import nameview as nv


class Data(unittest.TestCase):
    def test_roundtrip(self):
        rows = [{'name': '가상 하나', 'meaning': '첫째', 'status': '사용 중', 'tags': ['가상', '시험'], 'favorite': True, 'gender': '여', 'former_names': ['옛이름']},
                {'name': '=가상 수식', 'meaning': '+더하기', 'status': '보관'}]
        raw = nv.export_bytes(rows, ['name', 'meaning', 'status', 'tags', 'gender', 'former_names', 'favorite'], 'csv')
        got, skipped = nv.parse_csv(raw); self.assertEqual(skipped, 0)
        self.assertEqual((got[0]['name'], got[0]['status'], got[0]['tags'], got[0]['favorite'], got[0]['former_names']), ('가상 하나', '사용 중', ['가상', '시험'], True, ['옛이름']))
        self.assertEqual(got[1]['status'], '보관')

    def test_cleaning(self):
        csv_text = '이름,뜻,사용 상태,알 수 없는 열\r\n가상 하나,뜻,엉뚱한 상태,x\r\n,뜻만 있음,,x\r\n\'=가상 수식,\'+값,보관,y\r\n\r\n'
        got, skipped = nv.parse_csv(csv_text.encode('utf-8'))
        self.assertEqual([g['name'] for g in got], ['가상 하나', '=가상 수식']); self.assertEqual(skipped, 1)
        self.assertEqual(got[0]['status'], '미사용'); self.assertEqual(got[1]['meaning'], '+값'); self.assertNotIn('알 수 없는 열', got[0])
        self.assertEqual(nv.parse_csv(csv_text.encode('cp949'))[0][0]['name'], '가상 하나')                  # 한글 Windows CSV
        self.assertEqual(nv.parse_csv(('﻿' + csv_text).encode('utf-8'))[0][0]['name'], '가상 하나')       # BOM

    def test_limits(self):
        for bad in (b'', b'a,b\r\n1,2\r\n', b'\xff\xfe\xfa\xfb\x00', 'x' * (nv.MAX_IMPORT_BYTES + 1), None, '이름\n' + '가\n' * (nv.MAX_IMPORT_ROWS + 1)):
            with self.assertRaises(ValueError): nv.parse_csv(bad if isinstance(bad, (bytes, type(None))) else bad.encode('utf-8'))


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_import(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_names
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        st = DeviceSettings(); st.set('data_folder', d)
        src = os.path.join(tempfile.mkdtemp(), '이름.csv')
        with open(src, 'wb') as fh: fh.write(nv.export_bytes([{'name': '가상 하나', 'status': '사용 중'}, {'name': '가상 둘'}], ['name', 'status'], 'csv'))
        before = open(src, 'rb').read()
        orig = ui_names.confirm; ui_names.confirm = lambda *a, **k: True
        mw = app_main.MainWindow(r, st); mw.resize(1500, 900); mw.show(); app.processEvents()
        try:
            mw.go('names'); app.processEvents(); pg = mw.names
            pg.import_csv(src); app.processEvents()
            self.assertEqual(sorted(x['name'] for x in pg.book.rows()), ['가상 둘', '가상 하나'])
            self.assertEqual(open(src, 'rb').read(), before)                                               # 원본 파일은 그대로
            pg.import_csv(src); app.processEvents(); self.assertEqual(len(pg.book.rows()), 4)              # 같은 이름은 중복으로 표시되며 추가됨
        finally:
            ui_names.confirm = orig; mw.close()


if __name__ == '__main__':
    unittest.main()
