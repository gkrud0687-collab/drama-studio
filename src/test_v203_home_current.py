"""v2.03 작품 목록 표시 항목 '현재 회차'(12-5): 마지막으로 작업한 회차 순번만 이 PC 기록에 남긴다. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import workpos


class Data(unittest.TestCase):
    def test_clean_entry(self):
        wid = 'a' * 32
        self.assertEqual(workpos.clean_entry({'ep_no': 3})['ep_no'], 3)
        for bad in (0, -1, True, 'x', 1.5, 10 ** 9, None):
            self.assertNotIn('ep_no', workpos.clean_entry({'ep_no': bad, 'menu': 'home'}), bad)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_home_field(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 현재 회차', '웹드라마'); w = r.open(wid)
        e1 = w.add_episode('1회'); e2 = w.add_episode('2회'); s2 = w.add_scene(e2, 'S#1. 가상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); st.set('home_fields', ['current'])
        mw = app_main.MainWindow(r, st); mw.show(); app.processEvents()
        try:
            hv = mw.home.view_mode; hv.setCurrentIndex(hv.findData('gallery')); mw.home.refresh(); app.processEvents()
            self.assertIn('현재 회차 기록 없음', mw.home.works.item(0).text())
            mw.open_work(wid, go_editor=True); app.processEvents(); mw.editor.load_scene(s2); app.processEvents()
            mw.remember_pos(); pos = st.get('work_pos')[wid]
            self.assertEqual((pos['scene'], pos['ep_no']), (s2, 2))        # 실제로 열었던 씬이 속한 회차 순번
            st.set('work_pos', {})
            mw.remember_pos(); mw.go('home'); mw.home.refresh(); app.processEvents()
            self.assertIn('현재 2회', mw.home.works.item(0).text())
            st.save(); text = Path(os.environ['DRAMA_STUDIO_SETTINGS_DIR'], 'device.json').read_text(encoding='utf-8')
            self.assertNotIn('가상 현재 회차', text); self.assertNotIn('2회"', text)       # 작품 글자(회차 제목)는 기기 설정에 없음
        finally:
            mw.close()


if __name__ == '__main__':
    unittest.main()
