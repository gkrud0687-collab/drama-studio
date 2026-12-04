"""v1.87 수정 표시·대사 보관함(10, 2-5, 3-6): 고칠 곳 표시(원고 글자·실행 취소 기록 불변, 화면 표시 전용 강조), 메모·완료·지우기·열기,
작품 상세 자동 집계(수정 표시·북마크·미회수 복선), 작품 복제 포함, 대표·대체 대사 보관함 모아보기. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import writeaid


def make(r):
    wid = r.create('가상 수정 표시', '웹드라마'); w = r.open(wid); a = w.add_character('가상 가람')
    e = w.add_episode('1회'); s1 = w.add_scene(e, 'S#1'); s2 = w.add_scene(e, 'S#2')
    w.sync_scene(s1, [{'kind': 'action', 'body': '가상 지문 하나'}, {'kind': 'dialogue', 'body': '가상 대사 하나', 'speaker': a}])
    w.sync_scene(s2, [{'kind': 'action', 'body': '가상 지문 둘'}])
    blk = [b[0] for b in w.blocks(s1)][1]
    w.add_line(a, '대체', '가상 대체 대사', blk, '가상 메모'); w.add_line(a, '대표', '가상 대표 대사')
    w.add_material('복선', '가상 복선', data={'status': '미회수'})
    w.save(); w.close(); return wid, a, (s1, s2), blk


class Data(unittest.TestCase):
    def test_marks(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid, a, (s1, s2), blk = make(r); w = r.open(wid)
        try:
            self.assertEqual(writeaid.mark_counts(w), {'revmarks': 0, 'revmarks_open': 0, 'bookmarks': 0})
            self.assertNotIn('revmark', {t for (t,) in w.db.execute("SELECT name FROM sqlite_master")})          # 집계는 표를 만들지 않음
            m2 = writeaid.add_revmark(w, s2, 0, 0, '가상 메모 둘', '가상 지문 둘'); m1 = writeaid.add_revmark(w, s1, 3, 2, ' 가상 메모 ')
            self.assertEqual([m['id'] for m in writeaid.revmarks(w)], [m1, m2]); self.assertEqual(writeaid.revmarks(w)[0]['note'], '가상 메모')
            writeaid.update_revmark(w, m1, done=True, note='가상 고침')
            self.assertEqual([m['id'] for m in writeaid.revmarks(w, include_done=False)], [m2])
            self.assertEqual([m['id'] for m in writeaid.revmarks(w, scene=s1)], [m1])
            self.assertEqual(writeaid.mark_counts(w), {'revmarks': 2, 'revmarks_open': 1, 'bookmarks': 0})
            for bad in (dict(scene='0' * 32), dict(pos=-1), dict(note='x' * 501), dict(length=True)):
                kw = dict(scene=s1, pos=0, length=0, note=''); kw.update(bad)
                with self.assertRaises(ValueError): writeaid.add_revmark(w, kw['scene'], kw['pos'], kw['length'], kw['note'])
            writeaid.delete_revmark(w, m1)
            with self.assertRaises(ValueError): writeaid.delete_revmark(w, m1)
            self.assertEqual([b[4] for b in w.blocks(s1)], ['가상 지문 하나', '가상 대사 하나'])                     # 원고 불변
            k = writeaid.kept_lines(w)
            self.assertEqual([(x['kind'], x['text'], x['source']) for x in k], [('대표', '가상 대표 대사', ''), ('대체', '가상 대체 대사', '가상 대사 하나')])
            self.assertEqual(k[1]['scene'], s1); self.assertEqual(len(writeaid.kept_lines(w, '대체')), 1); self.assertEqual(len(writeaid.kept_lines(w, query='메모')), 1)
            w.save()
        finally: w.close()
        row = [x for x in r.listing()[0] if x['id'] == wid][0]
        self.assertEqual(row['marks'], {'revmarks': 1, 'revmarks_open': 1, 'bookmarks': 0, 'foreshadow_open': 1})
        import dupwork
        self.assertIn('revmark', [g for g in dupwork.GROUPS if g[0] == 'manuscript'][0][2])


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_editor_and_tab(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_writeaid
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QInputDialog
        from PySide6.QtGui import QTextCursor, QTextCharFormat
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid, a, (s1, s2), blk = make(r)
        st = DeviceSettings(); st.set('data_folder', d); self.assertTrue(st.get('editor_revmarks'))
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        saved = (QInputDialog.getText, ui_writeaid.WriteAidDialog.exec)
        try:
            mw.open_work(wid); mw.open_scene(s1); pe = mw.editor; ed = pe.editor
            QInputDialog.getText = lambda *a, **k: ('', False); self.assertFalse(pe.add_revmark())
            c = ed.textCursor(); c.movePosition(QTextCursor.Start); c.movePosition(QTextCursor.Right, QTextCursor.KeepAnchor, 2); ed.setTextCursor(c)
            QInputDialog.getText = lambda *a, **k: ('가상 표현 다듬기', True); self.assertTrue(pe.add_revmark())
            c.clearSelection(); c.movePosition(QTextCursor.NextBlock); ed.setTextCursor(c); self.assertTrue(pe.add_revmark())
            self.assertEqual(ed.marks, [(0, 2), (ed.document().findBlockByNumber(1).position(), 0)])
            self.assertFalse(ed.document().isUndoAvailable())                                         # 표시는 실행 취소 기록 없음
            self.assertTrue(any(sel.format.underlineStyle() == QTextCharFormat.WaveUnderline for sel in ed.extraSelections()))
            pe.flush(); self.assertEqual([b[4] for b in mw.work.blocks(s1)], ['가상 지문 하나', '가상 대사 하나'])
            mw.grab().save(os.path.join(out, 'revmark_editor.png'))
            pe.disp_actions['editor_revmarks'].setChecked(False); self.assertFalse(any(sel.format.underlineStyle() == QTextCharFormat.WaveUnderline for sel in ed.extraSelections()))
            pe.disp_actions['editor_revmarks'].setChecked(True)
            def ex(dlg):
                names = [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())]
                dlg.resize(1000, 640); dlg.tabs.setCurrentIndex(names.index('수정 표시')); app.processEvents()
                self.assertEqual(dlg.rv.rowCount(), 2); self.assertIn('남음 2 / 전체 2', dlg.rv_sum.text()); self.assertEqual(dlg.rv.item(0, 2).text(), '가상 표현 다듬기')
                dlg.grab().save(os.path.join(out, 'revmark_list.png'))
                dlg.rv.selectRow(0); dlg.toggle_revmark(); self.assertEqual(dlg.rv.rowCount(), 1)            # 완료 → 남은 것만 보기에서 빠짐
                dlg.rv_open.setChecked(False); self.assertEqual(dlg.rv.rowCount(), 2)
                dlg.tabs.setCurrentIndex(names.index('대사 보관함')); app.processEvents(); self.assertEqual(dlg.kp.rowCount(), 2)
                dlg.kp_kind.setCurrentIndex(dlg.kp_kind.findData('대체')); self.assertEqual(dlg.kp.rowCount(), 1); dlg.grab().save(os.path.join(out, 'kept_lines.png'))
                dlg.kp.selectRow(0); dlg.open_kept(); return 0
            ui_writeaid.WriteAidDialog.exec = ex
            mw.open_scene(s2); mw.go('records'); mw.records.write_aid()
            self.assertEqual(mw.editor.scene, s1); self.assertEqual(len(ed.marks), 1)                    # 완료한 표시는 편집기에서 사라짐
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QInputDialog.getText, ui_writeaid.WriteAidDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
