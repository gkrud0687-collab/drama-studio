"""v1.88 관계도 정렬·간격·스냅(3-7): 선택 노드 6방향 정렬, 가로/세로 간격 고르게(양 끝 고정), 격자 맞춤(끌어 놓을 때·정렬 결과),
잠긴 노드는 그대로, 되돌리기 한 번, 설정은 기기별. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import relmap


class Data(unittest.TestCase):
    def test_funcs(self):
        self.assertEqual((relmap.snap(29, 20), relmap.snap(31, 20), relmap.snap(-11, 20), relmap.snap(13.3, 0)), (20.0, 40.0, -20.0, 13.3))
        ns = [{'cid': 'a', 'x': 0, 'y': 10}, {'cid': 'b', 'x': 100, 'y': 50}, {'cid': 'c', 'x': 40, 'y': 90, 'locked': True}]
        self.assertEqual(relmap.align(ns, 'left'), {'b': (0.0, 50.0)})                       # 잠긴 c는 그대로, 이미 맞은 a도 제외
        self.assertEqual(relmap.align(ns, 'vcenter'), {'a': (0.0, 50.0)})
        self.assertEqual(relmap.align(ns, 'hcenter'), {'a': (50.0, 10.0), 'b': (50.0, 50.0)})
        self.assertEqual(relmap.align(ns[:1], 'left'), {}); self.assertEqual(relmap.align(ns, 'evil'), {})
        d = [{'cid': 'a', 'x': 0, 'y': 0}, {'cid': 'b', 'x': 10, 'y': 5}, {'cid': 'c', 'x': 90, 'y': 0}, {'cid': 'd', 'x': 300, 'y': 7}]
        self.assertEqual(relmap.distribute(d, 'h'), {'b': (100.0, 5.0), 'c': (200.0, 0.0)})
        self.assertEqual(relmap.distribute(d, 'v'), {'c': (90.0, 2.3333333333333335), 'b': (10.0, 4.666666666666667)})
        self.assertEqual(relmap.distribute(d[:2], 'h'), {})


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
        wid = r.create('가상 정렬', '웹드라마'); w = r.open(wid); cs = [w.add_character(f'가상{i}', '') for i in range(4)]
        m = w.add_rel_map('가상 관계도')
        for c, (x, y) in zip(cs, ((103.0, 97.0), (400.0, 160.0), (180.0, 300.0), (700.0, 130.0))): w.add_node(m, c, x, y)
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); self.assertEqual((st.get('relmap_snap'), st.get('relmap_grid')), (False, 20))
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        mw.open_work(wid); mw.go('relations'); pg = mw.relations; app.processEvents()
        pos = lambda: {c: (n['x'], n['y']) for n in mw.work.nodes(m) for c in [n['cid']]}
        pg.scene.clearSelection(); pg.nodes[cs[0]].setSelected(True)
        self.assertFalse(pg.align_nodes('top'))                                                     # 2개 미만
        for c in cs[:3]: pg.nodes[c].setSelected(True)
        self.assertTrue(pg.align_nodes('top')); self.assertEqual({c: pos()[c][1] for c in cs[:3]}, {c: 97.0 for c in cs[:3]})
        pg.undo_layout(); self.assertEqual(pos()[cs[1]], (400.0, 160.0))
        pg = mw.relations; pg.scene.clearSelection()
        for c in cs: pg.nodes[c].setSelected(True)
        self.assertTrue(pg.distribute_nodes('h')); p = pos(); self.assertEqual(sorted(x for x, _ in p.values()), [103.0, 302.0, 501.0, 700.0])
        # 스냅 켜기: 정렬 결과와 끌어 놓기가 격자에 맞음
        pg.snap_act.setChecked(True); pg.grid_actions[40].trigger(); self.assertEqual((st.get('relmap_snap'), st.get('relmap_grid')), (True, 40))
        self.assertTrue(pg.align_nodes('left')); self.assertTrue(all(x % 40 == 0 for x, _ in pos().values()))
        it = pg.nodes[cs[3]]; it.setPos(333.0, 251.0)
        from PySide6.QtWidgets import QGraphicsSceneMouseEvent
        from PySide6.QtCore import QEvent
        it.mouseReleaseEvent(QGraphicsSceneMouseEvent(QEvent.GraphicsSceneMouseRelease)); self.assertEqual(pos()[cs[3]], (320.0, 240.0))
        # 잠긴 노드는 움직이지 않음
        pg.scene.clearSelection(); pg.nodes[cs[2]].setSelected(True); pg.toggle_lock(); pg = mw.relations
        pg.scene.clearSelection(); [pg.nodes[c].setSelected(True) for c in cs]; before = pos()[cs[2]]
        pg.align_nodes('bottom'); self.assertEqual(pos()[cs[2]], before)
        pg.fit(); app.processEvents(); mw.grab().save(os.path.join(out, 'relmap_align_snap.png'))
        mw.flush_all(); mw.close(); st.save()
        txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', txt); self.assertIn('"relmap_grid": 40', txt)


if __name__ == '__main__':
    unittest.main()
