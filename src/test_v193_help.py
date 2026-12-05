"""v1.93 오프라인 도움말(2-9): 글은 프로그램 안에만(인터넷 주소·외부 링크·이미지 없음), 검색, 메뉴 이름 일치, F1·메뉴 단추로 열기,
지금 메뉴에 맞는 주제부터. 가상 데이터만."""
import os, re, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import helpdoc, shortcuts


class Data(unittest.TestCase):
    def test_content_offline(self):
        src = Path(helpdoc.__file__).read_text(encoding='utf-8')
        self.assertNotRegex(src, r'https?://|www\.|\.com\b')
        for k in helpdoc.keys():
            h = helpdoc.html(k)
            self.assertNotIn('<a ', h); self.assertNotIn('<img', h); self.assertTrue(h.startswith('<h2>'))
        self.assertEqual(len(set(helpdoc.keys())), len(helpdoc.TOPICS))

    def test_search(self):
        self.assertIn('sync', helpdoc.search('동기화')); self.assertIn('conflict', helpdoc.search('충돌 사본'))
        self.assertEqual(helpdoc.search('없는낱말가상'), []); self.assertEqual(helpdoc.search('  '), helpdoc.keys())
        self.assertIn('<b><u>백업</u></b>', helpdoc.html('save', '백업'))
        self.assertNotIn('<script', helpdoc.html('save', '<script>'))

    def test_menu_names_exist(self):
        from ui_theme import MENUS
        names = {n for _k, n, _i in MENUS}
        text = ' '.join(' '.join(b) for _k, _t, b in helpdoc.TOPICS)
        for n in ('대본 집필', '회차·씬 관리', '등장인물', '관계도', '백업·동기화', '환경설정'):
            self.assertIn(n, names); self.assertIn(n.replace('회차·씬 관리', '회차·씬'), text)
        self.assertEqual(shortcuts.DEFAULTS['help'], 'F1'); self.assertFalse(shortcuts.conflicts(shortcuts.DEFAULTS))


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_help
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1300, 850); mw.show(); app.processEvents()
        opened = []; saved = ui_help.HelpDialog.exec
        ui_help.HelpDialog.exec = lambda self: opened.append(self.list.currentItem().data(0x0100)) or 0
        try:
            mw.go('backup'); mw.show_help(); self.assertEqual(opened[-1], 'save')
            mw.help_btn.click(); self.assertEqual(opened[-1], 'save')
            mw.go('home'); mw.show_help(); self.assertEqual(opened[-1], 'start')
            self.assertIn('F1', [q.key().toString() for q in mw._shortcuts])
        finally:
            ui_help.HelpDialog.exec = saved
        dlg = ui_help.HelpDialog(mw, 'sync'); dlg.show(); app.processEvents()
        self.assertIn('같은 공유기', dlg.view.toPlainText())
        dlg.q.setText('휴지통'); self.assertTrue(0 < dlg.list.count() < len(helpdoc.TOPICS))
        dlg.q.setText('없는낱말가상'); self.assertEqual(dlg.list.count(), 0); self.assertIn('찾는 내용이 없습니다', dlg.empty.text())
        dlg.q.setText(''); self.assertEqual(dlg.list.count(), len(helpdoc.TOPICS))
        self.assertFalse(dlg.view.openExternalLinks()); self.assertFalse(dlg.view.openLinks())
        shot = os.environ.get('DRAMA_SHOT_DIR')
        if shot: dlg.select('conflict'); dlg.grab().save(os.path.join(shot, 'v193_help.png'))
        dlg.close(); mw.close()


if __name__ == '__main__':
    unittest.main()
