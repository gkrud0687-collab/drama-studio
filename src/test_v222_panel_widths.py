"""v2.22 패널 너비 기억: 끌어 바꾼 좌·우 패널 너비를 화면마다 기억하고, 창 크기를 바꿔도 가운데만 변한다. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class PanelWidths(unittest.TestCase):
    def test_clean_values(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        from device_settings import DeviceSettings
        st = DeviceSettings(); st.set('panel_widths', {'write': {'detail': 300, 'reference': 5000, 'x': 200}, 'names': 'bad', 3: {}})
        st.save(); st2 = DeviceSettings()
        self.assertEqual(st2.get('panel_widths'), {'write': {'detail': 300}})
        self.assertNotIn('text', repr(st2.get('panel_widths')))       # 숫자만 저장

    def test_remember_per_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x']); d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 너비 작품', '웹드라마'); w = r.open(wid); e = w.add_episode('1회'); w.add_scene(e, 'S#1. 가상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1920, 1080); mw.show(); mw.open_work(wid); app.processEvents()
        mw.go('write'); app.processEvents(); app.processEvents()
        tot = mw.split.width() - mw.split.handleWidth() * 2
        mw._pw_apply = True; mw.split.setSizes([330, tot - 330 - 430, 430]); mw._pw_apply = False; app.processEvents()
        mw._panel_moved(); mw._panel_save()                                   # 끌기 후 저장
        self.assertEqual(st.get('panel_widths')['write'], {'detail': mw.detail.width(), 'reference': mw.reference.width()})
        self.assertTrue(abs(st.get('panel_widths')['write']['detail'] - 330) <= 2)
        mw.go('names'); app.processEvents(); mw.toggle_panel('reference'); app.processEvents(); app.processEvents()
        mw._pw_apply = True; mw.split.setSizes([0, mw.split.width() - 300 - 10, 300]); mw._pw_apply = False
        mw._panel_save()                                                       # 이름 화면은 따로 기억
        self.assertTrue(abs(st.get('panel_widths')['names']['reference'] - 300) <= 2)
        mw.go('write'); app.processEvents(); app.processEvents()
        self.assertTrue(abs(mw.detail.width() - 330) <= 2, mw.detail.width()); self.assertTrue(abs(mw.reference.width() - 430) <= 2, mw.reference.width())
        mw.go('names'); app.processEvents(); app.processEvents()
        self.assertTrue(abs(mw.reference.width() - 300) <= 3, mw.reference.width())
        mw.go('write'); app.processEvents(); app.processEvents()
        mw.resize(1500, 900); app.processEvents(); app.processEvents(); mw.fit_panels(); app.processEvents()
        self.assertTrue(abs(mw.detail.width() - 330) <= 3, mw.detail.width())      # 창을 줄여도 양쪽 패널 너비는 그대로
        self.assertNotIn(wid, repr(st.get('panel_widths')))                    # 작품 정보는 남기지 않음
        mw.close()


if __name__ == '__main__': unittest.main()
