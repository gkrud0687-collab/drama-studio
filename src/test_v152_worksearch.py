"""v1.52 작품 검색·필터·정렬 (2-4). Synthetic data only."""
import tempfile, unittest
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
import worksearch as ws


def act(t): return [{'id': None, 'kind': 'action', 'body': t, 'speaker': None, 'label': ''}]


class WorkSearch(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = Path(self.t.name); FolderPassword.initialise(self.root, 'pw-a')
        r = self.r = StudioCatalog(self.root, 'pw-a')
        self.a = r.create('가상 바다 이야기', '일반 방송 드라마'); self.b = r.create('Virtual Night', '웹드라마'); self.c = r.create('가상 산장', '숏드라마')
        w = r.open(self.a)
        w.update_info({'author': '가상작가 하나', 'main_genre': '로맨스', 'tags': ['여름', '바다'], 'target_episodes': 4, 'has_original': True,
                       'original_title': '가상 원작 소설', 'producer': '가상 제작사', 'introduction': '소개에만 있는 낱말 등대', 'rating': '15세'})
        w.add_character('한가람', '가람이'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1'); w.sync_scene(s, act('가' * 500)); w.add_episode('2회')
        w.set_favorite(True); w.set_status('집필 중'); w.save(); w.close()
        w = r.open(self.b); w.update_info({'author': '가상작가 둘', 'main_genre': '스릴러', 'english_title': 'Night Shift', 'subgenres': ['미스터리']}); w.save(); w.close()
        w = r.open(self.c); w.update_info({'main_genre': '로맨스', 'target_episodes': 10}); w.set_archived(True); w.save(); w.close()
        self.rows = r.search_index()[0]

    def tearDown(self): self.t.cleanup()

    def ids(self, res): return [r['id'] for r, _ in res]

    def test_index_has_counts_and_no_body(self):
        a = next(x for x in self.rows if x['id'] == self.a)
        self.assertEqual((a['num']['episodes'], a['num']['scenes'], a['num']['characters'], a['num']['chars']), (2, 1, 1, 500))
        self.assertAlmostEqual(a['num']['progress'], 0.0)   # v1.63: 2-6 진행률 = 완료로 지정한 회차 ÷ 목표 회차 (작성한 회차 수가 아님)
        self.assertNotIn('가' * 500, repr(a['search']), '원고 본문은 색인에 넣지 않음')
        self.assertEqual(len(self.rows), 3); self.assertEqual(len(self.r.search_index(trash=True)[0]), 0)

    def test_search_modes(self):
        R = self.rows
        self.assertEqual(self.ids(ws.apply(R, '바다')), [self.a])
        self.assertEqual(self.ids(ws.apply(R, 'ㄱㅅ ㅂㄷ')), [self.a], '초성 + 복수 검색어')
        self.assertEqual(self.ids(ws.apply(R, '가상바다')), [self.a], '공백 무시')
        self.assertEqual(self.ids(ws.apply(R, 'night shift')), [self.b], '대소문자 무시')
        self.assertEqual(self.ids(ws.apply(R, '가람이')), [self.a]); self.assertIn('인물 약칭·별명', ws.apply(R, '가람이')[0][1])
        self.assertEqual(self.ids(ws.apply(R, '한가람')), [self.a]); self.assertEqual(ws.apply(R, '한가람')[0][1], ['인물 이름'])
        self.assertEqual(ws.apply(R, '등대'), [], '소개는 기본 범위 밖(선택)')
        self.assertEqual(self.ids(ws.apply(R, '등대', scopes=ws.DEFAULT_SCOPES + ['introduction'])), [self.a])
        self.assertEqual(self.ids(ws.apply(R, '바다', scopes=['title'])), [self.a]); self.assertEqual(ws.apply(R, '여름', scopes=['title']), [])
        self.assertEqual(ws.apply(R, '가상', exact=True), [], '정확 일치는 전체가 같을 때만')
        self.assertEqual(self.ids(ws.apply(R, '가상 바다 이야기', exact=True)), [self.a])
        self.assertEqual(ws.apply(R, '가상 없는낱말'), [], '복수 검색어는 모두 맞아야 함')
        self.assertIsNone(ws.search(R[0], '가', scopes=['body']), '원고 본문 범위는 이 검색에서 쓰지 않음')

    def test_filters_and_or(self):
        R = self.rows; f = ws.empty_filters()
        self.assertEqual(sorted(self.ids(ws.apply(R, filters=f))), sorted([self.a, self.b]), '기본은 보관함 제외')
        f['category'] = 'all'; self.assertEqual(len(ws.apply(R, filters=f)), 3)
        f['main_genres'] = ['로맨스', '스릴러']; self.assertEqual(len(ws.apply(R, filters=f)), 3, '같은 항목 OR')
        f['types'] = ['웹드라마']; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.b], '다른 항목 AND')
        f = ws.empty_filters(); f['favorite'] = True; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.a])
        f = ws.empty_filters(); f['has_original'] = False; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.b])
        f = ws.empty_filters(); f['chars'] = [100, None]; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.a])
        f = ws.empty_filters(); f['category'] = 'all'; f['target_episodes'] = [5, 20]; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.c])
        f = ws.empty_filters(); f['authors'] = ['가상작가 둘']; self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.b])
        f = ws.empty_filters(); f['statuses'] = ['집필 중']; f['tags'] = ['여름']; f['ratings'] = ['15세']; f['producers'] = ['가상 제작사']
        self.assertEqual(self.ids(ws.apply(R, filters=f)), [self.a])
        from datetime import date
        today = date.today().isoformat(); f = ws.empty_filters(); f['created'] = [today, today]; self.assertEqual(len(ws.apply(R, filters=f)), 2)
        f['created'] = ['2000-01-01', '2000-12-31']; self.assertEqual(ws.apply(R, filters=f), [])
        self.assertTrue(ws.active_conditions('바다', ws.empty_filters() | {'types': ['웹드라마']}))
        bad = ws.validate_filters({'types': ['x', 3], 'chars': [1, True], 'category': 'evil', 'unknown': 1})
        self.assertEqual((bad['types'], bad['chars'], bad['category']), (['x'], None, 'normal'))

    def test_sorts(self):
        R = self.rows; f = ws.empty_filters(); f['category'] = 'all'
        names = lambda key, desc=True, **k: [r['title'] for r, _ in ws.apply(R, filters=f, sort=key, desc=desc, **k)]
        self.assertEqual(names('title', False), ['Virtual Night', '가상 바다 이야기', '가상 산장'])
        self.assertEqual(names('title', True), ['가상 산장', '가상 바다 이야기', 'Virtual Night'])
        self.assertEqual(names('target_episodes', True)[-1], 'Virtual Night', '값 없는 작품은 맨 아래')
        self.assertEqual(names('target_episodes', False)[-1], 'Virtual Night', '오름차순에서도 맨 아래')
        self.assertEqual(names('chars')[0], '가상 바다 이야기'); self.assertEqual(names('favorite')[0], '가상 바다 이야기')
        self.assertEqual(names('title', False, fav_first=True)[0], '가상 바다 이야기', '즐겨찾기 상단 우선')
        for k, _ in ws.SORTS: self.assertEqual(len(names(k)), 3, k)
        self.assertEqual(len(ws.SORTS), 18); self.assertEqual(len(ws.SCOPES), 20)
        order = [self.c, self.a]
        self.assertEqual(names('free', order=order), ['가상 산장', '가상 바다 이야기', 'Virtual Night'], '새 작품은 자유 정렬 맨 뒤')
        self.assertEqual(ws.merge_order([self.c, 'bad', self.a], [self.a, self.b]), [self.c, self.a, self.b])

    def test_encrypted_prefs(self):
        p = ws.SearchPrefs(self.r); p.add_recent('가상 바다'); p.add_recent('가상 산장'); p.add_recent('가상 바다')
        self.assertEqual(p.data['recent'], ['가상 바다', '가상 산장'])
        cid = p.save_condition({'query': '바다', 'filters': ws.empty_filters() | {'types': ['웹드라마']}, 'sort': 'title', 'desc': False}, '가상 조건')
        dup = p.duplicate_condition(cid); p.update_condition(dup, name='가상 조건 2', cond={'query': '산장'}); p.move_condition(dup, -1)
        raw = (self.root / 'search.vault').read_bytes(); self.assertNotIn('바다'.encode(), raw); self.assertNotIn('가상 조건'.encode(), raw)
        q = ws.SearchPrefs(self.r); self.assertEqual([s['name'] for s in q.saved()], ['가상 조건 2', '가상 조건'])
        self.assertEqual(q.saved()[1]['filters']['types'], ['웹드라마']); self.assertEqual(q.saved()[0]['query'], '산장')
        with self.assertRaises(PermissionError): q.delete_condition(cid)
        q.delete_condition(cid, confirmed=True); q.remove_recent('가상 산장'); q.clear_recent(); q.remember({'query': '', 'filters': ws.empty_filters()})
        z = ws.SearchPrefs(self.r); self.assertEqual((len(z.saved()), z.data['recent']), (1, [])); self.assertIsNotNone(z.remembered())
        other = StudioCatalog(self.root, 'pw-wrong'); bad = ws.SearchPrefs(other); self.assertTrue(bad.error)
        with self.assertRaises(IOError): bad.add_recent('x')
        self.assertEqual((self.root / 'search.vault').read_bytes(), (self.root / 'search.vault').read_bytes())
        from storage import DATA_FILE_RE; self.assertTrue(DATA_FILE_RE.fullmatch('search.vault'), '저장 위치 변경 시 함께 옮김')


if __name__ == '__main__':
    unittest.main()
