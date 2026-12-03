"""v1.48 작품 기획·설정 자료·타임라인·복선·할 일 (synthetic data only)."""
import tempfile, unittest
from app_store import StudioCatalog


class PlanningData(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 기획 작품', '웹드라마'); self.w = self.r.open(self.id)
        self.c = self.w.add_character('가상인물 가'); self.e = self.w.add_episode('1회'); self.s = self.w.add_scene(self.e, 'S#1. 가상')

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_docs_share_original_and_history(self):
        w = self.w
        w.set_planning_doc('로그라인', '가상 로그라인'); self.assertEqual(w.info()['logline'], '가상 로그라인')
        w.update_info({'logline': '바뀐 로그라인'}); self.assertEqual(w.planning_doc('로그라인'), '바뀐 로그라인')
        w.update_episode(self.e, meta={'summary': '가상 1회 줄거리'}); self.assertEqual(w.episode_summaries()[0][2], '가상 1회 줄거리')
        w.set_planning_doc('시놉시스', '첫 판'); w.set_planning_doc('시놉시스', '둘째 판')
        self.assertEqual(w.planning_doc('시놉시스'), '둘째 판'); self.assertEqual([h['body'] for h in w.planning_doc_history('시놉시스')], ['첫 판'])
        with self.assertRaises(ValueError): w.set_planning_doc('없는 문서', 'x')
        w.save(); w.close(); self.w = self.r.open(self.id); self.assertEqual(self.w.planning_doc('시놉시스'), '둘째 판')

    def test_materials_links_secret_order_trash(self):
        w = self.w
        a = w.add_material('장소', '가상 카페', '창가 자리', data={'alias': '카페', 'io': '내부', 'links': [{'kind': 'scene', 'id': self.s}]})
        b = w.add_material('설정 자료', '가상 규칙', '비밀 설정', secret=True, data={'links': [{'kind': 'character', 'id': self.c}, {'kind': 'material', 'id': a}]})
        self.assertEqual([m['id'] for m in w.materials()], [a, b])
        self.assertEqual([m['id'] for m in w.materials(include_secret=False)], [a])
        self.assertEqual([m['id'] for m in w.backlinks('material', a)], [b]); self.assertEqual([m['id'] for m in w.backlinks('character', self.c)], [b])
        w.update_material(b, pinned=True); self.assertEqual(w.materials()[0]['id'], b)
        w.update_material(a, title='가상 카페 2층'); self.assertEqual(w.material_history(a)[0]['title'], '가상 카페')
        self.assertEqual([m['id'] for m in w.materials(query='카페')], [a])
        with self.assertRaises(ValueError): w.update_material(a, data={'links': [{'kind': 'material', 'id': a}]})
        with self.assertRaises(ValueError): w.add_material('장소', 'x', data={'links': [{'kind': 'scene', 'id': '0' * 32}]})
        with self.assertRaises(ValueError): w.add_material('없는 분류', 'x')
        with self.assertRaises(ValueError): w.add_material('장소', '   ')
        with self.assertRaises(PermissionError): w.trash_material(a)
        w.trash_material(a, confirmed=True); self.assertEqual([m['id'] for m in w.materials(trash=True)], [a])
        w.trash_material(a, confirmed=True, deleted=False); d = w.duplicate_material(a)
        self.assertNotEqual(d, a); self.assertEqual(w.material(d)['body'], '창가 자리')
        w.reorder_materials([d, a, b]); self.assertEqual([m['id'] for m in w.materials()][0], b, 'pinned still first')

    def test_categories_user_defined_and_protected(self):
        w = self.w
        w.set_categories(list(w.categories()) + ['가상 세계관']); w.add_material('가상 세계관', '가상 항목')
        with self.assertRaises(ValueError): w.set_categories(['장소'])   # 자료 있는 분류는 못 뺌
        w.set_category_color('가상 세계관', '#123456'); self.assertEqual(w.category_colors()['가상 세계관'], '#123456')
        with self.assertRaises(ValueError): w.set_category_color('가상 세계관', 'blue')

    def test_timeline_foreshadow_todo_editorial(self):
        w = self.w
        e2 = w.add_material('사건', '가상 사건 둘', data={'date': '그해 겨울쯤', 'order': 2})
        e1 = w.add_material('사건', '가상 사건 하나', data={'date': '???', 'order': 1})
        self.assertEqual([m['id'] for m in w.timeline()], [e1, e2]); self.assertEqual(w.material(e2)['data']['date'], '그해 겨울쯤')
        f = w.add_material('복선', '가상 복선', data={'status': '미회수', 'planted': self.s})
        w.update_material(f, data={'status': '회수', 'payoff': self.s}); self.assertEqual(w.foreshadow_summary(), {'미회수': 0, '회수': 1, '보류': 0})
        with self.assertRaises(ValueError): w.update_material(f, data={'status': '자동판정'})
        t = w.add_todo('가상 할 일', link={'kind': 'scene', 'id': self.s}); w.set_todo(t, done=True)
        self.assertEqual(w.todos(include_done=False), []); self.assertTrue(w.todos()[0]['done'])
        w.add_material('자유 메모', '가상 메모'); w.add_material('설정 자료', '비밀 가상 설정', secret=True)
        w.set_planning_doc('기획 의도', '가상 기획 의도')
        text = w.editorial_text()
        self.assertIn('가상 기획 의도', text); self.assertNotIn('비밀 가상 설정', text); self.assertNotIn('가상 메모', text)
        self.assertIn('비밀 가상 설정', w.editorial_text(include_secret=True))

    def test_encrypted_on_disk(self):
        w = self.w; w.add_material('장소', '가상고유장소이름'); w.save()
        raw = (self.r.root / (self.id + '.vault')).read_bytes(); self.assertNotIn('가상고유장소이름'.encode(), raw)


if __name__ == '__main__':
    unittest.main()
