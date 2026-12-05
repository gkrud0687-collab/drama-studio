"""2-8 불러오기 및 위치 기억.

작품별 마지막 작업 위치(메뉴·회차·씬·커서·스크롤·참고 탭·집중 모드)와 창 크기/위치를 기기 설정에
기억한다. 기기 설정은 암호화되지 않으므로 ID(32자리 16진수)·숫자·메뉴 키만 넣고, 작품 글자는 넣지 않는다.
통신·파일 탐색 없음."""

MENU_KEYS = ('home', 'write', 'episodes', 'characters', 'relations', 'names', 'planning', 'timeline',
             'notes', 'records', 'export', 'backup', 'settings')
# 작품을 열 때 이동할 곳 (2-8: 기본 마지막 작업 위치, 대체 선택 가능, 매번 선택)
TARGETS = (('last', '마지막 작업 위치'), ('write', '대본 집필'), ('episodes', '회차·씬'), ('characters', '등장인물'),
           ('planning', '작품 기획'), ('home', '홈(작품 정보)'), ('ask', '매번 선택'))
TARGET_KEYS = tuple(k for k, _ in TARGETS)
MAX_WORKS = 100          # 기억하는 작품 수 (오래된 것부터 지움)
_HEX = set('0123456789abcdef')
_INT_LIMIT = 10_000_000


def _is_id(x):
    return isinstance(x, str) and len(x) == 32 and set(x) <= _HEX


def _int(x, hi=_INT_LIMIT):
    return isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= hi


def clean_entry(v):
    """한 작품의 위치 기록을 검사한다. 잘못된 칸은 버리고(위치만 초기화), 원고는 건드리지 않는다."""
    if not isinstance(v, dict): return {}
    out = {}
    if v.get('menu') in MENU_KEYS: out['menu'] = v['menu']
    for k in ('episode', 'scene'):
        if _is_id(v.get(k)): out[k] = v[k]
    for k in ('pos', 'scroll'):
        if _int(v.get(k)): out[k] = v[k]
    if _int(v.get('ref_tab'), 30): out['ref_tab'] = v['ref_tab']
    if _int(v.get('ep_no'), 100000) and v['ep_no'] >= 1: out['ep_no'] = v['ep_no']      # 12-5 '현재 회차' 표시용 순번(숫자만)
    if isinstance(v.get('focus'), bool): out['focus'] = v['focus']
    return out


def clean_positions(d):
    if not isinstance(d, dict): return {}
    out = {}
    for k, v in list(d.items())[-MAX_WORKS:]:
        if _is_id(k):
            e = clean_entry(v)
            if e: out[k] = e
    return out


def clean_targets(d):
    if not isinstance(d, dict): return {}
    return {k: v for k, v in list(d.items())[-MAX_WORKS:] if _is_id(k) and v in TARGET_KEYS}


def clean_geom(g):
    """[x, y, 너비, 높이, 최대화(0/1)] — 숫자 다섯 개만."""
    if not (isinstance(g, list) and len(g) == 5 and all(isinstance(x, int) and not isinstance(x, bool) for x in g)): return []
    x, y, w, h, m = g
    if not (-20000 < x < 20000 and -20000 < y < 20000 and 200 <= w <= 20000 and 150 <= h <= 20000 and m in (0, 1)): return []
    return [x, y, w, h, m]


def remember(settings, work_id, entry):
    """작품 전환·닫기·메뉴 이동 때 호출. 최근 것이 뒤에 오도록 다시 넣는다."""
    if not _is_id(work_id): return
    d = dict(settings.get('work_pos')); d.pop(work_id, None)
    e = clean_entry(entry)
    if e: d[work_id] = e
    while len(d) > MAX_WORKS: d.pop(next(iter(d)))
    settings.set('work_pos', d)


def forget(settings, work_id=None):
    """2-8 위치 기록 개별/전체 삭제. 원고·작품 자료는 그대로."""
    if work_id is None:
        settings.set('work_pos', {}); return
    d = dict(settings.get('work_pos')); d.pop(work_id, None); settings.set('work_pos', d)


def target_for(settings, work_id):
    """전체 기본값과 작품별 재정의 (작품별이 우선)."""
    t = settings.get('work_open_target').get(work_id)
    return t if t in TARGET_KEYS else settings.get('open_target')


def set_work_target(settings, work_id, target):
    """target=None 이면 작품별 재정의를 지우고 전체 기본값을 따른다."""
    if not _is_id(work_id): return
    d = dict(settings.get('work_open_target')); d.pop(work_id, None)
    if target in TARGET_KEYS: d[work_id] = target
    while len(d) > MAX_WORKS: d.pop(next(iter(d)))
    settings.set('work_open_target', d)


def resolve_scene(order, entry):
    """기억한 씬이 지워졌으면 가까운 유효 항목으로 (2-8 위치 예외).

    order: [(episode_id, [scene_id, ...]), ...] 현재 작품 순서.
    반환: (scene_id 또는 None, 안내 문구 또는 '')."""
    first = next((s for _, ss in order for s in ss), None)
    sid, eid = entry.get('scene'), entry.get('episode')
    if not sid and not eid: return first, ''
    for e, ss in order:
        if sid in ss: return sid, ''
    for i, (e, ss) in enumerate(order):
        if e == eid:
            if ss: return ss[0], '마지막으로 보던 씬을 찾을 수 없어 같은 회차의 첫 씬을 엽니다.'
            # 빈 회차: 다음 회차들 중 씬이 있는 첫 회차, 없으면 앞 회차
            for _, s2 in order[i + 1:] + order[:i][::-1]:
                if s2: return s2[0], '마지막으로 보던 씬을 찾을 수 없어 가까운 씬을 엽니다.'
            return None, '마지막으로 보던 씬을 찾을 수 없어 회차·씬 목록을 엽니다.'
    if first: return first, '마지막으로 보던 회차를 찾을 수 없어 첫 씬을 엽니다.'
    return None, '마지막으로 보던 씬을 찾을 수 없어 회차·씬 목록을 엽니다.'


def place_geom(g, screens):
    """창이 화면 밖으로 나가지 않게 배치한다 (2-8: 창 화면 내 배치).

    g: clean_geom 결과, screens: [(x, y, w, h), ...] 사용 가능한 화면 영역.
    반환: (x, y, w, h, maximized) 또는 None(기록 없음·화면 정보 없음)."""
    g = clean_geom(g)
    if not g or not screens: return None
    x, y, w, h, m = g
    def overlap(s):
        sx, sy, sw, sh = s
        return max(0, min(x + w, sx + sw) - max(x, sx)) * max(0, min(y + h, sy + sh) - max(y, sy))
    s = max(screens, key=overlap)
    if overlap(s) == 0: s = screens[0]
    sx, sy, sw, sh = s
    w, h = min(w, sw), min(h, sh)
    x = min(max(x, sx), sx + sw - w); y = min(max(y, sy), sy + sh - h)
    return x, y, w, h, bool(m)
