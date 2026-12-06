"""Panel 안에서 연 대화상자가 투명(검정)으로 나오지 않는다 + QtNetwork 없이 주소 조회."""
import os, sys, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout, QMessageBox, QDialog, QLabel
from ui_theme import palette, stylesheet
app = QApplication.instance() or QApplication([])


class T(unittest.TestCase):
    def test_dialog_in_panel_not_transparent(self):
        for mode in ('light', 'dark'):
            p = palette(next(iter(__import__('ui_theme').THEME_NAMES)), mode)
            app.setStyleSheet(stylesheet(p, 14, False, '', ''))
            f = QFrame(); f.setObjectName('Panel'); QVBoxLayout(f).addWidget(QLabel('x'))
            d = QDialog(f); d.resize(200, 100); QVBoxLayout(d).addWidget(QLabel('hello')); d.show(); app.processEvents()
            c = d.grab().toImage().pixelColor(5, 5)
            self.assertGreater(c.red() + c.green() + c.blue(), 40, (mode, c.name()))
            d.close()

    def test_lan_no_qtnetwork(self):
        import ui_sync, builtins
        real = builtins.__import__
        def fake(name, *a, **k):
            if name.startswith('PySide6.QtNetwork'): raise ImportError(name)
            return real(name, *a, **k)
        builtins.__import__ = fake
        try: self.assertEqual(ui_sync.lan_addresses(), [])          # EXE에는 QtNetwork가 없다 → 예외 없이 빈 목록
        finally: builtins.__import__ = real


if __name__ == '__main__': unittest.main()
