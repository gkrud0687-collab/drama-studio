"""UI 불만 14건 수정: 이전/다음 화면 단추, 사이드바 아이콘 단추, 메뉴 단추·탭 스크롤 단추 스타일, 회차 카드 폭 맞춤, 표지 칸, 카드 위쪽 정렬, 인물 사진 가운데."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class Ui(unittest.TestCase):
    def test_all(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtCore import Qt
        from ui_theme import APP_VERSION, stylesheet, palette, THEME_NAMES
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 작품', '일반 방송 드라마'); w = r.open(wid); e = w.add_episode('1회')
        for i in range(4): w.add_scene(e, f'S#{i + 1}. 가상 장소')
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1280, 720); mw.show(); mw.open_work(wid); app.processEvents()
        self.assertNotEqual(APP_VERSION, '1.66-dev'); self.assertIn(APP_VERSION, mw.windowTitle())
        # 이전/다음 화면 단추
        mw.go('episodes'); mw.go('characters'); app.processEvents()
        self.assertTrue(mw.btn_back.isEnabled()); self.assertFalse(mw.btn_fwd.isEnabled())
        mw.btn_back.click(); app.processEvents(); self.assertEqual(mw.current_key(), 'episodes'); self.assertTrue(mw.btn_fwd.isEnabled())
        mw.btn_fwd.click(); app.processEvents(); self.assertEqual(mw.current_key(), 'characters')
        # 아이콘 단추(글자 기호 아님)
        for b in (mw.btn_back, mw.btn_fwd, mw.btn_detail, mw.btn_ref, mw.help_btn):
            self.assertFalse(b.icon().isNull()); self.assertEqual(b.text(), '')
        # 회차 카드가 목록 폭을 넘지 않는다(1280×720)
        mw.go('episodes'); app.processEvents(); pg = mw.pages['episodes']
        for lst in (pg.ep_cards, pg.sc_cards):
            lst.fit_grid(); self.assertLessEqual(lst.gridSize().width(), max(lst.viewport().width(), 162) + 1, lst.gridSize())
        # 표지 칸: 작품을 고르기 전에는 숨김
        mw.go('home'); hp = mw.pages['home']; hp.clear_selection();   # 작품을 연 상태의 '작품 관리'는 작품 정보 화면이 먼저 → 목록 쪽 확인
        hp.show_detail(); app.processEvents()
        self.assertFalse(hp.cover_lbl.isVisibleTo(hp))
        hp.works.setCurrentRow(0); hp.works.item(0).setSelected(True); hp.show_detail(); self.assertTrue(hp.cover_lbl.isVisibleTo(hp))
        # 카드 위쪽 정렬(끝에 늘어나는 빈칸)
        for k in ('last', 'today', 'memo'):
            lay = hp.home_cards[k].layout(); self.assertTrue(lay.itemAt(lay.count() - 1).spacerItem() is not None, k)
        # 대본 집필 이전 화면 단추 + 사이드바 그림
        mw.go('write'); app.processEvents(); self.assertTrue(mw.editor.back_btn.isVisibleTo(mw.editor)); self.assertFalse(mw.editor.back_btn.icon().isNull())
        self.assertTrue(hasattr(mw, 'side_deco'))
        # 스타일 규칙
        css = stylesheet(palette(next(iter(THEME_NAMES)), 'light'), 14, False, '', '')
        for needle in ('QToolButton[popupMode="2"]', 'QTabBar QToolButton', 'QToolButton::menu-indicator', 'combobox-popup: 0', 'QSplitter::handle', 'QSpinBox::up-button'):
            self.assertIn(needle, css)


if __name__ == '__main__': unittest.main()
