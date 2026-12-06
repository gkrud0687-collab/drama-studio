import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from ui_theme import ASSETS
import ui_header
app = QApplication.instance() or QApplication([])


class DecoTest(unittest.TestCase):
    def test_files(self):
        for n in ('app_logo', 'deco_sidebar_top', 'deco_sidebar_bottom', 'deco_home_corner', 'deco_settings_corner', 'hero_backup'):
            self.assertTrue((ASSETS / 'deco' / f'{n}.png').exists(), n)

    def test_dark_files(self):
        for n in ('app_logo', 'deco_sidebar_top', 'deco_sidebar_bottom', 'deco_home_corner', 'deco_settings_corner', 'hero_backup'):
            self.assertTrue((ASSETS / 'deco' / f'{n}_dark.png').exists(), n)
        self.assertTrue(str(ui_header.deco_file('hero_backup', 'dark')).endswith('hero_backup_dark.png'))
        self.assertTrue(str(ui_header.deco_file('hero_backup', 'light')).endswith('hero_backup.png'))

    def test_title_deco(self):
        for k in ('home', 'settings', 'backup'):
            for mode in ('light', 'dark'):
                t = ui_header.PageTitle(k, 't'); t.set_mode(mode)
                self.assertIsNotNone(t.deco); self.assertFalse(t.deco.pixmap().isNull())
                self.assertEqual(t.minimumSizeHint().width() < 400, True)
        self.assertIsNone(ui_header.PageTitle('names', 't').deco)


if __name__ == '__main__': unittest.main()
