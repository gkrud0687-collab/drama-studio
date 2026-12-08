"""v2.23 공통 팝업: 긴 글이 잘리지 않고 줄바꿈되며, 단추 반환값·Esc 동작이 QMessageBox와 같다. 가상 데이터만."""
import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class PopupTests(unittest.TestCase):
    def _run(self, fn, pick):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        box = {}
        def act():
            w = QApplication.activeModalWidget(); box['w'] = w; pick(w)
        QTimer.singleShot(150, act); r = fn(); return r, box['w']

    def test_long_text_wraps_and_fits(self):
        import app_main
        app = app_main.make_app(['x'])
        from PySide6.QtWidgets import QMessageBox
        long = '작품을 저장할 전용 폴더를 선택해 주세요.\n실제 창작 자료가 들어 있는 폴더가 아닌, 비어 있는 새 폴더를 권장합니다.'
        r, w = self._run(lambda: QMessageBox.information(None, '데이터 폴더 선택', long), lambda w: w.buttons_by[QMessageBox.StandardButton.Ok].click())
        self.assertEqual(r, QMessageBox.StandardButton.Ok)
        self.assertLessEqual(w.width(), 700); self.assertTrue(w.body.wordWrap())
        self.assertGreaterEqual(w.body.height(), w.body.heightForWidth(w.body.width()) - 2)      # 글이 잘리지 않을 높이
        self.assertIn('권장합니다', w.body.text())

    def test_long_path_breaks(self):
        import app_main
        app = app_main.make_app(['x'])
        from PySide6.QtWidgets import QMessageBox
        path = 'C:\\Users\\synthetic\\AppData\\Local\\Temp\\' + 'x' * 120
        r, w = self._run(lambda: QMessageBox.warning(None, '경고', '폴더: ' + path), lambda w: w.buttons_by[QMessageBox.StandardButton.Ok].click())
        self.assertLessEqual(w.width(), 700)

    def test_question_buttons_and_escape(self):
        import app_main
        app = app_main.make_app(['x'])
        from PySide6.QtWidgets import QMessageBox
        S = QMessageBox.StandardButton
        r, _w = self._run(lambda: QMessageBox.question(None, '확인', '삭제할까요?'), lambda w: w.buttons_by[S.No].click()); self.assertEqual(r, S.No)
        r, _w = self._run(lambda: QMessageBox.question(None, '확인', '삭제할까요?'), lambda w: w.buttons_by[S.Yes].click()); self.assertEqual(r, S.Yes)
        r, _w = self._run(lambda: QMessageBox.question(None, '확인', '저장할까요?', S.Save | S.Discard | S.Cancel), lambda w: w.reject()); self.assertEqual(r, S.Cancel)
        r, w = self._run(lambda: QMessageBox.question(None, '확인', '저장할까요?', S.Yes | S.No, S.No), lambda w: w.reject())
        self.assertEqual(r, S.No); self.assertEqual(w.buttons_by[S.No].objectName(), 'Primary')


if __name__ == '__main__': unittest.main()
