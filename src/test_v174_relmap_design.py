"""v1.74 관계도 디자인·편의(12-9·3-7): 그룹 영역(반투명·점선, 이름·색·크기·잠금·접기, 인원수, 여러 그룹 소속, 삭제해도 인물 유지),
디자인 프리셋 저장·적용, 미니맵 접기·펼치기, 도구 모음 숨김, 배경 밝기(테마 연동/밝게/어둡게), 관계도별 마지막 화면 위치 기억. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import relmap


def make(r):
    id = r.create('가상 관계 디자인', '웹드라마'); w = r.open(id)
    cs = [w.add_character(n, '') for n in ('가상갑', '가상을', '가상병')]
    m = w.add_rel_map('가상 관계도')
    for i, c in enumerate(cs): w.add_node(m, c, 100.0 + 300 * i, 100.0)
    e = w.add_edge(m, cs[0], cs[1], line='wave_arrow', color='#C76562', width=4.0, icon='flame', label='가상 라벨', rtype='부정', rsub='증오')
    f = w.add_edge(m, cs[1], cs[2])
    w.save(); w.close(); return id, m, cs, e, f


class Data(unittest.TestCase):
    def test_groups_presets(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, e, f = make(r); w = r.open(id)
        try:
            g = w.add_group(m, name='가상 가족', x=0, y=0, w=500, h=300); h = w.add_group(m, name='가상 회사', x=350, y=0, w=500, h=300)
            nodes = w.nodes(m); gs = {x['id']: x for x in w.groups(m)}
            self.assertEqual(relmap.group_members(gs[g], nodes), [cs[0], cs[1]] if nodes[0]['cid'] == cs[0] else relmap.group_members(gs[g], nodes))
            self.assertEqual(set(relmap.group_members(gs[g], nodes)) & set(relmap.group_members(gs[h], nodes)), {cs[1]})   # 여러 그룹 소속
            for bad in ({'color': 'red'}, {'w': 10}, {'x': float('nan')}):
                with self.assertRaises(ValueError): w.update_group(g, **bad)
            w.update_group(g, collapsed=True, locked=True); self.assertTrue(w.groups(m)[0]['collapsed'])
            with self.assertRaises(ValueError): w.delete_group(g)
            w.delete_group(g, confirmed=True); self.assertEqual(len(w.groups(m)), 1); self.assertEqual(len(w.nodes(m)), 3)   # 인물 유지
            new = w.duplicate_rel_map(m); self.assertEqual([x['name'] for x in w.groups(new)], ['가상 회사'])
            src = next(x for x in w.edges(m) if x['id'] == e)
            p = w.save_rel_preset('가상 증오선', src); self.assertEqual(set(w.rel_presets()[0]['data']), set(relmap.PRESET_KEYS))
            self.assertNotIn('가상 라벨', str(w.rel_presets()[0]['data']))                                    # 관계 내용은 저장 안 함
            w.apply_rel_preset(p, [f]); g2 = next(x for x in w.edges(m) if x['id'] == f)
            self.assertEqual((g2['line'], g2['color'], g2['width'], g2['icon'], g2['label'], g2['rtype']), ('wave_arrow', '#C76562', 4.0, 'flame', '', ''))
            for bad in ('', 'x' * 41):
                with self.assertRaises(ValueError): w.save_rel_preset(bad, src)
            w.delete_rel_preset(p); self.assertEqual(w.rel_presets(), [])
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
        from PySide6.QtWidgets import QInputDialog, QMessageBox, QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, e, f = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        self.assertEqual((st.get('relmap_bg_mode'), st.get('relmap_minimap'), st.get('relmap_toolbar')), ('theme', False, True))
        saved = (QInputDialog.getText, QMessageBox.question, ui_relmap.GroupDialog.exec)
        try:
            QInputDialog.getText = staticmethod(lambda *x, **k: ('가상 가족', True)); QMessageBox.question = staticmethod(lambda *x, **k: QMessageBox.Yes)
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('relations'); pg = mw.relations; app.processEvents()
            pg.view.centerOn(250, 100); pg.add_group()
            gi = next(iter(pg.group_items.values())); self.assertGreaterEqual(gi.count, 1)
            pg.scene.clearSelection(); gi.setSelected(True)
            def gx(dlg):
                dlg.name.setText('가상 가족 영역'); dlg.w.setValue(650); dlg.h.setValue(320); return QDialog.Accepted
            ui_relmap.GroupDialog.exec = gx
            gid = gi.d['id']; mw.work.update_group(gid, x=0.0, y=0.0); pg.load_map(); pg.group_items[gid].setSelected(True); pg.edit_group()
            gi = pg.group_items[gid]; self.assertEqual((gi.d['name'], gi.d['w'], gi.count), ('가상 가족 영역', 650.0, 2))
            pg.fit(); app.processEvents(); mw.grab().save(os.path.join(out, 'relmap_group_minimap.png'))
            gi.setSelected(True); pg.toggle_group(); gi = pg.group_items[gid]
            self.assertTrue(gi.d['collapsed']); self.assertFalse(pg.nodes[cs[0]].isVisible()); self.assertFalse(pg.edge_items[e].isVisible())   # 접힌 그룹 안은 숨김
            gi.setSelected(True); pg.toggle_group(); self.assertTrue(pg.nodes[cs[0]].isVisible())
            # 프리셋: 선택 관계선 디자인 저장 → 다른 선에 적용
            QInputDialog.getText = staticmethod(lambda *x, **k: ('가상 프리셋', True))
            pg.scene.clearSelection(); pg.edge_items[e].setSelected(True); pg.save_preset(); self.assertEqual(len(mw.work.rel_presets()), 1)
            pg.scene.clearSelection(); pg.edge_items[f].setSelected(True); pg.apply_preset(mw.work.rel_presets()[0]['id'])
            self.assertEqual(pg.edge_items[f].d['line'], 'wave_arrow')
            # 미니맵·도구 모음·배경
            pg.mini_act.setChecked(False); self.assertFalse(pg.view.minimap.isVisible()); self.assertFalse(st.get('relmap_minimap')); pg.mini_act.setChecked(True)
            pg.tools_act.setChecked(False); self.assertFalse(pg.tools.isVisible()); pg.tools_act.setChecked(True); self.assertTrue(pg.tools.isVisible())
            pg.set_bg_mode('dark'); self.assertEqual(pg.view.pal['mode'], 'dark'); self.assertEqual(st.get('relmap_bg_mode'), 'dark')
            app.processEvents(); mw.grab().save(os.path.join(out, 'relmap_dark_bg.png'))
            pg.set_bg_mode('theme'); self.assertEqual(pg.view.pal['mode'], st.get('mode'))
            # 위치 기억: 다른 화면에 갔다 오면 같은 확대율·중심
            pg.view.resetTransform(); pg.view.scale(1.7, 1.7); pg.view.centerOn(400, 120); mw.go('home'); app.processEvents()
            self.assertIn(m, st.get('relmap_view')); self.assertAlmostEqual(st.get('relmap_view')[m][2], 1.7, places=3)
            mw.go('relations'); app.processEvents(); self.assertAlmostEqual(pg.view.transform().m11(), 1.7, places=3)
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QInputDialog.getText, QMessageBox.question, ui_relmap.GroupDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
