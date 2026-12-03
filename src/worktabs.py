"""2-8 작품 탭 (순수 논리, 화면·파일 접근 없음).

탭은 [작품 ID, 고정 여부] 목록. 한 번에 실제로 열려 있는 작품은 활성 탭 하나이며,
탭을 바꿀 때 이전 작품은 저장·위치 기억 후 닫고 새 작품을 연다 (작품별 위치·자동 저장 독립).
device.json 에는 ID 와 참/거짓만 저장한다 (제목 저장 안 함).
"""
LIMITS = (1, 3, 5, 10)
DEFAULT_LIMIT = 5
RESTORE = (('ask', '물어보기(이전 탭 복원 단추)'), ('always', '항상 이전 탭 복원'), ('never', '복원 안 함'))


def _is_id(x):
    return isinstance(x, str) and len(x) == 32 and all(c in '0123456789abcdef' for c in x)


def clean(tabs, limit=10):
    """저장된 값 검사: 잘못된 항목·중복 제거, 고정 탭을 앞에, 최대 limit 개."""
    out, seen = [], set()
    for t in tabs if isinstance(tabs, list) else []:
        if isinstance(t, list) and len(t) == 2 and _is_id(t[0]) and isinstance(t[1], bool) and t[0] not in seen:
            out.append([t[0], t[1]]); seen.add(t[0])
    return order(out)[:max(1, int(limit))]


def order(tabs):
    """고정 탭이 항상 앞쪽 (각 묶음 안의 순서는 유지)."""
    return [t for t in tabs if t[1]] + [t for t in tabs if not t[1]]


def ids(tabs):
    return [t[0] for t in tabs]


def admit(tabs, id, limit, used):
    """작품을 탭으로 열 수 있는지. 반환 (새 탭 목록, 닫은 탭 ID 또는 None, 상태).
    상태: 'exists' 이미 열림(그 탭 활성화) · 'added' 추가 · 'replaced' 한도 초과로 가장 오래 안 쓴 탭을 닫고 추가 · 'full' 모두 고정이라 못 엶.
    used: 최근 사용 순서(오래된 것 먼저)의 ID 목록."""
    if id in ids(tabs): return [list(t) for t in tabs], None, 'exists'
    tabs = [list(t) for t in tabs]
    if len(tabs) < limit: return tabs + [[id, False]], None, 'added'
    free = [t[0] for t in tabs if not t[1]]
    if not free: return tabs, None, 'full'
    rank = {x: i for i, x in enumerate(used)}
    gone = min(free, key=lambda x: rank.get(x, -1))                  # 기록이 없으면 가장 오래된 것으로 봄
    tabs = [t for t in tabs if t[0] != gone] + [[id, False]]
    return tabs, gone, 'replaced'


def close(tabs, id):
    return [list(t) for t in tabs if t[0] != id]


def close_others(tabs, id):
    """다른 탭 닫기: 고정 탭과 지정한 탭은 남긴다."""
    return [list(t) for t in tabs if t[0] == id or t[1]]


def close_all(tabs):
    """전체 탭 닫기: 고정 탭은 남긴다."""
    return [list(t) for t in tabs if t[1]]


def set_pinned(tabs, id, pinned):
    return order([[t[0], bool(pinned)] if t[0] == id else list(t) for t in tabs])


def move(tabs, src, dst):
    """끌어서 순서 바꾸기. 고정/일반 경계를 넘으면 고정 탭이 앞에 오도록 다시 정렬."""
    tabs = [list(t) for t in tabs]
    if not (0 <= src < len(tabs) and 0 <= dst < len(tabs)): return tabs
    t = tabs.pop(src); tabs.insert(dst, t); return order(tabs)


def neighbour(tabs, id):
    """닫힌 탭 대신 활성화할 탭 (오른쪽, 없으면 왼쪽)."""
    i = ids(tabs).index(id) if id in ids(tabs) else -1
    rest = [t for t in tabs if t[0] != id]
    if not rest: return None
    return rest[min(max(i, 0), len(rest) - 1)][0]


def touch(used, id, keep=50):
    return ([x for x in used if x != id] + [id])[-keep:]
