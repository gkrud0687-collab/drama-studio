"""v1.44 관계도 화면 offscreen test (Linux offscreen Qt; synthetic data only)."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class RelationsPageTests(unittest.TestCase):
    def test_all_styles_drag_secret_export(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from relmap import NODE_STYLES, LINE_STYLES, ICONS
        from ui_relmap import NodeItem, EdgeItem
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); PW = 'synthetic-pw-rel'
            FolderPassword.initialise(data, PW); st = StudioCatalog(data, PW)
            wid = st.create('가상 관계 작품', '일반 방송 드라마'); w = st.open(wid)
            roles = ['주연', '주연', '조연', '악역', '단역', '특수']
            cids = []
            for i, r in enumerate(roles):
                c = w.add_character(f'가상인물 {"가나다라마바"[i]}'); w.update_profile(c, {'A:역할': r, 'A:한 줄 소개': '시험용 가상 소개 문장'}); cids.append(c)
            m = w.add_rel_map('가상 전체 관계', '전체')
            for i, (c, s) in enumerate(zip(cids, NODE_STYLES)):
                w.add_node(m, c, 360 * (i % 3), 320 * (i // 3), style=s, size='medium')
            pairs = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 4), (1, 5)]
            for (a, b), line, icon in zip(pairs, LINE_STYLES, ICONS):
                w.add_edge(m, cids[a], cids[b], line=line, icon=icon, label=f'{line} 라벨', secret=(line == 'zigzag'))
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(st, settings); mw.resize(1920, 1080); mw.show(); app.processEvents()
            mw.open_work(wid); mw.go('relations'); app.processEvents()
            page = mw.relations
            nodes = [i for i in page.scene.items() if isinstance(i, NodeItem)]
            edges = [i for i in page.scene.items() if isinstance(i, EdgeItem)]
            self.assertEqual(len(nodes), 6); self.assertEqual(len(edges), 8)
            self.assertEqual({n.d['style'] for n in nodes}, set(NODE_STYLES))
            self.assertTrue(all(e.icon is not None and not e.icon.isNull() for e in edges), 'icons from bundled assets')
            page.fit(); app.processEvents(); mw.grab().save(os.path.join(out, 'relmap_light.png'))
            # drag end saves position once, lines follow
            n = page.nodes[cids[0]]; before = [e.path.boundingRect() for e in n.edges]
            n.setPos(n.pos().x() + 55, n.pos().y() + 33); n.moved.emit(n.cid, n.pos().x(), n.pos().y())
            self.assertNotEqual(before, [e.path.boundingRect() for e in n.edges])
            saved = {x['cid']: x for x in mw.work.nodes(m)}[cids[0]]
            self.assertAlmostEqual(saved['x'], 55.0); self.assertAlmostEqual(saved['y'], 33.0)
            # export excludes secret edge, restores visibility and selection afterwards
            secret = [e for e in page.edge_items.values() if e.d['secret']][0]
            secret.setSelected(True)
            img = page.render_image(); self.assertFalse(img.isNull()); self.assertGreater(img.width(), 300)
            self.assertTrue(secret.isVisible()); self.assertTrue(secret.isSelected())
            img.save(os.path.join(out, 'relmap_export.png'))
            # background toggle stored per map
            page.toggle_bg(); app.processEvents()
            self.assertEqual(page.view.background, 'plain')
            self.assertEqual(next(x for x in mw.work.rel_maps() if x['id'] == m)['data']['background'], 'plain')
            # dark mode screenshot
            settings.set('mode', 'dark'); mw.apply_theme(); page.toggle_bg(); page.refresh(); page.fit(); app.processEvents()
            mw.grab().save(os.path.join(out, 'relmap_dark.png'))
            self.assertTrue(mw.flush_all())
            mw.close()
        finally:
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
