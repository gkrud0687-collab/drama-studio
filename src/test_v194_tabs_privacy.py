"""v1.94 시작 화면 종료 단추(2-1·12-4), 작품 탭 단축키 Ctrl+Tab/Ctrl+Shift+Tab/Ctrl+W·이전/다음 화면 Alt+←/→(2-9),
제목·표지 숨김 모드(2-1·2-3·2-8, 화면 표시만·작품 불변), 화면 가리기(11, 잠금·암호화 아님). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import privacy, shortcuts


class Data(unittest.TestCase):
    def test_mask(self):
        r = {'id': 'abcd' + '0' * 28, 'title': '가상 비밀 제목', 'cover': 'image', 'cover_png': b'x', 'author': '가상 작가', 'introduction': '가상 소개',
             'search': {'subtitle': '가상 부제', 'tags': ['가상'], 'author': '가상 작가'}, 'type': '웹드라마'}
        m = privacy.mask_row(r)
        self.assertEqual(m['title'], '숨긴 작품 ABCD'); self.assertEqual((m['cover'], m['cover_png'], m['author'], m['introduction']), ('auto:1', None, '', ''))
        self.assertEqual(m['search'], {'subtitle': '', 'tags': [], 'author': ''}); self.assertEqual(m['type'], '웹드라마')
        self.assertEqual(r['title'], '가상 비밀 제목'); self.assertEqual(r['search']['subtitle'], '가상 부제')     # 원본 그대로
        self.assertNotIn('가상', repr(m).replace('웹드라마', ''))

    def test_shortcut_defaults(self):
        for k, v in (('tab_next', 'Ctrl+Tab'), ('tab_prev', 'Ctrl+Shift+Tab'), ('tab_close', 'Ctrl+W'), ('nav_back', 'Alt+Left'), ('nav_fwd', 'Alt+Right'), ('cover', 'Ctrl+Shift+L')):
            self.assertEqual(shortcuts.DEFAULTS[k], v)
        self.assertEqual(shortcuts.conflicts(shortcuts.DEFAULTS), [])


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def setUp(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        self.app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); self.r = StudioCatalog(d, 'pw-synthetic')
        self.ids = [self.r.create(f'가상 탭 작품 {i}', '웹드라마') for i in range(3)]
        self.st = DeviceSettings(); self.st.set('data_folder', d)
        self.mw = app_main.MainWindow(self.r, self.st); self.mw.resize(1300, 850); self.mw.show(); self.app.processEvents()

    def tearDown(self):
        self.mw.close()

    def test_tabs_nav_exit(self):
        mw = self.mw
        keys = {q.key().toString() for q in mw._shortcuts}
        for k in ('Ctrl+Tab', 'Ctrl+Shift+Tab', 'Ctrl+W', 'Alt+Left', 'Alt+Right', 'Ctrl+Shift+L'): self.assertIn(k, keys)
        self.assertFalse(mw.tab_step(1))                                   # 탭이 하나 이하면 아무것도 안 함
        for i in self.ids: mw.open_work(i, go_editor=False)
        self.assertEqual(mw.work.id, self.ids[2])
        self.assertTrue(mw.tab_step(1)); self.assertEqual(mw.work.id, self.ids[0])    # 끝에서 처음으로
        self.assertTrue(mw.tab_step(-1)); self.assertEqual(mw.work.id, self.ids[2])
        self.assertTrue(mw.close_current_tab()); self.assertNotIn(self.ids[2], [t[0] for t in mw.tabs]); self.assertIsNotNone(mw.work)
        mw.tabs = [[t[0], t[0] == mw.work.id] for t in mw.tabs]; cur = mw.work.id
        self.assertFalse(mw.close_current_tab()); self.assertEqual(mw.work.id, cur)    # 고정 탭은 닫지 않음
        mw.go('home'); mw.go('characters'); mw.go('backup')
        self.assertTrue(mw.nav_step(-1)); self.assertIs(mw.stack.currentWidget(), mw.characters)
        self.assertTrue(mw.nav_step(-1)); self.assertIs(mw.stack.currentWidget(), mw.home)
        self.assertTrue(mw.nav_step(1)); self.assertIs(mw.stack.currentWidget(), mw.characters)
        mw.go('settings'); self.assertFalse(mw.nav_step(1))                # 새로 이동하면 '다음' 기록은 지워짐
        btn = next(b for b in mw.home.findChildren(__import__('PySide6.QtWidgets', fromlist=['QPushButton']).QPushButton) if b.text() == '종료')
        closed = []; mw.close = lambda: closed.append(1); btn.click(); self.assertEqual(closed, [1])

    def test_hide_mode(self):
        mw = self.mw; hp = mw.home
        mw.open_work(self.ids[0], go_editor=False); mw.go('home'); hp.refresh()
        before = [self.r.path(i).read_bytes() for i in self.ids]
        def shown():
            texts = [hp.works.item(i).text() + hp.works.item(i).toolTip() for i in range(hp.works.count())]
            texts += [hp.recent.item(i).text() for i in range(hp.recent.count())]
            texts += [hp.last_text.text(), hp.detail_text.text(), mw.work_label.text()] + [mw.tabbar.tabText(i) for i in range(mw.tabbar.count())]
            return '\n'.join(texts)
        hp.works.setCurrentRow(0); self.assertIn('가상 탭 작품', shown())
        hp.hide_btn.click(); self.assertTrue(self.st.get('hide_titles'))
        hp.works.setCurrentRow(0); hp.show_detail()
        s = shown(); self.assertNotIn('가상 탭 작품', s); self.assertIn('숨긴 작품', s)
        self.assertIn(hp.selected(), self.ids)                                 # 선택·열기는 그대로 작동
        self.assertEqual(before, [self.r.path(i).read_bytes() for i in self.ids])   # 작품 파일 불변
        hp.hide_btn.click(); self.assertFalse(self.st.get('hide_titles')); self.assertIn('가상 탭 작품', shown())
        # 화면 가리기
        self.assertTrue(mw.cover_screen()); self.assertTrue(mw._cover.isVisible())
        self.assertEqual(mw._cover.geometry(), mw.rect()); self.assertFalse(mw.toasts.isVisible())
        mw.toast('가상 알림'); self.assertFalse(mw.toasts.isVisible() and mw.toasts.geometry().intersects(mw._cover.geometry()) and mw.children().index(mw.toasts) > mw.children().index(mw._cover))
        shot = os.environ.get('DRAMA_SHOT_DIR')
        if shot: mw.grab().save(os.path.join(shot, 'v194_screen_cover.png'))
        self.assertTrue(mw.uncover_screen()); self.assertFalse(mw._cover.isVisible()); self.assertFalse(mw.uncover_screen())
        hp.hide_btn.click()
        if shot: mw.grab().save(os.path.join(shot, 'v194_hide_titles.png'))


if __name__ == '__main__':
    unittest.main()
