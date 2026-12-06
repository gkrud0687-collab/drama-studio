import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class DetailPanelTests(unittest.TestCase):
    def setUp(self):
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        self.tmp = tempfile.mkdtemp(); os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        self.app = app_main.make_app(['x'])
        FolderPassword.initialise(self.tmp, 'pw-synthetic'); self.r = StudioCatalog(self.tmp, 'pw-synthetic'); self.r.create('가상 제목 A', '일반 방송 드라마')
        st = DeviceSettings(); st.set('data_folder', self.tmp)
        self.mw = app_main.MainWindow(self.r, st); self.mw.resize(1280, 720); self.mw.show(); self.mw.go('home'); self.app.processEvents()
        self.h = self.mw.home

    def tearDown(self): self.mw.close()

    def test_closed_by_default_and_list_is_wider(self):
        self.assertFalse(self.h.detail_panel.isVisible())
        closed_w = self.h._list_panel.width()
        self.h.works.setCurrentRow(0); self.h.works.itemClicked.emit(self.h.works.item(0)); self.app.processEvents()
        self.assertTrue(self.h.detail_panel.isVisible())
        self.assertGreater(closed_w, self.h._list_panel.width())

    def test_close_button_and_fold_memory(self):
        self.h.works.setCurrentRow(0); self.h.works.itemClicked.emit(self.h.works.item(0)); self.app.processEvents()
        self.h.close_detail.click(); self.app.processEvents(); self.assertFalse(self.h.detail_panel.isVisible())
        self.h.works.itemClicked.emit(self.h.works.item(0)); self.h.fold.click(); self.app.processEvents()
        self.assertTrue(self.app.property('x') is None and self.mw.settings.get('home_detail_folded'))
        self.assertFalse(self.h.detail_body.isVisible())
        self.h.close_detail.click(); self.h.works.itemClicked.emit(self.h.works.item(0)); self.app.processEvents()
        self.assertFalse(self.h.detail_body.isVisible())      # 접힘 상태 기억


if __name__ == '__main__':
    unittest.main()
