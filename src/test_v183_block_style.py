"""v1.83 블록별 서식(04-2/12-7): 블록 종류별 들여쓰기·정렬·위 간격·글자 크기·굵게·기울임, 이 PC 표시 전용(원고·실행 취소 기록 불변). 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import block_style


class Data(unittest.TestCase):
    def test_clean(self):
        s = block_style.clean({'dialogue': {'indent': 9999, 'align': 'evil', 'size': -20, 'bold': 1, 'italic': True}, 'zzz': {}, 'action': 'x'})
        self.assertEqual(s['dialogue'], {'indent': 400, 'align': 'left', 'space': 6, 'size': -4, 'bold': False, 'italic': True})
        self.assertEqual(s['action'], block_style.DEFAULT['action']); self.assertNotIn('zzz', s)
        self.assertEqual(block_style.changed(block_style.DEFAULT), {})
        self.assertEqual(block_style.changed({'transition': {'align': 'center'}}), {'transition': dict(block_style.DEFAULT['transition'], align='center')})
        self.assertEqual(block_style.clean({'action': {'indent': True}})['action']['indent'], 0)     # bool은 숫자로 받지 않음
        self.assertIn('굵게', block_style.describe(dict(block_style.DEFAULT['action'], bold=True)))


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialog_and_editor(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_blockstyle
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        from PySide6.QtGui import QFont
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 블록 서식', '웹드라마'); w = r.open(wid); a = w.add_character('가상 가람'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
        w.sync_scene(s, [{'kind': 'action', 'body': '가상 지문'}, {'kind': 'dialogue', 'body': '가상 대사', 'speaker': a}, {'kind': 'transition', 'body': '가상 전환'}])
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); self.assertEqual(st.get('editor_block_style'), {})
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        saved = ui_blockstyle.BlockStyleDialog.exec
        try:
            mw.open_work(wid); mw.open_scene(s); ed = mw.editor.editor; doc = ed.document()
            before = mw.work.blocks(s)
            self.assertEqual([doc.findBlockByNumber(i).blockFormat().leftMargin() for i in range(3)], [0, 150, 0])
            ui_blockstyle.BlockStyleDialog.exec = lambda dlg: QDialog.Rejected
            self.assertFalse(mw.block_style_dialog()); self.assertEqual(st.get('editor_block_style'), {})
            def fx(dlg):
                self.assertEqual(dlg.table.rowCount(), len(block_style.KINDS))
                e = dlg.w['dialogue']; e['indent'].setValue(220); e['bold'].setChecked(True); e['size'].setValue(2)
                e = dlg.w['action']; e['italic'].setChecked(True); e['space'].setValue(14)
                dlg.w['transition']['align'].setCurrentIndex(dlg.w['transition']['align'].findData('center'))
                return QDialog.Accepted
            ui_blockstyle.BlockStyleDialog.exec = fx
            self.assertTrue(mw.block_style_dialog()); app.processEvents()
            b0, b1, b2 = (doc.findBlockByNumber(i) for i in range(3))
            self.assertEqual((b0.blockFormat().topMargin(), b1.blockFormat().leftMargin()), (14, 220))
            self.assertTrue(b2.blockFormat().alignment() & app_main.Qt.AlignHCenter)
            fr = b1.layout().formats(); self.assertTrue(fr and fr[0].format.fontWeight() == QFont.Bold)
            f0 = b0.layout().formats(); self.assertTrue(f0[0].format.fontItalic())
            # 원고·실행 취소 기록 불변
            self.assertFalse(ed.document().isUndoAvailable())
            mw.editor.flush(); self.assertEqual(mw.work.blocks(s), before)
            # 새 블록도 그 종류 서식
            ed.set_kind('dialogue'); self.assertEqual(ed.textCursor().block().blockFormat().leftMargin(), 220)
            ed.undo()
            mw.grab().save(os.path.join(out, 'block_style_editor.png'))
            dlg = ui_blockstyle.BlockStyleDialog(mw, st.get('editor_block_style')); dlg.resize(820, 380); dlg.show(); app.processEvents(); dlg.grab().save(os.path.join(out, 'block_style_dialog.png'))
            dlg.load({}); self.assertEqual(dlg.values(), {}); dlg.close()
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', txt)
            self.assertEqual(json.loads(txt)['editor_block_style']['dialogue']['indent'], 220)
            st2 = DeviceSettings(); self.assertTrue(st2.get('editor_block_style')['dialogue']['bold'])
        finally:
            ui_blockstyle.BlockStyleDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
