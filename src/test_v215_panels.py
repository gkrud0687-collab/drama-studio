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
        mw.go('home'); app.processEvents(); h = mw.home
        self.assertIn('', h._chip_btns); self.assertEqual(h._chip_btns[''].text(), '전체 (1)')
        st_name = h._rows[next(iter(h._rows))]['status']; self.assertIn(st_name, h._chip_btns)
        h._set_chip(st_name); self.assertEqual(h.works.count(), 1); h._set_chip(st_name); self.assertEqual(h._chip, '')   # 같은 칩을 다시 누르면 전체
        mw.go('write'); mw.refresh_progress(); self.assertTrue(mw.st_prog.isVisible()); self.assertEqual(mw.st_prog.value(), 0)      # 완료 회차 0
        mw.close()


if __name__ == '__main__': unittest.main()
