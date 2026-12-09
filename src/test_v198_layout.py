"""v1.98 전체 디자인 통합(12-16) 1차: 작은 창 대응과 공통 빈 상태 안내.
* 단추 줄 줄바꿈(FlowLayout), 화면을 최소 크기까지 줄여 맞추기(FitScroll), 좁은 창 패널 자동 접기(설정으로 끔).
* 1366×768·1280×720(1920×1080 150%)·1536×864(125%)에서 어떤 화면도 가로 스크롤이 생기지 않는다.
* 빈 목록·검색 결과 없음 안내(EmptyHint), 화면 가리기가 창 크기 바뀌어도 창 전체를 덮는다(가려진 함수 합침). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

SIZES = ((1366, 768), (1280, 720), (1536, 864))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Flow(unittest.TestCase):
    def test_flow_and_fit(self):
        from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLabel, QVBoxLayout
        app = QApplication.instance() or QApplication([])
        from ui_flow import FlowLayout
        w = QWidget(); f = FlowLayout(w); bs = [QPushButton(f'가상 단추 {i}') for i in range(6)]
        for b in bs: f.addWidget(b)
        f.addStretch(); f.addSpacing(10)
        widest = max(b.sizeHint().width() for b in bs)
        self.assertEqual(f.minimumSize().width(), widest)                       # 가장 넓은 단추만큼만 있으면 됨
        self.assertGreater(f.heightForWidth(widest + 5), f.heightForWidth(5000))  # 좁으면 여러 줄
        w.resize(widest + 5, f.heightForWidth(widest + 5)); w.show(); app.processEvents()
        self.assertEqual(len({b.y() for b in bs}), 6)                            # 한 줄에 하나씩
        w.resize(5000, 60); app.processEvents(); self.assertEqual(len({b.y() for b in bs}), 1)
        self.assertEqual(f.count(), 6); f.takeAt(0); self.assertEqual(f.count(), 5)
        w.close()
        # FitScroll: 줄바꿈 글이 있어도 창 높이에 맞춘다(불필요한 세로 스크롤 없음)
        from app_main import FitScroll
        page = QWidget(); v = QVBoxLayout(page); l = QLabel('가상 안내 ' * 80); l.setWordWrap(True); v.addWidget(l); v.addStretch()
        sa = FitScroll(page); sa.resize(800, 600); sa.show(); app.processEvents(); app.processEvents()
        self.assertLessEqual(page.height(), sa.maximumViewportSize().height()); self.assertLessEqual(page.width(), sa.maximumViewportSize().width())
        self.assertFalse(sa.verticalScrollBar().isVisible()); self.assertFalse(sa.horizontalScrollBar().isVisible())
        sa.resize(200, 120); app.processEvents(); app.processEvents()
        self.assertTrue(sa.verticalScrollBar().isVisible())                       # 최소보다 작으면 스크롤
        sa.close()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Window(unittest.TestCase):
    def test_small_screens(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = os.path.join(tempfile.mkdtemp(), 'VirtualLongFolderName' * 6); os.makedirs(d)   # 긴 경로(Windows 임시 폴더처럼)도 화면 폭을 늘리지 않아야 함
        FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 화면 작품', '웹드라마'); w = r.open(wid); e = w.add_episode('1회'); w.add_scene(e, 'S#1. 가상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); self.assertTrue(st.get('panel_auto_fold')); self.assertTrue(st.get('panel_page_default')); st.set('panel_page_default', False)   # 이 시험은 옛 방식(모든 화면에 좌우 패널)의 접힘을 확인
        mw = app_main.MainWindow(r, st); mw.show(); mw.open_work(wid); app.processEvents()
        shot = os.environ.get('DRAMA_SHOT_DIR')
        try:
            for key, pg in mw.pages.items():        # Windows 글꼴이 더 넓다(Linux 831 → Windows 896). 1280×720에서 두 패널 접은 가운데 폭 약 1000
                mw.go(key); app.processEvents(); self.assertLessEqual(pg.minimumSizeHint().width(), 960, f'{key} 최소 폭')
            for W, H in SIZES:
                mw.resize(W, H); app.processEvents()
                for key in mw.pages:
                    mw.go(key); app.processEvents(); app.processEvents()
                    sa = mw.stack._wrap[mw.pages[key]]
                    self.assertLessEqual(mw.pages[key].width(), sa.maximumViewportSize().width(), f'{key} {W}x{H}: 가로 스크롤 (사이드바 {mw.menu_panel.width()}, 패널 {mw.detail.isVisible()}/{mw.reference.isVisible()}, 분할 {mw.split.sizes()}, 최소 {mw.pages[key].minimumSizeHint().width()})')
                    if shot and (W, H) == (1366, 768): mw.grab().save(os.path.join(shot, f'v198_{key}_1366.png'))
            self.assertLessEqual(mw.minimumSizeHint().width(), 1000)               # 상태줄 글이 창 최소 폭을 늘리지 않음
            mw.resize(1366, 768); mw.go('home'); app.processEvents()
            self.assertIn('reference', mw.folded); self.assertTrue(mw.st_fold.isVisible()); self.assertFalse(mw.reference.isVisible())
            self.assertTrue(st.get('show_reference'))                               # 작가 설정은 그대로
            mw.go('write'); app.processEvents(); self.assertTrue(mw.detail.isVisible())   # 집필 화면 회차·씬 패널은 접지 않음
            mw.resize(1920, 1080); mw.go('home'); app.processEvents(); app.processEvents()
            mw.fit_panels(); self.assertEqual(mw.folded, []); self.assertTrue(mw.reference.isVisible())   # 넓으면 다시 펼침
            mw.resize(1366, 768); app.processEvents(); mw.go('characters'); app.processEvents()
            st.set('panel_auto_fold', False); mw.fit_panels(); self.assertEqual(mw.folded, []); self.assertTrue(mw.reference.isVisible())
            mw.pages['characters'].profile_box.show(); app.processEvents()             # 2026-12-09: 인물 자세한 내용 칸은 누를 때만 열림 → 연 상태에서 확인
            st.set('panel_auto_fold', True); mw.fit_panels(); self.assertTrue(mw.folded)
            mw.toggle_panel('reference'); self.assertTrue(mw.reference.isVisible()); self.assertEqual(mw.folded, [])   # 직접 펼치면 이 화면에선 접지 않음
            # 화면 가리기: 창 크기를 바꿔도 창 전체를 덮음
            mw.cover_screen(); mw.resize(1500, 900); app.processEvents(); self.assertEqual(mw._cover.geometry(), mw.rect()); mw.uncover_screen()
            # 빈 목록 안내
            cp = mw.characters; mw.go('characters'); app.processEvents()
            self.assertEqual(cp.list.count(), 0); self.assertIn('인물 추가', cp.list._empty_hint.text())
            cp.search.setText('없는 가상 이름'); app.processEvents(); self.assertIn('검색 결과가 없습니다', cp.list._empty_hint.text())
            cp.search.setText(''); mw.work.add_character('가상 하나'); cp.refresh(); self.assertEqual(cp.list._empty_hint.text(), '')
            mw.go('notes'); app.processEvents(); self.assertIn('새 메모', mw.notes.memos._empty_hint.text())
            self.assertIn('아직 할 일이 없습니다', mw.notes.todos._empty_hint.text())
            mw.go('timeline'); app.processEvents(); self.assertIn('사건 추가', mw.timeline.table._empty_hint.text())
            mw.go('planning'); app.processEvents(); self.assertIn('새 자료', mw.planning.cards._empty_hint.text())
            mw.characters.list.viewport().grab()                                    # 안내 그리기가 오류 없이 끝남
        finally:
            mw.close()


if __name__ == '__main__':
    unittest.main()
