"""v2.0 3차: 첫 화면 책장(My Works) — 표지·제목만, 한 번 누르면 정보 패널, 두 번 누르면 열기, 새 작품 칸, 도구 접기."""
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
        # 한 번 누르면 선택 → 정보 패널
        rect = cv.slot_rect(1, n, left); QTest.mouseClick(cv, Qt.LeftButton, Qt.NoModifier, rect.center()); app.processEvents()
        self.assertEqual(hp.selected(), hp.shelf.item_ids()[1]); self.assertFalse(hp.detail_panel.isHidden())
        # 두 번 누르면 작품 상세 화면, '집필 열기'는 기존 열기, 돌아가기는 책장
        n, left, bw, rows, h = cv.metrics(); rect = cv.slot_rect(1, n, left); QTest.mouseDClick(cv, Qt.LeftButton, Qt.NoModifier, rect.center()); app.processEvents()
        self.assertEqual(hp.view_stack.currentIndex(), 1); dv = hp.detail_view; self.assertEqual(dv.wid, hp.shelf.item_ids()[1])
        self.assertIn('가상 작품', dv.title.text()); self.assertEqual((dv.cover.width(), dv.cover.height()), (208, 312)); self.assertEqual(dv.tabs.count(), 3)
        opened = []; hp.openWork.connect(opened.append); dv.open_btn.click(); self.assertEqual(opened, [dv.wid])
        dv.back_btn.click(); self.assertEqual(hp.view_stack.currentIndex(), 0)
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


if __name__ == '__main__':
    unittest.main()
