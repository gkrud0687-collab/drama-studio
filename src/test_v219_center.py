import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QListView


class CenterListTests(unittest.TestCase):
    def test_icon_mode_centers(self):
        import app_main, ui_pages
        app = app_main.make_app(['x'])
        l = ui_pages.CenterList(); l.setViewMode(QListView.IconMode); l.setGridSize(QSize(150, 200)); l.resize(500, 300); l.show(); app.processEvents()
        self.assertGreater(l._lm, 0)
        total = l.viewport().width() + l._lm
        self.assertLessEqual(abs((total - total // 150 * 150) // 2 - l._lm), 1)

    def test_list_mode_no_margin(self):
        import app_main, ui_pages
        app = app_main.make_app(['x'])
        l = ui_pages.CenterList(); l.setViewMode(QListView.ListMode); l.resize(500, 300); l.show(); app.processEvents()
        self.assertEqual(getattr(l, '_lm', 0), 0)


if __name__ == '__main__':
    unittest.main()
