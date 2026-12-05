"""v2.12 인물 저장 필터(3-5): 저장·이름·복제·삭제·순서, 검사, 작품 안에만 저장. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
import charsearch


class Saved(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.w = r.open(r.create('가상 필터 작품', '웹드라마'))

    def tearDown(self): self.w.close(); self.t.cleanup()

    def test_crud(self):
        f = dict(charsearch.EMPTY_FILTERS, roles=['주연'], age_min=20)
        a = self.w.save_filter('가상 주연', f); b = self.w.save_filter('가상 둘', {})
        self.assertEqual([x['name'] for x in self.w.saved_filters()], ['가상 주연', '가상 둘'])
        self.assertEqual(self.w.saved_filters()[1]['filters'], charsearch.EMPTY_FILTERS)
        with self.assertRaises(ValueError): self.w.save_filter('가상 주연', f)
        self.w.rename_filter(b, '가상 셋'); self.w.move_filter(b, -1)
        self.assertEqual([x['name'] for x in self.w.saved_filters()], ['가상 셋', '가상 주연'])
        c = self.w.duplicate_filter(a); self.assertIn('가상 주연 사본', [x['name'] for x in self.w.saved_filters()])
        self.w.update_filter(a, dict(f, age_max=40)); self.assertEqual(next(x for x in self.w.saved_filters() if x['id'] == a)['filters']['age_max'], 40)
        self.w.delete_filter(c); self.assertEqual(len(self.w.saved_filters()), 2)

    def test_validation(self):
        for bad in ({'zzz': 1}, {'roles': 'x'}, {'age_min': True}, {'image': 5}, {'roles': ['a'] * 41}):
            with self.assertRaises(ValueError): self.w.save_filter('가상 나쁨', bad)
        for n in ('', ' ', 'a\nb', 'x' * 41):
            with self.assertRaises(ValueError): self.w.save_filter(n, {})
        self.assertEqual(self.w.saved_filters(), [])

    def test_persist_and_limit(self):
        for i in range(30): self.w.save_filter(f'가상{i}', {})
        with self.assertRaises(ValueError): self.w.save_filter('초과', {})
        self.assertEqual(len(self.w.saved_filters()), 30)


if __name__ == '__main__': unittest.main()
