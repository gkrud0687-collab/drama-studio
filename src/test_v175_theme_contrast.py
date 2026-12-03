"""v1.75 기본 테마 대비 점검(12-1): 대비 계산, 승인 기본색 불변, '글자 대비 높이기' 선택 설정, 점검 창. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import contrast, ui_theme


class Data(unittest.TestCase):
    def test_ratio(self):
        self.assertEqual(contrast.ratio('#FFFFFF', '#000000'), 21.0); self.assertEqual(contrast.ratio('#777777', '#777777'), 1.0)
        self.assertEqual(contrast.ratio('#3C3B30', '#F6F2E8'), contrast.ratio('#F6F2E8', '#3C3B30'))
        self.assertGreaterEqual(contrast.ratio('#3C3B30', '#F6F2E8'), 4.5)                                 # D-1 기본 글자·배경 충족
        with self.assertRaises(ValueError): contrast.luminance('#12')

    def test_default_unchanged(self):
        p = ui_theme.palette('butter_olive', 'light')
        self.assertEqual((p['bg'], p['surface'], p['primary'], p['secondary'], p['text']), ('#F6F2E8', '#FFFCF5', '#EED583', '#A1A77B', '#3C3B30'))
        q = ui_theme.palette('butter_olive', 'dark')
        self.assertEqual((q['bg'], q['surface'], q['primary'], q['secondary'], q['text']), ('#25251F', '#35352C', '#EED583', '#B0B88A', '#F0ECDF'))
        css = ui_theme.stylesheet(p); self.assertIn('#B86E62', css); self.assertIn('color: #3C3B30', css)   # 꺼짐(strong=False)은 예전과 같음
        strong = ui_theme.stylesheet(p, 14, True); self.assertNotEqual(css, strong)
        for c in ('#F6F2E8', '#FFFCF5', '#EED583', '#A1A77B', '#3C3B30'): self.assertIn(c, strong)        # 승인 기본색은 그대로 쓰임

    def test_strong_meets_derived(self):
        approved = {'메인 포인트 · 패널 (선택 표시)', '서브 포인트 · 패널 (탭 밑줄)'}
        for (th, m), rows in contrast.check_all(True).items():
            bad = {r['name'] for r in rows if not r['ok']}
            self.assertLessEqual(bad, approved, (th, m, bad))                                               # 남는 미달은 승인 기본색끼리만
        rows = contrast.check('butter_olive', 'light'); self.assertEqual(len(rows), 11)
        self.assertIn('미달', contrast.summary(rows))
        self.assertTrue(all(set(r) == {'name', 'fg', 'bg', 'ratio', 'level', 'need', 'ok'} for r in rows))

    def test_no_network(self):
        for f in ('contrast.py', 'ui_contrast.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_settings(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_contrast, ui_settings
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QApplication
        app = app_main.make_app(['x']); saved = ui_contrast.ContrastDialog.exec
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic'); r.create('가상 대비 점검', '웹드라마')
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
            mw.go('settings'); sp = mw.pages['settings']; sp.cats.setCurrentRow(list(ui_settings.CATS).index('화면 및 테마')); app.processEvents()
            before = QApplication.instance().styleSheet(); self.assertTrue(sp.strong.isChecked())                       # v1.79부터 기본 켜짐
            sp.strong.setChecked(False); app.processEvents()
            self.assertFalse(st.get('theme_strong')); self.assertNotEqual(QApplication.instance().styleSheet(), before)
            sp.strong.setChecked(True); app.processEvents(); self.assertEqual(QApplication.instance().styleSheet(), before)
            seen = []
            def ex(dlg):
                self.assertTrue(dlg.strong.isChecked()); self.assertEqual(dlg.table.rowCount(), 11)
                dlg.strong.setChecked(False); seen.append(dlg.summary.text())
                dlg.grab().save(os.path.join(out, 'theme_contrast.png')); return 0
            ui_contrast.ContrastDialog.exec = ex
            sp.contrast_report(); self.assertIn('미달', seen[0])
            self.assertEqual(st.get('theme_strong'), True)                                                  # 점검 창은 설정을 바꾸지 않음
            mw.grab().save(os.path.join(out, 'theme_settings.png'))
            sp.strong.setChecked(False); app.processEvents(); self.assertNotEqual(QApplication.instance().styleSheet(), before); sp.strong.setChecked(True)
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertIn('theme_strong', txt); self.assertNotIn('가상', txt)
        finally:
            ui_contrast.ContrastDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
