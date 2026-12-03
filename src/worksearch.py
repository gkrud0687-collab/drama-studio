"""작품 검색·필터·정렬 (2-4). Synthetic data only. 네트워크·AI 없음 (AI 유사 검색 제외).

* 검색: 실시간·부분/정확 일치·한글 초성·공백 무시·영문 대소문자 무시. 검색어를 띄어 쓰면 모든 낱말이 맞아야 한다(복수 검색어).
* 필터: 서로 다른 항목은 AND, 같은 항목 안의 여러 선택은 OR. 날짜·숫자는 범위.
* 정렬: 18종, 양방향, 값이 없는 작품은 방향과 상관없이 맨 아래.
* 검색 조건 저장·최근 검색어·필터 기억은 작품 글자가 들어가므로 기기 설정(평문)이 아니라
  데이터 폴더의 암호화 파일 `search.vault`에 둔다. 최근 검색어 저장은 기본 꺼짐.
"""
import progress
import json, re
from contextlib import closing
from datetime import datetime
from core import encrypt, decrypt, atomic_write, uid
from characters import CHO, norm

# (key, 이름, 기본 포함 여부, 사용 가능 여부)
SCOPES = (('title', '현재 제목', True, True), ('former_titles', '이전 제목·가제', True, True), ('subtitle', '부제', True, True),
          ('english_title', '영문 제목', True, True), ('author', '작가명', True, True), ('coauthors', '공동 작가명', True, True),
          ('type', '대본 유형', True, True), ('main_genre', '메인 장르', True, True), ('subgenres', '서브 장르', True, True),
          ('tags', '키워드', True, True), ('char_names', '인물 이름', True, True), ('char_aliases', '인물 약칭·별명', True, True),
          ('introduction', '소개', False, True), ('logline', '로그라인', False, True), ('original_title', '원작명', True, True),
          ('original_author', '원작자', True, True), ('producer', '제출처·제작사', True, True), ('memo', '메모', False, True),
          ('custom', '사용자 정의 정보', False, False), ('body', '원고 본문', False, False))
SCOPE_NAMES = {k: n for k, n, _d, _a in SCOPES}
DEFAULT_SCOPES = [k for k, _n, d, a in SCOPES if d and a]
USABLE_SCOPES = {k for k, _n, _d, a in SCOPES if a}

SORTS = (('worked', '작업일'), ('modified', '수정일'), ('created', '생성일'), ('title', '제목'), ('type', '유형'), ('main_genre', '메인 장르'),
         ('status', '상태'), ('chars', '글자 수'), ('episodes', '작성 회차'), ('target_episodes', '목표 회차'), ('scenes', '씬 수'),
         ('characters', '인물 수'), ('runtime', '예상 러닝타임'), ('progress', '진행률'), ('start_date', '시작일'), ('target_date', '목표일'),
         ('favorite', '즐겨찾기 우선'), ('free', '자유 정렬'))
SORT_NAMES = dict(SORTS)
DESC_DEFAULT = {'worked', 'modified', 'created', 'chars', 'episodes', 'target_episodes', 'scenes', 'characters', 'runtime', 'progress'}

LIST_FILTERS = ('types', 'main_genres', 'subgenres', 'statuses', 'tags', 'ratings', 'authors', 'producers')
RANGE_FILTERS = ('created', 'modified', 'worked', 'target_date', 'target_episodes', 'episodes', 'chars')
FILTER_NAMES = {'types': '유형', 'main_genres': '메인 장르', 'subgenres': '서브 장르', 'statuses': '상태', 'favorite': '즐겨찾기', 'tags': '키워드',
                'ratings': '시청 등급', 'has_original': '원작', 'created': '생성일', 'modified': '수정일', 'worked': '작업일', 'target_date': '목표일',
                'target_episodes': '목표 회차', 'episodes': '작성 회차', 'chars': '원고 글자 수', 'authors': '작가명', 'producers': '제출처·제작사',
                'category': '작품 분류'}
CATEGORIES = ('normal', 'archived', 'all')   # 기본: 보관함 제외
CATEGORY_NAMES = {'normal': '일반 작품(보관함 제외)', 'archived': '보관함만', 'all': '전체'}


def empty_filters():
    f = {k: [] for k in LIST_FILTERS}
    f.update({k: None for k in RANGE_FILTERS}); f.update({'favorite': None, 'has_original': None, 'category': 'normal'})
    return f


def validate_filters(f):
    """저장·불러오기 때 허용 항목만 받아들인다."""
    out = empty_filters()
    if not isinstance(f, dict): return out
    for k in LIST_FILTERS:
        v = f.get(k)
        if isinstance(v, list): out[k] = [x for x in v if isinstance(x, str) and len(x) <= 200][:200]
    for k in RANGE_FILTERS:
        v = f.get(k)
        if isinstance(v, list) and len(v) == 2 and all(x is None or isinstance(x, (str, int)) and not isinstance(x, bool) for x in v): out[k] = list(v)
    for k in ('favorite', 'has_original'):
        if f.get(k) in (True, False, None): out[k] = f.get(k)
    if f.get('category') in CATEGORIES: out['category'] = f['category']
    return out


def _cho(s):
    out = []
    for c in s:
        o = ord(c) - 0xAC00
        out.append(CHO[o // 588] if 0 <= o < 11172 else c)
    return ''.join(out)


def term_match(term, value, exact=False):
    """공백 무시·대소문자 무시. 정확 일치는 전체가 같을 때만. 초성만 입력하면 초성으로 비교."""
    t, v = norm(term), norm(value)
    if not t or not v: return False
    if exact: return t == v
    if t in v: return True
    if all(c in CHO for c in t): return t in _cho(v)
    return False


def _values(row, key):
    v = row['search'].get(key)
    if v is None: return []
    return [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x]


def search(row, query, scopes=None, exact=False):
    """일치하면 일치한 범위 이름 목록, 아니면 None. 빈 검색어는 모두 일치([])."""
    scopes = [s for s in (scopes or DEFAULT_SCOPES) if s in USABLE_SCOPES]
    if not query or not query.strip(): return []
    terms = [query] if exact else query.split()
    hit = []
    for term in terms:
        found = [s for s in scopes if any(term_match(term, v, exact) for v in _values(row, s))]
        if not found: return None
        hit += [s for s in found if s not in hit]
    return [SCOPE_NAMES[s] for s in hit]


def _day(iso):
    if not iso: return None
    try: return datetime.fromisoformat(iso).astimezone().strftime('%Y-%m-%d') if 'T' in iso else iso[:10]
    except ValueError: return iso[:10]


def _in_range(v, rng):
    if not rng: return True
    lo, hi = rng
    if v is None: return False
    if lo is not None and v < lo: return False
    if hi is not None and v > hi: return False
    return True


def passes(row, f):
    s = row['search']
    cat = f.get('category', 'normal')
    if cat == 'normal' and row['archived']: return False
    if cat == 'archived' and not row['archived']: return False
    pairs = (('types', [row['type']]), ('main_genres', [s.get('main_genre') or '']), ('subgenres', s.get('subgenres') or []), ('statuses', [row['status']]),
             ('tags', s.get('tags') or []), ('ratings', [s.get('rating') or '']), ('authors', [s.get('author') or ''] + (s.get('coauthors') or [])),
             ('producers', [s.get('producer') or '']))
    for k, have in pairs:                      # 같은 항목 안은 OR
        if f.get(k) and not set(f[k]) & set(have): return False
    if f.get('favorite') is not None and bool(row['favorite']) != f['favorite']: return False
    if f.get('has_original') is not None and bool(s.get('has_original')) != f['has_original']: return False
    for k in ('created', 'modified', 'worked'):
        if not _in_range(_day(row.get(k)), f.get(k)): return False
    if not _in_range(s.get('target_date') or None, f.get('target_date')): return False
    for k in ('target_episodes', 'episodes', 'chars'):
        if not _in_range(row['num'].get(k), f.get(k)): return False
    return True


def active_conditions(query, f):
    """적용 조건 표시용 짧은 문장 목록."""
    out = [f'검색어 "{query.strip()}"'] if query and query.strip() else []
    for k in LIST_FILTERS:
        if f.get(k): out.append(f"{FILTER_NAMES[k]}: {', '.join(f[k])}")
    if f.get('favorite') is not None: out.append('즐겨찾기만' if f['favorite'] else '즐겨찾기 제외')
    if f.get('has_original') is not None: out.append('원작 있음' if f['has_original'] else '원작 없음')
    for k in RANGE_FILTERS:
        r = f.get(k)
        if r: out.append(f"{FILTER_NAMES[k]} {'' if r[0] is None else r[0]}~{'' if r[1] is None else r[1]}")
    if f.get('category', 'normal') != 'normal': out.append(CATEGORY_NAMES[f['category']])
    return out


def sort_rows(rows, key='worked', desc=True, fav_first=False, order=None):
    """값 없는 작품은 맨 아래. 자유 정렬은 order(ID 목록) 순서, 목록에 없는 작품(새 작품)은 맨 뒤."""
    if key == 'free':
        pos = {id: i for i, id in enumerate(order or [])}
        out = sorted(rows, key=lambda r: (pos.get(r['id'], len(pos)), r.get('created') or ''))
    elif key == 'favorite':
        out = sorted(rows, key=lambda r: r.get('worked') or r.get('modified') or '', reverse=True)
        out = sorted(out, key=lambda r: not r['favorite'])          # 안정 정렬: 즐겨찾기 먼저, 그 안은 최근 작업 순
    else:
        def val(r):
            if key in ('worked', 'modified', 'created'): return r.get(key) or (r.get('modified') if key == 'worked' else None)
            if key == 'title': return norm(r['title'])
            if key == 'type': return r['type']
            if key == 'status': return r['status']
            if key in ('main_genre', 'start_date', 'target_date'): return r['search'].get(key) or None
            return r['num'].get(key)
        have = [r for r in rows if val(r) is not None]; none = [r for r in rows if val(r) is None]
        out = sorted(have, key=val, reverse=desc) + sorted(none, key=lambda r: norm(r['title']))
    if fav_first: out = [r for r in out if r['favorite']] + [r for r in out if not r['favorite']]
    return out


def apply(rows, query='', scopes=None, exact=False, filters=None, sort='worked', desc=True, fav_first=False, order=None):
    """반환: [(row, 일치 범위 이름 목록)]"""
    f = filters or empty_filters(); out = []
    for r in rows:
        if not passes(r, f): continue
        m = search(r, query, scopes, exact)
        if m is None: continue
        out.append((r, m))
    order_rows = sort_rows([r for r, _ in out], sort, desc, fav_first, order); hits = {r['id']: m for r, m in out}
    return [(r, hits[r['id']]) for r in order_rows]


def merge_order(order, ids):
    """자유 정렬 순서 갱신: 기존 순서를 지키고 새 작품은 뒤에 붙인다. 휴지통 작품 ID도 지우지 않아 복원 시 원래 자리로 돌아간다."""
    out = [i for i in order if isinstance(i, str) and re.fullmatch(r'[0-9a-f]{32}', i)]
    return out + [i for i in ids if i not in out]


# ====================================================================== catalog index
class WorkSearchMixin:
    def search_index(self, trash=False):
        """홈 목록·검색·필터·정렬용 색인. 작품마다 한 번만 연다. 원고 본문은 글자 수만 센다."""
        rows, errors = [], []
        for p in sorted(self.root.iterdir()):
            if not re.fullmatch(r'[0-9a-f]{32}\.vault', p.name): continue
            id = p.stem
            try:
                w = self.open(id)
                try:
                    if bool(w.db.execute('SELECT deleted FROM work').fetchone()[0]) != trash: continue
                    info = w.info(); flags = w.flags()
                    eps = w.episodes(); scenes = sum(len(w.scenes(e['id'])) for e in eps)
                    chars = w.work_amount()[0]          # 휴지통에 있지 않은 회차·씬의 글자 수(공백 포함)
                    names, aliases = [], []
                    for cid, name, alias in w.db.execute('SELECT id,name,alias FROM character WHERE deleted=0'):
                        names.append(name); aliases.append(alias)
                    try: aliases += [n for (n,) in w.db.execute('SELECT a.name FROM name_alias a JOIN character c ON c.id=a.cid WHERE c.deleted=0')]
                    except Exception: pass
                    srch = {k: info.get(k) for k in ('title', 'former_titles', 'subtitle', 'english_title', 'author', 'coauthors', 'type', 'main_genre', 'subgenres',
                                                     'tags', 'introduction', 'logline', 'original_title', 'original_author', 'producer', 'memo', 'rating',
                                                     'has_original', 'start_date', 'target_date')}
                    srch.update({'char_names': names, 'char_aliases': [a for a in aliases if a]})
                    target = info.get('target_episodes')
                    try: prog = progress.compute(w, chars)            # 2-6 작품별 진행률 기준
                    except Exception: prog = {'percent': None, 'basis': '계산 실패', 'name': '', 'mode': 'none'}
                    num = {'chars': chars, 'episodes': len(eps), 'target_episodes': target, 'scenes': scenes, 'characters': len(names),
                           'runtime': info.get('total_runtime'), 'progress': prog['percent'] / 100 if prog['percent'] is not None else None}
                    row = {'id': id, 'title': info['title'], 'type': info['type'], 'genre': info['main_genre'], **flags, 'search': srch, 'num': num, 'prog': prog}
                    row.pop(progress.FLAG, None)
                    row.update(self._listing_extra(w, info))
                    rows.append(row)
                finally: w.close()
            except Exception: errors.append({'id': id, 'code': 'VAULT_UNREADABLE'})
        return rows, errors


# ====================================================================== encrypted search preferences
class SearchPrefs:
    """최근 검색어·저장한 검색 조건·기억한 필터. 데이터 폴더 비밀번호로 암호화한 search.vault에만 저장한다."""
    NAME = 'search.vault'
    MAX_RECENT = 10

    def __init__(self, store):
        self.store = store; self.data = {'recent': [], 'saved': [], 'remembered': None}; self.error = False
        p = store.root / self.NAME
        try:
            if p.is_file() and not p.is_symlink():
                d = json.loads(decrypt(p.read_bytes(), store.password).decode('utf-8'))
                if isinstance(d, dict):
                    self.data['recent'] = [x for x in d.get('recent', []) if isinstance(x, str)][:self.MAX_RECENT]
                    self.data['saved'] = [s for s in (self._clean(x) for x in d.get('saved', [])) if s]
                    self.data['remembered'] = self._clean(d.get('remembered')) if d.get('remembered') else None
        except Exception:
            self.error = True        # 읽지 못하면 파일은 그대로 두고 빈 상태로 시작

    @staticmethod
    def _clean(s):
        if not isinstance(s, dict): return None
        name = s.get('name', '')
        if not isinstance(name, str) or len(name) > 100: return None
        q = s.get('query', '')
        return {'id': s.get('id') if isinstance(s.get('id'), str) else uid(), 'name': name, 'query': q if isinstance(q, str) else '',
                'scopes': [x for x in s.get('scopes', DEFAULT_SCOPES) if x in USABLE_SCOPES] if isinstance(s.get('scopes'), list) else list(DEFAULT_SCOPES),
                'exact': bool(s.get('exact')), 'filters': validate_filters(s.get('filters')),
                'sort': s.get('sort') if s.get('sort') in SORT_NAMES else 'worked', 'desc': bool(s.get('desc', True)), 'fav_first': bool(s.get('fav_first'))}

    def save(self):
        if self.error: raise IOError('search preferences unreadable; not overwritten')
        p = self.store.root / self.NAME
        if p.is_symlink(): raise ValueError('linked file')
        atomic_write(p, encrypt(json.dumps(self.data, ensure_ascii=False).encode('utf-8'), self.store.password))

    # recent
    def add_recent(self, q):
        q = q.strip()
        if not q or len(q) > 200: return
        self.data['recent'] = ([q] + [x for x in self.data['recent'] if x != q])[:self.MAX_RECENT]; self.save()

    def remove_recent(self, q): self.data['recent'] = [x for x in self.data['recent'] if x != q]; self.save()
    def clear_recent(self): self.data['recent'] = []; self.save()

    # saved conditions
    def saved(self): return list(self.data['saved'])

    def save_condition(self, cond, name):
        if not isinstance(name, str) or not name.strip(): raise ValueError('name required')
        c = self._clean(dict(cond, name=name.strip(), id=uid())); self.data['saved'].append(c); self.save(); return c['id']

    def _find(self, id):
        for i, s in enumerate(self.data['saved']):
            if s['id'] == id: return i
        raise ValueError('missing condition')

    def update_condition(self, id, cond=None, name=None):
        i = self._find(id); s = dict(self.data['saved'][i])
        if cond: s.update({k: cond[k] for k in ('query', 'scopes', 'exact', 'filters', 'sort', 'desc', 'fav_first') if k in cond})
        if name is not None:
            if not name.strip(): raise ValueError('name required')
            s['name'] = name.strip()
        self.data['saved'][i] = self._clean(s); self.save()

    def duplicate_condition(self, id):
        i = self._find(id); s = dict(self.data['saved'][i], id=uid(), name=self.data['saved'][i]['name'] + ' 사본')
        self.data['saved'].insert(i + 1, self._clean(s)); self.save(); return s['id']

    def delete_condition(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        i = self._find(id); del self.data['saved'][i]; self.save()

    def move_condition(self, id, step):
        i = self._find(id); j = max(0, min(len(self.data['saved']) - 1, i + step))
        s = self.data['saved'].pop(i); self.data['saved'].insert(j, s); self.save()

    # remembered filter
    def remember(self, cond): self.data['remembered'] = self._clean(dict(cond, name='')) if cond else None; self.save()
    def remembered(self): return self.data['remembered']
