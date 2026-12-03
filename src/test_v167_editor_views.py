"""v1.67 집필 화면 보기 전환·표시 설정(12-7): 전문형/문서형/씬 카드형(같은 원고, 복제 없음), 범위(현재 씬/회차/전체),
대사·지문 구분·현재 줄 강조·줄 번호·줄 간격, 도구 모음 접기, 전체 화면, 출력 미리보기. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


def make(r):
    id = r.create('가상 작품', '웹드라마'); w = r.open(id)
    a = w.add_character('한가람', '')
    e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
    s1 = w.add_scene(e1, 'S#1 가상 거리'); s2 = w.add_scene(e1, 'S#2 가상 카페'); s3 = w.add_scene(e2, 'S#3 가상 옥상')
    w.sync_scene(s1, [{'kind': 'action', 'body': '가상 지문 하나'}, {'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 하나'}])
    w.sync_scene(s2, [{'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 둘'}])
    w.sync_scene(s3, [{'kind': 'action', 'body': '가상 지문 셋'}])
    w.save(); w.close(); return id, (s1, s2, s3)


class Logic(unittest.TestCase):
    def test_scope_and_html(self):
        import ui_editorviews as v
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, (s1, s2, s3) = make(r); w = r.open(id)
        try:
            self.assertEqual(v.scene_ids(w, 'scene', s1), [s1])
            self.assertEqual(v.scene_ids(w, 'episode', s1), [s1, s2])
            self.assertEqual(v.scene_ids(w, 'all', s2), [s1, s2, s3])
            self.assertEqual(v.scene_ids(w, 'episode', None), [s1, s2])
            before = w.blocks(s1)
            h = v.doc_html(w, [s1, s2], {'heading_bg': '#eee', 'text': '#000', 'muted': '#888'})
            self.assertIn(f"scene:{s1}", h); self.assertIn('<b>한가람</b>', h); self.assertIn('가상 지문 하나', h); self.assertNotIn('가상 지문 셋', h)
            self.assertEqual(w.blocks(s1), before)                                                      # 보기는 원고를 바꾸지 않음
            self.assertIn('보여 줄 씬이 없습니다', v.doc_html(w, [], {'heading_bg': '#eee', 'text': '#000', 'muted': '#888'}))
        finally: w.close()

    def test_no_network(self):
        src = (Path(__file__).parent / 'ui_editorviews.py').read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, (s1, s2, s3) = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        self.assertEqual((st.get('editor_view'), st.get('editor_line_spacing'), st.get('editor_kind_tint')), ('script', 100, True))
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        mw.open_work(id); mw.open_scene(s1); ep = mw.editor
        # 표시 설정
        ep.set_display('editor_line_numbers', True); self.assertTrue(ep.editor.line_numbers); self.assertEqual(ep.editor.document().documentMargin(), 44)
        ep.set_display('editor_line_highlight', True); ep.editor.refresh_extras(); self.assertTrue(ep.editor.extraSelections())
        ep.set_display('editor_line_spacing', 160); self.assertEqual(ep.editor.line_spacing, 160); self.assertTrue(ep.spacing_actions[160].isChecked())
        self.assertEqual([b[4] for b in mw.work.blocks(s1)], ['가상 지문 하나', '가상 대사 하나'])            # 줄 간격 바꿔도 원고 그대로
        ep.set_display('editor_toolbar', False); self.assertFalse(ep.toolbar.isVisible())
        app.processEvents(); mw.grab().save(os.path.join(out, 'editor_display_options.png'))
        ep.set_display('editor_toolbar', True)
        # 편집 중 내용은 보기 전환 전에 반영
        ep.editor.textCursor().insertText('가상추가 ')
        ep.view_mode.setCurrentIndex(ep.view_mode.findData('doc')); self.assertIs(ep.views.currentWidget(), ep.doc_view)
        self.assertIn('가상추가', mw.work.blocks(s1)[0][4]); self.assertIn('가상추가', ep.doc_view.toPlainText())
        self.assertIn('S#2 가상 카페', ep.doc_view.toPlainText()); self.assertNotIn('S#3', ep.doc_view.toPlainText())  # 현재 회차 전체
        app.processEvents(); mw.grab().save(os.path.join(out, 'editor_doc_view.png'))
        ep.scope_mode.setCurrentIndex(ep.scope_mode.findData('all')); self.assertIn('S#3', ep.doc_view.toPlainText())
        ep.view_mode.setCurrentIndex(ep.view_mode.findData('cards')); self.assertEqual(ep.cards_view.count(), 3)
        self.assertEqual((st.get('editor_view'), st.get('editor_scope')), ('cards', 'all'))
        app.processEvents(); mw.grab().save(os.path.join(out, 'editor_scene_cards.png'))
        ep.cards_view.openScene.emit(s3)                                                                 # 카드에서 씬 열기 → 전문형
        self.assertEqual(ep.view_mode.currentData(), 'script'); self.assertEqual(ep.scene, s3); self.assertIs(ep.views.currentWidget(), ep.editor)
        # 출력 미리보기: 현재 회차 씬만 선택
        mw.open_scene(s1); ep.output_preview(); ex = mw.pages['export']
        self.assertIs(mw.stack.currentWidget(), ex); self.assertIsNotNone(ex.lay)
        from PySide6.QtCore import Qt
        chosen = [ex.tree.topLevelItem(i).child(j).data(0, Qt.UserRole)[1] for i in range(ex.tree.topLevelItemCount()) for j in range(ex.tree.topLevelItem(i).childCount())
                  if ex.tree.topLevelItem(i).child(j).checkState(0) == Qt.Checked]
        self.assertEqual(chosen, [s1, s2])
        # 전체 화면 집필
        mw.go('write'); ep.toggle_fullscreen(); self.assertTrue(mw.isFullScreen() or mw.windowState() & Qt.WindowFullScreen); self.assertTrue(mw.focus_mode)
        ep.toggle_fullscreen(); self.assertFalse(mw.focus_mode); self.assertEqual(ep.full_btn.text(), '전체 화면')
        mw.flush_all(); mw.close(); st.save()
        text = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', text)


if __name__ == '__main__':
    unittest.main()
