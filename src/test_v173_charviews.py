"""v1.73 인물 상세 보기(12-8): 잡지형 전체 열람(빈 항목 숨김 선택·상단 고정 항목), 스크랩북 요약 보드(요약 항목 선택·대표 대사·포스트잇 메모·관계),
수정 이력 탭, 마지막 탭 기억, 관계도 노드에 사용자 역할 색. 읽기 전용(원본 불변). 가상 데이터만."""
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
    def test_views(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charviews
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id = r.create('가상 상세 작품', '웹드라마'); w = r.open(id)
        a = w.add_character('가상갑', ''); b = w.add_character('가상을', '')
        w.update_profile(a, {'A:역할': '주연', 'A:나이': '27', 'C:직업': '가상 수의사', 'D:성격': '가상 성격', 'F:비밀': '가상 비밀 설정',
                             'G:대표 대사': '가상 대표 대사', 'J:작가 메모': '가상 포스트잇 메모', 'A:한 줄 소개': '가상 소개'})
        m = w.add_rel_map('가상 관계'); w.add_node(m, a); w.add_node(m, b)
        w.add_edge(m, a, b, rtype='연애', rsub='연인'); w.add_edge(m, a, b, label='가상 비밀 관계', secret=True)
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); st.set('role_colors', {'주연': '#112233'})
        saved = ui_charviews.FieldChooser.exec
        try:
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('characters'); cp = mw.characters; cp.cid = a; cp.refresh(); app.processEvents()
            before = mw.work.profile(a)
            cp.tabs.setCurrentWidget(cp.magazine); txt = cp.magazine.view.toPlainText()
            for s in ('가상갑', '주연', '가상 수의사', '가상 비밀 설정', '사회'): self.assertIn(s, txt)
            self.assertNotIn('체중', txt)                                                                       # 빈 항목 숨김(기본)
            cp.magazine.empty.setChecked(True); self.assertIn('체중', cp.magazine.view.toPlainText()); self.assertTrue(st.get('char_view_empty'))
            cp.magazine.empty.setChecked(False)
            def ch(dlg):
                for i in range(dlg.list.count()):
                    if dlg.list.item(i).data(0x0100) == 'F:비밀': dlg.list.item(i).setCheckState(__import__('PySide6.QtCore', fromlist=['Qt']).Qt.Checked)
                return QDialog.Accepted
            ui_charviews.FieldChooser.exec = ch; cp.magazine.choose('char_pinned_fields', 'x')
            self.assertEqual(st.get('char_pinned_fields'), ['F:비밀']); self.assertIn('중요 설정', cp.magazine.view.toPlainText())
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_magazine.png'))
            self.assertEqual(st.get('char_tab'), cp.tabs.indexOf(cp.magazine))                                   # 마지막 탭 기억
            cp.tabs.setCurrentWidget(cp.board); txt = cp.board.view.toPlainText()
            for s in ('가상 대표 대사', '가상 포스트잇 메모', '나이: 27', '가상을 — 연인', '대사 0개'): self.assertIn(s, txt)
            self.assertNotIn('가상 비밀 관계', txt)                                                             # 비밀 관계 제외
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_board.png'))
            cp.tabs.setCurrentWidget(cp.history_tab); self.assertGreater(cp.history_tab.table.rowCount(), 3)
            cp.history_tab.q.setText('직업'); self.assertEqual(cp.history_tab.table.rowCount(), 1)
            self.assertEqual(mw.work.profile(a), before)                                                       # 보기는 읽기 전용
            mw.go('relations'); app.processEvents()
            self.assertEqual(mw.relations.nodes[a].color().name(), '#112233')                                  # 관계도도 같은 역할 색
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_charviews.FieldChooser.exec = saved

    def test_no_network(self):
        src = (Path(__file__).parent / 'ui_charviews.py').read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


if __name__ == '__main__':
    unittest.main()
