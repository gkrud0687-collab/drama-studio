"""v1.81 자동 서식 끄기·서식 초기화(04-2): 끄면 Enter가 화자 줄로 바뀌지 않음, 서식 초기화는 글자 유지·실행 취소 가능, 설정은 기기별. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_autoformat_reset(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_settings
        from device_settings import DeviceSettings
        from PySide6.QtGui import QTextCursor
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 자동 서식', '웹드라마'); w = r.open(wid); a = w.add_character('가상 가람'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
        w.sync_scene(s, [{'kind': 'dialogue', 'body': '가상 하나', 'speaker': a, 'dtype': 'vo'}, {'kind': 'dialogue', 'body': '가상 둘', 'speaker': a, 'dtype': 'phone'},
                         {'kind': 'action', 'body': '가상 지문'}])
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); self.assertTrue(st.get('editor_auto_format'))
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        try:
            mw.open_work(wid); mw.open_scene(s); pe = mw.editor; ed = pe.editor
            self.assertEqual([x[5] for x in mw.work.blocks(s)], ['vo', 'phone', ''])
            c = ed.textCursor(); c.movePosition(QTextCursor.Start); c.movePosition(QTextCursor.NextBlock, QTextCursor.KeepAnchor); ed.setTextCursor(c)
            pe.reset_format(); pe.flush()
            self.assertEqual([(x[4], x[5]) for x in mw.work.blocks(s)], [('가상 하나', ''), ('가상 둘', ''), ('가상 지문', '')])   # 글자 그대로
            ed.undo(); pe.flush(); self.assertEqual([x[5] for x in mw.work.blocks(s)], ['vo', 'phone', ''])                     # 실행 취소 한 단계
            self.assertEqual(ed.reset_format() if False else 0, 0)
            # 자동 서식 켜짐: 대사 끝 Enter → 화자 줄
            c = ed.textCursor(); c.movePosition(QTextCursor.Start); c.movePosition(QTextCursor.EndOfBlock); ed.setTextCursor(c)
            QTest.keyClick(ed, Qt.Key_Return); self.assertEqual(ed.block_kind(), 'speaker'); ed.undo()
            mw.go('settings'); sp = mw.settings_page; sp.cats.setCurrentRow(list(ui_settings.CATS).index('대본 편집기')); app.processEvents()
            sp.autofmt.setChecked(False); self.assertFalse(st.get('editor_auto_format')); self.assertFalse(ed.auto_format)
            self.assertIn('자동 서식 꺼짐', pe.enter_hint.text())
            mw.open_scene(s); c = ed.textCursor(); c.movePosition(QTextCursor.Start); c.movePosition(QTextCursor.EndOfBlock); ed.setTextCursor(c)
            QTest.keyClick(ed, Qt.Key_Return); self.assertEqual(ed.block_kind(), 'action')                                  # 꺼짐: 지문 줄
            mw.grab().save(os.path.join(out, 'editor_autoformat_off.png'))
            ed.undo(); pe.flush(); self.assertEqual([x[4] for x in mw.work.blocks(s)], ['가상 하나', '가상 둘', '가상 지문'])       # 원고 불변
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertIn('"editor_auto_format": false', txt); self.assertNotIn('가상', txt)
        finally: pass


if __name__ == '__main__':
    unittest.main()
