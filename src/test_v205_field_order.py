"""v2.05 홈 표시 항목 순서(2-3·12-5 목록 열 순서): 작가가 정한 순서로 보이고 기기 설정에 항목 키만 저장. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class Data(unittest.TestCase):
    def test_clean(self):
        from device_settings import DeviceSettings
        d = tempfile.mkdtemp()
        Path(d, 'device.json').write_text(json.dumps({'home_field_order': ['tags', 'bad', 'type', 'tags', 7, 'author']}), encoding='utf-8')
        self.assertEqual(DeviceSettings(d).get('home_field_order'), ['tags', 'type', 'author'])


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_order(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        r.create('가상 순서 작품', '웹드라마')
        st = DeviceSettings(); st.set('data_folder', d); st.set('home_fields', ['type', 'genre', 'status'])
        mw = app_main.MainWindow(r, st); mw.show(); app.processEvents(); hp = mw.home
        orig = QDialog.exec
        try:
            hv = hp.view_mode; hv.setCurrentIndex(hv.findData('gallery')); hp.refresh(); app.processEvents()
            lines = lambda: hp.works.item(0).text().split('\n')[1:]
            self.assertEqual(lines(), ['웹드라마', '장르 미정', '기획 중'])
            def fake(dlg):
                _d, lst, move = hp._order_dialog; lst.setCurrentRow(2); move(-2)        # 진행 상태를 맨 위로
                return QDialog.Accepted
            QDialog.exec = fake
            hp.order_fields(); app.processEvents()
            self.assertEqual(lines(), ['기획 중', '웹드라마', '장르 미정']); self.assertEqual(st.get('home_field_order')[:3], ['status', 'type', 'genre'])
            st.set('home_fields', ['type', 'genre', 'status', 'chars']); hp.fill()                # 새 항목은 기본 순서로 뒤에
            self.assertEqual(lines()[:3], ['기획 중', '웹드라마', '장르 미정'])
            hp._reset_field_order(QDialog()); self.assertEqual(lines()[:3], ['웹드라마', '장르 미정', '기획 중']); self.assertEqual(st.get('home_field_order'), [])
            st.save(); text = Path(os.environ['DRAMA_STUDIO_SETTINGS_DIR'], 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상 순서 작품', text)
        finally:
            QDialog.exec = orig; mw.close()


if __name__ == '__main__':
    unittest.main()
