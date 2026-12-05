"""v2.15 UI 개정 1단계: 화면별 보조 패널(대본 집필만 기본 열림, 다른 화면은 기본 접힘, 연 상태는 화면별 기억), 메뉴 순서·이름. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class Panels(unittest.TestCase):
    def test_per_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from ui_theme import MENUS
        self.assertEqual([k for k, _n, _i in MENUS][:3], ['home', 'write', 'episodes']); self.assertEqual(len(MENUS), 13)
        app = app_main.make_app(['x']); d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 패널 작품', '웹드라마'); w = r.open(wid); e = w.add_episode('1회'); w.add_scene(e, 'S#1. 가상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1920, 1080); mw.show(); mw.open_work(wid); app.processEvents()
        mw.go('write'); app.processEvents(); self.assertTrue(mw.detail.isVisible() and mw.reference.isVisible())
        mw.go('names'); app.processEvents(); self.assertFalse(mw.detail.isVisible() or mw.reference.isVisible())
        mw.toggle_panel('reference'); app.processEvents(); self.assertTrue(mw.reference.isVisible()); self.assertTrue(mw.btn_ref.isChecked())
        mw.go('characters'); app.processEvents(); self.assertFalse(mw.reference.isVisible())          # 화면마다 따로 기억
        mw.go('names'); app.processEvents(); self.assertTrue(mw.reference.isVisible())
        self.assertEqual(st.get('panel_by_page'), {'names': {'reference': True}}); self.assertTrue(st.get('show_reference'))
        mw.close()


if __name__ == '__main__': unittest.main()
