"""v2.0 3차: 첫 화면 책장(My Works) — 표지·제목만, 시작 화면(책장만), 한 번 누르면 작품 열고 정보 화면, 새 작품 칸, 도구 접기."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class Logic(unittest.TestCase):
    def test_columns_and_cover_index(self):
        from ui_shelf import columns, cover_index
        self.assertEqual(columns(1000), 4); self.assertEqual(columns(720), 4); self.assertEqual(columns(600), 3); self.assertEqual(columns(100), 1)
        self.assertEqual(cover_index({'cover': 'auto:2', 'id': 'x'}), 2); self.assertIn(cover_index({'cover': '', 'id': 'ab' * 16}), (1, 2, 3, 4))


class Ui(unittest.TestCase):
    def test_home_bookshelf(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from PySide6.QtCore import Qt, QPoint, QEvent
        from PySide6.QtTest import QTest
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        ids = [r.create(f'가상 작품 {i}', '웹드라마') for i in range(5)]
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1280, 720); mw.show(); app.processEvents(); hp = mw.home; hp.refresh(); app.processEvents()
        self.assertEqual(st.get('home_view'), 'bookshelf'); self.assertEqual(hp.works_stack.currentIndex(), 1)
        self.assertEqual(len(hp.shelf.item_ids()), 5)                                        # 작품 5권 + 새 작품 칸
        self.assertTrue(hp.sb.isHidden()); self.assertTrue(hp.detail_panel.isHidden())  # 검색 도구·정보 패널은 접혀 있음
        cv = hp.shelf.canvas; n, left, bw, rows, h = cv.metrics(); self.assertEqual((n, rows), (4, 2))
        # 시작 화면: 메뉴·패널·탭 없이 책장만
        self.assertTrue(mw._start_mode); self.assertTrue(mw.menu_panel.isHidden()); self.assertTrue(mw.detail.isHidden()); self.assertTrue(mw.reference.isHidden())
        self.assertEqual(mw.stage_root.stage, 'start'); self.assertTrue(hp.shelf.canvas.painted)          # 그림 배경(라이트 기본 테마)
        # 한 번 누르면 그 작품을 열고 메뉴가 보이며 작품 정보(상세) 화면
        rect = cv.slot_rect(1, n, left); wid = hp.shelf.item_ids()[1]; QTest.mouseClick(cv, Qt.LeftButton, Qt.NoModifier, rect.center()); app.processEvents()
        self.assertEqual(mw.work.id, wid); self.assertFalse(mw._start_mode); self.assertFalse(mw.menu_panel.isHidden())
        self.assertIs(mw.stack.currentWidget(), hp); self.assertEqual(hp.view_stack.currentIndex(), 1); dv = hp.detail_view; self.assertEqual(dv.wid, wid)
        self.assertEqual(mw.stage_root.stage, 'detail'); self.assertFalse(dv.shelf_lbl.isHidden())
        self.assertIn('가상 작품', dv.title.text()); self.assertEqual((dv.cover.width(), dv.cover.height()), (208, 312)); self.assertEqual(dv.tabs.count(), 3)
        # '집필 열기': 이미 연 작품이라 다시 열지 않고 집필 화면으로
        dv.open_btn.click(); app.processEvents(); self.assertIs(mw.stack.currentWidget(), mw.editor); self.assertEqual(mw.work.id, wid)
        self.assertIsNone(mw.stage_root.stage)                                                          # 집필 화면은 그림 배경 없음
        # 메뉴 '작품 관리' = 지금 연 작품 정보
        mw.go('home'); app.processEvents(); self.assertEqual(hp.view_stack.currentIndex(), 1); self.assertFalse(mw._start_mode)
        # 시작 화면 단추 → 다시 책장만(열린 작품은 그대로)
        mw.start_btn.click(); app.processEvents(); self.assertTrue(mw._start_mode); self.assertTrue(mw.menu_panel.isHidden()); self.assertEqual(hp.view_stack.currentIndex(), 0); self.assertEqual(mw.work.id, wid)
        # 상세의 '← 나의 작품'도 시작 화면으로
        n, left, bw, rows, h = cv.metrics(); QTest.mouseClick(cv, Qt.LeftButton, Qt.NoModifier, cv.slot_rect(1, n, left).center()); app.processEvents()
        self.assertFalse(mw._start_mode); dv.back_btn.click(); app.processEvents(); self.assertTrue(mw._start_mode); self.assertEqual(hp.view_stack.currentIndex(), 0)
        # 다른 작품을 고르면 그 작품으로 바뀜
        n, left, bw, rows, h = cv.metrics(); QTest.mouseClick(cv, Qt.LeftButton, Qt.NoModifier, cv.slot_rect(0, n, left).center()); app.processEvents()
        self.assertEqual(mw.work.id, hp.shelf.item_ids()[0]); mw.show_start(); app.processEvents()
        # 키보드로 고르면 정보 패널(기존 선택 기능)
        cv.setFocus(); QTest.keyClick(cv, Qt.Key_Right); app.processEvents(); self.assertIsNotNone(hp.selected()); self.assertFalse(hp.detail_panel.isHidden())
        # 새 작품 칸
        called = []; hp.new_work = lambda: called.append(1); hp.shelf.newRequested.disconnect(); hp.shelf.newRequested.connect(hp.new_work)
        n, left, bw, rows, h = cv.metrics(); QTest.mouseClick(cv, Qt.LeftButton, Qt.NoModifier, cv.slot_rect(5, n, left).center()); self.assertTrue(called)
        # 정보 패널 닫기 → 책장 복원
        hp.fold.click(); app.processEvents(); self.assertIsNone(hp.selected()); self.assertTrue(hp.detail_panel.isHidden())
        # 더 보기: 도구가 다시 나타남(기능은 그대로)
        hp.tools_btn.setChecked(True); app.processEvents(); self.assertFalse(hp.sb.isHidden()); self.assertFalse(hp.show_trash.isHidden())
        # 다른 보기로 바꿔도 모든 기능 유지
        hp.view_mode.setCurrentIndex(hp.view_mode.findData('list')); app.processEvents(); self.assertEqual(hp.works_stack.currentIndex(), 0); self.assertTrue(hp.works.count() >= 5)
        mw.close()

    def test_info_rows(self):
        from ui_workdetail import info_rows
        rows = dict(info_rows({'type': '웹드라마', 'genre': '', 'status': '집필 중', 'search': {'tags': ['가상']}, 'num': {'episodes': 3, 'target_episodes': 40, 'chars': 1234}, 'characters': 2}, {'ep_no': 5}))
        self.assertEqual((rows['장르'], rows['기획 회차'], rows['글자 수'], rows['키워드'], rows['현재 회차']), ('장르 미정', '40회', '1,234자', '#가상', '5회'))


class Stage(unittest.TestCase):
    def test_assets_and_rules(self):
        os.environ.setdefault('DRAMA_STUDIO_SETTINGS_DIR', tempfile.mkdtemp())
        import app_main; app = app_main.make_app(['x'])
        import ui_stage
        self.assertTrue(ui_stage.available())
        for k, size in (('start', (1920, 1080)), ('detail', (1920, 1080)), ('rack', ui_stage.RACK_SIZE), ('wall_shelf', ui_stage.WALL_SIZE)):
            pm = ui_stage.pix(k); self.assertEqual((pm.width(), pm.height()), size, k)
        class S(dict):
            def get(self, k, d=None): return dict.get(self, k, d)
        self.assertTrue(ui_stage.allowed(S(mode='light', theme='butter_olive')))
        self.assertFalse(ui_stage.allowed(S(mode='dark', theme='butter_olive')))        # 다크 그림은 아직 없음 → 예전 평면 화면
        self.assertFalse(ui_stage.allowed(S(mode='light', theme='other')))
        from ui_shelf import render_book, V2
        from PySide6.QtCore import QSize
        for n in (1, 2, 3, 4): self.assertTrue((V2 / 'pcover' / f'pcover_{n}.png').is_file())
        pm, custom = render_book({'id': 'x', 'title': '가상', 'cover': 'auto:3'}, 'light', QSize(120, 180), '', True); self.assertFalse(custom); self.assertEqual((pm.width(), pm.height()), (120, 180))
        r = ui_stage.cover_fit(ui_stage.pix('start'), 1280, 720); self.assertGreaterEqual(r.width(), 1280 - 1); self.assertGreaterEqual(r.height(), 720 - 1)


if __name__ == '__main__':
    unittest.main()
