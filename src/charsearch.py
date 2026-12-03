"""3-5 인물 검색·필터·정렬 (규칙 기반, 작품 파일 안에서만).

- 검색 범위: 이름·표시명·별칭(기본) / 상세 프로필 전체(101개 항목 + 별칭). 부분·초성·공백 무시·대소문자 무시, '정확히 일치' 선택.
  여러 낱말은 모두 들어 있어야 한다(AND). 일치한 항목 이름을 돌려줘 화면에 표시한다.
- 필터: 영역 사이 AND, 같은 영역 안 OR. 비어 있으면 그 영역은 거르지 않는다.
- 정렬: 빈 값은 항상 아래로. 등장 수치는 원고 블록을 그때그때 센다(따로 저장하지 않음).
유사 이름 추천·AI 없음, 통신 없음."""
import re
from characters import GROUPS, KEYS, ROLES, CHO, norm

SCOPES = (('name', '이름·표시명·별칭'), ('all', '상세 프로필 전체'))
SORTS = (('default', '기본 (고정·즐겨찾기·이름)'), ('name', '이름'), ('display', '표시명'), ('role', '역할'), ('age', '나이'),
         ('lines', '대사 수'), ('scenes', '등장 씬 수'), ('first', '최초 등장 회차'), ('last', '마지막 등장 회차'), ('fill', '프로필 작성 항목 수'))
FLAG_FILTERS = (('favorite', '즐겨찾기'), ('pinned', '고정'), ('temporary', '임시'), ('regular', '정식 등록'))
YESNO = (('yes', '있음'), ('no', '없음'))
ALIVE_STATES = ('생존', '사망', '실종', '불명', '미정')
EMPTY_FILTERS = {'roles': [], 'genders': [], 'alive': [], 'flags': [], 'image': '', 'lines': '', 'age_min': None, 'age_max': None, 'episode': ''}
NAME_KEYS = ('A:이름', 'A:표시명', 'A:별명', 'A:약칭', 'A:영문', 'A:한자')
LABEL = {k: k.split(':', 1)[1] for k in KEYS}


def _cho(s):
    out = []
    for ch in s:
        o = ord(ch) - 0xAC00
        out.append(CHO[o // 588] if 0 <= o < 11172 else ch)
    return ''.join(out)


def _hit(value, term, exact):
    v = norm(value or '')
    if not v: return False
    t = norm(term)
    if exact: return v == t
    if t in v: return True
    return bool(t) and all('ㄱ' <= ch <= 'ㅎ' for ch in t) and t in _cho(v)


def match(profile, aliases, q, scope='name', exact=False):
    """일치한 항목 이름 목록. 일치 없으면 []. q가 비면 None(거르지 않음)."""
    terms = q.split() if not exact else [q.strip()]
    terms = [t for t in terms if t]
    if not terms: return None
    keys = NAME_KEYS if scope == 'name' else KEYS
    vals = [(LABEL[k], profile.get(k, '')) for k in keys] + [('추가 인식명', a) for a in aliases]
    hits = []
    for t in terms:
        found = [n for n, v in vals if _hit(v, t, exact)]
        if not found: return []
        hits += [n for n in found if n not in hits]
    return hits


def age_number(s):
    m = re.search(r'\d+', s or ''); return int(m.group()) if m else None


def appearance(w):
    """{인물 ID: {'lines', 'scenes', 'first', 'last'}} — 휴지통 회차·씬 제외, 회차 번호는 목록 순서(1부터)."""
    eps = {e['id']: i + 1 for i, e in enumerate(w.episodes())}
    alive = {x['id'] for e in eps for x in w.scenes(e)}
    out = {}
    for cid, sid, eid in w.db.execute('SELECT b.speaker,b.scene_id,s.episode_id FROM block b JOIN scene s ON s.id=b.scene_id WHERE b.speaker IS NOT NULL'):
        if eid not in eps or sid not in alive: continue
        d = out.setdefault(cid, {'lines': 0, 'scenes': set(), 'first': None, 'last': None})
        d['lines'] += 1; d['scenes'].add(sid); n = eps[eid]
        d['first'] = n if d['first'] is None else min(d['first'], n); d['last'] = n if d['last'] is None else max(d['last'], n)
    for d in out.values(): d['scenes'] = len(d['scenes'])
    return out


def passes(c, p, f, flags, has_image, app_, filters):
    fl = filters
    if fl.get('roles') and c['role'] not in fl['roles']: return False
    if fl.get('genders') and (p.get('A:성별') or '미입력') not in fl['genders']: return False
    if fl.get('alive') and (p.get('J:생존 상태') or '미입력') not in fl['alive']: return False
    want = set(fl.get('flags') or [])
    if want:
        have = {k for k in ('favorite', 'pinned', 'temporary') if f.get(k)} | ({'regular'} if not f.get('temporary') else set())
        if not want & have: return False
    if fl.get('image') == 'yes' and not has_image: return False
    if fl.get('image') == 'no' and has_image: return False
    lines = (app_ or {}).get('lines', 0)
    if fl.get('lines') == 'yes' and not lines: return False
    if fl.get('lines') == 'no' and lines: return False
    a = age_number(p.get('A:나이'))
    if fl.get('age_min') is not None and (a is None or a < fl['age_min']): return False
    if fl.get('age_max') is not None and (a is None or a > fl['age_max']): return False
    if fl.get('episode'):
        n = int(fl['episode']); ap = app_ or {}
        if ap.get('first') is None or not ap['first'] <= n <= ap['last']: return False
    return True


def active_filters(filters):
    return [k for k, v in (filters or {}).items() if v not in ('', None, [], 0) or (k in ('age_min', 'age_max') and v == 0)]


def sort_key(sort, c, p, f, app_):
    """(빈 값 여부, 값) — 빈 값은 오름·내림 모두 아래로 보내도록 호출부에서 처리."""
    ap = app_ or {}
    if sort == 'name': return c['name']
    if sort == 'display': return p.get('A:표시명') or None
    if sort == 'role': return ROLES.index(c['role']) if c['role'] in ROLES else len(ROLES)
    if sort == 'age': return age_number(p.get('A:나이'))
    if sort == 'lines': return ap.get('lines') or None
    if sort == 'scenes': return ap.get('scenes') or None
    if sort == 'first': return ap.get('first')
    if sort == 'last': return ap.get('last')
    if sort == 'fill': return sum(1 for k in KEYS if (p.get(k) or '').strip())
    return None


def order(items, sort, desc):
    """items: [(sortvalue, tiebreak, payload)] → payload 목록. 빈 값(None)은 항상 맨 아래."""
    have = [x for x in items if x[0] is not None]; empty = [x for x in items if x[0] is None]
    have.sort(key=lambda x: (x[0], x[1]), reverse=desc); empty.sort(key=lambda x: x[1])
    return [x[2] for x in have + empty]
