"""v2.26 작가 요청(2026-12-08): 접고 펼치기(참고 패널·인물 설정 줄), 인물 탭 고르기, 관계도 정렬 점선."""
import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication.instance() or QApplication([])


class FakeSettings(dict):
    def get(self, k, d=None): return super().get(k, d)
    def set(self, k, v): self[k] = v
    def save(self): pass


class FoldTest(unittest.TestCase):
    def test_accordion_remembers(self):
        from ui_fold import Accordion
        st = FakeSettings(); a = Accordion('ref', st, (0,))
        for t in ('가', '나', '다'): a.addTab(QLabel(t), t)
        self.assertEqual(a.currentIndex(), 0); a.setCurrentIndex(2)
        self.assertEqual(st['fold_state']['ref'], [0, 2])
        b = Accordion('ref', st, (0,))
        for t in ('가', '나', '다'): b.addTab(QLabel(t), t)
        self.assertTrue(b.heads[2].isChecked()); self.assertFalse(b.heads[1].isChecked())

    def test_pick_tabs(self):
        from ui_fold import PickTabs
        st = FakeSettings(); t = PickTabs('chartabs', st, (0, 2))
        ws = [QLabel(str(i)) for i in range(4)]
        for i, w in enumerate(ws): t.addTab(w, str(i))
        self.assertEqual([t.isTabVisible(i) for i in range(4)], [True, False, True, False])
        t.setCurrentWidget(ws[3]); self.assertEqual(t.currentIndex(), 3); self.assertTrue(t.isTabVisible(3))   # 숨은 탭도 열림
        t.setCurrentIndex(0); self.assertFalse(t.isTabVisible(3))                                               # 다른 탭으로 가면 다시 숨김
        t._pin(1, True); self.assertEqual(st['fold_state']['chartabs'], [0, 1, 2]); self.assertTrue(t.isTabVisible(1))
        t._reset(); self.assertFalse(t.isTabVisible(1))

    def test_relmap_guides(self):
        import ui_relmap, ui_theme
        from PySide6.QtWidgets import QGraphicsScene
        pal = ui_theme.palette('butter_olive', 'light'); sc = QGraphicsScene()
        a = ui_relmap.NodeItem('a', 'A', '주연', '', {'style': 'polaroid', 'size': 'medium'}, pal)
        b = ui_relmap.NodeItem('b', 'B', '주연', '', {'style': 'polaroid', 'size': 'medium'}, pal)
        sc.addItem(a); sc.addItem(b); a.setPos(0, 0); b.setPos(400, 300)
        b._drag = True; b.setPos(404, 4)
        self.assertEqual(b.pos().y(), 0); self.assertEqual(len(sc._guides), 1)      # 가로줄이 맞아 붙고 점선 1개
        b._drag = False; b._show_guides([]); self.assertEqual(sc._guides, [])
        b.setPos(404, 4); self.assertEqual(b.pos().y(), 4)                             # 끌 때만 붙음


class ColonSpeakerTest(unittest.TestCase):
    def _ed(self):
        from ui_editor import ScriptEditor
        cands = [{'id': 'c1', 'name': '도현', 'display': '', 'role': '', 'homonym': False, 'note': ''}]
        return ScriptEditor(candidates=lambda q: [c for c in cands if c['name'].startswith(q)], name_of=lambda sid: '도현')

    def test_colon_makes_dialogue(self):
        ed = self._ed(); ed.insertPlainText('도현 :'); app.processEvents(); app.processEvents()
        self.assertEqual(ed.block_kind(), 'dialogue'); self.assertEqual(ed.textCursor().block().text(), '')
        ed.insertPlainText('아직도 거기 있어?'); self.assertEqual(ed.block_kind(), 'dialogue')
        ed.undo(); ed.undo(); app.processEvents()

    def test_unregistered_or_off_stays_action(self):
        ed = self._ed(); ed.insertPlainText('장소:'); app.processEvents(); app.processEvents()
        self.assertEqual(ed.block_kind(), 'action'); self.assertEqual(ed.textCursor().block().text(), '장소:')
        ed2 = self._ed(); ed2.colon_to_speaker = False; ed2.insertPlainText('도현:'); app.processEvents(); app.processEvents()
        self.assertEqual(ed2.block_kind(), 'action')


if __name__ == '__main__': unittest.main()
