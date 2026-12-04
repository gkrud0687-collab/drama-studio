"""v1.82 관계도 노드 표시 항목(3-7): 이름 기준(본명/표시명/약칭), 둘째 줄 항목 선택(빈 값 건너뜀), 관계선 관련 씬 연결·열기·출력. 가상 데이터만."""
import io, json, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import relmap, relmap_export


def make(r):
    id = r.create('가상 노드 표시', '웹드라마'); w = r.open(id)
    a = w.add_character('가상갑', ''); b = w.add_character('가상을', '')
    w.update_profile(a, {'A:표시명': '가상 갑돌', 'A:약칭': '갑', 'A:성별': '여', 'C:직업': '가상 기자', 'A:한 줄 소개': '가상 소개'})
    e = w.add_episode('1회'); s1 = w.add_scene(e, 'S#1'); s2 = w.add_scene(e, 'S#2')
    m = w.add_rel_map('가상 관계도'); w.add_node(m, a, 100.0, 100.0, style='character_card', memo='가상 노드메모'); w.add_node(m, b, 500.0, 100.0, style='expanded')
    ed = w.add_edge(m, a, b, label='가상 동료', scenes=[s2])
    w.save(); w.close(); return id, m, (a, b), (s1, s2), ed


class Data(unittest.TestCase):
    def test_helpers(self):
        pr = {'A:표시명': '가상 갑돌', 'A:약칭': '', 'A:역할': '주연', 'A:성별': '여', 'C:직업': '가상  기자', 'A:한 줄 소개': '가상 소개'}
        self.assertEqual([relmap.node_name('가상갑', pr, k) for k in ('name', 'display', 'short', 'x')], ['가상갑', '가상 갑돌', '가상갑', '가상갑'])
        self.assertEqual(relmap.node_sub(pr, {'memo': '가상 메모'}, ['role', 'job', 'age', 'memo']), ('주연 · 가상 기자 · 가상 메모', ''))   # 빈 나이 건너뜀
        self.assertEqual(relmap.node_sub(pr, {}, ['intro']), ('', '가상 소개'))
        self.assertEqual(relmap.clean_node_fields(['job', 'job', 'evil', 1]), ['job']); self.assertEqual(relmap.clean_node_fields('x'), [])

    def test_scenes_and_export(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, (a, b), (s1, s2), ed = make(r); w = r.open(id)
        try:
            self.assertEqual(w.edges(m)[0]['scenes'], [s2])
            with self.assertRaises(ValueError): w.update_edge(ed, scenes=['../x'])
            rows = relmap_export.rows(w.edges(m), {a: '가상갑', b: '가상을'}, {}, {s2: '1회 · S#2'})
            self.assertEqual(rows[0][relmap_export.HEAD.index('관련 씬')], '1회 · S#2'); self.assertEqual(len(rows[0]), len(relmap_export.HEAD))
        finally: w.close()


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
        import app_main, ui_relmap
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, (a, b), (s1, s2), ed = make(r)
        st = DeviceSettings(); st.set('data_folder', d); self.assertEqual((st.get('relmap_node_fields'), st.get('relmap_node_name')), (['role'], 'name'))
        saved = (ui_relmap.NodeFieldsDialog.exec, ui_relmap.EdgeDialog.exec)
        try:
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('relations'); pg = mw.relations; app.processEvents()
            self.assertEqual((pg.nodes[a].name, pg.nodes[a].sub), ('가상갑', '미정·기타'))
            def fx(dlg):
                dlg.basis.setCurrentIndex(dlg.basis.findData('display'))
                for k, bx in dlg.boxes.items(): bx.setChecked(k in ('gender', 'job', 'memo', 'intro'))
                return QDialog.Accepted
            ui_relmap.NodeFieldsDialog.exec = fx; pg.node_fields()
            self.assertEqual((pg.nodes[a].name, pg.nodes[a].sub, pg.nodes[a].intro), ('가상 갑돌', '여 · 가상 기자 · 가상 노드메모', '가상 소개'))
            self.assertEqual(pg.nodes[b].name, '가상을')                                                                # 표시명 없으면 본명
            self.assertEqual(st.get('relmap_node_fields'), ['gender', 'job', 'intro', 'memo'])
            pg.fit(); app.processEvents(); mw.grab().save(os.path.join(out, 'relmap_node_fields.png'))
            # 관련 씬: 편집 창에서 고르고 열기
            pg.scene.clearSelection(); pg.edge_items[ed].setSelected(True)
            def ex(dlg):
                self.assertEqual(dlg.scs.count(), 2); self.assertEqual(dlg.scs.item(1).checkState(), app_main.Qt.Checked)
                dlg.scs.item(0).setCheckState(app_main.Qt.Checked); dlg.scs.item(1).setCheckState(app_main.Qt.Unchecked); return QDialog.Accepted
            ui_relmap.EdgeDialog.exec = ex; pg.edit_edge()
            self.assertEqual(mw.work.edges(m)[0]['scenes'], [s1])
            pg.scene.clearSelection(); pg.edge_items[ed].setSelected(True); pg.open_related_scene()
            self.assertEqual(mw.editor.scene, s1)
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', txt); self.assertIn('relmap_node_fields', txt)
        finally:
            ui_relmap.NodeFieldsDialog.exec, ui_relmap.EdgeDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
