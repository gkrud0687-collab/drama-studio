"""3-3 이름 중복 검사 (규칙 기반, 작품 파일 안 + 사용자가 지정한 데이터 폴더의 다른 작품만).

- 정확한 중복: 공백·대소문자·유니코드 정규화를 무시하고 같은 이름 → 팝업으로 작가가 결정.
- 비슷한 이름: 글자 하나 차이·한쪽이 다른 쪽을 포함·초성 같음 → 안내만(막지 않음).
- 같은 작품: 본명·표시명·별명·약칭·영문·한자 + 인식 중인 추가 인식명. 보관함 포함, 휴지통 제외(기본).
- 다른 작품: 본명·표시명만(기본). 단역 제외(기본). 다른 작품과 자동 연결·병합하지 않는다.
외부 DB·AI·자동 병합 없음. 자동 삭제 없음."""
from characters import norm, initial

NAME_FIELDS = (('A:이름', '본명'), ('A:표시명', '표시명'), ('A:별명', '별명'), ('A:약칭', '약칭'), ('A:영문', '영문'), ('A:한자', '한자'))
OTHER_WORK_FIELDS = ('A:이름', 'A:표시명')
SKIP_ROLES_OTHER = ('단역',)


def _one_edit(a, b):
    if abs(len(a) - len(b)) > 1 or a == b: return False
    if len(a) == len(b): return sum(x != y for x, y in zip(a, b)) == 1
    s, l = (a, b) if len(a) < len(b) else (b, a)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def relation(a, b):
    """'exact' / 'similar' / None. 두 글자 미만 이름은 '비슷함'을 따지지 않는다."""
    x, y = norm(a or ''), norm(b or '')
    if not x or not y: return None
    if x == y: return 'exact'
    if min(len(x), len(y)) < 2: return None
    if _one_edit(x, y) or (x in y or y in x) or (len(x) == len(y) and initial(x) == initial(y)): return 'similar'
    return None


def names_of(w, cid, include_alias=True):
    """[(항목 이름, 값)] — 한 인물의 이름 항목들(빈 값 제외)."""
    p = w.profile(cid)
    out = [(label, p.get(k, '')) for k, label in NAME_FIELDS if (p.get(k) or '').strip()]
    if include_alias:
        out += [('추가 인식명', n) for n, in w.db.execute('SELECT name FROM name_alias WHERE cid=? AND active=1', (cid,))]
    return out


def _chars(w, include_archived=True, include_trash=False):
    q = 'SELECT c.id,c.name,c.deleted,COALESCE(p.archived,0) FROM character c LEFT JOIN profiles p ON p.cid=c.id'
    return [(i, n) for i, n, d, a in w.db.execute(q) if (include_trash or not d) and (include_archived or not a)]


def check(w, name, exclude=None, include_archived=True, include_trash=False):
    """새 이름(또는 바꿀 이름)을 이 작품 인물들과 비교. [{'cid','name','field','value','kind'}], 정확한 중복 먼저."""
    hits = []
    for cid, cname in _chars(w, include_archived, include_trash):
        if cid == exclude: continue
        best = None
        for field, value in names_of(w, cid):
            k = relation(name, value)
            if k == 'exact' or (k == 'similar' and best is None): best = {'cid': cid, 'name': cname, 'field': field, 'value': value, 'kind': k}
            if k == 'exact': break
        if best: hits.append(best)
    return sorted(hits, key=lambda h: (h['kind'] != 'exact', h['name']))


def internal(w, cid):
    """같은 인물 안에서 이름 항목끼리 겹치는 것 (예: 별명이 본명과 같음). [(항목1, 항목2, 값)]"""
    items = names_of(w, cid); out = []
    for i, (f1, v1) in enumerate(items):
        for f2, v2 in items[i + 1:]:
            if relation(v1, v2) == 'exact' and f1 != f2: out.append((f1, f2, v1))
    return out


def scan(w, include_similar=False, include_archived=True):
    """작품 전체 일괄 검사: [{'kind','value','members': [(cid, name, field)]}] 묶음 목록 + 인물 내부 중복."""
    seen = {}
    chars = _chars(w, include_archived)
    for cid, cname in chars:
        for field, value in names_of(w, cid):
            seen.setdefault(norm(value), []).append((cid, cname, field, value))
    groups = []
    for key, mem in sorted(seen.items()):
        if len({m[0] for m in mem}) > 1: groups.append({'kind': 'exact', 'value': mem[0][3], 'members': [(m[0], m[1], m[2]) for m in mem]})
    if include_similar:
        main = [(cid, cname) for cid, cname in chars]
        for i, (a, an) in enumerate(main):
            for b, bn in main[i + 1:]:
                if relation(an, bn) == 'similar': groups.append({'kind': 'similar', 'value': f'{an} / {bn}', 'members': [(a, an, '본명'), (b, bn, '본명')]})
    inside = [(cid, cname, x) for cid, cname in chars for x in internal(w, cid)]
    return groups, inside


def other_works(store, name, current_id, skip_roles=SKIP_ROLES_OTHER):
    """사용자가 지정한 데이터 폴더의 다른 작품(휴지통 작품 제외)에서 본명·표시명이 같은 인물. 연결은 하지 않는다.
    [{'work','title','name','field'}], 읽을 수 없는 작품 수."""
    from contextlib import closing
    out, bad = [], 0
    for p in sorted(store.root.iterdir()):
        if p.suffix != '.vault' or len(p.stem) != 32 or p.stem == current_id: continue
        try:
            with closing(store.open(p.stem)) as w:
                if w.db.execute('SELECT deleted FROM work').fetchone()[0]: continue
                title = w.info()['title']
                for cid, cname in _chars(w, include_archived=True):
                    pr = w.profile(cid)
                    if pr.get('A:역할') in skip_roles: continue
                    for k in OTHER_WORK_FIELDS:
                        if relation(name, pr.get(k)) == 'exact':
                            out.append({'work': p.stem, 'title': title, 'name': cname, 'field': dict(NAME_FIELDS)[k]}); break
        except Exception: bad += 1
    return out, bad
