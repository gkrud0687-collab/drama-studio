"""v1.42 offscreen UI integration test (Linux offscreen Qt; NOT a Windows IME test).
IME is simulated with QInputMethodEvent. Synthetic data only."""
import os, sys, tempfile, unittest, socket
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class UiFlow(unittest.TestCase):
    def test_editor_flow_pages_themes(self):
        sd = tempfile.mkdtemp(); os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sd
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        created = []
        real_socket = socket.socket
        class Guard(real_socket):
            def __init__(self, *a, **k):
                created.append(a); super().__init__(*a, **k)
        socket.socket = Guard
        try:
            self._run(out)
        finally:
            socket.socket = real_socket
            import core; core.STRICT = False
        self.assertEqual(created, [], 'application created a Python socket')

    def _run(self, out):
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtCore import Qt, QEvent
        from PySide6.QtGui import QInputMethodEvent, QKeyEvent
        from PySide6.QtTest import QTest
        app = app_main.make_app(['x'])
        def typ(w, t):
            for ch in t:
                app.sendEvent(w, QKeyEvent(QEvent.KeyPress, 0, Qt.NoModifier, ch)); app.sendEvent(w, QKeyEvent(QEvent.KeyRelease, 0, Qt.NoModifier, ch))
            app.processEvents()
        
        data=tempfile.mkdtemp(); PW='synthetic-pw-1234'
        FolderPassword.initialise(data,PW)
        st=StudioCatalog(data,PW)
        id=st.create('가상 작품 A','일반 방송 드라마')
        w=st.open(id); e=w.add_episode('1회 · 가상 시작'); s=w.add_scene(e,'S#1. 가상 작업실 / 내부 / 낮'); w.add_scene(e,'S#2. 가상 복도'); e2=w.add_episode('2회 · 가상 전환')
        a=w.add_character('가상인물 가'); w.update_profile(a,{'A:역할':'주연'}); b=w.add_character('가상인물 나'); w.add_character('나다른')
        w.sync_scene(s,[{'id':None,'kind':'action','body':'창가에 놓인 빈 공책. 가상의 인물이 자리에 앉는다.','speaker':None,'label':''},
         {'id':None,'kind':'dialogue','body':'오늘은 여기부터 시작하자.','speaker':a,'label':''},
         {'id':None,'kind':'parenthetical','body':'(고개를 들며)','speaker':None,'label':''},
         {'id':None,'kind':'dialogue','body':'그래, 천천히 정리하자.','speaker':b,'label':''}])
        w.save(); w.close()
        settings=DeviceSettings(); settings.set('data_folder',data); settings.set('char_display','list'); settings.set('char_group','none')   # v1.58: 기존 시험은 목록형·묶지 않음 기준
        mw=app_main.MainWindow(st,settings); mw.resize(1920,1080); mw.show(); app.processEvents()
        mw.open_work(id); app.processEvents()
        def shot(name):
            app.processEvents(); mw.grab().save(os.path.join(out,name+'.png'))
        shot('01_editor')
        ed=mw.editor.editor
        # move to end, Enter after dialogue -> speaker line
        ed.moveCursor(ed.textCursor().MoveOperation.End); QTest.keyClick(ed,Qt.Key_Return); app.processEvents()
        assert ed.block_kind()=='speaker', ed.block_kind()
        # IME composing '가' then commit; Enter during composition must not confirm
        ev=QInputMethodEvent('가',[]); app.sendEvent(ed,ev); app.processEvents()
        assert ed.composing and mw.editor.editor.popup.isVisible()
        shot('02_autocomplete_composing')
        QTest.keyClick(ed,Qt.Key_Return); app.processEvents()   # forwarded to IME path
        assert ed.block_kind()=='speaker', 'Enter during composition changed block'
        ev=QInputMethodEvent(); ev.setCommitString('가'); app.sendEvent(ed,ev); app.processEvents()
        assert not ed.composing and ed.popup.isVisible()
        cand=ed.popup.current()
        QTest.keyClick(ed,Qt.Key_Down); QTest.keyClick(ed,Qt.Key_Up)
        QTest.keyClick(ed,Qt.Key_Return); app.processEvents()
        assert ed.block_kind()=='dialogue' and ed.textCursor().block().text()==''
        typ(ed,'가상 대사 입력 확인'); app.processEvents()
        QTest.keyClick(ed,Qt.Key_Return); typ(ed,'미등록'); QTest.keyClick(ed,Qt.Key_Escape); QTest.keyClick(ed,Qt.Key_Return)
        typ(ed,'미등록 화자 대사'); QTest.keyClick(ed,Qt.Key_Return); QTest.keyClick(ed,Qt.Key_Return)
        assert ed.block_kind()=='action'
        typ(ed,'마지막 지문'); QTest.keyClick(ed,Qt.Key_Return,Qt.ShiftModifier); typ(ed,'둘째 줄')
        mw.editor.flush(); mw.flush_all()
        shot('03_editor_after_typing')
        w2=st.open(id); rows=w2.blocks(s); w2.close()
        pass
        assert rows[4][2]==cand['id'] and rows[4][4]=='가상 대사 입력 확인'
        assert rows[5][3]=='미등록' and rows[5][2] is None
        assert rows[6][4]=='마지막 지문\n둘째 줄'
        # undo restores
        for k in ['home','episodes','backup','export','settings','relations','records','characters']:
            mw.go(k); shot('page_'+k)
        mw.characters.list.setCurrentRow(0); shot('page_characters_selected')
        # v1.43 trash views: character trash + restore, works trash toggle
        cid = mw.characters.cid; mw.characters.trash_btn.setEnabled(True)
        mw.work.trash_character(cid, confirmed=True); mw.characters.show_trash.setChecked(True); app.processEvents()
        assert mw.characters.list.count() == 1
        mw.characters.list.setCurrentRow(0); mw.characters.trash(); mw.characters.show_trash.setChecked(False)
        assert cid in [c['id'] for c in mw.work.characters()]
        mw.go('names'); mw.names.book.add('가상 후보'); mw.names.book.save(); mw.names.fill(); shot('page_names')
        assert mw.names.list.count() >= 4
        mw.go('home'); mw.home.show_trash.setChecked(True); app.processEvents(); shot('page_home_trash'); mw.home.show_trash.setChecked(False)
        for th in ['butter_olive','lime_lavender','honey_khaki','butter_slate']:
            for m in ['light','dark']:
                settings.set('theme',th); settings.set('mode',m); mw.apply_theme(); mw.go('write'); shot(f'theme_{th}_{m}')
        settings.set('theme','butter_olive'); settings.set('mode','light'); mw.apply_theme()
        mw.toggle_focus(); shot('04_focus'); mw.toggle_focus()
        mw.resize(1366,768); mw.go('write'); shot('05_1366x768')
        mw.close()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class EditorUnit(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication(['x'])
        from ui_editor import ScriptEditor
        self.cands = [{'id': 'a' * 32, 'name': '가상인물 가', 'role': '주연', 'homonym': False, 'note': ''}]
        self.ed = ScriptEditor(candidates=lambda q: self.cands if q.startswith('가') else [], name_of=lambda s: '가상인물 가')
        self.ed.resize(800, 600); self.ed.show()

    def ime(self, preedit='', commit=''):
        from PySide6.QtGui import QInputMethodEvent
        e = QInputMethodEvent(preedit, []); e.setCommitString(commit) if commit else None
        self.app.sendEvent(self.ed, e); self.app.processEvents()

    def key(self, k, mods=None):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        QTest.keyClick(self.ed, k, mods or Qt.NoModifier); self.app.processEvents()

    def test_undo_reverts_speaker_confirmation_as_one_step(self):
        from PySide6.QtCore import Qt
        self.ed.set_rows([]); self.ed.set_kind('speaker')
        self.ime(commit='가'); self.assertTrue(self.ed.popup.isVisible())
        self.key(Qt.Key_Tab)
        self.assertEqual(self.ed.block_kind(), 'dialogue')
        self.ed.undo(); self.app.processEvents()
        self.assertEqual(self.ed.block_kind(), 'speaker'); self.assertEqual(self.ed.textCursor().block().text(), '가')

    def test_composition_blocks_enter_tab_esc_and_save_signal(self):
        from PySide6.QtCore import Qt
        got = []; self.ed.committed.connect(lambda: got.append(1))
        self.ed.set_rows([]); self.ed.set_kind('speaker'); got.clear()
        self.ime(preedit='가')
        for k in (Qt.Key_Return, Qt.Key_Tab, Qt.Key_Escape): self.key(k)
        self.assertEqual(self.ed.document().blockCount(), 1)
        self.assertEqual(self.ed.block_kind(), 'speaker')
        self.assertEqual(got, [], 'composing text must not be reported for saving')
        self.ime(commit='가'); self.assertTrue(got)

    def test_rows_preserve_text_and_kinds(self):
        self.ed.set_rows([('b' * 32, 'action', None, '', '첫 줄\n둘째 줄 😀', ''),
                          ('c' * 32, 'dialogue', 'a' * 32, '가상인물 가', '대사', ''),
                          ('d' * 32, 'transition', None, '', '전환', '')])
        r = self.ed.rows()
        self.assertEqual([x['kind'] for x in r], ['action', 'dialogue', 'transition'])
        self.assertEqual(r[0]['body'], '첫 줄\n둘째 줄 😀'); self.assertEqual(r[1]['speaker'], 'a' * 32)
        self.assertEqual([x['id'] for x in r], ['b' * 32, 'c' * 32, 'd' * 32])

    def test_paste_is_plain_text(self):
        from PySide6.QtCore import QMimeData
        m = QMimeData(); m.setHtml('<b>굵게</b><img src="http://example.invalid/x.png">'); m.setText('굵게')
        self.ed.set_rows([]); self.ed.insertFromMimeData(m)
        self.assertEqual(self.ed.toPlainText(), '굵게')


if __name__ == "__main__":
    unittest.main()
