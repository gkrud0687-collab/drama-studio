"""v1.44 relationship map data (12-9 / 3-7). Synthetic data only."""
import tempfile, unittest
from pathlib import Path
from app_store import StudioCatalog
from relmap import NODE_STYLES, LINE_STYLES, ICONS

PW = 'synthetic-test-password'


class RelMapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.tmp.name, PW)
        self.id = self.r.create('가상 작품', '숏드라마'); self.w = self.r.open(self.id)
        self.a = self.w.add_character('가상 가'); self.b = self.w.add_character('가상 나')
        self.m = self.w.add_rel_map('가상 전체 관계도')

    def tearDown(self): self.w.close(); self.tmp.cleanup()

    def test_counts(self):
        self.assertEqual((len(NODE_STYLES), len(LINE_STYLES), len(ICONS)), (6, 8, 13))

    def test_roundtrip_positions_and_edges(self):
        self.w.add_node(self.m, self.a, 10, 20); self.w.add_node(self.m, self.b, 300.5, -40, style='circle', size='large')
        e = self.w.add_edge(self.m, self.a, self.b, line='wave_arrow', icon='flame', label='가상 관계', color='#C76562', curvature=0.4)
        self.w.move_node(self.m, self.a, 55, 66); self.w.save()
        w = self.r.open(self.id)
        try:
            n = {x['cid']: x for x in w.nodes(self.m)}
            self.assertEqual((n[self.a]['x'], n[self.a]['y']), (55, 66)); self.assertEqual(n[self.b]['style'], 'circle')
            ed = w.edges(self.m)[0]; self.assertEqual((ed['id'], ed['line'], ed['icon'], ed['label']), (e, 'wave_arrow', 'flame', '가상 관계'))
        finally: w.close()

    def test_validation(self):
        self.w.add_node(self.m, self.a)
        self.assertRaises(ValueError, self.w.add_edge, self.m, self.a, self.b)          # b not on map
        self.assertRaises(ValueError, self.w.add_edge, self.m, self.a, self.a)
        self.w.add_node(self.m, self.b)
        for bad in ({'line': 'x'}, {'icon': 'x'}, {'color': 'red'}, {'width': 99}, {'curvature': float('nan')}):
            self.assertRaises(ValueError, self.w.add_edge, self.m, self.a, self.b, **bad)
        self.assertRaises(ValueError, self.w.move_node, self.m, self.a, float('inf'), 0)
        self.assertRaises(ValueError, self.w.add_node, self.m, self.a)  # duplicate node (PK)

    def test_remove_node_keeps_character_and_edges_restorable(self):
        self.w.add_node(self.m, self.a); self.w.add_node(self.m, self.b); e = self.w.add_edge(self.m, self.a, self.b)
        self.assertRaises(ValueError, self.w.remove_node, self.m, self.a)
        self.w.remove_node(self.m, self.a, confirmed=True)
        self.assertEqual(self.w.edges(self.m), []); self.assertIn(self.a, [c['id'] for c in self.w.characters()])
        self.w.add_node(self.m, self.a); self.w.trash_edge(e, confirmed=True, deleted=False)
        self.assertEqual(len(self.w.edges(self.m)), 1)

    def test_secret_excluded_on_request_and_duplicate_map(self):
        self.w.add_node(self.m, self.a); self.w.add_node(self.m, self.b); self.w.add_edge(self.m, self.a, self.b, secret=True)
        self.assertEqual(self.w.edges(self.m, include_secret=False), [])
        new = self.w.duplicate_rel_map(self.m); self.assertEqual(len(self.w.nodes(new)), 2); self.assertEqual(len(self.w.edges(new)), 1)
        self.w.trash_rel_map(self.m, confirmed=True); self.assertEqual([m['id'] for m in self.w.rel_maps()], [new])


if __name__ == '__main__':
    unittest.main()


class RootSpellingTests(unittest.TestCase):
    """Windows CI (v1.44 first run) refused C:\\Users\\RUNNER~1\\... because an 8.3 short
    name is spelled differently after resolve(). Non-canonical but link-free spellings
    must be accepted; any symlink in the path must still be refused."""
    def test_noncanonical_spelling_accepted_and_normalised(self):
        import tempfile, os
        from app_store import StudioCatalog
        with tempfile.TemporaryDirectory() as t:
            odd = os.path.join(t, 'a', '..', 'works')
            r = StudioCatalog(odd, 'pw-synthetic')
            self.assertEqual(r.root, Path(t).resolve() / 'works')
            wid = r.create('가상 작품', '숏드라마'); w = r.open(wid); w.save(); w.close()

    def test_symlinked_parent_refused(self):
        import tempfile, os
        from app_store import StudioCatalog
        with tempfile.TemporaryDirectory() as t:
            real = Path(t) / 'real'; real.mkdir(); link = Path(t) / 'link'
            try: os.symlink(real, link, target_is_directory=True)
            except OSError: self.skipTest('symlink not permitted')
            with self.assertRaises(ValueError): StudioCatalog(link / 'works', 'pw')
            with self.assertRaises(ValueError): StudioCatalog(link, 'pw')
